"""Install only versioned packages from the project's master branch."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile
from threading import Lock
from urllib.error import HTTPError
from urllib.request import urlopen

from . import __version__, _

REPOSITORY = "https://github.com/speedy005/speedy_OAWeather"
RAW = REPOSITORY.replace("github.com", "raw.githubusercontent.com") + "/master/"
PACKAGE = "enigma2-plugin-extensions-speedy-oaweather"
PLUGIN = Path(__file__).absolute().parent
BASE = PLUGIN.parent.parent.parent
BACKUPS = Path("/etc/enigma2/speedy_OAWeather-backups")
_lock = Lock()
_restart = False


def version(value):
    if not isinstance(value, str) or not re.fullmatch(r"(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}", value):
        raise ValueError("Invalid version")
    return tuple(map(int, value.split(".")))


def filename(value):
    version(value)
    return f"{PACKAGE}_{value}-r0_all.ipk"


def fetch(path, limit):
    with urlopen(RAW + path, timeout=25) as response:
        if response.geturl() != RAW + path:
            raise ValueError("Unexpected update location")
        data = response.read(limit + 1)
    if not data or len(data) > limit:
        raise ValueError("Invalid download size")
    return data


class RestartRequired(RuntimeError):
    pass


def installed():
    # Keep the loaded version distinct from the version now on disk.
    on_disk = (PLUGIN / "VERSION").read_text(encoding="ascii").strip()
    index = json.loads((PLUGIN / "installed.json").read_text())
    version(on_disk)
    if index["version"] != on_disk:
        raise ValueError("VERSION and installed.json disagree")
    if _restart or on_disk != __version__:
        raise RestartRequired(_("Restart Enigma2."))
    return index


def check():
    installed()
    info = json.loads(fetch("version.json", 8192))
    if (info["repository"] != REPOSITORY or info["branch"] != "master" or
            info["url"] != RAW + "packages/" + filename(info["version"])):
        raise ValueError("Invalid master manifest")
    if info["package"] != PACKAGE or not re.fullmatch("[0-9a-f]{64}", info["sha256"]):
        raise ValueError("Invalid package metadata")
    if version(info["version"]) > version(__version__):
        return info


def verify(data, expected):
    if sha256(data).hexdigest() != expected or not data.startswith(b"!<arch>\n"):
        raise ValueError("Invalid IPK or SHA-256")


def member(name, data):
    header = f"{name+'/':16}{0:<12}{0:<6}{0:<6}{'100644':8}{len(data):<10}`\n"
    return header.encode("ascii") + data + (b"\n" if len(data) % 2 else b"")


def backup():
    # Rebuild an offline IPK from the installed files and original control archive.
    index = installed()
    files = index["files"]
    files["Plugins/Extensions/speedy_OAWeather/installed.json"] = None
    payload = BytesIO()
    with tarfile.open(fileobj=payload, mode="w:gz", format=tarfile.GNU_FORMAT) as tar:
        for relative, digest in files.items():
            path = BASE / relative
            if path.resolve() != path or ".." in Path(relative).parts or Path(relative).is_absolute():
                raise ValueError(relative)
            content = path.read_bytes()
            if digest is not None and sha256(content).hexdigest() != digest:
                raise ValueError("Modified installation: " + relative)
            entry = tarfile.TarInfo("./usr/lib/enigma2/python/" + relative)
            entry.size = len(content)
            entry.mode = 0o755 if relative.endswith("/installer.sh") else 0o644
            tar.addfile(entry, BytesIO(content))
    control = (PLUGIN / "control.tar.gz").read_bytes()
    data = (b"!<arch>\n" + member("debian-binary", b"2.0\n") +
            member("control.tar.gz", control) + member("data.tar.gz", payload.getvalue()))
    BACKUPS.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = BACKUPS / ("backup-" + sha256(data).hexdigest() + ".ipk")
    with tempfile.NamedTemporaryFile(dir=BACKUPS, delete=False) as tmp:
        tmp.write(data)
    saved = Path(tmp.name)
    try:
        verify(saved.read_bytes(), sha256(data).hexdigest())
        saved.replace(target)
    finally:
        saved.unlink(missing_ok=True)
    for old in BACKUPS.glob("backup-*.ipk"):
        if old != target:
            old.unlink()
    return target


def install(path, rollback=False):
    flags = ["--force-downgrade", "--force-reinstall"] if rollback else []
    subprocess.run(["opkg", *flags, "install", str(path)], check=True)


def restore():
    installed()
    _restore_backup()


def _restore_backup():
    path = max(BACKUPS.glob("backup-*.ipk"), key=lambda f: f.stat().st_mtime)
    verify(path.read_bytes(), path.stem[7:])
    install(path, rollback=True)


def update(info):
    installed()
    path = filename(info["version"])
    if version(info["version"]) <= version(__version__) or info["package"] != PACKAGE:
        raise ValueError("Not a newer version")
    data = fetch("packages/" + path, 32 * 1024 * 1024)
    verify(data, info["sha256"])
    with tempfile.TemporaryDirectory() as folder:
        ipk = Path(folder) / path
        ipk.write_bytes(data)
        verify(ipk.read_bytes(), info["sha256"])
        backup()
        try:
            install(ipk)
        except (OSError, subprocess.CalledProcessError):
            _restore_backup()
            return _("Update failed. Backup restored. Restart Enigma2.")
    return _("Installation complete. Restart Enigma2.")


def run(action, info=None):
    global _restart
    with _lock:
        if _restart:
            return _("Restart Enigma2.")
        if action == "check":
            try:
                return check() or _("No update available.")
            except HTTPError as error:
                if error.code == 404:
                    return _("No data available.")
                raise
        if action == "backup":
            backup()
            return _("Backup saved.")
        if action == "restore":
            restore()
            result = _("Backup restored. Restart Enigma2.")
        elif action == "update":
            result = update(info)
        else:
            raise ValueError(action)
        _restart = True
        return result


def menu(session, **kwargs):
    from Screens.ChoiceBox import ChoiceBox
    from Screens.MessageBox import MessageBox
    from twisted.internet.threads import deferToThread

    def done(result):
        if isinstance(result, dict):
            session.openWithCallback(lambda yes: start("update", result) if yes else None,
                                     MessageBox, _("Install version %s?") % result["version"],
                                     type=MessageBox.TYPE_YESNO, default=False)
        else:
            session.open(MessageBox, result, type=MessageBox.TYPE_INFO)

    def failed(error):
        if error.check(RestartRequired):
            return done(_("Restart Enigma2."))
        print("[speedy_OAWeather]", error.getErrorMessage())
        session.open(MessageBox, _("Operation failed. Check the log."), type=MessageBox.TYPE_ERROR)

    def start(action, info=None):
        deferToThread(run, action, info).addCallbacks(done, failed)

    def select(choice):
        if choice and choice[1] == "restore":
            session.openWithCallback(lambda yes: start("restore") if yes else None,
                                     MessageBox, _("Restore the last backup?"),
                                     type=MessageBox.TYPE_YESNO, default=False)
        elif choice:
            start(choice[1])

    choices = [(_("Check for updates"), "check"), (_("Create backup"), "backup"),
               (_("Restore backup"), "restore")]
    session.openWithCallback(select, ChoiceBox, title="speedy_OAWeather " + __version__, list=choices)

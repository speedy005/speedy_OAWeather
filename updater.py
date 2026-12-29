"""Install only versioned packages from the project's master branch."""
from hashlib import sha256
from io import BytesIO
import errno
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
        raise ValueError(_("Invalid version."))
    return tuple(map(int, value.split(".")))


def filename(value):
    version(value)
    return f"{PACKAGE}_{value}-r0_all.ipk"


def quiet(percent, message=""):
    pass


def fetch(path, limit, report=quiet):
    with urlopen(RAW + path, timeout=25) as response:
        if response.geturl() != RAW + path:
            raise ValueError(_("Unexpected download address."))
        size = response.headers.get("Content-Length", "")
        total = int(size) if size.isdigit() else 0
        if total > limit:
            raise ValueError(_("Invalid download size."))
        data = bytearray()
        while len(data) <= limit:
            chunk = response.read(min(65536, limit + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
            if total:
                report(min(39, 39 * len(data) // total))
        if total and len(data) != total:
            raise ValueError(_("Incomplete download."))
    if not data or len(data) > limit:
        raise ValueError(_("Invalid download size."))
    return bytes(data)


class RestartRequired(RuntimeError):
    pass


def installed():
    # Keep the loaded version distinct from the version now on disk.
    on_disk = (PLUGIN / "VERSION").read_text(encoding="ascii").strip()
    index = json.loads((PLUGIN / "installed.json").read_text())
    version(on_disk)
    if index["version"] != on_disk:
        raise ValueError(_("Invalid version.") + " VERSION / installed.json")
    if _restart or on_disk != __version__:
        raise RestartRequired(_("Restart Enigma2."))
    return index


def check():
    installed()
    info = json.loads(fetch("version.json", 8192))
    if not isinstance(info, dict) or not all(isinstance(info.get(k), str) for k in
            ("repository", "branch", "version", "url", "package", "sha256")):
        raise ValueError(_("Invalid update metadata."))
    if (info["repository"] != REPOSITORY or info["branch"] != "master" or
            info["url"] != RAW + "packages/" + filename(info["version"])):
        raise ValueError(_("Invalid update metadata."))
    if info["package"] != PACKAGE or not re.fullmatch("[0-9a-f]{64}", info["sha256"]):
        raise ValueError(_("Invalid update metadata."))
    if version(info["version"]) > version(__version__):
        return info


def verify(data, expected):
    if sha256(data).hexdigest() != expected or not data.startswith(b"!<arch>\n"):
        raise ValueError(_("Invalid package or SHA-256 checksum."))


def member(name, data):
    header = f"{name+'/':16}{0:<12}{0:<6}{0:<6}{'100644':8}{len(data):<10}`\n"
    return header.encode("ascii") + data + (b"\n" if len(data) % 2 else b"")


def backup(report=quiet):
    # Rebuild an offline IPK from the installed files and original control archive.
    index = installed()
    files = index["files"]
    files["Plugins/Extensions/speedy_OAWeather/installed.json"] = None
    payload = BytesIO()
    with tarfile.open(fileobj=payload, mode="w:gz", format=tarfile.GNU_FORMAT) as tar:
        for count, (relative, digest) in enumerate(files.items(), 1):
            path = BASE / relative
            if path.resolve() != path or ".." in Path(relative).parts or Path(relative).is_absolute():
                raise ValueError(_("Modified file: %s") % relative)
            content = path.read_bytes()
            if digest is not None and sha256(content).hexdigest() != digest:
                raise ValueError(_("Modified file: %s") % relative)
            entry = tarfile.TarInfo("./usr/lib/enigma2/python/" + relative)
            entry.size = len(content)
            entry.mode = 0o755 if relative.endswith("/installer.sh") else 0o644
            tar.addfile(entry, BytesIO(content))
            report(50 + 24 * count // len(files))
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


def install(path, rollback=False, report=quiet):
    flags = ["--force-downgrade", "--force-reinstall"] if rollback else []
    command = ["opkg", *flags, "install", str(path)]
    tail = []
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, errors="replace", bufsize=1) as proc:
        for line in proc.stdout:
            line = line.strip()[:500]
            if line:
                tail = (tail + [line])[-4:]
                report(None, line)
        code = proc.wait()
    if code:
        raise subprocess.CalledProcessError(code, command, output="\n".join(tail))


def restore():
    installed()
    _restore_backup()


def _restore_backup(report=quiet):
    path = max(BACKUPS.glob("backup-*.ipk"), key=lambda f: f.stat().st_mtime, default=None)
    if path is None:
        raise FileNotFoundError(_("No backup found."))
    verify(path.read_bytes(), path.stem[7:])
    install(path, rollback=True, report=report)


def error_text(error):
    if isinstance(error, subprocess.CalledProcessError):
        return "opkg (%s)\n%s" % (error.returncode, error.output or str(error))
    if isinstance(error, OSError) and error.errno == errno.ENOSPC:
        return _("Not enough free space.") + " " + str(error.filename or "")
    if isinstance(error, HTTPError):
        return "HTTP %s: %s" % (error.code, error.reason)
    return str(error) or type(error).__name__


def confirm_version(expected):
    marker = (PLUGIN / "VERSION").read_text(encoding="ascii").strip()
    index = json.loads((PLUGIN / "installed.json").read_text())
    if not isinstance(index, dict) or marker != expected or index.get("version") != expected:
        raise ValueError("VERSION / installed.json: " + expected)
    if not isinstance(index.get("files"), dict) or not index["files"]:
        raise ValueError(_("Invalid update metadata.") + " installed.json")
    for relative, digest in index["files"].items():
        path = BASE / relative
        if (path.resolve() != path or ".." in Path(relative).parts or Path(relative).is_absolute()
                or sha256(path.read_bytes()).hexdigest() != digest):
            raise ValueError(_("Modified file: %s") % relative)


def update(info, report=quiet):
    installed()
    path = filename(info["version"])
    if version(info["version"]) <= version(__version__) or info["package"] != PACKAGE:
        raise ValueError(_("Invalid version."))
    report(0, _("Download"))
    data = fetch("packages/" + path, 32 * 1024 * 1024, report)
    report(40, _("Checksum verification"))
    verify(data, info["sha256"])
    with tempfile.TemporaryDirectory() as folder:
        ipk = Path(folder) / path
        ipk.write_bytes(data)
        verify(ipk.read_bytes(), info["sha256"])
        report(50, _("Backup"))
        backup(report)
        report(75, _("Installation"))
        try:
            install(ipk, report=report)
            report(95, _("Checking installed files"))
            confirm_version(info["version"])
        except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
            reason = error_text(error)
            report(None, reason)
            report(95, _("Restore backup"))
            try:
                _restore_backup(report)
                confirm_version(__version__)
            except Exception as rollback:
                raise RuntimeError(reason + "\n" + _("Rollback failed: %s") % error_text(rollback)) from rollback
            return _("Update failed. Backup restored. Restart Enigma2.") + "\n" + reason
    report(100)
    return _("Installation complete. Restart Enigma2.")


def run(action, info=None, report=quiet):
    global _restart
    with _lock:
        if _restart:
            return _("Restart Enigma2.")
        if action == "check":
            return check() or _("No update available.")
        if action == "backup":
            backup()
            return _("Backup saved.")
        if action == "restore":
            restore()
            result = _("Backup restored. Restart Enigma2.")
        elif action == "update":
            result = update(info, report)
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
        detail = error_text(error.value) or _("Operation failed. Check the log.")
        session.open(MessageBox, _("Update error: %s") % detail, type=MessageBox.TYPE_ERROR)

    def start(action, info=None):
        if action == "update":
            session.open(progress_screen(), info)
            return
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


def progress_screen():
    # Keep GUI imports out of the package checker and background worker.
    from Components.ActionMap import ActionMap
    from Components.Label import Label
    from Components.ProgressBar import ProgressBar
    from Components.ScrollLabel import ScrollLabel
    from Screens.MessageBox import MessageBox
    from Screens.Screen import Screen
    from Screens.Standby import TryQuitMainloop
    from twisted.internet import reactor
    from twisted.internet.threads import deferToThread

    class Installation(Screen):
        skin = """
        <screen name="speedy_OAWeatherInstallation" position="center,center" size="860,490" backgroundColor="#101D30">
            <widget name="step" position="28,20" size="674,46" font="Regular;30" foregroundColor="#FFFFFF" backgroundColor="#101D30" valign="center" />
            <widget name="percent" position="702,20" size="130,46" font="Regular;32" foregroundColor="#70D9FF" backgroundColor="#101D30" halign="right" valign="center" />
            <widget name="bar" position="28,77" size="804,16" foregroundColor="#48C9FF" backgroundColor="#30455E" borderWidth="0" />
            <widget name="heading" position="28,117" size="804,36" font="Regular;24" foregroundColor="#89DBFF" backgroundColor="#101D30" />
            <widget name="log" position="28,160" size="804,254" font="Regular;21" foregroundColor="#FFFFFF" backgroundColor="#101D30" />
            <widget name="hint" position="28,433" size="804,36" font="Regular;21" foregroundColor="#C5E5FF" backgroundColor="#101D30" halign="center" />
        </screen>"""

        def __init__(self, session, info):
            Screen.__init__(self, session)
            self.setTitle("speedy_OAWeather  ·  " + _("Update") + "  " + info["version"])
            self.install_info = info
            self.running = True
            self.lines = []
            self.percent = 0
            self["step"] = Label(_("Download"))
            self["percent"] = Label("0 %")
            self["bar"] = ProgressBar()
            self["heading"] = Label(_("Installation log"))
            self["log"] = ScrollLabel("")
            self["hint"] = Label(_("Please wait. Do not switch off the receiver."))
            self["actions"] = ActionMap(["OkCancelActions", "DirectionActions"], {
                "cancel": self.dismiss, "ok": self.dismiss,
                "up": self["log"].pageUp, "down": self["log"].pageDown
            }, -1)
            self.onLayoutFinish.append(self.start)

        def start(self):
            if self.install_info is None:
                return
            info, self.install_info = self.install_info, None
            def notify(value, line=""):
                reactor.callFromThread(self.display, value, line)
            deferToThread(run, "update", info, notify).addCallbacks(self.done, self.failed)

        def display(self, value, line=""):
            if not self.running:
                return
            if value is not None:
                self.percent = value
                self["bar"].setValue(value)
                self["percent"].setText("%d %%" % value)
                if line:
                    self["step"].setText(line)
            if line:
                self.lines = (self.lines + [line])[-160:]
                self["log"].setText("\n".join(self.lines))
                self["log"].lastPage()

        def dismiss(self):
            if not self.running:
                self.close()

        def finish(self, text):
            self.display(None, text)
            self.running = False
            self["hint"].setText(_("OK to close"))

        def done(self, text):
            if self.percent != 100:
                self.problem(text)
                return
            self["step"].setText(_("Installation complete"))
            self.finish(text)
            self.session.openWithCallback(self.restart, MessageBox,
                _("Installation successful. Would you like to restart the GUI now?"),
                type=MessageBox.TYPE_YESNO, default=False)

        def restart(self, yes):
            if yes is True:
                self.session.open(TryQuitMainloop, 3)

        def problem(self, detail):
            self["step"].setText(_("Installation failed"))
            self.finish(detail)
            print("[speedy_OAWeather]", detail)
            self.session.open(MessageBox, detail, type=MessageBox.TYPE_ERROR)

        def failed(self, failure):
            self.problem(self["step"].getText() + "\n" + error_text(failure.value))

    return Installation

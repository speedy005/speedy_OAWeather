#!/bin/sh
# speedy_OAWeather: standalone installer for Enigma2. No plugin import needed.
set -eu
umask 077
case "${1:-install}" in
    -h|--help) echo "sh installer.sh [install|check|backup|restore]"; exit 0 ;;
esac
command -v python3 >/dev/null 2>&1 || { echo "Fehler: Python 3.8+ fehlt / Python 3.8+ required." >&2; exit 1; }
python3 -I -c 'import sys; sys.exit(sys.version_info < (3, 8))' || {
    echo "Fehler: Python 3.8+ erforderlich / Python 3.8+ required." >&2
    exit 1
}
exec python3 -I -B - "$@" <<'PYTHON'
import os
import sys
import tempfile
import logging

fd, log = tempfile.mkstemp(prefix="speedy_OAWeather-", suffix=".log", dir="/tmp")
os.close(fd)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                    handlers=[logging.FileHandler(log, encoding="utf-8"), logging.StreamHandler()])
logging.info("Protokoll / Log: %s", log)
try:
    import fcntl
    import hashlib
    import io
    import json
    from pathlib import Path
    import re
    import shutil
    import subprocess
    import tarfile
    import urllib.request
except ImportError as exc:
    logging.error("Python-Modul fehlt / Missing Python module: %s", exc)
    sys.exit(1)

NAME = "speedy_OAWeather"
PKG = "enigma2-plugin-extensions-speedy-oaweather"
REPO = "https://github.com/speedy005/speedy_OAWeather"
RAW = "https://raw.githubusercontent.com/speedy005/speedy_OAWeather/master/"
BASE = Path("/usr/lib/enigma2/python")
PLUGIN = BASE / "Plugins/Extensions" / NAME
CONFIG = Path("/etc/enigma2")
BACKUPS = CONFIG / "speedy_OAWeather-backups"
TMP = Path("/tmp")
MIB = 1024 * 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def version(value):
    if not isinstance(value, str) or not re.fullmatch(r"(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}", value):
        raise ValueError("Ungültige Version / Invalid version")
    return tuple(map(int, value.split(".")))


def download(relative, limit):
    url = RAW + relative
    logging.info("Download: %s", url)
    with urllib.request.urlopen(url, timeout=30) as reply:
        if reply.geturl() != url:
            raise ValueError("Unerwartete Weiterleitung / Unexpected redirect")
        data = reply.read(limit + 1)
    if not 0 < len(data) <= limit:
        raise ValueError("Ungültige Downloadgröße / Invalid download size")
    return data


def manifest():
    info = json.loads(download("version.json", 16384))
    v = info["version"]
    version(v)
    filename = f"{PKG}_{v}-r0_all.ipk"
    if (info["package"] != PKG or info["repository"] != REPO or info["branch"] != "master"
            or info["url"] != RAW + "packages/" + filename
            or not re.fullmatch("[0-9a-f]{64}", info["sha256"])):
        raise ValueError("Ungültige version.json / Invalid master manifest")
    return info, filename


def free_space(*requests):
    # /tmp, flash and the backup folder can share a filesystem.
    volumes = {}
    for folder, size in requests:
        device = folder.stat().st_dev
        total = volumes.get(device, 0) + size
        volumes[device] = total
        free = shutil.disk_usage(folder).free
        logging.info("%s: %d KiB frei / free, %d KiB benötigt / required", folder, free//1024, total//1024)
        if free < total:
            raise OSError("Zu wenig Speicherplatz / Insufficient space: " + str(folder))


def local():
    path = PLUGIN / "installed.json"
    if not path.is_file():
        if PLUGIN.exists() and any(PLUGIN.iterdir()):
            raise RuntimeError("Installation ohne Paketindex / Missing installed.json")
        return None
    info = json.loads(path.read_text())
    version(info["version"])
    marker = PLUGIN / "VERSION"
    if marker.exists() and marker.read_text().strip() != info["version"]:
        raise RuntimeError("Versionskonflikt / VERSION and installed.json disagree")
    return info


def files(info):
    allowed = {"Components/Sources/speedy_OAWeather.py", "Components/Converter/speedy_OAWeather.py",
               "Components/Renderer/speedy_OAWeatherPixmap.py"}
    if not allowed.issubset(info["files"]):
        raise ValueError("Unvollständiger Paketindex / Incomplete package index")
    for relative, expected in info["files"].items():
        path = BASE / relative
        if (relative not in allowed and not relative.startswith("Plugins/Extensions/" + NAME + "/")) or path.resolve() != path:
            raise ValueError("Ungültiger Paketpfad / Invalid package path: " + relative)
        data = path.read_bytes()
        if digest(data) != expected:
            raise ValueError("Geänderte Datei / Modified file: " + relative)
        yield relative, data
    yield "Plugins/Extensions/" + NAME + "/installed.json", (PLUGIN / "installed.json").read_bytes()


def member(name, data):
    header = f"{name+'/':16}{0:<12}{0:<6}{0:<6}{'100644':8}{len(data):<10}`\n"
    return header.encode("ascii") + data + (b"\n" if len(data) % 2 else b"")


def verify(data, expected):
    if digest(data) != expected or not data.startswith(b"!<arch>\n"):
        raise ValueError("SHA-256 oder IPK ungültig / SHA-256 or IPK invalid")


def backup(info):
    if not info:
        raise RuntimeError("Keine Installation / No installation to back up")
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w:gz", format=tarfile.GNU_FORMAT) as tar:
        for relative, data in files(info):
            entry = tarfile.TarInfo("./usr/lib/enigma2/python/" + relative)
            entry.size = len(data)
            entry.mode = 0o755 if relative.endswith("/installer.sh") else 0o644
            tar.addfile(entry, io.BytesIO(data))
    data = (b"!<arch>\n" + member("debian-binary", b"2.0\n")
            + member("control.tar.gz", (PLUGIN / "control.tar.gz").read_bytes())
            + member("data.tar.gz", stream.getvalue()))
    BACKUPS.mkdir(mode=0o700, exist_ok=True)
    free_space((BACKUPS, len(data) + MIB))
    target = BACKUPS / ("backup-" + digest(data) + ".ipk")
    with tempfile.TemporaryDirectory(dir=BACKUPS) as folder:
        tmp = Path(folder) / target.name
        tmp.write_bytes(data)
        verify(tmp.read_bytes(), digest(data))
        tmp.replace(target)
    for old in BACKUPS.glob("backup-*.ipk"):
        if old != target:
            old.unlink()
    logging.info("Sicherung / Backup: %s", target)
    return target


def apply(path, rollback=False, expected=None):
    flags = ["--force-downgrade", "--force-reinstall"] if rollback else []
    result = subprocess.run(["opkg", *flags, "install", str(path)], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, errors="replace")
    logging.info("opkg: %s", result.stdout.strip())
    result.check_returncode()
    info = local()
    if not info or (expected and info["version"] != expected):
        raise RuntimeError("Paketversion nicht bestätigt / Installed version mismatch")
    for _ in files(info):
        pass
    logging.info("%s %s installiert / installed. Enigma2 neu starten / Restart Enigma2.", NAME, info["version"])


def restore(path=None, expected=None):
    if path is None:
        path = max(BACKUPS.glob("backup-*.ipk"), key=lambda f: f.stat().st_mtime, default=None)
    if not path or path.is_symlink():
        raise RuntimeError("Keine Sicherung gefunden / No backup found")
    verify(path.read_bytes(), path.stem[7:])
    free_space((BASE, 8*MIB), (TMP, 4*MIB))
    logging.info("Wiederherstellung / Restore: %s", path)
    apply(path, True, expected)


def run(action):
    if action == "restore":
        restore()
        return
    old = local()
    if action == "backup":
        backup(old)
        return
    info, filename = manifest()
    logging.info("Lokal / local: %s, master: %s", old["version"] if old else "-", info["version"])
    if old and version(old["version"]) >= version(info["version"]):
        logging.info("Keine neuere Version / No newer version.")
        return
    if action == "check":
        logging.info("Installation verfügbar / Installation available.")
        return
    free_space((BASE, 8*MIB), (TMP, 4*MIB), (CONFIG, 4*MIB if old else 0))
    data = download("packages/" + filename, 32*MIB)
    verify(data, info["sha256"])
    free_space((BASE, max(8*MIB, 3*len(data))), (TMP, len(data)+4*MIB), (CONFIG, 4*MIB if old else 0))
    with tempfile.TemporaryDirectory(dir=TMP) as folder:
        ipk = Path(folder) / filename
        ipk.write_bytes(data)
        verify(ipk.read_bytes(), info["sha256"])
        logging.info("SHA-256 OK: %s", info["sha256"])
        saved = backup(old) if old else None
        try:
            apply(ipk, expected=info["version"])
        except Exception as exc:
            logging.error("Installation fehlgeschlagen / Installation failed: %s", exc)
            if saved:
                restore(saved, old["version"])
            raise


def main():
    if len(sys.argv) > 2 or sys.argv[1:] not in ([], ["install"], ["check"], ["backup"], ["restore"]):
        raise ValueError("sh installer.sh [install|check|backup|restore]")
    action = sys.argv[1] if len(sys.argv) > 1 else "install"
    if action != "check" and os.geteuid() != 0:
        raise PermissionError("Root-Rechte erforderlich / Run as root")
    if action in ("install", "restore") and not shutil.which("opkg"):
        raise RuntimeError("opkg fehlt / opkg not found")
    if not BASE.is_dir() or not CONFIG.is_dir():
        raise RuntimeError("Enigma2-Verzeichnisse fehlen / Enigma2 directories missing")
    if action == "install" and not any((BASE / "Tools" / file).is_file() for file in ("Weatherinfo.py", "Weatherinfo.pyc")):
        raise RuntimeError("Tools.Weatherinfo fehlt / missing Tools.Weatherinfo")
    if action == "check":
        return run(action)
    with (CONFIG / ".speedy_OAWeather-installer.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Installer läuft bereits / Installer already running")
        run(action)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        logging.error("Fehler / Error: %s. Log: %s", exc, log)
        sys.exit(1)
PYTHON

"""Exercise the shell entry point with a local master mirror and a simulated opkg."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile

project = Path(__file__).resolve().parents[1]
release = project / (project / "VERSION").read_text().strip()
installer = release / "installer.sh"
source = installer.read_text()
assert source == (project / "installer.sh").read_text()
subprocess.run(["sh", "-n", installer], check=True)
subprocess.run(["sh", installer, "--help"], check=True)
compile(source.split("<<'PYTHON'\n", 1)[1].split("\nPYTHON\n")[0], str(installer), "exec")
with tempfile.TemporaryDirectory() as work:
    root = Path(work)
    # Exercise shell preflight without relying on another Python installation.
    unavailable = dict(os.environ, PATH=work)
    for reason in ("missing", "old"):
        if reason == "old":
            stub = root / "python3"
            stub.write_text("#!/bin/sh\nexit 1\n")
            stub.chmod(0o755)
        result = subprocess.run(["/bin/sh", installer, "check"], env=unavailable, capture_output=True)
        assert result.returncode and b"Python 3.8+" in result.stderr
    stub.unlink()
    config = root / "etc/enigma2"
    config.mkdir(parents=True)
    base = root / "usr/lib/enigma2/python"
    plugin = base / "Plugins/Extensions/speedy_OAWeather"
    (base / "Tools").mkdir(parents=True)
    (base / "Tools/Weatherinfo.py").touch()
    tmp = root / "tmp"
    tmp.mkdir()
    repo = root / "master"
    for version in ("2.4.1", "2.4.2", "2.4.3", "2.4.4", "2.4.5", "2.4.6", release.name):
        with zipfile.ZipFile(next((project / version).glob("*GitHub*.zip"))) as archive:
            archive.extractall(repo)
    assert (repo / "installer.sh").read_bytes() == installer.read_bytes()
    info = json.loads((repo / "version.json").read_text())
    url = "https://raw.githubusercontent.com/speedy005/speedy_OAWeather/master/"
    assert info["url"] == url + "packages/" + next(release.glob("*.ipk")).name
    originals = {"settings": b"config.plugins.speedy_OAWeather.enabled=true\n",
                 "speedy_OAWeather_fav.dat": b"favorites", "speedy_OAWeather.dat": b"cache"}
    for key, value in originals.items():
        (config / key).write_bytes(value)
    tool = root / "opkg"
    tool.write_text("""#!/bin/sh
set -eu
echo "$*" >> "$TEST_ROOT/calls"
case "$*" in
    "install "*) ipk=$2 ;;
    "--force-downgrade --force-reinstall install "*) ipk=$4 ;;
    *) exit 91 ;;
esac
dpkg-deb -x "$ipk" "$TEST_ROOT"
if [ "$MODE" = failure ] && [ "$1" = install ]; then exit 13; fi
""")
    tool.chmod(0o755)
    # Only the disposable test copy has a redirected root and fake network.
    script = root / "sandbox.sh"
    sandbox = source.replace('"/tmp"', repr(str(tmp))).replace('"/etc/enigma2"', repr(str(config)))
    sandbox = sandbox.replace('"/usr/lib/enigma2/python"', repr(str(base)))
    patch = '''
os.geteuid = lambda: 0
def fixture(url, timeout):
    prefix = "https://raw.githubusercontent.com/speedy005/speedy_OAWeather/master/"
    assert url.startswith(prefix)
    mode = os.environ["MODE"]
    if mode == "offline":
        raise RuntimeError("Unexpected network access")
    data = (Path(os.environ["TEST_ROOT"]) / "master" / url[len(prefix):]).read_bytes()
    if mode == "bad-hash" and url.endswith(".ipk"):
        data += b"broken"
    if mode == "bad-branch" and url.endswith(".json"):
        data = json.dumps(dict(json.loads(data), branch="other")).encode()
    response = io.BytesIO(data)
    response.geturl = lambda: url
    return response
urllib.request.urlopen = fixture
if os.environ["MODE"] == "full":
    shutil.disk_usage = lambda _: type("Usage", (), {"free": 1})
'''
    script.write_text(sandbox.replace('if __name__ == "__main__":', patch + '\nif __name__ == "__main__":'))
    env = dict(os.environ, TEST_ROOT=work, PATH=work + ":" + os.environ["PATH"])
    def invoke(action, mode="", error=None):
        result = subprocess.run(["sh", script, action], env=dict(env, MODE=mode), text=True, capture_output=True)
        assert bool(result.returncode) == bool(error), result.stderr
        if error:
            assert error in result.stderr, result.stderr
            assert any(error in log.read_text() for log in tmp.glob("*.log"))
        for key, value in originals.items():
            assert (config / key).read_bytes() == value
        return result.stderr

    invoke("check")
    invoke("install", "full", "Insufficient space")
    invoke("install", "bad-hash", "SHA-256")
    invoke("install", "bad-branch", "Invalid master manifest")
    invoke("restore", "offline", "No backup")
    assert not (root / "calls").exists()
    invoke("install")
    assert (plugin / "VERSION").read_text().strip() == release.name
    assert (plugin / "installer.sh").read_bytes() == installer.read_bytes()
    assert os.access(plugin / "installer.sh", os.X_OK)
    assert "No newer version" in invoke("install")
    assert len((root / "calls").read_text().splitlines()) == 1
    invoke("backup", "offline")
    invoke("restore", "offline")
    assert os.access(plugin / "installer.sh", os.X_OK)
    old = next((repo / "packages").glob("*_2.4.6-r0_all.ipk"))
    subprocess.run(["dpkg-deb", "-x", old, root], check=True)
    invoke("install", "failure", "Installation failed")
    assert (plugin / "VERSION").read_text().strip() == "2.4.6"
    invoke("install")
    assert (plugin / "VERSION").read_text().strip() == release.name
    invoke("restore", "offline")
    assert (plugin / "VERSION").read_text().strip() == "2.4.6"
    saved = next((config / "speedy_OAWeather-backups").glob("backup-*.ipk"))
    saved.write_bytes(b"bad")
    invoke("restore", "offline", "SHA-256")
    assert not list(tmp.glob("tmp*"))
    print("Installer OK: preflight, hashes, install, upgrade, failure recovery, offline restore and user data")

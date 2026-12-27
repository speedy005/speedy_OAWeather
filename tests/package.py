"""Test package lifecycle in a private root, with simulated receiver dependencies."""
from pathlib import Path
import hashlib
import importlib.util
import types
import json
from unittest.mock import patch
import shutil
import subprocess
import sys
import tempfile
import zipfile


def snapshot(folder):
    return {p.relative_to(folder): hashlib.sha256(p.read_bytes()).digest()
            for p in folder.rglob("*") if p.is_file()}


project = Path(__file__).resolve().parents[1]
other = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None
baseline = project / "2.4.1/speedy_OAWeather-2.4.1-GitHub.zip"
release = project / "2.4.2"
package = "enigma2-plugin-extensions-speedy-oaweather"
with tempfile.TemporaryDirectory() as work:
    repo = Path(work) / "repo"
    with zipfile.ZipFile(baseline) as archive:
        archive.extractall(repo)
    ipk = repo / "packages" / (package + "_2.4.1-r0_all.ipk")
    root = Path(work) / "receiver"
    db = root / "var/lib/dpkg"
    db.mkdir(parents=True)
    (db / "status").write_text("".join(
        f"Package: {dep}\nStatus: install ok installed\nArchitecture: all\nVersion: 3.12\n"
        "Maintainer: Test\nDescription: simulated dependency\n\n"
        for dep in ("enigma2", "python3-core", "python3-twisted-core")))
    base = root / "usr/lib/enigma2/python"
    extensions = base / "Plugins/Extensions"
    target = extensions / "speedy_OAWeather"
    if other is None:
        other = Path(work) / "other"
        other.mkdir()
        (other / "plugin.py").write_text("# sibling plugin")
    shutil.copytree(other, extensions / "speedy_TheWeather")
    for folder in ("Converter", "Renderer"):
        dest = base / "Components" / folder
        dest.mkdir(parents=True)
        for file in (other / folder.lower()).glob("*.py"):
            shutil.copyfile(file, dest / file.name)
    # The unprivileged test root cannot represent uid 0. Repack a test
    # copy with local ownership, then verify its files against the actual IPK.
    raw = Path(work) / "raw"
    subprocess.run(["dpkg-deb", "-R", ipk, raw], check=True)
    test_ipk = Path(work) / ipk.name
    subprocess.run(["dpkg-deb", "-Zgzip", "--build", raw, test_ipk], check=True)
    (db / "info").mkdir()
    for dep in ("enigma2", "python3-core", "python3-twisted-core"):
        (db / "info" / (dep + ".list")).touch()
    manager = ["dpkg", "--log=" + work + "/dpkg.log", "--root=" + str(root), "--force-not-root", "--force-script-chrootless"]
    failed = subprocess.run(manager + ["-i", test_ipk], capture_output=True, text=True)
    assert failed.returncode and "Tools.Weatherinfo" in failed.stderr and not target.exists(), failed
    tools = base / "Tools"
    tools.mkdir()
    (tools / "Weatherinfo.py").touch()
    before = snapshot(base)
    repo = Path(work) / "repo"
    with zipfile.ZipFile(next(release.glob("*GitHub-Update.zip"))) as archive:
        for path in archive.namelist():
            assert not (repo / path).exists() or archive.read(path) != (repo / path).read_bytes(), path
        assert archive.testzip() is None
        assert all("optional" not in p.split("/") for p in archive.namelist())
        archive.extractall(repo)
    subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=repo, check=True)
    metadata = json.loads((repo / "version.json").read_text())
    url = "https://raw.githubusercontent.com/speedy005/speedy_OAWeather/master/"
    assert metadata["branch"] == "master" and metadata["version"] == "2.4.2"
    assert metadata["url"] == url + "packages/" + package + "_2.4.2-r0_all.ipk"
    new_ipk = next(release.glob("*.ipk"))
    assert new_ipk.read_bytes() == (repo / "packages" / new_ipk.name).read_bytes()
    payload = snapshot(raw / "usr/lib/enigma2/python")
    assert len(payload) == 119 and before.keys().isdisjoint(payload)
    assert not any("optional" in p.parts for p in payload)
    settings = root / "etc/enigma2"
    settings.mkdir(parents=True)
    for filename in ("settings", "speedy_OAWeather.dat", "speedy_OAWeather_fav.dat"):
        (settings / filename).write_text("user data")
    saved = snapshot(settings)

    def simulate_install(path, rollback=False):
        with tempfile.TemporaryDirectory() as stage:
            tree = Path(stage) / "raw"
            copy = Path(stage) / path.name
            subprocess.run(["dpkg-deb", "-R", path, tree], check=True)
            subprocess.run(["dpkg-deb", "-Zgzip", "--build", tree, copy], check=True)
            subprocess.run(manager + ["-i", copy], check=True)
            assert snapshot(base) == {**before, **snapshot(tree / "usr/lib/enigma2/python")}

    def load_updater(expected):
        assert f'__version__ = "{expected}"' in (target / "__init__.py").read_text()
        if expected == "2.4.2":
            subprocess.run([sys.executable, project / "tests/smoke.py", target], check=True)
        pkg = types.ModuleType("fixture")
        pkg.__version__ = expected
        pkg._ = str
        sys.modules["fixture"] = pkg
        spec = importlib.util.spec_from_file_location("fixture.updater", target / "updater.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        assert module.RAW == url
        module.BACKUPS = settings / "speedy_OAWeather-backups"
        module.install = simulate_install
        module.fetch = lambda relative, limit: (repo / relative).read_bytes()
        return module

    sys.dont_write_bytecode = True
    for _ in range(2):
        subprocess.run(manager + ["-i", test_ipk], check=True)
        assert snapshot(base) == {**before, **payload}
    u = load_updater("2.4.1")
    assert u.check() == metadata and u.version("2.4.10") > u.version("2.4.9")
    with patch.object(u, "fetch", side_effect=u.HTTPError(url, 404, "Not Found", {}, None)):
        assert u.run("check") == "No data available."
    for bad in (dict(metadata, branch="other"), dict(metadata, url="invalid"), dict(metadata, version="x")):
        with patch.object(u, "fetch", return_value=json.dumps(bad).encode()):
            try:
                u.check()
            except ValueError:
                continue
            raise AssertionError(bad)
    with patch.object(u, "fetch", side_effect=FileNotFoundError):
        try:
            u.check()
        except FileNotFoundError:
            pass
        else:
            raise AssertionError("Missing version accepted")
    try:
        u.update(dict(metadata, sha256="0" * 64))
    except ValueError:
        assert not u.BACKUPS.exists()
    else:
        raise AssertionError("Invalid hash accepted")
    def fail_install(path, rollback=False):
        if not rollback:
            raise subprocess.CalledProcessError(1, "opkg")
        simulate_install(path, True)
    with patch.object(u, "install", fail_install):
        assert "failed" in u.update(metadata)
        assert snapshot(base) == {**before, **payload}
    u.run("update", metadata)
    v = load_updater("2.4.2")
    assert v.check() is None
    v.run("restore")
    assert snapshot(base) == {**before, **payload}
    backup = next(v.BACKUPS.glob("*.ipk"))
    backup.write_bytes(b"corrupt")
    try:
        v.restore()
    except ValueError:
        pass
    else:
        raise AssertionError("Corrupt backup accepted")
    subprocess.run(manager + ["--remove", package], check=True)
    assert snapshot(base) == before and not target.exists()
    assert saved.items() <= snapshot(settings).items()
    print("OK: installation, master metadata, integrity, failed update, upgrade, restore, removal")

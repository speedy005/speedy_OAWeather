"""Test package lifecycle in a private root, with simulated receiver dependencies."""
from pathlib import Path
import hashlib
import py_compile
from importlib.machinery import SourceFileLoader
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
current = (project / "VERSION").read_text().strip()
release = project / current
package = "enigma2-plugin-extensions-speedy-oaweather"
with tempfile.TemporaryDirectory() as work:
    repo = Path(work) / "repo"
    with zipfile.ZipFile(baseline) as archive:
        archive.extractall(repo)
    with zipfile.ZipFile(project / "2.4.2/speedy_OAWeather-2.4.2-GitHub-Update.zip") as archive:
        archive.extractall(repo)
    subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=repo, check=True)
    with zipfile.ZipFile(project / "2.4.3/speedy_OAWeather-2.4.3-GitHub-Update.zip") as archive:
        archive.extractall(repo)
    subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=repo, check=True)
    old_smoke = Path(work) / "smoke245.py"
    with zipfile.ZipFile(project / "2.4.4/speedy_OAWeather-2.4.4-GitHub-Update.zip") as archive:
        archive.extractall(repo)
    subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=repo, check=True)
    with zipfile.ZipFile(project / "2.4.5/speedy_OAWeather-2.4.5-GitHub-Update.zip") as archive:
        archive.extractall(repo)
    subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=repo, check=True)
    shutil.copyfile(repo / "tests/smoke.py", old_smoke)
    ipk = repo / "packages" / (package + "_2.4.5-r0_all.ipk")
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
    foreign = base / "Components/Converter/__pycache__/speedy_TheWeather.cpython-311.pyc"
    foreign.parent.mkdir(parents=True)
    foreign.write_bytes(b"untouched")
    before = snapshot(base)
    repo = Path(work) / "repo"
    with zipfile.ZipFile(next(release.glob("*GitHub-Update.zip"))) as archive:
        # Only the known gaps in GitHub master may duplicate local baseline files.
        repairs = {".gitattributes", ".gitignore", "packaging/cache-cleanup", "__init__.py"}
        repeated = {path for path in archive.namelist()
                    if (repo / path).exists() and archive.read(path) == (repo / path).read_bytes()}
        assert repeated == (repairs if current == "2.4.6" else set()), repeated
        if current == "2.4.6":
            assert archive.read("speedy_OAWeather.png") == (project / "speedy_OAWeather.png").read_bytes()
        assert archive.testzip() is None
        assert all("optional" not in p.split("/") for p in archive.namelist())
        archive.extractall(repo)
    subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=repo, check=True)
    metadata = json.loads((repo / "version.json").read_text())
    url = "https://raw.githubusercontent.com/speedy005/speedy_OAWeather/master/"
    assert metadata["branch"] == "master" and metadata["version"] == current
    assert metadata["url"] == url + "packages/" + package + f"_{current}-r0_all.ipk"
    new_ipk = next(release.glob("*.ipk"))
    assert new_ipk.read_bytes() == (repo / "packages" / new_ipk.name).read_bytes()
    payload = snapshot(raw / "usr/lib/enigma2/python")
    assert len(payload) == 122 and before.keys().isdisjoint(payload)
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
        assert json.loads((target / "installed.json").read_text())["version"] == expected
        assert (target / "VERSION").read_text().strip() == expected
        subprocess.run([sys.executable, project / "tests/smoke.py" if expected == current else old_smoke, target], check=True)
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
    u = load_updater("2.4.5")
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
    # Recreate the timestamp/size collision using the original 2.4.0 package.
    original = project / "2.4.0" / (package + "_2.4.0-r0_all.ipk")
    init = target / "__init__.py"
    if original.exists():
        history = Path(work) / "old-cache"
        old_init = history / init.relative_to(root)
        subprocess.run(["dpkg-deb", "-x", original, history], check=True)
        py_compile.compile(str(old_init), doraise=True, invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP)
        old_ipk = repo / "packages" / (package + "_2.4.1-r0_all.ipk")
        subprocess.run(["dpkg-deb", "-x", old_ipk, history], check=True)
        assert '2.4.1' in old_init.read_text()
        assert '2.4.0' in SourceFileLoader("old", str(old_init)).get_code("old").co_consts
        print("Reproduced stale 2.4.0 bytecode with 2.4.1 on disk")

    def seed_caches():
        for path in [init, target / "updater.py", target / "plugin.py",
                     base / "Components/Converter/speedy_OAWeather.py",
                     base / "Components/Sources/speedy_OAWeather.py",
                     base / "Components/Renderer/speedy_OAWeatherPixmap.py"]:
            path.with_suffix(".pyc").write_bytes(b"stale")
            cached = path.parent / "__pycache__" / (path.stem + ".cpython-311.opt-1.pyc")
            cached.parent.mkdir(exist_ok=True)
            cached.write_bytes(b"stale")

    seed_caches()
    simulate_install(new_ipk)
    assert foreign.read_bytes() == b"untouched"
    assert subprocess.check_output(["dpkg-deb", "-f", new_ipk, "Version"], text=True).strip() == current + "-r0"
    v = load_updater(current)
    assert v.check() is None
    with patch.object(v, "__version__", "2.4.0"):
        for operation in (v.check, v.backup, v.restore):
            try:
                operation()
            except v.RestartRequired:
                continue
            raise AssertionError("Running old code accepted")
    index = target / "installed.json"
    previous = index.read_bytes()
    index.write_text(json.dumps({"version": "2.4.0"}))
    try:
        v.check()
    except ValueError:
        pass
    else:
        raise AssertionError("Inconsistent installation accepted")
    index.write_bytes(previous)
    # Downgrade, then test the genuine update path from the previous updater.
    seed_caches()
    v.run("restore")
    assert snapshot(base) == {**before, **payload}
    u = load_updater("2.4.5")
    assert u.run("check") == metadata
    assert u.run("update", metadata) == "Installation complete. Restart Enigma2."
    assert u.run("check") == "Restart Enigma2."
    v = load_updater(current)
    assert v.check() is None
    backup = next(v.BACKUPS.glob("*.ipk"))
    raw_backup = backup.read_bytes()
    backup.write_bytes(b"corrupt")
    try:
        v.restore()
    except ValueError:
        pass
    else:
        raise AssertionError("Corrupt backup accepted")
    backup.write_bytes(raw_backup)
    v.run("restore")
    assert v.run("check") == "Restart Enigma2."
    assert snapshot(base) == {**before, **payload}
    simulate_install(new_ipk)
    v = load_updater(current)
    v.run("backup")
    seed_caches()
    v.run("restore")
    assert load_updater(current).check() is None
    subprocess.run(manager + ["--remove", package], check=True)
    assert snapshot(base) == before and not target.exists()
    assert saved.items() <= snapshot(settings).items()
    print("OK: installation, master metadata, integrity, failed update, upgrade, restore, removal")

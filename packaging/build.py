"""Build both packages from the same allowlisted installation tree."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile
import hashlib
import json
import os

os.environ["SOURCE_DATE_EPOCH"] = "1767225600"

project = Path(__file__).resolve().parents[1]
name = "speedy_OAWeather"
package = "enigma2-plugin-extensions-speedy-oaweather"
version = (project / "VERSION").read_text(encoding="ascii").strip()
if not re.fullmatch(r"(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}", version):
    raise ValueError("Invalid VERSION")
baseline = project / "2.4.1/speedy_OAWeather-2.4.1-GitHub.zip"
prior_versions = ("2.4.2", "2.4.3", "2.4.4", "2.4.5")
with tempfile.TemporaryDirectory() as working:
    revision = version + "-r0"
    root = Path(working) / "root"
    base = root / "usr/lib/enigma2/python"
    plugin = base / "Plugins/Extensions" / name
    plugin.mkdir(parents=True)
    for filename in ("VERSION", "__init__.py", "plugin.py", "updater.py", "plugin.png", "keymap.xml", "setup.xml",
                     "skin.xml", "skin_FHD.xml", "COPYING", "README.md", "README.en.md", "installer.sh"):
        shutil.copyfile(project / filename, plugin / filename)
    catalogs = sorted(project.glob("locale/*/LC_MESSAGES/speedy_OAWeather.mo"))
    if len(catalogs) != 15:
        raise ValueError("Expected 15 compiled translations")
    for catalog in catalogs:
        destination = plugin / catalog.relative_to(project)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(catalog, destination)
    for folder in ("Icons", "Images"):
        for image in (project / folder).rglob("*.png"):
            target = plugin / image.relative_to(project)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(image, target)
    for folder, suffix in (("Sources", ""), ("Converter", ""), ("Renderer", "Pixmap")):
        path = Path("Components") / folder / (name + suffix + ".py")
        (base / path).parent.mkdir(parents=True)
        shutil.copyfile(project / path, base / path)
    files = sorted(p for p in root.rglob("*") if p.is_file())
    for path in [root, *root.rglob("*")]:
        path.chmod(0o755 if path.is_dir() else 0o644)
    (plugin / "installer.sh").chmod(0o755)
    control = root / "DEBIAN"
    control.mkdir(mode=0o755)
    size = sum((p.stat().st_size + 1023) // 1024 for p in files)
    (control / "control").write_text(f"""Package: {package}
Version: {revision}
Architecture: all
Section: utils
Priority: optional
Maintainer: speedy_OAWeather
Depends: enigma2, python3-core (>= 3.8), python3-twisted-core
Installed-Size: {size}
Description: speedy_OAWeather weather forecasts for Enigma2
 Includes the plugin, source, converter and pixmap renderer.
 Requires an Enigma2 image with Tools.Weatherinfo.
""")
    shutil.copyfile(project / "packaging/preinst", control / "preinst")
    (control / "preinst").chmod(0o755)
    for hook in ("postinst", "prerm"):
        shutil.copyfile(project / "packaging/cache-cleanup", control / hook)
        (control / hook).chmod(0o755)
    ipk = Path(working) / f"{package}_{revision}_all.ipk"
    build = ["dpkg-deb", "--root-owner-group", "-Zgzip", "--build", root, ipk]
    subprocess.run(build, check=True)
    metadata = plugin / "control.tar.gz"
    metadata.write_bytes(subprocess.check_output(["ar", "p", ipk, "control.tar.gz"]))
    digests = {p.relative_to(base).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
               for p in [*files, metadata]}
    (plugin / "installed.json").write_text(json.dumps({"version": version, "files": digests}, sort_keys=True))
    subprocess.run(build, check=True)
    output = project / version
    output.mkdir(exist_ok=True)
    installer = output / "installer.sh"
    shutil.copyfile(plugin / "installer.sh", installer)
    installer.chmod(0o755)
    docs = [output / file for file in ("README.md", "README.en.md", "CHANGELOG.md")]
    for doc in docs:
        shutil.copyfile(project / doc.name, doc)
    standalone = output / ipk.name
    shutil.copyfile(ipk, standalone)
    archive = output / f"{name}-{version}-GitHub-Update.zip"
    sources = {p.relative_to(plugin): p for p in files if plugin in p.parents}
    sources.update({p.relative_to(base): p for p in files if plugin not in p.parents})
    for pattern in ("locale/*.pot", "locale/*/LC_MESSAGES/*.po", "tests/*.py",
                    "packaging/*.py", "packaging/preinst", "packaging/cache-cleanup", ".gitignore", ".gitattributes", "CHANGELOG.md"):
        for path in project.glob(pattern):
            sources[path.relative_to(project)] = path
    # Repository assets missing from the original local delta chain.
    banner = Path("speedy_OAWeather.png")
    sources[banner] = project / banner
    historical = Path("packages") / f"{package}_2.4.2-r0_all.ipk"
    if hashlib.sha256((project / historical).read_bytes()).hexdigest() != "19c44ad35f6a2dfcb2c151ca4af252027ce029fd74764e6ad94a0e18e27dd41d":
        raise ValueError("Unexpected published 2.4.2 package")
    sources[historical] = project / historical
    manifest = {"package": package, "version": version, "repository": "https://github.com/speedy005/speedy_OAWeather",
                "branch": "master",
                "url": "https://raw.githubusercontent.com/speedy005/speedy_OAWeather/master/packages/" + ipk.name,
                "sha256": hashlib.sha256(ipk.read_bytes()).hexdigest()}
    index = output / "version.json"
    index.write_text(json.dumps(manifest, indent=2) + "\n")
    sources[Path("version.json")] = index
    sources[Path("packages") / ipk.name] = ipk
    with zipfile.ZipFile(baseline) as previous:
        old = {key: previous.read(key) for key in previous.namelist()}
    if json.loads(old["version.json"])["version"] != "2.4.1":
        raise ValueError("Expected the original 2.4.1 GitHub ZIP")
    for prior in prior_versions:
        with zipfile.ZipFile(project / prior / f"{name}-{prior}-GitHub-Update.zip") as previous:
            old.update({key: previous.read(key) for key in previous.namelist()})
        if old.get("VERSION", b"").strip() != prior.encode():
            raise ValueError(f"Expected the {prior} update")
        for line in old["SHA256SUMS"].decode().splitlines():
            digest, key = line.split("  ", 1)
            if hashlib.sha256(old[key]).hexdigest() != digest:
                raise ValueError("Invalid baseline: " + key)
    release = {path.as_posix(): file.read_bytes() for path, file in sources.items()}
    for key, data in old.items():
        if key.startswith("packages/"):
            release.setdefault(key, data)
    if set(old) - set(release) - {"SHA256SUMS"}:
        raise ValueError("A delta ZIP cannot remove files")
    release["SHA256SUMS"] = "".join(
        f"{hashlib.sha256(data).hexdigest()}  {path}\n"
        for path, data in sorted(release.items())).encode()
    # Master d9d6561 lacked these files and still had the old version literal.
    # Include the verified copies when bridging both 2.4.5 baselines.
    repair = {".gitattributes", ".gitignore", "packaging/cache-cleanup", "__init__.py"}
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as out:
        for path, data in sorted(release.items()):
            if old.get(path) != data or (version == "2.4.6" and path in repair):
                item = zipfile.ZipInfo(path)
                item.external_attr = (0o100755 if path in ("installer.sh", "packaging/preinst", "packaging/cache-cleanup") else 0o100644) << 16
                out.writestr(item, data, compress_type=zipfile.ZIP_DEFLATED)
    sums = "".join(f"{hashlib.sha256(artifact.read_bytes()).hexdigest()}  {artifact.name}\n"
                   for artifact in (standalone, archive, index, installer, *docs))
    (output / "SHA256SUMS.txt").write_text(sums)
    (project / "SHA256SUMS.txt").write_text(sums.replace("  ", f"  {version}/"))

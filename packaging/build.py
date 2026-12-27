"""Build both packages from the same allowlisted installation tree."""
from pathlib import Path
import ast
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
current = next(node.value.value for node in ast.parse((project / "__init__.py").read_text()).body
               if isinstance(node, ast.Assign) and node.targets[0].id == "__version__")
artifacts = []
for version in ("2.4.0", current):
    revision = version + "-r0"
    working_dir = tempfile.TemporaryDirectory()
    working = working_dir.name
    root = Path(working) / "root"
    base = root / "usr/lib/enigma2/python"
    plugin = base / "Plugins/Extensions" / name
    plugin.mkdir(parents=True)
    for filename in ("__init__.py", "plugin.py", "updater.py", "plugin.png", "keymap.xml", "setup.xml",
                     "skin.xml", "skin_FHD.xml", "COPYING", "README.md"):
        shutil.copyfile(project / filename, plugin / filename)
    init = plugin / "__init__.py"
    init.write_text(init.read_text().replace(f'__version__ = "{current}"', f'__version__ = "{version}"'))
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
    if version != current:
        artifact = output / ipk.name
        shutil.copyfile(ipk, artifact)
    else:
        archive = output / f"{name}-{version}-GitHub.zip"
        sources = {p.relative_to(plugin): p for p in files if plugin in p.parents}
        sources.update({p.relative_to(base): p for p in files if plugin not in p.parents})
        for pattern in ("locale/*.pot", "locale/*/LC_MESSAGES/*.po", "tests/*.py",
                        "packaging/*.py", "packaging/preinst", ".gitignore", ".gitattributes", "CHANGELOG.md"):
            for path in project.glob(pattern):
                sources[path.relative_to(project)] = path
        manifest = {"package": package, "version": version, "repository": "https://github.com/speedy005/speedy_OAWeather",
                    "branch": "master",
                    "url": "https://raw.githubusercontent.com/speedy005/speedy_OAWeather/master/packages/" + ipk.name,
                    "sha256": hashlib.sha256(ipk.read_bytes()).hexdigest()}
        index = Path(working) / "version.json"
        index.write_text(json.dumps(manifest, indent=2) + "\n")
        sources[Path("version.json")] = index
        sources[Path("packages") / ipk.name] = ipk
        checks = []
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as out:
            for path, file in sorted(sources.items()):
                data = file.read_bytes()
                out.writestr(path.as_posix(), data)
                checks.append(f"{hashlib.sha256(data).hexdigest()}  {path.as_posix()}\n")
            out.writestr("SHA256SUMS", "".join(checks))
        artifact = archive
    checksum = hashlib.sha256(artifact.read_bytes()).hexdigest()
    (output / "SHA256SUMS.txt").write_text(f"{checksum}  {artifact.name}\n")
    artifacts.append(f"{checksum}  {version}/{artifact.name}\n")
    working_dir.cleanup()
(project / "SHA256SUMS.txt").write_text("".join(artifacts))

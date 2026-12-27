"""Validate all gettext sources, binary catalogs, format strings and UI coverage."""
from pathlib import Path
import ast
import gettext
import re
import sys
import xml.etree.ElementTree as ET
from babel.messages import pofile, mofile

root = Path(__file__).resolve().parents[1]
domain = "speedy_OAWeather"
languages = set("ar cs de el en fi fr hu it nl pl ru sk uk zh".split())
keys = set()
for file in [*root.glob("*.py"), *root.glob("Components/*/*.py")]:
    for call in ast.walk(ast.parse(file.read_text())):
        if isinstance(call, ast.Call) and getattr(call.func, "id", None) == "_" and isinstance(call.args[0], ast.Constant):
            keys.add(call.args[0].value)
for file in [root / "setup.xml", *root.glob("skin*.xml")]:
    for item in ET.parse(file).iter():
        keys.update(item.attrib[k] for k in ("title", "text", "description") if k in item.attrib)
catalogs = list(root.glob("locale/*/LC_MESSAGES/*.po"))
assert {p.parents[1].name for p in catalogs} == languages
assert len(catalogs) == 15
for path in [root / "locale" / (domain + ".pot"), *catalogs]:
    template = path.suffix == ".pot"
    code = None if template else path.parents[1].name
    with path.open("rb") as stream:
        cat = pofile.read_po(stream, locale=code, abort_invalid=True)
    ids = {m.id for m in cat if m.id}
    assert ids == keys, (path, ids ^ keys)
    assert not list(cat.check()), path
    if template:
        continue
    assert path.stem == domain and not cat.fuzzy
    if "--compile" in sys.argv:
        with path.with_suffix(".mo").open("wb") as stream:
            mofile.write_mo(stream, cat)
    with path.with_suffix(".mo").open("rb") as stream:
        compiled = gettext.GNUTranslations(stream)
    assert compiled.info()["language"] == code
    assert set(compiled._catalog) == keys | {""}
    for key in keys:
        message = cat[key]
        text = message.string
        assert text.strip() and not message.fuzzy and compiled.gettext(key) == text
        assert re.findall("%[sd]", key) == re.findall("%[sd]", text)
        if "%d" in key or "%s" in key:
            text % (30 if "%d" in key else "Berlin")
        for token in ("https://openweathermap.org/", "/usr/share/enigma2/WeatherIconSets/NAME"):
            if token in key:
                assert token in text
print(len(catalogs), "languages x", len(keys), "verified messages")

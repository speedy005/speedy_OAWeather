"""Check screen and list geometry in the two native skins."""
from pathlib import Path
from itertools import combinations
import re
import xml.etree.ElementTree as ET


def check(items, width, height):
    for key, x, y, w, h in items:
        assert 0 <= x < x+w <= width and 0 <= y < y+h <= height, (key, x, y, w, h)
    for (a, x, y, w, h), (b, u, v, r, s) in combinations(items, 2):
        assert x+w <= u or u+r <= x or y+h <= v or v+s <= y, (a, b)


def pair(value):
    return tuple(map(int, value.split(",")))


for skin in Path(__file__).resolve().parents[1].glob("skin*.xml"):
    screens = ET.parse(skin).findall("screen")
    assert len(screens) == 4
    for screen in screens:
        items = []
        for element in screen:
            if not element.get("position"):
                continue
            key = element.get("name") or element.get("pixmap") or element.findtext("convert") or element.get("source") or element.tag
            w, h = pair(element.get("size"))
            x, y = pair(element.get("position"))
            check([(key, x, y, w, h)], *pair(screen.get("size")))
            if element.get("render") == "Listbox":
                template = element.findtext("convert")
                compile(template.strip(), skin.name, "eval")
                for group in re.split('"reduced":', template):
                    row = re.search(r'(?:default":\s*\(|itemHeight":\s*|^\s*\()(\d+)', group)
                    cells = [(i, *map(int, m)) for i, m in enumerate(re.findall(
                        r'pos=\((\d+),(\d+)\), size=\((\d+),(\d+)\)', group))]
                    assert cells and row
                    check(cells, w, int(row[1]))
                key = element.get("source")
            elif not (element.get("font") or element.get("render") or element.get("pixmap")):
                continue
            if "background" not in key:
                items.append((key, x, y, w, h))
        check(items, *pair(screen.get("size")))
        print(skin.name, screen.get("name"), "OK")

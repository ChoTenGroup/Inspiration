"""Repaint the original pixel-art materials. Optional; generated resources are checked in."""
import json
import random
from pathlib import Path
from PIL import Image, ImageDraw

ASSETS = Path(__file__).resolve().parents[1] / "pack/assets"
GEN = random.Random(449895717)
SIZE = 96


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf8", newline="\r\n")


def paint(name, fallback, callback):
    canvas = Image.new("RGB", (SIZE, SIZE))
    callback(ImageDraw.Draw(canvas))
    for y in range(SIZE):
        for x in range(SIZE):
            delta = round(GEN.gauss(0, 4))
            rgb = canvas.getpixel((x, y))
            canvas.putpixel((x, y), tuple(min(255, max(0, n + delta)) for n in rgb))
    out = ASSETS / "lift/textures/item" / f"{name}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out, optimize=True)
    cube = {"parent": "minecraft:block/cube_all", "textures": {"all": "lift:item/" + name}}
    if name == "deck":
        cube = {"parent": "minecraft:block/cube_bottom_top", "textures": {
            "side": "lift:item/stripe", "top": "lift:item/deck", "bottom": "lift:item/deck"}}
    save_json(ASSETS / "lift/models/item" / f"{name}.json", cube)
    model = {"type": "minecraft:select", "property": "minecraft:custom_model_data", "index": 0,
             "cases": [{"when": "lift:" + name, "model": {
                 "type": "minecraft:model", "model": "lift:item/" + name}}],
             "fallback": {"type": "minecraft:model", "model": "minecraft:block/" + fallback}}
    save_json(ASSETS / "minecraft/items" / f"{fallback}.json", {"model": model})


def bolt(d, x, y):
    d.rectangle((x - 1, y - 1, x + 1, y + 1), "#262e2c")
    d.point((x, y), "#bab9a5")


def tape(d, top, bottom, slant=1):
    for y in range(top, bottom + 1):
        for x in range(SIZE):
            d.point((x, y), "#e6a92c" if (x + (y - top) * slant) % 16 < 8 else "#252c2c")


def stripe(d):
    # Compressed along the shallow dimension of an edge strip.
    for y in range(SIZE):
        for x in range(SIZE):
            d.point((x, y), "#f1b838" if (x + y // 7) % 16 < 8 else "#262824")
    for edge in [0, 79]:
        d.rectangle((0, edge, 95, edge + 16), "#25312e")
        d.line((0, edge + 4, 95, edge + 4), "#99a499", 3)
        d.line((0, edge + 11, 95, edge + 11), "#586c61", 4)


def shutter(d):
    d.rectangle((0, 0, 95, 95), "#2e3938")
    for y in range(2, 88, 8):
        d.rectangle((3, y, 92, y + 6), "#738580")
        d.line((3, y, 92, y), "#a8b5a8")
        d.line((3, y + 5, 92, y + 5), "#647973")
        d.line((3, y + 6, 92, y + 6), "#455a56")
    for x in [5, 86]:
        d.rectangle((x, 1, x + 4, 89), "#506461", "#35403d")
        for y in range(5, 89, 16):
            bolt(d, x + 2, y)
    d.rectangle((34, 29, 61, 57), "#293635", "#abae95")
    for i in range(2):
        a = 48 - i
        d.polygon([(a - 9, 41), (a, 33), (a + 9, 41), (a + 4, 41), (a, 37), (a - 4, 41)], "#eaba4c")
        d.polygon([(a - 9, 45), (a, 53), (a + 9, 45), (a + 4, 45), (a, 49), (a - 4, 45)], "#eaba4c")
    tape(d, 84, 92)
    for _ in range(96):
        x, y = GEN.randrange(4, 92), GEN.randrange(84)
        d.line((x, y, x, y + GEN.randrange(3)), GEN.choice(["#887256", "#46544c", "#91a59c"]))


def deck(d):
    d.rectangle((0, 0, 95, 95), "#444c4b")
    for y in range(5, 92, 5):
        for x in range(5, 92, 5):
            v = 2 if (x + y) % 10 == 0 else -2
            d.line((x - 1, y - v // 2, x + 1, y + v // 2), "#858d85")
            d.line((x - 1, y - v // 2 + 1, x + 1, y + v // 2 + 1), "#222929")
    for offset in [1, 31, 63, 94]:
        d.line((offset, 0, offset, 95), "#202721")
        d.line((0, offset, 95, offset), "#202721")
    for x in [5, 28, 35, 60, 67, 90]:
        for y in [9, 86]:
            bolt(d, x, y)
    tape(d, 1, 6)
    tape(d, 89, 94, -1)


def bellows(d):
    # Ribbed canvas with two vertical guides, copper collars and a clamp at each end.
    d.rectangle((0, 0, 95, 95), "#152426")
    for y in range(0, 96, 6):
        for j, ink in enumerate(("#172324", "#627270", "#485958", "#3a4645", "#263636", "#101e1c")):
            d.line((0, y + j, 95, y + j), ink)
    for x in (3, 80):
        for j, ink in enumerate(("#101d1d", "#253431", "#645037", "#ae7545", "#ce8c4f", "#f4bc77",
                                 "#dda364", "#ac6b40", "#875130", "#673a2c", "#3d3026", "#192621", "#101d1d")):
            d.line((x + j, 0, x + j, 95), ink)
        for y in (12, 71):
            d.rectangle((x, y, x + 12, y + 10), "#385648", "#132824")
            d.rectangle((x + 1, y + 1, x + 11, y + 2), "#90b1a6")
            bolt(d, x + 3, y + 6)
            bolt(d, x + 9, y + 6)
    for y in (0, 86):
        d.rectangle((0, y, 95, y + 9), "#385c55", "#233f37")
        d.line((0, y + 1, 95, y + 1), "#77998c")
        for x in range(5, 96, 11):
            bolt(d, x, y + 5)


def ruler(d):
    d.rectangle((0, 0, 95, 95), "#223232")
    for y in range(0, 96, 2):
        d.rectangle((4, y, 39 if y % 16 else 88, y), "#b5b6a7" if y % 16 else "#efa923")
    for x in [0, 93]:
        d.rectangle((x, 0, x + 2, 95), "#688278")


def enamel(d):
    d.rectangle((0, 0, 95, 95), "#bb3b2a")
    for x in range(2, 96, 8):
        d.line((x, 0, x, 95), "#d44a31", 2)
        d.line((x + 4, 0, x + 4, 95), "#9a2c21")
    for _ in range(100):
        x, y = GEN.randrange(SIZE), GEN.randrange(SIZE)
        d.line((x, y, x + GEN.randrange(3), y), GEN.choice(["#ed8967", "#773a2c", "#c1754c"]))


def wheel():
    # A ring and four spokes. Built along X to face the service passage.
    pieces = []

    def bar(x, a, b, c, d):
        pieces.append({"from": [x, a, b], "to": [16 - x, c, d],
                       "faces": {side: {"texture": "#metal"}
                                 for side in ("up", "down", "north", "south", "west", "east")}})
    for edge in (0, 14):
        bar(3, edge, 5, edge + 2, 11)
        bar(3, 5, edge, 11, edge + 2)
    for a in (1, 12):
        for b in (1, 12):
            bar(3, a, b, a + 3, b + 3)
    for a in (1, 13):
        for b in (3, 11):
            bar(4, a, b, a + 2, b + 2)
            bar(4, b, a, b + 2, a + 2)
    bar(0, 6, 6, 10, 10)
    for a, b in ((2, 6), (10, 14)):
        bar(5, a, 7, b, 9)
        bar(5, 7, a, 9, b)
    save_json(ASSETS / "lift/models/item/wheel.json",
              {"textures": {"particle": "#metal", "metal": "lift:item/wheel"}, "elements": pieces})


if __name__ == "__main__":
    paint("stripe", "yellow_concrete", stripe)
    paint("shutter", "iron_block", shutter)
    paint("deck", "polished_tuff", deck)
    paint("bellows", "black_concrete", bellows)
    paint("ruler", "polished_andesite", ruler)
    paint("wheel", "red_concrete", enamel)
    wheel()

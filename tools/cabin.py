"""Draws the cabin's part of the texture atlas: gauges after the early GT APEX cluster, seat and door cloth, floor mats,
heater, radio, shift pattern. Run from the project folder: python tools/cabin.py   (needs Pillow)
tools/prepare.py copies the picture into the atlas and takes the places of its parts from here."""
import math, os

SIZE = 1024
# Left, bottom, width, height in the atlas.
PARTS = {"cluster": (0, 80, 640, 288), "rib": (656, 80, 256, 256), "knob": (920, 80, 96, 96), "weave": (520, 392, 240, 240),
         "mat": (776, 392, 240, 240), "heater": (520, 648, 240, 100), "radio": (776, 648, 240, 100)}
# Angle of the zero mark (degrees, counted like in mathematics) and how far the needle turns clockwise to the last one;
# src/Gauges.cs turns the needles by the same numbers. Centres in the picture of the cluster, from its lower left.
SPEED = dict(at=(222, 157), start=210, sweep=230, last=180)
REVS = dict(at=(424, 157), start=205, sweep=210, last=8)

def draw():
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    import random
    random.seed(86); S = 4
    sheet = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    font = lambda px: ImageFont.load_default(px * S)
    def part(name, base):
        x, y, w, h = PARTS[name]; im = Image.new("RGB", (w * S, h * S), base); return im, ImageDraw.Draw(im), w, h
    def put(name, im):
        x, y, w, h = PARTS[name]; sheet.paste(im.resize((w, h), Image.LANCZOS).convert("RGBA"), (x, SIZE - y - h))

    im, d, W, H = part("cluster", (12, 13, 15))
    white, amber, dim, red = (226, 230, 226), (255, 158, 46), (74, 78, 80), (226, 52, 40)
    text = lambda x, y, t, px, c=white, a="mm": d.text((x * S, (H - y) * S), t, font=font(px), fill=c, anchor=a)
    line = lambda x0, y0, x1, y1, c, w: d.line((x0 * S, (H - y0) * S, x1 * S, (H - y1) * S), fill=c, width=int(w * S))
    def dial(g, r, steps, colour, wide):
        cx, cy = g["at"]
        for i in range(steps + 1):
            a = math.radians(g["start"] - g["sweep"] * i / steps); long = wide(i); inner = r - (15 if long == 2 else 10 if long else 7)
            line(cx + inner * math.cos(a), cy + inner * math.sin(a), cx + r * math.cos(a), cy + r * math.sin(a), colour(i / steps * g["last"]), 3.2 if long else 1.8)
    dial(SPEED, 88, 36, lambda v: amber if v > 100 else white, lambda i: 2 if i % 4 == 0 else i % 2 == 0)
    dial(REVS, 92, 80, lambda v: red if v >= 7.6 else white, lambda i: 2 if i % 10 == 0 else i % 5 == 0)
    for g, r, vals in ((SPEED, 58, range(0, 181, 20)), (REVS, 64, range(9))):
        for v in vals:
            a = math.radians(g["start"] - g["sweep"] * v / g["last"])
            text(g["at"][0] + r * 1.02 * math.cos(a), g["at"][1] + r * math.sin(a), str(v), 15 if g is SPEED else 19, amber if g is SPEED and v > 100 else white)
    text(222, 84, "km/h", 13); text(424, 84, "x1000r/min", 13)
    for y, t in ((183, "086086"), (127, "0 8 6")):
        d.rectangle([(190) * S, (H - y - 9) * S, 254 * S, (H - y + 9) * S], fill=(3, 3, 4), outline=(40, 42, 44), width=S); text(222, y, t, 13, (190, 194, 190))
    d.line((323 * S, 0, 323 * S, H * S), fill=(28, 30, 33), width=S)
    for x, k in ((302, -1), (344, 1)):   # the indicators' arrows, unlit
        y = 256; p = [(x + k * 13, y), (x, y + 11), (x, y + 5), (x - k * 11, y + 5), (x - k * 11, y - 5), (x, y - 5), (x, y - 11)]
        d.polygon([(a * S, (H - b) * S) for a, b in p], fill=(24, 66, 46))
    def small(x, y, w, lo, hi, name, at):
        line(x, y, x + w, y, white, 2)
        for i in range(5): line(x + w * i / 4, y, x + w * i / 4, y - (9 if i % 2 == 0 else 5), white, 1.5)
        text(x + 2, y + 11, lo, 11); text(x + w - 2, y + 11, hi, 11); text(x + w / 2, y + 11, name, 10)
        line(x + w * .5, y - 42, x + w * at, y - 3, amber, 3)
    small(40, 118, 62, "E", "F", "FUEL", .8); small(536, 204, 62, "L", "H", "OIL", .45); small(536, 118, 62, "C", "H", "TEMP", .42)
    for i, t in enumerate(("BELT", "DOOR", "BRAKE", "CHARGE")): text(72, 246 - i * 22, t, 11, dim)
    for i, t in enumerate(("REAR FOG", "BEAM")): text(568, 264 - i * 18, t, 11, dim)
    put("cluster", im)

    # Cloth: rows of small offset blocks like the original's weave, light threads over dark ones.
    def cloth(name, light, dark, ribs):
        im, d, W, H = part(name, dark); cw, ch = 5, 4
        for j in range(H // ch + 1):
            for i in range(-1, W // cw + 1):
                k = random.uniform(.90, 1.06); c = tuple(int(v * k) for v in light)
                x = (i + (j % 2) * .5) * cw; d.rounded_rectangle([x * S, j * ch * S, (x + cw - 1.1) * S, (j * ch + ch - 1.0) * S], radius=S, fill=c)
        im = im.filter(ImageFilter.GaussianBlur(S * .35))
        if ribs:   # stitched channels: each rolls from light to shadow
            shade = Image.new("L", (W * S, 1)); n = W / ribs
            shade.putdata([int(255 * (.62 + .38 * math.sin(math.pi * min(1, max(0, ((x / S) % n) / n))) ** .5)) for x in range(W * S)])
            im = Image.composite(im, Image.new("RGB", im.size, (20, 23, 23)), shade.resize(im.size))
        put(name, im)
    cloth("weave", (140, 148, 143), (92, 99, 96), 0); cloth("rib", (112, 119, 116), (70, 76, 74), 5)

    # Plain cut-pile carpet, brushed lengthwise, with a dark binding and a piping in the colour of the seats.
    im, d, W, H = part("mat", (47, 50, 51))
    for x in range(0, W, 8): d.rectangle([x * S, 0, (x + 3) * S, H * S], fill=(42, 45, 46))
    im = Image.blend(im.filter(ImageFilter.GaussianBlur(S)), Image.effect_noise((W * 2, H * 2), 60).resize(im.size).convert("RGB"), .10); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W * S - 1, H * S - 1], outline=(20, 21, 22), width=7 * S); d.rounded_rectangle([11 * S, 11 * S, (W - 11) * S, (H - 11) * S], radius=9 * S, outline=(112, 121, 117), width=int(2.5 * S))
    put("mat", im)

    im, d, W, H = part("heater", (24, 25, 27)); line = lambda x0, y0, x1, y1, c, w: d.line((x0 * S, y0 * S, x1 * S, y1 * S), fill=c, width=int(w * S))
    for y, c0, c1 in ((30, (190, 194, 190), (190, 194, 190)), (68, (52, 104, 196), (206, 52, 40))):
        for i in range(40): t = i / 39; line(24 + i * 4.9, y, 29 + i * 4.9, y, tuple(int(a + (b - a) * t) for a, b in zip(c0, c1)), 3)
    for x, y in ((86, 30), (150, 68)): d.rounded_rectangle([(x - 5) * S, (y - 12) * S, (x + 5) * S, (y + 12) * S], radius=2 * S, fill=(150, 152, 152))
    for i, t in enumerate(("OFF", "LO", "M", "HI")): d.text(((30 + i * 60) * S, 12 * S), t, font=font(9), fill=(190, 194, 190), anchor="mm")
    put("heater", im)

    im, d, W, H = part("radio", (20, 21, 23))
    d.rectangle([54 * S, 14 * S, 186 * S, 44 * S], fill=(8, 10, 10), outline=(84, 86, 88), width=S)
    for i, t in enumerate(("88", "94", "100", "106")): d.text(((72 + i * 32) * S, 24 * S), t, font=font(10), fill=(120, 214, 150), anchor="mm")
    line(118, 30, 118, 42, (240, 90, 40), 2)
    for i in range(5): d.rounded_rectangle([(56 + i * 26) * S, 56 * S, (78 + i * 26) * S, 70 * S], radius=2 * S, fill=(58, 60, 62))
    d.rectangle([54 * S, 78 * S, 186 * S, 90 * S], fill=(6, 6, 7), outline=(66, 68, 70), width=S)
    for x in (26, 214): d.ellipse([(x - 16) * S, 34 * S, (x + 16) * S, 66 * S], fill=(48, 50, 52), outline=(112, 114, 116), width=2 * S); line(x, 36, x, 48, (210, 212, 210), 2)
    put("radio", im)

    im, d, W, H = part("knob", (24, 25, 26))
    for i, (x, y) in enumerate(((26, 24), (26, 72), (48, 24), (48, 72), (70, 24))): d.text((x * S, y * S), str(i + 1), font=font(17), fill=white, anchor="mm")
    d.text((70 * S, 72 * S), "R", font=font(17), fill=white, anchor="mm"); line(26, 48, 70, 48, white, 2)
    for x in (26, 48, 70): line(x, 36, x, 60, white, 2)
    put("knob", im)
    sheet.save(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "cabin.png"), optimize=True)

if __name__ == "__main__": draw()

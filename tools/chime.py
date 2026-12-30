"""Makes assets/chime.pcm, the speed warning (two struck metal bars, high then low; loops), and tick.pcm and tock.pcm,
the two sounds of the indicator relay. 16 bit, mono, 22050 Hz.
Run from the project folder: python tools/chime.py"""
import math, random, struct
RATE, LENGTH = 22050, 1.2
n = int(RATE * LENGTH); out = [0.0] * n
for start, f in ((0.0, 1318.5), (0.45, 1046.5)):
    for part, loud, fade in ((1.0, 1.0, 4.5), (2.76, .35, 9.0), (5.40, .12, 18.0)):  # overtones of a free bar
        for i in range(2 * n):  # the tail runs on into the next round, so the loop has no click
            t = i / RATE; out[(int(start * RATE) + i) % n] += loud * math.exp(-fade * t) * min(1, t * 700) * math.sin(2 * math.pi * f * part * t)
def save(name, data):
    top = max(map(abs, data))
    open("assets/%s.pcm" % name, "wb").write(b"".join(struct.pack("<h", int(v / top * 26000)) for v in data))
save("chime", out)
rnd = random.Random(86)
for name, tones in (("tick", (2900, 4700, 1250)), ("tock", (2300, 3900, 950))):  # a contact snapping shut, and open
    save(name, [sum(math.exp(-t * (190 + 60 * k)) * math.sin(2 * math.pi * f * t) for k, f in enumerate(tones)) + rnd.uniform(-1, 1) * math.exp(-t * 900)
                for t in (i / RATE for i in range(int(RATE * .05)))])

"""Makes assets/engine_<rpm>.pcm: a naturally aspirated 1.6 litre straight four with individual throttles, like the AE86's
4A-GE, built from its firing pattern. The mod ships recordings (clips.py); this is the stand-in without them. Loops of whole engine cycles; the mod blends and pitches them.
Run from the project folder: blender -b --factory-startup -P tools/engine.py   (Blender's Python has numpy)"""
import glob, os
import numpy as np
RATE = 22050
SPEEDS = (1050, 2000, 3500, 5200, 7200)

def resonate(x, freq, width, gain):
    """Two-pole band-pass; run on the loop twice by the caller, so the end meets the start."""
    r = np.exp(-np.pi * width / RATE); a1, a2 = 2 * r * np.cos(2 * np.pi * freq / RATE), -r * r
    y = np.zeros_like(x); p = q = 0.0
    for i, v in enumerate(x): p, q = v + a1 * p + a2 * q, p; y[i] = p
    return y * gain * (1 - r)

for old in glob.glob("assets/engine_*.pcm"): os.remove(old)
for rpm in SPEEDS:
    rnd = np.random.default_rng(86); high = (rpm - 900) / 6300
    cycle = RATE * 120 / rpm; cycles = max(8, round(1.1 * RATE / cycle)); n = round(cycles * cycle)
    t = np.arange(n); pulse = np.zeros(n); breath = np.zeros(n)
    for c in range(cycles):
        for k, size in enumerate((1.0, .90, .97, .86)):  # firing order 1-3-4-2; unequal header pipes give the burble
            at = (c + k / 4 + (rnd.normal(0, .004) if rpm < 1500 else rnd.normal(0, .0015))) * n / cycles
            d = (t - at) % n / (cycle / 4)
            hit = size * (1 + rnd.normal(0, .06 if rpm < 1500 else .025))
            pulse += hit * (np.exp(-d * 7) - np.exp(-d * 28)) * (d < 3)
            breath += hit * np.exp(-((d - .55) / .22) ** 2)  # the open throttle draws in air between the bangs
    pulse -= pulse.mean()
    noise = rnd.normal(0, 1, n)
    drive = np.tile(pulse + noise * breath * (.05 + .10 * high), 2)
    out = np.tile(pulse, 2) * .55
    # Exhaust pipe, then the rasp of the headers, then the hollow honk of the intake, which grows with the revs.
    for f, w, g in ((95, 60, 1.0), (190, 90, .9), (420, 160, .8 + .5 * high), (760, 240, .5 + .9 * high), (1350, 420, .25 + .9 * high), (2500, 800, .10 + .6 * high)):
        out += resonate(drive, f, w, g * 6)
    out = out[n:]; out -= out.mean(); out /= np.sqrt((out ** 2).mean())
    out = np.tanh(out * (.55 + .5 * high))
    out *= .30 / np.sqrt((out ** 2).mean()); out = np.clip(out, -1, 1)
    (out * 32000).astype("<i2").tofile("assets/engine_%d.pcm" % rpm)
    print("ENGINE %d rpm: %.2f s, seam %.3f, largest step inside %.3f" % (rpm, n / RATE, abs(out[0] - out[-1]), np.abs(np.diff(out)).max()))

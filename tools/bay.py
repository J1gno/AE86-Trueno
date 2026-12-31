"""The engine bay and the 4A-GE under the bonnet, all modelled here after photos of real cars. Used by tools/prepare.py, in its
units: x right, y forward, z up, before the car grows. The inlet is on the car's right, exhaust and distributor on its left."""
import math
import bpy
import numpy as np
from mathutils import Matrix, Vector

AXIS = Vector((0, 1.20, .42))          # the engine rocks about this line, front to back
FAN, CRANK, ALT, AC = Vector((0, 1.575, .47)), Vector((0, 1.515, .30)), Vector((.205, 1.515, .50)), Vector((-.215, 1.541, .40))
ROD = Vector((-.42, 1.684, .7005))     # foot of the prop rod, lying across the nose panel
ROD_LONG = .81
SIZE = 1024                            # of the baked picture
# Edge of the bonnet from the scuttle to the nose: y, x, z.
RIM = [(.925, .652, .861), (1.05, .651, .844), (1.146, .650, .830), (1.247, .649, .816), (1.352, .645, .795), (1.485, .640, .770), (1.628, .636, .739), (1.69, .634, .725)]
# What things are made of: colour, and whether it is bare metal. bake() turns all of them into one picture and two materials.
STUFF = {"cover": (.76, .755, .73, 1), "cast": (.60, .60, .59, 1), "shield": (.56, .54, .50, 1), "metal": (.68, .68, .70, 1), "iron": (.29, .27, .25, 1), "zinc": (.70, .60, .38, 1),
         "black": (.13, .13, .135, 0), "gloss": (.085, .085, .09, 0), "dark": (.20, .20, .21, 0), "rubber": (.085, .085, .09, 0), "core": (.27, .27, .27, 1), "block": (.17, .17, .175, 0),
         "white": (.84, .84, .78, 0), "tank": (.78, .80, .70, 0), "cream": (.86, .79, .62, 0), "red": (.66, .08, .06, 0), "blue": (.10, .38, .62, 0), "yellow": (.84, .64, .14, 0), "plate": (.72, .72, .70, 0), "ink": (.06, .06, .065, 0)}
_lin = lambda c: tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c)

def build(solid, block, lathe, join):
    """Returns the objects by name, still in place, with the driver on the right."""
    for n, c in STUFF.items():
        m = bpy.data.materials.new("bay:" + n); m.use_nodes = True; m.diffuse_color = (*_lin(c[:3]), 1)
        m = bpy.data.materials.new("text:" + n); m.use_nodes = True
    parts = {n: [] for n in ("bay", "bay_side", "motor", "fan", "pulley_crank", "pulley_alt", "pulley_ac", "belt", "belt_ac", "rod")}
    now = ["bay"]
    def add(o): parts[now[0]].append(o); return o
    def look(m): return "bay:" + m if m in STUFF else m  # "text:" + m: flat colour, for what is too fine to bake
    def box(m, lo, hi, bevel=.004, **k): return add(block("b", look(m), lo, hi, bevel, **k))
    def mesh(m, v, f, smooth=40, bevel=0.): return add(solid("m", look(m), v, f, bevel, smooth=smooth))
    def facing(o, way):
        """An open sheet shows from one side only: turns it so that is the side the arrow points to."""
        if sum((p.normal.dot(Vector(way)) * p.area for p in o.data.polygons)) < 0: o.data.flip_normals()
        return o
    def turned(m, at, axis, profile, n=16):
        """profile: (along, radius) pairs, turned about axis through at."""
        o = lathe("t", look(m), profile, n)
        o.data.transform(Matrix.Translation(Vector(at)) @ Vector((1, 0, 0)).rotation_difference(Vector(axis)).to_matrix().to_4x4()); return add(o)
    def rod(m, a, b, r, n=10):
        d = Vector(b) - Vector(a); return turned(m, a, d, [(0, 0), (0, r), (d.length, r), (d.length, 0)], n)
    def loft(m, rings, smooth=40, bevel=0.):
        """A skin over outlines with the same number of points, closed at both ends."""
        n = len(rings[0]); v = [tuple(p) for r in rings for p in r]; k = len(rings)
        return mesh(m, v, [(i * n + j, i * n + (j + 1) % n, i * n + n + (j + 1) % n, i * n + n + j) for i in range(k - 1) for j in range(n)] + [tuple(range(n)), tuple(range((k - 1) * n, k * n))], smooth, bevel)
    def prism(m, profile, y0, y1, smooth=40, bevel=0.): return loft(m, [[(x, y, z) for x, z in profile] for y in (y0, y1)], smooth, bevel)
    def tube(m, points, r, n=8, steps=4, ribs=0):
        """A hose through the points, rounded where it bends; ribs makes it a corrugated one."""
        p = [Vector(q) for q in points]; p = [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]; path = []
        steps = ribs or steps
        for i in range(1, len(p) - 2):
            for k in range(steps):
                t = k / steps; a, b, c, d = p[i - 1:i + 3]
                path.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
        path.append(p[-2]); rings, up = [], None
        for i, q in enumerate(path):
            d = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            up = (up - d * up.dot(d)).normalized() if up else d.orthogonal().normalized()
            w = d.cross(up); R = r * (.86 if ribs and i % 2 else 1)
            rings.append([tuple(q + (up * math.cos(a) + w * math.sin(a)) * R) for a in (2 * math.pi * j / n for j in range(n))])
        return loft(m, rings, 25 if ribs else 60)
    def clamp(at, axis, r):
        a = Vector(axis).normalized(); turned("metal", Vector(at) - a * .005, a, [(0, 0), (0, r), (.010, r), (.010, 0)], 14)
        s = a.orthogonal().normalized(); s = s if s.z > 0 else -s; rod("metal", Vector(at) + s * r - a.cross(s) * .008, Vector(at) + s * r + a.cross(s) * .008, .004, 6)
    def bolt(at, axis=(0, 0, 1), r=.007, m="metal"):
        """A hexagon head on its washer."""
        turned(m, at, axis, [(0, 0), (0, r * 1.45), (.0018, r * 1.45), (.0018, r * .8)], 8); turned(m, Vector(at) + Vector(axis).normalized() * .0015, axis, [(0, r), (.0055, r), (.0068, r * .8), (.0068, 0)], 6)
    def text(m, body, size, at, right, up, wide=None, deep=.0016):
        """Raised letters; wide stretches the line to that length."""
        c = bpy.data.curves.new("t", "FONT"); c.body = body; c.size = 1; c.resolution_u = 2; c.align_x = c.align_y = "CENTER"; c.offset = .012; c.extrude = .5
        t = bpy.data.objects.new("t", c); bpy.context.scene.collection.objects.link(t); bpy.context.view_layer.update()
        me = t.to_mesh(); xs = [x.co.x for x in me.vertices]; sx = wide / (max(xs) - min(xs)) if wide else size; mid = (max(xs) + min(xs)) / 2
        right, up = Vector(right).normalized(), Vector(up).normalized(); out = right.cross(up)
        v = [tuple(Vector(at) + right * (x.co.x - mid) * sx + up * x.co.y * size + out * x.co.z * deep * 2) for x in me.vertices]; f = [tuple(p.vertices) for p in me.polygons if p.normal.z > -.5]
        t.to_mesh_clear(); bpy.data.objects.remove(t); return add(solid("t", "text:" + m, v, f, smooth=20))
    def plug(at, axis, m="yellow"):
        """A wiring connector with its boot."""
        a = Vector(axis).normalized(); rod(m, at, Vector(at) + a * .020, .0085, 6); rod("rubber", Vector(at) + a * .018, Vector(at) + a * .034, .0062, 8)

    # ---- the bay itself, in the car's own colour ----------------------------------------------------------------------
    for k in (-1, 1):
        # Fender rail, drip channel, inner wing with the shelf over the wheel arch, and the wall down to the floor.
        n, v = 7, []
        for y, x, z in RIM:
            v += [(k * a, y, b) for a, b in ((x + .012, z - .004), (x - .004, z - .008), (x - .008, z - .030), (x - .026, z - .032), (x - .036, .612), (.468, .604), (.447, .17))]
        facing(mesh("paint", v, [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for i in range(len(RIM) - 1) for j in range(n - 1)], 30), (-k, 0, 1))
        # Strut tower: the pressed dome, the steel ring with its three nuts, the damper's top.
        t = (k * .540, 1.21, .600)
        turned("paint", t, (0, 0, 1), [(0, .092), (.040, .090), (.062, .085), (.076, .076), (.082, .060), (.079, .040), (.076, 0)], 28)
        turned("dark", (t[0], t[1], .676), (0, 0, 1), [(0, .052), (.007, .050), (.008, .034), (.003, .031), (.003, .020), (.012, .017), (.014, 0)], 22)
        rod("metal", (t[0], t[1], .686), (t[0], t[1], .706), .0065, 10); turned("metal", (t[0], t[1], .690), (0, 0, 1), [(0, .012), (.008, .012), (.009, 0)], 6)
        for a in range(3): bolt((t[0] + .066 * math.cos(a * 2.094 + .5), t[1] + .066 * math.sin(a * 2.094 + .5), .6815), r=.0065)
        for y in (1.02, 1.36, 1.56): bolt((k * .637, y, .81 if y < 1.1 else .765 if y < 1.4 else .725), r=.006, m="dark")
        # Wall beside the radiator, behind the pop-up's bucket.
        box("paint", (min(k * .325, k * .632), 1.688, .20), (max(k * .325, k * .632), 1.698, .690), .002)
        box("paint", (min(k * .325, k * .632), 1.670, .672), (max(k * .325, k * .632), 1.698, .694), .004)
        for x in (.40, .56): bolt((k * x, 1.683, .694), r=.006, m="dark")
        # Brake pipe along the wing.
        tube("metal", [(k * .452, .960, .640), (k * .458, 1.15, .612), (k * .474, 1.32, .612), (k * .476, 1.62, .612)], .003, 6, 3)
    # Scuttle and firewall, with the blanking plate, the maker's plate and the sound-deadening mat.
    box("paint", (-.655, .930, .16), (.655, .940, .838), .002); box("paint", (-.650, .930, .800), (.650, .962, .842), .006)
    box("black", (-.30, .940, .30), (.30, .950, .765), .006)
    plate = [(.045 + .052 * math.copysign(abs(math.cos(a)) ** .6, math.cos(a)), .812 + .019 * math.copysign(abs(math.sin(a)) ** .6, math.sin(a))) for a in (2 * math.pi * i / 24 for i in range(24))]
    prism("dark", plate, .960, .9655); prism("ink", [((x - .045) * .74 + .045, (z - .812) * .62 + .812) for x, z in plate], .965, .967)
    for x in (.002, .088): bolt((x, .9655, .812), (0, 1, 0), .004)
    box("text:plate", (-.245, .961, .792), (-.135, .9635, .834), 0)
    for i in range(4): box("text:ink", (-.236, .9634, .8235 - i * .0085), (-.236 + (.085, .060, .078, .048)[i], .9641, .8262 - i * .0085), 0)
    for x in (-.239, -.141): bolt((x, .9635, .797), (0, 1, 0), .0025)
    box("gloss", (-.45, .955, .15), (.45, 1.70, .165), 0)
    # Nose panel between the pop-ups, with the latch.
    facing(mesh("black", [(-.362, 1.690, .694), (.362, 1.690, .694), (.362, 1.940, .600), (-.362, 1.940, .600)], [(0, 1, 2, 3)]), (0, 0, 1))
    box("paint", (-.330, 1.668, .676), (.330, 1.712, .697), .005)
    for x in (-.29, -.10, .10, .29): bolt((x, 1.682, .697), r=.006, m="dark")
    box("metal", (-.030, 1.700, .690), (.030, 1.740, .702), .003); rod("metal", (-.014, 1.722, .706), (.014, 1.722, .706), .004, 8)
    # Radiator: core, crimped tanks, cap, shroud.
    box("gloss", (-.300, 1.655, .27), (.300, 1.685, .62), 0)
    for i in range(30): box("core", (-.297 + i * .0204, 1.651, .275), (-.291 + i * .0204, 1.656, .615), 0)
    prism("gloss", [(-.312, .614), (.312, .614), (.312, .646), (.296, .663), (-.296, .663), (-.312, .646)], 1.640, 1.688, 40, .005); box("gloss", (-.312, 1.640, .24), (.312, 1.688, .280), .008)
    box("dark", (-.314, 1.637, .611), (.314, 1.691, .620), .002)
    for i in range(32): box("dark", (-.310 + i * .0197, 1.6345, .612), (-.302 + i * .0197, 1.6385, .621), 0)
    turned("gloss", (.19, 1.664, .656), (0, 0, 1), [(0, .021), (.012, .020), (.012, 0)], 18)
    turned("metal", (.19, 1.664, .667), (0, 0, 1), [(0, .025), (.008, .025), (.010, .020), (.0085, .012), (.013, .010), (.013, 0)], 22); box("metal", (.160, 1.657, .669), (.220, 1.671, .674), .002)
    turned("black", (FAN.x, 1.610, FAN.z), (0, 1, 0), [(0, .182), (.030, .178), (.030, .170), (0, .174)], 36)
    m = 36; v, f = [], []
    for i in range(m):
        a = 2 * math.pi * i / m; c, s = math.cos(a), math.sin(a); q = min(.295 / max(abs(c), 1e-6), (.150 if s > 0 else .205) / max(abs(s), 1e-6))
        v += [(c * .175, 1.638, FAN.z + s * .175), (c * max(q, .176), 1.646, FAN.z + s * max(q, .176))]
        f.append((2 * i, 2 * i + 1, 2 * ((i + 1) % m) + 1, 2 * ((i + 1) % m)))
    facing(mesh("black", v, f), (0, -1, 0))
    for x in (-.27, .27): bolt((x, 1.640, .628), (0, -1, 0), .006)
    # Air filter box and flow meter, front right.
    box("black", (.480, 1.440, .600), (.612, 1.645, .664), .012); box("dark", (.477, 1.436, .661), (.615, 1.649, .672), .003); box("black", (.482, 1.442, .670), (.610, 1.643, .700), .012)
    for i in range(5): box("dark", (.500, 1.475 + i * .033, .698), (.592, 1.483 + i * .033, .7035), .002)
    for x, y in ((.475, 1.480), (.475, 1.605), (.548, 1.434)): box("metal", (x - .004, y - .008, .650), (x + .004, y + .008, .688), .002)
    box("cast", (.418, 1.505, .618), (.480, 1.608, .682), .006); box("black", (.422, 1.512, .682), (.474, 1.602, .697), .004); box("dark", (.426, 1.500, .640), (.470, 1.507, .672), .002)
    for x in (.428, .468):
        for y in (1.518, 1.596): bolt((x, y, .6965), r=.003)
    plug((.448, 1.503, .656), (0, -1, 0), "dark"); tube("rubber", [(.448, 1.468, .656), (.452, 1.42, .650), (.520, 1.37, .640), (.606, 1.30, .720)], .0065, 7)
    # Washer bottle by the right strut, coolant tank by the left one.
    loft("tank", [[(x + sx * w, y + sy * d, z) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for x, y, z, w, d in ((.565, 1.372, .606, .040, .046), (.565, 1.372, .715, .043, .050), (.565, 1.368, .742, .036, .040))], 40, .009)
    turned("dark", (.565, 1.380, .738), (0, 0, 1), [(0, .019), (.013, .019), (.015, .015), (.015, 0)], 16); tube("rubber", [(.565, 1.350, .741), (.565, 1.335, .760), (.590, 1.310, .752), (.610, 1.20, .775)], .0045, 6)
    loft("tank", [[(x + sx * w, y + sy * d, z) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for x, y, z, w, d in ((-.570, 1.062, .640, .036, .042), (-.570, 1.062, .765, .040, .046), (-.570, 1.060, .790, .032, .036))], 40, .009)
    turned("dark", (-.570, 1.060, .786), (0, 0, 1), [(0, .018), (.013, .018), (.015, .014), (.015, 0)], 16)
    tube("rubber", [(-.570, 1.060, .800), (-.505, 1.13, .775), (-.428, 1.36, .672), (-.385, 1.600, .672), (-.300, 1.664, .670), (-.05, 1.662, .669), (.165, 1.664, .669)], .005, 7)
    # Battery in its tray, front left: ribbed case, caps, clamp, terminals.
    a, b, y0, y1 = -.605, -.448, 1.445, 1.640
    box("dark", (a - .007, y0 - .007, .600), (b + .007, y1 + .007, .616), .003); box("gloss", (a, y0, .612), (b, y1, .682), .006); box("black", (a - .003, y0 - .003, .678), (b + .003, y1 + .003, .695), .004)
    for i in range(9): box("dark", (b - .002, y0 + .012 + i * .021, .622), (b + .002, y0 + .018 + i * .021, .672), 0)
    for i in range(6): turned("dark", (-.512, y0 + .026 + i * .0286, .694), (0, 0, 1), [(0, .010), (.0035, .010), (.0045, .008), (.0045, 0)], 12); box("ink", (-.520, y0 + .0252 + i * .0286, .6980), (-.504, y0 + .0268 + i * .0286, .6990), 0)
    box("white", (-.482, 1.49, .6945), (-.456, 1.59, .6955), 0); box("yellow", (-.480, 1.545, .6950), (-.458, 1.587, .6962), 0)
    plus, minus = (-.575, 1.615, .694), (-.575, 1.470, .694)
    for at, c in ((plus, "red"), (minus, "gloss")): turned("metal", at, (0, 0, 1), [(0, .009), (.014, .008), (.014, 0)], 12); box(c, (at[0] - .015, at[1] - .015, .699), (at[0] + .015, at[1] + .015, .713), .004)
    box("metal", (a - .005, 1.535, .695), (b + .005, 1.547, .700), .001); rod("metal", (b + .003, 1.541, .61), (b + .003, 1.541, .706), .003, 8); bolt((b + .003, 1.541, .700), r=.005)
    tube("red", [(plus[0], plus[1] - .010, .706), (-.590, 1.52, .716), (-.606, 1.43, .705), (-.600, 1.36, .660)], .0065, 8); tube("rubber", [(minus[0], minus[1] - .010, .706), (-.560, 1.42, .708), (-.500, 1.36, .660), (-.470, 1.32, .610)], .0065, 8)
    # Fuse box and ignition coil on the left wing.
    box("black", (-.612, 1.335, .640), (-.566, 1.420, .716), .006); box("dark", (-.616, 1.331, .712), (-.562, 1.424, .730), .006); box("white", (-.606, 1.350, .7295), (-.574, 1.405, .7305), 0)
    turned("gloss", (-.505, 1.335, .612), (0, 0, 1), [(0, .025), (.082, .025), (.084, .022), (.092, .019), (.100, .010), (.112, .009), (.112, 0)], 18); box("metal", (-.532, 1.330, .640), (-.478, 1.340, .656), .001)
    # Loom along the wings and across the firewall, in its corrugated sleeve, and its connector block.
    tube("rubber", [(-.596, 1.40, .690), (-.606, 1.30, .735), (-.604, 1.12, .775), (-.520, .985, .776), (-.300, .968, .782), (-.105, .970, .785)], .010, 8, ribs=14)
    tube("rubber", [(-.105, .970, .785), (.10, .968, .782), (.300, .968, .776), (.520, .985, .776), (.604, 1.12, .775), (.606, 1.28, .735)], .0075, 8, ribs=10)
    box("gloss", (-.125, .955, .768), (-.085, .985, .800), .004); tube("rubber", [(-.105, .975, .772), (-.110, 1.000, .740), (-.120, .985, .690), (-.150, .960, .640)], .012, 8, ribs=8)
    # Hoses to the radiator: these do not shake, so they end inside the engine's own stubs.
    tube("rubber", [(.105, 1.500, .600), (.165, 1.545, .622), (.235, 1.595, .632), (.255, 1.650, .636)], .019, 14, 6); clamp((.252, 1.632, .636), (.1, 1, 0), .0205)
    tube("rubber", [(.10, 1.46, .30), (.18, 1.55, .27), (.24, 1.65, .262)], .020, 10)

    # ---- on the driver's side: brake servo with its cylinder; on the other the wiper motor ----------------------------------
    now[0] = "bay_side"
    turned("gloss", (.420, .938, .712), (0, 1, 0), [(0, .060), (.010, .086), (.030, .092), (.034, .096), (.040, .096), (.044, .091), (.058, .084), (.070, .066), (.080, .036), (.084, .034), (.084, 0)], 32)
    rod("cast", (.420, 1.015, .712), (.420, 1.150, .712), .017, 14); turned("cast", (.420, 1.018, .712), (0, 1, 0), [(0, .032), (.008, .032), (.008, 0)], 8); turned("metal", (.420, 1.148, .712), (0, 1, 0), [(0, .013), (.010, .012), (.010, 0)], 6)
    for x in (.396, .444): bolt((x, 1.026, .712), (0, 1, 0), .0055)
    box("tank", (.396, 1.045, .728), (.444, 1.142, .768), .008); turned("dark", (.420, 1.093, .766), (0, 0, 1), [(0, .020), (.012, .020), (.014, .016), (.014, 0)], 18)
    for y in (1.060, 1.120): bolt((.438, y, .706), (1, 0, 0), .005); tube("metal", [(.440, y, .706), (.462, y + .01, .690), (.468, y + .02, .640), (.464, 1.25, .614)], .003, 6, 4)
    tube("rubber", [(.375, 1.000, .755), (.350, 1.030, .770), (.330, 1.035, .745), (.325, 1.040, .720)], .008, 8)
    rod("gloss", (-.505, .985, .795), (-.405, .985, .795), .026, 20); turned("cast", (-.405, .985, .795), (1, 0, 0), [(0, .028), (.030, .026), (.032, .012), (.032, 0)], 16); box("dark", (-.480, .955, .765), (-.430, .985, .785), .003)

    # ---- the engine -------------------------------------------------------------------------------------------------------
    now[0] = "motor"; R0, R1 = .985, 1.440; P = [1.045 + i * .108 for i in range(4)]
    prism("block", [(-.100, .25), (.100, .25), (.118, .32), (.112, .53), (-.112, .53), (-.118, .32)], R0, R1)
    prism("gloss", [(-.085, .175), (.085, .175), (.110, .255), (-.110, .255)], R0 + .02, R1 - .02)
    for i in range(4): box("block", (.112, 1.03 + i * .105, .33), (.122, 1.09 + i * .105, .50), .008); box("block", (-.122, 1.03 + i * .105, .33), (-.112, 1.09 + i * .105, .50), .008)
    prism("cast", [(-.112, .528), (.112, .528), (.120, .560), (.138, .640), (.138, .666), (-.138, .666), (-.138, .640), (-.120, .560)], R0, R1)   # head
    prism("ink", [(-.143, .666), (.143, .666), (.143, .671), (-.143, .671)], R0 - .002, R1 + .002)                                                # gasket
    # Two flat-topped cam covers on a wide foot, and the black cover over the spark plugs between them.
    for k in (-1, 1):
        prism("cover", [(k * x, z) for x, z in ((.043, .671), (.146, .671), (.146, .680), (.043, .680))], R0 - .004, R1 + .003, 40, .002)
        prism("cover", [(k * x, z) for x, z in ((.047, .678), (.140, .678), (.138, .706), (.124, .732), (.118, .736), (.054, .736), (.047, .730))], R0, R1, 40, .004)
        for y in (R0 + .040, R1 - .036) if k < 0 else (R0 + .040,):
            for x in (.060, .113): bolt((k * x, y, .7362), r=.0068)
        for x in (.060, .113) if k > 0 else (): bolt((x, R1 - .105, .7362), r=.0068)
    box("black", (-.049, R0 + .003, .672), (.049, R1 - .002, .712), .004)
    for y in P: turned("black", (0, y, .711), (0, 0, 1), [(0, .034), (.005, .033), (.005, .022), (0, .021)], 20)
    for y in P[:-1]: box("dark", (-.040, y + .050, .7115), (.040, y + .058, .7145), .001)
    text("ink", "TWIN CAM", .046, (.086, 1.255, .7376), (0, -1, 0), (1, 0, 0), .128); text("blue", "16 VALVE", .046, (.086, 1.102, .7376), (0, -1, 0), (1, 0, 0), .128)
    text("ink", "DOHC", .046, (-.086, 1.243, .7376), (0, -1, 0), (1, 0, 0), .104); text("ink", "1600", .046, (-.086, 1.113, .7376), (0, -1, 0), (1, 0, 0), .090)
    # Oil cap: big, with grips round the edge.
    turned("gloss", (.090, 1.398, .735), (0, 0, 1), [(0, .026), (.008, .027), (.009, .031), (.022, .031), (.0245, .027), (.0235, .020), (.0235, 0)], 28)
    for i in range(12): t = 2 * math.pi * i / 12; turned("gloss", (.090 + .031 * math.cos(t), 1.398 + .031 * math.sin(t), .744), (0, 0, 1), [(0, .0042), (.0135, .0042), (.0135, 0)], 6)
    # Distributor, low at the front on the exhaust side, and the leads that come to it across the cover.
    D, W = Vector((-.140, 1.392, .612)), Vector((-.86, .10, .16)).normalized(); U = Vector((0, 0, 1)); U = (U - W * U.dot(W)).normalized(); V = W.cross(U)
    turned("cast", D, W, [(0, .026), (.022, .026), (.026, .036), (.044, .037), (.044, 0)], 20); turned("black", D + W * .043, W, [(0, .040), (.010, .040), (.013, .036), (.034, .033), (.038, .028), (.038, 0)], 24)
    box("dark", tuple(D + W * .020 + Vector((-.022, .022, -.012))), tuple(D + W * .020 + Vector((.012, .058, .018))), .004); plug(D + W * .03 + Vector((0, .045, -.012)), (-.2, .5, -.8))
    ends = []
    for i in range(5):
        t = 2 * math.pi * i / 4 + .78; c = D + W * .078 + ((U * math.cos(t) + V * math.sin(t)) * .021 if i < 4 else Vector()); turned("rubber", c, W, [(0, .0085), (.016, .008), (.020, .0062), (.020, 0)], 10); ends.append(c + W * .018)
    order = [0, 3, 1, 2]
    for i, y in enumerate(P):
        turned("rubber", (0, y, .713), (0, 0, 1), [(0, .019), (.004, .018), (.006, .012), (.022, .0105), (.026, .007), (.026, 0)], 16)
        e = ends[order[i]]; q = 1.322 + i * .0125
        tube("rubber", [(0, y, .734), (-.012, y + .012, .7455), (-.045, (y + q) / 2 + .01, .7455), (-.095, q + .008, .7445), (-.150, q + .012, .738), (-.212, 1.372 + i * .008, .705), tuple(e + W * .022 + U * .012), tuple(e)], .0046, 8, 4)
    box("gloss", (-.106, 1.322, .7385), (-.093, 1.376, .7475), .002)
    tube("rubber", [tuple(ends[4]), tuple(ends[4] + W * .030), (-.330, 1.40, .672), (-.430, 1.375, .720), (-.500, 1.340, .738), (-.505, 1.335, .720)], .0046, 8, 5)
    # Timing cover: flange, ribbed face, the engine's code; below it the lower half.
    top = [(-.150, .505), (.150, .505), (.158, .690), (.146, .726), (.120, .738), (-.120, .738), (-.146, .726), (-.158, .690)]
    prism("black", [(x * 1.03, .505 + (z - .505) * 1.018) for x, z in top], R1 + .003, R1 + .013, 40, .002); prism("black", top, R1 + .010, R1 + .040, 40, .007)
    for i in range(21): z = .520 + i * .0092; box("black", (-.137, R1 + .036, z), (.137, R1 + .0425, z + .0046), 0)
    box("ink", (-.118, R1 + .038, .552), (-.030, R1 + .0432, .582), .001); text("plate", "4A-GE", .030, (-.074, R1 + .0432, .5665), (-1, 0, 0), (0, 0, 1), .076, .0010)
    for x, z in ((-.147, .705), (.147, .705), (-.140, .520), (.140, .520)): bolt((x, R1 + .039, z), (0, 1, 0), .006)
    prism("black", [(-.092, .24), (.092, .24), (.112, .40), (.132, .505), (-.132, .505), (-.112, .40)], R1 + .004, R1 + .038, 40, .005)
    turned("cast", (0, 1.478, FAN.z), (0, 1, 0), [(0, .050), (.012, .046), (.020, .020), (.020, 0)], 22)                                             # water pump
    # Water outlet with the thermostat housing, sensors, dipstick, lifting eye.
    turned("cast", (.105, 1.425, .600), (0, 1, 0), [(0, .028), (.040, .028), (.042, .022), (.078, .022), (.078, 0)], 18); clamp((.105, 1.497, .600), (0, 1, 0), .0205)
    tube("metal", [(-.128, 1.425, .40), (-.155, 1.430, .56), (-.164, 1.436, .690)], .0045, 8, 4); turned("yellow", (-.164, 1.436, .686), (0, 0, 1), [(0, .007), (.022, .010), (.026, .008), (.026, 0)], 10)
    box("cast", (-.030, .974, .670), (.010, .984, .748), .002); turned("ink", (-.010, .9835, .735), (0, 1, 0), [(0, .007), (.0012, .007), (.0012, 0)], 14)
    # Alternator with its cooling slots and bracket.
    turned("cast", (ALT.x, 1.490, ALT.z), (0, -1, 0), [(0, 0), (0, .040), (.010, .056), (.030, .058), (.034, .061), (.044, .061), (.048, .058), (.075, .058), (.095, .046), (.095, 0)], 28)
    for i in range(14): t = i * math.pi / 7; c = Vector((ALT.x + .046 * math.cos(t), 1.4895, ALT.z + .046 * math.sin(t))); rod("ink", c - Vector((math.cos(t), 0, math.sin(t))) * .010, c + Vector((math.cos(t), 0, math.sin(t))) * .010, .0035, 6)
    for i in range(12): t = i * math.pi / 6; box("ink", (ALT.x + .0585 * math.cos(t) - .004, 1.422, ALT.z + .0585 * math.sin(t) - .004), (ALT.x + .0585 * math.cos(t) + .004, 1.440, ALT.z + .0585 * math.sin(t) + .004), 0)
    box("metal", (.100, 1.468, .548), (.225, 1.476, .566), .003); bolt((.214, 1.476, .557), (0, 1, 0), .007); box("block", (.100, 1.43, .425), (.200, 1.46, .455), .004); plug((ALT.x + .02, 1.395, ALT.z + .02), (.1, -1, .2), "dark")
    # Air conditioning compressor, low on the exhaust side.
    rod("cast", (AC.x, 1.350, AC.z), (AC.x, 1.515, AC.z), .052, 24)
    for y in (1.385, 1.430, 1.475): turned("cast", (AC.x, y, AC.z), (0, 1, 0), [(0, .055), (.008, .055), (.008, 0)], 24)
    box("block", (-.180, 1.37, .32), (-.105, 1.49, .36), .006); tube("rubber", [(AC.x - .01, 1.40, AC.z + .05), (AC.x - .03, 1.42, .530), (-.330, 1.52, .580), (-.340, 1.62, .560)], .010, 8); plug((AC.x + .02, 1.45, AC.z + .05), (0, 0, 1), "dark")
    # Exhaust side: manifold under a pressed heat shield, downpipe.
    for i, y in enumerate(P): box("iron", (-.142, y - .034, .568), (-.130, y + .034, .622), .004); tube("iron", [(-.135, y, .595), (-.180, y, .588), (-.215, y + (1.19 - y) * .35, .535), (-.215, 1.15 + i * .032, .440)], .019, 10, 4)
    tube("iron", [(-.215, 1.20, .46), (-.218, 1.19, .38), (-.205, 1.12, .28), (-.170, 1.00, .21)], .028, 12, 4)
    s = [(-.148, .640), (-.176, .650), (-.232, .628), (-.256, .574), (-.258, .500)]; shield = s + [(x + .004, z - .004) for x, z in reversed(s)]
    prism("shield", shield, 1.020, 1.330, 30)
    for y in (1.045, 1.190):
        g = [(-.166, .651), (-.180, .6555), (-.236, .6325), (-.2605, .576), (-.261, .520), (-.250, .520), (-.226, .620), (-.176, .643)]; loft("shield", [[(x, yy, z) for x, z in g] for yy in (y, y + .115)], 30, .004)
    for y in (1.032, 1.175, 1.318): bolt((-.162, y, .646), (-.3, 0, 1), .0065, "zinc")
    # Inlet side: eight runners that sweep out and up into the plenum, which narrows towards the back; flange and butterflies' rod.
    box("cast", (.136, R0 + .018, .566), (.150, R1 - .018, .628), .005); box("cast", (.176, R0 + .018, .560), (.190, R1 - .018, .618), .004)
    for y in P:
        for d in (-.021, .021): tube("cast", [(.145, y + d, .598), (.200, y + d, .580), (.262, y + d, .584), (.302, y + d, .616), (.312, y + d, .660)], .0180, 10, 5)
    rod("zinc", (.183, 1.000, .622), (.183, 1.440, .622), .0035, 8); turned("dark", (.183, 1.436, .612), (0, 1, 0), [(0, .024), (.006, .024), (.010, .018), (.014, .006), (.014, 0)], 18)
    def plenum(y, s, dz=0.): return [(.306 + (x - .306) * s, y, .690 + dz + (z - .690) * s) for x, z in ((.246, .652), (.366, .652), (.374, .666), (.372, .700), (.352, .734), (.340, .741), (.262, .745), (.250, .738), (.240, .700), (.240, .664))]
    loft("cast", [plenum(1.004, .60, -.012), plenum(1.018, .80, -.006), plenum(1.062, 1), plenum(1.325, 1), plenum(1.372, .84), plenum(1.392, .74)], 38, .0035)
    box("ink", (.284, 1.148, .7435), (.324, 1.234, .7455), .002); text("plate", "T-VIS", .032, (.304, 1.191, .7455), (0, -1, 0), (1, 0, 0), .068, .0006)
    for y in (1.075, 1.31): bolt((.300, y, .7435), r=.005)
    # Throttle: body, linkage in yellow zinc, cable, and the rubber elbow to the flow meter.
    turned("cast", (.306, 1.388, .690), (0, 1, 0), [(0, .046), (.008, .046), (.010, .037), (.050, .037), (.052, .041), (.060, .041), (.060, 0)], 24)
    turned("zinc", (.346, 1.420, .694), (1, 0, 0), [(0, .010), (.006, .010), (.006, .022), (.011, .022), (.011, .007), (.016, .007), (.016, 0)], 18); box("zinc", (.350, 1.398, .706), (.358, 1.444, .730), .001); rod("metal", (.262, 1.420, .694), (.350, 1.420, .694), .005, 8)
    box("dark", (.240, 1.402, .672), (.266, 1.440, .712), .004); plug((.250, 1.404, .690), (0, -1, .1), "dark")
    tube("rubber", [(.354, 1.420, .728), (.372, 1.30, .752), (.385, 1.10, .760), (.350, .985, .760), (.330, .962, .755)], .0042, 7)
    tube("rubber", [(.306, 1.440, .690), (.308, 1.490, .686), (.338, 1.535, .672), (.388, 1.553, .656)], .038, 18, 6); tube("rubber", [(.380, 1.552, .657), (.424, 1.556, .650)], .036, 18, ribs=10)
    clamp((.306, 1.443, .690), (0, 1, 0), .0395); clamp((.414, 1.556, .651), (1, 0, -.1), .0375)
    # Fuel rail, injectors with their plugs, regulator, return line.
    rod("cast", (.196, 1.005, .662), (.196, 1.412, .662), .010, 12); turned("zinc", (.196, 1.000, .662), (0, -1, 0), [(0, .012), (.006, .020), (.010, .020), (.018, .014), (.020, 0)], 16)
    turned("zinc", (.196, 1.412, .662), (0, 1, 0), [(0, .012), (.012, .012), (.012, .008), (.020, .008), (.020, 0)], 6)
    for y in P: turned("black", (.172, y, .632), (.45, 0, .9), [(0, .0075), (.008, .0105), (.026, .0105), (.030, .008), (.030, 0)], 10); plug((.168, y, .650), (-.55, .3, .75), "yellow" if y < 1.1 else "dark")
    tube("rubber", [(.150, 1.010, .684), (.156, 1.10, .682), (.156, 1.30, .682), (.170, 1.40, .672), (.150, 1.43, .640)], .0055, 7, ribs=16)
    # Breather from the cam cover, servo and vacuum hoses, heater hoses to the firewall.
    turned("metal", (.118, 1.180, .716), (.9, 0, .45), [(0, .0075), (.022, .0075), (.022, 0)], 12); tube("rubber", [(.130, 1.180, .722), (.165, 1.178, .738), (.205, 1.182, .728), (.244, 1.190, .708)], .0095, 10, 5); clamp((.140, 1.180, .7285), (.9, 0, .4), .0108)
    tube("rubber", [(.306, 1.010, .688), (.300, .985, .716), (.330, .985, .746), (.350, .965, .755)], .0085, 10)
    tube("rubber", [(.268, 1.360, .728), (.236, 1.395, .742), (.214, 1.350, .700), (.200, 1.300, .690)], .0038, 6); tube("rubber", [(.330, 1.375, .727), (.386, 1.405, .720), (.388, 1.440, .690), (.350, 1.445, .650), (.200, 1.442, .612)], .0038, 6)
    tube("blue", [(.246, 1.105, .690), (.224, 1.080, .714), (.206, 1.030, .708), (.183, .995, .660)], .0034, 6)
    for x, z in ((.060, .612), (.105, .600)): tube("rubber", [(x, 1.000, z), (x + .004, .968, z + .030), (x - .010, .966, z + .085), (x - .020, .945, z + .105)], .0115, 10); clamp((x, .994, z + .004), (0, -1, .4), .0125)
    tube("rubber", [(.090, 1.004, .690), (.090, .980, .705), (.150, .972, .735), (.235, .985, .735), (.285, 1.012, .716)], .0078, 8)
    plug((-.060, .984, .640), (0, -1, .3)); plug((.030, .984, .650), (0, -1, .3), "dark"); tube("rubber", [(-.060, .952, .650), (-.070, .955, .700), (-.100, .970, .760)], .005, 6)

    # ---- what turns ---------------------------------------------------------------------------------------------------------
    now[0] = "fan"
    turned("cast", (FAN.x, CRANK.y - .014, FAN.z), (0, 1, 0), [(0, 0), (0, .056), (.006, .056), (.010, .047), (.018, .047), (.022, .056), (.028, .056), (.028, .020), (.052, .020)], 28)
    turned("cast", (FAN.x, CRANK.y + .036, FAN.z), (0, 1, 0), [(0, .020), (.002, .046), (.030, .044), (.036, .030), (.040, .022), (.040, 0)], 24)
    for i in range(12): t = i * math.pi / 6; box("cast", (FAN.x + .036 * math.cos(t) - .002, CRANK.y + .064, FAN.z + .036 * math.sin(t) - .002), (FAN.x + .036 * math.cos(t) + .002, CRANK.y + .071, FAN.z + .036 * math.sin(t) + .002), 0)
    turned("cream", (FAN.x, FAN.y - .012, FAN.z), (0, 1, 0), [(0, .046), (0, .058), (.026, .058), (.026, .046)], 28)
    for i in range(7):
        T = Matrix.Translation(FAN) @ Matrix.Rotation(2 * math.pi * i / 7, 4, "Y"); rings = []
        for r, w, tilt, lean in ((.052, .022, 40, 0), (.080, .029, 36, .002), (.110, .035, 31, .006), (.140, .039, 27, .012), (.162, .038, 24, .018)):
            t = math.radians(tilt); d = Vector((math.cos(t), math.sin(t), 0)) * w; q = Vector((-math.sin(t), math.cos(t), 0)); c = Vector((lean, 0, r))
            rings.append([tuple(T @ (c + e)) for e in (-d, -d * .4 + q * .0045, d * .4 + q * .0045, d, d * .4 + q * .0015, -d * .4 + q * .0015)])
        loft("text:cream", rings, 50)
    def pulley(at, r, grooves=1, m="gloss"):
        v = [(0, 0)]
        for g in range(grooves): b = g * .026; v += [(b, r + .005), (b + .006, r + .005), (b + .010, r - .004), (b + .018, r - .004), (b + .022, r + .005)]
        e = grooves * .026 + .002; v += [(e, r + .005), (e, r - .008), (e - .008, r - .010), (e - .008, .016), (e + .002, .014), (e + .002, 0)]
        turned(m, at - Vector((0, .014, 0)), (0, 1, 0), v, 26); turned("metal", at + Vector((0, e - .013, 0)), (0, 1, 0), [(0, .011), (.008, .011), (.009, .009), (.009, 0)], 6)
        for i in range(4): t = math.pi / 2 * i; turned("metal", (at.x + r * .55 * math.cos(t), at.y - .014 + e - .0085, at.z + r * .55 * math.sin(t)), (0, 1, 0), [(0, r * .15), (.0018, r * .15), (.0018, 0)], 10)
    now[0] = "pulley_crank"; pulley(CRANK, .062, 2)
    now[0] = "pulley_alt"; pulley(ALT, .032, 1, "metal")
    now[0] = "pulley_ac"; pulley(AC, .050)
    # Two belts, each with a picture that runs along it so the mod can make it travel. The outline is the hull of the circles.
    def belt(name, y, circles):
        now[0] = name; pts = []; half = []
        for c, r in circles: pts += [(c.x + r * math.cos(a), c.z + r * math.sin(a)) for a in (2 * math.pi * i / 48 for i in range(48))]
        pts = sorted(pts)
        for seq in (pts, pts[::-1]):
            h = []
            for q in seq:
                while len(h) > 1 and (h[-1][0] - h[-2][0]) * (q[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (q[0] - h[-2][0]) <= 0: h.pop()
                h.append(q)
            half += h[:-1]
        n = len(half); mid = Vector((sum(q[0] for q in half) / n, sum(q[1] for q in half) / n)); run = [0]
        for i in range(n): run.append(run[-1] + math.dist(half[i], half[(i + 1) % n]))
        y0, y1 = y - .0055, y + .0075; v = []
        for x, z in half: d = (Vector((x, z)) - mid).normalized() * .0065; v += [(x, y0, z), (x, y1, z), (x + d.x, y1, z + d.y), (x + d.x, y0, z + d.y)]
        f = [(i * 4 + j, i * 4 + (j + 1) % 4, ((i + 1) % n) * 4 + (j + 1) % 4, ((i + 1) % n) * 4 + j) for i in range(n) for j in range(4)]
        o = add(solid("belt", "belt", v, f, smooth=50)); uv = o.data.uv_layers.active.data; turns = round(run[-1] / .12)
        for p in o.data.polygons:
            ids = [i // 4 for i in p.vertices]; wrap = max(ids) - min(ids) > 1
            for l, i in zip(p.loop_indices, ids): uv[l].uv = (run[n if wrap and i == 0 else i] / run[-1] * turns, .5)
    belt("belt", CRANK.y, ((CRANK, .063), (ALT, .033), (FAN, .051))); belt("belt_ac", AC.y, ((CRANK, .063), (AC, .051)))
    # The rod lies along the nose panel and swings up under the bonnet.
    now[0] = "rod"
    rod("metal", ROD, ROD + Vector((ROD_LONG, 0, 0)), .0045, 8); turned("black", ROD - Vector((.012, 0, 0)), (1, 0, 0), [(0, 0), (0, .009), (.024, .009), (.024, 0)], 8)
    turned("rubber", ROD + Vector((ROD_LONG * .55, 0, 0)), (1, 0, 0), [(0, 0), (0, .0075), (.12, .0075), (.12, 0)], 8)
    return {n: join(n, p) for n, p in parts.items()}

def bake(parts, picture):
    """One picture for everything but paint and belts: colour, wear, and the soft shadow in every corner. Two materials stay, bare
    metal and the rest. picture: where to save it, or None when only the parts are wanted (the picture is the same for both cabins)."""
    objs = list(parts.values()); mine = lambda m: m.name.startswith("bay:")
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
        for p in o.data.polygons: p.select = mine(o.data.materials[p.material_index])
    bpy.context.view_layer.objects.active = objs[0]
    bpy.context.scene.tool_settings.use_uv_select_sync = False
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_mode(type="FACE"); bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.0012, margin_method="FRACTION"); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="FRACTION", margin=.0011, shape_method="CONCAVE"); bpy.ops.object.mode_set(mode="OBJECT")
    # The top rows of the picture hold one patch of plain colour each, for lettering.
    names = list(STUFF); patch = 16; top = 1 - patch / SIZE
    for o in objs:
        uv = o.data.uv_layers.active.data
        for p in o.data.polygons:
            m = o.data.materials[p.material_index].name
            for l in p.loop_indices:
                if m.startswith("bay:"): uv[l].uv.y *= top
                elif m.startswith("text:"): uv[l].uv = ((names.index(m[5:]) + .5) * patch / SIZE, 1 - patch / 2 / SIZE)
    if picture:
        im = bpy.data.images.new("engine", SIZE, SIZE); im.colorspace_settings.name = "sRGB"
        for m in bpy.data.materials:
            if not m.use_nodes: m.use_nodes = True
            t = m.node_tree; pic = t.nodes.new("ShaderNodeTexImage"); pic.image = im; t.nodes.active = pic
            if not mine(m): continue
            metal = STUFF[m.name[4:]][3]; out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
            ao, noise, ramp, mix, shade, glow = (t.nodes.new("ShaderNode" + n) for n in ("AmbientOcclusion", "TexNoise", "MapRange", "MixRGB", "Math", "Emission"))
            ao.samples = 32; ao.inputs["Distance"].default_value = .09
            noise.inputs["Scale"].default_value = 38; noise.inputs["Detail"].default_value = 5
            where = t.nodes.new("ShaderNodeTexCoord"); t.links.new(where.outputs["Object"], noise.inputs["Vector"])
            ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = .3, .7; ramp.inputs["To Min"].default_value, ramp.inputs["To Max"].default_value = (.80, 1.06) if metal else (.90, 1.05)
            t.links.new(noise.outputs[0], ramp.inputs["Value"]); shade.operation = "MULTIPLY_ADD"; shade.inputs[1].default_value, shade.inputs[2].default_value = .82, .18
            t.links.new(ao.outputs["AO"], shade.inputs[0]); mul = t.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; t.links.new(shade.outputs[0], mul.inputs[0]); t.links.new(ramp.outputs["Result"], mul.inputs[1])
            mix.blend_type = "MULTIPLY"; mix.inputs["Fac"].default_value = 1; mix.inputs["Color1"].default_value = m.diffuse_color; t.links.new(mul.outputs[0], mix.inputs["Color2"])
            t.links.new(mix.outputs[0], glow.inputs["Color"]); t.links.new(glow.outputs[0], out.inputs["Surface"])
        # Baked as one object, so parts shade each other but nothing else of the car does.
        copies = []
        for o in objs:
            c = o.copy(); c.data = o.data.copy(); bpy.context.scene.collection.objects.link(c); copies.append(c)
        hidden = [o for o in bpy.data.objects if o not in copies and not o.hide_render]
        for o in hidden: o.hide_render = True
        bpy.ops.object.select_all(action="DESELECT")
        for c in copies: c.select_set(True)
        bpy.context.view_layer.objects.active = copies[0]; bpy.ops.object.join(); one = bpy.context.view_layer.objects.active
        s = bpy.context.scene; s.render.engine = "CYCLES"; s.cycles.samples = 8; s.cycles.device = "CPU"
        bpy.ops.object.bake(type="EMIT", margin=3, use_clear=True)
        px = np.array(im.pixels[:], np.float32).reshape(SIZE, SIZE, 4); px[-patch:] = (0, 0, 0, 1)
        for i, c in enumerate(STUFF.values()): px[-patch:, i * patch:(i + 1) * patch, :3] = c[:3]
        im.pixels = px.ravel().tolist(); im.filepath_raw = picture; im.file_format = "PNG"; im.save(); im.pack()
        bpy.data.objects.remove(one)
        for o in hidden: o.hide_render = False
    for o in objs:
        names = [m.name for m in o.data.materials]; final = ["engine" if n.startswith("text:") else n if not n.startswith("bay:") else "engine_metal" if STUFF[n[4:]][3] else "engine" for n in names]
        kinds = sorted(set(final)); to = [kinds.index(final[p.material_index]) for p in o.data.polygons]; o.data.materials.clear()
        for k in kinds: o.data.materials.append(bpy.data.materials[k])
        o.data.polygons.foreach_set("material_index", to); o.data.update()

"""Turns Lexyc16's AE86 (assets/source/*.glb, CC BY 4.0) into the game car.
Run from the project folder: blender -b --factory-startup -P tools/prepare.py -- assets/ae86.bin [check.blend]
And then for the left-hand-drive car, of which only the parts that differ are written: ... -- assets/ae86_left.bin --left [check.blend]

Splits pop-ups, bonnet, lamps and wheels, adds an interior, spoilers and a lip, turns the door lettering into
geometry, packs the few textures into one 1024 px atlas and makes two simpler versions for distance."""
import math, os, sys
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
import bay, cabin, export
args = sys.argv[sys.argv.index("--") + 1:]
LEFT = "--left" in args; args = [a for a in args if a != "--left"]
DRIVER = -1 if LEFT else 1  # the side the driver sits on
SRC = os.path.join(HERE, "..", "assets", "source", "toyota_corolla_ae86_trueno.glb")
TMP = bpy.app.tempdir
OPEN = 50  # degrees the bonnet opens; Bay.HoodAngle in the mod
FOLD = 66  # degrees between raised and closed pop-ups; Core.FoldAngle in the mod
# The game's people are large: seated, their hair ends 1.2 m above the seat point (measured in game). The car grows to the
# height of the game's own Shitbox (1.45 m), part of it by a taller cabin above the belt line.
GROW, BELT, TALL = 1.10, .86, 1.12

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
col = bpy.context.scene.collection
raw = {o.name: o for o in bpy.data.objects if o.type == "MESH"}
# Front to +y, wheels on z=0, real length.
NORM = Matrix.Scale(4.205 / 9.656, 4) @ Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Translation((-.0355, -.255, .935))
for o in raw.values():
    mw = o.matrix_world.copy(); o.parent = None; o.data.transform(NORM @ mw); o.matrix_world = Matrix.Identity(4)
    for v in o.data.vertices: v.co.z += max(0, v.co.z - BELT) * (TALL - 1)

# ---- materials ----------------------------------------------------------------------------------------------------
def mat(name, rgb, metallic=0., smooth=.4, a=1., tex="", emission=0.):
    m = bpy.data.materials.new(name); m.diffuse_color = (*rgb, a)
    m["metallic"], m["smoothness"], m["emission"], m["texture"] = metallic, smooth, emission, tex
    m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Metallic"].default_value = metallic; b.inputs["Roughness"].default_value = 1 - smooth; b.inputs["Alpha"].default_value = a
    return m
for m in list(bpy.data.materials): m.name = "src_" + m.name
mat("paint", (.93, .93, .91), .0, .72); mat("paint2", (.93, .93, .91), .0, .72); mat("bonnet", (.018, .018, .02), .0, .6); mat("black", (.022, .022, .024), .0, .3)
mat("tyre", (.03, .03, .032), .0, .15); mat("rim", (.10, .10, .105), .75, .55); mat("glass", (.03, .035, .04), .0, .95, .5)
mat("engine", (1, 1, 1), .0, .42, tex="engine"); mat("engine_metal", (1, 1, 1), .55, .48, tex="engine"); mat("belt", (1, 1, 1), .0, .25, tex="belt")
mat("amber", (.85, .30, .02), .0, .8); mat("lens", (.75, .76, .78), .1, .85); mat("cup", (.90, .89, .86), .0, .25); mat("atlas", (1, 1, 1), .0, .30, tex="atlas"); mat("gauges", (1, 1, 1), .0, .5, tex="atlas", emission=.7); mat("clock", (1, 1, 1), .0, .3, tex="atlas", emission=1.8)

# ---- helpers ------------------------------------------------------------------------------------------------------
def islands(bm):
    left = set(bm.faces); out = []
    while left:
        st = [left.pop()]; part = [st[0]]
        while st:
            for e in st.pop().edges:
                for g in e.link_faces:
                    if g in left: left.discard(g); st.append(g); part.append(g)
        out.append(part)
    return out

def cut(name, want, per_island=True):
    """Moves the faces `want` picks out of raw[name] into a new object. want(lo, hi) for islands, want(face) else."""
    src = raw[name]; bm = bmesh.new(); bm.from_mesh(src.data)
    if per_island:
        w = bm.copy(); bmesh.ops.remove_doubles(w, verts=w.verts, dist=1e-5)
        # Weld on a copy only to find what belongs together; the original keeps its split normals.
        boxes = []
        for part in islands(w):
            co = [v.co for f in part for v in f.verts]
            lo = Vector([min(c[i] for c in co) for i in range(3)]); hi = Vector([max(c[i] for c in co) for i in range(3)])
            if want(lo, hi): boxes.append({tuple(round(x, 4) for x in f.calc_center_median()) for f in part})
        picked = set().union(*boxes) if boxes else set()
        faces = [f for f in bm.faces if tuple(round(x, 4) for x in f.calc_center_median()) in picked]
        w.free()
    else:
        faces = [f for f in bm.faces if want(f)]
    assert faces, "nothing picked from " + name
    idx = {f.index for f in faces}; bm.free()
    new = src.copy(); new.data = src.data.copy(); col.objects.link(new)
    for o, drop in ((new, lambda i: i not in idx), (src, lambda i: i in idx)):
        b = bmesh.new(); b.from_mesh(o.data); b.faces.ensure_lookup_table()
        bmesh.ops.delete(b, geom=[f for f in b.faces if drop(f.index)], context="FACES"); b.to_mesh(o.data); b.free()
    return new

def paint(o, name):
    o.data.materials.clear(); o.data.materials.append(bpy.data.materials[name])
    for p in o.data.polygons: p.material_index = 0
    if name != "atlas" and o.data.uv_layers:
        uv = o.data.uv_layers.active.data
        uv.foreach_set("uv", np.zeros(len(uv) * 2, dtype=np.float32))
    return o

def join(name, objs):
    for o in objs:
        if not o.data.uv_layers: o.data.uv_layers.new(name="UVMap")
        o.data.uv_layers.active.name = "UVMap"
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1: bpy.ops.object.join()
    objs[0].name = name; return objs[0]

def dup(o, name):
    n = o.copy(); n.data = o.data.copy(); n.name = name; col.objects.link(n); return n

def pivot(o, at, parent=None):
    at = Vector(at); o.data.transform(Matrix.Translation(-at)); o.parent = parent
    o.location = at - (parent.location if parent else Vector()); return o

def simplify(o, ratio):
    m = o.modifiers.new("d", "DECIMATE"); m.ratio = ratio
    bpy.context.view_layer.objects.active = o; bpy.ops.object.select_all(action="DESELECT"); o.select_set(True)
    bpy.ops.object.modifier_apply(modifier="d"); return o

def weld(o, d=1e-4, angle=35):
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=d); bm.to_mesh(o.data); bm.free()
    if o.data.has_custom_normals:
        bpy.context.view_layer.objects.active = o; bpy.ops.mesh.customdata_custom_splitnormals_clear()
    o.data.shade_smooth(); o.data.set_sharp_from_angle(angle=math.radians(angle)); return o

def flatten(o, angle):
    """Merges faces that lie in one plane, material by material: keeps every visible line of the body."""
    m = o.modifiers.new("d", "DECIMATE"); m.decimate_type = "DISSOLVE"; m.angle_limit = math.radians(angle); m.delimit = {"MATERIAL", "UV"}
    bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier="d")
def solid(name, material, verts, faces, bevel=0., uv=None, smooth=40):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); o = bpy.data.objects.new(name, me); col.objects.link(o)
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel: bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES", profile=.6, clamp_overlap=True)
    bm.to_mesh(me); bm.free()
    me.materials.append(bpy.data.materials[material]); l = me.uv_layers.new(name="UVMap")
    if uv:
        for d in l.data: d.uv = uv
    me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(smooth)); return o

def block(name, material, lo, hi, bevel=0., uv=None, rot=None, shear=0.):
    (a, b, c), (d, e, f) = lo, hi
    v = [(x, y + shear * (z - c), z) for z in (c, f) for y in (b, e) for x in (a, d)]
    if rot:
        p = Vector(rot[0]); R = Matrix.Rotation(math.radians(rot[1]), 3, "X"); v = [tuple(R @ (Vector(q) - p) + p) for q in v]
    return solid(name, material, v, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], bevel, uv)

def sweep(name, material, path, profile, uv=None):
    """profile points (out, up) carried along path points (x, y, z, outward dir)."""
    v = [(p[0] + p[3][0] * o, p[1] + p[3][1] * o, p[2] + u) for p in path for o, u in profile]; n = len(profile)
    f = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(path) - 1) for j in range(n)]
    f += [tuple(range(n)), tuple((len(path) - 1) * n + j for j in range(n))]
    return solid(name, material, v, f, uv=uv)

def lathe(name, material, profile, n=32):
    """profile: (x, radius) pairs turned around the axle."""
    m = len(profile); v = [(x, r * math.cos(a), r * math.sin(a)) for a in (2 * math.pi * i / n for i in range(n)) for x, r in profile]
    return solid(name, material, v, [(i * m + j, i * m + (j + 1) % m, ((i + 1) % n) * m + (j + 1) % m, ((i + 1) % n) * m + j) for i in range(n) for j in range(m)])

# ---- atlas: rear lamps, plate, interior colours -------------------------------------------------------------------
ATLAS = np.zeros((cabin.SIZE, cabin.SIZE, 4), np.float32); ATLAS[..., 3] = 1
def pixels(i): return np.array(i.pixels[:], np.float32).reshape(i.size[1], i.size[0], 4)
def uvbox(objs):
    u = np.array([d.uv for o in objs for d in o.data.uv_layers.active.data]); return u.min(0), u.max(0)
def pack(image, objs, x, y, w, h, pad=.004):
    """Copies the part of an image these objects use to a place in the atlas and moves their uvs there."""
    lo, hi = uvbox(objs); lo, hi = lo - pad, hi + pad; src = pixels(image); H, W = src.shape[:2]
    gx, gy = np.meshgrid(lo[0] + (np.arange(w) + .5) / w * (hi[0] - lo[0]), lo[1] + (np.arange(h) + .5) / h * (hi[1] - lo[1]))
    acc = 0; n = 3  # supersampled, so shrinking does not flicker
    for sx in range(n):
        for sy in range(n):
            px = np.clip(((gx + ((sx + .5) / n - .5) * (hi[0] - lo[0]) / w) % 1) * W, 0, W - 1).astype(int)
            py = np.clip(((gy + ((sy + .5) / n - .5) * (hi[1] - lo[1]) / h) % 1) * H, 0, H - 1).astype(int); acc = acc + src[py, px]
    ATLAS[y:y + h, x:x + w, :3] = (acc / n / n)[..., :3]
    for o in objs:
        for d in o.data.uv_layers.active.data:
            d.uv = ((x + (d.uv[0] - lo[0]) / (hi[0] - lo[0]) * w) / cabin.SIZE, (y + (d.uv[1] - lo[1]) / (hi[1] - lo[1]) * h) / cabin.SIZE)
sheet = pixels(bpy.data.images.load(os.path.join(HERE, "..", "assets", "cabin.png"))); on = sheet[..., 3] > .5; ATLAS[on, :3] = sheet[on, :3]
SW = {}
for i, (n, c) in enumerate({"dark": (.17, .17, .18), "mid": (.24, .24, .25), "trim": (.42, .42, .42), "black": (.085, .085, .09), "carpet": (.13, .13, .14), "metal": (.55, .55, .57),
                            "roof": (.60, .55, .46), "orange": (1., .62, .18), "glassy": (.34, .38, .42), "off": (0, 0, 0),
                            "rubber": (.055, .055, .06), "iron": (.20, .19, .18), "white": (.80, .80, .76), "red": (.62, .06, .05), "blue": (.07, .16, .42), "yellow": (.85, .62, .10)}.items()):
    ATLAS[0:64, i * 64:i * 64 + 64, :3] = c; SW[n] = ((i * 64 + 32) / cabin.SIZE, 32 / cabin.SIZE)
images = {i.name: i for i in bpy.data.images}
pack(images["Image_0"], [raw["Object_6"], raw["Object_12"]], 0, 768, 1024, 192)
pack(images["Image_1"], [raw["Object_30"], raw["Object_33"]], 0, 384, 512, 256)

# ---- take the body apart ------------------------------------------------------------------------------------------
near = lambda a, b, d=.03: abs(a - b) < d
pop = {}
for s, k in (("l", -1), ("r", 1)):
    side = lambda lo, hi, k=k: (lo.x + hi.x) * k > .1
    lid = paint(cut("Object_5", lambda lo, hi: side(lo, hi) and near(lo.y, 1.72) and near(hi.y, 1.96)), "bonnet")
    lens = paint(cut("Object_8", lambda lo, hi: side(lo, hi) and lo.y > 1), "lens")
    pop[s] = (lid, lens)
hatch = [paint(cut("Object_4", lambda lo, hi: near(lo.y, -2.03) and near(hi.y, -.95)), "paint"),
         paint(cut("Object_4", lambda lo, hi: near(lo.y, -1.76) and near(hi.y, -1.07)), "paint"),
         paint(cut("Object_5", lambda lo, hi: near(lo.y, -1.79) and near(hi.y, -1.04)), "black")]
hatch_glass = paint(cut("Object_9", lambda lo, hi: near(lo.y, -1.76) and near(hi.y, -1.07)), "glass")
hood = cut("Object_5", lambda f: f.normal.z > .55 and .70 < f.calc_center_median().y < 1.99 and abs(f.calc_center_median().x) < .70 and f.calc_center_median().z > .52, False)
# The floors under the pop-ups have the bonnet's colour but stay when it opens.
raw["hood"] = hood; nose = cut("hood", lambda lo, hi: hi.z < .58)
ind = {}
for s, k in (("l", -1), ("r", 1)):
    side = lambda lo, hi, k=k: (lo.x + hi.x) * k > .1
    ind["lamp_ind_" + s] = paint(cut("Object_7", lambda lo, hi: side(lo, hi) and lo.y > 1.99), "amber")
    ind["lamp_ind_" + s] = join("lamp_ind_" + s, [ind["lamp_ind_" + s], paint(cut("Object_6", lambda lo, hi: side(lo, hi) and max(abs(lo.x), abs(hi.x)) > .6), "amber")])
reverse = paint(cut("Object_12", lambda lo, hi: min(abs(lo.x), abs(hi.x)) < .3), "atlas")
brake = join("lamp_brake", [paint(raw["Object_12"], "atlas"), paint(raw["Object_6"], "atlas")])
big = cut("Object_5", lambda lo, hi: hi.y - lo.y > 4)
# Lower doors with their moulding, and the rear bumper: the same colour as the sills between them.
low_panels = cut("Object_5", lambda lo, hi: hi.z < .6 and (hi.y - lo.y > 1.2 and max(abs(lo.x), abs(hi.x)) > .78 or lo.y < -2.1))
trims = raw["Object_5"]
mirror_edge = paint(cut("Object_4", lambda lo, hi: hi.y - lo.y < .03 and near(lo.y, .41) and lo.z > .8), "black")  # white in the source, on one mirror only
wheels = {}
for n, ids in (("fl", ("Object_26", "Object_27", "Object_28")), ("fr", ("Object_22", "Object_23", "Object_24")), ("rl", ("Object_18", "Object_19", "Object_20")), ("rr", ("Object_14", "Object_15", "Object_16"))):
    c = [v.co for i in ids for v in raw[i].data.vertices]
    wheels[n] = (ids, Vector([(min(v[a] for v in c) + max(v[a] for v in c)) / 2 for a in range(3)]))
# The source is turned by 180 degrees, so find each wheel by where it is now.
wheels = {("f" if at.y > 0 else "r") + ("l" if at.x < 0 else "r"): (ids, at) for ids, at in wheels.values()}

# ---- lettering as geometry ----------------------------------------------------------------------------------------
def outline(alpha, eps):
    """Closed outlines of a mask at half height (marching squares), simplified."""
    a = np.pad(alpha, 1); a[abs(a - .5) < .01] = .49  # a crossing exactly on a pixel would belong to two edges
    H, W = a.shape; nxt = {}
    inside = a > .5
    def cross(p, q):
        p, q = sorted((p, q))  # both neighbours must get the very same point
        va, vb = a[p], a[q]; t = (.5 - va) / (vb - va); return (p[1] + (q[1] - p[1]) * t, p[0] + (q[0] - p[0]) * t)
    mixed = np.argwhere((inside[:-1, :-1] != inside[1:, 1:]) | (inside[:-1, 1:] != inside[1:, :-1]) | (inside[:-1, :-1] != inside[:-1, 1:]))
    for y, x in mixed:
        c = [(y, x), (y, x + 1), (y + 1, x + 1), (y + 1, x)]; ins = [bool(inside[p]) for p in c]
        outs = [i for i in range(4) if ins[i] and not ins[(i + 1) % 4]]; ent = [i for i in range(4) if not ins[i] and ins[(i + 1) % 4]]
        for i in outs:
            j = next(k % 4 for k in range(i + 1, i + 5) if k % 4 in ent)
            nxt[tuple(round(v, 4) for v in cross(c[i], c[(i + 1) % 4]))] = tuple(round(v, 4) for v in cross(c[j], c[(j + 1) % 4]))
    loops = []
    while nxt:
        s, p = nxt.popitem(); l = [s]
        while p != s: l.append(p); p = nxt.pop(p)
        if len(l) > 12: loops.append(l)
    def rdp(p):
        if len(p) < 3: return p
        # Distance to the segment, not to the endless line: strokes that hook back pass beyond its ends.
        a_, b_ = np.array(p[0]), np.array(p[-1]); d = b_ - a_; q = np.array(p) - a_
        near_ = np.clip(q @ d / max(d @ d, 1e-12), 0, 1)[:, None] * d; h = np.hypot(*(q - near_).T); i = int(h.argmax())
        return rdp(p[:i + 1])[:-1] + rdp(p[i:]) if h[i] > eps else [p[0], p[-1]]
    out = []
    for l in loops:
        far = max(range(len(l)), key=lambda i: (l[i][0] - l[0][0]) ** 2 + (l[i][1] - l[0][1]) ** 2)
        out.append(rdp(l[:far + 1])[:-1] + rdp(l[far:] + [l[0]])[:-1])
    return [[((x - .5) / (W - 2), (y - .5) / (H - 2)) for x, y in l] for l in out if len(l) > 2]
sys.setrecursionlimit(5000)
img = pixels(images["Image_2"]); mask = img[..., 3] * (1 - img[..., :3].mean(2)); mask = mask[:256 * 2, :2048 * 2].reshape(256, 2, 2048, 2).mean((1, 3))
cu = bpy.data.curves.new("txt", "CURVE"); cu.dimensions = "2D"; cu.fill_mode = "FRONT"
for l in outline(mask, .7):
    s = cu.splines.new("POLY"); s.points.add(len(l) - 1); s.use_cyclic_u = True
    for p, (x, y) in zip(s.points, l): p.co = (x * 8, y, 0, 1)
co = bpy.data.objects.new("txt", cu); col.objects.link(co); bpy.context.view_layer.update()
flat = bpy.data.meshes.new_from_object(co.evaluated_get(bpy.context.evaluated_depsgraph_get()))
dec = raw["Object_38"].data; dec.calc_loop_triangles(); duv = dec.uv_layers.active.data
tri = list(dec.loop_triangles); tree = BVHTree.FromPolygons([(duv[l].uv[0], duv[l].uv[1], 0) for t in tri for l in t.loops], [(i * 3, i * 3 + 1, i * 3 + 2) for i in range(len(tri))])
from mathutils.geometry import barycentric_transform
# Cut the letters where the door bends; a large flat triangle would dip below the paint.
bm = bmesh.new(); bm.from_mesh(flat)
for k in range(1, 8): bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, k / 8, 0), plane_no=(0, 1, 0))
bm.to_mesh(flat); bm.free()
for v in flat.vertices:
    u = Vector((v.co.x / 8, v.co.y, 0)); hit = tree.find_nearest(u); t = tri[hit[2]]
    v.co = barycentric_transform(u, *[Vector((*duv[l].uv, 0)) for l in t.loops], *[dec.vertices[i].co for i in t.vertices]) + Vector((.003, 0, 0))
livery = bpy.data.objects.new("livery", flat); col.objects.link(livery); flat.materials.clear(); paint(livery, "black")
bm = bmesh.new(); bm.from_mesh(flat); bmesh.ops.triangulate(bm, faces=bm.faces)
if sum(f.normal.x * f.calc_area() for f in bm.faces) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
bm.to_mesh(flat); bm.free()

# ---- interior: after a restored GT APEX, right-hand drive ----------------------------------------------------------
kit = []; DARK, MID, TRIM = SW["dark"], SW["mid"], SW["trim"]
def place(part, u, v):
    """Atlas uv of a point in one of the cabin's pictures; u and v from 0 to 1, a little inside its edge."""
    x, y, w, h = cabin.PARTS[part]; return ((x + 1.5 + min(max(u, 0), 1) * (w - 3)) / cabin.SIZE, (y + 1.5 + min(max(v, 0), 1) * (h - 3)) / cabin.SIZE)
def cloth(o, pick, size=.25):
    """Lays cloth on the faces: pick(face) names the picture or None; one picture covers `size` metres and repeats face by face."""
    uv = o.data.uv_layers.active.data
    for p in o.data.polygons:
        part = pick(p)
        if not part: continue
        n = [abs(c) for c in p.normal]; a, b = (1, 2) if n[0] == max(n) else (0, 2) if n[1] == max(n) else (0, 1)
        ta, tb = math.floor(p.center[a] / size + .5), math.floor(p.center[b] / size)
        for l in p.loop_indices:
            c = o.data.vertices[o.data.loops[l].vertex_index].co; uv[l].uv = place(part, c[a] / size + .5 - ta, c[b] / size - tb)
    return o
def add(*a, **k): kit.append(block("k%d" % len(kit), "atlas", *a, **k)); return kit[-1]
def ext(prof, x0, x1, c, smooth=35):
    """A (y, z) outline carried across the car."""
    n = len(prof); v = [(x, *p) for x in (x0, x1) for p in prof]
    kit.append(solid("e", "atlas", v, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n)), tuple(range(n, 2 * n))], uv=c, smooth=smooth)); return kit[-1]
def turned(prof, at, axis, c, n=20, smooth=40):
    """(along the axis, radius) pairs turned around it."""
    q = Vector((0, 0, 1)).rotation_difference(Vector(axis).normalized()); m = len(prof)
    v = [tuple(Vector(at) + q @ Vector((r * math.cos(a), r * math.sin(a), d))) for a in (2 * math.pi * i / n for i in range(n)) for d, r in prof]
    f = [(i * m + j, i * m + j + 1, ((i + 1) % n) * m + j + 1, ((i + 1) % n) * m + j) for i in range(n) for j in range(m - 1)] + [tuple(i * m + e for i in range(n)) for e in (0, m - 1)]
    kit.append(solid("t", "atlas", v, f, uv=c, smooth=smooth)); return kit[-1]
def rod(p, q, r, c, n=8, r2=None): d = Vector(q) - Vector(p); return turned([(0, r), (d.length, r2 or r)], p, d, c, n)
def picture(part, corners, material="atlas"):
    """A flat picture: corners lower left, lower right, upper right, upper left as the viewer sees them."""
    me = bpy.data.meshes.new(part); me.from_pydata(corners, [], [(0, 1, 2, 3)]); o = bpy.data.objects.new(part, me); col.objects.link(o)
    me.materials.append(bpy.data.materials[material]); l = me.uv_layers.new(name="UVMap")
    for d, (u, v) in zip(l.data, ((0, 0), (1, 0), (1, 1), (0, 1))): d.uv = place(part, u, v)
    kit.append(o); return o

# floor, tunnel and sides
add((-.70, -.80, .225), (.70, .92, .24), uv=SW["carpet"])
add((-.60, -1.88, .60), (.60, -1.12, .63), uv=SW["carpet"])                                                                 # boot floor
add((-.56, -1.12, .225), (.56, -.80, .24), uv=SW["carpet"]); add((-.56, -1.15, .225), (.56, -1.12, .63), uv=SW["carpet"])   # rear footwell, between the wheels
for k in (-1, 1): add((min(k * .55, k * .57), -1.12, .225), (max(k * .55, k * .57), -.80, .63), uv=SW["carpet"]); add((min(k * .56, k * .70), -.84, .225), (max(k * .56, k * .70), -.80, .80), uv=SW["carpet"])
add((-.70, .88, .225), (.70, .92, .82), uv=SW["carpet"])                                                                    # firewall
ext([(.70, .235), (.89, .235), (.89, .46)], -.69, .69, SW["carpet"])                                                        # toe boards
add((-.60, -1.88, .60), (.60, -1.84, .795), uv=DARK); add((-.60, -2.00, .775), (.60, -1.84, .795), uv=DARK)                        # rear wall and sill of the boot
for k in (-1, 1): add((min(k * .56, k * .72), -1.50, .78), (max(k * .56, k * .72), -.78, .845), bevel=.008, uv=DARK)                # shelf over the rear wheels
for k in (-1, 1): add((min(k * .56, k * .695), -1.80, .77), (max(k * .56, k * .695), -1.49, .79), uv=DARK); add((min(k * .56, k * .66), -1.99, .77), (max(k * .56, k * .66), -1.79, .79), uv=DARK)   # and beside the boot
for k in (-1, 1): add((min(k * .56, k * .60), -1.88, .60), (max(k * .56, k * .60), -.80, .80), uv=DARK)
for x0, x1 in ((.11, .61), (-.61, -.11)): add((x0, .16, .240), (x1, .69, .247), uv=SW["black"]); picture("mat", [(x0, .16, .2476), (x1, .16, .2476), (x1, .69, .2476), (x0, .69, .2476)])

# doors
for k in (-1, 1):
    side = lambda x0, x1: (min(k * x0, k * x1), max(k * x0, k * x1))
    def dadd(x0, x1, y0, y1, z0, z1, **q): a, b = side(x0, x1); return add((a, y0, z0), (b, y1, z1), **q)
    dadd(.69, .72, -.82, .90, .23, .80, uv=DARK)
    dadd(.668, .73, -.80, .60, .785, .852, bevel=.016, uv=DARK)                                                             # rail below the window
    # The cloth insert, its front end cut low like the original's.
    ys = np.linspace(-.78, .54, 23); low, high = .515, .784; v = []
    for y in ys: v += [(k * .684, y, low + .05 * max(0, (y - .1) / .44)), (k * .680, y, (low + high) / 2 + .02), (k * .684, y, high - .16 * max(0, (y - .38) / .16) ** 1.6)]
    o = solid("c", "atlas", v, [(i * 3 + j, i * 3 + 3 + j, i * 3 + 4 + j, i * 3 + 1 + j) for i in range(len(ys) - 1) for j in range(2)], uv=DARK)
    if o.data.polygons[0].normal.x * k > 0: o.data.flip_normals()
    kit.append(cloth(o, lambda p: "weave"))
    dadd(.615, .69, -.42, .20, .455, .515, bevel=.018, uv=DARK); dadd(.640, .69, -.60, .33, .490, .535, bevel=.012, uv=DARK)       # armrest
    dadd(.660, .69, -.44, .24, .285, .405, bevel=.010, uv=MID); dadd(.655, .67, -.43, .23, .375, .400, bevel=.005, uv=DARK)       # pocket
    turned([(0, .068), (.012, .068), (.014, .058), (.006, .054), (.004, .012), (.010, .0)], (k * .69, .46, .41), (-k, 0, 0), SW["black"], 24)     # speaker
    dadd(.672, .69, .00, .15, .645, .725, bevel=.007, uv=DARK); dadd(.668, .675, .025, .115, .660, .710, bevel=.003, uv=TRIM); dadd(.664, .670, .040, .095, .672, .698, uv=SW["black"])   # inner handle
    turned([(0, .022), (.012, .020), (.016, .012)], (k * .685, .34, .625), (-k, 0, 0), DARK, 14); rod((k * .667, .34, .625), (k * .662, .352, .700), .007, DARK); turned([(-.006, .010), (.020, .011), (.026, .008)], (k * .662, .352, .700), (-k, 0, 0), DARK, 12)   # winder
    strap = [(.582, 1.095), (.648, .96), (.672, .80), (.664, .40), (.655, .30)]                                                # belt, from the pillar to the floor
    v = [(k * (x - d), y, z) for x, z in strap for y, d in ((-.535, 0), (-.492, 0), (-.492, .003), (-.535, .003))]
    kit.append(solid("b", "atlas", v, [(i * 4 + j, i * 4 + (j + 1) % 4, i * 4 + 4 + (j + 1) % 4, i * 4 + 4 + j) for i in range(4) for j in range(4)], uv=SW["black"], smooth=60))
    dadd(.560, .586, -.545, -.482, 1.082, 1.110, bevel=.005, uv=DARK)

# seats
def cushion(x0, w, us, top, rings, frame, ribs):
    """Loft: us are positions across (-1 to 1), top(u) the cushion's height, rings (along, share of height, share of width)."""
    n = len(us); v = []
    for l, hk, wk in rings:
        ring = [(u * w * wk, top(u) * hk) for u in us] + [(w * wk * .94, 0), (-w * wk * .94, 0)]
        v += [frame(x0 + x, h, l) for x, h in ring]
    m = n + 2; f = [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j) for i in range(len(rings) - 1) for j in range(m)] + [tuple(range(m)), tuple((len(rings) - 1) * m + j for j in range(m))]
    o = solid("s", "atlas", v, f, uv=DARK, smooth=62)
    # By the face's place in the ring, so the seam stays straight where the cushion narrows.
    kit.append(cloth(o, lambda p: "rib" if p.index < (len(rings) - 1) * m and p.index % m < n - 1 and ribs((us[p.index % m] + us[p.index % m + 1]) / 2) else "weave"))
step = lambda t: min(max(t, 0), 1) ** 2 * (3 - 2 * min(max(t, 0), 1))
US = [-1, -.97, -.88, -.76, -.66, -.56, -.28, 0, .28, .56, .66, .76, .88, .97, 1]
def bucket(base, bolster): return lambda u: (base + bolster * step((abs(u) - .54) / .28)) * (1 if abs(u) < .87 else .90 if abs(u) < .95 else .72 if abs(u) < .99 else .45)
def leaning(y, z, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg)); return lambda x, h, l: (x, y + h * c - l * s, z + h * s + l * c)
for k in (-1, 1):
    x = k * .34; back = leaning(-.345, .265, 15)
    cushion(x, .235, US, bucket(.066, .038), [(-.30, .8, .96), (-.27, .95, 1), (-.125, .95, 1), (0, 1, 1), (.125, 1.1, 1), (.18, 1.12, .99), (.212, 1.0, .97), (.228, .7, .94), (.232, .3, .92)], lambda x, h, l: (x, l, .235 + h), lambda u: abs(u) < .55)
    cushion(x, .235, US, bucket(.085, .042), [(.0, .7, .93), (.03, .95, .98), (.125, 1, 1), (.25, 1, 1), (.375, .95, .95), (.46, .88, .84), (.51, .75, .74), (.535, .45, .68), (.54, .2, .64)], back, lambda u: abs(u) < .55)
    cushion(x, .125, US, lambda u: .085 * (1 if abs(u) < .87 else .86 if abs(u) < .95 else .62 if abs(u) < .99 else .35), [(.575, .3, .84), (.58, .75, .92), (.60, 1, 1), (.65, 1, 1), (.69, .9, .96), (.705, .6, .88), (.708, .25, .8)], back, lambda u: False)
    for q in (-1, 1): rod(back(x + q * .05, .045, .50), back(x + q * .05, .045, .60), .006, SW["metal"], 6)
    for q in (-1, 1): add((x + q * .20 - .012, -.28, .238), (x + q * .20 + .012, .20, .252), uv=SW["black"])                 # rails
REAR = [-1, -.98, -.94, -.84, -.70, -.5, -.3, -.12, 0, .12, .3, .5, .70, .84, .94, .98, 1]
twin = lambda base, b: lambda u: (base + b * step((abs(abs(u) - .5) - .30) / .16)) * (1 if abs(u) < .93 else .88 if abs(u) < .97 else .55)
cushion(0, .54, REAR, twin(.055, .02), [(-1.08, .8, .98), (-1.0, 1, 1), (-.875, 1, 1), (-.75, 1.05, 1), (-.66, 1.05, 1), (-.625, .8, .99), (-.615, .3, .98)], lambda x, h, l: (x, l, .24 + h), lambda u: .2 < abs(u) < .8)
cushion(0, .54, REAR, twin(.075, .02), [(0, .8, .99), (.05, 1, 1), (.25, 1, 1), (.42, .95, .98), (.49, .7, .96), (.50, .3, .95)], leaning(-1.10, .28, 14), lambda u: .2 < abs(u) < .8)

# dash: the long pad, the knee panel, the binnacle on the right with its two grey wings
K = .2326; fy = lambda z, out=0.: .515 + (z - .645) * K - out                                                               # the driver's panel leans back
FACE = Vector((0, -1, K)).normalized()
for x0, x1 in ((-.70, .045), (.685, .70)): ext([(.88, .845), (.76, .852), (.655, .842), (.605, .815), (.572, .765), (.560, .715), (.565, .690), (.585, .675), (.88, .66)], x0, x1, DARK, 50)
ext([(.88, .845), (.76, .852), (.665, .842), (.665, .66), (.88, .66)], .045, .685, DARK, 50)
# The knee panel, with a hole for the glovebox. All its pieces bend at the same heights, so no seam shows.
knee = lambda z: (.598 + (.650 - z) * .014 / .130, z); above = [(.88, .665), (.615, .672), (.598, .650), knee(.645)]; under_ = [knee(.570), (.612, .520), (.650, .455), (.88, .455)]
for x0, x1 in ((-.70, -.585), (-.275, .70)): ext(above + under_, x0, x1, DARK, 50)
ext(above + [(.88, .645)], -.585, -.275, DARK, 50); ext([(.88, .570)] + under_, -.585, -.275, DARK, 50)
box = [(x, y, z) for x in (-.5849, -.2751) for y, z in ((knee(.5701)[0], .5701), (.74, .5701), (.74, .6449), (knee(.6449)[0], .6449))]   # the inside, seen through the open front
kit.append(solid("gb", "atlas", box, [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6)], uv=SW["black"])); kit[-1].data.polygons[3].normal.y > 0 and kit[-1].data.flip_normals()
ext([(.80, .846), (.68, .874), (.57, .882), (.512, .878), (.498, .868), (.506, .856), (.60, .850), (.80, .80)], .035, .695, DARK, 50)   # brow
ext([(.62, .675), (fy(.675), .675), (fy(.645), .645), (fy(.645) + .012, .628), (.62, .625)], .035, .695, DARK, 50)
for x0, x1 in ((.150, .160), (.560, .570)): add((x0, fy(.66), .66), (x1, .62, .862), uv=SW["black"], shear=K)
add((.155, .620, .655), (.565, .66, .862), uv=SW["black"])
picture("cluster", [(.172, .578, .678), (.548, .578, .678), (.548, .614, .846), (.172, .614, .846)], "gauges")
def vent(at, r):
    turned([(0, r), (.006, r), (.008, r * .90), (-.004, r * .84), (-.014, r * .80)], at, FACE, SW["black"], 24)
    for i in range(-2, 3):
        c = Vector(at) + FACE * .001 + Vector((0, K, 1)).normalized() * i * r * .30; h = r * math.sqrt(max(0, .70 - (i * .30) ** 2)); add((c.x - h, c.y - .001, c.z - .0014), (c.x + h, c.y + .007, c.z + .0014), uv=DARK)
def dial(at, r):
    turned([(0, r), (.012, r), (.014, r * .92), (.010, r * .86), (.010, r * .60), (.022, r * .56), (.024, r * .50)], at, FACE, SW["black"], 24)
    add((at[0] - r * .13, at[1] - .036, at[2] - r * .52), (at[0] + r * .13, at[1] - .016, at[2] + r * .62), bevel=.002, uv=MID, shear=K)
for x0, x1 in ((.060, .150), (.570, .682)):                                                                                # grey wings
    add((x0, fy(.650, .012), .650), (x1, .60, .862), bevel=.010, uv=TRIM, shear=K); c = (x0 + x1) / 2; r = (x1 - x0) * .36
    vent((c, fy(.805, .012), .805), r); dial((c, fy(.705, .012), .705), r)
def grille(x0, x1, z0, z1, y, slats=6):
    add((x0, y, z0), (x1, y + .02, z1), bevel=.003, uv=SW["black"], shear=K)
    for i in range(slats): z = z0 + (z1 - z0) * (i + .8) / (slats + .6); add((x0 + .004, y - .004 + (z - z0) * K, z - .0016), (x1 - .004, y + .004 + (z - z0) * K, z + .0016), uv=MID)
add((-.145, .548, .690), (.048, .64, .832), bevel=.009, uv=TRIM, shear=K)                                                  # clock and centre vents
add((-.130, .5690, .790), (.030, .62, .824), uv=SW["off"], shear=K)
grille(-.132, -.050, .702, .780, .547); grille(-.043, .039, .702, .780, .547)
grille(-.665, -.600, .735, .800, .566)                                                                                     # far left vent
# Glovebox: the lid is a part of its own that Chassis swings open about its lower edge. It ends before the cup's holder, and the rest stays put.
GLOVE = [(.612, .660), (.585, .655), (.592, .560), (.612, .555)]; ext(GLOVE, -.262, -.16, MID, 50); rest, kit = kit, []
ext(GLOVE, -.60, -.265, MID, 50); add((-.4575, .574, .632), (-.4075, .586, .643), uv=SW["black"])
glove = pivot(join("glovebox_lid", kit), (-.4325, .60, .6075)); kit = rest
add((-.125, .555, .345), (.125, .70, .670), bevel=.012, uv=DARK)                                                           # centre stack
picture("heater", [(-.108, .5535, .585), (.108, .5535, .585), (.108, .5535, .655), (-.108, .5535, .655)]); picture("radio", [(-.108, .5535, .495), (.108, .5535, .495), (.108, .5535, .578), (-.108, .5535, .578)])
add((-.100, .552, .385), (.100, .556, .480), uv=SW["black"])
add((.44, .570, .575), (.54, .590, .605), bevel=.004, uv=MID)

# console, gear lever, handbrake, pedals, column
add((-.095, -.42, .235), (.095, .60, .335), bevel=.016, uv=MID); add((-.080, -.36, .325), (.080, .10, .362), bevel=.012, uv=DARK)
b = .062
for i in range(4): add((-b, .30 - b, .330 + i * .018), (b, .30 + b, .347 + i * .018), bevel=.004, uv=SW["black"]); b *= .82
# The lever is a part of its own, turning about its foot inside the boot: Chassis moves it with the driver's hand.
rest, kit = kit, []
rod((0, .307, .345), (0, .285, .485), .0065, SW["metal"]); turned([(-.026, .009), (-.020, .017), (-.006, .0235), (.008, .024), (.018, .019), (.021, .013)], (0, .282, .505), (0, -.16, 1), SW["black"], 16)
top = Vector((0, .282, .505)) + Vector((0, -.16, 1)).normalized() * .0216; t2 = Vector((0, 1, .16)).normalized() * .0115; picture("knob", [tuple(top + Vector((a * .0115, 0, 0)) + t2 * b_) for a, b_ in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
gear_stick = pivot(join("gear_stick", kit), (0, .307, .345)); kit = rest
# Bunta's paper cup of water, in a holder on the dash by the centre vents. The water is a part of its own that fills the cup to
# just under the rim: the game's liquid shader draws it only up to its level (src/Cup.cs), and turns it about the middle.
CUP = (-.215, .488, .625); wide = lambda h: .036 + .133 * h
def loop(z, inner, outer, h, n=24):
    v = [(CUP[0] + r * math.cos(a), CUP[1] + r * math.sin(a), z + d) for a in (2 * math.pi * i / n for i in range(n)) for r, d in ((inner, 0), (outer, 0), (outer, h), (inner, h))]
    kit.append(solid("ring", "atlas", v, [(i * 4 + j, i * 4 + (j + 1) % 4, (i + 1) % n * 4 + (j + 1) % 4, (i + 1) % n * 4 + j) for i in range(n) for j in range(4)], uv=SW["black"]))
loop(CUP[2] + .034, wide(.046) + .0006, wide(.046) + .0056, .012); turned([(0, .038), (.004, .038)], (CUP[0], CUP[1], CUP[2] - .005), (0, 0, 1), SW["black"])
for x in (-.0475, .0435): add((CUP[0] + x, .480, CUP[2] - .005), (CUP[0] + x + .004, .500, CUP[2] + .040), uv=SW["black"])
for x in (-.0475, .036): add((CUP[0] + x, .480, CUP[2] - .005), (CUP[0] + x + .0115, .500, CUP[2] - .001), uv=SW["black"])
add((CUP[0] - .008, .482, CUP[2] - .010), (CUP[0] + .008, .60, CUP[2] - .005), uv=SW["black"]); add((CUP[0] - .016, .537, CUP[2] - .010), (CUP[0] + .016, .62, CUP[2] + .042), bevel=.003, uv=SW["black"])
rest, kit = kit, []
# The foot stands in a little, the rim is rolled.
turned([(.003, .032), (0, .0335), (0, .036), (.1165, wide(.1165)), (.1170, .0532), (.1185, .0540), (.1200, .0534), (.1205, .0522), (.1198, .0514), (.1190, .0511), (.004, .0358), (.004, .030)], CUP, (0, 0, 1), SW["trim"], 32, 50)
cup = pivot(join("cup", kit), CUP); kit = []
turned([(.0045, .0355), (.119, .0509)], CUP, (0, 0, 1), SW["trim"], 32)
water = pivot(join("water", kit), (CUP[0], CUP[1], CUP[2] + (.0045 + .119) / 2)); kit = rest
for o in (cup, water): o.data.materials[0] = bpy.data.materials["cup"]
add((-.030, -.30, .358), (.030, -.10, .372), bevel=.005, uv=SW["black"])
rod((0, -.26, .362), (0, -.12, .432), .010, SW["black"]); turned([(0, .010), (.006, .0165), (.115, .0155), (.123, .011), (.124, .006), (.136, .006)], (0, -.12, .432), (0, .895, .447), DARK, 12)
for x, z, h in ((.435, .315, .055), (.335, .315, .055), (.230, .290, .105)) if LEFT else ((.245, .315, .055), (.345, .315, .055), (.450, .290, .105)):  # clutch left, throttle right; the left-hand cabin is turned over below
    add((x - .028, .735, z), (x + .028, .748, z + h), bevel=.004, uv=SW["black"], shear=.45); add((x - .006, .77, z + h * .8), (x + .006, .782, .60), uv=SW["metal"])
rod((.34, .385, .668), (.34, .60, .580), .043, DARK, 12, .055)
for k in (-1, 1): rod((.34 + k * .035, .405, .665), (.34 + k * .140, .392, .690), .0055, SW["black"]); rod((.34 + k * .112, .3955, .684), (.34 + k * .150, .391, .692), .009, SW["black"])

# mirror, visors, lamp
add((-.115, .195, 1.098), (.115, .222, 1.160), bevel=.010, uv=SW["black"], rot=((0, .21, 1.13), -8)); add((-.105, .191, 1.104), (.105, .196, 1.154), uv=SW["glassy"], rot=((0, .21, 1.13), -8)); rod((0, .215, 1.15), (0, .235, 1.205), .007, SW["black"])
for k in (-1, 1): add((min(k * .09, k * .46), -.005, 1.220), (max(k * .09, k * .46), .130, 1.234), bevel=.006, uv=SW["roof"], rot=((0, .06, 1.228), -6))
add((-.05, -.18, 1.252), (.05, -.10, 1.276), bevel=.005, uv=TRIM)
if LEFT:
    # The cabin changes sides. Pictures move over instead of being mirrored, or the gauges would read backwards.
    for o in kit:
        if o.data.name.split(".")[0] in cabin.PARTS:
            xs_ = [v.co.x for v in o.data.vertices]; o.data.transform(Matrix.Translation((-(min(xs_) + max(xs_)), 0, 0)))
        else:
            for v in o.data.vertices: v.co.x = -v.co.x
            o.data.flip_normals()
    for o in (cup, water, glove): o.location.x = -o.location.x
# The ignition lock on the right of the column, in both cabins, and the key in it: a part of its own that Chassis turns, half-way here.
LOCK, OUT = Vector((DRIVER * .34 + .124, .408, .646)), Vector((.30, -.92, .25)).normalized(); foot = LOCK - OUT * .076
rod(tuple(Vector((DRIVER * .34 + .02, .478, .632))), tuple(foot + OUT * .012), .020, SW["black"], 8); turned([(0, .019), (.070, .0185), (.074, .016), (.074, 0)], foot, OUT, SW["black"], 10)
turned([(0, 0), (0, .0145), (.003, .0145), (.004, .0125), (.0025, .0115), (.0025, 0)], LOCK - OUT * .0025, OUT, SW["metal"], 10)
interior = join("interior", kit)
kit = []
side = OUT.cross(Vector((0, 0, 1))).normalized(); tall = side.cross(OUT)
def blade(m, outline, half): kit.append(solid("k", "atlas", [tuple(LOCK + OUT * a + tall * b + side * h) for h in (-half, half) for a, b in outline], [tuple(range(len(outline))), tuple(range(len(outline), 2 * len(outline)))] + [(i, (i + 1) % len(outline), len(outline) + (i + 1) % len(outline), len(outline) + i) for i in range(len(outline))], uv=SW[m], smooth=30))
blade("metal", [(-.004, -.0042), (.016, -.0042), (.016, .0042), (-.004, .0042)], .0011)
blade("metal", [(.013, -.006), (.017, -.0130), (.027, -.0155), (.037, -.0130), (.043, -.007), (.0445, 0), (.043, .007), (.037, .0130), (.027, .0155), (.017, .0130), (.013, .006)], .0020)
turned([(0, .0036), (.0044, .0036), (.0044, 0)], tuple(LOCK + OUT * .037 - side * .0022), tuple(side), SW["black"], 8)
key = pivot(join("ignition_key", kit), LOCK); kit = []
lock = bpy.data.objects.new("ignition_lock", None); col.objects.link(lock); lock.location = LOCK  # what Chassis finds under the crosshair
# The clock's digits as bars of their own, so they stay sharp: seven each (top, then clockwise, the middle one last), and the
# colon's two dots. src/Clock.cs lights them; here they show 4:32.
def bars(x, z, w, h, t):
    m, e, o = z + h / 2, t / 2, .0004
    flat_ = lambda c: [(x + e + o, c), (x + t + o, c - e), (x + w - t - o, c - e), (x + w - e - o, c), (x + w - t - o, c + e), (x + t + o, c + e)]
    tall = lambda c, a, b: [(c, a + o), (c + e, a + e + o), (c + e, b - e - o), (c, b - o), (c - e, b - e - o), (c - e, a + e + o)]
    lo, hi, l, r = z + e, z + h - e, x + e, x + w - e
    return [flat_(hi), tall(r, m, hi), tall(r, lo, m), flat_(lo), tall(l, lo, m), tall(l, m, hi), flat_(m)]
parts = [b for x in (-.120, -.091, -.029, .000) for b in bars(x, .7945, .020, .0255, .0036)]
parts += [[(-.050 + .0024 * math.cos(math.radians(60 * k)), z + .0024 * math.sin(math.radians(60 * k))) for k in range(6)] for z in (.8015, .8130)]
me = bpy.data.meshes.new("clock"); me.from_pydata([(x, .5675 + K * (z - .790), z) for b in parts for x, z in b], [], [tuple(range(i * 6, i * 6 + 6)) for i in range(len(parts))])
clock = bpy.data.objects.new("clock", me); col.objects.link(clock); me.materials.append(bpy.data.materials["clock"]); uv = me.uv_layers.new(name="UVMap").data
lit = [0] * 7 + [0, 1, 1, 0, 0, 1, 1] + [1, 1, 1, 1, 0, 0, 1] + [1, 1, 0, 1, 1, 0, 1] + [1, 1]
for p in me.polygons:
    for l in p.loop_indices: uv[l].uv = SW["orange" if lit[p.index] else "off"]
pivot(clock, (-.050, .5675, .790)); clock.location.x *= DRIVER
# Nothing may show through the shell. Several rays each way, because single ones slip through the door gaps.
skin = (raw["Object_4"], raw["Object_5"], raw["Object_9"], big, low_panels, hood, hatch_glass, *hatch)
def covered(p, d): return any(o.ray_cast(p + Vector(j), d)[0] for j in ((0, 0, 0), (0, .03, 0), (0, -.03, 0), (0, .05, .02), (0, -.05, -.02)) for o in skin)
outside = {tuple(round(c, 2) for c in v.co) for v in interior.data.vertices if v.co.z > 1 and not covered(v.co, (0, 0, 1)) or abs(v.co.x) > .55 and v.co.z > .30 and not covered(v.co, (math.copysign(1, v.co.x), 0, 0))}
assert not outside, "the interior shows through the body at %s" % sorted(outside)[:20]

def seal(b, reach=.009):
    """Door and hatch gaps are open in the source. Every free edge reaches a little further, just behind its neighbour, like a rubber seal."""
    away, edges = {}, [e for e in b.edges if e.is_boundary and max(v.co.z for v in e.verts) > .80 and max(v.co.y for v in e.verts) < .66]
    for e in edges:
        f = e.link_faces[0]; mid = (e.verts[0].co + e.verts[1].co) / 2; d = (e.verts[1].co - e.verts[0].co).cross(f.normal).normalized()
        if d.dot(f.calc_center_median() - mid) > 0: d = -d
        for v in e.verts: away.setdefault(tuple(v.co), []).append(d - f.normal * .15)
    made = bmesh.ops.extrude_edge_only(b, edges=edges)["geom"]
    for v in made:
        if isinstance(v, bmesh.types.BMVert): v.co += sum(away[tuple(v.co)], Vector()).normalized() * reach
    b.normal_update()

def lining(objs, name, pick, sealed=True, light=True):
    """The inside of the shell: the same faces turned inwards. Light cloth under the roof, dark pillars."""
    out = []
    for o in objs:
        n = dup(o, "ln"); b = bmesh.new(); b.from_mesh(n.data)
        bmesh.ops.delete(b, geom=[f for f in b.faces if not pick(f)], context="FACES"); bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-4)
        bmesh.ops.reverse_faces(b, faces=b.faces); sealed and seal(b); b.to_mesh(n.data); b.free()
        if n.data.has_custom_normals: bpy.context.view_layer.objects.active = n; bpy.ops.mesh.customdata_custom_splitnormals_clear()
        paint(n, "atlas"); uv = n.data.uv_layers.active.data
        for p in n.data.polygons:
            for l in p.loop_indices: uv[l].uv = SW["roof"] if light and p.normal.z < -.9 and p.center.z > 1.12 else DARK
        out.append(n)
    return join(name, out)  # exactly on the shell: only one of the two sides ever draws, and no gaps open between parts
cabin_ = lambda f: f.calc_center_median().z > .56 and -2.0 < f.calc_center_median().y < .80
interior = join("interior", [interior, lining([raw["Object_4"], trims, big], "lin", cabin_)])
hatch_lining = lining(hatch, "hl", lambda f: True, light=False)
# From afar: a dozen plain blocks and the bare lining. Simplifying the real thing this far would push it out through the doors.
kit = []
add((-.60, -1.88, .55), (.60, -1.10, .62), uv=DARK); add((-.68, -1.10, .23), (.68, .90, .25), uv=SW["carpet"]); add((-.68, .58, .50), (.68, .88, .83), uv=DARK)
for k in (-1, 1):
    add((min(k * .67, k * .70), -1.10, .25), (max(k * .67, k * .70), .60, .80), uv=DARK)
    c = place("weave", .5, .5); add((k * .34 - .22, -.30, .25), (k * .34 + .22, .21, .32), uv=c); add((k * .34 - .20, -.36, .30), (k * .34 + .20, -.27, .93), uv=c, rot=((0, -.36, .30), 15))
add((-.53, -1.12, .28), (.53, -.98, .78), uv=c, rot=((0, -1.12, .28), 14))
interior_far = join("interior@2", kit + [lining([raw["Object_4"], trims, big], "lf", cabin_, False)]); hatch_far = lining(hatch, "hf", lambda f: True, False, False); weld(hatch_far, 1e-4, 40)

# The needles, each around +z on the face of its gauge, resting at zero.
needles = []
for n, g in (("needle_speed", cabin.SPEED), ("needle_rpm", cabin.REVS)):
    a = math.radians(g["start"]); d, s = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
    v = [d * -.010 + s * .0016, d * -.010 - s * .0016, d * .046 - s * .0007, d * .046 + s * .0007]; hub = [(.0062 * math.cos(2 * math.pi * i / 12), .0062 * math.sin(2 * math.pi * i / 12)) for i in range(12)]
    o = join(n, [solid(n, "gauges", [tuple(p + Vector((0, 0, z))) for z in (.002, .0032) for p in v], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], uv=SW["orange"]),
                 solid("h", "gauges", [(x, y, z) for z in (0, .0045) for x, y in hub], [tuple(range(11, -1, -1)), tuple(range(12, 24))] + [(i, (i + 1) % 12, 12 + (i + 1) % 12, 12 + i) for i in range(12)], uv=SW["black"])])
    w, h = cabin.PARTS["cluster"][2:]; t = g["at"][1] / h
    o.location = ((-.548 if LEFT else .172) + .376 * g["at"][0] / w, .578 + .036 * t - .0015, .678 + .168 * t); o.rotation_euler = (math.atan2(.168, .036), 0, 0); needles.append(o)

# steering wheel, in its own space: column along +z
v, f = [], []; N, M = 40, 10
for i in range(N):
    for j in range(M):
        a, b = 2 * math.pi * i / N, 2 * math.pi * j / M; r = .170 + .013 * math.cos(b); v.append((r * math.cos(a), r * math.sin(a), .0145 * math.sin(b)))
f = [(i * M + j, ((i + 1) % N) * M + j, ((i + 1) % N) * M + (j + 1) % M, i * M + (j + 1) % M) for i in range(N) for j in range(M)]
sw = [solid("s", "atlas", v, f, uv=SW["black"], smooth=80)]
def bar(stations, a, c):
    """A flat spoke: (distance, half width, height, half thickness) from the hub outwards."""
    v = [(d, y, z) for d, w, h, t in stations for y, z in ((-w, h - t), (w, h - t), (w * .86, h + t), (-w * .86, h + t))]; m = len(stations)
    o = solid("sp", "atlas", v, [(i * 4 + j, i * 4 + (j + 1) % 4, i * 4 + 4 + (j + 1) % 4, i * 4 + 4 + j) for i in range(m - 1) for j in range(4)] + [(0, 1, 2, 3), tuple((m - 1) * 4 + j for j in range(4))], uv=c)
    o.data.transform(Matrix.Rotation(math.radians(a), 4, "Z")); sw.append(o)
for a in (188, -8, 270): bar([(.04, .034, -.020, .006), (.095, .027, -.016, .0055)], a, DARK); bar([(.092, .0265, -.016, .005), (.130, .022, -.010, .0045)], a, TRIM); bar([(.127, .0225, -.010, .0055), (.166, .025, .0, .006)], a, DARK)
pad = [(-.078, .012), (-.062, .040), (.062, .040), (.078, .012), (.050, -.030), (.030, -.066), (-.030, -.066), (-.050, -.030)]
sw.append(solid("hub", "atlas", [(x * k, y * k, z) for z, k in ((-.032, .92), (-.010, 1), (.002, .93), (.006, .78)) for x, y in pad], [tuple(range(8)), tuple(range(24, 32))] + [(r * 8 + i, r * 8 + (i + 1) % 8, r * 8 + 8 + (i + 1) % 8, r * 8 + 8 + i) for r in range(3) for i in range(8)], uv=MID, smooth=50))
sw.append(block("col", "atlas", (-.025, -.025, -.20), (.025, .025, -.03), uv=DARK))
steering = join("steering", sw)

# ---- parts to choose from -----------------------------------------------------------------------------------------
shell = BVHTree.FromObject(hatch[0], bpy.context.evaluated_depsgraph_get())
body_tree = BVHTree.FromObject(big, bpy.context.evaluated_depsgraph_get())
def tail_edge(x):
    """Rear edge of the hatch at this x: the highest point just before it drops."""
    for y in np.arange(-2.06, -1.8, .004):
        h = shell.ray_cast(Vector((x, y, 2)), Vector((0, 0, -1)))
        if h[0] and h[1].z > .5: return h[0]
    raise RuntimeError("no hatch edge at x=%.2f" % x)
xs = np.linspace(-.62, .62, 21); path = []
found = [tail_edge(float(x)) for x in xs]
edge = [np.polyfit(xs ** 2, [p[a] for p in found], 1) for a in (1, 2)]  # one smooth, symmetric curve through the coarse mesh
for x in xs:
    p = Vector((x, *(np.polyval(c, x * x) for c in edge))); fade = 1 - (abs(x) / .62) ** 6 * .6; path.append((float(x), p.y, p.z, (0, -1), fade))
v = []; prof = [(-.16, .0), (-.08, .012), (.0, .038), (.055, .062), (.058, .052), (.012, -.004), (-.0, -.02)]
for x, y, z, _, fd in path:
    for o, u in prof:
        q = (y - o * (fd if o > 0 else 1), z + u * (fd if u > 0 else 1))
        if o < 0:
            h = shell.ray_cast(Vector((x, q[0], 2)), Vector((0, 0, -1))); q = (q[0], (h[0].z if h[0] else z) + u * fd - (.004 if u == 0 else 0))
        v.append((x, *q))
n = len(prof); m = len(path)
ducktail = solid("spoiler_1", "paint", v, [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(m - 1) for j in range(n)] + [tuple(range(n)), tuple((m - 1) * n + j for j in range(n))], smooth=50)
foil = [(-.12, .000), (-.09, .017), (-.02, .024), (.07, .016), (.13, .006), (.13, .002), (.04, .002), (-.06, -.006)]
top = tail_edge(0.); wz, wy = top.z + .20, top.y + .06
wing = [sweep("w", "black", [(x, wy, wz, (0, -1)) for x in (-.68, .68)], foil)]
for k in (-1, 1):
    wing.append(block("e", "black", (k * .68 - .006, wy - .15, wz - .06), (k * .68 + .006, wy + .14, wz + .05), bevel=.004))
    h = shell.ray_cast(Vector((k * .42, wy + .05, 2)), Vector((0, 0, -1)))[0]
    wing.append(block("s", "black", (k * .42 - .007, wy - .01, h.z - .01), (k * .42 + .007, wy + .10, wz + .004), shear=-.1))
wing = join("spoiler_2", wing)
low = []
for x in np.linspace(-.80, .80, 25):
    best = max((body_tree.ray_cast(Vector((float(x), 3, z)), Vector((0, -1, 0)))[0] for z in (.20, .22, .24)), key=lambda p: p.y if p else -9)
    if best and best.y > 1.45: low.append((float(x), best.y))
floor = min(v.co.z for v in big.data.vertices if v.co.y > 1.7)
path = []
for i, (x, y) in enumerate(low):
    a, b = low[max(i - 1, 0)], low[min(i + 1, len(low) - 1)]; t = Vector((b[0] - a[0], b[1] - a[1])).normalized(); path.append((x, y, floor, (-t.y, t.x)))
lip = sweep("lip_1", "black", path, [(-.05, .03), (.012, .035), (.05, -.012), (.05, -.022), (.03, -.028), (-.05, -.012)])

# ---- put it together ----------------------------------------------------------------------------------------------
fog = paint(raw["Object_10"], "lens"); fog.name = "lamp_fog"
plates = [paint(raw["Object_30"], "atlas"), paint(raw["Object_33"], "atlas")]
black = [paint(o, "black") for o in (trims, raw["Object_11"], raw["Object_31"], raw["Object_34"], raw["Object_36"], raw["Object_39"], raw["Object_8"])]
body = join("body", [mirror_edge, paint(raw["Object_4"], "paint"), paint(big, "paint2"), paint(low_panels, "paint2"), paint(raw["Object_7"], "amber")] + black + plates)
glass = paint(raw["Object_9"], "glass"); glass.name = "glass"
# The hatch swings on the rear edge of the roof and takes its glass and spoiler along.
front = max((v.co for v in hatch[0].data.vertices), key=lambda p: p.y); hinge = Vector((0, front.y, front.z - .01))
gate = pivot(join("hatch", hatch + [hatch_glass]), hinge)
HINGE = Vector((0, .715, .868))
# The bonnet's inside: its skin a finger's width lower and turned over, closed along the edge.
under = dup(hood, "hood_under"); weld(under, 1e-3, 40); bm = bmesh.new(); bm.from_mesh(under.data); skin = bm.faces[:]; low = {v for f in skin for v in f.verts}
edge = [f for f in bmesh.ops.extrude_edge_only(bm, edges=[e for e in bm.edges if e.is_boundary])["geom"] if isinstance(f, bmesh.types.BMFace)]
for v in low: v.co += Vector((-.006 * max(-1, min(1, v.co.x / .2)), 0, -.012))
bm.normal_update(); mid = Vector((0, 1.3))
bmesh.ops.reverse_faces(bm, faces=skin + [f for f in edge if f.normal.xy.dot(f.calc_center_median().xy - mid) < 0]); bm.to_mesh(under.data); bm.free(); paint(under, "black")
inside = BVHTree.FromPolygons([v.co for v in under.data.vertices], [p.vertices for p in under.data.polygons])
def below(x, y): return inside.ray_cast(Vector((x, y, 0)), Vector((0, 0, 1)))[0]
# Pressed frame: a rail round the edge and two braces, following the skin.
ribs = []
for way in ([(k * .57, .78 + i * .092) for i in range(11)] for k in (-1, 1)), ([(-.57 + i * .114, y) for i in range(11)] for y in (.80, 1.68)), ([(k * (.50 - i * .046), .84 + i * .080) for i in range(11)] for k in (-1, 1)):
    for path in way:
        p = [below(*q) for q in path]; d = (p[-1] - p[0]).normalized(); w = Vector((-d.y, d.x, 0)).normalized() * .024; n = len(p)
        v = [q + e for q in p for e in (-w, -w * .6 - Vector((0, 0, .009)), w * .6 - Vector((0, 0, .009)), w)]
        o = solid("rib", "atlas", [tuple(q) for q in v], [(i * 4 + j, i * 4 + j + 1, i * 4 + 5 + j, i * 4 + 4 + j) for i in range(n - 1) for j in range(3)], uv=SW["dark"], smooth=25)
        if sum(f.normal.z * f.area for f in o.data.polygons) > 0: o.data.flip_normals()
        ribs.append(o)
under = join("hood_under", [under] + ribs)
hood.name = "hood_black"; paint(hood, "bonnet"); hood_paint = paint(dup(hood, "hood_paint"), "paint")
nose.name = "nose_black"; paint(nose, "bonnet"); nose_paint = paint(dup(nose, "nose_paint"), "paint")
reverse.name = "lamp_reverse"
nodes = [body]
# The hinge that carries the lid's rear edge from where it is raised to the edge of the bonnet, turned by FOLD.
was, to = Vector((1.758, .645)), Vector((1.773, .688)); turn = Matrix.Rotation(math.radians(-FOLD), 2)
at = (Matrix.Identity(2) - turn).inverted() @ (to - turn @ was)
for s, k in (("l", -1), ("r", 1)):
    e = bpy.data.objects.new("popup_" + s, None); col.objects.link(e); e.location = (k * .495, at.x, at.y)
    lid, lens = pop[s]; lid2 = dup(lid, "lid_paint_" + s); lid.name = "lid_black_" + s; lens.name = "lamp_head_" + s
    paint(lid2, "paint"); nodes += [e] + [pivot(o, e.location, e) for o in (lid, lid2, lens)]
lid = bpy.data.objects.new("hood", None); col.objects.link(lid); lid.location = HINGE
under_hood = bay.build(solid, block, lathe, join); motor = under_hood["motor"]
engine_png = os.path.join(TMP, "engine.png"); bay.bake(under_hood, None if LEFT else engine_png)
if LEFT:
    for v in under_hood["bay_side"].data.vertices: v.co.x = -v.co.x
    under_hood["bay_side"].data.flip_normals()
# Where the prop rod meets the open bonnet: the point as far from the rod's foot as the rod is long, on the nose side.
swing = Matrix.Rotation(math.radians(OPEN), 3, "X")
hook = min((below(bay.ROD.x, 1.25 + i * .001) for i in range(450)), key=lambda p: abs((HINGE + swing @ (p - HINGE) - bay.ROD).length - bay.ROD_LONG))
print("ROD meets the bonnet at", tuple(round(c, 3) for c in hook), "off by %.4f" % ((HINGE + swing @ (hook - HINGE) - bay.ROD).length - bay.ROD_LONG))
peg = bpy.data.objects.new("hood_hook", None); col.objects.link(peg); peg.parent = lid; peg.location = hook - HINGE
nodes += [lid, peg] + [pivot(o, HINGE, lid) for o in (hood, hood_paint, under)] + [nose, nose_paint, under_hood["bay"]] + [pivot(under_hood[n], at, under_hood["bay"]) for n, at in (("bay_side", (0, 0, 0)), ("rod", bay.ROD), ("motor", bay.AXIS))]
nodes += [pivot(under_hood[n], at, motor) for n, at in (("belt", bay.CRANK), ("belt_ac", bay.CRANK), ("fan", bay.FAN), ("pulley_crank", bay.CRANK), ("pulley_alt", bay.ALT), ("pulley_ac", bay.AC))]
nodes += [gate, glass, pivot(ducktail, hinge, gate), pivot(wing, hinge, gate), clock, brake, reverse, fog, livery, lip, interior, key, lock, gear_stick, glove, cup, water]
for n, o in ind.items(): o.name = n; nodes.append(o)
steering.location = (DRIVER * .34, .31, .70); steering.rotation_euler = (math.radians(68), 0, 0); nodes += [steering] + needles
for i, (x, y, z) in enumerate(((.34, -.073, .155), (-.34, -.073, .155), (.30, -.78, .155), (-.30, -.78, .155))):
    x *= DRIVER
    e = bpy.data.objects.new("seat_%d" % i, None); col.objects.link(e); e.location = (x, y, z); nodes.append(e)
for n in ("fl", "fr", "rl", "rr"):
    ids, at = wheels[n]
    # The source tyre's tread has holes when seen from one side only; a turned tyre has none and is lighter.
    tv = [v.co - at for v in raw[ids[1]].data.vertices]; w = max(abs(v.x) for v in tv); R = max(math.hypot(v.y, v.z) for v in tv)
    ri = max(math.hypot(v.co.y - at.y, v.co.z - at.z) for v in raw[ids[0]].data.vertices) - .004
    half = [(.012, R), (.012, R - .006), (.022, R - .006), (.022, R), (w * .72, R - .002), (w * .93, R - .014), (w, R - .036), (w * .93, ri + .012), (w * .84, ri)]
    tyre = lathe("tyre", "tyre", [(-x, r) for x, r in reversed(half)] + half); tyre.data.transform(Matrix.Translation(at))
    rim = raw[ids[0]]
    weld(rim, 2e-4, 30); simplify(paint(rim, "rim"), .36)
    # Tyre and rim apart: Chassis swaps and colours whatever is called rim.
    tyre.name = "wheel_" + n; rim.name = "rim_" + n; nodes += [pivot(tyre, at), pivot(rim, at, tyre)]

# ---- simpler versions for distance --------------------------------------------------------------------------------
def bare(o, least):
    """Drops every loose piece smaller than this, like knobs and slats, before simplifying."""
    bm = bmesh.new(); bm.from_mesh(o.data); small = []
    for part in islands(bm):
        co = [v.co for f in part for v in f.verts]
        if max(max(c[i] for c in co) - min(c[i] for c in co) for i in range(3)) < least: small += part
    bmesh.ops.delete(bm, geom=small, context="FACES"); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=least * .04)  # and the thin seals
    bm.to_mesh(o.data); bm.free()
def lod(o, ratios, angle=0, drop=0):
    for i, r in enumerate(ratios, 1):
        n = dup(o, "%s@%d" % (o.name, i)); n.parent = o; n.location = (0, 0, 0); n.rotation_euler = (0, 0, 0)
        weld(n, 1e-3, 40)
        if angle: flatten(n, angle * i)
        if drop: bare(n, drop)
        simplify(n, r); nodes.append(n)
lod(body, (1, .8), 4); lod(interior, (.25,), drop=.17); weld(interior_far, 1e-4, 40); flatten(interior_far, 25); simplify(interior_far, .45); interior_far.parent = interior; nodes.append(interior_far); lod(steering, (.25, .08)); lod(livery, (.6, .1)); lod(hood, (.5, .25)); lod(hood_paint, (.5, .25)); lod(under_hood["bay"], (.45, .1), drop=.035); lod(motor, (.4, .08), drop=.035)
for n in ("fl", "fr", "rl", "rr"): lod(bpy.data.objects["wheel_" + n], (.5, .2)); lod(bpy.data.objects["rim_" + n], (.6, .25))
# From a few metres the glovebox is just shut, as one mesh with the cabin.
shut = dup(glove, "shut"); shut.data.transform(Matrix.Translation(shut.location)); shut.location = (0, 0, 0); bpy.context.view_layer.update(); join("interior@1", [bpy.data.objects["interior@1"], shut])

lod(gate, (1, .8), 4)
flatten(hatch_far, 25); simplify(hatch_far, .45)
# Its inside joins last: simplified together with the outside, one of the two would vanish. The strip closes the gap above the boot's sill.
bpy.context.view_layer.update()
strip = lambda: block("hs", "atlas", (-.60, -1.88, .797), (.60, -1.84, .90), uv=DARK)
for o, inner in ((gate, hatch_lining), (bpy.data.objects["hatch@1"], dup(hatch_lining, "h1")), (bpy.data.objects["hatch@2"], hatch_far)): join(o.name, [o, inner, strip()])

for o in nodes:
    if o.type == "MESH": o.data.transform(Matrix.Scale(GROW, 4))
    o.location = o.location * GROW
    o.data and o.data.update()
im = bpy.data.images.new("atlas", cabin.SIZE, cabin.SIZE); im.pixels = ATLAS.ravel().tolist(); png = os.path.join(TMP, "atlas.png"); im.filepath_raw = png; im.file_format = "PNG"; im.save()
for m in (bpy.data.materials["atlas"], bpy.data.materials["gauges"], bpy.data.materials["clock"]): t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = im; m.node_tree.links.new(t.outputs[0], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
im.pack()
# The fan belt's picture: ribs, and pale print that shows it running.
strip = np.ones((8, 128, 4), np.float32); strip[..., :3] = .055; strip[:, ::8, :3] = strip[:, 1::8, :3] = .10; strip[2:6, 20:58, :3] = .42; strip[2:6, 30:34, :3] = strip[2:6, 44:47, :3] = .055
bl = bpy.data.images.new("belt", 128, 8); bl.pixels = strip.ravel().tolist(); belt_png = os.path.join(TMP, "belt.png"); bl.filepath_raw = belt_png; bl.file_format = "PNG"; bl.save(); bl.pack()
m = bpy.data.materials["belt"]; t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = bl; m.node_tree.links.new(t.outputs[0], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
if not LEFT:
    for n in ("engine", "engine_metal"): m = bpy.data.materials[n]; t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images["engine"]; m.node_tree.links.new(t.outputs[0], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
bpy.context.view_layer.update()
for o in nodes: print("NODE %-18s %5d" % (o.name, sum(len(p.vertices) - 2 for p in o.data.polygons) if o.type == "MESH" else 0))
export.write(args[0], nodes, {} if LEFT else {"atlas": png, "belt": belt_png, "engine": engine_png}, os.path.join(HERE, "..", "assets", "ae86.bin") if LEFT else None)
if len(args) > 1:
    keep = {o.name for o in nodes}
    for o in list(bpy.data.objects):
        if o.name not in keep: bpy.data.objects.remove(o)
        elif "@" in o.name or o.name in ("hood_paint", "lid_paint_l", "lid_paint_r", "spoiler_1", "spoiler_2", "lip_1"): o.hide_render = True
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args[1]))

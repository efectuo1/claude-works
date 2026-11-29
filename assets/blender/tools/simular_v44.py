"""Simulador de bpy para validar la logica de v44 sin Blender (no renderiza).

Uso: python3 simular_v44.py ../hub_isla_v44.py plano.png
Solo comprueba codigo, colisiones y alturas con obstaculos falsos. No sustituye a ejecutar el script en Blender."""
import math, random, sys, types, json
from unittest.mock import MagicMock

SRC = sys.argv[1]
OUT = sys.argv[2]

for m in ("bpy", "bmesh", "mathutils"):
    sys.modules[m] = MagicMock()

ns = {"__name__": "hub_sim", "__file__": SRC}
exec(compile(open(SRC, encoding="utf-8").read(), SRC, "exec"), ns)


class Loc:
    def __init__(self, v):
        self.x, self.y, self.z = v


class Obj:
    def __init__(self, name, loc, kind, rgb=None, parent=None, rot=(0, 0, 0), extra=None):
        self.name, self.kind, self.rgb, self.parent = name, kind, rgb, parent
        self.location = Loc(loc)
        self.rot = rot
        self.extra = extra or {}
        self.scale = (1, 1, 1)
        self.rotation_euler = rot
        self.type = "EMPTY" if kind == "empty" else "MESH"


REC = []


def world(o):
    x, y, z = o.location.x, o.location.y, o.location.z
    p = o.parent
    while p is not None:
        yaw = p.rot[2]
        c, s = math.cos(yaw), math.sin(yaw)
        x, y = x * c - y * s, x * s + y * c
        x += p.location.x; y += p.location.y; z += p.location.z
        p = p.parent
    return x, y, z


def fake_solid(name, build, loc, rgb, parent=None, rot=(0, 0, 0), rough=0.75, glow=0.0, smooth=False, scale=None):
    extra = {}
    if isinstance(build, tuple) and build[0] == "pydata":
        extra["verts"], extra["faces"] = build[1], build[2]
    o = Obj(name, tuple(loc), "mesh", rgb, parent, rot, extra)
    o.scale = scale
    REC.append(o)
    return o


def fake_group(name, loc, yaw=0.0):
    o = Obj(name, tuple(loc), "group", None, None, (0, 0, yaw))
    REC.append(o)
    return o


def fake_empty(root, name, x, y, z=0.3, size=0.8):
    o = Obj(name, (x, y, z), "empty", None, root)
    REC.append(o)
    return o


ns["solid"] = fake_solid
ns["group"] = fake_group
ns["empty_at"] = fake_empty
ns["_pydata"] = lambda verts, faces: ("pydata", verts, faces)
ns["tri_count"] = lambda objs: 0
ns["_target"][0] = MagicMock()
ns["_materials"].clear()

# ---- helper: escanear con objetos falsos ----
class FakeBB:
    pass


def make_island_obstacles(occ, rng, label):
    """Edificios falsos: plaza central, anillo, bloques repartidos y una laguna grande."""
    occ.block_disc(0, 0, 70)
    for k in range(24):
        a = rng.uniform(0, math.tau)
        r = rng.uniform(90, 330)
        occ.block_disc(math.cos(a) * r, math.sin(a) * r, rng.uniform(10, 30))
    occ.block_rect(120, 60, 200, 140)


def run(label):
    REC.clear()
    profile, dress = ns["V44_DRESS"][label]
    occ = ns["V44Occ"](profile)
    rng0 = random.Random(hash(label) & 0xFFFF)
    make_island_obstacles(occ, rng0, label)
    ns["v44_reserve"](occ)
    base_cells = sum(1 for c in occ.cells if c == 0)
    root = fake_group("root", (0, 0, 0))
    seed = 7 + 311
    ns["_v44_jitter"][0] = random.Random(1)
    rng = random.Random(seed + 4444)
    result = dress(root, occ, rng, seed)
    result["olas"] = ns["v44_foam"](root, occ, rng)
    ns["_v44_jitter"][0] = None
    return occ, result, list(REC), base_cells


import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

labels = ["Arabasta", "Skypiea", "Enies_Lobby", "Triller_Park", "Sabaody", "Marine_Ford"]
fig, axes = plt.subplots(2, 3, figsize=(21, 14))
report = {}
problems = []
for ax, label in zip(axes.flat, labels):
    occ, result, recs, base_free = run(label)
    prof = occ.profile
    # costa
    ang = [i * math.tau / 360 for i in range(361)]
    ax.plot([math.cos(a) * occ.coast(a) for a in ang], [math.sin(a) * occ.coast(a) for a in ang], "k-", lw=1)
    # celdas ocupadas
    n = ns["V44_N"]; half = ns["V44_HALF"]; cell = ns["V44_CELL"]
    for k, c in enumerate(occ.cells):
        if c == 1:
            j, i = divmod(k, n)
            ax.add_patch(plt.Rectangle((-half + i * cell, -half + j * cell), cell, cell, color="#bbbbbb", lw=0))
    maxz = 0.0
    hills = 0
    outside = 0
    counts = {}
    for o in recs:
        if o.kind == "empty":
            continue
        x, y, z = world(o)
        nm = o.name
        if "verts" in o.extra:
            vv = o.extra["verts"]
            zmax = max(v[2] for v in vv)
            if nm.endswith(("_Base", "_Media", "_Cima", "_Roca")):
                maxz = max(maxz, zmax)
            xs = [v[0] for v in vv]; ys = [v[1] for v in vv]
            ax.scatter(xs[::6], ys[::6], s=2, c=[tuple(c / 255 for c in o.rgb)] * len(xs[::6]), zorder=3)
            hills += 1
            if nm.endswith(("_Base", "_Media", "_Cima", "_Roca")):
                for v in vv:
                    if math.hypot(v[0], v[1]) > occ.coast(math.atan2(v[1], v[0])) + 0.5:
                        outside += 1
            continue
        key = nm.split("_")[1] if nm.startswith("V44_") else nm
        counts[key] = counts.get(key, 0) + 1
        if nm.startswith("V44_Espuma"):
            ax.plot(x, y, ".", c="#4ab", ms=1)
            continue
        col = tuple(c / 255 for c in o.rgb) if o.rgb else (0, 0, 0)
        ax.plot(x, y, "o", c=col, ms=2, zorder=4)
    # comprobaciones
    for o in recs:
        if o.kind == "mesh" and "verts" not in o.extra and o.name.startswith(("V44_Risco", "V44_Coral", "V44_RiscoNube")):
            x, y, z = world(o)
            if math.hypot(x, y) > occ.coast(math.atan2(y, x)):
                problems.append(f"{label}: {o.name} fuera de la costa")
    ax.set_aspect("equal"); ax.set_title(f"{label}  (colinas {hills}, cima max {maxz:.0f})")
    ax.set_xlim(-480, 480); ax.set_ylim(-480, 480)
    report[label] = {"result": result, "colinas_mallas": hills, "z_max_relieve": round(maxz, 1),
                     "vertices_fuera_costa": outside, "piezas": len(recs), "libre_antes": base_free}
    # material check
plt.tight_layout()
plt.savefig(OUT, dpi=60)
print(json.dumps(report, indent=1, ensure_ascii=False))
print("PROBLEMAS:", problems or "ninguno")

# ---- vista 3D del relieve (solo mallas de colinas) ----
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
fig = plt.figure(figsize=(20, 9))
for n, label in enumerate(["Enies_Lobby", "Arabasta"]):
    occ, result, recs, _ = run(label)
    ax = fig.add_subplot(1, 2, n + 1, projection="3d")
    polys, cols = [], []
    for o in recs:
        if "verts" in o.extra and o.name.endswith(("_Base", "_Media", "_Cima", "_Roca")):
            vv = o.extra["verts"]
            for f in o.extra["faces"]:
                polys.append([vv[i] for i in f])
                cols.append(tuple(c / 255 for c in o.rgb))
    pc = Poly3DCollection(polys, facecolors=cols, edgecolors="none")
    ax.add_collection3d(pc)
    ang = [i * math.tau / 200 for i in range(201)]
    ax.plot([math.cos(a) * occ.coast(a) for a in ang], [math.sin(a) * occ.coast(a) for a in ang], [0] * 201, "k-", lw=0.6)
    ax.set_xlim(-430, 430); ax.set_ylim(-430, 430); ax.set_zlim(0, 430)
    ax.set_box_aspect((1, 1, 0.35)); ax.view_init(elev=28, azim=-60); ax.set_title(label)
plt.tight_layout(); plt.savefig("relieve3d_v44.png", dpi=55)

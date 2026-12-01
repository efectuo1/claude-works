"""SABAODY v4 — Arrecife Lunar (Blender 5.x, 1 unidad = 1 stud).

Script autónomo: limpia la escena, genera SOLO este mapa y exporta
  ~/claude-works-blender-out/sabaody_v14.fbx   (mallas + Empties de jugabilidad)
  ~/claude-works-blender-out/sabaody_v14_manifest.json (coordenadas de marcadores)

Convenciones heredadas del hub (los Empties se importan igual que antes):
  Marcador_Sabaody_<JEFE|FLECHA|RETO|PUZZLE|SECRETO|RAZA>, Jefe_Arena,
  Spawn_Mob_<tag>_<k>, ZonaSegura_<nombre>, Sala_Secreta_<nombre>.
Local: +X hacia fuera de la isla, el barco llega por -X (puerto).
"""

import json
import math
import os
import random

import bpy

# ======================================================================
# CONFIGURACIÓN
# ======================================================================
OUT_DIR = os.path.expanduser("~/claude-works-blender-out")
SEED = 7
QUALITY = 1.0          # 0.6 liviano | 1.0 normal | 1.4 detallado
EXPORT_FBX = True
SEA_Z = -24.0          # nivel del mar (igual que el resto de islas)
WATER_Z = -6.0         # agua de canales (cascadas al mar en los bordes)
GRID = 4.0             # resolución del terreno (studs)
MAP_HALF = 560.0
TILE = 160.0           # las mallas se parten en losetas de 160 studs
MAX_TRIS = 14000       # tope de triángulos por malla (límite de Roblox)
LABEL = "Sabaody"      # nombre usado en los marcadores



DOME_TINTS = [(200, 240, 255), (255, 215, 240), (255, 250, 205), (222, 214, 255), (208, 255, 232)]


def rgb(*c):
    return tuple(c)


# ======================================================================
# PALETA (0-255)
# ======================================================================
P = {
    "sea": (30, 150, 200), "water": (74, 208, 228), "lagoon": (64, 188, 204),
    "grass": [(86, 146, 62), (104, 160, 70), (124, 174, 80)], "moss": (110, 160, 66), "moss2": (96, 150, 56), "dirt": (150, 124, 86),
    "sand": (232, 214, 166), "sand_wet": (190, 172, 132),
    "rock": (152, 178, 180), "rock_dark": (92, 122, 138), "rock_warm": (198, 172, 152),
    "quay": (214, 216, 206), "paving": (240, 228, 205), "paving2": (246, 192, 162),
    "paving3": (170, 224, 228), "paving_dark": (196, 186, 166),
    "wood": (178, 130, 86), "wood_dark": (120, 82, 54), "wood_light": (226, 188, 132),
    "trunk": (126, 96, 66), "trunk_dark": (78, 60, 42),
    "leaf": [(64, 144, 74), (82, 164, 84), (112, 182, 88), (44, 112, 64), (96, 170, 100)],
    "coral": [(255, 122, 142), (255, 172, 112), (182, 142, 236), (255, 214, 112), (112, 226, 216)],
    "pearl": (246, 244, 238), "pearls": [(190, 245, 255), (255, 205, 235), (255, 245, 195), (215, 205, 255), (200, 255, 225), (255, 225, 200)],
    "roofs": [(168, 76, 58), (64, 112, 128), (190, 144, 70), (112, 88, 132), (86, 130, 92)],
    "walls": [(236, 226, 204), (224, 206, 176), (206, 216, 212), (230, 200, 184), (216, 224, 196)],
    "white": (248, 248, 244), "gold": (255, 208, 82), "iron": (72, 78, 92),
    "marine": (40, 78, 152), "marine_light": (214, 226, 242),
    "window": (255, 240, 184), "glow_cyan": (120, 232, 255), "red": (232, 70, 70),
    "canvas": [(236, 70, 74), (250, 245, 235)],
    "sail": (248, 242, 226), "dummy": (230, 196, 120),
}


BUBBLE_SET = set()


BUBBLE_SET.update(P["pearls"])
BUBBLE_SET.update(DOME_TINTS)


# ======================================================================
# MATEMÁTICAS
# ======================================================================
def clamp(v, a, b):
    return a if v < a else b if v > b else v


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(t):
    t = clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def ang_diff(a, b):
    return (a - b + math.pi) % (2.0 * math.pi) - math.pi


def gauss(th, c, s):
    d = ang_diff(th, c)
    return math.exp(-(d / s) ** 2)


def _hash(ix, iy, seed):
    n = (ix * 374761393 + iy * 668265263 + seed * 2147483647) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def vnoise(x, y, seed=0):
    ix, iy = math.floor(x), math.floor(y)
    fx, fy = x - ix, y - iy
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = _hash(ix, iy, seed), _hash(ix + 1, iy, seed)
    c, d = _hash(ix, iy + 1, seed), _hash(ix + 1, iy + 1, seed)
    return lerp(lerp(a, b, fx), lerp(c, d, fx), fy)


def fbm(x, y, seed=0, octs=3):
    s, amp, f = 0.0, 0.5, 1.0
    for o in range(octs):
        s += amp * vnoise(x * f, y * f, seed + o * 17)
        amp *= 0.5
        f *= 2.03
    return s / 0.875


def seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 == 0 else clamp(((px - ax) * dx + (py - ay) * dy) / l2, 0.0, 1.0)
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def dist_poly(px, py, pts):
    return min(seg_dist(px, py, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])
               for i in range(len(pts) - 1))


def catmull(pts, per=8):
    """Curva suave que pasa por los puntos (Catmull-Rom)."""
    if len(pts) < 3:
        return list(pts)
    p = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        for k in range(per):
            t = k / per
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t +
                                    (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2 +
                                    (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3)
                             for j in range(len(p1))))
    out.append(tuple(pts[-1]))
    return out


def euler_mat(rx, ry, rz):
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    return ((cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx),
            (sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx),
            (-sy, cy * sx, cy * cx))


def mat_mul(A, Bm):
    return tuple(tuple(sum(A[i][k] * Bm[k][j] for k in range(3)) for j in range(3)) for i in range(3))


def mat_vec(R, v):
    return (R[0][0] * v[0] + R[0][1] * v[1] + R[0][2] * v[2],
            R[1][0] * v[0] + R[1][1] * v[1] + R[1][2] * v[2],
            R[2][0] * v[0] + R[2][1] * v[1] + R[2][2] * v[2])


IDENT = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def _lc(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


_ANCH = [(58, 112, 56), (88, 146, 64), (126, 174, 78), (164, 170, 92)]
GROUND_RAMP = [_lc(_ANCH[min(3, int(i / 8 * 3))], _ANCH[min(3, int(i / 8 * 3) + 1)], i / 8 * 3 - int(i / 8 * 3)) for i in range(9)]


def seg_count(n):
    return max(5, int(round(n * QUALITY)))


# ======================================================================
# PRIMITIVAS (devuelven (verts, faces) en coordenadas locales)
# ======================================================================
_circ = {}


def circ(n):
    c = _circ.get(n)
    if c is None:
        c = [(math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n)) for i in range(n)]
        _circ[n] = c
    return c


def m_box(sx, sy, sz):
    x, y, z = sx / 2, sy / 2, sz / 2
    v = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z), (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return v, f


def m_cyl(r0, r1, h, n, caps=True):
    c = circ(n)
    hz = h / 2
    v = [(cx * r0, cy * r0, -hz) for cx, cy in c]
    f = []
    if r1 > 1e-4:
        v += [(cx * r1, cy * r1, hz) for cx, cy in c]
        for i in range(n):
            j = (i + 1) % n
            f.append((i, j, n + j, n + i))
        if caps:
            f.append(tuple(reversed(range(n))))
            f.append(tuple(range(n, 2 * n)))
    else:
        v.append((0.0, 0.0, hz))
        for i in range(n):
            f.append((i, (i + 1) % n, n))
        if caps:
            f.append(tuple(reversed(range(n))))
    return v, f


def m_sphere(rings, segs, hemi=False, noise=0.0, seed=0):
    c = circ(segs)
    lat = []
    if hemi:
        h = max(2, rings // 2)
        lat = [(math.pi / 2) * i / h for i in range(1, h + 1)]
    else:
        lat = [math.pi * i / rings for i in range(1, rings)]
    rnd = random.Random(seed)
    v = [(0.0, 0.0, 1.0)]
    for phi in lat:
        s, z = math.sin(phi), math.cos(phi)
        for cx, cy in c:
            k = 1.0 + (rnd.uniform(-noise, noise) if noise else 0.0)
            v.append((s * cx * k, s * cy * k, z * k))
    f = []
    for i in range(segs):
        f.append((0, 1 + i, 1 + (i + 1) % segs))
    for r in range(len(lat) - 1):
        a, b = 1 + r * segs, 1 + (r + 1) * segs
        for i in range(segs):
            j = (i + 1) % segs
            f.append((a + i, b + i, b + j, a + j))
    last = 1 + (len(lat) - 1) * segs
    if hemi:
        f.append(tuple(reversed(range(last, last + segs))))
    else:
        v.append((0.0, 0.0, -1.0))
        bi = len(v) - 1
        for i in range(segs):
            f.append((last + (i + 1) % segs, last + i, bi))
    return v, f


def m_torus(R, r, ns, nm):
    v, f = [], []
    for i in range(ns):
        a = 2 * math.pi * i / ns
        ca, sa = math.cos(a), math.sin(a)
        for j in range(nm):
            b = 2 * math.pi * j / nm
            d = R + r * math.cos(b)
            v.append((d * ca, d * sa, r * math.sin(b)))
    for i in range(ns):
        i2 = (i + 1) % ns
        for j in range(nm):
            j2 = (j + 1) % nm
            f.append((i * nm + j, i2 * nm + j, i2 * nm + j2, i * nm + j2))
    return v, f


def m_gable(w, d, h, over=0.6):
    hx, hy = w / 2 + over, d / 2 + over
    v = [(-hx, -hy, 0), (hx, -hy, 0), (hx, hy, 0), (-hx, hy, 0), (-hx, 0, h), (hx, 0, h)]
    f = [(0, 1, 5, 4), (2, 3, 4, 5), (3, 0, 4), (1, 2, 5), (0, 3, 2, 1)]
    return v, f


def signed_volume(v, f):
    s = 0.0
    for face in f:
        a = v[face[0]]
        for k in range(1, len(face) - 1):
            b, c = v[face[k]], v[face[k + 1]]
            s += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) +
                  a[2] * (b[0] * c[1] - b[1] * c[0]))
    return s / 6.0


def orient(v, f):
    """Voltea las caras si la malla cerrada quedó hacia dentro."""
    if signed_volume(v, f) < 0:
        return v, [tuple(reversed(face)) for face in f]
    return v, f


# ======================================================================
# GEOGRAFÍA: contorno, canales, relieve
# ======================================================================
RING_R, RING_W = 170.0, 26.0
CANALS = {
    "Norte": (catmull([(-60, 152), (-80, 232), (-32, 306), (-36, 402)], 8), 18.0),
    "Sur": (catmull([(-46, -152), (-22, -236), (-98, -312), (-86, -404)], 8), 18.0),
    "NorEste": (catmull([(108, 108), (196, 96), (300, 126), (404, 112)], 8), 16.0),
    "SurEste": (catmull([(108, -108), (198, -112), (300, -98), (404, -126)], 8), 16.0),
}
PONDS = [(228, 176, 34.0, 20.0, 0.3)]          # cx, cy, rx, ry, rot  (estanque del parque)
CANAL_MOUTHS = ["Norte", "Sur", "NorEste", "SurEste"]

# Plataformas planas para edificios: x, y, r_plano, r_mezcla, z
FLATS = [
    (-338, 0, 52, 70, -14.0),   # puerto (muelle bajo)
    (0, 0, 112, 26, 6.0),       # Gran Manglar
    (176, 206, 86, 50, 2.5),    # parque
    (176, -206, 64, 44, 3.0),   # casa de subastas
    (30, -306, 74, 44, 4.0),    # base de la marina
    (318, 0, 66, 46, 2.0),      # coliseo
    (-232, 0, 40, 40, 0.0),     # plaza del mercado
]


def beach_w(th):
    return max(0.85 * gauss(th, -0.96, 0.17), 0.75 * gauss(th, 1.78, 0.15), 0.6 * gauss(th, 0.55, 0.13))


def quay_w(th):
    return gauss(th, math.pi, 0.36)


def outline_r(th):
    r = 490 + 20 * math.sin(3 * th + 0.6) + 11 * math.sin(5 * th + 2.1) + 6 * math.sin(9 * th + 1.0)
    return r - beach_w(th) * 62.0 + quay_w(th) * 6.0


def rim_width(th):
    q = quay_w(th)
    return lerp(24.0 + 46.0 * beach_w(th), 9.0, q)


def rim_top(th):
    return -14.0 * quay_w(th)


def water_s(x, y):
    """Distancia con signo al agua interior: >0 tierra, <0 agua."""
    r = math.hypot(x, y)
    s = abs(r - RING_R) - RING_W / 2
    for pts, w in CANALS.values():
        s = min(s, dist_poly(x, y, pts) - w / 2)
    for cx, cy, rx, ry, rot in PONDS:
        c, sn = math.cos(rot), math.sin(rot)
        dx, dy = x - cx, y - cy
        u, v = dx * c + dy * sn, -dx * sn + dy * c
        k = math.hypot(u / rx, v / ry)
        s = min(s, (k - 1.0) * min(rx, ry))
    return s


def base_h(x, y):
    z = 0.4 + 2.2 * fbm(x * 0.012, y * 0.012, 3, 3) + 0.5 * math.sin(x * 0.03) * math.cos(y * 0.027)
    fall = 1.0
    for fx, fy, rf, rb, fz in FLATS:
        d = math.hypot(x - fx, y - fy)
        if d < rf + rb:
            z = lerp(fz, z, smooth((d - rf) / rb))
        fall = min(fall, smooth((d - rf) / (rb + 1.0)))
    z += ((vnoise(x * 0.07, y * 0.07, 7) - 0.5) * 1.3 + (vnoise(x * 0.13, y * 0.13, 9) - 0.5) * 0.6) * fall
    return z


def terrain_h(x, y):
    th = math.atan2(y, x)
    r = math.hypot(x, y)
    d_out = outline_r(th) - r
    z = base_h(x, y)
    s = water_s(x, y)
    if s < 13.0:
        if s >= 0:
            wb = WATER_Z + 22.0 * smooth(s / 13.0)
        else:
            wb = WATER_Z - 8.0 * smooth(-s / 9.0)
        z = min(z, wb)
    W = rim_width(th)
    if d_out < 10.0:
        top = rim_top(th)
        if d_out <= -W:
            rb = SEA_Z - 2.0
        elif d_out <= 0:
            rb = lerp(SEA_Z - 2.0, top, smooth((d_out + W) / W))
        else:
            rb = top + d_out * 0.45
        z = min(z, rb)
    return z


# ======================================================================
# OCUPACIÓN (evita solapes al esparcir cosas)
# ======================================================================
class Occ:
    def __init__(self, cell=24.0):
        self.cell = cell
        self.g = {}

    def add(self, x, y, r):
        c = self.cell
        for i in range(int((x - r) // c), int((x + r) // c) + 1):
            for j in range(int((y - r) // c), int((y + r) // c) + 1):
                self.g.setdefault((i, j), []).append((x, y, r))

    def free(self, x, y, r):
        c = self.cell
        for i in range(int((x - r) // c) - 1, int((x + r) // c) + 2):
            for j in range(int((y - r) // c) - 1, int((y + r) // c) + 2):
                for ox, oy, orr in self.g.get((i, j), ()):
                    if math.hypot(x - ox, y - oy) < r + orr:
                        return False
        return True


def land_ok(x, y, margin=4.0, zmin=-1.5):
    th = math.atan2(y, x)
    if outline_r(th) - math.hypot(x, y) < margin + 6:
        return False
    if water_s(x, y) < margin:
        return False
    return terrain_h(x, y) > zmin


# ======================================================================
# MUNDO: mallas agrupadas por zona, material y loseta
# ======================================================================
class World:
    def __init__(self, seed):
        self.rng = random.Random(seed)
        self.seed = seed
        self.buckets = {}
        self.mats = {}
        self.colls = {}
        self.manifest = []
        self.occ = Occ()
        self.root = None
        self._gz = {}

    def gz(self, x, y):
        key = (round(x, 1), round(y, 1))
        v = self._gz.get(key)
        if v is None:
            v = terrain_h(x, y)
            if len(self._gz) < 400000:
                self._gz[key] = v
        return v

    def collection(self, name):
        c = self.colls.get(name)
        if c is None:
            c = bpy.data.collections.new(name)
            self.root.children.link(c)
            self.colls[name] = c
        return c

    def material(self, mat):
        m = self.mats.get(mat)
        if m is not None:
            return m
        color, rough, glow, _smooth = mat
        is_bubble = isinstance(color, tuple) and len(color) == 2 and color[0] in ("bubble", "glass")
        is_glass = is_bubble and color[0] == "glass"
        if is_bubble:
            color = color[1]
        m = bpy.data.materials.new(name="Sab_%02x%02x%02x_%d" % (color[0], color[1], color[2], len(self.mats)))
        m.use_nodes = True
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        lin = tuple((v / 255.0) ** 2.2 for v in color) + (1.0,)
        if bsdf:
            bsdf.inputs["Base Color"].default_value = lin
            bsdf.inputs["Roughness"].default_value = rough
            if glow > 0:
                try:
                    bsdf.inputs["Emission Color"].default_value = lin
                    bsdf.inputs["Emission Strength"].default_value = glow
                except KeyError:
                    pass
        if is_bubble:
            al = 0.07 if is_glass else 0.22
            lin = tuple(min(1.0, c * 1.25) for c in lin[:3]) + (al,)
            if bsdf:
                bsdf.inputs["Base Color"].default_value = lin
                bsdf.inputs["Alpha"].default_value = al
                bsdf.inputs["Roughness"].default_value = 0.05
                try:
                    bsdf.inputs["IOR"].default_value = 1.33
                except KeyError:
                    pass
                try:
                    bsdf.inputs["Coat Weight"].default_value = 0.0 if is_glass else 1.0
                    bsdf.inputs["Coat Roughness"].default_value = 0.02
                except KeyError:
                    pass
                try:
                    bsdf.inputs["Emission Color"].default_value = lin
                    bsdf.inputs["Emission Strength"].default_value = 0.1 if is_glass else 0.6
                except KeyError:
                    pass
            try:
                m.blend_method = "BLEND"
            except Exception:
                pass
            try:
                m.surface_render_method = "BLENDED"
            except Exception:
                pass
        m.diffuse_color = lin
        self.mats[mat] = m
        return m

    def emit(self, zone, mat, verts, faces):
        if not verts:
            return
        key = (zone, mat, int(verts[0][0] // TILE), int(verts[0][1] // TILE))
        chunks = self.buckets.get(key)
        if chunks is None:
            chunks = self.buckets[key] = [{"v": [], "f": [], "t": 0}]
        cur = chunks[-1]
        nt = sum(len(f) - 2 for f in faces)
        if cur["t"] + nt > MAX_TRIS and cur["t"] > 0:
            cur = {"v": [], "f": [], "t": 0}
            chunks.append(cur)
        off = len(cur["v"])
        cur["v"].extend(verts)
        cur["f"].extend(tuple(i + off for i in f) for f in faces)
        cur["t"] += nt

    def flush(self):
        total = 0
        for (zone, mat, ti, tj), chunks in self.buckets.items():
            coll = self.collection(zone)
            for k, ch in enumerate(chunks):
                if not ch["f"]:
                    continue
                name = "%s_%d_%d_%d_%d" % (zone, len(self.mats) and abs(hash(mat)) % 997, ti, tj, k)
                mesh = bpy.data.meshes.new(name)
                mesh.from_pydata(ch["v"], [], ch["f"])
                mesh.update()
                mesh.materials.append(self.material(mat))
                if mat[3]:
                    try:
                        mesh.shade_smooth()
                    except Exception:
                        for p in mesh.polygons:
                            p.use_smooth = True
                obj = bpy.data.objects.new(name, mesh)
                coll.objects.link(obj)
                total += ch["t"]
        self.buckets = {}
        return total

    def empty(self, name, x, y, z=None, zone="Marcadores", size=3.0, kind="", **props):
        if z is None:
            z = self.gz(x, y) + 0.3
        obj = bpy.data.objects.new(name, None)
        obj.empty_display_type = "PLAIN_AXES"
        obj.empty_display_size = size
        obj.location = (x, y, z)
        self.collection(zone).objects.link(obj)
        for k, v in props.items():
            obj[k] = v
        rec = {"name": name, "tipo": kind, "blender": [round(x, 2), round(y, 2), round(z, 2)],
               "roblox": [round(x, 2), round(z, 2), round(-y, 2)]}
        rec.update({k: v for k, v in props.items()})
        self.manifest.append(rec)
        return obj


# ======================================================================
# CONSTRUCTOR POR ZONA (con marco de coordenadas local)
# ======================================================================
class B:
    def __init__(self, w, zone):
        self.w, self.zone = w, zone
        self.fr = (IDENT, (0.0, 0.0, 0.0))
        self.stack = []

    # --- marco local ---
    def push(self, loc=(0.0, 0.0, 0.0), yaw=0.0):
        R, t = self.fr
        c, s = math.cos(yaw), math.sin(yaw)
        Rl = ((c, -s, 0.0), (s, c, 0.0), (0.0, 0.0, 1.0))
        o = mat_vec(R, loc)
        self.stack.append(self.fr)
        self.fr = (mat_mul(R, Rl), (o[0] + t[0], o[1] + t[1], o[2] + t[2]))

    def pop(self):
        self.fr = self.stack.pop()

    def world(self, lx, ly, lz=0.0):
        R, t = self.fr
        o = mat_vec(R, (lx, ly, lz))
        return o[0] + t[0], o[1] + t[1], o[2] + t[2]

    def _put(self, color, v, f, loc, rot, rough, glow, smooth_, scale=None):
        R, t = self.fr
        if rot != (0.0, 0.0, 0.0):
            R = mat_mul(R, euler_mat(*rot))
        o = mat_vec(self.fr[0], loc)
        tx, ty, tz = o[0] + t[0], o[1] + t[1], o[2] + t[2]
        r0, r1, r2 = R
        if scale is None:
            out = [(r0[0] * x + r0[1] * y + r0[2] * z + tx, r1[0] * x + r1[1] * y + r1[2] * z + ty,
                    r2[0] * x + r2[1] * y + r2[2] * z + tz) for x, y, z in v]
        else:
            sx, sy, sz = scale
            out = [(r0[0] * x * sx + r0[1] * y * sy + r0[2] * z * sz + tx,
                    r1[0] * x * sx + r1[1] * y * sy + r1[2] * z * sz + ty,
                    r2[0] * x * sx + r2[1] * y * sy + r2[2] * z * sz + tz) for x, y, z in v]
        self.w.emit(self.zone, (color, rough, glow, smooth_), out, f)

    # --- piezas ---
    def box(self, size, loc, color, rot=(0.0, 0.0, 0.0), glow=0.0, rough=0.85):
        v, f = m_box(*size)
        self._put(color, v, f, loc, rot, rough, glow, False)

    def cyl(self, r, h, loc, color, rot=(0.0, 0.0, 0.0), n=12, r1=None, glow=0.0, rough=0.85, caps=True,
            smooth_=False):
        v, f = m_cyl(r, r if r1 is None else r1, h, seg_count(n), caps)
        self._put(color, v, f, loc, rot, rough, glow, smooth_)

    def cone(self, r, h, loc, color, rot=(0.0, 0.0, 0.0), n=10, **kw):
        self.cyl(r, h, loc, color, rot, n, r1=0.0, **kw)

    def ball(self, r, loc, color, scale=(1.0, 1.0, 1.0), rings=6, segs=10, hemi=False, glow=0.0, rough=0.5,
             noise=0.0, seed=0, rot=(0.0, 0.0, 0.0), bubble=False):
        v, f = m_sphere(max(3, seg_count(rings)), seg_count(segs), hemi, noise, seed)
        if bubble:
            color = ("bubble", color)
        self._put(color, v, f, loc, rot, rough, glow, noise == 0.0,
                  scale=(r * scale[0], r * scale[1], r * scale[2]))

    def torus(self, R, r, loc, color, rot=(0.0, 0.0, 0.0), ns=24, nm=6, glow=0.0, rough=0.6):
        v, f = m_torus(R, r, seg_count(ns), max(4, nm))
        self._put(color, v, f, loc, rot, rough, glow, False)

    def gable(self, w, d, h, loc, color, over=0.6, rot=(0.0, 0.0, 0.0), rough=0.85):
        v, f = m_gable(w, d, h, over)
        v, f = orient(v, f)
        self._put(color, v, f, loc, rot, rough, 0.0, False)

    def solid(self, v, f, color, loc=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0), rough=0.85, glow=0.0, closed=True):
        if closed:
            v, f = orient(v, f)
        self._put(color, v, f, loc, rot, rough, glow, False)

    def tube(self, pts, radii, color, sides=6, glow=0.0, rough=0.85, caps=True, smooth_=True):
        """Tubo siguiendo una polilínea (coordenadas del marco local)."""
        n = len(pts)
        if n < 2:
            return
        sides = seg_count(sides)
        if not isinstance(radii, (list, tuple)):
            radii = [radii] * n
        tang = []
        for i in range(n):
            a = pts[max(0, i - 1)]
            b = pts[min(n - 1, i + 1)]
            d = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
            L = math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2) or 1.0
            tang.append((d[0] / L, d[1] / L, d[2] / L))
        t0 = tang[0]
        ref = (0.0, 0.0, 1.0) if abs(t0[2]) < 0.9 else (1.0, 0.0, 0.0)
        nx = (ref[1] * t0[2] - ref[2] * t0[1], ref[2] * t0[0] - ref[0] * t0[2], ref[0] * t0[1] - ref[1] * t0[0])
        L = math.sqrt(nx[0] ** 2 + nx[1] ** 2 + nx[2] ** 2) or 1.0
        nrm = (nx[0] / L, nx[1] / L, nx[2] / L)
        v, f = [], []
        c = circ(sides)
        for i in range(n):
            t = tang[i]
            dot = nrm[0] * t[0] + nrm[1] * t[1] + nrm[2] * t[2]
            nrm = (nrm[0] - dot * t[0], nrm[1] - dot * t[1], nrm[2] - dot * t[2])
            L = math.sqrt(nrm[0] ** 2 + nrm[1] ** 2 + nrm[2] ** 2) or 1.0
            nrm = (nrm[0] / L, nrm[1] / L, nrm[2] / L)
            bn = (t[1] * nrm[2] - t[2] * nrm[1], t[2] * nrm[0] - t[0] * nrm[2], t[0] * nrm[1] - t[1] * nrm[0])
            r = radii[i]
            for cx, cy in c:
                v.append((pts[i][0] + (nrm[0] * cx + bn[0] * cy) * r, pts[i][1] + (nrm[1] * cx + bn[1] * cy) * r,
                          pts[i][2] + (nrm[2] * cx + bn[2] * cy) * r))
        for i in range(n - 1):
            a, b = i * sides, (i + 1) * sides
            for k in range(sides):
                k2 = (k + 1) % sides
                f.append((a + k, a + k2, b + k2, b + k))
        if caps:
            f.append(tuple(reversed(range(sides))))
            f.append(tuple(range((n - 1) * sides, n * sides)))
        v, f = orient(v, f) if caps else (v, f)
        self._put(color, v, f, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), rough, glow, smooth_)

    def ribbon(self, pts, width, color, thick=0.3, glow=0.0, rough=0.9):
        """Cinta con grosor siguiendo puntos 3D (para caminos, pasarelas, rieles)."""
        n = len(pts)
        if n < 2:
            return
        top, bot = [], []
        for i in range(n):
            a = pts[max(0, i - 1)]
            b = pts[min(n - 1, i + 1)]
            dx, dy = b[0] - a[0], b[1] - a[1]
            L = math.hypot(dx, dy) or 1.0
            ox, oy = -dy / L * width / 2, dx / L * width / 2
            p = pts[i]
            top.append(((p[0] - ox, p[1] - oy, p[2]), (p[0] + ox, p[1] + oy, p[2])))
        v, f = [], []
        for i in range(n):
            l, r = top[i]
            v += [l, r, (l[0], l[1], l[2] - thick), (r[0], r[1], r[2] - thick)]
        for i in range(n - 1):
            a, b = i * 4, (i + 1) * 4
            f.append((a + 0, b + 0, b + 1, a + 1))          # tapa superior
            f.append((a + 1, b + 1, b + 3, a + 3))          # lado derecho
            f.append((a + 0, a + 2, b + 2, b + 0))          # lado izquierdo
            f.append((a + 2, a + 3, b + 3, b + 2))          # fondo
        f.append((0, 1, 3, 2))
        e = (n - 1) * 4
        f.append((e, e + 2, e + 3, e + 1))
        v, f = orient(v, f)
        self._put(color, v, f, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), rough, glow, False)

    def sector(self, r0, r1, h, a0, a1, loc, color, n=24, rough=0.85, glow=0.0):
        """Sector de anillo con grosor (muros curvos, gradas)."""
        n = max(3, seg_count(n))
        v, f = [], []
        for i in range(n + 1):
            a = a0 + (a1 - a0) * i / n
            ca, sa = math.cos(a), math.sin(a)
            v += [(ca * r0, sa * r0, 0.0), (ca * r1, sa * r1, 0.0), (ca * r1, sa * r1, h), (ca * r0, sa * r0, h)]
        for i in range(n):
            a, b = i * 4, (i + 1) * 4
            f += [(a + 1, b + 1, b + 2, a + 2), (a + 0, b + 0, b + 3, a + 3),
                  (a + 3, b + 3, b + 2, a + 2), (a + 0, a + 1, b + 1, b + 0)]
        f.append((0, 3, 2, 1))
        e = n * 4
        f.append((e, e + 1, e + 2, e + 3))
        v, f = orient(v, f)
        self._put(color, v, f, loc, (0.0, 0.0, 0.0), rough, glow, False)

    def zone_marker(self, name, x, y, color, r=2.5, glow=1.5):
        z = self.w.gz(x, y)
        self.cyl(r, 0.25, (x, y, z + 0.18), color, n=16, glow=glow, rough=0.3)
        self.torus(r, 0.22, (x, y, z + 0.34), color, ns=20, nm=5, glow=glow * 2, rough=0.3)


# ======================================================================
# TERRENO + AGUA
# ======================================================================
def build_terrain(w):
    n = int(2 * MAP_HALF / GRID) + 1
    xs = [-MAP_HALF + i * GRID for i in range(n)]
    H = [[terrain_h(x, y) for y in xs] for x in xs]
    S = [[water_s(x, y) for y in xs] for x in xs]
    cells = 0
    for i in range(n - 1):
        for j in range(n - 1):
            h00, h10, h01, h11 = H[i][j], H[i + 1][j], H[i][j + 1], H[i + 1][j + 1]
            hmax, hmin = max(h00, h10, h01, h11), min(h00, h10, h01, h11)
            if hmax < SEA_Z + 1.2:
                continue
            x0, y0 = xs[i], xs[j]
            x1, y1 = x0 + GRID, y0 + GRID
            cx, cy = x0 + GRID / 2, y0 + GRID / 2
            zavg = (h00 + h10 + h01 + h11) / 4
            slope = (hmax - hmin) / GRID
            s_in = S[i][j]
            th = math.atan2(cy, cx)
            r = math.hypot(cx, cy)
            d_out = outline_r(th) - r
            if d_out < 14 and beach_w(th) < 0.2 and quay_w(th) < 0.2 and zavg < 0.5 and s_in > 12:
                col = P["rock"] if zavg > -12 else P["rock_dark"]
            elif slope > 1.25:
                if s_in < 11 and zavg > WATER_Z - 8 and d_out > 4:
                    col = P["quay"] if zavg > WATER_Z + 3 else P["rock_dark"]
                else:
                    col = P["rock"] if zavg > -10 else P["rock_dark"]
            elif quay_w(th) > 0.25 and d_out > -4 and zavg < -4:
                col = P["quay"]
            elif zavg < WATER_Z - 0.6 and d_out > -2 and s_in < 12:
                col = P["lagoon"]
            elif zavg < -3.5 and d_out < 40:
                col = P["sand_wet"] if zavg < -12 else P["sand"]
            elif d_out < 26 and zavg < 1.6 and beach_w(th) > 0.25:
                col = P["sand"]
            else:
                q = clamp((fbm(cx * 0.03, cy * 0.03, 11, 3) - 0.2) / 0.6, 0.0, 0.999)
                col = GROUND_RAMP[int(q * 9)]
                if vnoise(cx * 0.045, cy * 0.045, 21) > 0.80:
                    col = P["dirt"]
                if s_in < 5.5 and zavg < 1.0:
                    col = P["sand_wet"]
            v = [(x0, y0, h00), (x1, y0, h10), (x1, y1, h11), (x0, y1, h01)]
            w.emit("Terreno", (col, 0.95, 0.0, False), v, [(0, 1, 2, 3)])
            cells += 1
            # agua del canal / estanque
            if hmin < WATER_Z - 0.4 and d_out > -4 and s_in < 7:
                wv = [(x0, y0, WATER_Z), (x1, y0, WATER_Z), (x1, y1, WATER_Z), (x0, y1, WATER_Z)]
                w.emit("Agua", (P["water"], 0.12, 0.35, False), wv, [(0, 1, 2, 3)])
    return cells


def setup_scene(label):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = label
    for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            scene.render.engine = engine
            break
        except Exception:
            continue
    world = bpy.data.worlds.new("Cielo")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = tuple((v / 255.0) ** 2.2 for v in (160, 228, 222)) + (1.0,)
    bg.inputs["Strength"].default_value = 1.0
    root = bpy.data.collections.new("Sabaody_ArrecifeLunar")
    scene.collection.children.link(root)
    return root


def build_environment(w):
    """Océano, luz y cámara de presentación (no se exportan)."""
    scene = bpy.context.scene
    env = bpy.data.collections.new("Sabaody_ENTORNO")
    scene.collection.children.link(env)
    b = B(w, "Entorno")
    v, f = m_cyl(1500, 1500, 4, 96)
    w.emit("Entorno", (P["sea"], 0.2, 0.05, False), [(x, y, z + SEA_Z - 2) for x, y, z in v], f)
    sun = bpy.data.objects.new("Sol", bpy.data.lights.new("Sol", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(48), math.radians(-12), math.radians(35))
    env.objects.link(sun)
    cam = bpy.data.objects.new("Camara", bpy.data.cameras.new("Camara"))
    cam.data.clip_end = 8000
    cam.location = (620, -820, 640)
    target = (0, 0, 10)
    d = [target[i] - cam.location[i] for i in range(3)]
    from mathutils import Vector
    cam.rotation_euler = Vector(d).to_track_quat("-Z", "Y").to_euler()
    env.objects.link(cam)
    scene.camera = cam
    return env


# ======================================================================
# PIEZAS PEQUEÑAS
# ======================================================================
def bubble(b, x, y, z, r, rng, glow=0.55):
    """Burbuja de jabón: película fina casi transparente, borde iridiscente y dos reflejos de luz."""
    tint = rng.choice(P["pearls"])
    b.ball(r, (x, y, z), tint, scale=(1, 1, 0.97), rings=7, segs=10, glow=0.1 + 0.25 * glow, rough=0.02, bubble=True)
    b.ball(r * 0.16, (x - r * 0.42, y - r * 0.18, z + r * 0.52), (255, 255, 255), rings=3, segs=5, glow=2.5, rough=0.0)
    if r > 2.5:
        b.ball(r * 0.07, (x - r * 0.2, y - r * 0.5, z + r * 0.25), (255, 255, 255), rings=3, segs=4, glow=2.0, rough=0.0)


def lamp(b, x, y, z=None, h=8.0):
    z = b.w.gz(x, y) if z is None else z
    b.cyl(0.32, h, (x, y, z + h / 2), P["iron"], n=6)
    b.cyl(0.8, 0.8, (x, y, z + 0.4), P["iron"], n=6)
    b.ball(1.0, (x, y, z + h + 0.6), P["pearl"], glow=3.5, rings=4, segs=8)
    b.cone(1.35, 0.9, (x, y, z + h + 1.7), P["marine"], n=6)


def crate(b, x, y, z, s, yaw=0.0):
    b.box((s, s, s), (x, y, z + s / 2), P["wood"], rot=(0, 0, yaw))
    b.box((s * 1.04, s * 0.12, s * 1.04), (x, y, z + s / 2), P["wood_dark"], rot=(0, 0, yaw))


def barrel(b, x, y, z):
    b.cyl(1.2, 2.5, (x, y, z + 1.25), P["wood_dark"], n=10, r1=1.05)
    b.cyl(1.25, 0.2, (x, y, z + 0.6), P["iron"], n=10)
    b.cyl(1.25, 0.2, (x, y, z + 1.9), P["iron"], n=10)


def bench(b, x, y, yaw):
    z = b.w.gz(x, y)
    b.push((x, y, z), yaw)
    b.box((4.2, 1.2, 0.35), (0, 0, 1.2), P["wood_light"])
    b.box((4.2, 0.3, 1.0), (0, 0.55, 1.9), P["wood_light"])
    for sx in (-1.8, 1.8):
        b.box((0.35, 1.0, 1.2), (sx, 0, 0.6), P["iron"])
    b.pop()


def bush(b, x, y, rng, s=1.0):
    z = b.w.gz(x, y)
    for k in range(rng.randint(2, 3)):
        b.ball(rng.uniform(1.5, 2.4) * s, (x + rng.uniform(-1.6, 1.6) * s, y + rng.uniform(-1.6, 1.6) * s, z + 0.9 * s),
               rng.choice(P["leaf"]), scale=(1, 1, 0.75), rings=4, segs=7, noise=0.1, seed=rng.randint(0, 999))


def flowers(b, x, y, rng):
    z = b.w.gz(x, y)
    col = rng.choice(P["coral"])
    for k in range(5):
        b.ball(0.45, (x + rng.uniform(-2, 2), y + rng.uniform(-2, 2), z + 0.55), col, rings=3, segs=5, glow=0.7)


def rock(b, x, y, r, rng, color=None):
    z = b.w.gz(x, y)
    b.ball(r, (x, y, z + r * 0.25), color or rng.choice([P["rock"], P["rock_dark"], P["rock_warm"]]),
           scale=(1, rng.uniform(0.8, 1.2), 0.65), rings=4, segs=7, noise=0.22, seed=rng.randint(0, 999), rough=0.95)


def palm(b, x, y, rng, h=None):
    z = b.w.gz(x, y)
    h = h or rng.uniform(11, 17)
    lean = rng.uniform(-0.18, 0.18) * h
    ang = rng.uniform(0, 6.28)
    pts = [(math.cos(ang) * lean * (k / 5) ** 2, math.sin(ang) * lean * (k / 5) ** 2, z + h * k / 5) for k in range(6)]
    pts = [(x + p[0], y + p[1], p[2]) for p in pts]
    b.tube(pts, [0.75, 0.7, 0.62, 0.55, 0.5, 0.45], P["trunk"], sides=6)
    top = pts[-1]
    for k in range(7):
        a = k * 2 * math.pi / 7 + rng.uniform(-0.2, 0.2)
        b.box((6.2, 1.5, 0.18), (top[0] + math.cos(a) * 2.9, top[1] + math.sin(a) * 2.9, top[2] - 0.5),
              rng.choice(P["leaf"]), rot=(0, 0.45, a))
    b.ball(0.7, (top[0], top[1], top[2] - 0.2), P["trunk_dark"], rings=3, segs=5)


def coral(b, x, y, z, rng, scale=1.0):
    col = rng.choice(P["coral"])
    for k in range(rng.randint(3, 5)):
        a = rng.uniform(0, 6.28)
        h = rng.uniform(2.5, 6.0) * scale
        ox, oy = math.cos(a) * 1.2 * scale, math.sin(a) * 1.2 * scale
        b.cone(0.8 * scale, h, (x + ox, y + oy, z + h / 2), col, rot=(rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 0),
               n=6, rough=0.5)
        b.ball(0.7 * scale, (x + ox, y + oy, z + h), col, rings=3, segs=5, glow=0.4)


# ======================================================================
# MANGLARES
# ======================================================================
SEG = {"0": "abcdef", "1": "bc", "2": "abdeg", "3": "abcdg", "4": "bcfg", "5": "acdfg", "6": "acdefg",
       "7": "abc", "8": "abcdefg", "9": "abcdfg"}


# Trazos de cada dígito en una rejilla 0..1 (ancho) x 0..2 (alto). Se dibujan como tubos redondeados.
DIGIT_STROKES = {
    "0": [[(0, 0), (1, 0), (1, 2), (0, 2), (0, 0)]],
    "1": [[(0.5, 0), (0.5, 2)], [(0.2, 1.6), (0.5, 2)]],
    "2": [[(0, 1.75), (0.45, 2), (0.95, 1.7), (0.85, 1.1), (0, 0), (1, 0)]],
    "3": [[(0, 1.8), (0.5, 2), (1, 1.6), (0.55, 1.1), (1, 0.5), (0.5, 0), (0, 0.25)]],
    "4": [[(0.75, 0), (0.75, 2), (0, 0.6), (1, 0.6)]],
    "5": [[(1, 2), (0.05, 2), (0, 1.1), (0.6, 1.25), (1, 0.7), (0.55, 0), (0, 0.2)]],
    "6": [[(0.9, 2), (0.25, 1.4), (0, 0.5), (0.5, 0), (1, 0.45), (0.85, 1.0), (0, 1.0)]],
    "7": [[(0, 2), (1, 2), (0.35, 0)]],
    "8": [[(0.5, 1), (0.05, 1.5), (0.5, 2), (0.95, 1.5), (0.5, 1), (0, 0.5), (0.5, 0), (1, 0.5), (0.5, 1)]],
    "9": [[(1, 1.1), (0.5, 1.2), (0, 1.6), (0.3, 2), (1, 1.75), (0.95, 0.5), (0.5, 0), (0, 0.25)]],
}


def number_plate(b, text, loc, ang, s):
    """Cartel legible: tablilla crema con marco de madera oscura y números marrón oscuro muy grandes."""
    s = s * 1.35
    b.push(loc, ang - math.pi / 2)
    dw, dh = 0.6 * s, 1.6 * s
    pitch = 0.9 * s
    W = len(text) * pitch + 1.2 * s
    H = dh + 1.2 * s
    b.box((W + 0.9 * s, 0.3 * s, H + 0.9 * s), (0, 0, 0), P["wood_dark"], rough=0.9)
    b.box((W, 0.36 * s, H), (0, 0.02 * s, 0), (246, 232, 192), rough=0.6)
    for sx in (-1, 1):
        for sz in (-1, 1):
            b.ball(0.13 * s, (sx * (W / 2 - 0.35 * s), 0.25 * s, sz * (H / 2 - 0.35 * s)), P["iron"], rings=3, segs=5)
    for sx in (-1, 1):
        b.tube([(sx * W * 0.3, 0.0, H / 2 + 0.45 * s), (sx * W * 0.3, 0.0, H / 2 + 3.0 * s)], 0.06 * s, P["sand"], sides=3, caps=False)
    rad = 0.12 * s
    ink = (74, 40, 18)
    for i, ch in enumerate(text):
        ox = -((len(text) - 1) * pitch / 2) + i * pitch
        for stroke in DIGIT_STROKES.get(ch, []):
            pts = [(-(ox + (u - 0.5) * dw), 0.22 * s, (v - 1) * dh / 2) for u, v in stroke]
            b.tube(pts, [rad] * len(pts), ink, sides=5, rough=0.6, caps=True)
    b.pop()


def mound(b, R, mh, rng):
    """Montículo de musgo con 'falda' de raíces en franjas (como en el anime)."""
    b.ball(R, (0, 0, 0.0), P["moss"], scale=(1, 1, mh / R), hemi=True, rings=6, segs=16, rough=0.95)
    n = 22
    for k in range(n):
        a = k * 2 * math.pi / n
        b.box((R * 0.27, 2.0, mh * 1.5), (math.cos(a) * R * 0.97, math.sin(a) * R * 0.97, mh * 0.3),
              P["moss2"] if k % 2 else P["trunk_dark"], rot=(0, 0, a + math.pi / 2))


def mound_h(d, R, mh):
    return mh * math.sqrt(max(0.0, 1.0 - (d / R) ** 2)) if d < R else 0.0


def moss_root(b, pts, radii, split=6):
    b.tube(pts[:split], radii[:split], P["moss2"], sides=6)
    b.tube(pts[split - 1:], radii[split - 1:], P["trunk_dark"], sides=6)


def mangrove(w, b, x, y, h, seed, hut=True, z0=None):
    """Manglar de Sabaody: tronco azul pálido muy alto y fino, raíces con musgo, copa alta y burbujas."""
    rng = random.Random(seed)
    z0 = w.gz(x, y) if z0 is None else z0
    w.groves.append((x, y, h))
    no = getattr(w, "nextno", 2)
    w.nextno = no + 1
    yaw = rng.uniform(0, 6.28)
    b.push((x, y, z0 - 0.6), yaw)
    R, mh = h * 0.2, h * 0.2 * 0.2
    mound(b, R, mh, rng)
    tr = max(3.0, h * 0.03)
    bend = rng.uniform(-0.05, 0.05) * h
    N, top = 9, h * 0.86
    trunk = [(bend * (t / N) ** 2, bend * 0.4 * (t / N), mh * 0.5 + top * t / N) for t in range(N + 1)]
    b.tube(trunk, [tr * (1.25 - 0.55 * t / N) for t in range(N + 1)], P["trunk"], sides=10)
    nroots = rng.randint(10, 14)
    for k in range(nroots):
        a = k * 2 * math.pi / nroots + rng.uniform(-0.25, 0.25)
        hs = rng.uniform(0.16, 0.30) * h
        dist = rng.uniform(0.15, 0.23) * h
        ca, sa = math.cos(a), math.sin(a)
        wx, wy, _ = b.world(ca * dist, sa * dist, 0)
        end_z = (w.gz(wx, wy) - (z0 - 0.6)) + mound_h(dist, R, mh) - 0.6
        p0 = (ca * tr * 0.75, sa * tr * 0.75, hs)
        p1 = (ca * dist * 0.7, sa * dist * 0.7, hs * 1.35)
        p2 = (ca * dist, sa * dist, end_z)
        pts = [tuple((1 - t) ** 2 * p0[j] + 2 * (1 - t) * t * p1[j] + t * t * p2[j] for j in range(3))
               for t in [i / 9 for i in range(10)]]
        rr = max(1.5, h * 0.022)
        moss_root(b, pts, [rr * (1.0 - 0.35 * i / 9) for i in range(10)])
    # copa: racimos de hojas irregulares con sombra por debajo, ramas y lianas colgantes
    zc = top * 0.97
    for k in range(rng.randint(7, 10)):
        a = rng.uniform(0, 6.28)
        cr = h * rng.uniform(0.04, 0.24)
        cx_, cy_ = math.cos(a) * cr + bend, math.sin(a) * cr
        Rb = h * rng.uniform(0.14, 0.26)
        zb = zc + rng.uniform(-0.04, 0.1) * h
        leaf = rng.choice(P["leaf"])
        b.ball(Rb, (cx_, cy_, zb), leaf, scale=(1, 1, 0.5), rings=7, segs=12, noise=0.26,
               seed=rng.randint(0, 999), rough=0.85)
        b.ball(Rb * 0.8, (cx_, cy_, zb - Rb * 0.25), shade(leaf, 0.7), scale=(1, 1, 0.35), rings=5, segs=10,
               noise=0.2, seed=rng.randint(0, 999), rough=0.9)
        b.tube([(bend * 0.9, bend * 0.36, top * 0.72), ((bend + cx_) / 2, cy_ / 2, top * 0.88), (cx_, cy_, zb - Rb * 0.1)],
               [tr * 0.5, tr * 0.38, tr * 0.28], P["trunk"], sides=6)
    for k in range(rng.randint(10, 16)):
        a = rng.uniform(0, 6.28)
        d = h * rng.uniform(0.1, 0.3)
        zt = top * rng.uniform(0.75, 0.95)
        L = h * rng.uniform(0.06, 0.14)
        px, py = math.cos(a) * d + bend, math.sin(a) * d
        b.tube([(px, py, zt), (px * 1.01, py * 1.01, zt - L * 0.5), (px * 1.02, py * 1.02, zt - L)],
               [0.2, 0.15, 0.1], shade(rng.choice(P["leaf"]), 0.8), sides=3, caps=False)
    # número del grove
    nz = h * 0.34
    u = nz / top
    rad = tr * (1.25 - 0.55 * u) + 0.3
    na = rng.uniform(0, 6.28)
    number_plate(b, str(no), (bend * u * u + math.cos(na) * rad, bend * 0.4 * u + math.sin(na) * rad, nz), na, max(2.2, h * 0.04))
    if False and hut:
        hp = h * 0.13
        pr = tr + 8.0
        b.cyl(pr, 1.0, (bend * 0.02, 0, hp), P["wood"], n=14)
        b.torus(pr - 0.2, 0.28, (0, 0, hp + 1.5), P["wood_dark"], ns=16, nm=4)
        for k in range(8):
            a = k * math.pi / 4
            b.box((0.35, 0.35, 1.7), (math.cos(a) * (pr - 0.2), math.sin(a) * (pr - 0.2), hp + 1.3), P["wood_dark"])
        b.box((6.5, 6.0, 4.2), (pr * 0.45, 0, hp + 3.1), rng.choice(P["walls"]))
        b.gable(6.5, 6.0, 2.6, (pr * 0.45, 0, hp + 5.2), rng.choice(P["roofs"]), over=0.8, rot=(0, 0, math.pi / 2))
        steps = max(8, int(hp / 1.7))
        for k in range(steps):
            a = 0.4 + k * 0.42
            rr = tr + 3.4
            b.box((4.0, 1.5, 0.45), (math.cos(a) * rr, math.sin(a) * rr, mh + 0.6 + k * (hp - mh - 0.6) / steps),
                  P["wood_light"], rot=(0, 0, a + math.pi / 2))
    for k in range(rng.randint(4, 7)):
        a = rng.uniform(0, 6.28)
        d = rng.uniform(0.05, 0.4) * h
        bubble(b, math.cos(a) * d, math.sin(a) * d, rng.uniform(0.05, 1.0) * h, rng.uniform(1.0, 0.04 * h + 1.5), rng)
    b.pop()


def giant_mangrove(w, b, x, y):
    """El Gran Manglar (Grove 1): centro del mapa."""
    rng = random.Random(SEED + 99)
    z0 = w.gz(x, y)
    H = 290.0
    b.push((x, y, z0 - 0.5), 0.0)
    trunk = [(8 * math.sin(t * 0.6) * (t / 9), 6 * (t / 9) ** 2, H * 0.84 * t / 9) for t in range(10)]
    b.tube(trunk, [24 - 12 * t / 9 for t in range(10)], P["trunk"], sides=16)
    for k in range(16):
        a = k * 2 * math.pi / 16 + rng.uniform(-0.1, 0.1)
        hs = rng.uniform(40, 95)
        dist = rng.uniform(62, 98)
        ca, sa = math.cos(a), math.sin(a)
        wx, wy, _ = b.world(ca * dist, sa * dist, 0)
        end_z = w.gz(wx, wy) - (z0 - 0.5) - 0.5
        p0, p1, p2 = (ca * 18, sa * 18, hs), (ca * dist * 0.75, sa * dist * 0.75, hs * 1.3), (ca * dist, sa * dist, end_z)
        pts = [tuple((1 - t) ** 2 * p0[j] + 2 * (1 - t) * t * p1[j] + t * t * p2[j] for j in range(3))
               for t in [i / 11 for i in range(12)]]
        moss_root(b, pts, [9.0 - 4.2 * i / 11 for i in range(12)], split=7)
    for k in range(13):
        a = k * 2 * math.pi / 13 + rng.uniform(-0.3, 0.3)
        cr = rng.uniform(40, 80)
        zb = rng.uniform(235, 285)
        cx_, cy_ = math.cos(a) * cr + 8, math.sin(a) * cr
        Rb = rng.uniform(62, 96)
        b.ball(Rb, (cx_, cy_, zb), P["leaf"][k % 4], scale=(1, 1, 0.45), rings=6, segs=11, noise=0.14, seed=k * 7, rough=0.8)
        b.tube([(8, 4, H * 0.7), (cx_ * 0.5, cy_ * 0.5, H * 0.84), (cx_, cy_, zb - 8)], [7, 5, 3.5], P["trunk"], sides=7)
    b.ball(80, (8, 0, 300), P["leaf"][2], scale=(1, 1, 0.4), rings=6, segs=11, noise=0.1, seed=3)
    for k in range(34):
        a = rng.uniform(0, 6.28)
        d = rng.uniform(30, 90)
        topv = rng.uniform(210, 260)
        pts = [(math.cos(a) * d + 1.2 * math.sin(i), math.sin(a) * d, topv - i * (topv - 120) / 6) for i in range(7)]
        b.tube(pts, 0.7, P["leaf"][3], sides=4, caps=False)
    zp = 96.0
    steps = 92
    for k in range(steps):
        a = k * 0.205
        rr = 31.0
        b.box((9.0, 2.8, 0.8), (math.cos(a) * rr, math.sin(a) * rr, 4 + k * (zp - 4) / steps), P["wood_light"],
              rot=(0, 0, a + math.pi / 2))
        if k % 3 == 0:
            b.box((0.4, 0.4, 3.4), (math.cos(a) * (rr + 4.3), math.sin(a) * (rr + 4.3), 6 + k * (zp - 4) / steps), P["wood_dark"])
    b.sector(30, 44, 1.2, 0, 2 * math.pi, (0, 0, zp), P["wood"], n=36)
    b.torus(43.6, 0.4, (0, 0, zp + 2.6), P["wood_dark"], ns=36, nm=4)
    for k in range(20):
        a = k * 2 * math.pi / 20
        b.box((0.5, 0.5, 2.6), (math.cos(a) * 43.6, math.sin(a) * 43.6, zp + 1.9), P["wood_dark"])
    for k in range(4):
        a = k * math.pi / 2 + 0.3
        px, py = math.cos(a) * 38, math.sin(a) * 38
        b.cyl(4.8, 0.8, (px, py, zp + 1.0), P["paving"], n=12)
        b.cyl(0.4, 6, (px, py, zp + 4), P["white"], n=6)
        b.cone(5.6, 2.6, (px, py, zp + 8.2), P["roofs"][k % 5], n=10)
    number_plate(b, "1", (math.cos(1.57) * 25.5, math.sin(1.57) * 25.5, 160), 1.57, 26.0)
    number_plate(b, "1", (math.cos(-1.57) * 25.5, math.sin(-1.57) * 25.5, 160), -1.57, 26.0)
    for k in range(22):
        a = rng.uniform(0, 6.28)
        d = rng.uniform(34, 96)
        bubble(b, math.cos(a) * d, math.sin(a) * d, rng.uniform(20, 240), rng.uniform(3, 13), rng, glow=0.7)
    b.pop()


def build_domo(w):
    """Cúpula de burbujas blancas y translúcidas: se ve el cielo y la luz, pero no se puede atravesar.
    En Studio: selecciona la carpeta DomoBurbujas, CanCollide apagado (ver luz sin bloquear la vista)."""
    b = B(w, "DomoBurbujas")
    rng = random.Random(SEED + 161)
    rings_spec = [(0, 1, 70), (80, 6, 62), (160, 10, 58), (240, 14, 56), (320, 18, 55), (400, 22, 54), (480, 26, 52)]
    for d0, n, r in rings_spec:
        for k in range(n):
            a = 2 * math.pi * k / n + (rng.uniform(-0.12, 0.12) if d0 else 0.0)
            d = d0 + rng.uniform(-8, 8) if d0 else 0.0
            cx, cy = math.cos(a) * d, math.sin(a) * d
            z = 330.0 - 0.2 * d + rng.uniform(-6, 6)
            rr = r * rng.uniform(0.9, 1.1)
            b.ball(rr, (cx, cy, z), ("glass", (235, 245, 255)), scale=(1, 1, 0.85), rings=8, segs=14,
                   glow=0.0, rough=0.02)


# ======================================================================
# EDIFICIOS
# ======================================================================
def house(w, b, x, y, yaw, wd, dp, floors, rng, stilts=False):
    z0 = w.gz(x, y)
    fh = 5.0
    H = floors * fh
    wall = rng.choice(P["walls"])
    roof = rng.choice(P["roofs"])
    b.push((x, y, z0), yaw)
    lift = 0.0
    if stilts:
        lift = 3.0
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.cyl(0.55, lift + 2.0, (sx * (wd / 2 - 1), sy * (dp / 2 - 1), lift / 2 - 0.5), P["wood_dark"], n=6)
    b.box((wd + 0.8, dp + 0.8, 1.0), (0, 0, lift + 0.2), P["paving_dark"])
    b.box((wd, dp, H), (0, 0, lift + 0.7 + H / 2), wall)
    b.gable(wd, dp, 3.6 + floors * 0.5, (0, 0, lift + 0.7 + H), roof, over=0.9, rot=(0, 0, math.pi / 2) if wd < dp else (0, 0, 0))
    b.box((2.4, 0.4, 3.6), (rng.uniform(-wd * 0.2, wd * 0.2), -dp / 2 - 0.15, lift + 2.4), P["wood_dark"])
    nwin = max(2, int(wd // 5))
    for f in range(floors):
        for k in range(nwin):
            wx = -wd / 2 + (k + 0.5) * wd / nwin
            zz = lift + 0.7 + f * fh + 3.0
            if f == 0 and abs(wx) < 2.0:
                continue
            b.box((1.8, 0.35, 2.0), (wx, -dp / 2 - 0.1, zz), P["window"], glow=1.4)
            b.box((2.2, 0.25, 0.3), (wx, -dp / 2 - 0.15, zz - 1.15), P["white"])
            b.box((1.8, 0.35, 2.0), (wx, dp / 2 + 0.1, zz), P["window"], glow=1.0)
    if floors > 1:
        b.box((wd * 0.5, 1.6, 0.35), (0, -dp / 2 - 0.9, lift + 0.7 + fh), P["wood"])
        for sx in (-1, 1):
            b.box((0.25, 0.25, 1.1), (sx * wd * 0.24, -dp / 2 - 1.6, lift + 1.4 + fh), P["wood_dark"])
    if rng.random() < 0.55:
        b.box((1.4, 1.4, 3.2), (wd * 0.28, dp * 0.18, lift + 0.7 + H + 3.2), P["rock_dark"])
    b.pop()


def stall(w, b, x, y, yaw, rng):
    z0 = w.gz(x, y)
    b.push((x, y, z0), yaw)
    b.box((6, 2.2, 2.2), (0, 0, 1.1), P["wood"])
    b.box((6.4, 2.6, 0.3), (0, 0, 2.3), P["wood_dark"])
    for sx in (-2.8, 2.8):
        b.box((0.35, 0.35, 5.2), (sx, -0.9, 2.6), P["wood_dark"])
    for k in range(6):
        b.box((1.0, 3.4, 0.22), (-2.5 + k, -0.3, 5.5), P["canvas"][k % 2], rot=(math.radians(-14), 0, 0))
    col = rng.choice(P["coral"])
    for k in range(3):
        b.ball(0.55, (-1.6 + k * 1.6, 0.1, 2.9), col, rings=4, segs=6, glow=0.5)
    b.pop()


def gate(w, b, x, y, yaw, width, height, color):
    z0 = w.gz(x, y)
    b.push((x, y, z0), yaw)
    for sx in (-1, 1):
        b.box((2.2, 2.2, height), (sx * width / 2, 0, height / 2), P["white"])
        b.ball(1.8, (sx * width / 2, 0, height + 1.5), P["gold"], glow=1.2, rings=4, segs=7)
    b.box((width + 3, 2.4, 3.2), (0, 0, height - 0.4), color)
    b.box((width * 0.5, 0.5, 1.6), (0, -1.3, height - 0.4), P["gold"], glow=1.0)
    for k in range(7):
        b.ball(1.5, (-width / 2 + 2 + k * (width - 4) / 6, 0, height + 3.2 + (k % 2)), P["coral"][k % 5], rings=4, segs=7, glow=0.5)
    b.pop()


def npc(w, b, name, x, y, outfit, role, zone="Marcadores", **props):
    z = w.gz(x, y)
    b.cyl(0.9, 3.2, (x, y, z + 1.9), outfit, n=8, r1=0.7)
    b.ball(0.85, (x, y, z + 4.2), (255, 220, 185), rings=4, segs=8)
    b.cone(1.0, 0.9, (x, y, z + 5.0), P["gold"], n=8)
    b.zone_marker(name, x, y, P["glow_cyan"], r=2.8)
    w.empty("NPC_" + name, x, y, z + 0.3, zone=zone, size=2.0, kind="npc", rol=role, **props)


# ======================================================================
# CAMINOS CON PUENTES AUTOMÁTICOS
# ======================================================================
ROADS = [
    ("Paseo", [(-326, 0), (-290, 0), (-240, 0), (-186, 0), (-130, 0), (-96, 0)], 14.0),
    ("Este", [(96, 0), (170, 0), (236, 0), (276, 0)], 14.0),
    ("Norte", [(0, 96), (6, 172), (60, 204), (100, 206)], 13.0),
    ("Sur", [(0, -96), (4, -176), (14, -246), (30, -262)], 13.0),
    ("Subastas", [(66, -66), (112, -118), (150, -170), (176, -176)], 11.5),
    ("ArboledaN", [(-186, 12), (-184, 90), (-174, 150)], 10.5),
    ("ArboledaS", [(-186, -12), (-184, -90), (-174, -150)], 10.5),
    ("Flecha", [(318, 34), (312, 100), (290, 150), (240, 196), (200, 206)], 10.5),
    ("Coliseo-Subastas", [(300, -34), (284, -130), (240, -176), (212, -190)], 10.5),
    ("MarinaPuerto", [(-100, -300), (-30, -300), (-4, -290)], 10.5),
]


def build_roads(w):
    b = B(w, "Caminos")
    rng = random.Random(SEED + 5)
    bridges = []
    for name, pts, width in ROADS:
        line = catmull([(p[0], p[1]) for p in pts], 12)
        # muestreo cada ~3 studs
        samples = []
        for i in range(len(line) - 1):
            ax, ay = line[i]
            bx, by = line[i + 1]
            L = math.hypot(bx - ax, by - ay)
            n = max(1, int(L / 3.0))
            for k in range(n):
                samples.append((ax + (bx - ax) * k / n, ay + (by - ay) * k / n))
        samples.append(line[-1])
        wet = [water_s(x, y) < 13.0 for x, y in samples]
        i = 0
        run = []
        while i < len(samples):
            if not wet[i]:
                run.append(samples[i])
                i += 1
                continue
            if len(run) > 1:
                _draw_road(w, b, run, width)
            j = i
            while j < len(samples) and wet[j]:
                j += 1
            a_pt = samples[max(0, i - 1)]
            b_pt = samples[min(len(samples) - 1, j)]
            _draw_bridge(w, b, a_pt, b_pt, width + 14.0, rng)
            bridges.append((name, a_pt, b_pt))
            run = [b_pt]
            i = j + 1
        if len(run) > 1:
            _draw_road(w, b, run, width)
        d_acc = 0.0
        last = samples[0]
        for si, p in enumerate(samples):
            w.occ.add(p[0], p[1], width / 2 + 4)
            d_acc += math.hypot(p[0] - last[0], p[1] - last[1])
            last = p
            if d_acc > 110 and not (water_s(p[0], p[1]) < 14):
                d_acc = 0.0
                for side in (-1, 1):
                    q = samples[min(len(samples) - 1, si + 1)]
                    L = math.hypot(q[0] - p[0], q[1] - p[1]) or 1.0
                    dx, dy = -(q[1] - p[1]) / L, (q[0] - p[0]) / L
                    lamp(b, p[0] + side * (width / 2 + 1.6) * dx, p[1] + side * (width / 2 + 1.6) * dy)
    return bridges


def _draw_road(w, b, pts, width):
    top = [(x, y, w.gz(x, y) + 0.22) for x, y in pts]
    b.ribbon(top, width, P["paving"], thick=0.5, rough=0.95)
    b.ribbon([(x, y, z + 0.04) for x, y, z in top], width * 0.55, P["paving2"], thick=0.2, rough=0.95)


def _draw_bridge(w, b, a, c, width, rng):
    za = w.gz(*a) + 0.6
    zc = w.gz(*c) + 0.6
    L = math.hypot(c[0] - a[0], c[1] - a[1])
    n = max(6, int(L / 3))
    ux, uy = (c[0] - a[0]) / L, (c[1] - a[1]) / L
    deck = []
    for k in range(n + 1):
        t = k / n
        x, y = a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t
        z = lerp(za, zc, smooth(t)) + 9.0 * math.sin(math.pi * t) ** 0.8
        deck.append((x, y, z))
    b.ribbon(deck, width, P["wood_light"], thick=1.4, rough=0.9)
    b.ribbon([(x, y, z + 0.05) for x, y, z in deck], width * 0.5, P["wood"], thick=0.2)
    nx, ny = -uy, ux
    for side in (-1, 1):
        rail = [(x + nx * side * (width / 2 - 0.3), y + ny * side * (width / 2 - 0.3), z + 1.9) for x, y, z in deck]
        b.tube(rail, 0.45, P["white"], sides=6, caps=True)
        for k in range(0, n + 1, 2):
            x, y, z = deck[k]
            b.box((0.4, 0.4, 2.0), (x + nx * side * (width / 2 - 0.3), y + ny * side * (width / 2 - 0.3), z + 0.9),
                  P["wood_dark"])
    for end in ():
        for side in (-1, 1):
            lamp(b, end[0] + nx * side * (width / 2 + 0.2), end[1] + ny * side * (width / 2 + 0.2), end[2] - 0.3, h=6.5)
    mid = deck[n // 2]
    for t in (0.3, 0.7):
        k = int(n * t)
        x, y, z = deck[k]
        zg = max(SEA_Z, WATER_Z - 8)
        for side in (-1, 1):
            b.cyl(0.9, z - zg, (x + nx * side * (width / 2 - 1.2), y + ny * side * (width / 2 - 1.2), (z + zg) / 2),
                  P["rock"], n=6)
    w.occ.add(mid[0], mid[1], 20)


# ======================================================================
# BARCOS Y MUELLES
# ======================================================================
def ship(w, b, x, y, z, yaw, length, rng):
    """Barco con casco de secciones, mástiles, velas y 'burbuja' de recubrimiento."""
    beam = length * 0.28
    D, Hh = length * 0.1, length * 0.085
    n = 10
    secs = []
    for i in range(n):
        t = i / (n - 1)
        hb = beam / 2 * math.sin(math.pi * (0.05 + 0.9 * t)) ** 0.55
        top = Hh * (0.9 + 0.5 * t ** 3)
        keel = -D * (1.0 - 0.45 * t ** 2.5)
        x_ = -length / 2 + t * length
        secs.append([(x_, -hb, top), (x_, -hb * 0.92, 0.0), (x_, -hb * 0.55, keel * 0.7), (x_, 0.0, keel),
                     (x_, hb * 0.55, keel * 0.7), (x_, hb * 0.92, 0.0), (x_, hb, top)])
    v, f = [], []
    k = len(secs[0])
    for s in secs:
        v += s
    for i in range(n - 1):
        for j in range(k - 1):
            f.append((i * k + j, (i + 1) * k + j, (i + 1) * k + j + 1, i * k + j + 1))
        f.append((i * k, i * k + k - 1, (i + 1) * k + k - 1, (i + 1) * k))      # cubierta
    f.append(tuple(range(k)))
    f.append(tuple(reversed(range((n - 1) * k, n * k))))
    b.push((x, y, z), yaw)
    b.solid(v, f, rng.choice([P["wood"], P["wood_dark"], P["marine"]]))
    b.box((length * 0.8, beam * 0.7, 0.2), (0, 0, Hh * 0.95), P["wood_light"])
    b.box((length * 0.22, beam * 0.62, Hh * 1.2), (-length * 0.3, 0, Hh * 1.5), P["walls"][1])
    b.gable(length * 0.22, beam * 0.62, 1.8, (-length * 0.3, 0, Hh * 2.1), P["roofs"][0], over=0.5, rot=(0, 0, math.pi / 2))
    for k_, mx in enumerate((-length * 0.1, length * 0.18)):
        mh = length * (0.55 if k_ == 0 else 0.45)
        b.cyl(0.55, mh, (mx, 0, Hh + mh / 2), P["wood_dark"], n=6)
        b.box((0.3, beam * 1.1, mh * 0.5), (mx + 0.2, 0, Hh + mh * 0.62), P["sail"], rot=(0, 0.08, 0))
        b.box((0.4, beam * 1.2, 0.4), (mx, 0, Hh + mh * 0.9), P["wood_dark"])
    b.ball(1.0, (length * 0.5, 0, Hh * 1.6), P["gold"], rings=4, segs=6, glow=0.5)
    b.torus(length * 0.36, 0.5, (0, 0, Hh * 0.9), P["pearl"], rot=(math.pi / 2, 0, 0), ns=28, nm=5, glow=1.0)
    for k_ in range(5):
        bubble(b, rng.uniform(-length * 0.4, length * 0.4), rng.uniform(-beam, beam), rng.uniform(Hh * 2, Hh * 5),
               rng.uniform(0.9, 2.2), rng)
    _ship_detail(b, secs, n, length, beam, Hh, rng)
    b.pop()


def pier(w, b, x0, x1, y, width=9.0, z=-14.6):
    L = abs(x1 - x0)
    cx = (x0 + x1) / 2
    b.box((L, width, 1.0), (cx, y, z), P["wood_light"])
    for k in range(int(L // 6) + 1):
        px = min(x0, x1) + k * 6
        for sy in (-1, 1):
            b.cyl(0.7, z - SEA_Z + 2.0, (px, y + sy * (width / 2 - 0.6), (z + SEA_Z) / 2 - 0.4), P["wood_dark"], n=6)
        if k % 2 == 0:
            for sy in (-1, 1):
                b.cyl(0.55, 1.4, (px, y + sy * (width / 2 - 0.4), z + 1.2), P["iron"], n=6)
    w.occ.add(cx, y, L / 2 + 4)


def build_puerto(w):
    b = B(w, "Puerto")
    rng = random.Random(SEED + 11)
    # plaza con rosa de los vientos
    cx, cy, zq = -318.0, 0.0, -14.0
    b.cyl(34, 0.5, (cx, cy, zq + 0.1), P["paving"], n=48)
    for r_, col in ((30, P["paving2"]), (22, P["paving3"]), (12, P["paving"])):
        b.torus(r_, 0.5, (cx, cy, zq + 0.45), col, ns=48, nm=4)
    for k in range(8):
        a = k * math.pi / 4
        b.box((26 if k % 2 == 0 else 15, 1.2, 0.25), (cx + math.cos(a) * 13, cy + math.sin(a) * 13, zq + 0.5),
              P["marine"] if k % 2 == 0 else P["gold"], rot=(0, 0, a))
    b.ball(2.6, (cx, cy, zq + 3), P["pearl"], glow=1.6)
    b.cyl(1.6, 2.6, (cx, cy, zq + 1.4), P["marine"], n=10)
    w.occ.add(cx, cy, 40)
    # muelles
    for py in (-36.0, 0.0, 36.0):
        pier(w, b, -358, -418, py, 9.0 if py == 0 else 7.0)
    for sx in (-1, 1):
        lamp(b, -408, sx * 5.2, -14.2, h=6.5)
    # barcos
    for (sx, sy, yaw, L) in ((-398, -18, 0.0, 34), (-402, 18, 0.0, 30), (-396, -54, 0.1, 38), (-394, 54, -0.1, 36)):
        ship(w, b, sx, sy, SEA_Z + 3.0, yaw + math.pi, L, rng)
    # almacenes y casetas en el muelle
    for k, (hx, hy, yaw) in enumerate(((-304, -46, 0.0), (-304, 46, math.pi), (-340, -60, 0.4), (-340, 60, -0.4))):
        pass
        w.occ.add(hx, hy, 14)
    for k in range(4):
        a = rng.uniform(0, 6.28)
        d = rng.uniform(22, 50)
        x, y = cx + math.cos(a) * d, cy + math.sin(a) * d
        if abs(y) < 8 and x < -330:
            continue
        crate(b, x, y, zq, rng.uniform(2.2, 3.4), rng.uniform(0, 3))
        if rng.random() < 0.5:
            barrel(b, x + 3, y + 1, zq)
    # faro
    fx, fy = -352, -80
    b.cyl(5.5, 34, (fx, fy, zq + 17), P["white"], n=12, r1=3.8)
    for k in range(3):
        b.cyl(4.7 - k * 0.5, 2.2, (fx, fy, zq + 8 + k * 9), P["red"], n=12)
    b.cyl(5.2, 1.0, (fx, fy, zq + 34.5), P["iron"], n=12)
    b.ball(3.2, (fx, fy, zq + 37), P["pearl"], glow=4.0, rings=5, segs=9)
    b.cone(4.6, 3.6, (fx, fy, zq + 41), P["marine"], n=10)
    w.occ.add(fx, fy, 10)
    # cascada de burbujas decorativa y rampa
    for k in range(5):
        bubble(b, cx + rng.uniform(-6, 6), cy + rng.uniform(-6, 6), zq + rng.uniform(6, 16), rng.uniform(1.5, 3.2), rng)


# ======================================================================
# MERCADO
# ======================================================================
def build_mercado(w):
    b = B(w, "Mercado")
    rng = random.Random(SEED + 21)
    cx, cy = -186.0, 0.0
    z = w.gz(cx, cy)
    b.cyl(26, 0.4, (cx, cy, z + 0.2), P["paving"], n=40)
    for r_, col in ((24, P["paving3"]), (17, P["paving2"])):
        b.torus(r_, 0.45, (cx, cy, z + 0.5), col, ns=40, nm=4)
    # fuente de burbujas
    b.cyl(9, 1.4, (cx, cy, z + 0.9), P["quay"], n=24)
    b.cyl(7.8, 0.8, (cx, cy, z + 1.3), P["water"], n=24, glow=0.35)
    b.cyl(1.4, 7, (cx, cy, z + 4.5), P["quay"], n=8)
    for k in range(7):
        a = k * 2 * math.pi / 7
        bubble(b, cx + math.cos(a) * 3.6, cy + math.sin(a) * 3.6, z + 6 + (k % 3) * 2, 1.2 + (k % 2) * 0.6, rng, 0.8)
    b.ball(3.0, (cx, cy, z + 10.5), P["pearl"], glow=1.2)
    w.occ.add(cx, cy, 28)
    # casas a ambos lados del paseo
    for row, off in enumerate((24, 48)):
        for side in (-1, 1):
            x = -268.0
            while x < -118:
                x += rng.uniform(17, 22)
                if abs(x - cx) < 32 and row == 0:
                    continue
                if abs(x - cx) < 26:
                    continue
                y = side * (off + rng.uniform(0, 3))
                if not land_ok(x, y, 8, -3):
                    continue
                if not w.occ.free(x, y, 11):
                    continue
                yaw = (math.pi / 2 if side < 0 else -math.pi / 2) if row == 0 else rng.uniform(-0.2, 0.2) + (
                    math.pi / 2 if side < 0 else -math.pi / 2)
                pass
                w.occ.add(x, y, 12)
    # puestos
    for k in range(4):
        x = cx + rng.choice((-1, 1)) * rng.uniform(32, 74)
        y = rng.choice((-1, 1)) * rng.uniform(10, 16)
        if w.occ.free(x, y, 6):
            stall(w, b, x, y, rng.choice((0.0, math.pi)), rng)
            w.occ.add(x, y, 6)
    for k in range(8):
        bench(b, cx + math.cos(k * 0.785) * 19, cy + math.sin(k * 0.785) * 19, k * 0.785 + math.pi / 2)
    gate(w, b, -272, 0, math.pi / 2, 24, 13, P["marine"])


# ======================================================================
# ARBOLEDAS (grupos de manglares) Y DISTRITO DE LAS RAÍCES
# ======================================================================
GROVE_REGIONS_V4 = [
    (-170, 190, 105, 18), (-170, -190, 105, 18), (-250, 120, 60, 6), (-250, -120, 60, 6),
    (40, 330, 80, 8), (310, 250, 70, 6), (330, -130, 60, 5), (-20, -350, 90, 7), (150, -330, 60, 4),
    (250, -270, 40, 3), (-60, 250, 60, 5), (-60, -250, 60, 4),
]
GROVE_REGIONS = [
    (-230, 260, 150, 14), (-230, -260, 150, 14), (-330, 80, 110, 8), (-330, -80, 110, 8),
    (60, 430, 110, 9), (390, 330, 100, 8), (460, -180, 100, 7), (-30, -460, 120, 8), (240, -440, 80, 5),
    (350, 60, 90, 6), (-440, 0, 70, 3),
]
CLAIMS = [
    (-318, 0, 66), (0, 0, 120), (176, 206, 92), (176, -206, 72), (30, -306, 90), (318, 0, 92), (-186, 0, 34),
    (214, -300, 30),
]


def build_manglares(w):
    b = B(w, "Manglares")
    rng = random.Random(SEED + 31)
    count = 0
    for cx, cy, R, n in GROVE_REGIONS:
        placed, tries = 0, 0
        while placed < n and tries < n * 900:
            tries += 1
            a = rng.uniform(0, 6.28)
            d = R * math.sqrt(rng.random())
            x, y = cx + math.cos(a) * d, cy + math.sin(a) * d
            h = rng.uniform(150, 250)
            r_need = h * 0.26
            if not land_ok(x, y, 26, -1.0) or not w.occ.free(x, y, min(r_need * 0.5, 62) + 14):
                continue
            if any(math.hypot(x - kx, y - ky) < kr for kx, ky, kr in CLAIMS):
                continue
            mangrove(w, b, x, y, h, rng.randint(0, 99999), hut=rng.random() < 0.5)
            w.occ.add(x, y, min(r_need * 0.5, 62) + 14)
            placed += 1
            count += 1
    return count


def build_distrito_raices(w):
    """Casas sobre pilotes entre las arboledas y el bar secreto."""
    b = B(w, "DistritoRaices")
    rng = random.Random(SEED + 41)
    n = 0
    for cx, cy, R in ((-170, 190, 100), (-170, -190, 100)):
        for k in range(60):
            a = rng.uniform(0, 6.28)
            d = R * math.sqrt(rng.random())
            x, y = cx + math.cos(a) * d, cy + math.sin(a) * d
            if not land_ok(x, y, 12, -1) or not w.occ.free(x, y, 13):
                continue
            pass
            w.occ.add(x, y, 13)
            n += 1
            if n > 26:
                break
    # bar escondido bajo las raíces
    bx, by = -214, -236
    z = w.gz(bx, by)
    b.push((bx, by, z), 0.6)
    b.box((12, 9, 6), (0, 0, 3), P["wood_dark"])
    b.gable(12, 9, 3, (0, 0, 6), P["roofs"][3], over=0.8)
    b.box((2.4, 0.4, 3.8), (0, -4.6, 2.1), P["trunk_dark"])
    b.box((1.8, 0.4, 1.0), (0, -4.8, 5.0), P["gold"], glow=1.5)
    for sx in (-1, 1):
        b.box((1.4, 0.3, 1.4), (sx * 3.6, -4.6, 3.4), P["window"], glow=1.8)
    b.pop()
    w.empty("Sala_Secreta_BarEscondido", bx, by, z + 0.3, zone="Marcadores", size=2.0, kind="secreto",
            nombre="Bar escondido")
    w.occ.add(bx, by, 14)


# ======================================================================
# GRAN MANGLAR (centro)
# ======================================================================
def build_gran_manglar(w):
    b = B(w, "GranManglar")
    rng = random.Random(SEED + 51)
    z = w.gz(0, 0)
    giant_mangrove(w, b, 0.0, 0.0)
    # plaza
    for k, (r0, r1, col) in enumerate(((30, 40, P["paving"]), (40, 52, P["paving2"]), (52, 64, P["paving"]),
                                       (64, 76, P["paving3"]), (76, 92, P["paving"]))):
        b.sector(r0, r1, 0.35, 0, 2 * math.pi, (0, 0, z + 0.05), col, n=64)
    for k in range(12):
        a = k * math.pi / 6
        b.box((50, 1.6, 0.3), (math.cos(a) * 58, math.sin(a) * 58, z + 0.5), P["gold"], rot=(0, 0, a))
    for k in range(8):
        a = k * math.pi / 4 + 0.39
        px, py = math.cos(a) * 80, math.sin(a) * 80
        b.cyl(4.0, 1.4, (px, py, z + 0.9), P["quay"], n=16)
        b.cyl(3.2, 0.5, (px, py, z + 1.5), P["water"], n=16, glow=0.3)
        b.cyl(0.7, 5, (px, py, z + 3.5), P["quay"], n=6)
        for j in range(4):
            bubble(b, px + math.cos(j * 1.57) * 1.6, py + math.sin(j * 1.57) * 1.6, z + 5 + j, 1.1, rng, 0.9)
        lamp(b, math.cos(a + 0.2) * 96, math.sin(a + 0.2) * 96, z, h=9)
    for k in range(5):
        a = k * 0.628
        bench(b, math.cos(a) * 100, math.sin(a) * 100, a)
    # macizos de flores
    for k in range(6):
        a = rng.uniform(0, 6.28)
        d = rng.uniform(98, 108)
        flowers(b, math.cos(a) * d, math.sin(a) * d, rng)
    # muralla-baranda del anillo
    for k in range(40):
        a = k * 2 * math.pi / 40
        if abs(ang_diff(a, 0)) < 0.17 or abs(ang_diff(a, math.pi)) < 0.17 or abs(ang_diff(a, math.pi / 2)) < 0.17 \
                or abs(ang_diff(a, -math.pi / 2)) < 0.17:
            continue
        rr = 112
        b.box((0.5, 0.5, 2.0), (math.cos(a) * rr, math.sin(a) * rr, z + 1.0), P["white"], rot=(0, 0, a))
    b.torus(112, 0.35, (0, 0, z + 2.0), P["white"], ns=96, nm=4)
    for k in range(16):
        a = rng.uniform(0, 6.28)
        bubble(b, math.cos(a) * 106, math.sin(a) * 106, z + rng.uniform(4, 22), rng.uniform(1.2, 3.0), rng)
    # arco de bienvenida "Grove 1"
    gate(w, b, -100, 0, math.pi / 2, 20, 12, P["roofs"][2])


# ======================================================================
# PARQUE SABAODY + RETO DE LAS BURBUJAS
# ======================================================================
PARK = (176.0, 206.0)
TOWER = (186.0, 210.0)
RETO_STEPS = 30


def reto_platforms():
    pts = []
    for k in range(RETO_STEPS):
        a = k * math.radians(19)
        r = 31.0
        z = 3.0 + k * 3.2
        rad = 5.0 if k < 10 else (4.0 if k < 20 else 3.3)
        rest = (k % 6 == 5)
        pts.append((TOWER[0] + math.cos(a) * r, TOWER[1] + math.sin(a) * r, z, 8.0 if rest else rad, rest))
    return pts


def ferris_wheel(w, b, x, y, R, yaw):
    z = w.gz(x, y)
    b.push((x, y, z), yaw)
    hub = R + 6
    for sx in (-1, 1):
        b.tube([(0, sx * 3.5, 0.5), (0, sx * 3.5, hub)], 1.0, P["white"], sides=6)
        for sy in (-1, 1):
            b.tube([(sy * R * 0.6, sx * 3.5, 0.4), (0, sx * 3.5, hub)], 0.9, P["white"], sides=6)
    b.cyl(2.4, 8, (0, 0, hub), P["gold"], rot=(math.pi / 2, 0, 0), n=12)
    for sx in (-3.2, 3.2):
        b.torus(R, 0.7, (0, sx, hub), P["marine"], rot=(math.pi / 2, 0, 0), ns=48, nm=5)
        b.torus(R * 0.55, 0.4, (0, sx, hub), P["white"], rot=(math.pi / 2, 0, 0), ns=36, nm=4)
    n = 14
    for k in range(n):
        a = k * 2 * math.pi / n
        px, pz = math.cos(a) * R, math.sin(a) * R
        for sx in (-3.2, 3.2):
            b.tube([(0, sx, hub), (px, sx, hub + pz)], 0.3, P["white"], sides=4, caps=True)
        b.tube([(px, 0, hub + pz), (px, 0, hub + pz - 2.0)], 0.25, P["white"], sides=4)
        b.ball(3.2, (px, 0, hub + pz - 5.0), P["pearls"][k % 6], glow=0.7, rings=5, segs=9)
    for k in range(6):
        bubble(b, math.cos(k) * R * 0.4, 0, hub + math.sin(k) * R * 0.4, 1.4, random.Random(k), 0.8)
    b.pop()


def carousel(w, b, x, y):
    z = w.gz(x, y)
    b.cyl(17, 1.2, (x, y, z + 0.6), P["paving2"], n=32)
    b.cyl(15, 1.0, (x, y, z + 1.6), P["white"], n=32)
    b.cyl(2.0, 14, (x, y, z + 8), P["gold"], n=10)
    b.cone(19, 7, (x, y, z + 16.5), P["red"], n=24)
    b.ball(1.6, (x, y, z + 21), P["gold"], glow=1.2)
    for k in range(8):
        a = k * math.pi / 4
        px, py = x + math.cos(a) * 11.5, y + math.sin(a) * 11.5
        b.cyl(0.22, 12, (px, py, z + 8), P["gold"], n=5)
        b.ball(1.6, (px, py, z + 5), P["pearl"], scale=(1.5, 0.8, 1.0), rot=(0, 0, a))
        b.ball(0.9, (px + math.cos(a) * 0.6, py + math.sin(a) * 0.6, z + 6.8), P["coral"][k % 5])
        b.ball(0.8, (px, py, z + 15.5), P["coral"][k % 5], glow=1.5, rings=3, segs=6)


def coaster(w, b):
    cx, cy = PARK
    pts = []
    N = 72
    for i in range(N):
        t = 2 * math.pi * i / N
        x = cx + 94 * math.cos(t) * (1 + 0.08 * math.cos(3 * t))
        y = cy + 76 * math.sin(t) * (1 + 0.08 * math.sin(2 * t))
        z = w.gz(cx, cy) + 14 + 12 * math.sin(2 * t + 0.6) + 8 * math.sin(5 * t)
        pts.append((x, y, z))
    loop = pts + pts[:3]
    sm = catmull(loop, 3)
    for off in (-1.6, 1.6):
        rail = []
        for i in range(len(sm)):
            a = sm[max(0, i - 1)]
            c = sm[min(len(sm) - 1, i + 1)]
            dx, dy = c[0] - a[0], c[1] - a[1]
            L = math.hypot(dx, dy) or 1
            rail.append((sm[i][0] - dy / L * off, sm[i][1] + dx / L * off, sm[i][2]))
        b.tube(rail, 0.45, P["red"], sides=5, caps=True)
    for i in range(0, len(sm), 2):
        x, y, z = sm[i]
        a = sm[max(0, i - 1)]
        c = sm[min(len(sm) - 1, i + 1)]
        yaw = math.atan2(c[1] - a[1], c[0] - a[0])
        b.box((0.4, 4.0, 0.4), (x, y, z - 0.3), P["white"], rot=(0, 0, yaw))
    for i in range(0, len(sm), 7):
        x, y, z = sm[i]
        if water_s(x, y) < 6 or not land_ok(x, y, 0, -4):
            continue
        g = w.gz(x, y)
        b.cyl(0.8, z - g, (x, y, (z + g) / 2), P["white"], n=6)
    # vagones
    for k in range(4):
        i = 8 + k * 3
        x, y, z = sm[i]
        c = sm[i + 1]
        yaw = math.atan2(c[1] - y, c[0] - x)
        b.box((5.2, 3.2, 1.6), (x, y, z + 1.1), P["coral"][k], rot=(0, 0, yaw))
        b.ball(1.0, (x, y, z + 2.2), P["pearl"], glow=0.8, rings=3, segs=6)


def reto_tower(w, b):
    tx, ty = TOWER
    z = w.gz(tx, ty)
    top = 3.0 + RETO_STEPS * 3.2 + 6
    b.cyl(8.5, top, (tx, ty, z + top / 2), P["white"], n=16, r1=6.0)
    for k in range(9):
        zz = 8 + k * (top - 12) / 8
        b.torus(7.6 - k * 0.2, 0.7, (tx, ty, z + zz), P["coral"][k % 5], ns=20, nm=4, glow=0.8)
    b.cyl(20, 1.2, (tx, ty, z + 0.6), P["paving3"], n=32)
    for k, (px, py, pz, rad, rest) in enumerate(reto_platforms()):
        zz = z + pz - 3.0
        b.cyl(rad, 0.9, (px, py, zz), P["pearl"] if not rest else P["gold"], n=14, glow=0.6 if not rest else 1.4,
              rough=0.2)
        b.torus(rad, 0.22, (px, py, zz + 0.5), P["glow_cyan"] if not rest else P["white"], ns=18, nm=4, glow=2.4)
        # pilar fino hacia la torre
        b.tube([(px, py, zz), (tx + (px - tx) * 0.2, ty + (py - ty) * 0.2, zz)], 0.25, P["white"], sides=4)
    # cumbre: pedestal y pieza de puzzle
    topz = z + top + 4
    b.cyl(9, 1.6, (tx, ty, topz), P["gold"], n=20)
    b.cyl(2.4, 3.4, (tx, ty, topz + 2.4), P["white"], n=10)
    b.box((4.6, 4.6, 0.9), (tx, ty, topz + 4.8), P["gold"], glow=2.0)
    for ang in (0, 1.57, 3.14, 4.71):
        b.ball(1.2, (tx + math.cos(ang) * 2.8, ty + math.sin(ang) * 2.8, topz + 4.8), P["gold"], glow=2.0, rings=4, segs=7)
    b.torus(7.5, 0.35, (tx, ty, topz + 6.5), P["glow_cyan"], ns=28, nm=4, glow=3.0)
    return topz


def build_parque(w):
    b = B(w, "Parque")
    rng = random.Random(SEED + 61)
    cx, cy = PARK
    z = w.gz(cx, cy)
    b.cyl(26, 0.4, (TOWER[0], TOWER[1], z + 0.2), P["paving2"], n=40)
    reto_tower(w, b)
    coaster(w, b)
    ferris_wheel(w, b, 134.0, 168.0, 34.0, 0.9)
    carousel(w, b, 130.0, 238.0)
    gate(w, b, 102, 206, 0.0, 22, 12, P["roofs"][0])
    # estanque con botes cisne
    px, py = PONDS[0][0], PONDS[0][1]
    for k in range(3):
        a = k * 2.1
        sx, sy = px + math.cos(a) * 10, py + math.sin(a) * 6
        b.ball(2.6, (sx, sy, WATER_Z + 1.2), P["white"], scale=(1.4, 0.9, 0.8))
        b.ball(1.1, (sx + 2.6, sy, WATER_Z + 3.2), P["white"], rings=4, segs=6)
        b.cone(0.5, 1.0, (sx + 3.5, sy, WATER_Z + 3.3), P["gold"], rot=(0, 1.57, 0), n=5)
    # puestos de feria y globos
    for k in range(3):
        a = rng.uniform(0, 6.28)
        d = rng.uniform(40, 76)
        x, y = cx + math.cos(a) * d, cy + math.sin(a) * d
        if land_ok(x, y, 8, 0.5) and w.occ.free(x, y, 7) and math.hypot(x - TOWER[0], y - TOWER[1]) > 36:
            stall(w, b, x, y, rng.uniform(0, 6.28), rng)
            w.occ.add(x, y, 7)
    for k in range(8):
        a = rng.uniform(0, 6.28)
        d = rng.uniform(10, 80)
        x, y = cx + math.cos(a) * d, cy + math.sin(a) * d
        if land_ok(x, y, 6, 0.5):
            zb = w.gz(x, y)
            b.tube([(x, y, zb), (x + 0.3, y, zb + 8)], 0.08, P["white"], sides=3, caps=False)
            b.ball(1.7, (x, y, zb + 10), P["coral"][k % 5], scale=(1, 1, 1.2), glow=0.6)
    for k in range(8):
        bench(b, cx + math.cos(k * 0.785) * 64, cy + math.sin(k * 0.785) * 64, k * 0.785)
    # carpas de circo
    for k, (tx_, ty_) in enumerate(((120, 280), (232, 258))):
        zt = w.gz(tx_, ty_)
        b.cyl(11, 7, (tx_, ty_, zt + 3.5), P["white"], n=14)
        b.cone(13.5, 8, (tx_, ty_, zt + 11), P["canvas"][0] if k == 0 else P["marine"], n=14)
        b.ball(1.3, (tx_, ty_, zt + 15.6), P["gold"], glow=1.0)


# ======================================================================
# CASA DE SUBASTAS (razas)
# ======================================================================
AUCTION = (176.0, -206.0)


def build_subastas(w):
    b = B(w, "CasaSubastas")
    rng = random.Random(SEED + 71)
    x, y = AUCTION
    z = w.gz(x, y)
    b.push((x, y, z), math.pi)
    for k in range(4):
        b.cyl(40 - k * 3, 1.0, (0, 0, 0.5 + k * 1.0), P["paving"] if k % 2 == 0 else P["paving2"], n=40)
    base = 5.0
    b.cyl(30, 2.0, (0, 0, base), P["white"], n=40)
    for k in range(14):
        a = k * 2 * math.pi / 14
        px, py = math.cos(a) * 28, math.sin(a) * 28
        if abs(ang_diff(a, math.pi / 2)) < 0.22:
            continue
        b.cyl(1.7, 20, (px, py, base + 11), P["white"], n=10)
        b.cyl(2.5, 1.4, (px, py, base + 1.5), P["gold"], n=10)
        b.cyl(2.5, 1.4, (px, py, base + 21.5), P["gold"], n=10)
    b.cyl(29.5, 2.0, (0, 0, base + 22.7), P["white"], n=40)
    b.ball(30, (0, 0, base + 23.5), P["gold"], hemi=True, rings=8, segs=24, rough=0.3, glow=0.25)
    b.torus(30, 0.9, (0, 0, base + 24), P["white"], ns=40, nm=5)
    b.ball(3.6, (0, 0, base + 55), P["pearl"], glow=2.5)
    b.cone(1.2, 6, (0, 0, base + 60), P["gold"], n=6)
    # escalinata frontal
    for k in range(9):
        b.box((24 - k * 0.5, 3.0, 0.7), (0, 36 - k * 1.8 + 6, 0.35 + k * 0.55), P["paving"] if k % 2 == 0 else P["white"])
    # escenario interior con pedestales de razas
    b.cyl(14, 1.2, (0, 0, base + 1.6), P["paving3"], n=24)
    for k in range(8):
        a = k * math.pi / 4
        px, py = math.cos(a) * 20, math.sin(a) * 20
        b.cyl(2.2, 3.2, (px, py, base + 2.6), P["white"], n=10)
        b.ball(1.5, (px, py, base + 5.4), P["coral"][k % 5], glow=2.4)
        b.torus(2.0, 0.18, (px, py, base + 6.8), P["gold"], ns=14, nm=4, glow=1.2)
    b.box((8, 2.5, 3.2), (0, -9, base + 3.2), P["wood_dark"])
    b.pop()
    # banderas
    for sx in (-1, 1):
        bx, by = x + sx * 38, y + 22
        zb = w.gz(bx, by)
        b.cyl(0.4, 22, (bx, by, zb + 11), P["white"], n=6)
        b.box((8, 0.3, 5), (bx + sx * 3.4, by, zb + 19), P["roofs"][2 + (sx > 0)], glow=0.3)
    w.occ.add(x, y, 50)
    # anillo de prueba de raza detrás de la casa
    tx, ty = x, y - 62
    zt = w.gz(tx, ty)
    b.cyl(16, 0.8, (tx, ty, zt + 0.4), P["rock"], n=32)
    b.torus(15, 0.7, (tx, ty, zt + 1.0), P["glow_cyan"], ns=36, nm=5, glow=2.5)
    for k in range(6):
        a = k * math.pi / 3
        b.cyl(1.2, 8, (tx + math.cos(a) * 17, ty + math.sin(a) * 17, zt + 4), P["white"], n=6)
        b.ball(1.0, (tx + math.cos(a) * 17, ty + math.sin(a) * 17, zt + 8.6), P["coral"][k % 5], glow=2.0)
    w.occ.add(tx, ty, 22)


# ======================================================================
# BASE DE LA MARINA
# ======================================================================
MARINA = (30.0, -306.0)


def build_marina(w):
    b = B(w, "BaseMarina")
    rng = random.Random(SEED + 81)
    x, y = MARINA
    z = w.gz(x, y)
    W_, D_ = 124.0, 92.0
    b.push((x, y, z), 0.0)
    b.box((W_ + 6, D_ + 6, 1.0), (0, 0, 0.5), P["paving_dark"])
    b.box((W_ - 4, D_ - 4, 0.4), (0, 0, 1.0), P["paving"])
    # murallas con almenas (dejando puerta al norte, hacia el camino)
    for side in range(4):
        if side in (0, 2):
            L, off = W_, D_ / 2 * (1 if side == 0 else -1)
            segs = int(L // 8)
            for k in range(segs):
                px = -L / 2 + 4 + k * 8
                if side == 0 and abs(px) < 12:
                    continue
                b.box((7.4, 3.2, 10), (px, off, 5.5), P["marine_light"])
                if k % 2 == 0:
                    b.box((3.6, 3.6, 2.2), (px, off, 11.6), P["marine_light"])
        else:
            L, off = D_, W_ / 2 * (1 if side == 1 else -1)
            segs = int(L // 8)
            for k in range(segs):
                py = -L / 2 + 4 + k * 8
                b.box((3.2, 7.4, 10), (off, py, 5.5), P["marine_light"])
                if k % 2 == 0:
                    b.box((3.6, 3.6, 2.2), (off, py, 11.6), P["marine_light"])
    for sx in (-1, 1):
        for sy in (-1, 1):
            tx, ty = sx * W_ / 2, sy * D_ / 2
            b.cyl(7, 22, (tx, ty, 11.5), P["marine_light"], n=14)
            b.cone(8.4, 7, (tx, ty, 25.5), P["marine"], n=14)
            b.ball(1.3, (tx, ty, 29.8), P["gold"], glow=1.0)
    for sx in (-1, 1):
        tx = sx * 16
        ty = D_ / 2
        b.box((9, 9, 24), (tx, ty, 12.5), P["white"])
        b.box((10.6, 10.6, 2.0), (tx, ty, 25.5), P["marine"])
        b.gable(9, 9, 5, (tx, ty, 26.5), P["marine"], over=0.8)
    b.box((24, 1.2, 4), (0, D_ / 2, 17), P["marine"], glow=0.2)
    b.box((18, 0.5, 2.2), (0, D_ / 2 - 0.8, 17), P["gold"], glow=0.8)
    # cuartel y edificio de mando
    b.box((60, 22, 14), (0, -24, 8), P["marine_light"])
    b.gable(60, 22, 9, (0, -24, 15), P["marine"], over=1.2)
    for k in range(10):
        b.box((2.6, 0.4, 3.4), (-26 + k * 5.8, -34.6, 8.5), P["window"], glow=1.2)
    b.box((7, 0.5, 6), (0, -34.7, 4.0), P["wood_dark"])
    b.cyl(0.5, 30, (0, -4, 16), P["white"], n=6)
    b.box((12, 0.3, 7), (6.4, -4, 27), P["marine"], glow=0.2)
    b.ball(1.0, (0, -4, 31.5), P["gold"], glow=1.2)
    # patio: dianas de entrenamiento y cañones
    for k in range(6):
        dx = -40 + k * 16
        b.cyl(0.25, 5, (dx, 18, 3.5), P["wood_dark"], n=5)
        b.cyl(1.4, 0.4, (dx, 18, 5.4), P["red"], rot=(math.pi / 2, 0, 0), n=12)
        b.cyl(0.8, 0.45, (dx, 18, 5.4), P["white"], rot=(math.pi / 2, 0, 0), n=12)
    for sx in (-44, 44):
        b.cyl(1.6, 5.2, (sx, -4, 3.6), P["iron"], rot=(0, 1.35, 0), n=10)
        b.ball(2.4, (sx, -4, 2.8), P["iron"], rings=4, segs=8)
    b.pop()
    w.occ.add(x, y, 76)


# ======================================================================
# CLARO DEL MANGLAR ANCESTRAL (arena del jefe)
# ======================================================================
COLISEO = (318.0, 0.0)   # nombre heredado: centro de la arena del jefe


def build_coliseo(w):
    """Claro circular rodeado de manglares gigantes, con burbujas flotando."""
    b = B(w, "ArenaJefe")
    rng = random.Random(SEED + 91)
    x, y = COLISEO
    z = w.gz(x, y)
    b.push((x, y, z), 0.0)
    b.cyl(44, 1.2, (0, 0, 0.6), P["wood_light"], n=64)
    for r_, col in ((40, P["paving3"]), (28, P["paving"]), (15, P["gold"])):
        b.torus(r_, 0.5, (0, 0, 1.3), col, ns=64, nm=4, glow=0.4 if col != P["paving"] else 0)
    for k in range(10):
        a = k * math.pi / 5
        b.box((28, 1.0, 0.25), (math.cos(a) * 29, math.sin(a) * 29, 1.3), P["paving3"], rot=(0, 0, a))
    b.torus(6, 0.5, (0, 0, 1.4), P["glow_cyan"], ns=28, nm=4, glow=3.0)
    b.cyl(10, 2.0, (0, 0, 2.2), P["gold"], n=24)
    b.cyl(8.4, 0.6, (0, 0, 3.5), P["white"], n=24)
    # columnas de burbujas alrededor de la arena
    for k in range(14):
        a = k * 2 * math.pi / 14 + 0.2
        px, py = math.cos(a) * 46, math.sin(a) * 46
        b.cyl(1.4, 2.0, (px, py, 1.6), P["trunk_dark"], n=8)
        for j in range(6):
            bubble(b, px + math.sin(j * 1.7) * 0.8, py + math.cos(j * 1.7) * 0.8, 5 + j * 4.2, 1.2 + j * 0.45, rng, 0.9)
    b.pop()
    # siete manglares gigantes rodean el claro (entrada abierta por el oeste)
    for k in range(7):
        a = math.radians(-120 + 240 * k / 6) + math.pi * 0 
        a = math.radians(-100 + 200 * k / 6)
        tx, ty = x + math.cos(a) * 72, y + math.sin(a) * 72
        mangrove(w, b, tx, ty, rng.uniform(190, 230), rng.randint(0, 99999), hut=(k % 2 == 0))
    # burbujas grandes flotando sobre la arena
    for k in range(16):
        a = rng.uniform(0, 6.28)
        d = rng.uniform(5, 52)
        bubble(b, x + math.cos(a) * d, y + math.sin(a) * d, z + rng.uniform(14, 70), rng.uniform(3.0, 10.0), rng, 0.8)
    w.occ.add(x, y, 100)


# ======================================================================
# GRUTA PERLADA (secreto principal)
# ======================================================================
GRUTA = (206.0, -292.0)


def build_gruta(w):
    b = B(w, "GrutaPerlada")
    rng = random.Random(SEED + 101)
    x, y = GRUTA
    z = w.gz(x, y)
    ang = math.atan2(-y, -x)
    b.push((x, y, z), ang)
    # arco de roca con boca hacia el centro de la isla
    for k in range(11):
        a = math.pi * k / 10
        r_ = 12
        b.ball(5.6, (-4 + math.cos(a) * 0.0, math.cos(a) * r_, math.sin(a) * r_ + 1.5),
               rng.choice([P["rock"], P["rock_dark"], P["rock_warm"]]), scale=(1.5, 1, 1), rings=4, segs=7, noise=0.2,
               seed=k, rough=0.95)
    for k in range(9):
        b.ball(rng.uniform(5, 9), (-12 + rng.uniform(-3, 3), rng.uniform(-13, 13), rng.uniform(2, 9)),
               rng.choice([P["rock"], P["rock_dark"]]), scale=(1.3, 1, 0.9), rings=4, segs=7, noise=0.25, seed=k + 40,
               rough=0.95)
    b.box((20, 24, 0.6), (-8, 0, 0.3), P["sand"])
    for k in range(14):
        px, py = rng.uniform(-14, -2), rng.uniform(-8, 8)
        b.ball(rng.uniform(0.6, 1.6), (px, py, 1.2), rng.choice(P["pearls"]), glow=1.5, rings=4, segs=7)
    b.ball(3.0, (-10, 0, 3.0), P["pearl"], glow=3.0)
    b.box((3, 2, 1.6), (-12, 3, 1.0), P["wood_dark"])
    b.box((3.2, 2.2, 0.5), (-12, 3, 2.0), P["gold"], glow=0.5)
    b.pop()
    w.occ.add(x, y, 26)
    w.empty("Sala_Secreta_GrutaPerlada", x, y, z + 0.3, zone="Marcadores", size=3.0, kind="secreto",
            nombre="Gruta Perlada")
    px, py = x + math.cos(ang) * 14, y + math.sin(ang) * 14
    b.zone_marker("GrutaEntrada", px, py, P["pearl"], r=4.0, glow=0.8)


# ======================================================================
# COSTA, FLORA Y CASCADAS
# ======================================================================
def chest(b, x, y, z, yaw=0.0):
    b.push((x, y, z), yaw)
    b.box((2.6, 1.8, 1.4), (0, 0, 0.7), P["wood_dark"])
    b.cyl(0.9, 2.6, (0, 0, 1.4), P["wood"], rot=(0, math.pi / 2, 0), n=8)
    b.box((2.7, 0.4, 1.6), (0, 0, 0.8), P["gold"], glow=0.8)
    b.ball(0.35, (0, -0.95, 1.0), P["gold"], glow=2.0, rings=3, segs=5)
    b.pop()


def build_costa(w):
    b = B(w, "Costa")
    rng = random.Random(SEED + 111)
    n_rock = n_coral = n_palm = 0
    for i in range(520):
        th = rng.uniform(-math.pi, math.pi)
        r0 = outline_r(th)
        W_ = rim_width(th)
        d = rng.uniform(-W_ * 0.9, 6)
        r = r0 - d
        x, y = r * math.cos(th), r * math.sin(th)
        z = w.gz(x, y)
        if z < SEA_Z + 1.5 or quay_w(th) > 0.08:
            continue
        if z > -3 and d < 3:
            if rng.random() < 0.35 and beach_w(th) > 0.2 and w.occ.free(x, y, 5):
                palm(b, x, y, rng)
                w.occ.add(x, y, 4)
                n_palm += 1
            elif rng.random() < 0.5:
                rock(b, x, y, rng.uniform(2, 5), rng)
                n_rock += 1
        elif z > -13:
            rock(b, x, y, rng.uniform(2.5, 7.5), rng)
            n_rock += 1
        else:
            coral(b, x, y, z, rng, rng.uniform(0.9, 2.0))
            n_coral += 1
    # arrecife de coral en las calas
    for deg in (-55, 100, 31):
        th0 = math.radians(deg)
        for i in range(26):
            th = th0 + rng.uniform(-0.13, 0.13)
            r = outline_r(th) + rng.uniform(4, 40)
            x, y = r * math.cos(th), r * math.sin(th)
            z = w.gz(x, y)
            if SEA_Z + 1 < z < -10:
                coral(b, x, y, z, rng, rng.uniform(1.2, 2.4))
    return n_rock, n_coral, n_palm


def build_flora(w):
    b = B(w, "Flora")
    rng = random.Random(SEED + 121)
    counts = {"bush": 0, "flower": 0, "rock": 0, "palm": 0}
    target = {"bush": int(110 * DENSITY), "flower": int(30 * DENSITY), "rock": int(40 * DENSITY),
              "palm": int(55 * DENSITY)}
    tries = 0
    while any(counts[k] < target[k] for k in counts) and tries < 14000:
        tries += 1
        x, y = rng.uniform(-400, 400), rng.uniform(-400, 400)
        if not land_ok(x, y, 5, 0.0):
            continue
        z = w.gz(x, y)
        kind = rng.choice(list(counts))
        if counts[kind] >= target[kind]:
            continue
        if kind == "palm" and (z > 2.2 or outline_r(math.atan2(y, x)) - math.hypot(x, y) > 60):
            continue
        rad = {"bush": 4.5, "flower": 4.0, "rock": 5.0, "palm": 5.0}[kind]
        if not w.occ.free(x, y, rad):
            continue
        if kind == "bush":
            bush(b, x, y, rng, rng.uniform(0.8, 1.5))
        elif kind == "flower":
            flowers(b, x, y, rng)
        elif kind == "rock":
            rock(b, x, y, rng.uniform(1.8, 4.5), rng)
        else:
            palm(b, x, y, rng)
        w.occ.add(x, y, rad)
        counts[kind] += 1
    return counts


def build_burbujas(w):
    """Columnas y racimos de burbujas que suben del suelo, como en el archipiélago."""
    b = B(w, "Burbujas")
    rng = random.Random(SEED + 151)
    n = 0
    tries = 0
    while n < int(40 * DENSITY) and tries < 3000:
        tries += 1
        x, y = rng.uniform(-400, 400), rng.uniform(-400, 400)
        if not land_ok(x, y, 6, -1) or not w.occ.free(x, y, 3):
            continue
        z = w.gz(x, y)
        h = rng.uniform(18, 60)
        for j in range(rng.randint(5, 9)):
            t = j / 8
            bubble(b, x + rng.uniform(-2, 2), y + rng.uniform(-2, 2), z + 2 + t * h, 0.9 + t * rng.uniform(1.5, 4.5), rng, 0.8)
        w.occ.add(x, y, 3)
        n += 1
    for k in range(20):
        a = rng.uniform(0, 6.28)
        d = rng.uniform(20, 380)
        x, y = math.cos(a) * d, math.sin(a) * d
        if land_ok(x, y, 0, -20):
            bubble(b, x, y, w.gz(x, y) + rng.uniform(20, 90), rng.uniform(4, 11), rng, 0.6)
    return n


def build_cascadas(w):
    b = B(w, "Cascadas")
    rng = random.Random(SEED + 131)
    for name in CANAL_MOUTHS:
        pts, width = CANALS[name]
        px, py = pts[-1]
        qx, qy = pts[-6]
        L = math.hypot(px - qx, py - qy) or 1.0
        ux, uy = (px - qx) / L, (py - qy) / L
        # avanza hasta el borde del acantilado
        t = 0.0
        while t < 60:
            x, y = px + ux * t, py + uy * t
            if outline_r(math.atan2(y, x)) - math.hypot(x, y) <= 1.0:
                break
            t += 1.0
        fx, fy = px + ux * t, py + uy * t
        yaw = math.atan2(uy, ux)
        h = WATER_Z - SEA_Z
        b.push((fx, fy, 0), yaw)
        b.box((1.6, width * 0.92, h), (0, 0, WATER_Z - h / 2), P["water"], glow=0.5, rough=0.1)
        b.box((1.7, width * 0.5, h), (0.2, 0, WATER_Z - h / 2), P["white"], glow=0.7, rough=0.1)
        for k in range(7):
            bubble(b, rng.uniform(1, 5), rng.uniform(-width / 2, width / 2), SEA_Z + rng.uniform(0, 5),
                   rng.uniform(1.3, 3.2), rng, 0.9)
        b.pop()
        w.empty("Cascada_" + name, fx, fy, WATER_Z, zone="Marcadores", size=2.0, kind="decoracion")


# ======================================================================
# JUGABILIDAD: marcadores, NPC, spawns, tesoros, cámaras
# ======================================================================
SPAWN_ZONES = [
    ("Nivel1_ArboledaNorte", -170, 190, 24, 4), ("Nivel1_ArboledaSur", -170, -190, 24, 4),
    ("Nivel1_CostaOeste", -262, 136, 22, 3), ("Nivel1_CostaOesteSur", -262, -136, 22, 3),
    ("Nivel2_PatrullaMarina", 30, -222, 24, 4), ("Nivel2_ArrecifeEste", 300, 182, 24, 4),
    ("Nivel2_JardinSubastas", 240, -150, 22, 4), ("Nivel2_ParqueFeria", 168, 264, 20, 3),
]


# ======================================================================
# ESCONDITES (zonas secretas a buscar): cofres medio enterrados junto a los manglares
# ======================================================================
ESCONDITES = 6


def build_escondites(w):
    b = B(w, "Escondites")
    rng = random.Random(SEED + 303)
    placed = 0
    for gx_, gy_, gh in w.groves[7::11][:ESCONDITES * 3]:
        if placed >= ESCONDITES:
            break
        ang = rng.uniform(0, 6.28)
        px, py = gx_ + math.cos(ang) * 4.5, gy_ + math.sin(ang) * 4.5
        if not (land_ok(px, py, 2.0, -1.0) and w.occ.free(px, py, 2.0)):
            continue
        placed += 1
        z = w.gz(px, py)
        b.ball(2.4, (px, py, z), P["sand"], scale=(1.5, 1.2, 0.4), hemi=True, rings=4, segs=8, rough=0.95)
        chest(b, px, py, z - 0.5, ang)
        cx2, cy2 = px + math.cos(ang + 1.2) * 3.0, py + math.sin(ang + 1.2) * 3.0
        b.ball(0.5, (cx2, cy2, w.gz(cx2, cy2) + 0.4), P["glow_cyan"], scale=(1, 1, 0.6), rings=3, segs=5, glow=1.6, rough=0.2)
        dif = "facil" if placed <= 2 else "media" if placed <= 4 else "dificil"
        w.occ.add(px, py, 1.5)
        w.empty("Escondite_%02d" % placed, px, py, z + 0.8, zone="Secretos", size=1.5, kind="tesoro",
                dificultad=dif, nota="pista: piedra cian brillante a 3 studs")


def build_gameplay(w, topz):
    b = B(w, "Jugabilidad")
    rng = random.Random(SEED + 141)
    M = "Marcador_%s_" % LABEL
    # marcadores del diseño (sección 6 del documento)
    cx, cy = COLISEO
    w.empty(M + "JEFE", cx, cy, w.gz(cx, cy) + 4.0, kind="jefe", nota="spawn del jefe, centro del coliseo")
    w.empty("Jefe_Arena", cx, cy, w.gz(cx, cy) + 2.0, kind="jefe_arena", radio=46)
    tx, ty = TOWER
    w.empty(M + "FLECHA", tx, ty - 24, w.gz(tx, ty) + 1.5, kind="flecha", nota="destino de la flecha: base del reto")
    p0 = reto_platforms()[0]
    w.empty(M + "RETO", p0[0], p0[1], w.gz(tx, ty) + p0[2] - 2.5, kind="reto", pasos=RETO_STEPS)
    w.empty(M + "PUZZLE", tx, ty, topz + 6.0, kind="puzzle", nota="pieza de puzzle (cumbre del reto)")
    gx, gy = GRUTA
    w.empty(M + "SECRETO", gx, gy, w.gz(gx, gy) + 2.0, kind="secreto", nota="Gruta Perlada")
    ax, ay = AUCTION
    w.empty(M + "RAZA", ax, ay, w.gz(ax, ay) + 9.0, kind="raza", nota="Casa de Subastas; raza por decidir")
    w.empty("Prueba_Raza", ax, ay - 62, w.gz(ax, ay - 62) + 1.5, kind="prueba_raza", nota="naturaleza de la prueba por decidir")
    # puntos de control del reto
    for k, (px, py, pz, rad, rest) in enumerate(reto_platforms()):
        if rest or k == 0:
            w.empty("Reto_Check_%02d" % (k + 1), px, py, w.gz(tx, ty) + pz - 2.0, zone="Marcadores", size=2.0, kind="checkpoint")
    # cámaras de presentación del jefe
    for k, a in enumerate((math.radians(200), math.radians(120), math.radians(-30))):
        w.empty("Cam_Jefe_%d" % (k + 1), cx + math.cos(a) * 70, cy + math.sin(a) * 70, w.gz(cx, cy) + 22, kind="camara",
                mira_a=[cx, cy, w.gz(cx, cy) + 8])
    # zonas seguras
    for name, x, y, r in (("Puerto", -408, 0, 18), ("Mercado", -186, 0, 30), ("Subastas", ax, ay + 40, 22),
                          ("GranManglar", 0, 0, 40)):
        z = w.gz(x, y) if name != "Puerto" else -14.2
        b.torus(r, 0.3, (x, y, z + 0.5), P["glow_cyan"], ns=48, nm=4, glow=2.0, rough=0.2)
        w.empty("ZonaSegura_" + name, x, y, z + 0.3, size=1.5, kind="zona_segura", radio=r)
    # NPC de servicio y de misión
    npc(w, b, "Teletransporte", -316, -22, P["marine"], "tp", nota="guarda spawn; botones: ir a spawn / ir a isla inicial")
    npc(w, b, "Mision1", -318, 20, P["coral"][0], "mision", nivel_requerido=0)
    npc(w, b, "Mision2", -170, 14, P["coral"][3], "mision", nivel_requerido=15)
    npc(w, b, "Mision3", 30, -258, P["marine"], "mision", nivel_requerido=35)
    npc(w, b, "VendedorRazas", ax, ay - 8, P["gold"], "raza")
    npc(w, b, "MaestroPrueba", ax + 8, ay - 56, P["coral"][2], "prueba_raza")
    # zonas de mobs
    for tag, x, y, r, n in SPAWN_ZONES:
        col = (255, 100, 100) if tag.startswith("Nivel1") else (255, 150, 60)
        if not land_ok(x, y, 6, -1):
            for a in range(0, 360, 20):
                nx, ny = x + math.cos(math.radians(a)) * 30, y + math.sin(math.radians(a)) * 30
                if land_ok(nx, ny, 10, -1):
                    x, y = nx, ny
                    break
        z = w.gz(x, y)
        b.torus(r, 0.35, (x, y, z + 0.5), col, ns=40, nm=4, glow=1.2, rough=0.3)
        for k in range(n):
            a = k * 2 * math.pi / n + rng.uniform(0, 1)
            px, py = x + math.cos(a) * r * 0.45, y + math.sin(a) * r * 0.45
            b.cyl(3.0, 0.25, (px, py, w.gz(px, py) + 0.25), col, n=14, glow=1.2, rough=0.3)
            w.empty("Spawn_Mob_%s_%s_%d" % (LABEL, tag, k + 1), px, py, w.gz(px, py) + 0.3, zone="Spawns", size=1.2,
                    kind="spawn_mob", nivel=1 if tag.startswith("Nivel1") else 2, zona=tag)
    # tesoros
    t = 0
    for gx_, gy_, gh in w.groves[:60:5]:
        t += 1
        ang = rng.uniform(0, 6.28)
        px, py = gx_ + math.cos(ang) * gh * 0.32, gy_ + math.sin(ang) * gh * 0.32
        chest(b, px, py, w.gz(px, py), ang)
        w.empty("Tesoro_%02d" % t, px, py, w.gz(px, py) + 0.8, zone="Secretos", size=1.5, kind="tesoro", dificultad="facil")
    for k, (gx_, gy_, gh) in enumerate(sorted(w.groves, key=lambda g: -g[2])[:3]):
        t += 1
        zc = w.gz(gx_, gy_) + gh * 0.95
        chest(b, gx_ + 4, gy_, zc, 0.5)
        w.empty("Tesoro_%02d" % t, gx_ + 4, gy_, zc + 0.8, zone="Secretos", size=1.5, kind="tesoro", dificultad="dificil",
                nota="copa de un manglar alto")
    for deg in (-55, 100, 31):
        th = math.radians(deg)
        r = outline_r(th) + 22
        px, py = r * math.cos(th), r * math.sin(th)
        t += 1
        chest(b, px, py, w.gz(px, py) + 0.2, th)
        w.empty("Tesoro_%02d" % t, px, py, w.gz(px, py) + 1.0, zone="Secretos", size=1.5, kind="tesoro", dificultad="media",
                nota="cala")


# ======================================================================
# EXPORTACIÓN
# ======================================================================
def export_all(w, stats):
    os.makedirs(OUT_DIR, exist_ok=True)
    manifest = {"mapa": "Arrecife Lunar (Sabaody)", "version": "v7", "unidad": "1 unidad = 1 stud",
                "ejes": {"blender": "X fuera de la isla, Z arriba", "roblox": "[x, z_blender, -y_blender]"},
                "mar_z": SEA_Z, "agua_canales_z": WATER_Z, "estadisticas": stats, "marcadores": w.manifest}
    with open(os.path.join(OUT_DIR, "sabaody_v14_manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=1, ensure_ascii=False)
    print("[sabaody_v2] manifiesto: %d marcadores" % len(w.manifest))
    if not EXPORT_FBX:
        return
    try:
        objs = [o for c in w.colls.values() if c.name != "Entorno" for o in c.objects]
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT_DIR, "sabaody_v3.fbx"), use_selection=True,
                                 object_types={"MESH", "EMPTY"}, axis_forward="-Z", axis_up="Y",
                                 apply_unit_scale=True, add_leaf_bones=False, path_mode="COPY", embed_textures=False)
        print("[sabaody_v2] FBX exportado: %d objetos" % len(objs))
    except Exception as error:
        print("[sabaody_v2] no se pudo exportar el FBX (%s). El mapa sigue en la escena." % error)


# ======================================================================
# v4: DETALLE Y REALISMO (estas definiciones sustituyen a las anteriores)
# ======================================================================
DETAIL = 1.0


def shade(c, k=0.8):
    return tuple(int(v * k) for v in c)


def bez(p0, p1, p2, n=10):
    return [tuple((1 - t) ** 2 * p0[j] + 2 * (1 - t) * t * p1[j] + t * t * p2[j] for j in range(3))
            for t in [i / (n - 1) for i in range(n)]]


def bark_radii(tr, N, rng):
    ph = rng.uniform(0, 6.28)
    return [tr * (1.0 + 1.1 * math.exp(-i * 0.6) - 0.5 * i / N) * (1.0 + 0.045 * math.sin(i * 2.3 + ph))
            for i in range(N + 1)]


def leaf_cluster(b, tip, h, rng, n=None, spread=0.07, size=(0.04, 0.085)):
    for j in range(n or rng.randint(4, 6)):
        r_ = h * rng.uniform(*size)
        ox, oy = rng.uniform(-1, 1) * h * spread, rng.uniform(-1, 1) * h * spread
        oz = rng.uniform(-0.025, 0.05) * h
        col = P["leaf"][3] if oz < -0.005 * h else rng.choice((P["leaf"][0], P["leaf"][1], P["leaf"][2], P["leaf"][4]))
        b.ball(r_, (tip[0] + ox, tip[1] + oy, tip[2] + oz), col, scale=(1, 1, 0.55), rings=4, segs=7, noise=0.2,
               seed=rng.randint(0, 999), rough=0.85)


def _mangrove_diseno_nuevo(w, b, x, y, h, seed, hut=True, z0=None):
    """Manglar detallado: tronco con aletones y estrías, raíces ramificadas con musgo, raíces zancudas,
    neumatóforos, ramas con ramitas, copa hecha de racimos de hojas, lianas, musgo y burbujas."""
    rng = random.Random(seed)
    z0 = w.gz(x, y) if z0 is None else z0
    w.groves.append((x, y, h))
    no = getattr(w, "nextno", 2)
    w.nextno = no + 1
    yaw = rng.uniform(0, 6.28)
    b.push((x, y, z0 - 0.6), yaw)
    R, mh = h * 0.2, h * 0.04
    mound(b, R, mh, rng)
    tr = max(3.0, h * 0.03)
    bend = rng.uniform(-0.05, 0.05) * h
    N, top = 14, h * 0.86
    ph = rng.uniform(0, 6.28)
    trunk = [(bend * (t / N) ** 2 + 0.15 * tr * math.sin(t * 0.9 + ph), bend * 0.4 * (t / N), mh * 0.5 + top * t / N)
             for t in range(N + 1)]
    rad = bark_radii(tr, N, rng)
    b.tube(trunk, rad, P["trunk"], sides=12)

    def ground(d, ang):
        wx, wy, _ = b.world(math.cos(ang) * d, math.sin(ang) * d, 0)
        return (w.gz(wx, wy) - (z0 - 0.6)) + mound_h(d, R, mh) - 0.6

    if DETAIL > 0.5:
        for k in range(7):
            a0 = k * 2 * math.pi / 7
            pts = [(trunk[i][0] + math.cos(a0 + 0.12 * i) * rad[i] * 0.97, trunk[i][1] + math.sin(a0 + 0.12 * i) * rad[i] * 0.97,
                    trunk[i][2]) for i in range(N + 1)]
            b.tube(pts, tr * 0.13, P["trunk_dark"], sides=4, caps=False)
        for k in range(6):
            i = rng.randint(1, 7)
            a = rng.uniform(0, 6.28)
            b.ball(tr * 0.45, (trunk[i][0] + math.cos(a) * rad[i] * 0.95, trunk[i][1] + math.sin(a) * rad[i] * 0.95, trunk[i][2]),
                   P["moss2"], scale=(1, 1, 1.5), rings=3, segs=6, noise=0.15, seed=k)
    # raíces principales con ramal
    nr = rng.randint(7, 10)
    for k in range(nr):
        a = k * 2 * math.pi / nr + rng.uniform(-0.25, 0.25)
        hs = rng.uniform(0.16, 0.30) * h
        dist = rng.uniform(0.15, 0.23) * h
        ca, sa = math.cos(a), math.sin(a)
        p0 = (ca * tr * 0.8, sa * tr * 0.8, hs)
        p1 = (ca * dist * 0.7, sa * dist * 0.7, hs * 1.35)
        p2 = (ca * dist, sa * dist, ground(dist, a))
        pts = bez(p0, p1, p2, 10)
        rr = max(1.3, h * 0.017)
        moss_root(b, pts, [rr * (1 - 0.35 * i / 9) for i in range(10)])
        a2 = a + rng.choice((-1, 1)) * rng.uniform(0.18, 0.35)
        d2 = dist * rng.uniform(1.1, 1.35)
        q0 = pts[5]
        q2 = (math.cos(a2) * d2, math.sin(a2) * d2, ground(d2, a2))
        q1 = ((q0[0] + q2[0]) / 2, (q0[1] + q2[1]) / 2, q0[2] * 1.05)
        b.tube(bez(q0, q1, q2, 7), [rr * 0.62 * (1 - 0.4 * i / 6) for i in range(7)], P["trunk_dark"], sides=5)
    # raíces zancudas finas y neumatóforos
    for k in range(10):
        a = rng.uniform(0, 6.28)
        hs = rng.uniform(0.04, 0.11) * h
        d = rng.uniform(0.07, 0.13) * h
        ca, sa = math.cos(a), math.sin(a)
        pts = bez((ca * tr * 1.2, sa * tr * 1.2, hs), (ca * d * 0.6, sa * d * 0.6, hs * 1.5), (ca * d, sa * d, ground(d, a)), 7)
        b.tube(pts, [0.55 - 0.04 * i for i in range(7)], P["trunk_dark"], sides=5)
    for k in range(14):
        a = rng.uniform(0, 6.28)
        d = rng.uniform(0.06, 0.18) * h
        hh = rng.uniform(1.6, 4.5)
        b.cone(0.38, hh, (math.cos(a) * d, math.sin(a) * d, ground(d, a) + hh / 2 - 0.2), P["trunk_dark"], n=5)
    # ramas, ramitas, racimos de hojas y lianas
    nl = rng.randint(5, 7)
    for k in range(nl):
        a = k * 2 * math.pi / nl + rng.uniform(-0.3, 0.3)
        reach = h * rng.uniform(0.12, 0.27)
        zs, ze = top * rng.uniform(0.72, 0.9), top * rng.uniform(0.96, 1.06)
        ex, ey = math.cos(a) * reach + bend, math.sin(a) * reach
        limb = bez((bend * 0.9, bend * 0.36, zs), ((bend + ex) / 2, ey / 2, (zs + ze) / 2 + h * 0.02), (ex, ey, ze), 5)
        b.tube(limb, [tr * 0.55, tr * 0.45, tr * 0.34, tr * 0.26, tr * 0.2], P["trunk"], sides=7)
        tips = [(ex, ey, ze)]
        for t_ in range(rng.randint(2, 3)):
            base = limb[rng.randint(2, 3)]
            ta, tl = a + rng.uniform(-0.9, 0.9), h * rng.uniform(0.05, 0.1)
            tip = (base[0] + math.cos(ta) * tl, base[1] + math.sin(ta) * tl, base[2] + h * rng.uniform(0.0, 0.04))
            b.tube([base, ((base[0] + tip[0]) / 2, (base[1] + tip[1]) / 2, (base[2] + tip[2]) / 2 + 0.5), tip],
                   [tr * 0.18, tr * 0.13, tr * 0.09], P["trunk"], sides=5)
            tips.append(tip)
        for tip in tips:
            leaf_cluster(b, tip, h, rng)
        for v in range(2):
            vx, vy, vz = tips[0][0] + rng.uniform(-3, 3), tips[0][1] + rng.uniform(-3, 3), tips[0][2] - 2
            L = h * rng.uniform(0.15, 0.35)
            b.tube([(vx + 0.6 * math.sin(i), vy, vz - L * i / 5) for i in range(6)], 0.22, P["leaf"][3], sides=4, caps=False)
    for k in range(4):
        leaf_cluster(b, (bend + rng.uniform(-1, 1) * h * 0.08, rng.uniform(-1, 1) * h * 0.08, top * 1.05), h, rng, n=3,
                     size=(0.07, 0.12))
    # número del grove
    nz = h * 0.34
    u = nz / top
    rr_ = tr * (1.25 - 0.55 * u) + 0.3
    na = rng.uniform(0, 6.28)
    number_plate(b, str(no), (bend * u * u + math.cos(na) * rr_, bend * 0.4 * u + math.sin(na) * rr_, nz), na,
                 max(2.2, h * 0.04))
    if hut:
        hp = h * 0.13
        pr = tr + 8.0
        b.cyl(pr, 1.0, (0, 0, hp), P["wood"], n=14)
        b.torus(pr - 0.2, 0.28, (0, 0, hp + 1.5), P["wood_dark"], ns=16, nm=4)
        for k in range(8):
            a = k * math.pi / 4
            b.box((0.35, 0.35, 1.7), (math.cos(a) * (pr - 0.2), math.sin(a) * (pr - 0.2), hp + 1.3), P["wood_dark"])
        b.box((6.5, 6.0, 4.2), (pr * 0.45, 0, hp + 3.1), rng.choice(P["walls"]))
        b.gable(6.5, 6.0, 2.6, (pr * 0.45, 0, hp + 5.2), rng.choice(P["roofs"]), over=0.8, rot=(0, 0, math.pi / 2))
        b.box((1.4, 0.3, 2.2), (pr * 0.45, -3.1, hp + 2.2), P["wood_dark"])
        b.box((1.3, 0.3, 1.3), (pr * 0.45 + 2.0, -3.1, hp + 3.2), P["window"], glow=1.3)
        steps = max(8, int(hp / 1.7))
        for k in range(steps):
            a = 0.4 + k * 0.42
            r2 = tr + 3.4
            b.box((4.0, 1.5, 0.45), (math.cos(a) * r2, math.sin(a) * r2, mh + 0.6 + k * (hp - mh - 0.6) / steps),
                  P["wood_light"], rot=(0, 0, a + math.pi / 2))
    for k in range(rng.randint(10, 16)):
        a = rng.uniform(0, 6.28)
        d = rng.uniform(0.05, 0.4) * h
        bubble(b, math.cos(a) * d, math.sin(a) * d, rng.uniform(0.05, 1.0) * h, rng.uniform(1.0, 0.04 * h + 1.5), rng)
    b.pop()


def _giant_mangrove_diseno_nuevo(w, b, x, y):
    """El Gran Manglar (Grove 1), con el mismo vocabulario de detalle que los demás."""
    rng = random.Random(SEED + 99)
    z0 = w.gz(x, y)
    H = 290.0
    b.push((x, y, z0 - 0.5), 0.0)
    N = 16
    trunk = [(8 * math.sin(t * 0.5) * (t / N), 6 * (t / N) ** 2, H * 0.84 * t / N) for t in range(N + 1)]
    rad = [(24 + 20 * math.exp(-i * 0.5)) * (1 - 0.5 * i / N) * (1 + 0.04 * math.sin(i * 2.1)) for i in range(N + 1)]
    b.tube(trunk, rad, P["trunk"], sides=18)
    for k in range(20):
        a0 = k * 2 * math.pi / 20
        pts = [(trunk[i][0] + math.cos(a0 + 0.08 * i) * rad[i] * 0.97, trunk[i][1] + math.sin(a0 + 0.08 * i) * rad[i] * 0.97,
                trunk[i][2]) for i in range(N + 1)]
        b.tube(pts, 1.5, P["trunk_dark"], sides=4, caps=False)
    for k in range(18):
        a = k * 2 * math.pi / 18 + rng.uniform(-0.1, 0.1)
        hs, dist = rng.uniform(40, 95), rng.uniform(62, 98)
        ca, sa = math.cos(a), math.sin(a)
        wx, wy, _ = b.world(ca * dist, sa * dist, 0)
        ez = w.gz(wx, wy) - (z0 - 0.5) - 0.5
        pts = bez((ca * 20, sa * 20, hs), (ca * dist * 0.75, sa * dist * 0.75, hs * 1.3), (ca * dist, sa * dist, ez), 12)
        moss_root(b, pts, [9.0 - 4.2 * i / 11 for i in range(12)], split=7)
        a2 = a + rng.choice((-1, 1)) * 0.25
        d2 = dist * 1.25
        wx, wy, _ = b.world(math.cos(a2) * d2, math.sin(a2) * d2, 0)
        q0, q2 = pts[6], (math.cos(a2) * d2, math.sin(a2) * d2, w.gz(wx, wy) - (z0 - 0.5) - 0.5)
        b.tube(bez(q0, ((q0[0] + q2[0]) / 2, (q0[1] + q2[1]) / 2, q0[2] * 1.05), q2, 8),
               [5.2 - 2.6 * i / 7 for i in range(8)], P["trunk_dark"], sides=6)
    for k in range(10):
        a = k * 2 * math.pi / 10 + rng.uniform(-0.3, 0.3)
        reach = rng.uniform(70, 120)
        zs, ze = H * 0.7, rng.uniform(245, 290)
        ex, ey = math.cos(a) * reach + 8, math.sin(a) * reach
        limb = bez((8, 4, zs), (ex * 0.5, ey * 0.5, (zs + ze) / 2 + 10), (ex, ey, ze), 6)
        b.tube(limb, [9, 8, 6.5, 5, 4, 3], P["trunk"], sides=8)
        tips = [(ex, ey, ze)]
        for t_ in range(4):
            base = limb[rng.randint(2, 4)]
            ta, tl = a + rng.uniform(-1, 1), rng.uniform(18, 34)
            tip = (base[0] + math.cos(ta) * tl, base[1] + math.sin(ta) * tl, base[2] + rng.uniform(0, 12))
            b.tube([base, ((base[0] + tip[0]) / 2, (base[1] + tip[1]) / 2, (base[2] + tip[2]) / 2 + 2), tip],
                   [2.4, 1.8, 1.2], P["trunk"], sides=5)
            tips.append(tip)
        for tip in tips:
            leaf_cluster(b, tip, 280.0, rng, n=7, spread=0.08, size=(0.04, 0.075))
        for v in range(3):
            vx, vy, vz = ex + rng.uniform(-8, 8), ey + rng.uniform(-8, 8), ze - 3
            L = rng.uniform(60, 120)
            b.tube([(vx + 1.2 * math.sin(i), vy, vz - L * i / 6) for i in range(7)], 0.5, P["leaf"][3], sides=4, caps=False)
    for k in range(6):
        leaf_cluster(b, (8 + rng.uniform(-30, 30), rng.uniform(-30, 30), 300), 280.0, rng, n=4, size=(0.08, 0.13))
    zp = 96.0
    steps = 92
    for k in range(steps):
        a = k * 0.205
        rr = 34.0
        b.box((9.0, 2.8, 0.8), (math.cos(a) * rr, math.sin(a) * rr, 4 + k * (zp - 4) / steps), P["wood_light"],
              rot=(0, 0, a + math.pi / 2))
        if k % 3 == 0:
            b.box((0.4, 0.4, 3.4), (math.cos(a) * (rr + 4.3), math.sin(a) * (rr + 4.3), 6 + k * (zp - 4) / steps), P["wood_dark"])
    b.sector(33, 47, 1.2, 0, 2 * math.pi, (0, 0, zp), P["wood"], n=36)
    b.torus(46.6, 0.4, (0, 0, zp + 2.6), P["wood_dark"], ns=36, nm=4)
    for k in range(20):
        a = k * 2 * math.pi / 20
        b.box((0.5, 0.5, 2.6), (math.cos(a) * 46.6, math.sin(a) * 46.6, zp + 1.9), P["wood_dark"])
    for k in range(4):
        a = k * math.pi / 2 + 0.3
        px, py = math.cos(a) * 41, math.sin(a) * 41
        b.cyl(4.8, 0.8, (px, py, zp + 1.0), P["paving"], n=12)
        b.cyl(0.4, 6, (px, py, zp + 4), P["white"], n=6)
        b.cone(5.6, 2.6, (px, py, zp + 8.2), P["roofs"][k % 5], n=10)
    number_plate(b, "1", (0, 27.5, 160), 1.57, 26.0)
    number_plate(b, "1", (0, -27.5, 160), -1.57, 26.0)
    for k in range(22):
        a = rng.uniform(0, 6.28)
        d = rng.uniform(34, 96)
        bubble(b, math.cos(a) * d, math.sin(a) * d, rng.uniform(20, 240), rng.uniform(3, 13), rng, glow=0.7)
    b.pop()


def house(w, b, x, y, yaw, wd, dp, floors, rng, stilts=False):
    """Casa con entramado, zócalo, tejas, postigos, jardineras, puerta con escalones y farol."""
    z0 = w.gz(x, y)
    fh = 5.0
    H = floors * fh
    wall, roof = rng.choice(P["walls"]), rng.choice(P["roofs"])
    trim = P["white"]
    shut = rng.choice(P["roofs"])
    b.push((x, y, z0), yaw)
    lift = 0.0
    if stilts:
        lift = 3.0
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.cyl(0.55, lift + 2.0, (sx * (wd / 2 - 1), sy * (dp / 2 - 1), lift / 2 - 0.5), P["wood_dark"], n=6)
        b.box((wd, 0.3, 0.3), (0, -dp / 2 + 1, lift - 0.8), P["wood_dark"], rot=(0, 0.35, 0))
    b.box((wd + 1.0, dp + 1.0, 1.1), (0, 0, lift + 0.25), P["rock"], rough=0.95)
    bz = lift + 0.8
    b.box((wd, dp, H), (0, 0, bz + H / 2), wall)
    b.box((wd + 0.3, dp + 0.3, 1.5), (0, 0, bz + 0.75), P["paving_dark"])
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box((0.5, 0.5, H), (sx * wd / 2, sy * dp / 2, bz + H / 2), P["wood_dark"])
    for f in range(1, floors + 1):
        b.box((wd + 0.4, dp + 0.4, 0.35), (0, 0, bz + f * fh), P["wood_dark"])
    hr = 3.6 + floors * 0.5
    b.gable(wd, dp, hr, (0, 0, bz + H), roof, over=0.9)
    th = math.atan2(hr, dp / 2 + 0.9)
    for side in (-1, 1):
        for r_ in range(1, 6):
            t = r_ / 6
            b.box((wd + 1.8, 0.22, 0.14), (0, side * (dp / 2 + 0.9) * (1 - t), bz + H + hr * t + 0.12), shade(roof),
                  rot=(-side * th, 0, 0))
    b.cyl(0.3, wd + 2.0, (0, 0, bz + H + hr + 0.1), P["wood_dark"], rot=(0, math.pi / 2, 0), n=6)
    nr = max(2, int(wd // 2.2))
    for k in range(nr + 1):
        px = -wd / 2 + k * wd / nr
        for side in (-1, 1):
            b.box((0.25, 0.25, 0.9), (px, side * (dp / 2 + 0.8), bz + H - 0.2), P["wood_dark"])
    dx = rng.uniform(-wd * 0.2, wd * 0.2)
    b.box((2.9, 0.4, 4.0), (dx, -dp / 2 - 0.1, bz + 2.0), P["wood_dark"])
    b.box((2.3, 0.45, 3.5), (dx, -dp / 2 - 0.15, bz + 1.8), P["wood"])
    b.ball(0.16, (dx + 0.8, -dp / 2 - 0.42, bz + 1.8), P["gold"], glow=0.4, rings=3, segs=5)
    b.box((3.6, 1.4, 0.35), (dx, -dp / 2 - 1.0, bz + 0.2), P["paving"])
    b.box((3.0, 0.9, 0.3), (dx, -dp / 2 - 1.7, bz - 0.1), P["paving"])
    b.ball(0.4, (dx + 2.0, -dp / 2 - 0.5, bz + 3.4), P["window"], glow=2.5, rings=3, segs=6)
    for sx in (-1, 1):
        b.cyl(0.55, 0.9, (dx + sx * 2.3, -dp / 2 - 1.5, bz + 0.45), P["roofs"][0], n=7, r1=0.4)
        b.ball(0.7, (dx + sx * 2.3, -dp / 2 - 1.5, bz + 1.2), rng.choice(P["leaf"]), rings=3, segs=6, noise=0.1)
    nwin = max(2, int(wd // 5))
    for f in range(floors):
        for k in range(nwin):
            wx = -wd / 2 + (k + 0.5) * wd / nwin
            zz = bz + f * fh + 3.0
            if f == 0 and abs(wx - dx) < 2.6:
                continue
            b.box((2.3, 0.3, 2.6), (wx, -dp / 2 - 0.08, zz), trim)
            b.box((1.7, 0.35, 2.0), (wx, -dp / 2 - 0.14, zz), P["window"], glow=1.3)
            b.box((0.12, 0.38, 2.0), (wx, -dp / 2 - 0.17, zz), trim)
            b.box((1.7, 0.38, 0.12), (wx, -dp / 2 - 0.17, zz), trim)
            for sx in (-1, 1):
                b.box((0.7, 0.2, 2.2), (wx + sx * 1.35, -dp / 2 - 0.2, zz), shut)
            b.box((2.4, 0.6, 0.5), (wx, -dp / 2 - 0.5, zz - 1.5), P["wood_dark"])
            for j in range(3):
                b.ball(0.32, (wx - 0.7 + j * 0.7, -dp / 2 - 0.55, zz - 1.1), rng.choice(P["coral"]), glow=0.4, rings=3, segs=5)
            b.box((1.7, 0.35, 2.0), (wx, dp / 2 + 0.1, zz), P["window"], glow=0.9)
        for sx in (-1, 1):
            b.box((0.35, 1.7, 2.0), (sx * (wd / 2 + 0.1), 0, bz + f * fh + 3.0), P["window"], glow=0.9)
    if floors > 1:
        b.box((wd * 0.5, 1.6, 0.35), (0, -dp / 2 - 0.9, bz + fh), P["wood"])
        for sx in (-1, 1):
            b.box((0.25, 0.25, 1.1), (sx * wd * 0.24, -dp / 2 - 1.6, bz + fh + 0.7), P["wood_dark"])
        b.box((wd * 0.5, 0.2, 0.2), (0, -dp / 2 - 1.6, bz + fh + 1.3), P["wood_dark"])
        d_x = rng.uniform(-wd * 0.25, wd * 0.25)
        b.box((3.0, 2.2, 2.4), (d_x, -dp / 4, bz + H + hr * 0.45), wall)
        b.gable(3.0, 2.2, 1.6, (d_x, -dp / 4, bz + H + hr * 0.45 + 1.2), roof, over=0.4, rot=(0, 0, math.pi / 2))
        b.box((1.2, 0.3, 1.4), (d_x, -dp / 4 - 1.2, bz + H + hr * 0.45), P["window"], glow=1.2)
    if rng.random() < 0.7:
        b.box((1.5, 1.5, 3.4), (wd * 0.28, dp * 0.18, bz + H + hr + 1.4), P["rock_dark"])
        b.box((1.9, 1.9, 0.35), (wd * 0.28, dp * 0.18, bz + H + hr + 3.2), P["rock"])
    b.cyl(0.14, H, (wd / 2 + 0.3, -dp / 2 + 0.3, bz + H / 2), P["iron"], n=5)
    b.pop()


def stall(w, b, x, y, yaw, rng):
    z0 = w.gz(x, y)
    b.push((x, y, z0), yaw)
    b.box((6, 2.2, 2.2), (0, 0, 1.1), P["wood"])
    b.box((6.4, 2.6, 0.3), (0, 0, 2.3), P["wood_dark"])
    for sx in (-2.8, 2.8):
        b.box((0.35, 0.35, 5.2), (sx, -0.9, 2.6), P["wood_dark"])
        b.box((0.35, 0.35, 5.2), (sx, 1.0, 2.6), P["wood_dark"])
    for k in range(6):
        b.box((1.0, 3.4, 0.22), (-2.5 + k, -0.3, 5.5), P["canvas"][k % 2], rot=(math.radians(-14), 0, 0))
    for k in range(6):
        b.box((1.0, 0.1, 0.9), (-2.5 + k, -2.1, 4.9), P["canvas"][k % 2])
    b.box((4, 0.2, 0.9), (0, -1.35, 3.4), P["wood_light"])
    for k in range(4):
        col = rng.choice(P["coral"])
        b.box((1.1, 1.1, 0.8), (-2.1 + k * 1.4, 0.2, 2.8), P["wood_dark"])
        for j in range(4):
            b.ball(0.32, (-2.4 + k * 1.4 + (j % 2) * 0.5, 0.0 + (j // 2) * 0.5, 3.3), col, rings=3, segs=5)
    b.ball(0.4, (-2.6, -1.2, 4.5), P["window"], glow=2.4, rings=3, segs=6)
    b.ball(0.4, (2.6, -1.2, 4.5), P["window"], glow=2.4, rings=3, segs=6)
    crate(b, 4.2, 0.5, 0.0, 1.8, 0.3)
    b.pop()


def _draw_road(w, b, pts, width):
    top = [(x, y, w.gz(x, y) + 0.22) for x, y in pts]
    b.ribbon(top, width, P["paving"], thick=0.5, rough=0.95)
    b.ribbon([(x, y, z + 0.04) for x, y, z in top], width * 0.55, P["paving2"], thick=0.2, rough=0.95)
    n = len(top)
    for side in (-1, 1):
        edge = []
        for i in range(n):
            a, c = top[max(0, i - 1)], top[min(n - 1, i + 1)]
            dx, dy = c[0] - a[0], c[1] - a[1]
            L = math.hypot(dx, dy) or 1.0
            edge.append((top[i][0] - dy / L * side * (width / 2), top[i][1] + dx / L * side * (width / 2), top[i][2] + 0.2))
        b.ribbon(edge, 0.7, P["white"], thick=0.5)
    for i in range(2, n - 2, 2):
        a, c = top[i - 1], top[i + 1]
        yaw = math.atan2(c[1] - a[1], c[0] - a[0])
        b.box((0.16, width * 0.96, 0.08), (top[i][0], top[i][1], top[i][2] + 0.28), P["paving_dark"], rot=(0, 0, yaw))


def _ship_detail(b, secs, n, length, beam, Hh, rng):
    for side in (-1, 1):
        pts = []
        for i in range(n):
            t = i / (n - 1)
            hb = beam / 2 * math.sin(math.pi * (0.05 + 0.9 * t)) ** 0.55 * 0.98
            pts.append((-length / 2 + t * length, side * hb, Hh * (0.9 + 0.5 * t ** 3) + 1.5))
        b.tube(pts, 0.18, P["wood_light"], sides=4)
        for q in pts:
            b.box((0.2, 0.2, 1.5), (q[0], q[1], q[2] - 0.75), P["wood_dark"])
    for kk in (1, 2, 4, 5):
        b.tube([secs[i][kk] for i in range(n)], 0.2, P["wood_dark"], sides=4)
    for k_, mx in enumerate((-length * 0.1, length * 0.18)):
        mh = length * (0.55 if k_ == 0 else 0.45)
        top = (mx, 0, Hh + mh)
        for tgt in ((mx, beam * 0.45, Hh + 1.2), (mx, -beam * 0.45, Hh + 1.2), (length * 0.5, 0, Hh * 1.6),
                    (-length * 0.5, 0, Hh * 1.4)):
            b.tube([top, tgt], 0.08, P["wood_dark"], sides=3, caps=False)
        b.box((3.0, 0.1, 1.8), (mx + 1.6, 0, Hh + mh - 1.0), P["coral"][k_ % 5], glow=0.3)
    for k in range(4):
        b.box((0.4, 0.3, 0.8), (-length * 0.3 - length * 0.08 + k * length * 0.055, -beam * 0.31 - 0.05, Hh * 1.6), P["window"], glow=1.5)
    b.ball(0.5, (length * 0.48, 0, Hh * 1.4), P["window"], glow=2.5, rings=3, segs=6)


def build_detalle(w):
    """Vegetación y objetos de suelo: hierba, helechos, setas, troncos, guijarros, juncos, nenúfares, botes."""
    b = B(w, "DetalleSuelo")
    rng = random.Random(SEED + 171)
    n_t = int(650 * DETAIL * DENSITY)
    cnt = tries = 0
    while cnt < n_t and tries < n_t * 5:
        tries += 1
        x, y = rng.uniform(-400, 400), rng.uniform(-400, 400)
        if not land_ok(x, y, 3, 0.0) or not w.occ.free(x, y, 1.5):
            continue
        z = w.gz(x, y)
        col = rng.choice(P["grass"])
        for k in range(rng.randint(3, 5)):
            a, hh = rng.uniform(0, 6.28), rng.uniform(0.9, 1.8)
            b.cone(0.22, hh, (x + math.cos(a) * 0.5, y + math.sin(a) * 0.5, z + hh / 2), col,
                   rot=(rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), 0), n=4)
        cnt += 1
    for gx, gy, gh in w.groves:
        for k in range(5):
            a = rng.uniform(0, 6.28)
            d = gh * rng.uniform(0.18, 0.28)
            fx, fy = gx + math.cos(a) * d, gy + math.sin(a) * d
            if not land_ok(fx, fy, 3, -0.5):
                continue
            fz = w.gz(fx, fy)
            for j in range(7):
                aa = j * 2 * math.pi / 7
                b.box((3.4, 0.8, 0.12), (fx + math.cos(aa) * 1.5, fy + math.sin(aa) * 1.5, fz + 0.9), rng.choice(P["leaf"]),
                      rot=(0, -0.55, aa))
        for k in range(2):
            a = rng.uniform(0, 6.28)
            d = gh * rng.uniform(0.1, 0.2)
            mx, my = gx + math.cos(a) * d, gy + math.sin(a) * d
            mz = w.gz(mx, my)
            for j in range(3):
                ox, oy = rng.uniform(-1, 1), rng.uniform(-1, 1)
                hh = rng.uniform(0.6, 1.4)
                b.cyl(0.18, hh, (mx + ox, my + oy, mz + hh / 2), P["white"], n=5)
                b.ball(0.55, (mx + ox, my + oy, mz + hh), rng.choice(P["coral"]), hemi=True, rings=4, segs=7)
    for k in range(int(26 * DENSITY)):
        x, y = rng.uniform(-380, 380), rng.uniform(-380, 380)
        if not land_ok(x, y, 5, 0.0) or not w.occ.free(x, y, 6):
            continue
        z = w.gz(x, y)
        yaw = rng.uniform(0, 6.28)
        if k % 3:
            L, r_ = rng.uniform(6, 12), rng.uniform(0.8, 1.4)
            b.cyl(r_, L, (x, y, z + r_), P["trunk_dark"], rot=(0, math.pi / 2, yaw), n=8)
            b.cyl(r_ * 0.9, 0.2, (x + math.cos(yaw) * L / 2, y + math.sin(yaw) * L / 2, z + r_), P["wood_light"], rot=(0, math.pi / 2, yaw), n=8)
        else:
            b.cyl(1.3, 1.6, (x, y, z + 0.8), P["trunk_dark"], n=8)
            b.cyl(1.15, 0.12, (x, y, z + 1.65), P["wood_light"], n=8)
        w.occ.add(x, y, 4)
    for k in range(int(80 * DENSITY)):
        x, y = rng.uniform(-400, 400), rng.uniform(-400, 400)
        if land_ok(x, y, 4, 0.0) and w.occ.free(x, y, 1.5):
            rock(b, x, y, rng.uniform(0.4, 1.0), rng)
    # juncos en las orillas de los canales y del anillo
    shore = []
    for a in range(0, 360, 4):
        r_, th = RING_R, math.radians(a)
        for off in (-(RING_W / 2 + 1.2), RING_W / 2 + 1.2):
            shore.append(((r_ + off) * math.cos(th), (r_ + off) * math.sin(th)))
    for pts, wd in CANALS.values():
        for i in range(0, len(pts) - 1, 2):
            ax, ay = pts[i]
            bx, by = pts[i + 1]
            L = math.hypot(bx - ax, by - ay) or 1.0
            nx, ny = -(by - ay) / L, (bx - ax) / L
            for side in (-1, 1):
                shore.append((ax + nx * side * (wd / 2 + 1.2), ay + ny * side * (wd / 2 + 1.2)))
    reed = (150, 164, 88)
    for sx, sy in []:
        if water_s(sx, sy) < -1.0 or water_s(sx, sy) > 6 or outline_r(math.atan2(sy, sx)) - math.hypot(sx, sy) < 10:
            continue
        if rng.random() < 0.55:
            continue
        z = w.gz(sx, sy)
        for k in range(rng.randint(4, 6)):
            ox, oy = rng.uniform(-1.5, 1.5), rng.uniform(-1.5, 1.5)
            hh = rng.uniform(3.5, 7.0)
            b.cone(0.16, hh, (sx + ox, sy + oy, z + hh / 2), reed, rot=(rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), 0), n=4)
            if k % 2:
                b.ball(0.28, (sx + ox, sy + oy, z + hh), P["trunk_dark"], scale=(1, 1, 2.4), rings=3, segs=5)
    # nenúfares y botes de remos
    for k in range(0):
        a = rng.uniform(0, 6.28)
        d = RING_R + rng.uniform(-9, 9)
        x, y = math.cos(a) * d, math.sin(a) * d
        r_ = rng.uniform(0.9, 1.7)
        b.cyl(r_, 0.08, (x, y, WATER_Z + 0.12), (66, 128, 70), n=8)
        if k % 4 == 0:
            b.ball(0.4, (x, y, WATER_Z + 0.4), rng.choice(P["coral"]), glow=0.5, rings=3, segs=5)
    for k in range(2):
        a = rng.uniform(0, 6.28)
        d = RING_R + rng.uniform(-6, 6)
        x, y = math.cos(a) * d, math.sin(a) * d
        b.push((x, y, WATER_Z + 0.4), a + math.pi / 2)
        b.ball(1.0, (0, 0, 0), P["wood"], scale=(3.4, 1.25, 0.55), rings=4, segs=10)
        for sx in (-1, 1):
            b.box((0.2, 1.8, 0.15), (sx * 0.8, 0, 0.5), P["wood_light"])
            b.tube([(sx * 0.8, -0.5, 0.7), (sx * 0.8, -2.2, 0.0)], 0.07, P["wood_dark"], sides=3, caps=False)
        b.pop()
    return cnt


# ======================================================================
# SENDEROS ENTRE MANGLARES (caminos de madera y tierra que conectan las zonas)
# ======================================================================
TRAILS = [
    [(0, 0), (-120, 40), (-230, 120), (-240, 260)],
    [(0, 0), (-120, -40), (-230, -120), (-240, -260)],
    [(0, 0), (60, 170), (60, 300), (60, 430)],
    [(0, 0), (170, 60), (300, 120), (390, 330)],
    [(0, 0), (260, -150), (380, -200), (460, -180)],
    [(0, 0), (-60, -200), (-40, -330), (-30, -460)],
    [(-230, 260), (-330, 80), (-440, 0)],
    [(-230, -260), (-330, -80), (-440, 0)],
]


def build_senderos(w):
    b = B(w, "Senderos")
    cnt = 0
    for pts in TRAILS:
        line = catmull([(p[0], p[1]) for p in pts], 10)
        samples = []
        for i in range(len(line) - 1):
            ax, ay = line[i]
            bx, by = line[i + 1]
            L = math.hypot(bx - ax, by - ay)
            n = max(1, int(L / 3.0))
            for k in range(n):
                samples.append((ax + (bx - ax) * k / n, ay + (by - ay) * k / n))
        samples.append(line[-1])
        run = []
        for x, y in samples:
            if land_ok(x, y, 1.5, -2.0):
                run.append((x, y))
            else:
                if len(run) > 3:
                    _draw_trail(w, b, run)
                    cnt += 1
                run = []
        if len(run) > 3:
            _draw_trail(w, b, run)
            cnt += 1
    return cnt


def _draw_trail(w, b, pts):
    top = [(x, y, w.gz(x, y) + 0.15) for x, y in pts]
    b.ribbon(top, 3.2, P["dirt"], thick=0.3, rough=1.0)
    b.ribbon([(x, y, z + 0.02) for x, y, z in top], 1.6, P["sand"], thick=0.1, rough=1.0)
    for i in range(0, len(top), 4):
        x, y, z = top[i]
        if w.occ.free(x, y, 2.0):
            b.ball(0.45, (x + 0.8, y - 0.6, z + 0.2), P["rock_dark"], scale=(1.2, 1, 0.6), rings=3, segs=5, noise=0.2, seed=i)
            w.occ.add(x, y, 1.5)

# ======================================================================
# BASE DE LA MARINA (v7): fortaleza con murallas almenadas, torres y puerta
# ======================================================================
def build_marina(w):
    b = B(w, "BaseMarina")
    x, y = MARINA
    z = w.gz(x, y)
    W_, D_, WH = 124.0, 92.0, 16.0
    b.push((x, y, z), 0.0)
    b.box((W_ + 8, D_ + 8, 1.2), (0, 0, 0.6), P["paving_dark"])
    b.box((W_ - 6, D_ - 6, 0.4), (0, 0, 1.25), P["paving"])

    def wall_run(length, along_x, off, gap=None, gap_w=0.0):
        for k in range(int(length // 6) + 1):
            t = -length / 2 + k * 6
            if gap is not None and abs(t - gap) < gap_w / 2:
                continue
            if along_x:
                b.box((6.0, 3.0, WH), (t, off, WH / 2 + 1.2), P["marine_light"])
                if k % 2 == 0:
                    b.box((2.4, 3.2, 2.4), (t, off, WH + 2.4), P["marine_light"])
            else:
                b.box((3.0, 6.0, WH), (off, t, WH / 2 + 1.2), P["marine_light"])
                if k % 2 == 0:
                    b.box((3.2, 2.4, 2.4), (off, t, WH + 2.4), P["marine_light"])

    wall_run(W_, True, D_ / 2, gap=0.0, gap_w=16.0)
    wall_run(W_, True, -D_ / 2)
    wall_run(D_, False, W_ / 2)
    wall_run(D_, False, -W_ / 2)

    # puerta principal (norte) con pilares y dintel
    for sx in (-1, 1):
        b.box((4.0, 4.0, WH + 5.0), (sx * 9.0, D_ / 2, (WH + 5.0) / 2 + 1.2), P["white"])
        b.ball(1.6, (sx * 9.0, D_ / 2, WH + 6.5), P["gold"], glow=1.0, rings=4, segs=7)
    b.box((22.0, 4.2, 3.4), (0, D_ / 2, WH + 3.2), P["marine"])
    b.box((6.0, 0.6, 3.0), (0, D_ / 2 + 2.1, WH + 3.2), P["gold"], glow=0.8)

    # cuatro torres de esquina con banda, tejado cónico y bandera
    for sx in (-1, 1):
        for sy in (-1, 1):
            tx, ty = sx * W_ / 2, sy * D_ / 2
            b.cyl(8.2, 34, (tx, ty, 18.2), P["marine_light"], n=16)
            b.torus(8.5, 0.6, (tx, ty, 24.0), P["marine"], ns=20, nm=4)
            b.cone(9.4, 13, (tx, ty, 34.2 + 6.5), P["marine"], n=16)
            b.cyl(0.3, 9, (tx, ty, 52.2 + 4.5), P["wood_dark"], n=5)
            b.box((4.6, 0.2, 2.6), (tx + 2.4, ty, 56.0), P["red"])
            b.box((0.5, 1.8, 3.6), (tx + sx * 8.25, ty, 22.0), P["window"], glow=1.2)
            b.box((0.5, 1.8, 3.6), (tx, ty + sy * 8.25, 22.0), P["window"], glow=1.2)

    # torre del homenaje (fondo, centro) con tejado a dos aguas
    kx, ky = 0.0, -D_ / 2 + 20
    b.box((44.0, 28.0, 30.0), (kx, ky, 16.2), P["marine_light"])
    b.gable(44.0, 28.0, 14.0, (kx, ky, 31.2), P["marine"], over=1.5)
    for k in range(5):
        b.box((2.2, 0.4, 3.4), (kx - 16 + k * 8, ky - 14.1, 20.0), P["window"], glow=1.4)
    b.box((6.0, 0.6, 9.0), (kx, ky - 14.2, 5.7), P["wood_dark"])
    b.cyl(0.35, 10, (kx, ky, 49.0), P["wood_dark"], n=5)
    b.box((4.2, 0.2, 2.4), (kx + 2.2, ky, 52.5), P["gold"], glow=0.6)

    # patio: maniquíes de entrenamiento y dos cañones
    for k in range(4):
        dx = -30 + k * 20
        b.cyl(0.25, 5, (dx, 8, 3.5), P["wood_dark"], n=5)
        b.cyl(1.4, 0.4, (dx, 8, 5.4), P["red"], rot=(math.pi / 2, 0, 0), n=12)
    for sx in (-38, 38):
        b.cyl(1.6, 5.2, (sx, 0, 3.6), P["iron"], rot=(0, 1.35, 0), n=10)
    b.pop()
    w.occ.add(x, y, 78)


def main():
    import time
    t0 = time.time()
    root = setup_scene("Sabaody v2")
    w = World(SEED)
    w.root = root
    w.groves = []
    w.nextno = 2
    stats = {}
    stats["celdas_terreno"] = build_terrain(w)
    for cx, cy, r in CLAIMS:
        pass
    build_roads(w)
    build_puerto(w)
    build_mercado(w)
    build_gran_manglar(w)
    build_parque(w)
    build_subastas(w)
    build_marina(w)
    build_coliseo(w)
    build_gruta(w)
    stats["manglares"] = build_manglares(w)
    build_distrito_raices(w)
    stats["costa"] = build_costa(w)
    stats["flora"] = build_flora(w)
    build_domo(w)
    stats['columnas_burbujas'] = build_burbujas(w)
    stats['mechones'] = build_detalle(w)
    stats['senderos'] = build_senderos(w)
    build_cascadas(w)
    topz = w.gz(*TOWER) + 3.0 + RETO_STEPS * 3.2 + 10
    build_gameplay(w, topz)
    build_escondites(w)
    build_environment(w)
    stats["triangulos"] = w.flush()
    stats["segundos"] = round(time.time() - t0, 1)
    print("[sabaody_v2] %s" % stats)
    export_all(w, stats)
    return w


DENSITY = 0.4

if __name__ == "__main__":
    main()

"""ARABASTA v50 - Arenal Carmesi / Alubarna (Blender 5.x, 1 unidad = 1 stud).

Script autonomo: construye SOLO la isla de Arabasta (sin mar, sin isla central del hub).
No reinicia la escena: solo borra la coleccion "Arabasta_v50" anterior.

Convenciones del hub (los Empties se importan igual que antes):
  Marcador_Arabasta_<JEFE|FLECHA|RETO|PUZZLE|SECRETO|RAZA>, Jefe_Arena,
  Spawn_Mob_<tag>_<k>, ZonaSegura_<nombre>, Sala_Secreta_<nombre>,
  Entrada_Alubarna, Spawn_Barco.
Local: +X hacia fuera de la isla, el barco llega por -X (puerto de Nanohana).

Mapa (radio ~420 studs):
  Oeste  : Puerto de Nanohana y la Ruta de las Caravanas por el canon seco.
  Centro : Alubarna, ciudad amurallada en terrazas, con el Gran Palacio al este.
  NO     : Oasis de Yuba con zoco y caravana.   SO: ruinas de Erumalu.
  Sur    : Rain Dinners (casino de Crocodile) y su estatua.
  SE     : Tumba Real (piramide con Poneglyph) y la Arena Carmesi (jefe de Arena).
  Norte  : Jardines Reales, torres de roca y remolino de arena.

Uso: Blender > Scripting > Open > arabasta_v50.py > Run Script.
"""

import math
import random

try:
    import bpy
except ImportError:  # permite probar la geometria fuera de Blender
    bpy = None

# ----------------------------------------------------------------------------
# CONFIGURACION
# ----------------------------------------------------------------------------
SEED = 5
ROOT_NAME = "Arabasta_v50"
LABEL = "Arabasta"
BASE_Z = -30.0          # fondo de la isla (la isla flota, sin mar)
COAST_R = 410.0         # radio medio de la costa
GRID = 6.0              # resolucion del terreno (studs)
TILE = 160.0            # las mallas se parten en losetas
MAX_TRIS = 14000        # tope de triangulos por malla (limite de Roblox)
DENSITY = 1.0           # 0.5 liviano | 1.0 normal | 1.4 detallado
PREVIEW_LIGHT = True    # anade un sol y un cielo suave para ver la isla

TAU = 2.0 * math.pi
RNG = random.Random(SEED)

# ----------------------------------------------------------------------------
# MATERIALES (nombre -> rgb 0-255, rugosidad, brillo)
# ----------------------------------------------------------------------------
PAL = {
    "sand_a": ((232, 190, 124), 0.95, 0.0),
    "sand_b": ((222, 172, 106), 0.95, 0.0),
    "sand_c": ((242, 210, 152), 0.95, 0.0),
    "sand_red": ((204, 120, 78), 0.95, 0.0),
    "sand_crimson": ((186, 92, 66), 0.95, 0.0),
    "sand_dark": ((160, 100, 64), 0.95, 0.0),
    "rock": ((178, 120, 78), 0.95, 0.0),
    "rock_dark": ((124, 80, 58), 0.95, 0.0),
    "rock_light": ((218, 164, 114), 0.95, 0.0),
    "stone": ((246, 238, 218), 0.8, 0.0),
    "plaster": ((240, 226, 196), 0.85, 0.0),
    "plaster_warm": ((232, 204, 160), 0.85, 0.0),
    "plaster_rose": ((226, 178, 148), 0.85, 0.0),
    "brass": ((214, 168, 70), 0.4, 0.12),
    "gold": ((238, 192, 62), 0.3, 0.35),
    "azure": ((46, 134, 198), 0.35, 0.0),
    "turquoise": ((58, 190, 186), 0.35, 0.0),
    "red": ((184, 54, 62), 0.7, 0.0),
    "cloth": ((236, 224, 200), 0.9, 0.0),
    "wood": ((122, 84, 52), 0.9, 0.0),
    "wood_dark": ((82, 56, 40), 0.9, 0.0),
    "leaf": ((62, 150, 72), 0.8, 0.0),
    "leaf_dark": ((44, 114, 60), 0.8, 0.0),
    "grass": ((112, 170, 84), 0.9, 0.0),
    "water": ((66, 176, 208), 0.1, 0.25),
    "paving": ((220, 198, 154), 0.9, 0.0),
    "road": ((192, 152, 106), 0.95, 0.0),
    "window": ((52, 62, 86), 0.5, 0.0),
    "black": ((34, 32, 40), 0.6, 0.0),
    "glow": ((130, 214, 244), 0.3, 1.3),
    "fire": ((255, 170, 70), 0.5, 1.4),
    "camel": ((198, 152, 98), 0.9, 0.0),
    "cactus": ((84, 150, 86), 0.85, 0.0),
    "bone": ((236, 228, 206), 0.9, 0.0),
    "poneglyph": ((52, 96, 196), 0.3, 0.25),
    "glyph": ((22, 44, 120), 0.4, 0.0),
    "dome_green": ((70, 160, 116), 0.35, 0.0),
    "dome_pink": ((214, 128, 156), 0.35, 0.0),
}


def _clamp(v, a, b):
    return a if v < a else b if v > b else v


def _lerp(a, b, t):
    return a + (b - a) * t


def smooth(a, b, x):
    """smoothstep(a, b, x); admite a > b (curva invertida)."""
    if a == b:
        return 1.0 if x >= a else 0.0
    t = _clamp((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# ----------------------------------------------------------------------------
# RUIDO DE VALOR
# ----------------------------------------------------------------------------
def _hash(ix, iy, s):
    n = (ix * 374761393 + iy * 668265263 + s * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def vnoise(x, y, s=0):
    ix, iy = math.floor(x), math.floor(y)
    fx, fy = x - ix, y - iy
    fx = fx * fx * (3.0 - 2.0 * fx)
    fy = fy * fy * (3.0 - 2.0 * fy)
    a = _hash(ix, iy, s)
    b = _hash(ix + 1, iy, s)
    c = _hash(ix, iy + 1, s)
    d = _hash(ix + 1, iy + 1, s)
    return _lerp(_lerp(a, b, fx), _lerp(c, d, fx), fy)


def fbm(x, y, s=0, octaves=4):
    amp, freq, tot, norm = 1.0, 1.0, 0.0, 0.0
    for o in range(octaves):
        tot += amp * vnoise(x * freq, y * freq, s + o * 17)
        norm += amp
        amp *= 0.5
        freq *= 2.0
    return tot / norm


# ----------------------------------------------------------------------------
# GEOMETRIA: acumulador de caras por material
# ----------------------------------------------------------------------------
class Geo:
    def __init__(self):
        self.faces = {}   # mat -> lista de caras (tuplas de 3 o 4 puntos)

    def add(self, mat, pts):
        self.faces.setdefault(mat, []).append(tuple(pts))

    def tri_count(self):
        return sum(len(f) - 2 for fl in self.faces.values() for f in fl)


G = Geo()
VAULT = [0.0, 0.0, 0.0]   # (x, y, z) de la sala secreta, rellenado al construir


def face(mat, *pts):
    G.add(mat, pts)


def dface(mat, *pts):
    """Cara de doble cara (follaje, telas, planos finos)."""
    G.add(mat, pts)
    G.add(mat, tuple(reversed(pts)))


def _xf(px, py, pz, cx, cy, cz, yaw, pitch=0.0, roll=0.0):
    """Gira (pitch en Y, roll en X, yaw en Z) un punto local y lo traslada."""
    if pitch:
        c, s = math.cos(pitch), math.sin(pitch)
        px, pz = px * c + pz * s, -px * s + pz * c
    if roll:
        c, s = math.cos(roll), math.sin(roll)
        py, pz = py * c - pz * s, py * s + pz * c
    if yaw:
        c, s = math.cos(yaw), math.sin(yaw)
        px, py = px * c - py * s, px * s + py * c
    return (px + cx, py + cy, pz + cz)


def box(mat, cx, cy, z0, sx, sy, sz, yaw=0.0, pitch=0.0, roll=0.0, bottom=False, zc=None):
    """Caja de tamano (sx, sy, sz) con base en z0 (o centrada en zc), centrada en (cx, cy)."""
    hx, hy = sx / 2.0, sy / 2.0
    if zc is not None:
        z0 = zc - sz / 2.0
    cz = z0 + sz / 2.0
    hz = sz / 2.0

    def P(x, y, z):
        return _xf(x, y, z, cx, cy, cz, yaw, pitch, roll)
    face(mat, P(-hx, -hy, hz), P(hx, -hy, hz), P(hx, hy, hz), P(-hx, hy, hz))                 # +z
    face(mat, P(-hx, -hy, -hz), P(hx, -hy, -hz), P(hx, -hy, hz), P(-hx, -hy, hz))             # -y
    face(mat, P(hx, hy, -hz), P(-hx, hy, -hz), P(-hx, hy, hz), P(hx, hy, hz))                 # +y
    face(mat, P(-hx, hy, -hz), P(-hx, -hy, -hz), P(-hx, -hy, hz), P(-hx, hy, hz))             # -x
    face(mat, P(hx, -hy, -hz), P(hx, hy, -hz), P(hx, hy, hz), P(hx, -hy, hz))                 # +x
    if bottom:
        face(mat, P(-hx, -hy, -hz), P(-hx, hy, -hz), P(hx, hy, -hz), P(hx, -hy, -hz))         # -z


def box_bar(mat, p0, p1, w, h, bottom=False):
    """Viga/pared entre dos puntos (x, y, z) con seccion w (ancho) x h (alto en z)."""
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    length = math.sqrt(dx * dx + dy * dy + dz * dz)
    if length < 1e-6:
        return
    yaw = math.atan2(dy, dx)
    horiz = math.hypot(dx, dy)
    pitch = -math.atan2(dz, horiz)
    mx, my, mz = (p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0, (p0[2] + p1[2]) / 2.0
    box(mat, mx, my, 0.0, length, w, h, yaw=yaw, pitch=pitch, bottom=bottom, zc=mz)


def cyl(mat, cx, cy, z0, r0, h, seg=12, r1=None, cap_top=True, cap_bottom=False, yaw=0.0):
    """Cilindro/tronco de cono con base en z0. r1 = radio superior (por defecto r0)."""
    if r1 is None:
        r1 = r0
    seg = max(3, int(seg))
    z1 = z0 + h
    bots, tops = [], []
    for i in range(seg):
        a = yaw + TAU * i / seg
        bots.append((cx + r0 * math.cos(a), cy + r0 * math.sin(a), z0))
        tops.append((cx + r1 * math.cos(a), cy + r1 * math.sin(a), z1))
    for i in range(seg):
        j = (i + 1) % seg
        if r1 < 1e-6:
            face(mat, bots[i], bots[j], (cx, cy, z1))
        else:
            face(mat, bots[i], bots[j], tops[j], tops[i])
    if cap_top and r1 > 1e-6:
        for i in range(seg):
            j = (i + 1) % seg
            face(mat, (cx, cy, z1), tops[i], tops[j])
    if cap_bottom:
        for i in range(seg):
            j = (i + 1) % seg
            face(mat, (cx, cy, z0), bots[j], bots[i])


def cone(mat, cx, cy, z0, r, h, seg=10, cap_bottom=False):
    cyl(mat, cx, cy, z0, r, h, seg=seg, r1=0.0, cap_top=False, cap_bottom=cap_bottom)


def dome(mat, cx, cy, z0, r, sz=1.0, seg=16, rings=5, cap_bottom=False):
    """Semiesfera; sz estira la altura. La base queda en z0."""
    seg = max(4, int(seg))
    rings = max(2, int(rings))
    prev = None
    for j in range(rings + 1):
        phi = (math.pi / 2.0) * j / rings
        rr = r * math.cos(phi)
        zz = z0 + sz * r * math.sin(phi)
        if j == rings:
            rr = 0.0
        ring = [(cx + rr * math.cos(TAU * i / seg), cy + rr * math.sin(TAU * i / seg), zz) for i in range(seg)]
        if prev is not None:
            for i in range(seg):
                k = (i + 1) % seg
                if j == rings:
                    face(mat, prev[i], prev[k], (cx, cy, zz))
                else:
                    face(mat, prev[i], prev[k], ring[k], ring[i])
        prev = ring
    if cap_bottom:
        for i in range(seg):
            k = (i + 1) % seg
            a0, a1 = TAU * i / seg, TAU * k / seg
            face(mat, (cx, cy, z0), (cx + r * math.cos(a1), cy + r * math.sin(a1), z0),
                 (cx + r * math.cos(a0), cy + r * math.sin(a0), z0))


def onion(mat, cx, cy, z0, r, h, seg=14):
    """Cupula bulbosa (cebolla): se ensancha y se cierra en punta."""
    prof = [(0.86, 0.0), (1.0, 0.22), (0.96, 0.42), (0.62, 0.66), (0.28, 0.86), (0.0, 1.0)]
    prev = None
    for k, (rf, hf) in enumerate(prof):
        rr = r * rf
        zz = z0 + h * hf
        ring = [(cx + rr * math.cos(TAU * i / seg), cy + rr * math.sin(TAU * i / seg), zz) for i in range(seg)]
        if prev is not None:
            for i in range(seg):
                j = (i + 1) % seg
                if rf == 0.0:
                    face(mat, prev[i], prev[j], (cx, cy, zz))
                else:
                    face(mat, prev[i], prev[j], ring[j], ring[i])
        prev = ring


def extrude(mat_side, mat_top, pts, z0, z1, center=None, bottom=False):
    """Prisma sobre un poligono estrellado en sentido antihorario; z0 -> z1."""
    n = len(pts)
    if center is None:
        center = (sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        face(mat_side, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1))
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        face(mat_top, (center[0], center[1], z1), (a[0], a[1], z1), (b[0], b[1], z1))
        if bottom:
            face(mat_side, (center[0], center[1], z0), (b[0], b[1], z0), (a[0], a[1], z0))


def blob_poly(cx, cy, rx, ry, n, seed, jitter=0.25, yaw=0.0):
    """Poligono irregular antihorario alrededor de (cx, cy)."""
    r = random.Random(seed)
    pts = []
    for i in range(n):
        a = TAU * i / n
        k = 1.0 + (r.random() * 2.0 - 1.0) * jitter
        x, y = rx * k * math.cos(a), ry * k * math.sin(a)
        c, s = math.cos(yaw), math.sin(yaw)
        pts.append((cx + x * c - y * s, cy + x * s + y * c))
    return pts


_ICO_T = (1.0 + math.sqrt(5.0)) / 2.0
_ICO_V = [(-1, _ICO_T, 0), (1, _ICO_T, 0), (-1, -_ICO_T, 0), (1, -_ICO_T, 0),
          (0, -1, _ICO_T), (0, 1, _ICO_T), (0, -1, -_ICO_T), (0, 1, -_ICO_T),
          (_ICO_T, 0, -1), (_ICO_T, 0, 1), (-_ICO_T, 0, -1), (-_ICO_T, 0, 1)]
_ICO_F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4),
          (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8),
          (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]


def _norm(v):
    m = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return (v[0] / m, v[1] / m, v[2] / m)


def rock(mat, cx, cy, zc, r, seed, sx=1.0, sy=1.0, sz=0.7, sub=1, jit=0.28, mat_top=None):
    """Roca de bajo poligono (icosfera deformada). zc = centro; sz aplasta."""
    rr = random.Random(seed)
    verts = [_norm(v) for v in _ICO_V]
    tris = list(_ICO_F)
    for _ in range(sub):
        cache = {}
        new = []

        def mid(i, j):
            key = (min(i, j), max(i, j))
            if key not in cache:
                a, b = verts[i], verts[j]
                verts.append(_norm(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2)))
                cache[key] = len(verts) - 1
            return cache[key]
        for a, b, c in tris:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            new += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        tris = new
    disp = [1.0 + (rr.random() * 2.0 - 1.0) * jit for _ in verts]
    pts = [(cx + v[0] * r * sx * d, cy + v[1] * r * sy * d, zc + v[2] * r * sz * d) for v, d in zip(verts, disp)]
    for a, b, c in tris:
        top = (pts[a][2] + pts[b][2] + pts[c][2]) / 3.0 > zc + r * sz * 0.25
        face(mat_top if (mat_top and top) else mat, pts[a], pts[b], pts[c])


# ----------------------------------------------------------------------------
# VOLCADO A BLENDER (mallas por loseta y material)
# ----------------------------------------------------------------------------
def _lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


_MATS = {}


def get_material(name):
    if name in _MATS:
        return _MATS[name]
    rgb, rough, glow = PAL[name]
    mat = bpy.data.materials.new("Arab_" + name)
    mat.diffuse_color = (_lin(rgb[0]), _lin(rgb[1]), _lin(rgb[2]), 1.0)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (_lin(rgb[0]), _lin(rgb[1]), _lin(rgb[2]), 1.0)
        bsdf.inputs["Roughness"].default_value = rough
        if glow > 0:
            for key in ("Emission Color", "Emission"):
                if key in bsdf.inputs:
                    bsdf.inputs[key].default_value = (_lin(rgb[0]), _lin(rgb[1]), _lin(rgb[2]), 1.0)
                    break
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = glow
    _MATS[name] = mat
    return mat


def flush(coll):
    """Convierte las caras acumuladas en objetos: una malla por (material, loseta)."""
    made, total = 0, 0
    for mat_name, faces in G.faces.items():
        tiles = {}
        for f in faces:
            cx = sum(p[0] for p in f) / len(f)
            cy = sum(p[1] for p in f) / len(f)
            tiles.setdefault((int(math.floor(cx / TILE)), int(math.floor(cy / TILE))), []).append(f)
        for (tx, ty), fl in sorted(tiles.items()):
            chunk, count, part = [], 0, 0
            for f in fl:
                t = len(f) - 2
                if count + t > MAX_TRIS and chunk:
                    made += _make_obj(coll, mat_name, "%d_%d_%d" % (tx, ty, part), chunk)
                    chunk, count, part = [], 0, part + 1
                chunk.append(f)
                count += t
            if chunk:
                made += _make_obj(coll, mat_name, "%d_%d_%d" % (tx, ty, part), chunk)
            total += len(fl)
    return made, total


def _make_obj(coll, mat_name, tag, faces):
    index, verts, polys = {}, [], []
    for f in faces:
        ids = []
        for p in f:
            key = (round(p[0], 3), round(p[1], 3), round(p[2], 3))
            if key not in index:
                index[key] = len(verts)
                verts.append(key)
            ids.append(index[key])
        if len(set(ids)) >= 3:
            polys.append(tuple(ids))
    name = "Arabasta_%s_%s" % (mat_name, tag)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], polys)
    me.update()
    me.materials.append(get_material(mat_name))
    for poly in me.polygons:
        poly.use_smooth = False
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return 1


# ----------------------------------------------------------------------------
# PLANO DE LA ISLA
# ----------------------------------------------------------------------------
PALACE = (255.0, 0.0)             # Gran Palacio de Alubarna
CITY_C = (175.0, 0.0)             # centro de la elipse de la ciudad
CITY_A, CITY_B = 192.0, 176.0     # semiejes (x, y)
SITES = {
    "port": (-345.0, 0.0),
    "oasis": (-165.0, 215.0),
    "ruins": (-215.0, -215.0),
    "casino": (-40.0, -255.0),
    "tomb": (180.0, -300.0),
    "arena": (310.0, -215.0),
    "tornado": (60.0, 300.0),
}
# (x, y, radio plano, radio de mezcla, altura)
FLAT_ZONES = [
    (-345.0, 0.0, 45.0, 85.0, -6.0),
    (-165.0, 215.0, 58.0, 105.0, -2.0),
    (-215.0, -215.0, 55.0, 100.0, 0.0),
    (-40.0, -255.0, 70.0, 115.0, 0.0),
    (180.0, -300.0, 60.0, 105.0, 2.0),
    (310.0, -215.0, 52.0, 95.0, 0.0),
]
OASIS_POND_R = 34.0
RAMP_STREETS = (0.0, -80.0, 80.0)  # calles este-oeste que suben las terrazas sin escalones
PLAZA = (105.0, 0.0)               # Plaza del Sol (llana)
PLAZA_R = 36.0


def angdiff(a, b):
    return abs((a - b + math.pi) % TAU - math.pi)


def coast_r(a):
    r = COAST_R * (1.0 + 0.045 * math.sin(3.0 * a + 0.4) + 0.03 * math.sin(5.0 * a - 1.1)
                   + 0.02 * math.cos(9.0 * a + 0.7))
    r *= 1.0 + 0.05 * (vnoise(math.cos(a) * 2.5 + 10.0, math.sin(a) * 2.5 + 10.0, SEED) - 0.5)
    r -= 34.0 * math.exp(-(angdiff(a, math.pi) / 0.28) ** 2)    # bahia del puerto
    return r


def road_y(x):
    """Eje de la Ruta de las Caravanas (curvo) a lo largo del canon."""
    return 18.0 * math.sin(x * 0.012 + 0.5) + 10.0 * math.sin(x * 0.031)


def canyon_span(x):
    """1 dentro del tramo del canon (x entre -330 y 10), 0 fuera."""
    return smooth(-345.0, -300.0, x) * (1.0 - smooth(-30.0, 6.0, x))


def city_e(x, y):
    return math.hypot((x - CITY_C[0]) / CITY_A, (y - CITY_C[1]) / CITY_B)


def city_mask(x, y):
    return 1.0 - smooth(0.93, 1.10, city_e(x, y))


def _quant(v, step):
    s = v / step
    f = math.floor(s)
    return (f + smooth(0.72, 1.0, s - f)) * step


def terrace_ramp(x, y):
    """Suelo de calle de la ciudad (bajo); el mesa del palacio se monta encima."""
    s = math.hypot(x - PALACE[0], y / 1.1)
    return 8.0 + 6.0 * (1.0 - smooth(120.0, 200.0, s))


def _plaza_z():
    return round(terrace_ramp(PLAZA[0], PLAZA[1]), 1)


PLAZA_Z = _plaza_z()


def dunes(x, y):
    warp = 3.0 * fbm(x * 0.004, y * 0.004, SEED + 5, 2)
    wave = math.sin(0.021 * x + 0.011 * y + warp) * 0.6 + math.sin(0.013 * x - 0.019 * y + 2.0 * warp + 1.3) * 0.4
    crest = 1.0 - abs(wave)
    return 7.0 * fbm(x * 0.0055, y * 0.0055, SEED, 3) + 9.0 * crest * crest + 2.2 * fbm(x * 0.03, y * 0.03, SEED + 9, 2)


def H(x, y):
    """Altura del terreno. Valores <= BASE_Z + 0.5 = fuera de la isla."""
    r = math.hypot(x, y)
    a = math.atan2(y, x)
    edge = coast_r(a) - r
    if edge < -16.0:
        return BASE_Z
    h = dunes(x, y)
    # zonas llanas (poblados y monumentos)
    for zx, zy, r0, r1, zz in FLAT_ZONES:
        t = 1.0 - smooth(r0, r1, math.hypot(x - zx, y - zy))
        if t > 0.0:
            h = _lerp(h, zz, t)
    # canon seco: suelo hundido y mesas a los lados
    cs = canyon_span(x)
    if cs > 0.0:
        d = abs(y - road_y(x))
        floor_t = 1.0 - smooth(16.0, 52.0, d)
        h = _lerp(h, -4.0, floor_t * cs)
        wall = smooth(58.0, 84.0, d) * (1.0 - smooth(116.0, 160.0, d))
        top = 34.0 + 6.0 * fbm(x * 0.02, y * 0.02, SEED + 3, 3)
        h = _lerp(h, top + 0.0, wall * cs)
    # ciudad: calles bajas, plaza y mesa del palacio con escalera frontal
    cm = city_mask(x, y)
    if cm > 0.0:
        city_h = terrace_ramp(x, y)
        w = 0.0
        for yk in RAMP_STREETS:
            w = max(w, 1.0 - smooth(8.0, 13.0, abs(y - yk)))
        pz = 1.0 - smooth(PLAZA_R - 2.0, PLAZA_R + 12.0, math.hypot(x - PLAZA[0], y - PLAZA[1]))
        if pz > 0.0:
            city_h = _lerp(city_h, PLAZA_Z, pz)
        rp = math.hypot(x - PALACE[0], y - PALACE[1])
        city_h = max(city_h, 34.0 * (1.0 - smooth(92.0, 100.0, rp)))
        if abs(x - PALACE[0]) < 9.0 and PALACE[1] - 112.0 <= y <= PALACE[1] - 92.0:
            t = (y - (PALACE[1] - 112.0)) / 20.0
            city_h = _quant(_lerp(8.0, 34.0, t), 2.6)
        h = _lerp(h, city_h, cm)
    # oasis: cubeta del estanque
    od = math.hypot(x - SITES["oasis"][0], y - SITES["oasis"][1])
    if od < 60.0:
        h -= 5.0 * (1.0 - smooth(OASIS_POND_R - 12.0, OASIS_POND_R + 6.0, od))
    # acantilado de la costa
    c = smooth(0.0, 16.0, -edge)
    if c > 0.0:
        h = _lerp(h, BASE_Z, c)
    return h


def slope_at(x, y, h):
    e = GRID * 0.5
    return max(abs(H(x + e, y) - h), abs(H(x - e, y) - h), abs(H(x, y + e) - h), abs(H(x, y - e) - h)) / e


def gz(x, y):
    return H(x, y)


def gz_min(x, y, w, d):
    """Altura minima bajo una huella w x d (para cimentar edificios)."""
    return min(H(x + dx * w / 2.0, y + dy * d / 2.0) for dx in (-1, 0, 1) for dy in (-1, 0, 1))


def gz_max(x, y, w, d):
    return max(H(x + dx * w / 2.0, y + dy * d / 2.0) for dx in (-1, 0, 1) for dy in (-1, 0, 1))


def on_island(x, y, margin=24.0):
    return math.hypot(x, y) < coast_r(math.atan2(y, x)) - margin


# ----------------------------------------------------------------------------
# TERRENO
# ----------------------------------------------------------------------------
def terrain_material(x, y, h, slope):
    ci = city_mask(x, y)
    if h < -2.0 and slope > 0.9:
        band = int((h + 40.0) // 5.0)
        return "rock_dark" if band % 2 == 0 else "rock"
    if slope > 1.25:
        band = int((h + 40.0) // 6.0)
        if ci > 0.5:
            return "stone"
        return "rock" if band % 2 == 0 else "rock_light"
    if ci > 0.55:
        return "stone" if slope > 0.5 else "paving"
    cs = canyon_span(x)
    if cs > 0.2 and abs(y - road_y(x)) < 11.0 and h < 0.0:
        return "road"
    od = math.hypot(x - SITES["oasis"][0], y - SITES["oasis"][1])
    if od < 70.0 and vnoise(x * 0.08, y * 0.08, SEED + 21) > 0.25 + od / 140.0:
        return "sand_c"
    rn = math.hypot(x, y) / COAST_R
    n = fbm(x * 0.012, y * 0.012, SEED + 31, 3)
    if h > 24.0:
        return "rock_light" if n > 0.5 else "rock"
    if rn > 0.72 and n > 0.46:
        return "sand_crimson" if n > 0.62 else "sand_red"
    if n > 0.62:
        return "sand_c"
    if n < 0.34:
        return "sand_b"
    return "sand_a"


def build_terrain():
    ext = COAST_R * 1.12
    n = int(2 * ext / GRID) + 1
    xs = [-ext + i * GRID for i in range(n)]
    hmap = [[H(xs[i], xs[j]) for j in range(n)] for i in range(n)]
    cells = 0
    for i in range(n - 1):
        for j in range(n - 1):
            h00, h10, h11, h01 = hmap[i][j], hmap[i + 1][j], hmap[i + 1][j + 1], hmap[i][j + 1]
            if max(h00, h10, h11, h01) <= BASE_Z + 0.5:
                continue
            x0, y0 = xs[i], xs[j]
            x1, y1 = xs[i + 1], xs[j + 1]
            cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
            hm = (h00 + h10 + h11 + h01) / 4.0
            sl = (max(h00, h10, h11, h01) - min(h00, h10, h11, h01)) / GRID
            mat = terrain_material(cx, cy, hm, sl)
            face(mat, (x0, y0, h00), (x1, y0, h10), (x1, y1, h11), (x0, y1, h01))
            cells += 1
    # fondo cerrado de la isla (tapa inferior)
    pts = []
    for k in range(96):
        a = TAU * k / 96.0
        r = coast_r(a) + 19.0
        pts.append((r * math.cos(a), r * math.sin(a)))
    for k in range(96):
        a, b = pts[k], pts[(k + 1) % 96]
        face("rock_dark", (0.0, 0.0, BASE_Z), (b[0], b[1], BASE_Z), (a[0], a[1], BASE_Z))
    return cells


# ----------------------------------------------------------------------------
# ARQUITECTURA
# ----------------------------------------------------------------------------
def house(mat_wall, mat_roof, x, y, w, d, h, roof="flat", base=None, seed=0):
    """Casa de adobe con azotea o cupula; base = altura del suelo (si None, minimo bajo la huella)."""
    rr = random.Random(seed)
    z0 = base if base is not None else gz_min(x, y, w, d) - 0.5
    box(mat_wall, x, y, z0, w, d, h)
    top = z0 + h
    if roof == "dome":
        onion(mat_roof, x, y, top, min(w, d) * 0.42, min(w, d) * 0.9)
    elif roof == "pitch":
        cone(mat_roof, x, y, top, max(w, d) * 0.72, 4.0, seg=4)
    else:
        box(mat_wall, x, y, top, w + 1.2, d + 1.2, 1.2)
        if rr.random() < 0.5:
            cyl(mat_roof, x + w * 0.25, y, top + 1.2, 1.2, 4.0, seg=6)
    # ventanas en fachada sur (-y) con dintel dorado
    cols = max(1, int(w // 9))
    for k in range(cols):
        wx = x - w / 2.0 + (k + 0.5) * w / cols
        box("window", wx, y - d / 2.0 - 0.1, top - h * 0.6, 2.6, 0.5, 3.8)
        box("gold", wx, y - d / 2.0 - 0.15, top - h * 0.6 + 3.9, 3.2, 0.4, 0.6)
    # puerta en arco en la planta baja y balcon de madera en la segunda planta
    if h > 14.0:
        box("wood_dark", x - w * 0.22, y - d / 2.0 - 0.15, z0, 3.0, 0.5, 4.2)
        box("wood", x + w * 0.22, y - d / 2.0 - 0.2, top - h * 0.45, w * 0.36, 1.6, 0.5)
        for k in range(int(w // 4)):
            box("wood", x - w * 0.36 + k * 4.0, y - d / 2.0 - 1.6, top - h * 0.45 + 1.0, 0.25, 0.25, 1.0)
    if rr.random() < 0.6:
        box("cloth", x + w * 0.2, y - d / 2.0 - 0.2, top - h * 0.16, w * 0.4, 0.4, 2.0)


def minaret(x, y, z0, h=52.0):
    """Minarete esbelto con balcones y cupula cebolla."""
    cyl("plaster", x, y, z0, 3.6, h * 0.8, seg=12, r1=2.6)
    cyl("plaster_rose", x, y, z0 + h * 0.8, 2.6, h * 0.12, seg=12)
    for k, f in enumerate((0.30, 0.52, 0.70)):
        cyl("brass", x, y, z0 + h * f, 3.2, 0.9, seg=12)
    cyl("stone", x, y, z0 + h * 0.8 + h * 0.12, 3.3, 1.2, seg=12)
    onion("azure", x, y, z0 + h * 0.93, 3.4, h * 0.19, seg=12)
    cone("gold", x, y, z0 + h * 1.12, 0.6, 7.0, seg=6)


def flag_pole(x, y, z0, h=18.0, mat="red"):
    cyl("wood", x, y, z0, 0.35, h, seg=6)
    box(mat, x + 3.6, y, z0 + h - 4.0, 7.0, 0.25, 4.0)
    box("azure", x + 3.6, y, z0 + h - 5.8, 7.0, 0.27, 1.2)


def glyph_block(cx, cy, z0, sz):
    """Bloque de poneglifo: cubo azul con paneles grabados en las cuatro caras."""
    box("poneglyph", cx, cy, z0, sz, sz, sz)
    nu, nv = 5, 6
    q = sz * 0.055
    for ny, nx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        for i in range(nu):
            for j in range(nv):
                if (i * 7 + j * 3 + int(abs(nx) + 2 * abs(ny))) % 5 == 0:
                    continue  # huecos entre simbolos
                u = (-0.36 + 0.72 * (i + 0.5) / nu) * sz
                v = z0 + (0.12 + 0.76 * (j + 0.5) / nv) * sz
                if ny != 0:
                    px_, py_ = cx + u, cy + ny * (sz / 2.0 + 0.08)
                    dface("glyph", (px_ - q, py_, v - q), (px_ + q, py_, v - q),
                          (px_ + q, py_, v + q), (px_ - q, py_, v + q))
                else:
                    px_, py_ = cx + nx * (sz / 2.0 + 0.08), cy + u
                    dface("glyph", (px_, py_ - q, v - q), (px_, py_ + q, v - q),
                          (px_, py_ + q, v + q), (px_, py_ - q, v + q))


def secret_vault():
    """Sala secreta del palacio: cubo de Poneglifo sobre un pedestal dorado."""
    vx, vy = PALACE[0] - 6.0, PALACE[1] + 80.0
    z = H(vx, vy) + 0.2
    W, D, HH = 34.0, 26.0, 20.0
    box("plaster", vx, vy + D / 2.0 - 1.25, z, W, 2.5, HH)                 # pared trasera
    box("plaster", vx - W / 2.0 + 1.25, vy, z, 2.5, D, HH)                 # pared oeste
    box("plaster", vx + W / 2.0 - 1.25, vy, z, 2.5, D, HH)                 # pared este
    box("plaster", vx - W / 4.0 - 1.5, vy - D / 2.0 + 1.25, z, W / 2.0 - 3.0, 2.5, HH)
    box("plaster", vx + W / 4.0 + 1.5, vy - D / 2.0 + 1.25, z, W / 2.0 - 3.0, 2.5, HH)
    box("gold", vx, vy - D / 2.0 + 1.25, z + HH - 3.0, 8.0, 3.0, 3.0)      # dintel
    box("plaster_warm", vx, vy, z + HH, W + 1.0, D + 1.0, 2.0)             # techo
    box("paving", vx, vy, z + 0.1, W - 2.5, D - 2.5, 0.3)                  # suelo
    for sgn in (-1, 1):                                                    # friso dorado
        box("brass", vx + sgn * (W / 2.0 - 2.0), vy, z + 3.0, 0.8, D - 3.0, 1.2)
        box("brass", vx, vy + sgn * (D / 2.0 - 2.0), z + 3.0, W - 3.0, 0.8, 1.2)
    for sx_ in (-1, 1):                                                    # nichos con antorchas
        for sy_ in (-1, 1):
            box("stone", vx + sx_ * (W / 2.0 - 4.0), vy + sy_ * 6.0, z + 6.0, 3.0, 3.0, 8.0)
            ball_lamp(vx + sx_ * (W / 2.0 - 4.0), vy + sy_ * 6.0, z + 15.5)
    box("stone", vx, vy, z + 0.3, 16.0, 16.0, 3.0)                         # pedestal
    box("gold", vx, vy, z + 3.3, 17.0, 17.0, 0.6)
    glyph_block(vx, vy, z + 3.9, 13.0)                                     # poneglifo
    return vx, vy, z


def palace():
    """Palacio de Alubarna sobre el mesa: domos de colores, almenas, torres y escalera."""
    px, py = PALACE
    z = H(px, py) + 0.4
    box("plaster", px, py, z - 1.0, 176.0, 120.0, 1.6)                     # podio
    box("paving", px, py, z + 0.6, 118.0, 72.0, 0.4)                       # patio
    box("plaster_warm", px, py - 4.0, z + 0.6, 112.0, 62.0, 30.0)          # cuerpo central
    box("plaster", px - 54.0, py, z + 0.6, 44.0, 84.0, 26.0)               # alas
    box("plaster", px + 54.0, py, z + 0.6, 44.0, 84.0, 26.0)
    box("plaster", px, py - 35.0, z + 0.6, 104.0, 5.0, 30.0)               # fachada ceremonial
    for k in range(9):                                                     # arcos y dorados
        ax = px - 46.0 + k * 11.5
        box("window", ax, py - 37.6, z + 13.0, 3.6, 0.5, 9.0)
        box("gold", ax, py - 37.6, z + 23.5, 4.6, 0.6, 1.6)
    for k in range(-8, 9):                                                 # almenas
        box("plaster", px + k * 6.0, py - 35.0, z + 30.6, 3.0, 5.0, 3.0)
    for sgn in (-1, 1):
        for k in range(-6, 7):
            box("plaster", px + sgn * 75.5, py + k * 6.0, z + 26.6, 3.0, 3.0, 3.0)
    cyl("brass", px, py - 4.0, z + 30.6, 16.0, 4.0, seg=28)               # tambor central
    dome("azure", px, py - 4.0, z + 34.6, 20.0, sz=1.25, seg=28, rings=6)
    cone("gold", px, py - 4.0, z + 59.6, 1.2, 20.0, seg=8)
    for mat, dx, dy, r in (("gold", -28.0, -4.0, 11.0), ("dome_green", 28.0, -4.0, 11.0),
                           ("gold", -22.0, -30.0, 8.0), ("azure", 22.0, -30.0, 8.0),
                           ("dome_pink", -54.0, -30.0, 12.0), ("azure", 54.0, -30.0, 12.0),
                           ("dome_pink", -54.0, 32.0, 12.0), ("dome_green", 54.0, 32.0, 12.0)):
        zb = z + 30.6 if abs(dx) < 40.0 else z + 26.6
        onion(mat, px + dx, py + dy, zb, r, r * 1.7, seg=14)
    for sx_, sy_ in ((-1, -1), (-1, 1), (1, -1), (1, 1)):                 # torres de esquina
        tx, ty = px + sx_ * 70.0, py + sy_ * 48.0
        cyl("plaster", tx, ty, z + 0.6, 7.5, 40.0, seg=14, r1=6.5)
        cyl("brass", tx, ty, z + 40.6, 8.0, 2.0, seg=14)
        onion("azure" if sx_ * sy_ > 0 else "gold", tx, ty, z + 42.6, 8.4, 18.0, seg=14)
        cone("gold", tx, ty, z + 60.6, 0.6, 9.0, seg=6)
        flag_pole(tx, ty, z + 69.6, h=12.0, mat="red" if sx_ > 0 else "azure")
    # antepatio y pilones de la puerta monumental (remate de la escalera)
    box("paving", px, py - 80.0, z - 0.2, 62.0, 26.0, 0.6)
    for sgn in (-1, 1):
        box("plaster", px + sgn * 26.0, py - 80.0, z - 0.2, 10.0, 10.0, 30.0)
        box("gold", px + sgn * 26.0, py - 80.0, z + 29.8, 11.0, 11.0, 1.2)
        cone("gold", px + sgn * 26.0, py - 80.0, z + 31.0, 3.6, 7.0, seg=6)
    box("plaster", px, py - 80.0, z + 24.0, 52.0, 8.0, 6.0)                # dintel
    box("window", px, py - 84.2, z + 14.0, 8.0, 0.6, 16.0)                  # hueco de la puerta
    for sgn in (-1, 1):                                                    # flancos de la escalera
        box("plaster", px + sgn * 12.0, py - 102.0, 8.0, 3.0, 20.0, 30.0)
        box("gold", px + sgn * 12.0, py - 92.0, 38.0, 4.0, 4.0, 1.0)
    for k in range(4):                                                     # jardines colgantes
        ang = TAU * k / 4 + 0.4
        cyl("wood", px + math.cos(ang) * 40.0, py + math.sin(ang) * 22.0 - 4.0, z + 1.0, 4.0, 1.4, seg=10)
        dome("stone", px + math.cos(ang) * 40.0, py + math.sin(ang) * 22.0 - 4.0, z + 2.4, 5.0,
             sz=0.9, seg=10, rings=3)


def city(seed):
    rng = random.Random(seed + 201)
    grid = 23.0
    placed = 0
    for ix in range(-10, 11):
        for iy in range(-10, 11):
            x = CITY_C[0] + ix * grid + rng.uniform(-3.0, 3.0)
            y = CITY_C[1] + iy * grid * 0.95 + rng.uniform(-3.0, 3.0)
            e = city_e(x, y)
            if e > 0.90:
                continue
            if math.hypot(x - PALACE[0], y - PALACE[1]) < 118.0:
                continue
            if abs(x - PALACE[0]) < 18.0 and PALACE[1] - 118.0 < y < PALACE[1] - 86.0:
                continue
            if math.hypot(x - PLAZA[0], y - PLAZA[1]) < PLAZA_R + 14.0:
                continue
            # calles: franjas libres alrededor de los ejes de rampa
            if any(abs(y - yk) < 12.0 for yk in RAMP_STREETS):
                continue
            w = rng.uniform(15.0, 20.0)
            d = rng.uniform(14.0, 18.0)
            h = rng.uniform(12.0, 20.0)
            style = rng.random()
            if style < 0.25:
                house("plaster", "azure", x, y, w, d, h, roof="dome", seed=ix * 31 + iy)
            elif style < 0.45:
                house("plaster_rose", "red", x, y, w, d, h, roof="pitch", seed=ix * 17 + iy)
            else:
                house("plaster_warm", "wood", x, y, w, d, h, roof="flat", seed=ix * 13 + iy)
            placed += 1
            # toldos sobre la calle cuando hay hueco
            if rng.random() < 0.25:
                box("red" if rng.random() < 0.5 else "azure", x + w / 2.0 + 3.0, y, gz_min(x, y, w, d) + 6.0,
                    5.0, 8.0, 0.8)
    # farolas de latón a lo largo de las calles de rampa
    for yk in RAMP_STREETS:
        for k in range(-9, 10):
            fx = CITY_C[0] + k * 20.0
            if abs(fx - PALACE[0]) < 20.0 or math.hypot(fx - PLAZA[0], yk - PLAZA[1]) < PLAZA_R + 6.0:
                continue
            fz = gz(fx, yk + 9.0)
            cyl("brass", fx, yk + 9.0, fz, 0.35, 7.0, seg=6)
            ball_lamp(fx, yk + 9.0, fz + 7.2)
    # minaretes en las esquinas de la ciudad
    for sx_, sy_ in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        mx = CITY_C[0] + sx_ * (CITY_A - 26.0)
        my = CITY_C[1] + sy_ * (CITY_B - 26.0)
        minaret(mx, my, gz(mx, my) + 0.5)
    return placed


def ball_lamp(x, y, z):
    """Farola: globo de vidrio azul claro con remate dorado (cubo bajo poligonos)."""
    rr = 1.1
    for ax, ay in ((1, 0), (0, 1)):
        p = [(x - ax * rr, y - ay * rr, z - rr), (x + ax * rr, y + ay * rr, z - rr),
             (x + ax * rr, y + ay * rr, z + rr), (x - ax * rr, y - ay * rr, z + rr)]
        dface("glow", *p)
    cone("gold", x, y, z + rr, 1.0, 1.2, seg=6)


def plaza_market():
    """Plaza del Sol: fuente central, toldos y mercado de especias."""
    px, py = PLAZA
    z = PLAZA_Z
    cyl("stone", px, py, z + 0.4, 12.0, 2.0, seg=24)
    cyl("water", px, py, z + 2.0, 10.4, 0.4, seg=24)
    cyl("stone", px, py, z + 2.4, 2.6, 8.0, seg=10, r1=1.6)
    cone("gold", px, py, z + 10.4, 1.2, 3.0, seg=8)
    for k in range(12):
        ang = TAU * k / 12.0
        ax_, ay_ = px + math.cos(ang) * 30.0, py + math.sin(ang) * 30.0
        cyl("stone", ax_, ay_, gz(ax_, ay_), 1.3, 9.0, seg=8)
        cyl("gold", ax_, ay_, gz(ax_, ay_) + 9.0, 1.8, 0.8, seg=8)
        if k % 2 == 0:
            box_bar("stone", (ax_, ay_, gz(ax_, ay_) + 9.2),
                    (px + math.cos(ang + TAU / 12.0) * 30.0, py + math.sin(ang + TAU / 12.0) * 30.0,
                     gz(px + math.cos(ang + TAU / 12.0) * 30.0, py + math.sin(ang + TAU / 12.0) * 30.0) + 9.2),
                    1.6, 1.4)
    for i in range(6):
        tx = PLAZA[0] + 52.0 + (i % 3) * 14.0
        ty = PLAZA[1] - 26.0 + (i // 3) * 36.0
        box("red" if i % 2 == 0 else "azure", tx, ty, gz(tx, ty) + 9.0, 9.0, 9.0, 0.8)
        cyl("wood", tx - 4.0, ty - 4.0, gz(tx, ty), 0.4, 9.0, seg=6)
        cyl("wood", tx + 4.0, ty + 4.0, gz(tx, ty), 0.4, 9.0, seg=6)
    # cajones de especias
    for k in range(10):
        sx_ = PLAZA[0] - 42.0 + (k % 5) * 8.0
        sy_ = PLAZA[1] - 30.0 + (k // 5) * 60.0
        box("gold" if k % 2 == 0 else "brass", sx_, sy_, gz(sx_, sy_), 3.6, 3.6, 2.4)


def oasis(seed):
    ox, oy = SITES["oasis"]
    rng = random.Random(seed + 303)
    oz = H(ox, oy)
    # estanque de agua dulce hundido
    cyl("water", ox, oy, oz - 3.6, OASIS_POND_R, 0.4, seg=28)
    for k in range(18):
        ang = TAU * k / 18.0
        rr = OASIS_POND_R + 2.0 + rng.uniform(0.0, 4.0)
        cyl("rock_light", ox + math.cos(ang) * rr, oy + math.sin(ang) * rr, oz - 1.5, 1.4, 1.6, seg=6)
    # palmeras alrededor del estanque
    for k in range(14):
        ang = TAU * k / 14.0 + rng.uniform(-0.1, 0.1)
        rr = OASIS_POND_R + rng.uniform(10.0, 18.0)
        palm(ox + math.cos(ang) * rr, oy + math.sin(ang) * rr, H(ox + math.cos(ang) * rr, oy + math.sin(ang) * rr), rng)
    # zoco de tiendas en lona
    for k in range(7):
        tx = ox + 48.0 + (k % 4) * 18.0
        ty = oy - 30.0 + (k // 4) * 28.0
        tent(tx, ty, H(tx, ty), 0.2 * k, "red" if k % 2 == 0 else "cloth")
    # caravana de camellos (siluetas simples)
    for k in range(3):
        cx_ = ox - 60.0 + k * 16.0
        cy_ = oy - 40.0 + (k % 2) * 10.0
        camel(cx_, cy_, H(cx_, cy_))


def palm(x, y, z, rng):
    h = rng.uniform(18.0, 26.0)
    lean = rng.uniform(-0.22, 0.22)
    tx, ty = x + math.sin(lean) * h * 0.5, y
    cyl("wood", x, y, z, 0.9, h, seg=6, r1=0.5)
    cx_, cy_, cz_ = x + math.sin(lean) * h, y, z + h
    for k in range(7):
        ang = TAU * k / 7.0 + rng.uniform(-0.2, 0.2)
        ex = cx_ + math.cos(ang) * 9.0
        ey = cy_ + math.sin(ang) * 9.0
        ez = cz_ - 2.0 + rng.uniform(-1.0, 1.0)
        dface("leaf" if k % 2 == 0 else "leaf_dark", (cx_, cy_, cz_ + 0.5), (ex, ey, ez),
              (ex + math.cos(ang + 0.3) * 1.4, ey + math.sin(ang + 0.3) * 1.4, ez - 1.0))
    dface("leaf_dark", (cx_, cy_, cz_ + 0.2), (cx_ + 1.0, cy_ + 1.0, cz_ + 3.5), (cx_ - 1.0, cy_ - 0.4, cz_ + 3.0))


def tent(x, y, z, yaw, mat):
    cone(mat, x, y, z, 8.0, 7.5, seg=4)
    cyl("wood", x, y, z, 0.25, 8.0, seg=5)


def camel(x, y, z):
    box("camel", x, y, z + 3.5, 6.0, 2.6, 3.0)
    box("camel", x + 3.0, y, z + 6.5, 2.2, 1.8, 2.4)
    box("camel", x - 1.6, y, z + 6.8, 1.0, 1.0, 2.8)
    for dx, dy in ((-2.0, -0.8), (-2.0, 0.8), (1.6, -0.8), (1.6, 0.8)):
        cyl("camel", x + dx, y + dy, z, 0.5, 3.6, seg=5)


def canyon(seed):
    """Ruta de las Caravanas: postes, banderines y restos de carretas a lo largo del canon."""
    rng = random.Random(seed + 404)
    x = -330.0
    while x < 0.0:
        y = road_y(x)
        if rng.random() < 0.35:
            cyl("wood", x, y + 22.0, H(x, y + 22.0), 0.5, 7.0, seg=6)
            flag_pole(x, y + 22.0, H(x, y + 22.0) + 2.0, h=7.0, mat="red")
        if rng.random() < 0.12:
            box("wood", x, y - 14.0, H(x, y - 14.0), 4.0, 3.0, 1.6)
            cyl("wood", x - 2.0, y - 14.0, H(x, y - 14.0), 1.4, 0.5, seg=8)
        x += 26.0


def camp(seed):
    """Mini acampamento de caravana junto a las ruinas: tiendas, hoguera, cajas y estandarte."""
    cx_, cy_ = -152.0, -262.0
    z = H(cx_, cy_)
    tents = ((-14.0, -8.0, "red"), (12.0, -10.0, "cloth"), (-2.0, 12.0, "azure"))
    for dx, dy, mat in tents:
        tent(cx_ + dx, cy_ + dy, H(cx_ + dx, cy_ + dy), 0.0, mat)
    # hoguera con piedras y llama
    for k in range(7):
        a = TAU * k / 7.0
        cyl("rock_dark", cx_ + math.cos(a) * 3.2, cy_ + math.sin(a) * 3.2, z, 0.9, 0.9, seg=6)
    cone("fire", cx_, cy_, z + 0.6, 1.6, 4.0, seg=5)
    # mesa de campaña, barriles y cajas
    box("wood", cx_ + 20.0, cy_ + 2.0, H(cx_ + 20.0, cy_ + 2.0), 7.0, 4.0, 2.2)
    for k in range(3):
        bx = cx_ + 18.0 + k * 3.0
        by = cy_ - 8.0
        cyl("wood_dark", bx, by, H(bx, by), 1.2, 2.4, seg=8)
    box("wood", cx_ + 24.0, cy_ - 6.0, H(cx_ + 24.0, cy_ - 6.0), 3.0, 3.0, 3.0)
    box("gold", cx_ + 24.0, cy_ - 6.0, H(cx_ + 24.0, cy_ - 6.0) + 3.0, 2.4, 2.4, 1.0)
    # estandarte de la caravana
    flag_pole(cx_ - 20.0, cy_ + 14.0, H(cx_ - 20.0, cy_ + 14.0), h=11.0, mat="red")


def statue(x, y, mat="stone"):
    """Guardian de piedra sobre peana dorada."""
    z = H(x, y)
    box("gold", x, y, z, 6.0, 6.0, 1.6)
    box(mat, x, y, z + 1.6, 4.6, 4.6, 4.0)
    cyl(mat, x, y, z + 5.6, 1.8, 9.0, seg=10, r1=1.2)
    cone("gold", x, y, z + 14.6, 1.4, 3.0, seg=6)


def ruins(seed):
    rx, ry = SITES["ruins"]
    rng = random.Random(seed + 505)
    for k in range(11):
        ang = TAU * k / 11.0
        r = 40.0 + rng.uniform(-4.0, 4.0)
        px, py = rx + math.cos(ang) * r, ry + math.sin(ang) * r
        h = rng.uniform(9.0, 26.0)
        cyl("stone", px, py, H(px, py), 3.4, h, seg=10, r1=2.8)
        if rng.random() < 0.5:
            cyl("gold", px, py, H(px, py) + h, 3.0, 1.0, seg=10)
    for k in range(3):
        bx, by = rx + 10.0 * k - 10.0, ry - 22.0
        box("stone", bx, by, H(bx, by), 14.0, 3.2, 3.4, yaw=0.3 * k)
    cone("rock_light", rx - 6.0, ry + 6.0, H(rx - 6.0, ry + 6.0), 9.0, 12.0, seg=6)


def tomb(seed):
    tx, ty = SITES["tomb"]
    z = H(tx, ty)
    for k in range(7):
        s = 58.0 - k * 7.5
        box("sand_dark" if k % 2 else "stone", tx, ty, z + k * 4.5, s, s, 4.5)
    cone("gold", tx, ty, z + 31.5, 4.0, 9.0, seg=4)
    # escaleras frontales
    for k in range(9):
        box("rock_light", tx, ty - 34.0 - k * 2.8, z + k * 0.8, 14.0, 2.4, 1.2)
    # Poneglyph de piedra
    box("gold", tx + 2.0, ty + 20.0, z + 26.0, 9.0, 3.0, 12.0)


def casino(seed):
    cx_, cy_ = SITES["casino"]
    z = H(cx_, cy_)
    box("plaster_rose", cx_, cy_, z, 56.0, 40.0, 22.0)
    box("red", cx_, cy_, z + 22.0, 60.0, 44.0, 2.0)
    cyl("gold", cx_, cy_, z + 24.0, 10.0, 6.0, seg=18)
    onion("red", cx_, cy_, z + 30.0, 11.0, 20.0, seg=18)
    for k in range(8):
        box("window", cx_ - 22.0 + k * 6.0, cy_ - 20.5, z + 8.0, 2.6, 0.5, 4.0)
    for k in range(3):
        flag_pole(cx_ - 22.0 + k * 22.0, cy_ + 24.0, z + 22.0, h=10.0, mat="gold")


def arena(seed):
    """Arena Carmesi: circo de piedra con graderio y rejas de jefe."""
    ax, ay = SITES["arena"]
    z = H(ax, ay)
    cyl("sand_crimson", ax, ay, z - 0.6, 32.0, 1.2, seg=40)
    for k in range(36):
        ang = TAU * k / 36.0
        r = 33.0
        cyl("stone", ax + math.cos(ang) * r, ay + math.sin(ang) * r, z, 1.4, 4.0 + (k % 3), seg=8)
    for tier in range(3):
        cyl("sand_red", ax, ay, z + tier * 1.8, 42.0 + tier * 6.0, 1.8, seg=40, r1=42.0 + tier * 6.0)
    cyl("sand_crimson", ax, ay, z + 6.0, 24.0, 0.3, seg=32)
    cone("gold", ax, ay, z + 6.2, 2.0, 3.0, seg=6)


def tornado(seed):
    """Remolino de arena: anillos de tierra con radio decreciente sobre la meseta."""
    tx, ty = 60.0, 300.0
    z = H(tx, ty) + 2.0
    rng = random.Random(seed + 606)
    for k in range(10):
        r = 26.0 - k * 2.1
        torus_ring("sand_c", tx, ty, z + k * 4.0, r, 2.0)
    for _ in range(14):
        a = rng.uniform(0.0, TAU)
        rr = rng.uniform(12.0, 28.0)
        cyl("sand_c", tx + math.cos(a) * rr, ty + math.sin(a) * rr, z + rng.uniform(0.0, 38.0),
            0.8, 1.2, seg=5)


def torus_ring(mat, cx, cy, z, r, tube, seg=20):
    """Anillo de seccion cuadrada (aproximacion barata de un toro)."""
    pts = [(cx + r * math.cos(TAU * i / seg), cy + r * math.sin(TAU * i / seg)) for i in range(seg)]
    for i in range(seg):
        j = (i + 1) % seg
        box_bar(mat, (pts[i][0], pts[i][1], z), (pts[j][0], pts[j][1], z), tube, tube)


def rocks_flora(seed):
    rng = random.Random(seed + 707)
    placed = 0
    tries = 0
    while placed < 150 and tries < 9000:
        tries += 1
        a = rng.uniform(0.0, TAU)
        r = rng.uniform(70.0, COAST_R - 30.0)
        x, y = r * math.cos(a), r * math.sin(a)
        if not on_island(x, y, 26.0):
            continue
        if city_mask(x, y) > 0.1:
            continue
        if any(math.hypot(x - zx, y - zy) < rr for zx, zy, rr in ((sx, sy, 70.0) for sx, sy in SITES.values())):
            continue
        h = H(x, y)
        if h <= BASE_Z + 1.0:
            continue
        if rng.random() < 0.55:
            rock("rock" if rng.random() < 0.6 else "rock_dark", x, y, h + 1.0,
                 rng.uniform(4.0, 9.0), seed + placed, sx=1.2, sy=1.0, sz=0.6)
        else:
            cyl("cactus", x, y, h, 1.1, rng.uniform(4.0, 7.0), seg=6)
        placed += 1
    # palmeras sueltas en el oasis y en la orilla de la costa
    for k in range(18):
        ang = TAU * k / 18.0
        r = COAST_R - 30.0
        x, y = r * math.cos(ang), r * math.sin(ang)
        if on_island(x, y, 20.0) and not any(math.hypot(x - zx, y - zy) < 60.0 for zx, zy in SITES.values()):
            palm(x, y, H(x, y), rng)
    return placed


# ----------------------------------------------------------------------------
# PUERTO Y MARCADORES DE JUGABILIDAD
# ----------------------------------------------------------------------------
def port(seed):
    px, py = SITES["port"]
    z = H(px, py)
    for k in range(9):
        cx_ = px - 6.0 - k * 9.0
        box("wood", cx_, py, z + 0.6, 7.5, 16.0, 1.0)
        cyl("wood_dark", cx_, py - 7.0, z - 4.0, 0.8, 4.6, seg=6)
    box("wood", px + 18.0, py + 12.0, z + 1.0, 18.0, 16.0, 9.0)
    box("cloth", px + 18.0, py + 12.0, z + 10.0, 20.0, 18.0, 0.8)
    cyl("wood_dark", px + 30.0, py - 14.0, z, 0.7, 14.0, seg=6)


def empty_list(seed):
    """Puntos de juego en coordenadas locales (x, y, z, nombre, tipo)."""
    out = []
    out.append((PALACE[0] - 40.0, PALACE[1] - 60.0, H(PALACE[0] - 40.0, PALACE[1] - 60.0) + 1.0, "Entrada_Alubarna", None))
    out.append((SITES["port"][0] + 30.0, SITES["port"][1], H(*SITES["port"]) + 1.0, "Spawn_Barco", None))
    jx, jy = SITES["arena"]
    out.append((jx, jy, H(jx, jy) + 3.0, "Jefe_Arena", None))
    for tipo, (x, y) in (("FLECHA", SITES["ruins"]), ("RETO", SITES["casino"]),
                         ("PUZZLE", SITES["tomb"]), ("SECRETO", SITES["oasis"]),
                         ("RAZA", SITES["tornado"])):
        out.append((x, y, H(x, y) + 1.0, "Marcador_Arabasta_" + tipo, tipo))
    spawns = (("oasis", SITES["oasis"], 40.0, 4), ("canyon", (-210.0, -12.0), 22.0, 6),
              ("ruinas", SITES["ruins"], 30.0, 5), ("costa", (-40.0, -330.0), 36.0, 4))
    for tag, (sx, sy), rad, n in spawns:
        for k in range(n):
            a = TAU * k / n
            x, y = sx + math.cos(a) * rad, sy + math.sin(a) * rad
            out.append((x, y, H(x, y) + 0.3, "Spawn_Mob_%s_%d" % (tag, k + 1), "SPAWN"))
    out.append((PLAZA[0], PLAZA[1], PLAZA_Z + 0.3, "ZonaSegura_Plaza", "SAFE"))
    out.append((SITES["oasis"][0], SITES["oasis"][1] + 40.0, H(*SITES["oasis"]) + 0.3, "ZonaSegura_Oasis", "SAFE"))
    vx, vy, vz = VAULT
    out.append((vx, vy - 13.0 - 6.0, vz + 1.0, "Puerta_Secreta_Palacio", "SECRET"))
    out.append((vx, vy, vz + 1.0, "Sala_Secreta_Poneglyph", "SECRET"))
    out.append((vx, vy, vz + 9.0, "Poneglifo_Arabasta", "SECRET"))
    return out


def place_empties(coll, seed):
    if bpy is None:
        return 0
    n = 0
    for x, y, z, name, tipo in empty_list(seed):
        ob = bpy.data.objects.new(name, None)
        ob.empty_display_type = "PLAIN_AXES" if tipo is None else "SPHERE"
        ob.empty_display_size = 2.0
        ob.location = (x, y, z)
        coll.objects.link(ob)
        n += 1
    return n


# ----------------------------------------------------------------------------
# CONSTRUCCION Y EXPORTACION EN BLENDER
# ----------------------------------------------------------------------------
def build_island(seed=SEED):
    """Construye toda la isla en G. Devuelve un resumen de conteos."""
    G.faces.clear()
    rng = random.Random(seed)
    cells = build_terrain()
    palace()
    VAULT[:] = secret_vault()
    city(seed)
    camp(seed)
    for sgn in (-1, 1):
        statue(PALACE[0] + sgn * 26.0, PALACE[1] - 92.0)
    plaza_market()
    oasis(seed)
    canyon(seed)
    ruins(seed)
    tomb(seed)
    casino(seed)
    arena(seed)
    tornado(seed)
    port(seed)
    rocks_flora(seed)
    return {"terreno_celdas": cells, "triangulos": G.tri_count()}


def main():
    if bpy is None:
        raise SystemExit("Ejecutar dentro de Blender.")
    old = bpy.data.collections.get(ROOT_NAME)
    if old is not None:
        for ob in list(old.objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.collections.remove(old)
    coll = bpy.data.collections.new(ROOT_NAME)
    bpy.context.scene.collection.children.link(coll)
    stats = build_island(SEED)
    made, total = flush(coll)
    empties = place_empties(coll, SEED)
    print("[Arabasta v50]", stats, "mallas:", made, "caras:", total, "empties:", empties)


if __name__ == "__main__":
    main()

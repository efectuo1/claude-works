"""ARABASTA v61 - Arenal Carmesi / Alubarna (Blender 5.x, 1 unidad = 1 stud).

Script autonomo: construye SOLO la isla de Arabasta (sin mar, sin isla central del hub).
No reinicia la escena: solo borra la coleccion "Arabasta_v61" anterior.

Novedades v61 (rediseno grande sobre v53):
  - Terreno: dunas con cara de avalancha, mesetas y torres de roca, canon con grietas y
    estratos de color coherentes, luz horneada en la arena, regiones carmesi al este.
  - Alubarna: capital sobre meseta con muralla, 3 puertas con arco, torres, casas con arcos,
    ventanas, toldos y tejados variados, plaza con fuente de 3 niveles y soportal.
  - Palacio: galeria de arcos, gran cupula con nervios, 10 cupulas, torres, puerta monumental
    y gran escalera. Acueducto de arcos desde el oasis.
  - Monumentos: Nanohana (veleros, faro, grua), Yuba (noria, poblado), Erumalu (coloso caido),
    Rain Dinners (neon + estatua del cocodrilo), Tumba Real (esfinges), Coliseo de la Arena Carmesi,
    remolino de arena, Jardines Reales, esqueletos colosales y flora variada.

Convenciones del hub (los Empties se importan igual que antes):
  Marcador_Arabasta_<JEFE|FLECHA|RETO|PUZZLE|SECRETO|RAZA>, Jefe_Arena,
  Spawn_Mob_<tag>_<k>, ZonaSegura_<nombre>, Sala_Secreta_<nombre>,
  Entrada_Alubarna, Spawn_Barco.
Local: +X hacia fuera de la isla, el barco llega por -X (puerto de Nanohana).
Ajusta SEA_Z al nivel del mar de tu hub. PREVIEW_LIGHT anade un sol en una coleccion aparte.

Uso: Blender > Scripting > Open > arabasta_v61.py > Run Script.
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
ROOT_NAME = "Arabasta_v54"
LABEL = "Arabasta"
BASE_Z = -30.0          # fondo de la isla (la isla flota, sin mar)
COAST_R = 410.0         # radio medio de la costa
GRID = 5.0              # resolucion del terreno (studs)
SEA_Z = -8.0            # nivel del mar del hub (barcos y muelles de Nanohana)
TILE = 160.0            # las mallas se parten en losetas
MAX_TRIS = 14000        # tope de triangulos por malla (limite de Roblox)
DENSITY = 1.0           # 0.5 liviano | 1.0 normal | 1.4 detallado
PREVIEW_LIGHT = True    # anade un sol de vista previa (coleccion aparte, no se exporta)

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
    # v54: tonos de arena con "luz horneada", estratos, vegetacion y detalles
    "sand_hi": ((250, 224, 168), 0.95, 0.0),
    "sand_lo": ((210, 154, 98), 0.95, 0.0),
    "sand_shadow": ((184, 128, 84), 0.95, 0.0),
    "red_hi": ((226, 140, 96), 0.95, 0.0),
    "crim_lo": ((150, 72, 54), 0.95, 0.0),
    "rock_red": ((174, 88, 62), 0.95, 0.0),
    "rock_cream": ((238, 208, 164), 0.95, 0.0),
    "rock_umber": ((112, 72, 54), 0.95, 0.0),
    "rock_gold": ((214, 160, 92), 0.95, 0.0),
    "grass_dark": ((70, 126, 66), 0.9, 0.0),
    "reed": ((156, 180, 88), 0.9, 0.0),
    "flower_pink": ((234, 118, 150), 0.8, 0.0),
    "flower_yellow": ((248, 208, 72), 0.8, 0.0),
    "flower_white": ((248, 242, 232), 0.8, 0.0),
    "marble": ((252, 248, 240), 0.55, 0.0),
    "terracotta": ((202, 110, 70), 0.9, 0.0),
    "mud": ((198, 148, 102), 0.95, 0.0),
    "mud_dark": ((160, 114, 80), 0.95, 0.0),
    "lapis": ((34, 76, 162), 0.4, 0.0),
    "sail": ((244, 240, 226), 0.9, 0.0),
    "hull": ((114, 76, 52), 0.9, 0.0),
    "rope": ((192, 162, 112), 0.9, 0.0),
    "croc": ((76, 130, 86), 0.7, 0.0),
    "croc_dark": ((46, 90, 66), 0.7, 0.0),
    "neon_pink": ((255, 110, 180), 0.4, 1.3),
    "neon_gold": ((255, 214, 96), 0.4, 1.2),
    "water_deep": ((42, 142, 192), 0.1, 0.2),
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


def _make_obj(coll, mat_name, tag, faces, parent=None):
    index, verts, polys = {}, [], []
    for f in faces:
        ids = []
        for p in f:
            key = (round(p[0], 3), round(p[1], 3), round(p[2], 3))
            if key not in index:
                index[key] = len(verts)
                verts.append(key)
            ids.append(index[key])
        clean = []
        for i in ids:
            if not clean or clean[-1] != i:
                clean.append(i)
        if len(clean) > 1 and clean[0] == clean[-1]:
            clean.pop()
        if len(set(clean)) >= 3 and len(set(clean)) == len(clean):
            polys.append(tuple(clean))
    name = "Arabasta_%s_%s" % (mat_name, tag)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], polys)
    me.update()
    me.materials.append(get_material(mat_name))
    for poly in me.polygons:
        poly.use_smooth = False
    ob = bpy.data.objects.new(name, me)
    if parent is not None:
        ob.parent = parent
    coll.objects.link(ob)
    return 1

TOR_GEO = None          # geometria del remolino (coordenadas del mundo), se anima aparte
TORNADO_FRAMES = 180    # frames de un giro completo



# ----------------------------------------------------------------------------
# PRIMITIVAS NUEVAS (v54)
# ----------------------------------------------------------------------------
def face_dir(mat, pts, d):
    """Cara cuya normal mira hacia d (invierte el bobinado si hace falta; metodo de Newell)."""
    n = len(pts)
    nx = ny = nz = 0.0
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    if nx * d[0] + ny * d[1] + nz * d[2] < 0.0:
        pts = tuple(reversed(pts))
    G.add(mat, tuple(pts))


def ring_prism(mat_side, mat_top, cx, cy, z0, r_in, r_out, h, seg=32, mat_in=None, yaw=0.0):
    """Anillo (corona circular) extruido: muro circular, graderio, brocal de fuente."""
    mat_in = mat_in or mat_side
    z1 = z0 + h
    for i in range(seg):
        a0, a1 = yaw + TAU * i / seg, yaw + TAU * (i + 1) / seg
        c0, s0, c1, s1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
        am = (a0 + a1) / 2.0
        ro = (math.cos(am), math.sin(am), 0.0)
        ob0, ob1 = (cx + r_out * c0, cy + r_out * s0, z0), (cx + r_out * c1, cy + r_out * s1, z0)
        ot0, ot1 = (ob0[0], ob0[1], z1), (ob1[0], ob1[1], z1)
        face_dir(mat_side, (ob0, ob1, ot1, ot0), ro)
        if r_in > 0.01:
            ib0, ib1 = (cx + r_in * c0, cy + r_in * s0, z0), (cx + r_in * c1, cy + r_in * s1, z0)
            it0, it1 = (ib0[0], ib0[1], z1), (ib1[0], ib1[1], z1)
            face_dir(mat_in, (ib0, ib1, it1, it0), (-ro[0], -ro[1], 0.0))
            face_dir(mat_top, (ot0, ot1, it1, it0), (0.0, 0.0, 1.0))
        else:
            face_dir(mat_top, (ot0, ot1, (cx, cy, z1)), (0.0, 0.0, 1.0))


def stairs(mat, x0, y0, z0, x1, y1, z1, w, steps, base_z=None, mat_top=None):
    """Escalera entre dos puntos (pie -> cabeza). Cada peldano se hunde hasta base_z."""
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy)
    yaw = math.atan2(dy, dx)
    zb = base_z if base_z is not None else min(z0, z1) - 3.0
    for i in range(steps):
        t = (i + 0.5) / steps
        cx, cy = x0 + dx * t, y0 + dy * t
        zt = z0 + (z1 - z0) * (i + 1) / steps
        box(mat, cx, cy, zb, L / steps + 0.04, w, zt - zb, yaw=yaw)
        if mat_top:
            box(mat_top, cx, cy, zt - 0.02, L / steps - 0.1, w + 0.2, 0.25, yaw=yaw)


def arched_wall(mat, cx, cy, z0, yaw, width, wall_h, open_w, open_h, thick, seg=8, mat_in=None):
    """Muro con un vano en arco de medio punto. Centro (cx, cy), base z0, ancho `width`.
    El vano tiene ancho open_w y altura open_h (el arco ocupa los ultimos open_w/2)."""
    hw, R, t2 = width / 2.0, open_w / 2.0, thick / 2.0
    zs = open_h - R
    c, s = math.cos(yaw), math.sin(yaw)

    def P(u, v, z):
        return _xf(u, v, z, cx, cy, z0, yaw)

    def D(du, dv, dz=0.0):
        return (du * c - dv * s, du * s + dv * c, dz)
    pw = hw - R
    if pw > 0.05:
        for sg in (-1, 1):
            wx, wy, _ = P(sg * (R + pw / 2.0), 0.0, 0.0)
            box(mat, wx, wy, z0, pw, thick, wall_h, yaw=yaw)
    if wall_h > open_h + 0.01:
        wx, wy, _ = P(0.0, 0.0, 0.0)
        box(mat, wx, wy, z0 + open_h, open_w, thick, wall_h - open_h, yaw=yaw)
    prev = None
    for i in range(seg + 1):
        th = math.pi * i / seg
        cur = (-R * math.cos(th), zs + R * math.sin(th))
        if prev is not None:
            (u0, za), (u1, zb) = prev, cur
            for v, dv in ((-t2, -1.0), (t2, 1.0)):
                face_dir(mat, (P(u0, v, za), P(u1, v, zb), P(u1, v, open_h), P(u0, v, open_h)), D(0.0, dv))
            mu, mz = (u0 + u1) / 2.0, (za + zb) / 2.0
            face_dir(mat_in or mat, (P(u0, -t2, za), P(u1, -t2, zb), P(u1, t2, zb), P(u0, t2, za)),
                     D(-mu, 0.0, -(mz - zs)))
        prev = cur


def arcade(mat, cx, cy, z0, yaw, n, spacing, wall_h, open_w, open_h, thick, mat_in=None):
    """Hilera de n arcos contiguos a lo largo de la direccion yaw (centrada en cx, cy)."""
    c, s = math.cos(yaw), math.sin(yaw)
    for k in range(n):
        u = (k - (n - 1) / 2.0) * spacing
        arched_wall(mat, cx + u * c, cy + u * s, z0, yaw, spacing, wall_h, open_w, open_h, thick, mat_in=mat_in)


def arch_decal(mat, x, y, z, w, h, yaw, off=0.1, seg=6):
    """Ventana/puerta en arco (plano fino) pegada a una fachada que mira a -y local."""
    R = w / 2.0
    zs = h - R
    c, s = math.cos(yaw), math.sin(yaw)

    def P(u, z_):
        return (x + u * c + off * s, y + u * s - off * c, z + z_)
    pts = [P(-R, 0.0), P(R, 0.0), P(R, zs)]
    for i in range(1, seg):
        th = math.pi * i / seg
        pts.append(P(R * math.cos(th), zs + R * math.sin(th)))
    pts.append(P(-R, zs))
    cx_, cz_ = (0.0, h * 0.4)
    ctr = P(cx_, cz_)
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        face_dir(mat, (ctr, pts[i], pts[j]), (s, -c, 0.0))


def gable_roof(mat, cx, cy, z0, w, d, h, yaw=0.0, ov=0.8, mat_gable=None):
    """Tejado a dos aguas (cumbrera a lo largo del eje local x)."""
    hw, hd = w / 2.0 + ov, d / 2.0 + ov

    def P(u, v, z):
        return _xf(u, v, z, cx, cy, z0, yaw)
    c, s = math.cos(yaw), math.sin(yaw)
    for sg in (-1, 1):
        face_dir(mat, (P(-hw, sg * hd, 0), P(hw, sg * hd, 0), P(hw, 0, h), P(-hw, 0, h)),
                 (-sg * h * s, sg * h * c, hd))
    for sg in (-1, 1):
        face_dir(mat_gable or mat, (P(sg * (w / 2.0), -d / 2.0, 0), P(sg * (w / 2.0), d / 2.0, 0), P(sg * (w / 2.0), 0, h * 0.82)),
                 (sg * c, sg * s, 0.0))


def hip_roof(mat, cx, cy, z0, w, d, h, yaw=0.0, ov=0.8):
    """Tejado a cuatro aguas (piramide truncada hasta un punto)."""
    hw, hd = w / 2.0 + ov, d / 2.0 + ov

    def P(u, v, z):
        return _xf(u, v, z, cx, cy, z0, yaw)
    top = P(0, 0, h)
    pts = [P(-hw, -hd, 0), P(hw, -hd, 0), P(hw, hd, 0), P(-hw, hd, 0)]
    for i in range(4):
        a, b = pts[i], pts[(i + 1) % 4]
        mx, my = (a[0] + b[0]) / 2.0 - cx, (a[1] + b[1]) / 2.0 - cy
        face_dir(mat, (a, b, top), (mx, my, 0.6))


def awning(mat, cx, cy, z, w, d, yaw=0.0, drop=1.6, stripe=None):
    """Toldo inclinado (lona) con volante. d = vuelo hacia -y local. stripe = 2o material (franjas)."""
    n = 4 if stripe else 1
    for k in range(n):
        u0, u1 = -w / 2.0 + w * k / n, -w / 2.0 + w * (k + 1) / n
        m = stripe if (stripe and k % 2) else mat
        pts = [_xf(u0, 0, 0, cx, cy, z, yaw), _xf(u1, 0, 0, cx, cy, z, yaw),
               _xf(u1, -d, -drop, cx, cy, z, yaw), _xf(u0, -d, -drop, cx, cy, z, yaw)]
        dface(m, *pts)
        v0 = _xf(u0, -d, -drop, cx, cy, z, yaw)
        v1 = _xf(u1, -d, -drop, cx, cy, z, yaw)
        dface(m, v0, v1, (v1[0], v1[1], v1[2] - 0.7), (v0[0], v0[1], v0[2] - 0.7))


def battlement(mat, p0, p1, z, thick, mh=1.8, mw=2.2, gap=2.0, side=0.0):
    """Almenas a lo largo del segmento p0->p1 (a altura z). side desplaza hacia un borde del muro."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy)
    if L < 1e-6:
        return
    yaw = math.atan2(dy, dx)
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    n = max(1, int(L / (mw + gap)))
    step = L / n
    for k in range(n):
        t = (k + 0.5) * step
        box(mat, p0[0] + ux * t + nx * side, p0[1] + uy * t + ny * side, z, mw, thick, mh, yaw=yaw)


def wall_seg(mat, p0, p1, z0, h, thick, mat_top=None, crenel=True, mh=1.8, inset=0.0):
    """Tramo de muralla con cimiento, camino de ronda y almenas en ambos bordes."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy)
    if L < 1e-6:
        return
    yaw = math.atan2(dy, dx)
    box(mat, (p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0, z0, L + 0.3, thick, h, yaw=yaw)
    if crenel:
        ux, uy = dx / L, dy / L
        for sg in (-1, 1):
            off = sg * (thick / 2.0 - 0.45)
            q0 = (p0[0] - uy * off, p0[1] + ux * off)
            q1 = (p1[0] - uy * off, p1[1] + ux * off)
            battlement(mat_top or mat, q0, q1, z0 + h, 0.9, mh=mh)


def round_tower(mat, x, y, z0, r, h, cap="cone", capmat="azure", seg=12, taper=0.92, band="gold", crown=None):
    """Torre redonda con anillo, remate (cono / cebolla / cupula / almenas) y base."""
    cyl(mat, x, y, z0, r * 1.08, 2.0, seg=seg, r1=r)
    cyl(mat, x, y, z0 + 2.0, r, h - 2.0, seg=seg, r1=r * taper)
    top = z0 + h
    if band:
        cyl(band, x, y, top - 0.2, r * taper * 1.12, 1.0, seg=seg)
    if cap == "cone":
        cone(capmat, x, y, top + 0.8, r * taper * 1.2, r * 1.5, seg=seg)
    elif cap == "onion":
        onion(capmat, x, y, top + 0.8, r * taper * 1.15, r * 2.2, seg=seg)
        cone("gold", x, y, top + 0.8 + r * 2.2, 0.35, 3.2, seg=6)
    elif cap == "dome":
        dome(capmat, x, y, top + 0.8, r * taper * 1.08, sz=0.9, seg=seg, rings=4)
    elif cap == "crown":
        cyl(mat, x, y, top + 0.2, r * taper * 1.15, 1.0, seg=seg)
        for k in range(seg):
            a = TAU * k / seg
            cyl(mat, x + math.cos(a) * r * taper * 1.05, y + math.sin(a) * r * taper * 1.05, top + 1.2, 0.6, 1.8, seg=4)
    if crown:
        arch_decal("window", x, y - r * taper - 0.05, top - h * 0.45, 1.8, 3.6, 0.0)


def column(mat, x, y, z0, r, h, seg=8, cap=True, broken=0.0, mat_cap=None):
    """Columna con basa y capitel; broken (0..1) recorta el fuste."""
    hh = h * (1.0 - broken * 0.7)
    cyl(mat, x, y, z0, r * 1.35, 0.9, seg=seg, r1=r * 1.2)
    cyl(mat, x, y, z0 + 0.9, r, hh - 1.8 if cap else hh - 0.9, seg=seg, r1=r * 0.88)
    if cap and broken < 0.3:
        cyl(mat_cap or mat, x, y, z0 + hh - 0.9, r * 1.3, 0.9, seg=seg)
        box(mat_cap or mat, x, y, z0 + hh, r * 3.0, r * 3.0, 0.8)


def pyramid(mat, cx, cy, z0, size, h):
    """Piramide de base cuadrada alineada con los ejes."""
    cyl(mat, cx, cy, z0, size / math.sqrt(2.0), h, seg=4, r1=0.0, cap_top=False, yaw=math.pi / 4.0)


def spire(x, y, z0, h, r, seed, mats=("rock_cream", "rock_gold", "rock", "rock_red", "rock_umber", "rock_red"),
          mushroom=False):
    """Torre de roca / hoodoo: pila de tramos de radio irregular con estratos de color."""
    rr = random.Random(seed)
    n = max(3, int(h / 6.0))
    z = z0 - 2.0
    seg_h = (h + 2.0) / n
    cxx, cyy = x, y
    for k in range(n):
        f = k / float(n)
        r0 = r * (1.0 - 0.45 * f) * rr.uniform(0.82, 1.12)
        r1 = r * (1.0 - 0.45 * (k + 1) / n) * rr.uniform(0.82, 1.12)
        if mushroom and k == n - 1:
            r0, r1 = r * 0.7, r * 1.5
        mat = mats[(k + seed) % len(mats)]
        cyl(mat, cxx, cyy, z, r0, seg_h, seg=7, r1=r1, yaw=rr.uniform(0, TAU))
        cxx += rr.uniform(-0.6, 0.6)
        cyy += rr.uniform(-0.6, 0.6)
        z += seg_h
    cone(mats[(n + seed) % len(mats)], cxx, cyy, z - 0.2, r * 0.62, r * 0.7, seg=7)


def ship(x, y, z, yaw, L=34.0, W=9.0, mast=1, sails="sail", hullmat="hull", flag="red"):
    """Velero de casco facetado, cubierta, mastil(es), vela latina y pabellon. z = linea de flotacion."""
    c, s = math.cos(yaw), math.sin(yaw)

    def P(u, v, w):
        return _xf(u, v, w, x, y, z, yaw)
    st = 9
    secs = []
    for i in range(st + 1):
        t = -1.0 + 2.0 * i / st
        hw = (W / 2.0) * (1.0 - abs(t) ** 2.3)
        top = 3.6 + 1.6 * (abs(t) ** 2.0)            # proa y popa mas altas
        keel = -2.6 * (1.0 - abs(t) ** 1.6) - 0.2
        secs.append((t * L / 2.0, hw, top, keel))
    for i in range(st):
        a, b = secs[i], secs[i + 1]

        def ring(sec):
            u, hw, top, keel = sec
            return [P(u, -hw, top), P(u, -hw * 0.7, (top + keel) * 0.45), P(u, 0.0, keel),
                    P(u, hw * 0.7, (top + keel) * 0.45), P(u, hw, top)]
        ra, rb = ring(a), ring(b)
        for k in range(4):
            mid = [(ra[k][j] + ra[k + 1][j] + rb[k][j] + rb[k + 1][j]) / 4.0 for j in range(3)]
            cx_, cy_ = (P(0, 0, 0)[0], P(0, 0, 0)[1])
            face_dir(hullmat, (ra[k], rb[k], rb[k + 1], ra[k + 1]), (mid[0] - cx_, mid[1] - cy_, mid[2] - z - 1.0))
        # cubierta (tablones)
        deck = [(a[0], -a[1] * 0.96, a[2] - 0.2), (b[0], -b[1] * 0.96, b[2] - 0.2),
                (b[0], b[1] * 0.96, b[2] - 0.2), (a[0], a[1] * 0.96, a[2] - 0.2)]
        face_dir("wood" if i % 2 else "wood_dark", tuple(P(*q) for q in deck), (0, 0, 1))
    # franja de borda
    for sg in (-1, 1):
        pts = [P(u, sg * hw, top + 0.35) for (u, hw, top, kl) in secs]
        for i in range(st):
            box_bar("wood_dark", pts[i], pts[i + 1], 0.5, 0.7)
    for k in range(mast):
        mu = (-0.25 + 0.6 * k - 0.3 * (mast - 1) / 2.0) * L * 0.5
        mx, my, mz = P(mu, 0, 3.6)
        cyl("wood_dark", mx, my, mz, 0.55, 22.0 - 3.0 * k, seg=6, r1=0.35)
        # vela latina: triangulo grande + pequeno
        t0, t1, t2 = P(mu - 7.0, 0, 6.0), P(mu + 6.0, 0, 6.0), P(mu, 0, 22.0 - 3.0 * k)
        dface(sails, t0, t1, t2)
        t3, t4 = P(mu + 6.0, 0, 6.0), P(mu + 11.0, 0, 7.0)
        dface("cloth" if sails == "sail" else sails, t3, t4, P(mu + 3.0, 0, 16.0 - 2.0 * k))
        fx, fy, fz = P(mu, 0, 22.0 - 3.0 * k)
        box(flag, fx + c * 1.8, fy + s * 1.8, fz - 1.8, 3.6, 0.2, 1.8, yaw=yaw)
    # proa con mascaron
    bx, by, bz = P(L / 2.0 + 0.6, 0, 5.2)
    cone("gold", bx, by, bz - 0.8, 1.0, 2.0, seg=5)


def ribcage(x, y, z, yaw, scale=1.0, mat="bone"):
    """Esqueleto colosal semienterrado (costillas, columna, craneo) para el desierto."""
    c, s = math.cos(yaw), math.sin(yaw)

    def P(u, v, w):
        return _xf(u * scale, v * scale, w * scale, x, y, z, yaw)
    n = 8
    for k in range(n):
        u = (k - n / 2.0) * 4.2
        R = 9.0 * (1.0 - 0.5 * abs(k - n / 2.0) / (n / 2.0) ** 1.0) + 2.0
        prev = None
        for i in range(9):
            th = math.pi * (0.04 + 0.92 * i / 8.0)
            pt = P(u, math.cos(th) * R * 0.8, math.sin(th) * R)
            if prev is not None:
                box_bar(mat, prev, pt, 0.9 * scale, 0.9 * scale)
            prev = pt
    box_bar(mat, P(-n / 2.0 * 4.2 - 3, 0, 1.0), P(n / 2.0 * 4.2 + 8, 0, 1.0), 1.6 * scale, 1.6 * scale)
    hx, hy, hz = P(-n / 2.0 * 4.2 - 7.0, 0, 3.0)
    box(mat, hx, hy, hz, 8.0 * scale, 5.0 * scale, 4.0 * scale, yaw=yaw)
    for sg in (-1, 1):
        ex, ey, ez = P(-n / 2.0 * 4.2 - 10.5, sg * 1.5, 4.6)
        box("black", ex, ey, ez, 0.6 * scale, 1.4 * scale, 1.4 * scale, yaw=yaw)


def saguaro(x, y, z, h, rng):
    """Cactus columnar con brazos."""
    cyl("cactus", x, y, z, 0.9, h, seg=6, r1=0.8)
    cone("cactus", x, y, z + h, 0.8, 1.2, seg=6)
    for sg in (-1, 1):
        if rng.random() < 0.75:
            zz = z + h * rng.uniform(0.35, 0.6)
            ax = x + sg * 2.2
            cyl("cactus", ax, y, zz + 1.5, 0.6, 0.8, seg=5)
            box_bar("cactus", (x, y, zz), (ax, y, zz + 1.0), 0.9, 0.9)
            cyl("cactus", ax, y, zz + 0.5, 0.65, h * rng.uniform(0.28, 0.45), seg=5, r1=0.55)


def agave(x, y, z, r, mat="cactus"):
    for k in range(8):
        a = TAU * k / 8.0
        dface(mat, (x, y, z + 0.3), (x + math.cos(a - 0.22) * r * 0.3, y + math.sin(a - 0.22) * r * 0.3, z + r * 0.35),
              (x + math.cos(a) * r, y + math.sin(a) * r, z + r * 0.75))
        dface(mat, (x, y, z + 0.3), (x + math.cos(a + 0.22) * r * 0.3, y + math.sin(a + 0.22) * r * 0.3, z + r * 0.35),
              (x + math.cos(a) * r, y + math.sin(a) * r, z + r * 0.75))


# ----------------------------------------------------------------------------
# PLANO DE LA ISLA
# ----------------------------------------------------------------------------
PALACE = (255.0, 0.0)             # Gran Palacio de Alubarna (mesa elevada)
CITY_C = (175.0, 0.0)             # centro de la elipse de la ciudad
CITY_A, CITY_B = 192.0, 176.0     # semiejes (x, y)
CITY_Z0 = 14.0                    # suelo de calle de la ciudad (meseta)
PALACE_Z = 40.0                   # altura de la mesa del palacio
WALL_E = 0.935                    # radio relativo de la muralla
CITY_EDGE = (0.925, 0.99)         # borde de la meseta (smoothstep)
SITES = {
    "port": (-345.0, 0.0),
    "oasis": (-165.0, 215.0),
    "ruins": (-215.0, -215.0),
    "casino": (-62.0, -292.0),
    "tomb": (180.0, -300.0),
    "arena": (310.0, -215.0),
    "tornado": (60.0, 300.0),
    "gardens": (175.0, 245.0),
}
# (x, y, radio plano, radio de mezcla, altura)
FLAT_ZONES = [
    (-345.0, 0.0, 45.0, 85.0, -6.0),
    (-165.0, 215.0, 58.0, 105.0, 1.0),
    (-215.0, -215.0, 55.0, 100.0, 0.0),
    (-62.0, -292.0, 80.0, 120.0, 0.0),
    (180.0, -300.0, 66.0, 110.0, 2.0),
    (310.0, -215.0, 58.0, 100.0, 0.0),
    (175.0, 245.0, 78.0, 118.0, 4.0),
]
# mesetas rocosas sueltas (x, y, radio, altura sobre el suelo)
BUTTES = [
    (110.0, 350.0, 24.0, 30.0), (-300.0, 150.0, 26.0, 30.0), (-325.0, -125.0, 22.0, 28.0),
    (60.0, -190.0, 22.0, 24.0), (-95.0, 320.0, 16.0, 30.0), (-40.0, 345.0, 30.0, 40.0),
]
OASIS_POND_R = 30.0
LAKE_Z = -1.0                     # nivel del agua del lago del oasis
RAMP_STREETS = (0.0, -80.0, 80.0)  # calles este-oeste de la ciudad
AVENUE_X = 110.0                   # avenida norte-sur (puerta N <-> puerta S)
PLAZA = (105.0, 0.0)               # Plaza del Sol (llana)
PLAZA_R = 36.0
STAIR_W = 13.0                     # semiancho de la gran escalera del palacio
STAIR_Y = (-138.0, -100.0)         # tramo (y) de la escalera (de abajo a arriba)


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
    return 1.0 - smooth(CITY_EDGE[0], CITY_EDGE[1], city_e(x, y))


def _gate_pt(x, sgn):
    dx = (x - CITY_C[0]) / CITY_A
    y = sgn * CITY_B * math.sqrt(max(0.0, WALL_E * WALL_E - dx * dx))
    nx, ny = dx / (CITY_A * CITY_A), y / (CITY_B * CITY_B)
    m = math.hypot(nx, ny)
    return (x, y, nx / m, ny / m)


GATES = {
    "oeste": (CITY_C[0] - CITY_A * WALL_E, 0.0, -1.0, 0.0),
    "norte": _gate_pt(AVENUE_X, 1),
    "sur": _gate_pt(AVENUE_X, -1),
}


def mesa_q(x, y):
    """Distancia relativa (superelipse) al centro de la mesa del palacio."""
    return ((abs(x - PALACE[0]) / 102.0) ** 4 + (abs(y - PALACE[1]) / 100.0) ** 4) ** 0.25


def terrace_ramp(x, y):
    """Suelo de calle de la ciudad: sube suave hacia el palacio."""
    s = math.hypot(x - PALACE[0], y / 1.1)
    return CITY_Z0 + 6.0 * (1.0 - smooth(120.0, 200.0, s))


def _plaza_z():
    return round(terrace_ramp(PLAZA[0], PLAZA[1]), 1)


PLAZA_Z = _plaza_z()


def buttes_h(x, y):
    best = 0.0
    for bx, by, br, bh in BUTTES:
        d = math.hypot(x - bx, y - by)
        if d > br * 2.0:
            continue
        ang = math.atan2(y - by, x - bx)
        rr = br * (1.0 + 0.5 * (vnoise(math.cos(ang) * 1.6 + bx * 0.013, math.sin(ang) * 1.6 + by * 0.013, SEED + 40) - 0.5))
        cliff = 1.0 - smooth(rr * 0.82, rr * 1.12, d)
        talus = 1.0 - smooth(rr * 1.0, rr * 2.0, d)
        f = 0.80 * cliff + 0.20 * talus
        top = 1.4 * fbm(x * 0.05, y * 0.05, SEED + 41, 2) * cliff
        best = max(best, bh * f + top)
    return best


def dunes(x, y, e=9.0):
    """Campo de dunas con cara de avalancha asimetrica, llanuras (hamada) y ondulacion fina."""
    wx = x + 150.0 * (fbm(x * 0.0034 + 11.0, y * 0.0034 + 5.0, SEED + 3, 3) - 0.5)
    wy = y + 150.0 * (fbm(x * 0.0034 + 2.0, y * 0.0034 + 17.0, SEED + 4, 3) - 0.5)
    field = smooth(0.36, 0.62, fbm(x * 0.0042, y * 0.0042, SEED + 11, 2))
    ph = wx * 0.0100 + wy * 0.0058
    t = ph - math.floor(ph)
    prof = smooth(0.0, 0.80, t) * (1.0 - smooth(0.80, 1.0, t))
    ph2 = wx * 0.0031 - wy * 0.0022 + 0.3
    t2 = ph2 - math.floor(ph2)
    prof2 = smooth(0.0, 0.70, t2) * (1.0 - smooth(0.70, 1.0, t2))
    h = (3.0 + 6.0 * fbm(x * 0.006, y * 0.006, SEED, 3) + field * 11.0 * prof
         + (2.5 + 6.0 * field) * prof2 + 1.1 * fbm(x * 0.035, y * 0.035, SEED + 9, 2))
    att = 0.30 + 0.70 * smooth(1.02, 1.45, e)         # llanura baja alrededor de la ciudad
    return 2.5 + (h - 2.5) * att


def H(x, y):
    """Altura del terreno. Valores <= BASE_Z + 0.5 = fuera de la isla."""
    r = math.hypot(x, y)
    a = math.atan2(y, x)
    edge = coast_r(a) - r
    if edge < -16.0:
        return BASE_Z
    e = city_e(x, y)
    h = dunes(x, y, e)
    if r > 60.0:
        bh = buttes_h(x, y)
        if bh > 0.0:
            h = max(h, 3.0 + bh)
    # zonas llanas (poblados y monumentos)
    for zx, zy, r0, r1, zz in FLAT_ZONES:
        t = 1.0 - smooth(r0, r1, math.hypot(x - zx, y - zy))
        if t > 0.0:
            h = _lerp(h, zz, t)
    # canon seco: lecho hundido, paredes con grietas laterales y borde irregular
    cs = canyon_span(x)
    if cs > 0.0:
        d = abs(y - road_y(x)) + 16.0 * (fbm(x * 0.018 + 4.0, y * 0.018, SEED + 13, 3) - 0.5) * 2.0
        floor_t = 1.0 - smooth(14.0, 42.0, d)
        bed = -4.0 - 2.0 * (1.0 - smooth(0.0, 12.0, d))
        h = _lerp(h, bed, floor_t * cs)
        wall = smooth(46.0, 66.0, d) * (1.0 - smooth(122.0, 172.0, d))
        top = 32.0 + 9.0 * fbm(x * 0.02, y * 0.02, SEED + 3, 3)
        notch = smooth(0.62, 0.9, vnoise(x * 0.055, y * 0.022, SEED + 77))
        top -= 11.0 * notch * smooth(0.0, 1.0, (d - 60.0) / 40.0)
        h = _lerp(h, top, wall * cs)
    # ciudad amurallada: meseta, rampas en las puertas, mesa del palacio y gran escalera
    cm = city_mask(x, y)
    ramp = 0.0
    for gx, gy, nx, ny in GATES.values():
        along = (x - gx) * nx + (y - gy) * ny
        lat = -(x - gx) * ny + (y - gy) * nx
        if along > -8.0 and along < 56.0 and abs(lat) < 18.0:
            ramp = max(ramp, (1.0 - smooth(10.0, 17.0, abs(lat))) * smooth(-8.0, 0.0, along) * (1.0 - smooth(4.0, 56.0, along)))
    if cm > 0.0 or ramp > 0.0:
        city_h = terrace_ramp(x, y)
        mq = mesa_q(x, y)
        city_h = max(city_h, PALACE_Z * (1.0 - smooth(0.93, 1.0, mq)))
        if abs(x - PALACE[0]) < STAIR_W + 6.0:
            lat = 1.0 - smooth(STAIR_W - 2.0, STAIR_W + 6.0, abs(x - PALACE[0]))
            t = _clamp((y - STAIR_Y[0]) / (STAIR_Y[1] - STAIR_Y[0]), 0.0, 1.0)
            base = terrace_ramp(x, STAIR_Y[0])
            city_h = max(city_h, base + (PALACE_Z - base) * t * lat)
        pz = 1.0 - smooth(PLAZA_R - 2.0, PLAZA_R + 6.0, math.hypot(x - PLAZA[0], y - PLAZA[1]))
        if pz > 0.0:
            city_h = _lerp(city_h, PLAZA_Z, pz)
        st = 0.0
        for yk in RAMP_STREETS:
            st = max(st, 1.0 - smooth(4.0, 7.0, abs(y - yk)))
        st = max(st, 1.0 - smooth(4.0, 7.0, abs(x - AVENUE_X)))
        city_h -= 0.7 * st
        h = _lerp(h, city_h, max(cm, ramp))
    # oasis: cubeta del estanque
    od = math.hypot(x - SITES["oasis"][0], y - SITES["oasis"][1])
    if od < OASIS_POND_R + 10.0:
        lt = _clamp((OASIS_POND_R + 10.0 - od) / 20.0, 0.0, 1.0)   # pendiente suave hacia el agua
        h = _lerp(h, LAKE_Z - 2.0, lt)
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
# TERRENO (triangulos con luz horneada y estratos coherentes)
# ----------------------------------------------------------------------------
SUN = (-0.55, -0.45, 0.70)
_sl = math.sqrt(sum(v * v for v in SUN))
SUN = tuple(v / _sl for v in SUN)
SAND = ("sand_shadow", "sand_lo", "sand_b", "sand_a", "sand_c", "sand_hi")
REDS = ("crim_lo", "sand_crimson", "sand_red", "red_hi")
STRATA = ("rock_cream", "rock_gold", "rock", "rock_red", "rock_umber", "rock_red", "rock", "rock_light")


def strata(h, x, y):
    k = (h + 80.0) / 4.4 + 1.8 * (vnoise(x * 0.025, y * 0.025, SEED + 61) - 0.5)
    return STRATA[int(math.floor(k)) % len(STRATA)]


def on_street(x, y):
    for yk in RAMP_STREETS:
        if abs(y - yk) < 6.0:
            return True
    return abs(x - AVENUE_X) < 6.0


def terrain_material(x, y, h, n):
    nx, ny, nz = n
    nz = max(nz, 1e-3)
    slope = math.sqrt(max(0.0, 1.0 - nz * nz)) / nz
    lam = nx * SUN[0] + ny * SUN[1] + nz * SUN[2]
    e = city_e(x, y)
    cm = 1.0 - smooth(CITY_EDGE[0], CITY_EDGE[1], e)
    # --- ciudad
    if cm > 0.55 and h > 8.0:
        if slope > 0.6:
            return "stone"
        pr = math.hypot(x - PLAZA[0], y - PLAZA[1])
        if pr < PLAZA_R:
            if pr < 15.0:
                return "stone"
            if pr < 21.0:
                return "plaster_warm"
            if pr < 25.0:
                return "paving"
            if pr < 28.0:
                return "plaster_rose"
            return "paving"
        if mesa_q(x, y) < 0.96:
            return "paving" if (int(math.floor(x / 14.0)) + int(math.floor(y / 14.0))) % 2 == 0 else "plaster_warm"
        if on_street(x, y):
            return "road"
        return "paving" if vnoise(x * 0.08, y * 0.08, SEED + 5) > 0.35 else "plaster_warm"
    # --- acantilados (costa, canon, mesetas) con estratos
    if slope > 0.95:
        if e < 1.02 and cm > 0.1:
            return "stone"
        return strata(h, x, y)
    # --- canon: lecho seco y ruta de caravanas
    cs = canyon_span(x)
    dd = abs(y - road_y(x))
    if cs > 0.3 and h < 2.0 and dd < 70.0:
        if dd < 8.0:
            return "road"
        return "sand_c" if vnoise(x * 0.1, y * 0.1, SEED + 8) > 0.45 else "sand_lo"
    # --- oasis y jardines: cesped
    od = math.hypot(x - SITES["oasis"][0], y - SITES["oasis"][1])
    if od < 66.0:
        g = (1.0 - od / 66.0) * 1.15 + 0.4 * (vnoise(x * 0.07, y * 0.07, SEED + 21) - 0.5)
        if g > 0.5:
            return "grass_dark" if vnoise(x * 0.12, y * 0.12, SEED + 22) > 0.55 else "grass"
        if g > 0.3:
            return "sand_c"
    gx_, gy_ = SITES["gardens"]
    gd = math.hypot(x - gx_, y - gy_)
    if gd < 78.0:
        g = vnoise(x * 0.06, y * 0.06, SEED + 23) + 0.25 * (1.0 - gd / 78.0)
        if g > 0.62:
            return "grass_dark"
        if g > 0.38:
            return "grass"
        return "sand_c"
    # --- puerto: arena clara y mojada
    pdist = math.hypot(x - SITES["port"][0], y - SITES["port"][1])
    if pdist < 50.0 and h < 0.0:
        return "sand_hi" if vnoise(x * 0.07, y * 0.07, SEED + 27) > 0.35 else "sand_c"
    # --- desierto: arena con luz horneada; regiones carmesi al este
    xn = x / COAST_R
    rn = math.hypot(x, y) / COAST_R
    reg = fbm(x * 0.0085, y * 0.0085, SEED + 31, 3)
    crim = 0.55 * smooth(-0.15, 0.75, xn) + 0.30 * smooth(0.55, 0.95, rn) + 1.0 * (reg - 0.5)
    micro = vnoise(x * 0.05, y * 0.05, SEED + 37) - 0.5
    if h > 22.0:      # cima de mesa: roca de remate clara con manchas
        return "rock_cream" if micro > -0.12 else "rock_gold"
    if crim > 0.30:
        v = 1.6 + 3.6 * (lam - 0.62) + 0.55 * micro
        return REDS[int(_clamp(round(v), 0, len(REDS) - 1))]
    v = 2.7 + 4.2 * (lam - 0.62) + 0.6 * micro + 1.0 * (reg - 0.5)
    return SAND[int(_clamp(round(v), 0, len(SAND) - 1))]


SUBDIV = 4   # las celdas empinadas se parten en SUBDIV x SUBDIV para que los estratos no queden dentados


def _emit_cell(x0, y0, x1, y1, h00, h10, h11, h01):
    v00, v10, v11, v01 = (x0, y0, h00), (x1, y0, h10), (x1, y1, h11), (x0, y1, h01)
    if abs(h00 - h11) < abs(h10 - h01):
        tris = ((v00, v10, v11), (v00, v11, v01))
    else:
        tris = ((v00, v10, v01), (v10, v11, v01))
    hcell = (h00 + h10 + h11 + h01) / 4.0
    for a, b, c in tris:
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        m = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        cx, cy = (a[0] + b[0] + c[0]) / 3.0, (a[1] + b[1] + c[1]) / 3.0
        face(terrain_material((x0 + x1) / 2.0 if abs(nz / m) < 0.55 else cx,
                              (y0 + y1) / 2.0 if abs(nz / m) < 0.55 else cy, hcell, (nx / m, ny / m, nz / m)), a, b, c)


def build_terrain():
    ext = COAST_R * 1.12
    n = int(2 * ext / GRID) + 1
    xs = [-ext + i * GRID for i in range(n)]
    hmap = [[H(xs[i], xs[j]) for j in range(n)] for i in range(n)]
    cells = 0
    for i in range(n - 1):
        for j in range(n - 1):
            h00, h10, h11, h01 = hmap[i][j], hmap[i + 1][j], hmap[i + 1][j + 1], hmap[i][j + 1]
            hi, lo = max(h00, h10, h11, h01), min(h00, h10, h11, h01)
            if hi <= BASE_Z + 0.5:
                continue
            x0, y0 = xs[i], xs[j]
            x1, y1 = xs[i + 1], xs[j + 1]
            if hi - lo > 4.5 and lo > BASE_Z + 0.5:
                k = SUBDIV
                sx = [x0 + (x1 - x0) * a / k for a in range(k + 1)]
                sy = [y0 + (y1 - y0) * b / k for b in range(k + 1)]
                sub = [[(h00 if (a == 0 and b == 0) else h10 if (a == k and b == 0) else h11 if (a == k and b == k)
                         else h01 if (a == 0 and b == k) else H(sx[a], sy[b])) for b in range(k + 1)] for a in range(k + 1)]
                for a in range(k):
                    for b in range(k):
                        _emit_cell(sx[a], sy[b], sx[a + 1], sy[b + 1], sub[a][b], sub[a + 1][b], sub[a + 1][b + 1], sub[a][b + 1])
            else:
                _emit_cell(x0, y0, x1, y1, h00, h10, h11, h01)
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


def ball_lamp(x, y, z):
    return  # faroles eliminados
    """Farola: globo de vidrio azul claro con remate dorado (cubo bajo poligonos)."""
    rr = 1.1
    for ax, ay in ((1, 0), (0, 1)):
        p = [(x - ax * rr, y - ay * rr, z - rr), (x + ax * rr, y + ay * rr, z - rr),
             (x + ax * rr, y + ay * rr, z + rr), (x - ax * rr, y - ay * rr, z + rr)]
        dface("glow", *p)
    cone("gold", x, y, z + rr, 1.0, 1.2, seg=6)


def tent(x, y, z, yaw, mat):
    cone(mat, x, y, z, 8.0, 7.5, seg=4)
    cyl("wood", x, y, z, 0.25, 8.0, seg=5)


def camel(x, y, z):
    box("camel", x, y, z + 3.5, 6.0, 2.6, 3.0)
    box("camel", x + 3.0, y, z + 6.5, 2.2, 1.8, 2.4)
    box("camel", x - 1.6, y, z + 6.8, 1.0, 1.0, 2.8)
    for dx, dy in ((-2.0, -0.8), (-2.0, 0.8), (1.6, -0.8), (1.6, 0.8)):
        cyl("camel", x + dx, y + dy, z, 0.5, 3.6, seg=5)


def statue(x, y, mat="stone"):
    """Guardian de piedra sobre peana dorada."""
    z = H(x, y)
    box("gold", x, y, z, 6.0, 6.0, 1.6)
    box(mat, x, y, z + 1.6, 4.6, 4.6, 4.0)
    cyl(mat, x, y, z + 5.6, 1.8, 9.0, seg=10, r1=1.2)
    cone("gold", x, y, z + 14.6, 1.4, 3.0, seg=6)




# ----------------------------------------------------------------------------
# ARQUITECTURA: casas, muralla, puertas, plaza, palacio
# ----------------------------------------------------------------------------
ROOF_MATS = ("azure", "turquoise", "lapis", "dome_green", "red", "dome_pink")
SHUTTER = ("azure", "turquoise", "red", "wood")


def _facing(nx, ny):
    """yaw para que la fachada (-y local) mire hacia (nx, ny)."""
    return math.atan2(nx, -ny)


def house(x, y, w, d, h, kind, seed, base=None, yaw=0.0, wall="plaster_warm", roofmat="azure"):
    """Casa de adobe con zocalo, cornisa, ventanas en arco, puerta, toldo y remate variado."""
    rr = random.Random(seed)
    z0 = base if base is not None else gz_min(x, y, w, d) - 0.6
    top = z0 + h
    c, s = math.cos(yaw), math.sin(yaw)

    def W(u, v):
        return (x + u * c - v * s, y + u * s + v * c)
    box(wall, x, y, z0, w, d, h, yaw=yaw)
    box("stone", x, y, z0, w + 0.5, d + 0.5, 1.1, yaw=yaw)
    box("plaster", x, y, top - 1.0, w + 0.9, d + 0.9, 1.0, yaw=yaw)
    floors = 1 if h < 11.5 else (2 if h < 18.5 else 3)
    fh = h / floors
    ncol = max(1, int(w // 6.2))
    door_k = ncol // 2
    shut = rr.choice(SHUTTER) if rr.random() < 0.55 else None
    for fl in range(floors):
        zf = z0 + fl * fh
        for k in range(ncol):
            u = -w / 2.0 + (k + 0.5) * w / ncol
            px, py = W(u, -d / 2.0)
            if fl == 0 and k == door_k:
                arch_decal("wood_dark", px, py, z0 + 0.1, 3.0, 5.2, yaw, off=0.1)
                continue
            arch_decal("window", px, py, zf + fh * 0.36, 2.2, min(4.2, fh * 0.46), yaw, off=0.1)
            if shut and k % 2 == 0:
                for sg in (-1, 1):
                    sx_, sy_ = W(u + sg * 1.55, -d / 2.0 - 0.15)
                    box(shut, sx_, sy_, zf + fh * 0.36, 0.7, 0.3, 3.4, yaw=yaw)
        if fl > 0 and rr.random() < 0.6:
            px, py = W(rr.uniform(-w * 0.2, w * 0.2), -d / 2.0 - 0.9)
            box("wood", px, py, zf + 0.5, w * 0.4, 1.8, 0.5, yaw=yaw)
            for q in range(4):
                bx_, by_ = W(-w * 0.2 + q * w * 0.4 / 3.0, -d / 2.0 - 1.7)
                box("wood_dark", bx_, by_, zf + 1.0, 0.25, 0.25, 1.1, yaw=yaw)
    if rr.random() < 0.45:
        px, py = W(rr.uniform(-w * 0.2, w * 0.2), -d / 2.0 - 0.1)
        awning(rr.choice(("red", "cloth", "azure", "terracotta")), px, py, z0 + 5.8, w * 0.42, 2.6, yaw,
               stripe="cloth" if rr.random() < 0.5 else None)
    # remate
    if kind == "dome":
        onion(roofmat, x, y, top, min(w, d) * 0.42, min(w, d) * 0.92, seg=12)
        cone("gold", x, y, top + min(w, d) * 0.92, 0.3, 2.4, seg=5)
        if rr.random() < 0.5:
            for sg in (-1, 1):
                ax, ay = W(sg * (w / 2.0 - 1.5), d / 2.0 - 1.5)
                dome("plaster", ax, ay, top, 1.7, sz=0.8, seg=8, rings=3)
    elif kind == "pitch":
        hip_roof("terracotta", x, y, top, w, d, 4.2, yaw=yaw)
        px, py = W(w * 0.2, 0.0)
        cyl("plaster", px, py, top + 2.0, 0.9, 3.4, seg=6)
    else:
        for sg in (-1, 1):
            ax, ay = W(sg * w / 2.0, 0.0)
            box("plaster", ax, ay, top, 0.8, d + 0.9, 1.0, yaw=yaw)
            bx_, by_ = W(0.0, sg * d / 2.0)
            box("plaster", bx_, by_, top, w + 0.9, 0.8, 1.0, yaw=yaw)
        r = rr.random()
        if r < 0.3:                      # deposito de agua
            tx, ty = W(w * 0.22, d * 0.2)
            cyl("terracotta", tx, ty, top + 1.0, 1.5, 2.2, seg=8)
            cone("wood_dark", tx, ty, top + 3.2, 1.7, 0.9, seg=8)
        elif r < 0.55:                   # cuarto de escalera con cupulita
            tx, ty = W(-w * 0.2, d * 0.15)
            box(wall, tx, ty, top, 4.6, 4.6, 3.4, yaw=yaw)
            dome(roofmat, tx, ty, top + 3.4, 2.4, sz=0.9, seg=8, rings=3)
        elif r < 0.8:                    # tendedero
            ax, ay = W(-w * 0.3, -d * 0.1)
            bx_, by_ = W(w * 0.3, -d * 0.1)
            cyl("wood", ax, ay, top + 1.0, 0.18, 3.0, seg=4)
            cyl("wood", bx_, by_, top + 1.0, 0.18, 3.0, seg=4)
            for q in range(4):
                u = -w * 0.3 + (q + 0.5) * w * 0.6 / 4.0
                px, py = W(u, -d * 0.1)
                dface(rr.choice(("red", "cloth", "azure", "flower_yellow")), (px - 0.7 * c, py - 0.7 * s, top + 3.7),
                      (px + 0.7 * c, py + 0.7 * s, top + 3.7), (px + 0.7 * c, py + 0.7 * s, top + 2.2),
                      (px - 0.7 * c, py - 0.7 * s, top + 2.2))
        else:                            # pergola de madera
            px, py = W(0.0, 0.0)
            for sx_ in (-1, 1):
                for sy_ in (-1, 1):
                    qx, qy = W(sx_ * w * 0.25, sy_ * d * 0.25)
                    cyl("wood", qx, qy, top + 1.0, 0.2, 3.0, seg=4)
            box("cloth", px, py, top + 4.0, w * 0.6, d * 0.6, 0.25, yaw=yaw)


def tower_house(x, y, w, h, seed, base=None, roofmat="azure"):
    """Torre-mansion cuadrada con balcon y cupula: da silueta a los barrios altos."""
    z0 = base if base is not None else gz_min(x, y, w, w) - 0.6
    house(x, y, w, w, h, "dome", seed, base=z0, wall="plaster_rose", roofmat=roofmat)
    box("gold", x, y, z0 + h * 0.52, w + 1.2, w + 1.2, 0.7)


def alley_cloth(x0, y0, x1, y1, z, mat):
    """Tela colgada entre dos fachadas sobre la calle."""
    dface(mat, (x0, y0, z), (x1, y1, z), (x1, y1, z - 2.4), (x0, y0, z - 2.4))


def city(seed):
    rng = random.Random(seed + 201)
    grid = 19.5
    placed = 0
    heights = []
    for ix in range(-12, 13):
        for iy in range(-12, 13):
            x = CITY_C[0] + ix * grid + rng.uniform(-3.0, 3.0)
            y = CITY_C[1] + iy * grid * 0.95 + rng.uniform(-3.0, 3.0)
            e = city_e(x, y)
            if e > 0.86:
                continue
            if mesa_q(x, y) < 1.10:
                continue
            if abs(x - PALACE[0]) < 28.0 and STAIR_Y[0] - 14.0 < y < STAIR_Y[1] + 6.0:
                continue
            if math.hypot(x - PLAZA[0], y - PLAZA[1]) < PLAZA_R + 11.0:
                continue
            if any(abs(y - yk) < 10.0 for yk in RAMP_STREETS) or abs(x - AVENUE_X) < 10.0:
                continue
            pf = _clamp(1.0 - (math.hypot(x - PALACE[0], y) - 120.0) / 230.0, 0.0, 1.0)
            w = rng.uniform(11.5, 16.5)
            d = rng.uniform(11.0, 15.0)
            h = 8.5 + 9.0 * pf + rng.uniform(0.0, 6.0)
            r = rng.random()
            if e > 0.72:
                wall = "mud" if r < 0.45 else "plaster_warm"
                h = min(h, 13.0)
            else:
                wall = "plaster_warm" if r < 0.3 else ("plaster" if r < 0.55 else ("plaster_rose" if r < 0.8 else "sand_hi"))
            style = rng.random()
            roofmat = rng.choice(ROOF_MATS)
            if style < 0.14 + 0.18 * pf:
                kind = "dome"
            elif style < 0.40:
                kind = "pitch"
            else:
                kind = "flat"
            yaw = 0.0 if y < CITY_C[1] else math.pi
            if kind == "dome" and pf > 0.45 and rng.random() < 0.35:
                tower_house(x, y, min(w, d) * 0.9, h + 7.0, ix * 31 + iy, roofmat=roofmat)
            else:
                house(x, y, w, d, h, kind, ix * 31 + iy + 7, yaw=yaw, wall=wall, roofmat=roofmat)
            placed += 1
    # farolas de laton a lo largo de calles y avenida
    for yk in RAMP_STREETS:
        for k in range(-9, 10):
            fx = CITY_C[0] + k * 20.0
            if city_e(fx, yk) > 0.88 or mesa_q(fx, yk) < 1.05 or math.hypot(fx - PLAZA[0], yk - PLAZA[1]) < PLAZA_R + 4.0:
                continue
            fz = gz(fx, yk + 7.5)
            ball_lamp(fx, yk + 7.5, fz + 6.8)
    for k in range(-7, 8):
        fy = k * 20.0
        if city_e(AVENUE_X, fy) > 0.9 or abs(fy) < PLAZA_R + 6.0:
            continue
        fz = gz(AVENUE_X + 7.5, fy)
        ball_lamp(AVENUE_X + 7.5, fy, fz + 6.8)
    # telas de colores sobre las calles
    for _ in range(40):
        yk = rng.choice(RAMP_STREETS)
        x = CITY_C[0] + rng.uniform(-150.0, 90.0)
        if city_e(x, yk) > 0.8 or mesa_q(x, yk) < 1.2 or math.hypot(x - PLAZA[0], yk - PLAZA[1]) < PLAZA_R + 12.0:
            continue
        z = gz(x, yk) + 9.5
        alley_cloth(x, yk - 9.0, x, yk + 9.0, z, rng.choice(("red", "azure", "cloth", "flower_yellow", "terracotta")))
    # minaretes dentro de la ciudad
    for ang in (110.0, 150.0, 210.0, 250.0):
        a = math.radians(ang)
        mx = CITY_C[0] + 0.80 * CITY_A * math.cos(a)
        my = CITY_C[1] + 0.80 * CITY_B * math.sin(a)
        minaret(mx, my, gz(mx, my) + 0.5, h=54.0)
    return placed


# ----------------------------------------------------------------------------
# PLAZA DEL SOL
# ----------------------------------------------------------------------------
def plaza_market():
    """Plaza del Sol: fuente de tres niveles, soportal circular, toldos y mercado de especias."""
    px, py = PLAZA
    z = PLAZA_Z
    ring_prism("stone", "plaster", px, py, z, 0.0, 13.0, 1.6, seg=28)
    ring_prism("stone", "stone", px, py, z + 1.6, 10.0, 11.4, 1.1, seg=28)
    cyl("water", px, py, z + 2.0, 10.0, 0.4, seg=26)
    cyl("stone", px, py, z + 2.4, 3.2, 2.0, seg=12, r1=2.6)
    ring_prism("stone", "stone", px, py, z + 4.4, 0.0, 5.2, 1.0, seg=16)
    cyl("water", px, py, z + 5.4, 4.4, 0.3, seg=16)
    cyl("stone", px, py, z + 5.4, 1.2, 4.6, seg=8, r1=0.9)
    cyl("water", px, py, z + 10.0, 1.9, 0.3, seg=10)
    cone("gold", px, py, z + 10.4, 0.8, 3.0, seg=6)
    for k in range(8):                       # surtidores
        a = TAU * k / 8.0
        cone("glow", px + math.cos(a) * 7.0, py + math.sin(a) * 7.0, z + 2.3, 0.5, 3.2, seg=4)
    # soportal circular con arcos
    n = 16
    rad = 31.0
    for k in range(n):
        a = TAU * (k + 0.5) / n
        ax_, ay_ = px + math.cos(a) * rad, py + math.sin(a) * rad
        if abs(ay_ - py) < 5.0 or abs(ax_ - AVENUE_X) < 7.0:
            continue
        arched_wall("plaster_warm", ax_, ay_, gz(ax_, ay_) - 0.4, a + math.pi / 2.0, 2.0 * math.pi * rad / n + 0.2,
                    10.0, 6.0, 7.8, 1.6, seg=6, mat_in="stone")
        box("gold", ax_, ay_, gz(ax_, ay_) + 9.6, 2.0 * math.pi * rad / n + 0.2, 1.8, 0.6, yaw=a + math.pi / 2.0)
    # toldos y puestos
    rng = random.Random(77)
    for i in range(6):
        tx = PLAZA[0] + 56.0 + (i % 3) * 14.0
        ty = PLAZA[1] - 26.0 + (i // 3) * 36.0
        zz = gz(tx, ty)
        box("wood", tx, ty, zz, 8.0, 4.0, 1.4)
        for sx_ in (-1, 1):
            cyl("wood", tx + sx_ * 4.2, ty - 3.2, zz, 0.3, 8.0, seg=5)
            cyl("wood", tx + sx_ * 4.2, ty + 3.2, zz, 0.3, 8.0, seg=5)
        awning("red" if i % 2 == 0 else "azure", tx, ty + 4.4, zz + 8.0, 10.0, 8.8, math.pi, drop=1.8, stripe="cloth")
        for q in range(3):
            cyl(rng.choice(("gold", "terracotta", "red", "brass")), tx - 2.5 + q * 2.5, ty, zz + 1.4, 0.9, 1.0, seg=6, r1=0.5)
    for k in range(10):                       # cajones y sacos de especias
        sx_ = PLAZA[0] - 56.0 + (k % 5) * 6.0
        sy_ = PLAZA[1] - 32.0 + (k // 5) * 64.0
        box("gold" if k % 2 == 0 else "brass", sx_, sy_, gz(sx_, sy_), 3.4, 3.4, 2.2)
        dome(rng.choice(("red", "gold", "terracotta")), sx_ + 3.5, sy_, gz(sx_, sy_), 1.6, sz=0.8, seg=7, rings=3)


# ----------------------------------------------------------------------------
# PALACIO DE ALUBARNA
# ----------------------------------------------------------------------------
def palace():
    """Palacio sobre su mesa: galeria de arcos, ala de domos, gran cupula, torres y puerta monumental."""
    px, py = PALACE
    z = H(px, py) + 0.4
    box("plaster", px, py, z - 1.4, 178.0, 122.0, 1.8)                     # podio
    box("paving", px, py + 2.0, z + 0.4, 170.0, 112.0, 0.3)
    box("plaster_warm", px, py - 4.0, z + 0.6, 112.0, 62.0, 30.0)          # cuerpo central
    box("stone", px, py - 4.0, z + 0.6, 114.0, 64.0, 2.4)                  # zocalo
    box("plaster", px - 54.0, py, z + 0.6, 44.0, 84.0, 26.0)               # alas
    box("plaster", px + 54.0, py, z + 0.6, 44.0, 84.0, 26.0)
    for sx_ in (-1, 1):                                                    # ventanales de las alas
        for k in range(6):
            wy = py - 33.0 + k * 13.0
            arch_decal("window", px + sx_ * 54.0 + sx_ * 22.1, wy, z + 8.0, 3.4, 9.0, math.pi / 2.0 * (-sx_) + 0.0, off=0.1)
    # galeria de arcos en la fachada (sur)
    gal_y = py - 42.0
    arcade("plaster", px, gal_y, z + 0.6, 0.0, 9, 11.6, 24.0, 7.2, 15.0, 3.0, mat_in="stone")
    box("plaster", px, py - 38.0, z + 24.6, 106.0, 11.0, 2.2)              # losa de la galeria
    battlement("plaster", (px - 53.0, py - 43.0), (px + 53.0, py - 43.0), z + 26.8, 1.0, mh=2.0)
    for k in range(9):                                                     # fondo oscuro tras cada arco + dorados
        ax = px + (k - 4.0) * 11.6
        arch_decal("window", ax, py - 35.1, z + 0.8, 5.4, 12.5, 0.0, off=0.0)
        box("gold", ax, py - 43.7, z + 15.9, 8.0, 0.5, 0.8)
        cyl("gold", ax, py - 44.2, z + 24.6, 0.9, 2.6, seg=5, r1=0.5)
    for sgn in (-1, 1):                                                    # almenas de las alas
        battlement("plaster", (px + sgn * 75.5, py - 40.0), (px + sgn * 75.5, py + 40.0), z + 26.6, 1.0, mh=2.0)
    # gran cupula central
    cyl("brass", px, py - 4.0, z + 30.6, 17.0, 3.0, seg=32)
    cyl("plaster_warm", px, py - 4.0, z + 33.6, 15.0, 6.0, seg=32)
    for k in range(12):
        a = TAU * k / 12.0
        arch_decal("window", px + math.cos(a) * 15.05, py - 4.0 + math.sin(a) * 15.05, z + 34.6, 2.4, 4.0, a - math.pi / 2.0, off=0.0)
    cyl("brass", px, py - 4.0, z + 39.6, 16.5, 1.4, seg=32)
    dome("azure", px, py - 4.0, z + 41.0, 18.0, sz=1.3, seg=32, rings=7)
    for k in range(8):                                                     # nervios dorados
        a = TAU * k / 8.0
        prev = None
        for j in range(8):
            th = (math.pi / 2.0) * j / 7.0
            rr_ = 18.2 * math.cos(th)
            pt = (px + math.cos(a) * rr_, py - 4.0 + math.sin(a) * rr_, z + 41.0 + 1.3 * 18.2 * math.sin(th))
            if prev is not None:
                box_bar("gold", prev, pt, 0.6, 0.6)
            prev = pt
    cone("gold", px, py - 4.0, z + 41.0 + 23.0, 1.2, 14.0, seg=8)
    cyl("gold", px, py - 4.0, z + 41.0 + 23.0 + 5.0, 3.0, 0.7, seg=12)
    # cupulas satelite
    for mat, dx, dy, r in (("gold", -28.0, -4.0, 11.0), ("dome_green", 28.0, -4.0, 11.0),
                           ("gold", -22.0, -30.0, 8.0), ("azure", 22.0, -30.0, 8.0),
                           ("dome_pink", -54.0, -30.0, 12.0), ("azure", 54.0, -30.0, 12.0),
                           ("dome_pink", -54.0, 32.0, 12.0), ("dome_green", 54.0, 32.0, 12.0),
                           ("turquoise", -54.0, 2.0, 7.0), ("turquoise", 54.0, 2.0, 7.0)):
        zb = z + 30.6 if abs(dx) < 40.0 else z + 26.6
        cyl("plaster", px + dx, py + dy, zb - 0.6, r * 0.95, 2.4, seg=14)
        onion(mat, px + dx, py + dy, zb + 1.8, r, r * 1.7, seg=14)
        cone("gold", px + dx, py + dy, zb + 1.8 + r * 1.7, 0.45, 3.6, seg=6)
    # torres de esquina
    for sx_, sy_ in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        tx, ty = px + sx_ * 76.0, py + sy_ * 52.0
        cyl("plaster", tx, ty, z + 0.6, 7.8, 42.0, seg=16, r1=6.6)
        cyl("brass", tx, ty, z + 18.0, 7.6, 1.0, seg=16)
        cyl("brass", tx, ty, z + 30.0, 7.0, 1.0, seg=16)
        cyl("brass", tx, ty, z + 42.6, 8.2, 2.0, seg=16)
        for k in range(8):
            a = TAU * k / 8.0
            arch_decal("window", tx + math.cos(a) * 7.0, ty + math.sin(a) * 7.0, z + 34.0, 1.8, 4.0, a - math.pi / 2.0, off=0.0)
        onion("azure" if sx_ * sy_ > 0 else "gold", tx, ty, z + 44.6, 8.6, 18.0, seg=14)
        cone("gold", tx, ty, z + 62.6, 0.6, 9.0, seg=6)
        flag_pole(tx, ty, z + 71.6, h=12.0, mat="red" if sx_ > 0 else "azure")
    # jardines colgantes en los tejados de las alas
    rng = random.Random(404)
    for sx_ in (-1, 1):
        for k in range(3):
            gx_, gy_ = px + sx_ * 54.0, py - 18.0 + k * 22.0
            box("grass", gx_, gy_, z + 26.6, 14.0, 12.0, 0.5)
            for q in range(3):
                qx, qy = gx_ + rng.uniform(-4, 4), gy_ + rng.uniform(-3, 3)
                cyl("wood", qx, qy, z + 27.1, 0.25, 3.4, seg=5)
                dome("leaf", qx, qy, z + 29.6, 2.0, sz=0.8, seg=7, rings=3)
    # puerta monumental al remate de la escalera
    gy0 = py - 82.0
    box("paving", px, gy0 + 4.0, z - 0.2, 70.0, 34.0, 0.5)
    arched_wall("plaster_warm", px, gy0, z - 0.2, 0.0, 52.0, 30.0, 14.0, 20.0, 9.0, seg=10, mat_in="stone")
    for sgn in (-1, 1):
        round_tower("plaster", px + sgn * 33.0, gy0, z - 0.2, 7.0, 34.0, cap="onion", capmat="gold", seg=14)
        box("gold", px + sgn * 15.0, gy0 - 4.6, z + 20.0, 4.0, 0.5, 8.0)
    box("gold", px, gy0, z + 29.8, 53.0, 9.6, 1.0)
    battlement("plaster", (px - 26.0, gy0), (px + 26.0, gy0), z + 30.8, 1.0, mh=2.0)
    cone("gold", px, gy0, z + 31.0, 1.8, 6.0, seg=6)
    for k in range(4):                                                     # farolas del antepatio
        ball_lamp(px - 19.0 + k * 12.7, gy0 - 10.0, z + 5.0)
    # gran escalera: peldanos sobre la rampa del terreno + balaustradas
    base = terrace_ramp(px, STAIR_Y[0])
    stairs("stone", px, STAIR_Y[0], base, px, STAIR_Y[1], PALACE_Z, STAIR_W * 1.5, 26, base_z=base - 6.0, mat_top="plaster_warm")
    for sg in (-1, 1):
        x_ = px + sg * (STAIR_W * 0.75 + 1.8)
        box_bar("plaster", (x_, STAIR_Y[0], base + 2.0), (x_, STAIR_Y[1], PALACE_Z + 2.0), 2.4, 4.0)
        box_bar("gold", (x_, STAIR_Y[0], base + 4.2), (x_, STAIR_Y[1], PALACE_Z + 4.2), 2.8, 0.5)
        for k in range(4):
            t = k / 3.0
            lamp_y = STAIR_Y[0] + t * (STAIR_Y[1] - STAIR_Y[0])
            ball_lamp(x_, lamp_y, base + (PALACE_Z - base) * t + 5.4)
    for sgn in (-1, 1):
        statue(px + sgn * 24.0, STAIR_Y[0] - 8.0)


# ----------------------------------------------------------------------------
# VEGETACION, ANIMALES Y PROPS
# ----------------------------------------------------------------------------
def palm(x, y, z, rng, h=None):
    """Palmera datilera: tronco curvo en tramos, corona de frondas colgantes y datiles."""
    h = h or rng.uniform(16.0, 26.0)
    lean = rng.uniform(0.05, 0.28) * rng.choice((-1, 1))
    dirn = rng.uniform(0.0, TAU)
    pts = []
    for k in range(5):
        t = k / 4.0
        off = lean * h * t * t * 0.55
        pts.append((x + math.cos(dirn) * off, y + math.sin(dirn) * off, z + h * t))
    for k in range(4):
        r0 = 1.0 - 0.13 * k
        cyl("wood" if k % 2 == 0 else "wood_dark", pts[k][0], pts[k][1], pts[k][2], r0, h / 4.0 + 0.2, seg=6, r1=r0 * 0.88)
    cx_, cy_, cz_ = pts[4]
    for k in range(9):
        a = TAU * k / 9.0 + rng.uniform(-0.15, 0.15)
        ca, sa = math.cos(a), math.sin(a)
        wd = 1.2
        px_, py_ = -sa * wd, ca * wd
        stations = ((0.0, 0.8, 0.9), (3.2, 1.8, 1.5), (6.6, 0.8, 1.1), (9.6, -2.0, 0.5))
        prev = None
        for dist, dz, wid in stations:
            q = ((cx_ + ca * dist - px_ * wid / 1.2, cy_ + sa * dist - py_ * wid / 1.2, cz_ + dz),
                 (cx_ + ca * dist + px_ * wid / 1.2, cy_ + sa * dist + py_ * wid / 1.2, cz_ + dz))
            if prev is not None:
                dface("leaf" if k % 2 == 0 else "leaf_dark", prev[0], prev[1], q[1], q[0])
            prev = q
    for k in range(3):
        a = TAU * k / 3.0
        cyl("wood_dark", cx_ + math.cos(a) * 0.9, cy_ + math.sin(a) * 0.9, cz_ - 1.2, 0.5, 1.0, seg=5)


def camel(x, y, z, yaw=0.0, load=True):
    """Camello facetado con joroba, cuello inclinado, cabeza, patas, cola y manta."""
    def P(u, v, w):
        return _xf(u, v, w, x, y, z, yaw)
    bx, by, bz = P(0, 0, 3.6)
    box("camel", bx, by, bz, 6.2, 2.4, 2.8, yaw=yaw)
    hx, hy, hz = P(0.2, 0, 6.4)
    cone("camel", hx, hy, hz - 0.2, 1.3, 2.0, seg=5)
    box_bar("camel", P(2.6, 0, 5.6), P(3.9, 0, 8.4), 1.0, 1.0)
    hx, hy, hz = P(4.7, 0, 8.7)
    box("camel", hx, hy, hz - 0.6, 2.2, 1.1, 1.1, yaw=yaw)
    box("camel", *P(5.6, 0, 8.1)[:2], P(0, 0, 8.1)[2], 1.0, 0.8, 0.7, yaw=yaw)
    for dx, dy in ((-2.2, -0.8), (-2.2, 0.8), (2.0, -0.8), (2.0, 0.8)):
        lx, ly, lz = P(dx, dy, 0)
        cyl("camel", lx, ly, lz, 0.45, 3.7, seg=5, r1=0.35)
    box_bar("camel_dark" if "camel_dark" in PAL else "camel", P(-3.0, 0, 5.0), P(-3.4, 0, 3.2), 0.4, 0.4)
    if load:
        mx, my, mz = P(0, 0, 5.8)
        box("red", mx, my, mz, 3.8, 3.1, 0.5, yaw=yaw)
        box("wood", *P(-1.2, 0, 6.3)[:2], P(0, 0, 6.3)[2], 1.6, 2.4, 1.8, yaw=yaw)


def crate_stack(x, y, z, rng, n=3):
    for k in range(n):
        s_ = rng.uniform(1.6, 2.6)
        box("wood" if k % 2 == 0 else "wood_dark", x + rng.uniform(-1.2, 1.2) * (k > 0), y + rng.uniform(-1.0, 1.0) * (k > 0),
            z + (0.0 if k == 0 else 2.0), s_, s_, 2.0, yaw=rng.uniform(0, 1.5))


def barrel(x, y, z, r=1.1, h=2.2):
    cyl("wood_dark", x, y, z, r, h, seg=8, r1=r * 0.92)
    cyl("brass", x, y, z + h * 0.3, r * 1.02, 0.25, seg=8)
    cyl("brass", x, y, z + h * 0.7, r * 1.02, 0.25, seg=8)


def dead_tree(x, y, z, rng):
    h = rng.uniform(5.0, 9.0)
    cyl("wood_dark", x, y, z, 0.6, h, seg=5, r1=0.3)
    for k in range(3):
        a = rng.uniform(0, TAU)
        zz = z + h * rng.uniform(0.4, 0.8)
        box_bar("wood_dark", (x, y, zz), (x + math.cos(a) * 2.6, y + math.sin(a) * 2.6, zz + rng.uniform(1.2, 2.4)), 0.35, 0.35)


def skull(x, y, z, yaw=0.0):
    box("bone", x, y, z + 0.5, 1.6, 1.2, 1.1, yaw=yaw)
    box("bone", x + math.cos(yaw) * 1.3, y + math.sin(yaw) * 1.3, z + 0.3, 1.1, 0.8, 0.6, yaw=yaw)


def oasis(seed):
    """Oasis: lago visible a nivel LAKE_Z, orilla de piedras, juncos, nenufares y palmeral."""
    ox, oy = SITES["oasis"]
    rng = random.Random(seed + 303)
    cyl("water", ox, oy, LAKE_Z - 0.3, OASIS_POND_R - 1.5, 0.5, seg=30)
    cyl("water_deep", ox + 4.0, oy - 3.0, LAKE_Z - 0.4, OASIS_POND_R * 0.55, 0.3, seg=22)
    for k in range(22):
        ang = TAU * k / 22.0
        rr = OASIS_POND_R - 1.0 + rng.uniform(0.0, 3.0)
        rock("rock_light", ox + math.cos(ang) * rr, oy + math.sin(ang) * rr, LAKE_Z - 0.6, rng.uniform(1.4, 2.6), seed + k,
             sz=0.6, sub=0)
    for k in range(34):
        ang = rng.uniform(0, TAU)
        rr = OASIS_POND_R * rng.uniform(0.78, 1.0)
        qx, qy = ox + math.cos(ang) * rr, oy + math.sin(ang) * rr
        for q in range(3):
            cone("reed", qx + rng.uniform(-0.8, 0.8), qy + rng.uniform(-0.8, 0.8), LAKE_Z - 0.6, 0.35, rng.uniform(3.0, 5.0), seg=4)
    for k in range(10):
        ang = rng.uniform(0, TAU)
        rr = OASIS_POND_R * rng.uniform(0.3, 0.8)
        cyl("leaf", ox + math.cos(ang) * rr, oy + math.sin(ang) * rr, LAKE_Z + 0.1, 1.3, 0.1, seg=8)
        if k % 3 == 0:
            cone("flower_pink", ox + math.cos(ang) * rr, oy + math.sin(ang) * rr, LAKE_Z + 0.2, 0.45, 0.9, seg=5)
    for k in range(26):
        ang = TAU * k / 26.0 + rng.uniform(-0.1, 0.1)
        rr = OASIS_POND_R + rng.uniform(16.0, 34.0)
        qx, qy = ox + math.cos(ang) * rr, oy + math.sin(ang) * rr
        palm(qx, qy, H(qx, qy), rng)
    for k in range(6):
        box("wood", ox - OASIS_POND_R - 3.0 + k * 3.4, oy - 18.0, LAKE_Z - 0.4, 3.0, 4.0, 0.5)


def canyon(seed):
    """Ruta de las Caravanas: postes, banderines, carretas, huesos y un puente de piedra."""
    rng = random.Random(seed + 404)
    x = -325.0
    while x < -8.0:
        y = road_y(x)
        if rng.random() < 0.4:
            side = rng.choice((-1, 1))
            fz = H(x, y + side * 24.0)
            cyl("wood", x, y + side * 24.0, fz, 0.5, 7.0, seg=6)
            flag_pole(x, y + side * 24.0, fz + 2.0, h=7.0, mat="red" if rng.random() < 0.5 else "azure")
        if rng.random() < 0.14:                            # carreta volcada
            cx_, cy_ = x, y + rng.uniform(-14.0, 14.0)
            fz = H(cx_, cy_)
            box("wood", cx_, cy_, fz + 1.0, 5.0, 3.2, 1.2, roll=0.5)
            for sg in (-1, 1):
                cyl("wood_dark", cx_ + sg * 2.0, cy_ + 2.0, fz + 0.5, 1.4, 0.4, seg=10)
        if rng.random() < 0.10:
            skull(x + rng.uniform(-6, 6), y + rng.uniform(-18, 18), H(x, y), rng.uniform(0, TAU))
        x += 22.0


def camp(seed, cx_, cy_):
    """Zona de acampar: circulo de tiendas alrededor del lago del oasis."""
    R = OASIS_POND_R + 13.0
    n = 9
    for k in range(n):
        a = TAU * k / n
        x, y = cx_ + math.cos(a) * R, cy_ + math.sin(a) * R
        tent(x, y, H(x, y), 0.0, "red" if k % 2 == 0 else "cloth")
        cone("gold", x, y, H(x, y) + 7.5, 0.5, 1.4, seg=5)
        if k % 3 == 0:
            barrel(x + math.cos(a) * 4.0, y + math.sin(a) * 4.0, H(x, y))


def ring_pillars(cx, cy, R, n, seed):
    """Circulo de pilares que rodea la zona central de las ruinas; algunos rotos."""
    rr = random.Random(seed + 1313)
    for k in range(n):
        a = TAU * k / n
        px, py = cx + math.cos(a) * R, cy + math.sin(a) * R
        zb = H(px, py)
        box("rock_cream", px, py, zb - 0.3, 4.4, 4.4, 1.2)
        h = rr.uniform(14.0, 24.0) if k % 3 else rr.uniform(7.0, 11.0)
        cyl("stone", px, py, zb + 0.9, 1.8, h, seg=10, r1=1.5)
        box("stone", px, py, zb + 0.9 + h, 4.0, 4.0, 1.0)


def ruins(seed):
    """Ruinas de Erumalu: terrazas, columnata rota, arco caido, coloso derribado y obeliscos."""
    rx, ry = SITES["ruins"]
    rng = random.Random(seed + 505)
    z = H(rx, ry)
    for k in range(3):                                      # terrazas escalonadas
        s_ = 58.0 - k * 12.0
        box("rock_cream" if k % 2 == 0 else "stone", rx, ry, z - 1.0, s_, s_, 2.8 + k * 2.4)
    stairs("stone", rx, ry - 38.0, z - 1.0, rx, ry - 29.0, z + 3.0, 12.0, 5, base_z=z - 2.0)
    # arco roto
    ax, ay = rx + 2.0, ry + 10.0
    arched_wall("rock_cream", ax, ay, z + 3.0, 0.0, 26.0, 20.0, 10.0, 14.0, 4.0, seg=8, mat_in="rock_gold")
    box("rock_cream", ax + 11.0, ay, z + 23.0, 4.0, 4.0, 3.0, roll=0.3)
    # coloso derribado
    cx_, cy_ = rx - 28.0, ry + 14.0
    zz = H(cx_, cy_)
    box("rock_cream", cx_, cy_, zz + 0.2, 14.0, 7.0, 7.0, yaw=0.5)
    box("rock_gold", cx_ - 8.0, cy_ - 4.0, zz + 0.4, 6.0, 5.0, 5.5, yaw=0.9)
    box("rock_cream", cx_ + 10.0, cy_ + 5.0, zz + 0.2, 9.0, 3.0, 2.4, yaw=0.5)
    for sg in (-1, 1):
        box("black", cx_ - 8.0 + sg * 0.6, cy_ - 7.0, zz + 3.2, 0.9, 0.5, 0.9, yaw=0.9)
    # obeliscos
    for k, (dx, dy, hh) in enumerate(((-12.0, -52.0, 26.0), (14.0, -50.0, 21.0), (36.0, 10.0, 18.0))):
        ox_, oy_ = rx + dx, ry + dy
        zo = H(ox_, oy_)
        cyl("stone", ox_, oy_, zo, 2.6, hh, seg=4, r1=1.7, yaw=math.pi / 4.0)
        cone("gold", ox_, oy_, zo + hh, 1.7, 3.6, seg=4)
        box("rock_cream", ox_, oy_, zo, 5.4, 5.4, 1.6)
    for k in range(3):                                       # bloques tallados medio enterrados
        px, py = rx + rng.uniform(-60, 60), ry + rng.uniform(-60, 60)
        box("rock_cream", px, py, H(px, py) - 0.6, rng.uniform(4, 8), rng.uniform(3, 6), rng.uniform(2, 4.5), yaw=rng.uniform(0, 3.1))
    rock("rock_gold", rx + 20.0, ry - 22.0, z + 1.0, 4.0, seed + 5, sx=1.3, sz=0.6)
    ring_pillars(rx, ry, 46.0, 12, seed)


def croc_statue(x, y, z, yaw=0.0, s=1.0):
    """Estatua colosal del cocodrilo: peana, cuello con cuello de piel, cabeza con mandibulas y garfio."""
    def P(u, v, w):
        return _xf(u * s, v * s, w * s, x, y, z, yaw)
    box("stone", x, y, z, 20.0 * s, 20.0 * s, 3.0 * s, yaw=yaw)
    box("gold", x, y, z + 3.0 * s, 16.0 * s, 16.0 * s, 1.0 * s, yaw=yaw)
    box("sand_hi", x, y, z + 4.0 * s, 12.0 * s, 12.0 * s, 4.0 * s, yaw=yaw)
    bx, by, bz = P(0, 0, 8.0)
    box("black", bx, by, bz, 8.0 * s, 8.0 * s, 8.0 * s, yaw=yaw)
    box("cloth", bx, by, bz + 7.0 * s, 10.5 * s, 10.5 * s, 2.6 * s, yaw=yaw)          # cuello de piel
    hx, hy, hz = P(1.0, 0, 18.0)
    box("croc", hx, hy, hz, 9.0 * s, 7.0 * s, 5.4 * s, yaw=yaw)                       # craneo
    ux, uy, uz = P(8.0, 0, 18.8)
    box("croc", ux, uy, uz, 9.5 * s, 5.0 * s, 2.4 * s, yaw=yaw, pitch=-0.10)          # mandibula superior
    lx, ly, lz = P(8.0, 0, 15.9)
    box("croc_dark", lx, ly, lz, 9.5 * s, 4.4 * s, 1.8 * s, yaw=yaw, pitch=0.28)      # mandibula inferior abierta
    for k in range(5):
        for sg in (-1, 1):
            tx, ty, tz = P(4.5 + k * 1.9, sg * 2.0, 18.6)
            cone("bone", tx, ty, tz - 1.2 * s, 0.35 * s, 1.3 * s, seg=4)
            tx, ty, tz = P(4.5 + k * 1.9, sg * 1.8, 15.9)
            cone("bone", tx, ty, tz, 0.32 * s, 1.1 * s, seg=4)
    for sg in (-1, 1):
        ex, ey, ez = P(2.0, sg * 3.2, 21.2)
        box("neon_gold", ex, ey, ez, 1.6 * s, 1.0 * s, 1.2 * s, yaw=yaw)
        for k in range(3):
            sx_, sy_, sz_ = P(-2.5 + k * 1.8, sg * 1.2, 21.0)
            cone("croc_dark", sx_, sy_, sz_, 0.7 * s, 1.8 * s, seg=4)
    # garfio dorado
    hook = [P(-5.5, 5.8, 9.0 + t) for t in (0.0, 3.0, 6.0, 9.0)]
    for a_, b_ in zip(hook, hook[1:]):
        box_bar("gold", a_, b_, 1.0 * s, 1.0 * s)
    arc = [P(-5.5 + 3.8 * (1 - math.cos(th)), 5.8, 18.0 + 3.8 * math.sin(th)) for th in [i * math.pi * 1.15 / 7 for i in range(8)]]
    prev = hook[-1]
    for pt in arc:
        box_bar("gold", prev, pt, 1.0 * s, 1.0 * s)
        prev = pt
    cone("gold", prev[0], prev[1], prev[2] - 1.0 * s, 0.6 * s, 1.8 * s, seg=4)


def hall_walls(mat, cx, cy, z0, sx, sy, h, t, gap_w=0.0, gap_h=0.0):
    """Muros de una sala rectangular; la puerta (gap) va en el muro norte (+y)."""
    hx, hy = sx / 2.0, sy / 2.0
    box(mat, cx, cy - hy + t / 2.0, z0, sx, t, h)
    box(mat, cx - hx + t / 2.0, cy, z0, t, sy, h)
    box(mat, cx + hx - t / 2.0, cy, z0, t, sy, h)
    yN = cy + hy - t / 2.0
    if gap_w > 0:
        half = gap_w / 2.0
        side = hx - half
        box(mat, cx - hx + side / 2.0, yN, z0, side, t, h)
        box(mat, cx + hx - side / 2.0, yN, z0, side, t, h)
        box(mat, cx, yN, z0 + gap_h, gap_w, t, h - gap_h)
    else:
        box(mat, cx, yN, z0, sx, t, h)


def casino(seed):
    """Rain Dinners: casino con sala interior, galeria, camino hasta una fuente grande y estatua del cocodrilo."""
    cx_, cy_ = SITES["casino"]
    z = H(cx_, cy_)
    c, s = -1.0, 0.0

    def W(u, v):
        return (cx_ + u * c - v * s, cy_ + u * s + v * c)
    box("stone", cx_, cy_, z - 1.0, 112.0, 80.0, 2.4)
    box("paving", cx_, cy_, z + 1.2, 108.0, 76.0, 0.3)
    hx, hy = W(0, 6)
    hall_walls("plaster_rose", hx, hy, z + 1.4, 74.0, 44.0, 24.0, 3.0, gap_w=12.0, gap_h=12.0)
    box("paving", hx, hy, z + 1.4, 72.0, 42.0, 0.5)
    box("red", hx, hy, z + 1.95, 8.0, 36.0, 0.2)
    for sx2 in (-1, 1):                                                     # mesas de la sala
        for vv in (-2.0, 12.0):
            tx_, ty_ = W(sx2 * 22.0, vv)
            cyl("wood", tx_, ty_, z + 1.9, 2.0, 1.2, seg=8)
            cyl("gold", tx_, ty_, z + 3.1, 0.4, 0.8, seg=6)
    tx_, ty_ = W(0, 22.0)
    box("gold", tx_, ty_, z + 1.9, 8.0, 3.0, 4.0)                           # trono al fondo
    for sx_ in (-1, 1):                                                     # alas bajas
        wx, wy = W(sx_ * 48.0, 4.0)
        box("plaster", wx, wy, z + 1.4, 24.0, 38.0, 14.0)
        box("red", wx, wy, z + 15.4, 26.0, 40.0, 1.0)
    gx, gy = W(0, -19.0)
    arcade("plaster", gx, gy, z + 1.4, math.pi, 7, 10.4, 17.0, 6.6, 12.0, 2.4, mat_in="stone")
    sx_, sy_ = W(0, -22.0)
    for k in range(10):                                                     # rotulo de neon
        px_, py_ = W(-12.0 + k * 2.65, -22.8)
        box("neon_pink" if k % 2 == 0 else "neon_gold", px_, py_, z + 21.6, 1.9, 0.5, 4.8)
    box("red", hx, hy, z + 25.4, 78.0, 48.0, 1.6)
    battlement("gold", W(-38.0, -17.0), W(38.0, -17.0), z + 27.0, 0.8, mh=1.6)
    cyl("gold", hx, hy, z + 27.0, 16.0, 6.0, seg=26)
    dome("gold", hx, hy, z + 33.0, 15.0, sz=1.1, seg=26, rings=6)
    cone("brass", hx, hy, z + 49.5, 0.9, 8.0, seg=8)
    for sx2 in (-1, 1):
        for sy2 in (-1, 1):
            qx, qy = W(sx2 * 34.0, 6.0 + sy2 * 20.0)
            round_tower("plaster_rose", qx, qy, z + 1.4, 4.8, 30.0, cap="onion", capmat="red", seg=12)
    stairs("stone", *W(0, -41.0), z + 0.4, *W(0, -22.0), z + 1.8, 18.0, 6, base_z=z - 1.0)
    fx, fy = W(0, -64.0)                                                    # fuente grande al final del camino
    zf = H(fx, fy)
    ring_prism("stone", "plaster", fx, fy, zf, 0.0, 13.0, 1.6, seg=30)
    cyl("water", fx, fy, zf + 1.4, 11.5, 0.4, seg=30)
    ring_prism("stone", "stone", fx, fy, zf + 1.6, 3.0, 7.0, 2.2, seg=24)
    cyl("water", fx, fy, zf + 3.6, 3.6, 0.3, seg=16)
    cyl("stone", fx, fy, zf + 3.8, 1.4, 4.0, seg=12, r1=1.0)
    cone("gold", fx, fy, zf + 7.8, 1.0, 3.2, seg=6)
    for v0, v1 in ((-42.0, -54.0), (-72.0, -90.0)):                         # camino: casino -> fuente -> salida
        px_, py_ = W(0, (v0 + v1) / 2.0)
        box("paving", px_, py_, H(px_, py_) + 0.05, 8.0, abs(v0 - v1), 0.3)
    ex_, ey_ = W(-42.0, -52.0)
    croc_statue(ex_, ey_, z + 0.2, yaw=math.pi + math.pi / 2.0, s=1.2)
    for k in range(3):
        flag_pole(*W(-52.0 + k * 52.0, 36.0), z + 1.3, h=12.0, mat="gold")


def tomb(seed):
    """Tumba Real: piramide escalonada con una camara interior y el Poneglyph dentro; sin avenida ni altar."""
    tx, ty = SITES["tomb"]
    z = H(tx, ty)
    n = 8
    h0 = 9.2
    hall_walls("sand_hi", tx, ty, z, 64.0, 64.0, h0, 4.0, gap_w=8.0, gap_h=8.0)
    box("stone", tx, ty, z, 64.0, 64.0, 1.0)
    for k in range(1, n):
        zk = z + h0 + (k - 1) * 4.6
        sz_ = 64.0 - k * 7.4
        box("sand_dark" if k % 2 else "stone", tx, ty, zk, sz_, sz_, 4.6)
    top = z + h0 + (n - 1) * 4.6
    pyramid("gold", tx, ty, top, 4.8, 8.0)
    arched_wall("rock_cream", tx, ty + 31.0, z, math.pi, 22.0, 17.0, 8.0, 11.0, 6.0, seg=8, mat_in="stone")
    stairs("stone", tx, ty + 46.0, z - 1.0, tx, ty + 34.0, z + 1.0, 16.0, 5, base_z=z - 4.0)
    for sg in (-1, 1):
        ox_, oy_ = tx + sg * 17.0, ty + 40.0
        zo = H(ox_, oy_)
        cyl("stone", ox_, oy_, zo, 2.4, 22.0, seg=4, r1=1.6, yaw=math.pi / 4.0)
        cone("gold", ox_, oy_, zo + 22.0, 1.6, 3.4, seg=4)
    glyph_block(tx, ty, z + 1.0, 6.0)


def sphinx(x, y, z, yaw, s=1.0, mat="sand_hi"):
    def P(u, v, w):
        return _xf(u * s, v * s, w * s, x, y, z, yaw)
    bx, by, bz = P(0, 0, 0)
    box(mat, bx, by, bz, 7.0 * s, 3.4 * s, 2.6 * s, yaw=yaw)
    cx_, cy_, cz_ = P(3.2, 0, 1.8)
    box(mat, cx_, cy_, cz_, 2.6 * s, 2.6 * s, 3.2 * s, yaw=yaw)
    hx, hy, hz = P(4.8, 0, 3.8)
    box("lapis", hx, hy, hz, 2.8 * s, 3.4 * s, 1.0 * s, yaw=yaw)
    box(mat, *P(5.3, 0, 2.8)[:2], P(0, 0, 2.9)[2], 1.4 * s, 1.5 * s, 1.5 * s, yaw=yaw)
    for sg in (-1, 1):
        px_, py_, pz_ = P(5.2, sg * 1.0, 0)
        box(mat, px_, py_, pz_, 3.2 * s, 0.9 * s, 0.9 * s, yaw=yaw)
    box("stone", bx, by, bz - 0.4, 8.0 * s, 4.2 * s, 0.4 * s, yaw=yaw)


def arena(seed):
    """Arena Carmesi: coliseo de dos pisos de arcos, graderio en anillos, rejas de jefe y braseros."""
    ax, ay = SITES["arena"]
    z = H(ax, ay)
    R = 47.0
    n = 24
    sw = TAU * R / n
    ring_prism("stone", "stone", ax, ay, z - 1.6, R - 3.0, R + 4.0, 1.6, seg=48)            # cimentacion
    for k in range(n):
        a = TAU * (k + 0.5) / n
        px_, py_ = ax + math.cos(a) * R, ay + math.sin(a) * R
        gate = angdiff(a, math.pi) < 0.12 or angdiff(a, 0.0) < 0.12 or angdiff(a, math.pi / 2.0) < 0.12 or angdiff(a, -math.pi / 2.0) < 0.12
        arched_wall("sand_hi" if k % 2 == 0 else "plaster_warm", px_, py_, z, a + math.pi / 2.0, sw + 0.2, 15.0,
                    sw * 0.58, 11.0 if gate else 9.5, 4.0, seg=6, mat_in="rock_gold")
        arched_wall("plaster_warm", ax + math.cos(a) * (R - 1.5), ay + math.sin(a) * (R - 1.5), z + 15.0, a + math.pi / 2.0,
                    sw * 0.98, 11.0, sw * 0.4, 7.6, 3.2, seg=6, mat_in="rock_gold")
        cyl("gold", px_, py_, z + 26.0, 0.5, 3.2, seg=4)
    ring_prism("plaster_warm", "stone", ax, ay, z + 25.6, R - 4.0, R + 2.4, 1.2, seg=48)
    for k in range(48):
        a = TAU * (k + 0.5) / 48.0
        box("plaster", ax + math.cos(a) * (R + 1.6), ay + math.sin(a) * (R + 1.6), z + 26.8, 2.0, 1.0, 2.0, yaw=a + math.pi / 2.0)
    # graderio (anillos escalonados) y arena
    tiers = ((43.0, 39.2, 17.0), (39.2, 35.6, 14.0), (35.6, 32.0, 11.0), (32.0, 28.6, 8.0), (28.6, 25.2, 5.0))
    for k, (ro, ri, hh) in enumerate(tiers):
        ring_prism("sand_red" if k % 2 == 0 else "sand_crimson", "plaster_warm", ax, ay, z - 0.4, ri, ro, hh, seg=40, mat_in="sand_red")
    cyl("sand_crimson", ax, ay, z - 0.4, 25.2, 1.0, seg=40)
    for r_ in (20.0, 12.0):
        ring_prism("sand_red", "sand_red", ax, ay, z + 0.6, r_ - 1.0, r_, 0.15, seg=36)
    cyl("stone", ax, ay, z + 0.6, 5.0, 1.2, seg=16)
    cone("gold", ax, ay, z + 1.8, 2.2, 3.4, seg=6)
    for k in range(4):                                                                       # rejas de jefe
        a = TAU * k / 4.0
        for q in range(-3, 4):
            ux, uy = -math.sin(a), math.cos(a)
            px_, py_ = ax + math.cos(a) * 25.0 + ux * q * 1.6, ay + math.sin(a) * 25.0 + uy * q * 1.6
            cyl("wood_dark", px_, py_, z + 0.6, 0.22, 6.0, seg=4)
            cone("black", px_, py_, z + 6.6, 0.3, 0.9, seg=4)
    # braseros y banderas
    for k in range(8):
        a = TAU * (k + 0.5) / 8.0
        bx_, by_ = ax + math.cos(a) * (R + 3.0), ay + math.sin(a) * (R + 3.0)
        cyl("brass", bx_, by_, z, 0.7, 6.0, seg=6, r1=0.4)
        cyl("black", bx_, by_, z + 6.0, 1.6, 0.8, seg=8)
        cone("fire", bx_, by_, z + 6.8, 1.2, 3.2, seg=5)
        flag_pole(ax + math.cos(a) * (R - 2.0), ay + math.sin(a) * (R - 2.0), z + 27.4, h=10.0, mat="red")
    for sg in (-1, 1):                                                                       # estatuas de guardianes en la entrada
        statue(ax - R - 10.0, ay + sg * 9.0)


def tornado(seed):
    """Tornado imponente: embudo alto que se ensancha hacia arriba, con bandas en espiral y escombros.
    Se construye en TOR_GEO (aparte del terreno) y build_tornado lo anima girando."""
    global G, TOR_GEO
    saved = G
    G = Geo()
    tx, ty = SITES["tornado"]
    z = H(tx, ty)
    rng = random.Random(seed + 606)
    HGT = 125.0
    NB, NS = 90, 18
    cols = ("sand_c", "sand_a", "sand_hi", "sand_b", "sand_lo", "sand_c")

    def rad(t):
        return 6.0 + 52.0 * t ** 1.2 + 2.2 * math.sin(t * 23.0)

    def pt(t, th):
        r = rad(t)
        return (tx + math.cos(th) * r, ty + math.sin(th) * r, z + 1.0 + t * HGT)
    for b in range(NB):
        t0, t1 = b / float(NB), (b + 1) / float(NB)
        mat = cols[(b // 2) % len(cols)]
        for s in range(NS):
            a0, a1 = TAU * s / NS, TAU * (s + 1) / NS
            tw0, tw1 = t0 * 9.0, t1 * 9.0
            dface(mat, pt(t0, a0 + tw0), pt(t0, a1 + tw0), pt(t1, a1 + tw1), pt(t1, a0 + tw1))
    for k in range(5):                                        # polvo en la base
        ring_prism("sand_c", "sand_hi", tx, ty, z - 0.2, 12.0 + k * 5.0, 15.0 + k * 5.0, 0.6 + 0.4 * (k % 2), seg=30)
    ring_prism("sand_hi", "sand_c", tx, ty, z + HGT - 2.0, rad(1.0) * 0.55, rad(1.0) + 8.0, 3.0, seg=30)   # nube superior
    for k in range(40):                                       # escombros girando
        t = rng.random()
        a = rng.uniform(0, TAU)
        rr = rad(t) + rng.uniform(2.0, 9.0)
        rock("rock" if rng.random() < 0.6 else "rock_dark", tx + math.cos(a) * rr, ty + math.sin(a) * rr,
             z + 4.0 + t * HGT, rng.uniform(0.8, 2.2), seed + k, sub=0)
    TOR_GEO = G
    G = saved


def port(seed):
    """Puerto de Nanohana: dos muelles cortos y anchos. Sin almacenes, torres, muro ni aduana."""
    px, py = SITES["port"]
    zq = H(px, py)
    qx = px - 24.0
    for yp in (-28.0, 28.0):
        for k in range(6):
            box("wood" if k % 2 else "wood_dark", qx - 6.0 - k * 8.0, yp, zq + 0.1, 8.0, 22.0, 0.6)
        for k in range(0, 6, 2):
            for sg in (-1, 1):
                cyl("wood_dark", qx - 6.0 - k * 8.0, yp + sg * 10.0, zq - 5.0, 0.6, 6.0, seg=5)
            cyl("brass", qx - 6.0 - k * 8.0, yp, zq + 0.7, 0.7, 1.2, seg=6)


def garden_lamp(x, y, z):
    cyl("brass", x, y, z, 0.35, 6.5, seg=6)
    cone("glow", x, y, z + 6.5, 1.1, 1.8, seg=6)
    cone("gold", x, y, z + 8.3, 0.6, 1.2, seg=5)


def gardens(seed):
    """Jardines Reales: canal central cruzado por caminos secos y de igual longitud (norte, sur, este, oeste),
    fuente grande, arboles repartidos en todo el recinto y pabellon al norte."""
    gx, gy = SITES["gardens"]
    rng = random.Random(seed + 909)
    z = H(gx, gy)
    CL = 30.0
    FR = 17.0
    PEND = 44.0
    PAV = 52.0
    PR = 12.0
    RING = 72.0
    box("stone", gx, gy + 4.6, z - 0.2, 2 * CL + 6.0, 1.2, 1.4)
    box("stone", gx, gy - 4.6, z - 0.2, 2 * CL + 6.0, 1.2, 1.4)
    box("water", gx, gy, z - 0.4, 2 * CL, 7.0, 0.6)
    ring_prism("stone", "plaster", gx, gy, z - 0.2, 0.0, FR, 2.0, seg=32)
    cyl("water", gx, gy, z + 1.8, FR - 1.6, 0.4, seg=32)
    ring_prism("stone", "stone", gx, gy, z + 2.0, 5.5, 10.0, 2.6, seg=28)
    cyl("water", gx, gy, z + 4.6, 5.0, 0.3, seg=20)
    cyl("stone", gx, gy, z + 4.8, 1.6, 4.6, seg=12, r1=1.1)
    cyl("water", gx, gy, z + 9.4, 3.2, 0.3, seg=14)
    cone("gold", gx, gy, z + 9.6, 1.1, 4.0, seg=6)
    L = PEND - FR
    mid = (FR + PEND) / 2.0
    box("paving", gx, gy + mid, z + 0.35, 5.5, L, 0.3)          # norte
    box("paving", gx, gy - mid, z + 0.35, 5.5, L, 0.3)          # sur
    box("paving", gx + mid, gy, z + 0.35, L, 5.5, 0.3)          # este (puente sobre el canal)
    box("paving", gx - mid, gy, z + 0.35, L, 5.5, 0.3)          # oeste (puente sobre el canal)
    pvx, pvy = gx, gy + PAV
    for k in range(150):
        a = TAU * (k + rng.uniform(-0.35, 0.35)) / 150.0
        rr = rng.uniform(22.0, RING)
        px_, py_ = gx + math.cos(a) * rr, gy + math.sin(a) * rr
        if abs(px_ - gx) < 6.5 or abs(py_ - gy) < 6.5:
            continue
        if math.hypot(px_ - pvx, py_ - pvy) < PR + 6.0 or not on_island(px_, py_, 12.0):
            continue
        hz = H(px_, py_)
        if rng.random() < 0.45:
            palm(px_, py_, hz, rng, h=rng.uniform(13.0, 17.0))
        else:
            cyl("wood", px_, py_, hz, 0.7, 5.0, seg=6, r1=0.5)
            dome("leaf" if rng.random() < 0.5 else "leaf_dark", px_, py_, hz + 4.6, rng.uniform(3.0, 4.6), sz=1.0, seg=9, rings=3)
    for k in range(18):
        a = TAU * k / 18.0
        px_, py_ = gx + math.cos(a) * (RING + 3.0), gy + math.sin(a) * (RING + 3.0)
        if on_island(px_, py_, 8.0):
            dome("leaf_dark", px_, py_, H(px_, py_), 3.0, sz=0.7, seg=8, rings=3)
    for k in range(50):
        a = rng.uniform(0, TAU)
        rr = rng.uniform(20.0, 40.0)
        fx_, fy_ = gx + math.cos(a) * rr, gy + math.sin(a) * rr
        if abs(fx_ - gx) < 6.5 or abs(fy_ - gy) < 6.5:
            continue
        cone(rng.choice(("flower_pink", "flower_yellow", "flower_white")), fx_, fy_, H(fx_, fy_), 0.5, 0.9, seg=4)
    for sx_ in (-1, 1):
        for sy_ in (-1, 1):
            garden_lamp(gx + sx_ * (CL + 2.5), gy + sy_ * 3.5, z)
    ring_prism("stone", "plaster", pvx, pvy, z, 0.0, PR + 2.0, 1.0, seg=28)           # plataforma circular
    for k in range(8):                                                                   # columnas en circulo
        a = TAU * k / 8.0
        cx_, cy_ = pvx + math.cos(a) * (PR - 2.5), pvy + math.sin(a) * (PR - 2.5)
        cyl("marble", cx_, cy_, z + 1.0, 0.9, 9.0, seg=8, r1=0.8)
        box("marble", cx_, cy_, z + 10.0, 2.6, 2.6, 0.8)
    dome("azure", pvx, pvy, z + 10.8, PR + 1.5, sz=0.75, seg=24, rings=6)              # cupula azul
    cone("gold", pvx, pvy, z + 10.8 + 0.75 * (PR + 1.5), 0.5, 3.0, seg=6)


# ----------------------------------------------------------------------------
# ROCAS, FLORA, TORRES DE ROCA, ESQUELETOS Y ACUEDUCTO
# ----------------------------------------------------------------------------
def rock_towers(seed):
    rng = random.Random(seed + 111)
    for bx, by, br, bh in BUTTES:
        zt = H(bx, by)
        for k in range(rng.randint(2, 3)):
            a = rng.uniform(0, TAU)
            px_, py_ = bx + math.cos(a) * br * 0.55, by + math.sin(a) * br * 0.55
            spire(px_, py_, H(px_, py_), rng.uniform(14.0, 26.0), rng.uniform(3.0, 5.0), seed + k + int(bx), mushroom=(k == 0 and bh > 28))
        for k in range(3):
            a = rng.uniform(0, TAU)
            px_, py_ = bx + math.cos(a) * br * 1.6, by + math.sin(a) * br * 1.6
            if on_island(px_, py_, 24.0):
                spire(px_, py_, H(px_, py_), rng.uniform(7.0, 15.0), rng.uniform(2.4, 4.0), seed + 40 + k + int(by), mushroom=(k == 1))
    # hoodoos sueltos en el desierto abierto
    for k in range(14):
        a = rng.uniform(0, TAU)
        r = rng.uniform(150.0, COAST_R - 50.0)
        x, y = r * math.cos(a), r * math.sin(a)
        if not on_island(x, y, 30.0) or city_e(x, y) < 1.2 or abs(y - road_y(x)) < 175.0 and canyon_span(x) > 0.1:
            continue
        if any(math.hypot(x - sx_, y - sy_) < 75.0 for sx_, sy_ in SITES.values()):
            continue
        spire(x, y, H(x, y), rng.uniform(8.0, 18.0), rng.uniform(2.4, 4.0), seed + 70 + k, mushroom=(k % 3 == 0))


def skeletons(seed):
    rr = random.Random(seed + 121)
    for x, y, yaw, sc in ((60.0, 215.0, 0.6, 1.1), (330.0, -130.0, 2.2, 0.9), (-40.0, 150.0, 3.9, 0.8)):
        if on_island(x, y, 20.0):
            ribcage(x, y, H(x, y) - 0.5, yaw, scale=sc)


def aqueduct(seed):
    """Acueducto de arcos desde el oasis hasta la muralla noroeste de Alubarna."""
    ox, oy = SITES["oasis"]
    p0 = (ox + 36.0, oy - 8.0)
    p1 = (CITY_C[0] + 0.935 * CITY_A * math.cos(math.radians(133.0)) - 2.0, CITY_C[1] + 0.935 * CITY_B * math.sin(math.radians(133.0)) - 2.0)
    L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    yaw = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    n = int(L // 14.0)
    sp = L / n
    z_a, z_b = 15.0, terrace_ramp(*p1) + 8.0
    ux, uy = math.cos(yaw), math.sin(yaw)
    for k in range(n):
        t = (k + 0.5) / n
        mx, my = p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t
        zc = _lerp(z_a, z_b, t)
        g = min(H(mx, my), H(mx - uy * 3, my + ux * 3), H(mx + uy * 3, my - ux * 3)) - 2.0
        hh = zc - g
        if hh > 9.0:
            arched_wall("stone", mx, my, g, yaw + math.pi / 2.0, sp + 0.1, hh, sp - 3.8, min(hh - 3.0, 15.0), 4.2, seg=8, mat_in="rock_cream")
        else:
            box("stone", mx, my, g, sp + 0.1, 4.2, max(hh, 1.0), yaw=yaw)
        box("plaster", mx, my, zc, sp + 0.1, 5.2, 1.0, yaw=yaw)
        box("water_deep", mx, my, zc + 1.0, sp, 2.6, 0.5, yaw=yaw)
        for sg in (-1, 1):
            box("plaster", mx - uy * sg * 2.4, my + ux * sg * 2.4, zc + 1.0, sp + 0.1, 0.5, 1.2, yaw=yaw)


def rocks_flora(seed):
    rng = random.Random(seed + 707)
    placed = 0
    tries = 0
    avoid = [(sx_, sy_, 70.0) for sx_, sy_ in SITES.values()]
    while placed < 260 and tries < 20000:
        tries += 1
        a = rng.uniform(0.0, TAU)
        r = rng.uniform(70.0, COAST_R - 24.0)
        x, y = r * math.cos(a), r * math.sin(a)
        if not on_island(x, y, 22.0):
            continue
        if city_e(x, y) < 1.12 or any(math.hypot(x - zx, y - zy) < rr for zx, zy, rr in avoid):
            continue
        h = H(x, y)
        if h <= BASE_Z + 1.0 or slope_at(x, y, h) > 0.9:
            continue
        if canyon_span(x) > 0.1 and abs(y - road_y(x)) < 12.0:
            continue
        q = rng.random()
        if q < 0.34:
            big = rng.random() < 0.2
            rock("rock" if rng.random() < 0.6 else "rock_dark", x, y, h + 0.8, rng.uniform(5.0, 9.0) * (1.6 if big else 1.0),
                 seed + placed, sx=1.2, sy=1.0, sz=0.6, mat_top="rock_cream" if rng.random() < 0.5 else "rock_gold")
        elif q < 0.50:
            saguaro(x, y, h, rng.uniform(5.0, 9.0), rng)
        elif q < 0.62:
            agave(x, y, h, rng.uniform(1.6, 2.6))
        elif q < 0.72:
            dome("cactus", x, y, h, 1.3, sz=0.9, seg=7, rings=3)
            cone("flower_pink", x, y, h + 1.1, 0.4, 0.6, seg=4)
        elif q < 0.82:
            rock("leaf_dark", x, y, h + 0.5, rng.uniform(1.0, 1.8), seed + placed, sz=0.7, sub=0)
        elif q < 0.88:
            dead_tree(x, y, h, rng)
        elif q < 0.93:
            skull(x, y, h, rng.uniform(0, TAU))
        else:
            for k in range(3):
                cone("reed", x + rng.uniform(-1, 1), y + rng.uniform(-1, 1), h, 0.3, rng.uniform(1.4, 2.4), seg=4)
        placed += 1
    for k in range(18):                                       # palmeras sueltas en la orilla
        ang = TAU * k / 18.0
        r = COAST_R - 34.0
        x, y = r * math.cos(ang), r * math.sin(ang)
        if on_island(x, y, 24.0) and not any(math.hypot(x - zx, y - zy) < 70.0 for zx, zy in SITES.values()) and city_e(x, y) > 1.1:
            palm(x, y, H(x, y), rng)
    return placed


# ----------------------------------------------------------------------------
# MARCADORES DE JUGABILIDAD (Empties; mismas convenciones que el hub)
# ----------------------------------------------------------------------------
def empty_list(seed):
    """Puntos de juego en coordenadas locales (x, y, z, nombre, tipo)."""
    out = []
    gx, gy, nx, ny = GATES["oeste"]
    out.append((gx + nx * 16.0, gy, H(gx + nx * 16.0, gy) + 1.0, "Entrada_Alubarna", None))
    out.append((SITES["port"][0] + 30.0, SITES["port"][1], H(*SITES["port"]) + 1.0, "Spawn_Barco", None))
    jx, jy = SITES["arena"]
    out.append((jx, jy, H(jx, jy) + 3.0, "Jefe_Arena", None))
    for nombre, yy in (("Barco_Puerto_Izq", -50.0), ("Barco_Puerto_Medio", 0.0), ("Barco_Puerto_Der", 50.0)):
        out.append((SITES["port"][0] - 53.0, yy, SEA_Z + 0.3, nombre, None))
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
    out.append((SITES["gardens"][0], SITES["gardens"][1], H(*SITES["gardens"]) + 0.3, "ZonaSegura_Jardines", "SAFE"))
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


def build_island(seed=SEED):
    """Construye toda la isla en G. Devuelve un resumen de conteos."""
    G.faces.clear()
    cells = build_terrain()
    palace()
    VAULT[:] = secret_vault()
    homes = city(seed)
    plaza_market()
    camp(seed, SITES["oasis"][0], SITES["oasis"][1])
    oasis(seed)
    canyon(seed)
    ruins(seed)
    tomb(seed)
    casino(seed)
    tornado(seed)
    port(seed)
    gardens(seed)
    rock_towers(seed)
    skeletons(seed)
    flora = rocks_flora(seed)
    return {"terreno_celdas": cells, "casas": homes, "flora": flora,
            "triangulos": G.tri_count()}


def add_preview_sun():
    """Sol y cielo de vista previa en una coleccion aparte (no se exporta con la isla)."""
    name = ROOT_NAME + "_Preview"
    old = bpy.data.collections.get(name)
    if old is not None:
        for ob in list(old.objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.collections.remove(old)
    coll = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(coll)
    sun = bpy.data.lights.new("Arabasta_Sol", "SUN")
    sun.energy = 3.5
    sun.angle = math.radians(4.0)
    ob = bpy.data.objects.new("Arabasta_Sol", sun)
    ob.rotation_euler = (math.radians(52.0), math.radians(8.0), math.radians(35.0))
    coll.objects.link(ob)


def build_tornado(coll):
    """Remolino como objeto propio que gira 360 grados en TORNADO_FRAMES frames (bucle)."""
    tx, ty = SITES["tornado"]
    z = H(tx, ty)
    parent = bpy.data.objects.new("Arabasta_Tornado", None)
    parent.empty_display_type = "PLAIN_AXES"
    parent.empty_display_size = 6.0
    parent.location = (tx, ty, z)
    coll.objects.link(parent)
    for mat, faces in TOR_GEO.faces.items():
        local = [tuple((p[0] - tx, p[1] - ty, p[2] - z) for p in f) for f in faces]
        _make_obj(coll, mat, "tornado_" + mat, local, parent=parent)
    prefs = bpy.context.preferences.edit
    old_interp = prefs.keyframe_new_interpolation_type
    prefs.keyframe_new_interpolation_type = "LINEAR"
    parent.rotation_mode = "XYZ"
    parent.rotation_euler = (0.0, 0.0, 0.0)
    parent.keyframe_insert(data_path="rotation_euler", frame=1)
    parent.rotation_euler = (0.0, 0.0, TAU)
    parent.keyframe_insert(data_path="rotation_euler", frame=TORNADO_FRAMES + 1)
    prefs.keyframe_new_interpolation_type = old_interp
    try:
        for fc in parent.animation_data.action.fcurves:
            fc.modifiers.new("CYCLES")          # bucle infinito
    except Exception:
        print("[Arabasta] Aviso: anade un modificador Cycles al remolino en el Graph Editor para que el giro repita.")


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
    if TOR_GEO is not None:
        build_tornado(coll)
    empties = place_empties(coll, SEED)
    if PREVIEW_LIGHT:
        add_preview_sun()
    print("[Arabasta v56]", stats, "mallas:", made, "caras:", total, "empties:", empties)


if __name__ == "__main__":
    main()

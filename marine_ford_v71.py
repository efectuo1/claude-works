# -*- coding: utf-8 -*-
"""
MARINE FORD v70  -  reconstruccion con mas volumen y detalle   |  Blender 4.x / 5.x, 1 unidad = 1 stud
==================================================================================================
Composicion (mar al frente = -Y, fortaleza al fondo = +Y):
  1) Costa con acantilados y playa de arena; laguna turquesa poco profunda.
  2) Terraza de marmol con plaza circular y fuente; avenida central con farolas y banderas.
  3) Anillo de muralla en media luna con puerta en arco y torreones; puerto.
  4) Tres niveles: puerto/sishibukai, explanada central (muro + escalinata), rampa y castillo; colinas aterrazadas con hierba.
  5) Fortaleza escalonada (3 pisos blancos + pagoda roja y dorada), kanji 海軍 en la fachada.
  6) Macizos montanosos con crestas, nieve y atalaya en las cimas.

Uso: Blender > Scripting > Open > marine_ford_v70.py > Run Script.
Crea la coleccion "Isla_Marine_Ford_v71" y BORRA antes cualquier coleccion "Isla_Marine_Ford*".
"""
import math
import random
from contextlib import contextmanager
from math import sin, cos, atan2, hypot, pi

import bpy

try:
    import bmesh
except ImportError:
    bmesh = None

SEED = 7
CENTER = (0.0, 0.0)
CELL = 3.0
VERSION = "v71"
TAU = 2 * pi

SEA_Z = -25.0
TER_Z = 22.0                # nivel 1: puerto y sishibukais
L_MID = 42.0                # nivel 2: explanada central
TOP_Z = 62.0                # nivel 3: fortaleza
HILL_Y0, HILL_Y1 = 18.0, 112.0
WALL_TOP = 26.0
KY = 188.0                  # eje de la fortaleza
FY = 118.0                  # inicio de la plataforma de la fortaleza
HY = -118.0                 # eje del anillo de entrada
YF, YB = HY + 2.0, 300.0
RC = 36.0
RING_CX, RING_CY = 0.0, HY
RING_IN, RING_OUT = 92.0, 128.0
GATE_A = 1.5 * pi
GATE_HALF = 0.22
GATE_R = (RING_IN + RING_OUT) / 2

DRUMS = [(-118, 50, 19, 40, True), (-86, 74, 12, 28, False), (-60, 92, 14, 30, True), (-132, 32, 10, 22, False),
         (118, 50, 18, 42, False), (86, 76, 13, 30, True), (60, 94, 14, 28, False), (132, 32, 10, 22, True)]
PEAKS = [(-185, 44, 40, 190), (185, 44, 40, 190), (-128, 168, 40, 190), (128, 168, 40, 190)]

# ------------------------------------------------------------------ PALETA
PAL = {
    "piedra": ((196, 208, 224), .92, 0), "piedra2": ((166, 180, 204), .92, 0),
    "marmol": ((238, 242, 248), .5, 0), "marmol2": ((204, 214, 232), .5, 0),
    "adoquin": ((148, 162, 188), .9, 0), "roca": ((124, 140, 166), .97, 0),
    "roca2": ((86, 100, 128), .97, 0), "roca3": ((62, 74, 102), .97, 0),
    "arena": ((236, 224, 188), .95, 0), "cesped": ((124, 186, 128), .95, 0), "cesped2": ((98, 162, 114), .95, 0),
    "blanco": ((236, 240, 247), .6, 0), "marfil": ((246, 236, 210), .6, 0),
    "marino": ((70, 104, 158), .6, 0), "marino2": ((40, 62, 110), .6, 0),
    "teja_osc": ((46, 52, 70), .55, 0), "rojo": ((206, 62, 66), .6, 0),
    "oro": ((250, 198, 70), .3, 0), "madera": ((146, 104, 68), .85, 0), "madera2": ((100, 70, 46), .85, 0),
    "hierro": ((50, 56, 74), .5, 0), "cuerda": ((200, 178, 130), .9, 0), "vela": ((244, 242, 234), .8, 0),
    "ventana": ((150, 226, 255), .3, 1.3), "luz": ((255, 226, 150), .5, 2.6),
    "tinta": ((26, 28, 40), .6, 0), "arbusto": ((84, 150, 96), .9, 0), "ladrillo": ((176, 190, 206), .9, 0),
    "agua": ((48, 146, 196), .12, .18), "agua2": ((78, 196, 222), .1, .15),
    "roca_ocre": ((160, 130, 100), .97, 0), "roca_lila": ((128, 110, 136), .97, 0),
    "roca_sombra": ((90, 78, 106), .97, 0), "duna": ((196, 160, 118), .95, 0),
    "duna2": ((160, 108, 76), .95, 0), "duna3": ((226, 204, 170), .95, 0),
}

_mats = {}

PAL.update({
    "roca_gris": ((142, 152, 180), .97, 0), "roca_lav": ((160, 150, 190), .97, 0),
    "roca_clara": ((208, 212, 232), .95, 0),
    "nube": ((252, 253, 255), 1.0, .35), "espuma": ((236, 248, 255), .6, .25),
    "agua3": ((110, 216, 230), .1, .15), "agua4": ((64, 176, 214), .1, .15), "agua5": ((54, 160, 206), .1, .15),
    "hoja": ((70, 132, 84), .9, 0), "hoja2": ((98, 164, 94), .9, 0), "tronco": ((110, 80, 56), .9, 0),
    "cesped3": ((142, 200, 120), .95, 0),
})


def lin(rgb):
    return tuple((v / 255.0) ** 2.2 for v in rgb) + (1.0,)


def material(key):
    if key in _mats:
        return _mats[key]
    rgb, rough, glow = PAL[key]
    name = f"MF71_{key}"
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    try:
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = lin(rgb)
            bsdf.inputs["Roughness"].default_value = rough
            if glow > 0:
                bsdf.inputs["Emission Color"].default_value = lin(rgb)
                bsdf.inputs["Emission Strength"].default_value = glow
    except Exception:
        pass
    mat.diffuse_color = lin(rgb)
    _mats[key] = mat
    return mat


def S(t):
    t = 0.0 if t < 0 else (1.0 if t > 1 else t)
    return t * t * (3 - 2 * t)


def radians_(d):
    return d * pi / 180.0


BOX_F = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


# ------------------------------------------------------------------ GEOMETRIA BASE
class Mesh:
    """Acumula geometria por material. Una seccion = un Mesh = pocos objetos."""

    def __init__(self, name):
        self.name = name
        self.g = {}
        self.T = (0.0, 0.0, 0.0, 0.0, 1.0, 0.0)
        self.stack = []

    def push(self, x=0.0, y=0.0, z=0.0, yaw=0.0):
        ox, oy, oz, yw, c, s = self.T
        self.stack.append(self.T)
        nyw = yw + yaw
        self.T = (ox + x * c - y * s, oy + x * s + y * c, oz + z, nyw, cos(nyw), sin(nyw))

    def pop(self):
        self.T = self.stack.pop()

    @contextmanager
    def at(self, x=0.0, y=0.0, z=0.0, yaw=0.0):
        self.push(x, y, z, yaw)
        try:
            yield self
        finally:
            self.pop()

    def W(self, p):
        ox, oy, oz, _, c, s = self.T
        return (ox + p[0] * c - p[1] * s, oy + p[0] * s + p[1] * c, oz + p[2])

    def add(self, mat, verts, faces, closed=True):
        g = self.g.setdefault((mat, closed), [[], []])
        base = len(g[0])
        g[0].extend(self.W(v) for v in verts)
        g[1].extend(tuple(base + i for i in f) for f in faces)

    def box(self, sx, sy, sz, loc, mat, yaw=0.0):
        x, y, z = loc
        c, s = cos(yaw), sin(yaw)
        hx, hy = sx / 2, sy / 2
        v = []
        for zz in (z, z + sz):
            for px, py in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)):
                v.append((x + px * c - py * s, y + px * s + py * c, zz))
        self.add(mat, v, BOX_F)

    def cyl(self, rb, rt, h, loc, mat, n=12, yaw=0.0):
        x, y, z = loc
        v = [(x + rb * cos(yaw + TAU * i / n), y + rb * sin(yaw + TAU * i / n), z) for i in range(n)]
        f = [tuple(range(n - 1, -1, -1))]
        if rt > 0:
            v += [(x + rt * cos(yaw + TAU * i / n), y + rt * sin(yaw + TAU * i / n), z + h) for i in range(n)]
            f.append(tuple(range(n, 2 * n)))
            f += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        else:
            v.append((x, y, z + h))
            f += [(i, (i + 1) % n, n) for i in range(n)]
        self.add(mat, v, f)

    def prism(self, pts, z, h, mat):
        n = len(pts)
        v = [(px, py, z) for px, py in pts] + [(px, py, z + h) for px, py in pts]
        f = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
        f += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        self.add(mat, v, f)

    def pyr(self, w, d, h, loc, mat, yaw=0.0):
        x, y, z = loc
        c, s = cos(yaw), sin(yaw)
        v = [(x + px * c - py * s, y + px * s + py * c, z) for px, py in
             ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))] + [(x, y, z + h)]
        self.add(mat, v, [(0, 3, 2, 1), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)])

    def _basis(self, p0, p1):
        dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        L = math.sqrt(dx * dx + dy * dy + dz * dz)
        if L < 1e-6:
            return None
        a = (dx / L, dy / L, dz / L)
        ref = (0.0, 0.0, 1.0) if abs(a[2]) < 0.92 else (0.0, 1.0, 0.0)
        ux, uy, uz = a[1] * ref[2] - a[2] * ref[1], a[2] * ref[0] - a[0] * ref[2], a[0] * ref[1] - a[1] * ref[0]
        ul = math.sqrt(ux * ux + uy * uy + uz * uz)
        u = (ux / ul, uy / ul, uz / ul)
        v = (a[1] * u[2] - a[2] * u[1], a[2] * u[0] - a[0] * u[2], a[0] * u[1] - a[1] * u[0])
        return u, v

    def beam(self, p0, p1, t, mat):
        b = self._basis(p0, p1)
        if b is None:
            return
        u, v = b
        h = t / 2
        vs = []
        for p in (p0, p1):
            for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                vs.append((p[0] + h * (su * u[0] + sv * v[0]), p[1] + h * (su * u[1] + sv * v[1]),
                           p[2] + h * (su * u[2] + sv * v[2])))
        self.add(mat, vs, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])

    def sector(self, cx, cy, r0, r1, a0, a1, z, h, mat, step_=0.12):
        m = max(1, int(abs(a1 - a0) / step_))
        v = []
        for k in range(m + 1):
            a = a0 + (a1 - a0) * k / m
            c, s = cos(a), sin(a)
            v += [(cx + r1 * c, cy + r1 * s, z), (cx + r1 * c, cy + r1 * s, z + h),
                  (cx + r0 * c, cy + r0 * s, z), (cx + r0 * c, cy + r0 * s, z + h)]
        f = []
        for k in range(m):
            p, q = 4 * k, 4 * (k + 1)
            f += [(p, q, q + 1, p + 1), (p + 1, q + 1, q + 3, p + 3), (p + 2, q + 2, q, p), (p + 3, q + 3, q + 2, p + 2)]
        f += [(0, 1, 3, 2), (4 * m, 4 * m + 2, 4 * m + 3, 4 * m + 1)]
        self.add(mat, v, f)

    def varc(self, cx, z, r0, r1, depth, a0, a1, mat, y=0.0, step_=0.14):
        m = max(1, int(abs(a1 - a0) / step_))
        v = []
        for k in range(m + 1):
            a = a0 + (a1 - a0) * k / m
            c, s = cos(a), sin(a)
            for r in (r1, r0):
                for dy in (-depth / 2, depth / 2):
                    v.append((cx + r * c, y + dy, z + r * s))
        f = []
        for k in range(m):
            p, q = 4 * k, 4 * (k + 1)
            f += [(p, q, q + 1, p + 1), (p + 2, p + 3, q + 3, q + 2), (p, p + 2, q + 2, q), (p + 1, q + 1, q + 3, p + 3)]
        f += [(0, 1, 3, 2), (4 * m, 4 * m + 2, 4 * m + 3, 4 * m + 1)]
        self.add(mat, v, f)

    def tube(self, p0, p1, r0, r1, mat, n=10):
        b = self._basis(p0, p1)
        if b is None:
            return
        u, v = b
        vs = []
        for p, r in ((p0, r0), (p1, r1)):
            for i in range(n):
                a = TAU * i / n
                ca, sa = cos(a) * r, sin(a) * r
                vs.append((p[0] + ca * u[0] + sa * v[0], p[1] + ca * u[1] + sa * v[1], p[2] + ca * u[2] + sa * v[2]))
        f = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
        f += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        self.add(mat, vs, f)

    def dome(self, r, loc, mat, n=12, rings=3):
        x, y, z = loc
        v = []
        for j in range(rings):
            rho = r * cos(pi / 2 * j / rings)
            zz = r * sin(pi / 2 * j / rings)
            for i in range(n):
                a = TAU * i / n
                v.append((x + rho * cos(a), y + rho * sin(a), z + zz))
        apex = len(v)
        v.append((x, y, z + r))
        f = []
        for j in range(rings - 1):
            for i in range(n):
                p = j * n + i
                q = j * n + (i + 1) % n
                p2 = (j + 1) * n + i
                q2 = (j + 1) * n + (i + 1) % n
                f.append((p, q, q2, p2))
        last = (rings - 1) * n
        for i in range(n):
            f.append((last + i, last + (i + 1) % n, apex))
        self.add(mat, v, f)

    def cloth(self, top, bot, mat):
        n = len(top)
        self.add(mat, list(top) + list(bot), [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], closed=False)

    def flush(self, coll):
        made = 0
        for (mat, closed), (verts, faces) in self.g.items():
            if not faces:
                continue
            name = f"MF71_{self.name}_{mat}" + ("" if closed else "_tela")
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata([(v[0] + CENTER[0], v[1] + CENTER[1], v[2]) for v in verts], [], faces)
            mesh.update()
            if closed and bmesh is not None:
                bm = bmesh.new()
                bm.from_mesh(mesh)
                bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
                bm.to_mesh(mesh)
                bm.free()
            mesh.materials.append(material(mat))
            obj = bpy.data.objects.new(name, mesh)
            coll.objects.link(obj)
            made += 1
        return made


# ------------------------------------------------------------------ ALTURA DEL TERRENO
def land_sd(x, y):
    """Distancia aproximada al borde de la tierra con costa irregular (positiva dentro)."""
    half = 240.0 - 85.0 * S((y - 60.0) / 150.0)
    dx = half - abs(x)
    dy = min(y - YF, YB - y)
    if dx < RC and dy < RC:
        base = RC - hypot(RC - dx, RC - dy)
    else:
        base = min(dx, dy)
    wob = 5.0 * sin(x * .031 + y * .017) + 3.0 * cos(x * .023 - y * .043) + 1.5 * sin(x * .09 + y * .07)
    return base + wob


def zprof(y):
    """Niveles: puerto/sishibukai (TER_Z) -> muro de contencion -> explanada (L_MID) -> rampa -> fortaleza."""
    z = TER_Z + (L_MID - TER_Z) * S((y - 14.0) / 5.0)             # escalon casi vertical en y=14..19
    z += (TOP_Z - L_MID) * S((y - 62.0) / 46.0)                   # rampa larga y = 62..108
    return z


def terr(v, st=4.0):
    """Cuantiza a bancales: llano + contrahuella corta."""
    k = math.floor(v / st)
    f = v / st - k
    return st * (k + S((f - .7) / .3))


def height(x, y):
    edge = S(land_sd(x, y) / 12.0)
    base = SEA_Z + (zprof(y) - SEA_Z) * edge
    side = S((abs(x) - 36.0) / 24.0)
    zy = S((y - 24.0) / 16.0) * (1.0 - S((y - 118.0) / 14.0))
    raw = side * zy * (13.0 + 5.0 * sin(x * .045 + 1.0) * cos(y * .05) + 3.0 * sin(x * .11 - y * .09))
    hill = terr(max(0.0, raw))                                    # colinas con bancales de hierba
    ridge = 7.0 * S((y - 120.0) / 60.0) * (.5 + .5 * sin(x * .05 + y * .03))
    return base + (hill + ridge) * edge


def gz(x, y):
    return max(0.5, height(x, y))


# ------------------------------------------------------------------ TERRENO
def zone(cx, cy, h, slope):
    patch = (int(cx // 17) * 7919 + int(cy // 13) * 104729) % 5
    tile = (int(cx // 12) + int(cy // 12)) % 2
    if h < 2.5 and slope < .7:
        return "arena"
    if slope > 1.0:
        return "piedra2" if 12.0 < cy < 130.0 else "roca_gris"
    if h < -12:
        return "roca3"
    if cy < 19.0:                                    # nivel 1: sishibukai y puerto
        return "marmol" if tile == 0 else "marmol2"
    if abs(cx) > 36.0 and cy < 122.0:                # colinas aterrazadas con hierba
        return "cesped" if patch < 3 else "cesped2"
    if cy < 62.0:                                    # nivel 2: explanada central
        if abs(cx) < 8.0:
            return "marmol"
        return "adoquin" if tile == 0 else "piedra2"
    if cy < 110.0:                                   # rampa
        if abs(cx) < 16.0:
            return "marmol"
        return "cesped" if patch < 3 else "cesped2"
    if abs(cx) < 80.0 and cy < 136.0:                # explanada ante la fortaleza
        return "marmol" if tile == 0 else "marmol2"
    return "cesped" if patch < 2 else ("cesped3" if patch < 4 else "piedra")


def sec_terrain(coll):
    xs = [-250.0 + i * CELL for i in range(int(500 / CELL) + 1)]
    ys = [YF - 12.0 + j * CELL for j in range(int((YB - YF + 28.0) / CELL) + 1)]
    H = [[height(x, y) for x in xs] for y in ys]
    nx = len(xs)
    verts = [(x + CENTER[0], y + CENTER[1], H[j][i]) for j, y in enumerate(ys) for i, x in enumerate(xs)]
    by_mat = {}
    for j in range(len(ys) - 1):
        for i in range(nx - 1):
            hs = (H[j][i], H[j][i + 1], H[j + 1][i + 1], H[j + 1][i])
            if max(hs) < -20.0:
                continue
            cx, cy = xs[i] + CELL / 2, ys[j] + CELL / 2
            mat = zone(cx, cy, sum(hs) / 4, (max(hs) - min(hs)) / CELL)
            a = j * nx + i
            by_mat.setdefault(mat, []).append((a, a + 1, a + nx + 1, a + nx))
    for mat, faces in by_mat.items():
        used = sorted({v for f in faces for v in f})
        remap = {o: k for k, o in enumerate(used)}
        mesh = bpy.data.meshes.new(f"MF71_TERRENO_{mat}")
        mesh.from_pydata([verts[o] for o in used], [], [tuple(remap[v] for v in f) for f in faces])
        mesh.update()
        for poly in mesh.polygons:
            poly.use_smooth = True
        mesh.materials.append(material(mat))
        coll.objects.link(bpy.data.objects.new(f"MF71_TERRENO_{mat}", mesh))


def sec_sea(coll):
    m = Mesh("MAR")
    rng = random.Random(SEED + 3)
    m.box(1600, 1600, .5, (0, 0, -.5), "agua")
    for r, mat, z in ((430.0, "agua5", .10), (340.0, "agua4", .25), (272.0, "agua2", .40), (244.0, "agua3", .55)):
        m.cyl(r, r, .1, (0, 90.0, z), mat, n=96)
    # espuma en la costa
    xs = -262.0
    while xs < 262.0:
        ys = YF - 24.0
        while ys < YB + 24.0:
            sd = land_sd(xs, ys)
            if 4.0 < sd < 8.5 and rng.random() < .55 and hypot(xs, ys - HY) > RING_OUT + 10:
                m.box(rng.uniform(3.5, 6.5), rng.uniform(2.4, 4.0), .22,
                      (xs + rng.uniform(-1.5, 1.5), ys + rng.uniform(-1.5, 1.5), .62), "espuma", rng.uniform(0, pi))
            ys += 3.5
        xs += 3.5
    # farallones
    for k in range(11):
        a = TAU * k / 11 + rng.uniform(-.15, .15)
        d = rng.uniform(300, 380)
        x, y = d * cos(a), 90 + d * sin(a) * .9
        if land_sd(x, y) > -40 or hypot(x, y - HY) < RING_OUT + 30:
            continue
        sea_stack(m, x, y, rng)
    m.flush(coll)


# ------------------------------------------------------------------ PIEZAS
def lamp(m, x, y, z=None, h=6.5, mat="luz"):
    z = gz(x, y) if z is None else z
    m.cyl(.45, .3, h, (x, y, z), "hierro", n=6)
    m.box(1.5, 1.5, 1.8, (x, y, z + h), mat)
    m.pyr(2.2, 2.2, 1.2, (x, y, z + h + 1.8), "hierro")


def brazier(m, x, y, z=None):
    z = gz(x, y) if z is None else z
    m.cyl(.5, .5, 3.2, (x, y, z), "hierro", n=6)
    m.cyl(2.2, 1.4, 1.6, (x, y, z + 3.2), "hierro", n=8)
    m.cyl(1.5, 0.0, 3.4, (x, y, z + 4.8), "tinta", n=6)


def flag(m, x, y, z, h, w=7.0, mat="rojo", yaw=0.0):
    with m.at(x, y, z, yaw):
        m.cyl(.35, .25, h, (0, 0, 0), "hierro", n=6)
        hh = w * .55
        top = [(k * w / 3, (0, .9, -.9, 0)[k], h - 0.3) for k in range(4)]
        bot = [(k * w / 3, (0, .9, -.9, 0)[k] * .8, h - hh) for k in range(4)]
        m.cloth(top, bot, mat)
        m.box(.5, .5, .5, (0, 0, h), "oro")


def drum(m, x, y, r, h, green=False, z=None):
    zg = gz(x, y) if z is None else z
    base = zg - 7.0 if z is None else SEA_Z
    m.cyl(r * 1.1, r * 1.1, zg - base, (x, y, base), "piedra2", n=18)
    m.cyl(r, r * .97, h, (x, y, zg), "blanco", n=18)
    m.cyl(r * 1.03, r * 1.03, .9, (x, y, zg + h * .55), "marmol2", n=18)
    m.cyl(r * 1.06, r * 1.06, 1.6, (x, y, zg + h), "marmol2", n=18)
    m.cyl(r * .92, r * .92, .3, (x, y, zg + h + 1.6), "cesped2" if green else "marmol", n=18)
    for k in range(6):
        a = TAU * k / 6 + .4
        m.box(.8, 2.4, 5.0, (x + r * .98 * cos(a), y + r * .98 * sin(a), zg + h * .3), "tinta", a)
    for k in range(14):
        a = TAU * k / 14
        m.box(1.8, 1.3, 1.7, (x + r * cos(a), y + r * sin(a), zg + h + 1.6), "blanco", a + pi / 2)
    if green:
        for k in range(4):
            a = TAU * k / 4 + .7
            m.dome(r * .22, (x + r * .45 * cos(a), y + r * .45 * sin(a), zg + h + 1.8), "arbusto", n=8, rings=3)


def atalaya(m, x, y, z):
    """Atalaya de cima: base de piedra, balcon rojo, tejado curvo azul y bandera de la Marina."""
    m.cyl(9.0, 8.0, 3.0, (x, y, z), "marmol2", n=10)
    m.box(7.0, 7.0, 8.0, (x, y, z + 3.0), "blanco")
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.box(1.0, 1.0, 8.0, (x + sx * 3.9, y + sy * 3.9, z + 3.0), "rojo")
    m.box(10.0, 10.0, 1.0, (x, y, z + 3.0), "rojo")
    for sx in (-1, 1):
        m.box(10.0, .5, .5, (x, y + sx * 4.9, z + 5.2), "rojo")
        m.box(.5, 10.0, .5, (x + sx * 4.9, y, z + 5.2), "rojo")
    pagoda_roof(m, x, y, 7.0, 7.0, z + 11.0, 5.5, 2.0, 2.0, "marino2", over=3.6)
    m.cyl(.4, 0, 2.2, (x, y, z + 16.5), "oro", n=5)
    flag_marine(m, x, y, z + 11.0, 16.0, 11.0)


def cannon(m, x, y, z, yaw, s=1.0):
    with m.at(x, y, z, yaw):
        m.box(5 * s, 4 * s, 1.6 * s, (0, 0, 0), "madera2")
        for sx in (-1, 1):
            m.cyl(1.5 * s, 1.5 * s, .8 * s, (sx * 2.5 * s, 0, 0.1), "hierro", n=8)
        m.tube((0, -2 * s, 2.3 * s), (0, 5.5 * s, 2.9 * s), 1.1 * s, .85 * s, "hierro", n=8)
        m.tube((0, 5.3 * s, 2.9 * s), (0, 5.9 * s, 2.95 * s), 1.3 * s, 1.3 * s, "oro", n=8)


def ship(m, x, y, yaw, s=1.0):
    """Barco de madera: casco con proa afilada, cubierta y dos mastiles con velas."""
    L, W = 22.0 * s, 8.0 * s
    with m.at(x, y, -.8, yaw):
        m.prism([(-L / 2, -W / 2), (L / 2 - 4 * s, -W / 2), (L / 2, 0), (L / 2 - 4 * s, W / 2),
                 (-L / 2, W / 2)], 0, 3.0 * s, "madera2")
        m.box(L - 3 * s, W - 1.2 * s, .5 * s, (0, 0, 3.0 * s), "madera")
        m.box(L * .45, W * .6, 1.6 * s, (-L * .15, 0, 3.5 * s), "madera2")          # castillo de popa
        for mx in (-L * .22, L * .12):
            top = 3.5 * s + 22.0 * s
            m.cyl(.4 * s, .3 * s, 22.0 * s, (mx, 0, 3.5 * s), "madera2", n=6)
            m.cloth([(mx, -W * .45, top - 1.0 * s), (mx, 0, top), (mx, W * .45, top - 1.0 * s)],
                    [(mx, -W * .4, 7.0 * s), (mx, 0, 7.0 * s), (mx, W * .4, 7.0 * s)], "vela")
            flag(m, mx, 0, top, 4.0 * s, 3.0 * s, "rojo")


def sec_ships(coll):
    m = Mesh("BARCOS")
    ship(m, -35, -190, .5, 1.0)
    ship(m, 45, -150, -.3, .9)
    ship(m, -120, -270, 1.2, 1.2)
    ship(m, 140, -250, -.8, 1.1)
    m.flush(coll)


# ------------------------------------------------------------------ PIEZAS v71
def blob(m, x, y, z, rx, ry, rz, mat, n=10, rings=4):
    """Semielipsoide de base plana (nubes, copas, arbustos)."""
    v, f = [], []
    for j in range(rings):
        t = pi / 2 * j / rings
        rho, zz = cos(t), sin(t)
        for i in range(n):
            a = TAU * i / n
            v.append((x + rx * rho * cos(a), y + ry * rho * sin(a), z + rz * zz))
    apex = len(v)
    v.append((x, y, z + rz))
    for j in range(rings - 1):
        for i in range(n):
            p, q = j * n + i, j * n + (i + 1) % n
            f.append((p, q, q + n, p + n))
    last = (rings - 1) * n
    for i in range(n):
        f.append((last + i, last + (i + 1) % n, apex))
    f.append(tuple(range(n - 1, -1, -1)))
    m.add(mat, v, f)


def frustum(m, fy, back_b, back_t, wb, wt, z, h, mat):
    """Muro troncopiramidal: cara frontal vertical (en y=fy), lados y trasera inclinados."""
    v = [(-wb / 2, fy, z), (wb / 2, fy, z), (wb / 2, back_b, z), (-wb / 2, back_b, z),
         (-wt / 2, fy, z + h), (wt / 2, fy, z + h), (wt / 2, back_t, z + h), (-wt / 2, back_t, z + h)]
    m.add(mat, v, BOX_F)


def ring_trim(m, cx, cy, w, d, z, t=1.0, h=.9, mat="oro"):
    m.box(w + t, t, h, (cx, cy - d / 2, z), mat)
    m.box(w + t, t, h, (cx, cy + d / 2, z), mat)
    m.box(t, d - t, h, (cx - w / 2, cy, z), mat)
    m.box(t, d - t, h, (cx + w / 2, cy, z), mat)


def railing(m, x0, y0, x1, y1, z, h=3.4, step=5.0, mat="rojo"):
    L = hypot(x1 - x0, y1 - y0)
    n = max(1, int(L / step))
    for k in range(n + 1):
        t = k / n
        m.box(.8, .8, h, (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, z), mat)
    m.beam((x0, y0, z + h), (x1, y1, z + h), .8, mat)


def stroke(m, x, y, z, a, b, t, mat="tinta"):
    m.beam((x + a[0], y, z + a[1]), (x + b[0], y, z + b[1]), t, mat)


def glyph(m, x, y, z, s, strokes):
    for a, b in strokes:
        stroke(m, x, y, z, (a[0] * s, a[1] * s), (b[0] * s, b[1] * s), 1.9 * s)


GLYPH_GUN = [((-8, 12), (8, 12)), ((-8, 12), (-8, 7)), ((8, 12), (8, 7)), ((-9, 6), (9, 6)),
             ((-7, 6), (-7, -4)), ((7, 6), (7, -4)), ((-7, -4), (7, -4)), ((-7, 1), (7, 1)),
             ((0, 12), (0, -12)), ((-10, -8), (10, -8))]

GLYPH_KAI = [((-12, 10), (-9, 7)), ((-12, 3), (-9, 0)), ((-12, -4), (-8, -9)), ((-4, 12), (11, 12)),
             ((-5, 9), (10, 9)), ((-4, 6), (-4, -8)), ((9, 6), (9, -8)), ((-4, 6), (9, 6)),
             ((-4, -8), (9, -8)), ((2, 6), (2, -8)), ((-4, -1), (9, -1)), ((-4, 2), (9, 2))]


def pagoda_roof(m, x, y, w, d, z, h, tw, td, mat="marino2", over=4.6):
    """Tejado de pagoda concavo con aleros que se alzan; la cima encaja con el piso siguiente (tw x td)."""
    N = 7
    ew, ed = w / 2 + over, d / 2 + over
    rings = [(ew + 2.4, ed + 2.4, z + 2.2), (ew, ed, z)]
    for i in range(1, N + 1):
        t = i / N
        u = t ** .9
        rings.append((ew + (tw / 2 - ew) * u, ed + (td / 2 - ed) * u, z + h * t ** 1.8))
    v, f_ = [], []
    for hw, hd, zz in rings:
        v += [(x - hw, y - hd, zz), (x + hw, y - hd, zz), (x + hw, y + hd, zz), (x - hw, y + hd, zz)]
    for i in range(len(rings) - 1):
        a, b = 4 * i, 4 * (i + 1)
        for k in range(4):
            f_.append((a + k, a + (k + 1) % 4, b + (k + 1) % 4, b + k))
    f_.append((0, 3, 2, 1))
    f_.append(tuple(range(4 * (len(rings) - 1), 4 * len(rings))))
    m.add(mat, v, f_)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.cyl(.9, 0, 3.0, (x + sx * (ew + 2.1), y + sy * (ed + 2.1), z + 2.2), "oro", n=5)


def flag_marine(m, x, y, z, h, w=9.0):
    """Bandera blanca de la Marina con emblema negro."""
    m.cyl(.35, .25, h, (x, y, z), "hierro", n=6)
    hh = w * .6
    top = [(x + k * w / 3, y + (0, .9, -.9, 0)[k], z + h - .3) for k in range(4)]
    bot = [(x + k * w / 3, y + (0, .9, -.9, 0)[k] * .8, z + h - hh) for k in range(4)]
    m.cloth(top, bot, "vela")
    cx, cz = x + w * .5, z + h - hh * .5
    m.tube((cx, y - 1.6, cz), (cx, y + 1.6, cz), hh * .26, hh * .26, "tinta", n=10)
    m.box(.5, .5, .5, (x, y, z + h), "oro")


def turret(m, x, y, z, r, h, roof="marino2", rh=None):
    m.cyl(r * 1.18, r * 1.18, 2.4, (x, y, z), "piedra2", n=14)
    m.cyl(r, r * .94, h, (x, y, z + 2.4), "blanco", n=14)
    for q in (.35, .7):
        m.cyl(r * 1.05, r * 1.05, .8, (x, y, z + 2.4 + h * q), "oro", n=14)
    for k in range(5):
        a = TAU * k / 5 + .5
        m.box(.7, 1.7, 3.0, (x + r * .96 * cos(a), y + r * .96 * sin(a), z + 2.4 + h * .5), "ventana", a)
    m.cyl(r * 1.2, r * 1.2, 1.4, (x, y, z + 2.4 + h), "oro", n=14)
    rh = rh or r * 2.4
    m.cyl(r * 1.45, 0, rh, (x, y, z + 3.8 + h), roof, n=14)
    m.cyl(.3, 0, r * .8, (x, y, z + 3.8 + h + rh), "oro", n=5)


def pavilion(m, x, y, z):
    m.cyl(6.0, 6.0, 1.2, (x, y, z), "marmol", n=10)
    for k in range(6):
        a = TAU * k / 6
        m.cyl(.5, .5, 6.0, (x + 4.6 * cos(a), y + 4.6 * sin(a), z + 1.2), "rojo", n=6)
    m.cyl(6.4, 6.4, .8, (x, y, z + 7.2), "oro", n=10)
    m.cyl(7.8, .6, 4.4, (x, y, z + 8.0), "marino2", n=10)
    m.cyl(.35, 0, 2.0, (x, y, z + 12.4), "oro", n=5)


def tree(m, x, y, z, rng):
    k = rng.random()
    s_ = rng.uniform(.8, 1.5)
    if k < .45:                                                  # pino
        m.cyl(.45 * s_, .35 * s_, 3.0 * s_, (x, y, z), "tronco", n=5)
        for j in range(3):
            m.cyl((3.4 - j * .8) * s_, 0, 3.8 * s_, (x, y, z + (2.2 + j * 2.2) * s_), "hoja" if j % 2 == 0 else "hoja2", n=7)
    elif k < .85:                                                # arbol redondo
        m.cyl(.5 * s_, .4 * s_, 3.6 * s_, (x, y, z), "tronco", n=5)
        blob(m, x, y, z + 3.6 * s_, 3.2 * s_, 3.2 * s_, 2.6 * s_, "hoja", n=8, rings=3)
        blob(m, x + 1.2 * s_, y + .6 * s_, z + 4.4 * s_, 2.2 * s_, 2.2 * s_, 2.0 * s_, "hoja2", n=8, rings=3)
        blob(m, x - 1.0 * s_, y - .5 * s_, z + 4.0 * s_, 2.0 * s_, 2.0 * s_, 1.8 * s_, "hoja2", n=8, rings=3)
    else:                                                        # arbusto
        blob(m, x, y, z, 2.2 * s_, 2.2 * s_, 1.6 * s_, "arbusto", n=8, rings=3)


def sea_stack(m, x, y, rng):
    """Farallon rocoso en el mar."""
    h = rng.uniform(26, 70)
    r = rng.uniform(9, 17)
    z = SEA_Z + 3
    layers = 4
    hh = (h + 25) / layers
    for k in range(layers):
        t = k / layers
        rb = r * (1 - .55 * t) * rng.uniform(.85, 1.1)
        rt = r * (1 - .55 * (k + 1) / layers) * rng.uniform(.8, 1.05)
        ox, oy = rng.uniform(-1, 1) * t * r * .4, rng.uniform(-1, 1) * t * r * .4
        m.cyl(rb, rt, hh, (x + ox, y + oy, z + k * hh), ("roca_gris", "roca_lav", "roca2")[k % 3], n=7,
              yaw=rng.uniform(0, 1))
    blob(m, x, y, z + h + 25, r * .55, r * .55, 3.0, "hoja2", n=8, rings=3)


# ------------------------------------------------------------------ MALECON Y ANILLO
def sec_seawall(coll):
    m = Mesh("MURALLAS")
    fr, bk = HY - 14.0, HY + 4.0
    mid = (fr + bk) / 2
    for sgn in (-1, 1):
        x0, x1 = 132.0, 240.0
        cx, L = sgn * (x0 + x1) / 2, x1 - x0
        m.box(L, bk - fr, WALL_TOP - SEA_Z, (cx, mid, SEA_Z), "ladrillo")
        m.box(L + 2, bk - fr + 2, 1.6, (cx, mid, WALL_TOP), "marmol2")
        for k in range(5):
            xx = sgn * (x0 + 10 + k * 22.0)
            m.dome(3.6, (xx, fr + .5, WALL_TOP + 1.6), "tinta", n=10, rings=3)
        for k in range(7):
            cannon(m, sgn * (x0 + 8.0 + k * 15.0), fr + 7.0, WALL_TOP + 1.6, pi, 1.0)
    m.flush(coll)


def sec_ring_gate(coll):
    m = Mesh("ANILLO")
    rng = random.Random(SEED + 40)
    cx, cy = RING_CX, RING_CY
    spans = [(pi, GATE_A - GATE_HALF), (GATE_A + GATE_HALF, TAU)]
    for a0, a1 in spans:
        m.sector(cx, cy, RING_IN, RING_OUT, a0, a1, SEA_Z, WALL_TOP - SEA_Z, "ladrillo", step_=.05)
        m.sector(cx, cy, RING_IN - 1, RING_OUT + 1, a0, a1, WALL_TOP, 1.6, "marmol2", step_=.05)
        m.sector(cx, cy, RING_IN - 1, RING_IN + 1.2, a0, a1, WALL_TOP + 1.6, .6, "oro", step_=.05)

    def in_gate(a, pad=0.0):
        d = (a - GATE_A + pi) % TAU - pi
        return abs(d) < GATE_HALF + pad

    for k in range(0, 360, 4):                          # almenas irregulares
        a = radians_(k)
        if a < pi or in_gate(a, .05):
            continue
        h = 1.6 + rng.uniform(0, 1.8)
        x, y = cx + RING_OUT * cos(a), cy + RING_OUT * sin(a)
        m.box(3.2, 2.2, h, (x, y, WALL_TOP + 1.6), "marmol2", yaw=a)
    for k in range(0, 360, 5):                          # ojos de canon
        a = radians_(k)
        if a < pi or in_gate(a, .12):
            continue
        x, y = cx + (RING_OUT - 3.5) * cos(a), cy + (RING_OUT - 3.5) * sin(a)
        m.dome(3.0, (x, y, WALL_TOP + 1.6), "tinta", n=10, rings=3)

    gy = cy - GATE_R
    m.varc(0, WALL_TOP - 6, 23, 27, 4.0, 0, pi, "marmol2", y=gy)
    for sx in (-1, 1):
        m.box(4.0, 4.0, WALL_TOP - SEA_Z + 8, (sx * 25.0, gy, SEA_Z), "marmol2")
        m.box(5.0, 5.0, 2.0, (sx * 25.0, gy, WALL_TOP + 1.2), "oro")
    for a in (GATE_A - GATE_HALF - .10, GATE_A + GATE_HALF + .10):
        drum(m, cx + RING_OUT * cos(a), cy + RING_OUT * sin(a), 12.0, 16.0, z=WALL_TOP)
        flag_marine(m, cx + RING_OUT * cos(a), cy + RING_OUT * sin(a), WALL_TOP + 17.6, 14.0, 8.0)
    for a in (GATE_A - .75, GATE_A + .75):
        drum(m, cx + RING_OUT * cos(a), cy + RING_OUT * sin(a), 10.0, 12.0 + rng.uniform(0, 4), z=TER_Z)

    for k in range(0, 360, 12):                         # banderines colgantes en la muralla
        a = radians_(k)
        if a < pi or in_gate(a, .16):
            continue
        x, y = cx + (RING_OUT + .3) * cos(a), cy + (RING_OUT + .3) * sin(a)
        m.box(3.0, .35, 10.0, (x, y, WALL_TOP - 10.5), "marino", a + pi / 2)
        m.box(3.2, .45, 1.0, (x, y, WALL_TOP - 11.5), "oro", a + pi / 2)

    # agua interior de la bahia
    pts = [(cx + (RING_IN - 1) * cos(pi + pi * k / 36), cy + (RING_IN - 1) * sin(pi + pi * k / 36))
           for k in range(37)]
    m.prism(pts, 0.0, .25, "agua2")
    m.flush(coll)


# ------------------------------------------------------------------ TERRAZA FRONTAL
def sec_terrace(coll):
    m = Mesh("TERRAZA")
    py = -56.0
    m.cyl(34.0, 34.0, .9, (0, py, TER_Z), "marmol", n=48)
    for k in range(48):
        a0_, a1_ = TAU * k / 48, TAU * (k + 1) / 48
        m.sector(0, py, 34.0, 36.6, a0_, a1_, TER_Z, 1.0, "oro", step_=.2)
    # fuente de tres niveles
    m.cyl(9.0, 9.0, 1.8, (0, py, TER_Z + .9), "marmol", n=20)
    m.cyl(7.8, 7.8, .3, (0, py, TER_Z + 2.7), "agua", n=20)
    m.cyl(2.5, 2.5, 6.0, (0, py, TER_Z + 2.7), "marmol2", n=12)
    m.cyl(4.5, 4.5, .6, (0, py, TER_Z + 8.7), "marmol2", n=12)
    m.cyl(1.2, 0, 4.0, (0, py, TER_Z + 9.3), "oro", n=6)
    for k in range(16):
        a = TAU * k / 16
        lamp(m, 41 * cos(a), py + 41 * sin(a), TER_Z, h=6.5)

    # avenida central con farolas y banderas
    y0, y1 = HY + 8.0, 10.0
    m.box(26, y1 - y0, .3, (0, (y0 + y1) / 2, TER_Z), "marmol")
    for sx in (-1, 1):
        m.box(.9, y1 - y0, .4, (sx * 13.4, (y0 + y1) / 2, TER_Z), "oro")
    yy, q = y0 + 14.0, 0
    while yy < y1 - 6.0:
        for sx in (-1, 1):
            lamp(m, sx * 18.5, yy, TER_Z, h=6.5)
            if q % 2 == 0:
                flag(m, sx * 22.5, yy + 4.0, TER_Z, 20, 8, "marino" if sx < 0 else "rojo")
        yy += 15.0
        q += 1
    for sx in (-1, 1):
        brazier(m, sx * 30.0, HY + 14.0, TER_Z)

    # plazas laterales con columnas
    for sx in (-1, 1):
        cx, cy = sx * 98.0, -60.0
        m.cyl(17.0, 17.0, .8, (cx, cy, TER_Z), "marmol", n=32)
        for k in range(4):
            a = TAU * k / 4 + .4
            m.box(1.4, 1.4, 9.0, (cx + 10.0 * cos(a), cy + 10.0 * sin(a), TER_Z + .8), "marmol2")
            m.dome(1.4, (cx + 10.0 * cos(a), cy + 10.0 * sin(a), TER_Z + 9.8), "oro", n=8, rings=3)
        for k in range(8):
            a = TAU * k / 8
            lamp(m, cx + 21 * cos(a), cy + 21 * sin(a), TER_Z, h=5.5)

    # baterias de canones elevadas
    for sx in (-1, 1):
        x0, x1 = 138.0, 232.0
        y0b, y1b = HY + 8.0, HY + 56.0
        cxp, cyp = sx * (x0 + x1) / 2, (y0b + y1b) / 2
        m.box(x1 - x0, y1b - y0b, 3.0, (cxp, cyp, TER_Z), "marmol2")
        m.box(1.8, y1b - y0b, 4.6, (sx * x0, cyp, TER_Z), "ladrillo")
        m.box(x1 - x0, 1.8, 4.6, (cxp, y1b, TER_Z), "ladrillo")
        for yy2 in (y0b + 14.0, y0b + 34.0):
            for k in range(8):
                cannon(m, sx * (x0 + 10.0 + k * 11.5), yy2, TER_Z + 3.0, pi, 1.0)
        for k in range(5):
            lamp(m, sx * (x0 + 8.0 + k * 20.0), y1b - 3.0, TER_Z + 3.0, h=5.5)
    m.flush(coll)


# ------------------------------------------------------------------ COLINA
def sec_slopes(coll):
    m = Mesh("TERRAZAS_COLINA")
    for yy in (44.0, 68.0, 92.0):
        for sgn in (-1, 1):
            x = 26.0
            while x < 232.0:
                px = sgn * (x + 6.0)
                x += 12.0
                if land_sd(px, yy) < 14:
                    continue
                if any(hypot(px - dx, yy - dy) < dr + 3 for dx, dy, dr, _, _ in DRUMS):
                    continue
                if any(hypot(px - qx, yy - qy) < qr + 3 for qx, qy, qr, _ in PEAKS):
                    continue
                zg = height(px, yy)
                m.box(12, 2.4, 6.5, (px, yy, zg - 2.5), "blanco")
                m.box(12.6, 3.0, .8, (px, yy, zg + 4.0), "marmol2")
                if int(abs(px)) % 3 == 0:
                    lamp(m, px, yy - 2.5, zg + 4.0, h=5.5)
    m.flush(coll)


def figure(m, x, y, z, col):
    m.box(5, 4, 1.4, (x, y, z), "piedra2")
    for sx in (-1, 1):
        m.box(1.6, 1.4, 5, (x + sx * 1.0, y, z + 1.4), "hierro")
    m.box(4.2, 2.4, 5.5, (x, y, z + 6.4), col)
    m.box(4.8, .6, 9.5, (x, y + 1.7, z + 2.0), "blanco")             # capa
    m.cyl(1.3, 1.3, 2.2, (x, y, z + 11.9), "marfil", n=8)
    m.cyl(1.9, 1.9, .5, (x, y, z + 14.0), col, n=8)


def sec_levels(coll):
    """Muro de contencion con gran escalinata, rampa al castillo, sishibukai y muelle del puerto."""
    m = Mesh("NIVELES")
    wh = L_MID - TER_Z + 3.0
    for sgn in (-1, 1):
        x0, x1 = 19.0, 236.0
        cx, L = sgn * (x0 + x1) / 2, x1 - x0
        m.box(L, 6.0, wh, (cx, 16.0, TER_Z - 2.0), "ladrillo")
        m.box(L + 2, 7.4, 1.4, (cx, 16.0, L_MID + 1.0), "marmol2")
        xx = x0 + 10.0
        while xx < x1 - 6.0:
            m.box(5, 5, wh, (sgn * xx, 12.0, TER_Z - 2.0), "blanco")
            m.box(6, 6, 1.0, (sgn * xx, 12.0, L_MID + 1.0), "oro")
            xx += 24.0
        for j in range(8):
            ax = sgn * (x0 + 22.0 + j * 24.0)
            m.box(6.0, .9, 7.0, (ax, 12.6, TER_Z + 1.0), "tinta")
            m.varc(ax, TER_Z + 8.0, .1, 3.0, .9, 0, pi, "tinta", y=12.6)
        for k in range(7):
            lamp(m, sgn * (x0 + 14.0 + k * 30.0), 18.0, L_MID + 2.4, h=5.5)

    # gran escalinata central hacia la explanada
    for k in range(10):
        top = TER_Z + 2.0 * (k + 1)
        yf = 20.0 - 2.4 * (10 - k)
        m.box(34.0, 20.0 - yf, top - SEA_Z, (0, (yf + 20.0) / 2, SEA_Z), "marmol")
    for sx in (-1, 1):
        m.beam((sx * 18.0, -4.0, TER_Z + 4.0), (sx * 18.0, 20.0, L_MID + 4.0), 1.6, "marmol2")
        for k in range(0, 10, 3):
            m.box(2.0, 2.0, 6.0 + 2.0 * k, (sx * 18.0, -4.0 + 2.4 * k, TER_Z - 2.0), "blanco")
        m.box(4.0, 4.0, 22.0, (sx * 18.0, -5.0, TER_Z), "blanco")
        m.box(4.8, 4.8, 1.2, (sx * 18.0, -5.0, TER_Z + 22.0), "oro")

    # barandillas y farolas de la rampa
    for sx in (-1, 1):
        m.beam((sx * 16.5, 62.0, L_MID + 3.0), (sx * 16.5, 110.0, TOP_Z + 3.0), 1.2, "marmol2")
        yy = 66.0
        while yy < 108.0:
            zz = gz(sx * 16.5, yy)
            m.box(1.2, 1.2, 3.2, (sx * 16.5, yy, zz), "marmol2")
            if int(yy) % 16 == 2:
                lamp(m, sx * 19.0, yy, gz(sx * 19.0, yy), h=5.5)
            yy += 6.0
    for sx in (-1, 1):
        m.box(1.6, 12.0, 1.0, (sx * 16.5, 112.0, TOP_Z), "oro")

    # sishibukai: 7 figuras sobre un estrado, mirando al mar
    m.box(100.0, 14.0, 1.2, (0, -6.0, TER_Z), "marmol2")
    m.box(102.0, 1.0, .6, (0, -13.2, TER_Z + 1.2), "oro")
    cols = ("marino", "rojo", "marino2", "teja_osc", "marino", "rojo", "marino2")
    for k in range(7):
        figure(m, -42.0 + k * 14.0, -6.0, TER_Z + 1.2, cols[k])

    # muelle semicircular a nivel del mar con escalinata hasta la terraza
    cx, cy, R = 0.0, HY, 62.0
    pts = [(cx + R * cos(pi + pi * k / 28), cy + R * sin(pi + pi * k / 28)) for k in range(29)]
    m.prism(pts, SEA_Z, 6.0 - SEA_Z, "marmol2")
    for k in range(20):
        a = pi + pi * (k + .5) / 20
        m.cyl(.9, .8, 1.8, (cx + (R - 1.5) * cos(a), cy + (R - 1.5) * sin(a), 6.0), "hierro", n=6)
        if k % 4 == 0:
            lamp(m, cx + (R - 5.0) * cos(a), cy + (R - 5.0) * sin(a), 6.0, h=5.0)
    for k in range(8):
        top = 6.0 + 2.0 * (k + 1)
        if k == 7:
            top = TER_Z + .15
        yf = -124.0 + 2.2 * k
        m.box(26.0, -100.0 - yf, top - SEA_Z, (0, (yf - 100.0) / 2, SEA_Z), "marmol")
        for sx in (-1, 1):
            m.box(2.2, -100.0 - yf, top + 2.4 - SEA_Z, (sx * 14.1, (yf - 100.0) / 2, SEA_Z), "blanco")
    for sx in (-1, 1):
        flag(m, sx * 30.0, HY - 20.0, 6.0, 16, 8, "marino")
    brazier(m, -40.0, HY - 30.0, 6.0)
    brazier(m, 40.0, HY - 30.0, 6.0)
    m.flush(coll)


def sec_drums(coll):
    m = Mesh("TORREONES")
    for (x, y, r, h, green) in DRUMS:
        drum(m, x, y, r, h, green)
    m.flush(coll)


# ------------------------------------------------------------------ FORTALEZA ESCALONADA
def sec_keep(coll):
    m = Mesh("FORTALEZA")
    z0, cy = TOP_Z, KY
    FYA = 134.0
    # explanada de acceso
    m.box(170, 26, 1.6, (0, 123.0, z0), "marmol")
    m.box(172, 1.2, 1.0, (0, 110.2, z0 + 1.6), "oro")

    # tres cuerpos troncopiramidales
    frustum(m, FYA, 232.0, 224.0, 124.0, 112.0, z0, 36.0, "blanco")
    frustum(m, 150.0, 224.0, 218.0, 98.0, 88.0, z0 + 36, 26.0, "marfil")
    frustum(m, 162.0, 216.0, 212.0, 70.0, 62.0, z0 + 62, 20.0, "blanco")
    ring_trim(m, 0, (FYA + 224.0) / 2, 112, 224.0 - FYA, z0 + 36, 1.6, .9, "oro")
    ring_trim(m, 0, (150.0 + 218.0) / 2, 88, 218.0 - 150.0, z0 + 62, 1.6, .9, "oro")
    ring_trim(m, 0, 187.0, 62, 50, z0 + 82, 1.6, 1.0, "oro")
    m.box(128, 2.2, 3.0, (0, FYA - 1.0, z0), "marmol2")                    # zocalo

    # kanji 海軍 y emblema de la Marina
    glyph(m, -35, FYA - 1.0, z0 + 19, 1.25, GLYPH_KAI)
    glyph(m, 35, FYA - 1.0, z0 + 19, 1.25, GLYPH_GUN)
    zc = z0 + 28.0
    m.tube((0, FYA - .3, zc), (0, FYA - 1.2, zc), 6.4, 6.4, "tinta", n=20)
    m.tube((0, FYA - 1.2, zc), (0, FYA - 1.7, zc), 4.6, 4.6, "blanco", n=20)
    for ex in (-1.8, 1.8):
        m.tube((ex, FYA - 1.7, zc + .4), (ex, FYA - 2.2, zc + .4), 1.0, 1.0, "tinta", n=8)
    m.beam((-5.5, FYA - 2.0, zc - 2.2), (5.5, FYA - 2.0, zc - 2.2), 1.0, "tinta")

    # puerta con arco dorado y escalones
    m.box(14, 2.2, 11, (0, FYA - .6, z0), "tinta")
    m.varc(0, z0 + 11, .1, 7.0, 2.0, 0, pi, "tinta", y=FYA - .7)
    m.varc(0, z0 + 11, 7.0, 8.8, 3.0, 0, pi, "oro", y=FYA - 1.0)
    for sx in (-1, 1):
        m.box(2.8, 3.0, 11, (sx * 8.4, FYA - 1.0, z0), "oro")
        lamp(m, sx * 15.0, FYA - 5.0, z0 + 1.6, h=6.5)
    m.box(30, 8, 1.6, (0, FYA - 5.0, z0), "marmol")
    m.box(22, 5, 3.0, (0, FYA - 3.5, z0), "marmol")

    # troneras de canon en la base y almenas
    for x in range(-56, 57, 8):
        if abs(x) < 12:
            continue
        m.tube((x, FYA - .1, z0 + 5.0), (x, FYA - .9, z0 + 5.0), 1.5, 1.5, "tinta", n=10)
        m.tube((x, FYA - .5, z0 + 5.0), (x, FYA - 4.0, z0 + 5.0), 1.1, .9, "hierro", n=8)
    for x in range(-52, 53, 6):
        m.box(3.0, 2.0, 2.2, (x, FYA + .6, z0 + 36 + .9), "marmol2")

    # ventanas arqueadas en los cuerpos B y C
    for fy_, wt, zb, hh_, rows in ((150.0, 88.0, z0 + 36, 26.0, (5.0, 15.0)), (162.0, 62.0, z0 + 62, 20.0, (4.5, 12.0))):
        x = -wt / 2 + 7.0
        while x < wt / 2 - 6.0:
            for zr in rows:
                m.box(3.4, .9, 4.2, (x, fy_ - .3, zb + zr), "tinta")
                m.varc(x, zb + zr + 4.2, .1, 1.7, .9, 0, pi, "tinta", y=fy_ - .3)
                m.box(2.0, 1.0, 3.4, (x, fy_ - .45, zb + zr + .4), "ventana")
            x += 9.0

    # barandillas rojas de las repisas
    railing(m, -55, FYA + 1.0, 55, FYA + 1.0, z0 + 37)
    for sx in (-1, 1):
        railing(m, sx * 55, FYA + 1.0, sx * 45, 150.0, z0 + 37)
    railing(m, -42, 151.0, 42, 151.0, z0 + 63)
    for sx in (-1, 1):
        railing(m, sx * 42, 151.0, sx * 30, 162.0, z0 + 63)

    # torreones con tejado azul
    for sx in (-1, 1):
        turret(m, sx * 58, 138.0, z0, 7.0, 40.0)
        turret(m, sx * 44, 153.0, z0 + 36, 5.5, 30.0)
        turret(m, sx * 32, 165.0, z0 + 62, 4.6, 22.0)
        drum(m, sx * 66, 200.0, 9.0, 30.0, z=z0)
        flag_marine(m, sx * 24, 165.0, z0 + 82, 14.0, 9.0)

    # pagoda de 5 pisos con aleros curvos
    stories = [(46, 34, 9.0), (38, 28, 8.0), (30, 22, 7.5), (23, 17, 7.0), (16, 12, 6.0)]
    zz = z0 + 82.0
    for i, (w, d, hh) in enumerate(stories):
        m.box(w - 1.6, d - 1.6, hh, (0, cy, zz), "blanco")
        for sx in (-1, 1):
            for sy in (-1, 1):
                m.box(1.3, 1.3, hh, (sx * (w / 2 - .8), cy + sy * (d / 2 - .8), zz), "rojo")
        m.box(w + .8, d + .8, 1.0, (0, cy, zz), "rojo")
        n = max(2, int(w // 7))
        for j in range(n):
            xx = -w / 2 + (j + .5) * w / n
            for sy in (-1, 1):
                m.box(2.2, .6, 3.4, (xx, cy + sy * (d / 2 - .7), zz + hh * .35), "ventana")
        if i + 1 < len(stories):
            tw, td = stories[i + 1][0] + 1.0, stories[i + 1][1] + 1.0
        else:
            tw, td = 4.0, 4.0
        rh = hh * .9
        pagoda_roof(m, 0, cy, w, d, zz + hh, rh, tw, td, "marino2", over=4.6)
        zz += hh + rh
    m.box(1.6, 1.6, 1.4, (0, cy, zz), "oro")
    m.cyl(.9, 0, 12, (0, cy, zz + 1.4), "oro", n=6)
    m.flush(coll)


# 海軍 simplificado a trazos de color (x, y en unidades locales)
KAI_STROKES = [((-12, 10), (-9, 7)), ((-12, 3), (-9, 0)), ((-4, 12), (11, 12)), ((-5, 9), (10, 9)),
               ((-4, 6), (-4, -8)), ((9, 6), (9, -8)), ((-4, 6), (9, 6)), ((-4, -8), (9, -8))]


# ------------------------------------------------------------------ MONTANAS
def mountain(coll, px, py, Rb, H, seed):
    """Macizo de roca gris-lavanda: acantilados, repisas, estratos horizontales y cima plana."""
    rnd = random.Random(seed)
    subs = [(0.0, 0.0, Rb * .62, H)]
    for _ in range(6):
        ang = rnd.uniform(0, TAU)
        d = rnd.uniform(Rb * .22, Rb * .55)
        subs.append((d * cos(ang), d * sin(ang), Rb * rnd.uniform(.28, .46), H * rnd.uniform(.42, .78)))
    waves = [(rnd.uniform(0, TAU), rnd.uniform(0, TAU), rnd.uniform(.8, 1.7), rnd.uniform(.5, 1.0))
             for _ in range(8)]
    G = 70
    cap = H * .96

    def hgt(u, v):
        best = 0.0
        for su, sv, sr, sh in subs:
            d = hypot(u - su, v - sv) / sr
            if d < 1.0:
                best = max(best, sh * (1 - d ** 2.3) ** .75 + .18 * sh * (1 - d) ** 3)
        if best <= 0.0:
            return 0.0
        n = 0.0
        for p1, p2, fr, am in waves:
            n += am * sin(fr * 4.0 * pi * u / Rb + p1) * cos(fr * 4.0 * pi * v / Rb + p2)
        n /= len(waves)
        best *= (1 + .26 * n)
        best = .55 * best + .45 * terr(best, H * .08)          # repisas
        return min(best, cap)

    us = [-Rb + 2 * Rb * i / G for i in range(G + 1)]
    Hg = [[hgt(u, v) for u in us] for v in us]
    nx = G + 1
    verts = []
    for j, v in enumerate(us):
        for i, u in enumerate(us):
            x, y = px + u, py + v
            verts.append((x + CENTER[0], y + CENTER[1], gz(x, y) - 8.0 + Hg[j][i]))
    cell = 2 * Rb / G
    faces = {"cesped2": [], "roca_clara": [], "roca_gris": [], "roca_lav": [], "roca2": []}
    strata = ("roca_gris", "roca_lav", "roca2")
    for j in range(G):
        for i in range(G):
            a = j * nx + i
            quad = (a, a + 1, a + nx + 1, a + nx)
            hs = (Hg[j][i], Hg[j][i + 1], Hg[j + 1][i + 1], Hg[j + 1][i])
            if max(hs) <= 0.0:
                continue
            avg = sum(hs) / 4
            slope = (max(hs) - min(hs)) / cell
            if avg < .09 * H and slope < 2.2:
                key = "cesped2"
            elif avg > .80 * H and slope < 3.5:
                key = "roca_clara"
            elif slope > 4.5:
                key = "roca2"
            else:
                key = strata[int(avg / (H * .075)) % 3]
            faces[key].append(quad)
    for key, fl in faces.items():
        if not fl:
            continue
        name = f"MF71_MONTE_{seed}_{key}"
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(verts, [], fl)
        mesh.update()
        for poly in mesh.polygons:
            poly.use_smooth = True
        mesh.materials.append(material(key))
        coll.objects.link(bpy.data.objects.new(name, mesh))
    c = G // 2
    return (px, py, gz(px, py) - 8.0 + Hg[c][c])


def sec_peaks(coll):
    m = Mesh("PICOS")
    for k, (x, y, R, H) in enumerate(PEAKS):
        tx, ty, tz = mountain(coll, x, y, R * 1.75, H * .85, SEED + 100 + k)
        atalaya(m, tx, ty, tz)
    m.flush(coll)


# ------------------------------------------------------------------ VEGETACION Y ESCENARIO
def sec_green(coll):
    m = Mesh("VEGETACION")
    rng = random.Random(SEED + 12)
    for _ in range(16):
        x, y = rng.uniform(-205, 205), rng.uniform(24, 108)
        if abs(x) < 40 or land_sd(x, y) < 14:
            continue
        if any(hypot(x - dx, y - dy) < dr + 3 for dx, dy, dr, _, _ in DRUMS):
            continue
        if any(hypot(x - qx, y - qy) < qr + 4 for qx, qy, qr, _ in PEAKS):
            continue
        m.dome(rng.uniform(2.2, 3.4), (x, y, gz(x, y)), "arbusto", n=8, rings=3)
    m.flush(coll)


def sec_scatter(coll):
    m = Mesh("ESCENARIO")
    rng = random.Random(SEED + 77)
    placed, tries = 0, 0
    while placed < 340 and tries < 12000:
        tries += 1
        x, y = rng.uniform(-228, 228), rng.uniform(26, 292)
        if abs(x) < 40 and y < 136:
            continue
        if abs(x) < 80 and 108 < y < 238:
            continue
        if land_sd(x, y) < 12:
            continue
        if any(hypot(x - dx, y - dy) < dr + 6 for dx, dy, dr, _, _ in DRUMS):
            continue
        if any(hypot(x - qx, y - qy) < qr * 1.7 for qx, qy, qr, _ in PEAKS):
            continue
        z = gz(x, y)
        if abs(gz(x + 3, y) - z) > 3.5 or abs(gz(x, y + 3) - z) > 3.5:
            continue
        if rng.random() < .12:
            m.dome(rng.uniform(1.4, 3.2), (x, y, z), "roca_gris", n=8, rings=3)
        else:
            tree(m, x, y, z, rng)
        placed += 1
    m.flush(coll)


def sec_hill_details(coll):
    m = Mesh("COLINAS")
    for sx in (-1, 1):
        for px, py in ((70, 52), (104, 100), (50, 112)):
            x = sx * px
            if land_sd(x, py) < 14:
                continue
            z = gz(x, py)
            m.cyl(8.0, 8.0, 5.0, (x, py, z - 4.0), "piedra2", n=12)
            pavilion(m, x, py, z)
    m.flush(coll)


def sec_clouds(coll):
    m = Mesh("NUBES")
    rng = random.Random(SEED + 5)
    for c in range(26):
        a = rng.uniform(0, TAU)
        d = rng.uniform(380, 720)
        cx, cy, cz = d * cos(a), 80 + d * sin(a), rng.uniform(150, 340)
        for k in range(rng.randint(5, 8)):
            rx = rng.uniform(13, 26)
            blob(m, cx + rng.uniform(-45, 45), cy + rng.uniform(-18, 18), cz + rng.uniform(-3, 8),
                 rx, rx * rng.uniform(.7, 1.0), rx * rng.uniform(.45, .7), "nube", n=10, rings=4)
    m.flush(coll)


def markers(coll):
    def empty(name, x, y, z, r):
        o = bpy.data.objects.new(name, None)
        o.empty_display_type = "SPHERE"
        o.empty_display_size = r
        o.location = (x + CENTER[0], y + CENTER[1], z)
        coll.objects.link(o)

    for e in (("SPAWN_Barco", 0, HY - 210, 1.0, 5), ("Entrada_Marineford_Puerto", 0, HY - 32, 5.0, 6),
              ("NPC_Misiones", 24, -56, TER_Z + 1, 3), ("Jefe_Marineford", 0, 128, TOP_Z + 2, 18),
              ("Jefe_Marineford_Pagoda", 0, KY, TOP_Z + 110, 12),
              ("MOB_Zona_Terraza_O", -120, -56, TER_Z + 1, 26), ("MOB_Zona_Terraza_E", 120, -56, TER_Z + 1, 26),
              ("MOB_Zona_Colina_O", -140, 70, L_MID + 6, 24), ("MOB_Zona_Colina_E", 140, 70, L_MID + 6, 24),
              ("MOB_Zona_Meseta", 0, 130, TOP_Z + 1, 26)):
        empty(*e)


# ------------------------------------------------------------------ ESCENA
def clear_old():
    for c in list(bpy.data.collections):
        if c.name.startswith("Isla_Marine_Ford"):
            for o in list(c.objects):
                bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.collections.remove(c)


def setup_scene():
    try:
        sc = bpy.context.scene
        if sc.world is None:
            sc.world = bpy.data.worlds.new("MF71_Cielo")
        sc.world.use_nodes = True
        nt = sc.world.node_tree
        bg = nt.nodes.get("Background")
        if bg is not None:
            bg.inputs["Color"].default_value = (.30, .55, .90, 1.0)
            try:
                sky = nt.nodes.new("ShaderNodeTexSky")
                for st in ("MULTIPLE_SCATTERING", "NISHITA", "SINGLE_SCATTERING"):
                    try:
                        sky.sky_type = st
                        break
                    except Exception:
                        pass
                sky.sun_elevation = math.radians(38)
                sky.sun_rotation = math.radians(210)
                nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
            except Exception:
                pass
        if bpy.data.objects.get("MF71_Sol") is None:
            ld = bpy.data.lights.new("MF71_Sol", "SUN")
            ld.energy = 3.5
            lo = bpy.data.objects.new("MF71_Sol", ld)
            lo.rotation_euler = (math.radians(50), 0, math.radians(-30))
            sc.collection.objects.link(lo)
    except Exception:
        pass


def main():
    clear_old()
    coll = bpy.data.collections.new("Isla_Marine_Ford_v71")
    bpy.context.scene.collection.children.link(coll)
    sec_terrain(coll)
    sec_sea(coll)
    sec_seawall(coll)
    sec_terrace(coll)
    sec_ring_gate(coll)
    sec_drums(coll)
    sec_levels(coll)
    sec_hill_details(coll)
    sec_keep(coll)
    sec_peaks(coll)
    sec_scatter(coll)
    sec_clouds(coll)
    markers(coll)
    setup_scene()
    print(f"[Marine Ford {VERSION}] listo: {len(coll.objects)} objetos")


if __name__ == "__main__":
    main()

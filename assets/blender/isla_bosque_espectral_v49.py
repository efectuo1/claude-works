# -*- coding: utf-8 -*-
"""
isla_bosque_espectral_v48.py - Blender 5.x (1 unidad = 1 stud)

UNA SOLA ISLA, autocontenida. Concepto nuevo: la isla ES un barco fantasma gigante
(silueta alargada, popa con puerta y muelle mirando al hub, proa en punta).
Sin arboles. Colores claros para que se vea bien sobre el gris de Blender.

Uso: Run Script. Cambia CENTRO para moverla; si CENTRO != HUB, el muelle mira al hub.
Marcadores (Empties): BOSS_Arena, MOB_Zona*, SECRET_Cripta, SPAWN_Barco, NPC_Misiones.
"""
import math
import random
from contextlib import contextmanager

import bpy

try:
    import bmesh
except ImportError:  # fuera de Blender
    bmesh = None

# --------------------------------------------------------------------------
# CONFIGURACION
# --------------------------------------------------------------------------
RADIO = 70.0
PI = math.pi


# --------------------------------------------------------------------------
# NUCLEO: constructor de mallas low-poly (flat shading, sin operadores bpy.ops)
# --------------------------------------------------------------------------
def _lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _hex(h):
    h = h.lstrip("#")
    return tuple(_lin(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4))


def ang_diff(a, b):
    return abs((a - b + PI) % (2 * PI) - PI)


class Constructor:
    def __init__(self, nombre, centro, yaw, paleta, seed):
        self.nombre = nombre
        self.pal = paleta
        self.rng = random.Random(seed)
        self.n = 0
        self.cache = {}
        viejo = bpy.data.collections.get(nombre)
        if viejo:
            for o in list(viejo.objects):
                bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.collections.remove(viejo)
        self.coll = bpy.data.collections.new(nombre)
        bpy.context.scene.collection.children.link(self.coll)
        self.S = 1.0
        self.stack = [(centro[0], centro[1], 0.0, yaw)]

    # ---- materiales ----
    def mat(self, clave):
        if clave in self.cache:
            return self.cache[clave]
        hexa, emit, alpha = self.pal[clave]
        r, g, b = _hex(hexa)
        m = bpy.data.materials.new(f"{self.nombre}_{clave}")
        m.diffuse_color = (r, g, b, alpha)
        try:
            m.use_nodes = True
            bsdf = m.node_tree.nodes.get("Principled BSDF")
            if bsdf:
                bsdf.inputs["Base Color"].default_value = (r, g, b, 1)
                bsdf.inputs["Roughness"].default_value = 0.9
                if emit:
                    bsdf.inputs["Emission Color"].default_value = (r, g, b, 1)
                    bsdf.inputs["Emission Strength"].default_value = emit
                if alpha < 1:
                    bsdf.inputs["Alpha"].default_value = alpha
        except Exception:
            pass
        self.cache[clave] = m
        return m

    # ---- transformaciones ----
    @contextmanager
    def en(self, x=0.0, y=0.0, z=0.0, rz=0.0):
        self.stack.append((x, y, z, rz))
        try:
            yield
        finally:
            self.stack.pop()

    def _mundo(self, p):
        x, y, z = p
        for fx, fy, fz, frz in reversed(self.stack[1:]):
            c, s = math.cos(frz), math.sin(frz)
            x, y = x * c - y * s, x * s + y * c
            x += fx
            y += fy
            z += fz
        k = self.S  # escala global de la isla (el centro no se escala)
        x, y, z = x * k, y * k, z * k
        fx, fy, fz, frz = self.stack[0]
        c, s = math.cos(frz), math.sin(frz)
        return (x * c - y * s + fx, x * s + y * c + fy, z + fz)

    def _xf(self, verts, loc, rz, rx, ry):
        cx, sx = math.cos(rx), math.sin(rx)
        cy, sy = math.cos(ry), math.sin(ry)
        cz, sz = math.cos(rz), math.sin(rz)
        out = []
        for x, y, z in verts:
            y, z = y * cx - z * sx, y * sx + z * cx
            x, z = x * cy + z * sy, -x * sy + z * cy
            x, y = x * cz - y * sz, x * sz + y * cz
            out.append(self._mundo((x + loc[0], y + loc[1], z + loc[2])))
        return out

    def _add(self, tipo, verts, caras, mat):
        self.n += 1
        nombre = f"{self.nombre}_{tipo}_{self.n:04d}"
        me = bpy.data.meshes.new(nombre)
        me.from_pydata(verts, [], caras)
        me.update()
        if bmesh:
            bm = bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(me)
            bm.free()
        ob = bpy.data.objects.new(nombre, me)
        ob.data.materials.append(self.mat(mat))
        self.coll.objects.link(ob)
        return ob

    # ---- primitivas ----
    def box(self, sx, sy, sz, loc, mat, rz=0.0, rx=0.0, ry=0.0, c=False):
        z0 = -sz / 2 if c else 0.0
        v = []
        for z in (z0, z0 + sz):
            for x, y in ((-sx / 2, -sy / 2), (sx / 2, -sy / 2), (sx / 2, sy / 2), (-sx / 2, sy / 2)):
                v.append((x, y, z))
        f = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        return self._add("box", self._xf(v, loc, rz, rx, ry), f, mat)

    def cyl(self, rb, rt, h, loc, mat, n=12, rz=0.0, rx=0.0, ry=0.0):
        v = [(rb * math.cos(2 * PI * i / n), rb * math.sin(2 * PI * i / n), 0.0) for i in range(n)]
        f = [tuple(range(n))]
        if rt > 0:
            v += [(rt * math.cos(2 * PI * i / n), rt * math.sin(2 * PI * i / n), h) for i in range(n)]
            f.append(tuple(range(n, 2 * n)))
            f += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        else:
            v.append((0.0, 0.0, h))
            f += [(i, (i + 1) % n, n) for i in range(n)]
        return self._add("cil", self._xf(v, loc, rz, rx, ry), f, mat)

    def gable(self, w, d, h, loc, mat, rz=0.0):
        v = [(-w / 2, -d / 2, 0), (w / 2, -d / 2, 0), (w / 2, d / 2, 0), (-w / 2, d / 2, 0),
             (0, -d / 2, h), (0, d / 2, h)]
        f = [(0, 1, 2, 3), (0, 3, 5, 4), (1, 2, 5, 4), (0, 1, 4), (3, 2, 5)]
        return self._add("tejado", self._xf(v, loc, rz, 0, 0), f, mat)

    def casco(self, L, w, h, loc, mat, rz=0.0, rx=0.0):
        """Casco de barco: cubierta z=0, quilla z=-h, proa hacia +y."""
        top = [(-w / 2, -L / 2), (w / 2, -L / 2), (w / 2, L * 0.15), (0, L / 2), (-w / 2, L * 0.15)]
        bot = [(-w * .28, -L * .45), (w * .28, -L * .45), (w * .28, L * .1), (0, L * .42), (-w * .28, L * .1)]
        v = [(x, y, 0.0) for x, y in top] + [(x, y, -h) for x, y in bot]
        f = [(0, 1, 2, 3, 4), (5, 6, 7, 8, 9)]
        f += [(i, (i + 1) % 5, 5 + (i + 1) % 5, 5 + i) for i in range(5)]
        return self._add("casco", self._xf(v, loc, rz, rx, 0), f, mat)

    def forma(self, n, ruido):
        return [1.0 + ruido * (self.rng.random() * 2 - 1) for _ in range(n)]

    def blob(self, r, z0, h, mat, n=64, forma=None):
        forma = forma or [1.0] * n
        v = []
        for z in (z0, z0 + h):
            v += [(r * forma[i] * math.cos(2 * PI * i / n), r * forma[i] * math.sin(2 * PI * i / n), z)
                  for i in range(n)]
        f = [tuple(range(n)), tuple(range(n, 2 * n))]
        f += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        return self._add("suelo", v, f, mat)

    def anillo(self, r0, r1, z0, h, mat, n=64):
        v = []
        for r, z in ((r1, z0), (r1, z0 + h), (r0, z0), (r0, z0 + h)):
            v += [(r * math.cos(2 * PI * i / n), r * math.sin(2 * PI * i / n), z) for i in range(n)]
        f = []
        for i in range(n):
            j = (i + 1) % n
            f += [(n + i, n + j, 3 * n + j, 3 * n + i), (i, j, 2 * n + j, 2 * n + i),
                  (i, j, n + j, n + i), (2 * n + i, 2 * n + j, 3 * n + j, 3 * n + i)]
        return self._add("anillo", v, f, mat)

    def tag(self, nombre, loc, radio):
        o = bpy.data.objects.new(nombre, None)
        o.empty_display_type = "SPHERE"
        o.empty_display_size = radio * self.S
        o.location = self._mundo(loc)
        o["radio"] = radio * self.S
        self.coll.objects.link(o)
        return o

    # ---- piezas reutilizables ----
    def farol(self, x, y, z, luz, poste="hierro"):
        self.cyl(.3, .25, 5.0, (x, y, z), poste, n=6)
        self.box(1.1, 1.1, 1.4, (x, y, z + 5.0), luz)
        self.cyl(.9, 0, .9, (x, y, z + 6.4), poste, n=4, rz=PI / 4)

    def barco(self, L, w, h, loc, casco, vela, rz=0.0, rx=0.0, mastiles=2, rota=False):
        self.casco(L, w, h, loc, casco, rz=rz, rx=rx)
        with self.en(loc[0], loc[1], loc[2], rz):
            for k in range(mastiles):
                y = (k - (mastiles - 1) / 2) * L * 0.32
                alto = 20 if not rota else 9 + 5 * k
                self.cyl(.5, .35, alto, (0, y, 0), "madera", n=6)
                if not rota:
                    self.box(w * .95, .3, alto * .55, (0, y + .5, alto * .28), vela)
                    self.box(w * 1.1, .4, .4, (0, y + .5, alto * .83), "madera")
                else:
                    self.box(w * .7, .2, 7, (0, y + .5, 2.5), vela, rx=.12)



ESCALA = 2.5   # 1.0 = tamano pequeno anterior; 2.5 = isla real (~365 studs de largo)
CENTRO = (-450.0, 260.0)   # lejos del hub (si pones el hub aqui se mezcla con el)
HUB = (0.0, 0.0)
L_POPA, L_PROA, ANCHO = -71.0, 75.0, 90.0


def semiancho(y):
    t = y / 75.0
    if t >= 0:
        return ANCHO / 2 * max(0.0, 1 - t ** 2) ** .6
    return ANCHO / 2 * max(0.0, 1 - (-t) ** 8) ** .35


def poligono(self, pts, z0, h, mat):
    n = len(pts)
    v = [(x, y, z) for z in (z0, z0 + h) for x, y in pts]
    f = [tuple(range(n)), tuple(range(n, 2 * n))]
    f += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return self._add("casco", self._xf(v, (0, 0, 0), 0, 0, 0), f, mat)


Constructor.poligono = poligono

PAL = {
    "cubierta": ("#6a5f86", 0, 1), "casco": ("#3b3150", 0, 1), "casco_b": ("#2c2440", 0, 1),
    "piedra": ("#9a90b8", 0, 1), "adoquin": ("#7d7399", 0, 1), "mansion": ("#5a4b7a", 0, 1),
    "tejado": ("#2b2146", 0, 1), "madera": ("#4a3a32", 0, 1), "hierro": ("#1d1a26", 0, 1),
    "hueso": ("#e4ddf0", 0, 1), "vela_rota": ("#b9b3cc", 0, .85),
    "vent_p": ("#c58bff", 4, 1), "vent_v": ("#7dffb0", 4, 1), "farol": ("#8dffc0", 5, 1),
    "runa": ("#b86bff", 6, 1), "cubierta2": ("#7a6e9a", 0, 1), "cubierta3": ("#8b7fae", 0, 1),
    "cristal": ("#c07bff", 3, 1), "luna": ("#e8f2ff", 3, 1), "poza": ("#6dffa0", 2.5, 1), "niebla": ("#e1d8ff", 0, .25),
}


Z1, Z2 = 4.0, 8.0   # alturas de las dos terrazas


def terraza(b, y0, k, z0, h, mat):
    ys = [y0 + (L_PROA - y0) * (1 - math.cos(PI * i / 30)) / 2 for i in range(31)]
    der = [(semiancho(y) * k, y) for y in ys]
    b.poligono(der + [(-x, y) for x, y in reversed(der)], z0, h, mat)


def escalera(b, x, y_borde, ancho, n, dz, dy, z):
    for k in range(n):
        b.box(ancho, dy, dz * (n - k), (x, y_borde - dy * (k + .5), z), "piedra")


def calavera(b, x, y, z, s, rz=0.0):
    """Calavera gigante de hueso que mira hacia +y local (rz=PI para mirar a -y)."""
    with b.en(x, y, z, rz):
        b.box(16 * s, 12 * s, 10 * s, (0, 0, 6 * s), "hueso")
        b.box(11 * s, 10 * s, 5 * s, (0, 1.2 * s, 1.5 * s), "hueso")
        for sx in (-1, 1):
            b.box(3.4 * s, .7 * s, 3.4 * s, (sx * 3.6 * s, 6.0 * s, 7.5 * s), "runa")
            b.cyl(1.6 * s, 0, 9 * s, (sx * 7 * s, 0, 10.5 * s), "hueso", n=5, ry=sx * 1.0)
        b.box(1.4 * s, .7 * s, 2.2 * s, (0, 6.0 * s, 4.2 * s), "hierro")
        for i in range(-2, 3):
            b.box(1.5 * s, .9 * s, 1.8 * s, (i * 2.2 * s, 6.3 * s, .6 * s), "hueso")


def isla_bosque_espectral():
    if CENTRO == HUB:
        yaw = 0.0
    else:
        yaw = math.atan2(HUB[1] - CENTRO[1], HUB[0] - CENTRO[0]) + PI / 2
    b = Constructor("Bosque_Espectral", CENTRO, yaw, PAL, seed=48)
    b.S = ESCALA
    rng = b.rng
    G = 1.5

    # --- casco-isla en tres alturas: cubierta, terraza 1, colina de la mansion ---
    ys = [L_POPA + (L_PROA - L_POPA) * (1 - math.cos(PI * i / 40)) / 2 for i in range(41)]
    der = [(semiancho(y), y) for y in ys]
    contorno = der + [(-x, y) for x, y in reversed(der)]
    esc = lambda k: [(x * k, y * k) for x, y in contorno]
    b.poligono(esc(.80), -11, 8, "casco")
    b.poligono(contorno, -3, 3, "casco_b")
    b.poligono(esc(.985), 0, G, "cubierta")
    terraza(b, -20, .90, 1.0, Z1 - 1.0, "cubierta2")
    terraza(b, 14, .75, Z1 - .5, Z2 - Z1 + .5, "cubierta3")
    escalera(b, 0, -20, 16, 4, (Z1 - G) / 4, 1.6, G)
    escalera(b, 0, 14, 14, 5, (Z2 - Z1) / 5, 1.6, Z1)

    # --- bajo el casco: portillas brillantes y pinchos ---
    for y in range(-64, 70, 6):
        hw = semiancho(y)
        dh = (semiancho(y + 1) - semiancho(y - 1)) / 2
        for s in (-1, 1):
            b.box(.3, 2, 1.1, (s * (hw + .1), y, -1.8), "vent_v", rz=-s * math.atan(dh))
    for _ in range(14):
        y = rng.uniform(-60, 60)
        s = rng.choice((-1, 1))
        b.cyl(2.8, 0, rng.uniform(9, 16), (s * semiancho(y) * .78, y, -6), "casco", n=5, rx=PI)

    # --- costillas gigantes con garras en los costados ---
    for y in range(-62, 70, 9):
        x = semiancho(y) - 1.8
        for s in (-1, 1):
            b.box(1.6, 1.6, 10, (s * x, y, G), "hueso", ry=-s * .2)
            b.box(1.2, 1.2, 8, (s * (x - 1.99), y, G + 9.8), "hueso", ry=-s * .75)
            b.box(1.0, 9, 1.0, (s * (x - .3), y + 4.5, G + 1.2), "hueso")

    # --- popa: puerta de huesos con calavera, torres y muelle ---
    for sx in (-1, 1):
        b.box(4, 4, 16, (sx * 9, -66, G), "piedra")
        for z in (4, 9, 14):
            b.box(4.7, 4.7, .6, (sx * 9, -66, G + z), "hueso")
        b.cyl(4, 3.6, 12, (sx * 18, -66, G), "mansion", n=10)
        b.cyl(5, 0, 8, (sx * 18, -66, G + 12), "tejado", n=10)
    b.box(22, 4, 3.5, (0, -66, G + 16), "piedra")
    calavera(b, 0, -66, G + 19.5, .9, PI)
    b.box(10, 26, .6, (0, -84, G - .6), "madera")
    for k in range(6):
        for sx in (-1, 1):
            b.cyl(.5, .5, 4, (sx * 4.6, -72 - k * 4.5, G - 3.5), "madera", n=6)
    for sx in (-1, 1):
        b.casco(7, 2.6, 1, (sx * 12, -90, .6), "casco", rz=sx * .15)
    b.tag("SPAWN_Barco", (0, -98, G), 4)

    # --- caminos, arcos de costillas y faroles ---
    b.box(6, 48, .2, (0, -46, G), "adoquin")
    b.box(6, 32, .2, (0, -4, Z1), "adoquin")
    b.box(6, 14, .2, (0, 8, Z2), "adoquin")
    for y, z in ((-62, G), (-57, G), (-16, Z1), (-8, Z1), (0, Z1), (8, Z1)):
        for s in (-1, 1):
            b.box(1.3, 1.3, 9, (s * 8, y, z), "hueso")
        b.box(17, 1.3, 1.3, (0, y, z + 9), "hueso")
        for x in (-6, -3, 0, 3, 6):
            b.cyl(.6, 0, 2, (x, y, z + 10.3), "hueso", n=4)
    for k in range(5):
        y = -62 + k * 9
        if -52 < y < -24:
            continue
        b.farol(-4.6, y, G, "farol")
        b.farol(4.6, y, G, "farol")
    for y in (-12, -4, 4, 12):
        b.farol(-4.6, y, Z1, "farol")
        b.farol(4.6, y, Z1, "farol")

    # --- arena del jefe ---
    ay = -38
    b.blob(13, G, .25, "piedra", 32)
    b.anillo(11, 12.2, G + .25, .15, "runa", 32)
    b.anillo(5, 5.6, G + .25, .15, "runa", 32)
    for k in range(8):
        a = 2 * PI * k / 8
        px, py = 14.5 * math.cos(a), ay + 14.5 * math.sin(a)
        b.cyl(1.1, 1.0, 7, (px, py, G), "piedra", n=8)
        b.cyl(.9, .9, .9, (px, py, G + 7), "runa", n=8)
        b.cyl(.8, 0, 3, (px, py, G + 7.9), "cristal", n=5)
    b.tag("BOSS_Arena", (0, ay, G), 13)
    b.tag("NPC_Misiones", (7, -58, G), 2)

    # --- mastiles rotos con velas desgarradas ---
    for mx, my, alto, z in ((-12, -58, 26, G), (12, -58, 22, G), (-9, 44, 30, Z2), (9, 52, 24, Z2)):
        b.cyl(1.1, .7, alto, (mx, my, z), "madera", n=8)
        b.box(10, .5, .5, (mx, my, z + alto * .8), "madera")
        b.box(9, .3, alto * .45, (mx, my + .8, z + alto * .3), "vela_rota", rx=.1)

    # --- mansion sobre la colina ---
    with b.en(0, 26, Z2):
        b.box(30, 22, 14, (0, 0, 0), "mansion")
        b.gable(25, 33, 9, (0, 0, 14), "tejado", rz=PI / 2)
        for x in range(-10, 11, 5):
            b.cyl(.5, 0, 2.6, (x, 0, 22.6), "hierro", n=4)
        for sx in (-1, 1):
            b.box(14, 16, 10, (sx * 22, 0, 0), "mansion")
            b.gable(16, 18, 6, (sx * 22, 0, 10), "tejado")
            for sy in (-1, 1):
                tx, ty = sx * 15, sy * 11
                b.cyl(3.6, 3.4, 28, (tx, ty, 0), "mansion", n=10)
                b.cyl(4.8, 0, 11, (tx, ty, 28), "tejado", n=10)
                b.cyl(.3, .3, 3.5, (tx, ty, 38), "hierro", n=5)
                for z in (8, 15, 22):
                    b.box(.7, .4, 2, (tx, ty - 3.45 * 1.0, z), "vent_p" if z % 2 else "vent_v")
            for k in range(2):
                b.box(1.6, .4, 2.8, (sx * 22 + (k * 2 - 1) * 3, -8.2, 4), "vent_p" if k else "vent_v")
        b.box(8, 8, 16, (0, -3, 14), "mansion")
        b.cyl(7, 0, 15, (0, -3, 30), "tejado", n=4, rz=PI / 4)
        b.cyl(.4, .3, 6, (0, -3, 45), "hierro", n=5)
        b.cyl(2.8, 2.8, .5, (0, -7, 24), "runa", n=16, rx=PI / 2)
        for ix, x in enumerate(range(-12, 13, 6)):
            for iz, z in enumerate((4, 9)):
                if iz == 0 and x == 0:
                    continue
                b.box(1.6, .4, 2.8, (x, -11.2, z), "vent_p" if (ix + iz) % 2 else "vent_v")
        b.box(4, .5, 6, (0, -11.2, 0), "vent_p")
        for i in range(3):
            b.box(10, 2, 1.5 - .5 * i, (0, -12 - 2 * i, 0), "piedra")
    b.tag("MOB_Zona3_Colina", (0, 40, Z2), 14)

    # --- cementerios laterales en la terraza 1 ---
    for side in (-1, 1):
        xa, xb = sorted((side * 20, side * 40))
        y0, y1 = -16, 8
        for x in range(xa, xb + 1, 4):
            for y in (y0, y1):
                b.box(.4, .4, 3, (x, y, Z1), "hierro")
        for y in range(y0, y1 + 1, 4):
            for x in (xa, xb):
                if x == side * 20 and -4 < y < 4:
                    continue
                b.box(.4, .4, 3, (x, y, Z1), "hierro")
        for rr in range(4):
            for cc in range(3):
                x = side * (24 + cc * 6) + rng.uniform(-.6, .6)
                y = -12 + rr * 5.5 + rng.uniform(-.8, .8)
                yl = rng.uniform(-.25, .25)
                if rng.random() < .25:
                    b.box(.5, .5, 3, (x, y, Z1), "piedra", rz=yl)
                    b.box(2, .5, .5, (x, y, Z1 + 1.8), "piedra", rz=yl)
                else:
                    b.box(1.6, .5, 2.2, (x, y, Z1), "piedra", rz=yl)
                    b.gable(1.6, .5, .7, (x, y, Z1 + 2.2), "piedra", rz=yl)
                    if rng.random() < .3:
                        b.box(.9, .15, .15, (x, y - .3, Z1 + 1.4), "runa", rz=yl)
        for k in range(3):
            cx, cy = side * rng.uniform(33, 38), rng.uniform(-10, 4)
            for j in range(3):
                b.cyl(1.0, 0, rng.uniform(4, 8), (cx + rng.uniform(-1.3, 1.3), cy + rng.uniform(-1.3, 1.3), Z1),
                      "cristal", n=5, ry=rng.uniform(-.3, .3))
        b.tag("MOB_Zona%d_Cementerio" % (1 if side < 0 else 2), (side * 30, -4, Z1), 12)

    # --- proa: ruinas, calavera colosal con la cripta secreta en la boca ---
    for y in range(32, 62, 6):
        for s in (-1, 1):
            x = s * (semiancho(y) * .75 - 3.5)
            if rng.random() < .35:
                b.cyl(1.4, 1.2, rng.uniform(2, 3.5), (x, y, Z2), "piedra", n=8)
                for _ in range(3):
                    b.box(rng.uniform(.8, 1.8), rng.uniform(.8, 1.8), rng.uniform(.6, 1.4),
                          (x + rng.uniform(-2.5, 2.5), y + rng.uniform(-2.5, 2.5), Z2), "piedra", rz=rng.uniform(0, PI))
            else:
                b.cyl(1.4, 1.2, 9, (x, y, Z2), "piedra", n=8)
                b.box(3.6, 3.6, .8, (x, y, Z2 + 9), "piedra")
    calavera(b, 0, 64, Z2, 1.1)
    b.box(4, .5, 6, (0, 70.8, Z2), "runa")
    b.anillo(2.5, 3.2, Z2, .15, "runa", 24)
    b.tag("SECRET_Cripta", (0, 73, Z2), 3)

    # --- cristales en la borda, luces fantasma, pozas, niebla y luna ---
    for _ in range(14):
        y = rng.uniform(-55, 60)
        s = rng.choice((-1, 1))
        x = s * (semiancho(y) - 6.5)
        for j in range(3):
            b.cyl(1.0, 0, rng.uniform(4, 9), (x + rng.uniform(-1.5, 1.5), y + rng.uniform(-1.5, 1.5), G),
                  "cristal", n=5, ry=rng.uniform(-.3, .3))
    for _ in range(36):
        y = rng.uniform(-50, 66)
        x = rng.uniform(-.75, .75) * semiancho(y)
        b.box(.8, .8, .8, (x, y, G + rng.uniform(3, 11)), "vent_v" if rng.random() < .6 else "vent_p", c=True,
              rz=rng.uniform(0, PI))
    for px, py, pr in ((-28, -48, 5), (30, -46, 4), (-33, 38, 5), (33, 36, 4.5)):
        with b.en(px, py, 0):
            b.blob(pr, G, .1, "poza", 20)
    for fx, fy, fr, fz in ((-26, -8, 14, Z1), (28, -4, 14, Z1), (0, -56, 12, G)):
        with b.en(fx, fy, 0):
            b.blob(fr, fz + 1.8, .15, "niebla", 20)
    # --- naufragios incrustados en el casco ---
    for y, s in ((-30, 1), (10, -1), (45, 1)):
        b.barco(26, 8, 5, (s * (semiancho(y) - 2), y, 4.5), "casco", "vela_rota", rz=s * .35, rx=.22,
                mastiles=2, rota=True)

    # --- agujas de hueso en la borda ---
    for y in (-42, -4, 33, 56):
        for s in (-1, 1):
            b.cyl(3, 0, 32, (s * (semiancho(y) + .5), y, G - 1), "hueso", n=5, ry=-s * .18)
            b.cyl(.9, 0, 4, (s * (semiancho(y) - 4), y, G), "cristal", n=5)

    # --- rocas flotantes con cristales alrededor del barco ---
    for k in range(12):
        a = k * 2 * PI / 12 + rng.uniform(-.2, .2)
        r = rng.uniform(105, 150)
        x, y = r * math.cos(a) * .9, r * math.sin(a) * 1.1
        if (abs(x) < 25 and y < -60) or (abs(x) < 30 and y > 85):
            continue
        z = rng.uniform(8, 40)
        rr = rng.uniform(6, 12)
        with b.en(x, y, 0):
            b.blob(rr, z, 3, "casco_b", 10)
            b.cyl(rr * .9, 0, rr * 1.6, (0, 0, z), "casco_b", n=7, rx=PI)
            for j in range(3):
                b.cyl(.9, 0, rng.uniform(3, 7), (rng.uniform(-rr / 2, rr / 2), rng.uniform(-rr / 2, rr / 2), z + 3),
                      "cristal", n=5, ry=rng.uniform(-.3, .3))
            b.box(.8, .8, .8, (0, 0, z + rng.uniform(8, 13)), "vent_v", c=True)

    b.cyl(20, 20, 1.5, (0, 96, 48), "luna", n=24, rx=PI / 2)
    b.cyl(27, 27, .5, (0, 97, 48), "niebla", n=24, rx=PI / 2)
    return b



# --------------------------------------------------------------------------
# SISTEMA DE DETALLE V49: agrupa geometria por material para mantener Blender ligero
# --------------------------------------------------------------------------
class _DetailBatch:
    def __init__(self, base):
        self.base = base
        self.groups = {}

    def _push(self, material, verts, faces):
        group = self.groups.setdefault(material, [[], []])
        offset = len(group[0])
        group[0].extend(verts)
        group[1].extend([tuple(offset + i for i in face) for face in faces])

    def box(self, sx, sy, sz, loc, material, rz=0.0, rx=0.0, ry=0.0, center=False):
        z0 = -sz / 2 if center else 0.0
        verts = []
        for z in (z0, z0 + sz):
            for x, y in ((-sx/2, -sy/2), (sx/2, -sy/2), (sx/2, sy/2), (-sx/2, sy/2)):
                verts.append((x, y, z))
        faces = [(0,1,2,3), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)]
        self._push(material, self.base._xf(verts, loc, rz, rx, ry), faces)

    def cyl(self, radius_bottom, radius_top, height, loc, material, sides=10, rz=0.0, rx=0.0, ry=0.0):
        n = max(3, int(sides))
        verts = [(radius_bottom * math.cos(2*PI*i/n), radius_bottom * math.sin(2*PI*i/n), 0.0) for i in range(n)]
        faces = [tuple(range(n))]
        if radius_top > 0:
            verts += [(radius_top * math.cos(2*PI*i/n), radius_top * math.sin(2*PI*i/n), height) for i in range(n)]
            faces.append(tuple(range(n, 2*n)))
            faces += [(i, (i+1)%n, n+(i+1)%n, n+i) for i in range(n)]
        else:
            verts.append((0.0, 0.0, height))
            faces += [(i, (i+1)%n, n) for i in range(n)]
        self._push(material, self.base._xf(verts, loc, rz, rx, ry), faces)

    def beam(self, p0, p1, thickness, material):
        dx, dy, dz = p1[0]-p0[0], p1[1]-p0[1], p1[2]-p0[2]
        length = math.sqrt(dx*dx + dy*dy + dz*dz)
        if length < 1e-5:
            return
        axis = (dx/length, dy/length, dz/length)
        ref = (0.0, 0.0, 1.0) if abs(axis[2]) < 0.92 else (0.0, 1.0, 0.0)
        ux = axis[1]*ref[2] - axis[2]*ref[1]
        uy = axis[2]*ref[0] - axis[0]*ref[2]
        uz = axis[0]*ref[1] - axis[1]*ref[0]
        ul = math.sqrt(ux*ux + uy*uy + uz*uz)
        u = (ux/ul, uy/ul, uz/ul)
        v = (axis[1]*u[2]-axis[2]*u[1], axis[2]*u[0]-axis[0]*u[2], axis[0]*u[1]-axis[1]*u[0])
        h = thickness * 0.5
        verts = []
        for p in (p0, p1):
            for su, sv in ((-1,-1), (1,-1), (1,1), (-1,1)):
                verts.append((p[0]+h*(su*u[0]+sv*v[0]), p[1]+h*(su*u[1]+sv*v[1]), p[2]+h*(su*u[2]+sv*v[2])))
        faces = [(0,3,2,1), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)]
        self._push(material, self.base._xf(verts, (0,0,0), 0, 0, 0), faces)

    def surface(self, verts, faces, material):
        world = self.base._xf(verts, (0,0,0), 0, 0, 0)
        self._push(material, world, faces)

    def annulus(self, inner, outer, z, height, material, sides=48, loc=(0.0,0.0)):
        n = max(8, int(sides))
        verts = []
        for radius, level in ((outer,z), (outer,z+height), (inner,z), (inner,z+height)):
            verts += [(loc[0]+radius*math.cos(2*PI*i/n), loc[1]+radius*math.sin(2*PI*i/n), level) for i in range(n)]
        faces = []
        for i in range(n):
            j = (i+1)%n
            faces += [(n+i,n+j,3*n+j,3*n+i), (i,j,2*n+j,2*n+i),
                      (i,j,n+j,n+i), (2*n+i,2*n+j,3*n+j,3*n+i)]
        self._push(material, self.base._xf(verts, (0,0,0), 0, 0, 0), faces)

    def commit(self, label):
        made = []
        for material, (verts, faces) in self.groups.items():
            if not faces:
                continue
            name = f"{self.base.nombre}_V49_{label}_{material}"
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata(verts, [], faces)
            mesh.update()
            if bmesh:
                bm = bmesh.new()
                bm.from_mesh(mesh)
                bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
                bm.to_mesh(mesh)
                bm.free()
            obj = bpy.data.objects.new(name, mesh)
            obj.data.materials.append(self.base.mat(material))
            self.base.coll.objects.link(obj)
            made.append(obj)
        return made


def _rot2(x, y, angle):
    c, s = math.cos(angle), math.sin(angle)
    return (x*c-y*s, x*s+y*c)


# --------------------------------------------------------------------------
# BOSQUE ESPECTRAL V49: barco fantasma completo, mansión gótica y cripta viva
# --------------------------------------------------------------------------
PAL.update({
    "plata": ("#c9d4e8", 0.25, 1), "amatista": ("#9f63e8", 1.8, 1),
    "fantasma": ("#d5faff", 1.2, 0.66), "menta": ("#8dffd4", 1.4, 1),
    "madera_clara": ("#8a789e", 0.1, 1), "obsidiana": ("#25213a", 0.1, 1),
    "oro_viejo": ("#b79a62", 0.35, 1),
})


def mejorar_bosque_espectral_v49(b):
    # La altura base G está definida localmente en isla_bosque_espectral();
    # se vuelve a declarar aquí porque esta mejora se ejecuta después de esa función.
    G = 1.5
    d = _DetailBatch(b)

    # Velas fantasmales grandes, rasgadas y trianguladas: ahora la silueta se lee a distancia.
    sails = [
        (-49, -10, 23, 18, 14), (-4, -5, 31, 23, 18),
        (43, 7, 27, 21, 17), (56, 9, 22, 16, 13)
    ]
    for index,(my,mast_x,height,width,base_z) in enumerate(sails):
        mast_y=my
        d.beam((mast_x,mast_y,G),(mast_x,mast_y,G+base_z+height+2),0.72,"madera_clara")
        d.beam((mast_x-width*0.62,mast_y,G+base_z+height*0.2),
               (mast_x+width*0.62,mast_y,G+base_z+height*0.2),0.42,"plata")
        # Paño irregular con borde dentado, compuesto por triangulos para dar volumen visual.
        verts=[
            (mast_x-width*0.58,mast_y+0.10,G+base_z+height*0.18),
            (mast_x-width*0.46,mast_y+0.10,G+base_z+height*0.78),
            (mast_x-1.0,mast_y+0.10,G+base_z+height),
            (mast_x+width*0.38,mast_y+0.10,G+base_z+height*0.83),
            (mast_x+width*0.58,mast_y+0.10,G+base_z+height*0.18),
            (mast_x+width*0.31,mast_y+0.10,G+base_z+height*0.27),
            (mast_x+width*0.08,mast_y+0.10,G+base_z+height*0.13),
            (mast_x-width*0.18,mast_y+0.10,G+base_z+height*0.25),
            (mast_x-width*0.36,mast_y+0.10,G+base_z+height*0.10)
        ]
        faces=[(0,1,2),(0,2,7),(7,2,3),(7,3,6),(6,3,4),(6,4,5),(0,7,8)]
        d.surface(verts,faces,"fantasma")
        d.beam(verts[1],verts[2],0.16,"menta")
        d.beam(verts[2],verts[3],0.16,"menta")
        d.beam(verts[3],verts[4],0.16,"menta")
        d.beam(verts[4],verts[5],0.13,"fantasma")

    # Jarcia entre mastiles y borda, con crucetas y banderolas.
    mast_points=[(-12,-58,G+24),(12,-58,G+20),(-9,44,Z2+29),(9,52,Z2+23)]
    for i,p in enumerate(mast_points):
        d.beam(p,(-semiancho(p[1])+3,p[1]-7,G+1.5),0.18,"plata")
        d.beam(p,(semiancho(p[1])-3,p[1]-7,G+1.5),0.18,"plata")
        d.beam((p[0]-7,p[1],p[2]*0.72),(p[0]+7,p[1],p[2]*0.72),0.35,"madera_clara")
        d.beam((p[0],p[1],p[2]),(p[0]+(1 if i%2 else -1)*5,p[1]+5,p[2]+4),0.15,"fantasma")
        fx,fy=p[0],p[1]
        d.box(0.3,0.3,5,(fx,fy,p[2]+1),"plata")
        d.surface([(fx,fy,p[2]+4),(fx+4,fy,p[2]+3),(fx,fy,p[2]+1)],
                  [(0,1,2)],"amatista")

    # Planchas longitudinales, refuerzos de quilla y costillas bajo el casco.
    d.beam((0,-70,-7),(0,72,-7),2.2,"obsidiana")
    for y in range(-60,67,8):
        half=semiancho(y)*0.82
        d.beam((-half,y,-6),(0,y,-12),0.82,"madera_clara")
        d.beam((0,y,-12),(half,y,-6),0.82,"madera_clara")
        d.beam((-half,y,-5),(half,y,-5),0.42,"plata")
    for side in (-1,1):
        for y in range(-58,61,6):
            half=semiancho(y)
            x=side*(half-1.2)
            d.box(0.3,1.6,0.7,(x,y,-0.4),"plata")
            d.cyl(0.42,0.42,0.35,(side*(half-1.15),y,-1.2),"menta",10,ry=PI/2)
            # Barandilla superior de la borda.
            d.cyl(0.16,0.16,1.9,(side*(half-1.5),y,G),"oro_viejo",6)
        for y in range(-54,58,8):
            x=side*(semiancho(y)-1.5)
            d.beam((x,y,G+2.0),(side*(semiancho(y+8)-1.5),y+8,G+2.0),0.24,"plata")

    # Costados blindados con franjas, escudos, ojos de buey y remaches.
    for side in (-1,1):
        for y in range(-60,61,4):
            hw=semiancho(y)
            x=side*(hw*0.91)
            d.box(0.45,2.0,1.1,(x,y,-2.8),"obsidiana",rz=-side*0.08)
            if y%8==0:
                d.cyl(0.35,0.35,0.25,(side*(hw*0.92),y,-2.2),"amatista",8,ry=PI/2)
        for y in (-48,-24,0,24,48):
            hw=semiancho(y)
            d.surface([(side*(hw-2),y-3,-1),(side*(hw-2),y+3,-1),
                       (side*(hw-5),y,-6)],[(0,1,2)],"madera_clara")

    # Cubiertas de tablones, lineas de laton y señales luminosas en el eje central.
    for y in range(-54,58,4):
        half=max(2.0,semiancho(y)*0.68)
        d.beam((-half,y,G+0.10),(half,y,G+0.10),0.16,"madera_clara")
    for y in (-48,-30,-12,6,24,42):
        d.annulus(1.1,1.35,G+0.18,0.11,"amatista",24,loc=(0,y))
        for side in (-1,1):
            x,y2=_rot2(side*3.8,y,0)
            d.cyl(0.32,0.22,2.8,(x,y2,G+0.2),"menta",8)

    # Portal de popa y timon naval: transforma la entrada en una puerta reconocible.
    d.beam((-14,-67,G+1),(0,-67,G+23),1.2,"hueso")
    d.beam((14,-67,G+1),(0,-67,G+23),1.2,"hueso")
    d.beam((-14,-67,G+1),(14,-67,G+1),1.0,"plata")
    d.annulus(5.0,6.0,G+20.0,0.5,"amatista",32,loc=(0,-67))
    d.cyl(1.6,1.2,2.0,(0,-74,G+1),"oro_viejo",12)
    d.annulus(3.1,3.7,G+2.0,0.2,"plata",24,loc=(0,-54))
    # Timon decorativo sobre el alcazar de popa.
    d.cyl(0.45,0.45,2.0,(0,-54,G+8),"oro_viejo",10,rx=PI/2)
    for k in range(8):
        a=2*PI*k/8
        d.beam((0,-54,G+9),(2.8*math.cos(a),-54,G+9+2.8*math.sin(a)),0.24,"madera_clara")
        d.cyl(0.22,0.22,0.45,(2.8*math.cos(a),-54,G+9+2.8*math.sin(a)),"oro_viejo",6)

    # Mansión: basamento, molduras, ventanas profundas, balcones y pináculos.
    mansion_y=26
    d.box(34,1.0,1.2,(0,15,G+Z2+0.2),"plata")
    d.box(34,1.0,1.2,(0,37,G+Z2+0.2),"plata")
    for side in (-1,1):
        d.beam((side*16,15,G+Z2),(side*16,37,G+Z2),0.7,"plata")
        for y in (18,24,30,36):
            d.box(0.6,0.7,13,(side*15.2,y,Z2+G),"oro_viejo")
        # balcon corrido en alas laterales
        d.beam((side*12,13,G+Z2+8),(side*32,13,G+Z2+8),0.42,"plata")
        for x in range(14,32,3):
            d.cyl(0.16,0.16,1.6,(side*x,13,G+Z2+8),"oro_viejo",6)
        d.beam((side*12,13,G+Z2+9.6),(side*32,13,G+Z2+9.6),0.28,"plata")
        for x in (side*22,side*28):
            d.cyl(0.45,0.25,3.5,(x,26,Z2+G+16),"amatista",8)
            d.cyl(0.8,0.0,2.2,(x,26,Z2+G+19.5),"hueso",8)
    # Rejas de ventanas y marcos luminosos en la fachada frontal.
    for x in (-12,-6,6,12):
        for z in (4,9):
            d.box(2.5,0.5,3.8,(x,14.7,Z2+z),"obsidiana")
            d.box(1.7,0.22,2.8,(x,14.35,Z2+z+0.4),"vent_p" if z==4 else "vent_v")
            d.beam((x-1.3,14.1,Z2+z),(x+1.3,14.1,Z2+z),0.22,"plata")
            d.beam((x,14.1,Z2+z-1.8),(x,14.1,Z2+z+1.8),0.18,"plata")
    # Escalinata principal y arco de entrada.
    for i in range(7):
        d.box(12+i*1.1,2.0,0.55,(0,10-i*1.8,G+Z2+i*0.52),"piedra")
    d.beam((-7,13,G+Z2),( -7,13,G+Z2+12),0.9,"hueso")
    d.beam((7,13,G+Z2),(7,13,G+Z2+12),0.9,"hueso")
    d.beam((-7,13,G+Z2+12),(7,13,G+Z2+12),0.9,"hueso")
    d.annulus(2.0,2.7,G+Z2+9.6,0.2,"amatista",24,loc=(0,13))

    # Cripta de proa: arco de hueso, colmillos y puerta rúnica dentro de la calavera.
    d.beam((-11,67,Z2+1),(0,74,Z2+15),1.3,"hueso")
    d.beam((11,67,Z2+1),(0,74,Z2+15),1.3,"hueso")
    d.beam((-11,67,Z2+1),(11,67,Z2+1),1.1,"plata")
    d.annulus(3.8,4.5,Z2+1,0.45,"amatista",32,loc=(0,72))
    for x in (-4,-2,0,2,4):
        length=5.0 if x==0 else 3.5
        d.cyl(0.8,0.0,length,(x,70.6,Z2+1),"hueso",5,ry=(0.12 if x>0 else -0.12))
    d.box(6.5,0.55,8,(0,72.0,Z2+1),"obsidiana")
    d.box(4.5,0.25,5.7,(0,71.6,Z2+2),"amatista")
    for side in (-1,1):
        d.cyl(1.0,0.0,7.0,(side*7.5,66,Z2+2),"hueso",6,ry=-side*0.45)
        d.cyl(0.55,0.0,4.5,(side*3.1,73,Z2+1),"menta",6)

    # Cementerios: mausoleos, obeliscos y faroles verdosos.
    for side in (-1,1):
        for row in range(3):
            for col in range(2):
                x=side*(25+col*8)
                y=-10+row*7
                d.box(3.6,3.2,2.0,(x,y,Z1),"madera_clara")
                d.box(4.2,3.8,0.6,(x,y,Z1+2.0),"plata")
                d.cyl(1.25,0.0,2.3,(x,y,Z1+2.6),"piedra",6)
                d.annulus(0.8,1.05,Z1+4.5,0.15,"amatista",16,loc=(x,y))
        for y in (-14,4):
            d.cyl(0.55,0.35,5.5,(side*39,y,Z1),"plata",8)
            d.cyl(1.0,0.0,2.0,(side*39,y,Z1+5.5),"amatista",6)
            d.box(1.2,1.2,1.6,(side*39,y,Z1+10),"menta")

    # Rocas flotantes: anillos mágicos, arcos derruidos y cristales direccionales.
    for k in range(8):
        angle=2*PI*k/8+0.18
        radius=118 if k%2==0 else 137
        x,y=radius*math.cos(angle)*0.9,radius*math.sin(angle)*1.1
        z=18+(k%3)*7
        d.annulus(3.8,4.35,z+5.0,0.32,"amatista",24,loc=(x,y))
        d.beam((x-4,y,z),(x-4,y,z+12),0.55,"hueso")
        d.beam((x+4,y,z),(x+4,y,z+12),0.55,"hueso")
        d.beam((x-4,y,z+12),(x+4,y,z+12),0.55,"plata")
        d.cyl(1.2,0.0,5.0,(x,y,z+7),"menta",6)
    # Estelas de luz y boyas fantasma alrededor de la isla.
    for k in range(24):
        a=2*PI*k/24
        r=91+(k%3)*3
        x,y=r*math.cos(a),r*math.sin(a)
        d.cyl(0.55,0.32,2.6,(x,y,1.2),"amatista",7)
        d.cyl(0.3,0.3,1.4,(x,y,3.8),"menta",7)
    d.commit("ESPECTRAL")
    # Ajuste compatible con Blender 4.2+/5.x para transparencias de velas.
    ghost_material=b.mat("fantasma")
    if hasattr(ghost_material,"surface_render_method"):
        try:
            ghost_material.surface_render_method="DITHERED"
        except Exception:
            pass
    return b



if __name__ == "__main__":
    _base = isla_bosque_espectral()
    mejorar_bosque_espectral_v49(_base)
    print("Bosque Espectral v49 creada con mejoras visuales.")

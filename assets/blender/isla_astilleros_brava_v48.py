# -*- coding: utf-8 -*-
"""
isla_astilleros_brava_v48.py - Blender 5.x (1 unidad = 1 stud)

UNA SOLA ISLA, autocontenida. Concepto nuevo (Water 7 / Enies Lobby):
una isla-DONUT: ciudad en anillo alrededor de una laguna interior, con una torre
central sobre un islote (cascadas incluidas), tres puentes largos hacia ella y tres
BAHIAS que cortan el anillo: una con barco terminado, otra con barco en construccion
(costillas y andamios) y otra con flotilla. Silueta distinta a cualquier otra isla.

Uso: Run Script. Cambia CENTRO para moverla; el muelle principal (bahia A) mira al hub.
Marcadores (Empties): BOSS_Arena, MOB_Zona*, SECRET_Compuerta, SPAWN_Barco, NPC_Misiones.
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



ESCALA = 2.5   # 1.0 = tamano pequeno anterior; 2.5 = isla real (~385 studs de diametro)
CENTRO = (450.0, -260.0)
HUB = (0.0, 0.0)
G = 3.0
BAHIAS = [math.radians(a) for a in (-90, 30, 150)]
MEDIO = math.radians(13)           # semiancho angular de cada bahia
CENTROS_SECTOR = [math.radians(a) for a in (-30, 90, 210)]  # tambien son los puentes


def sector(self, r0, r1, a0, a1, z0, h, mat):
    m = max(2, int(abs(a1 - a0) / (PI / 32)))
    v = []
    for k in range(m + 1):
        a = a0 + (a1 - a0) * k / m
        c, s = math.cos(a), math.sin(a)
        v += [(r1 * c, r1 * s, z0), (r1 * c, r1 * s, z0 + h), (r0 * c, r0 * s, z0), (r0 * c, r0 * s, z0 + h)]
    f = []
    for k in range(m):
        p, q = 4 * k, 4 * (k + 1)
        f += [(p + 1, q + 1, q + 3, p + 3), (p, q, q + 2, p + 2), (p, q, q + 1, p + 1), (p + 2, q + 2, q + 3, p + 3)]
    f += [(0, 1, 3, 2), (4 * m, 4 * m + 1, 4 * m + 3, 4 * m + 2)]
    return self._add("sector", self._xf(v, (0, 0, 0), 0, 0, 0), f, mat)


def blob_tri(self, r, z0, h, mat, n=64, forma=None):
    """Disco irregular con tapas triangulares (sin n-gonos)."""
    forma = forma or [1.0] * n
    v = []
    for z in (z0, z0 + h):
        v += [(r * forma[i] * math.cos(2 * PI * i / n), r * forma[i] * math.sin(2 * PI * i / n), z) for i in range(n)]
    v += [(0, 0, z0), (0, 0, z0 + h)]
    f = []
    for i in range(n):
        j = (i + 1) % n
        f += [(2 * n, j, i), (2 * n + 1, n + i, n + j), (i, j, n + j, n + i)]
    return self._add("suelo", self._xf(v, (0, 0, 0), 0, 0, 0), f, mat)


Constructor.sector = sector
Constructor.blob = blob_tri

PAL = {
    "roca": ("#7f8e9b", 0, 1), "muelle": ("#c9b99a", 0, 1), "blanca": ("#f1ede4", 0, 1),
    "crema": ("#e6d3a3", 0, 1), "agua": ("#35b8ea", 0, 1), "cascada": ("#bdeeff", 1.2, .85),
    "madera": ("#8a5a35", 0, 1), "madera_c": ("#b98550", 0, 1), "adoquin": ("#a89f8c", 0, 1),
    "teja": ("#c9562f", 0, 1), "azul": ("#2f6fd6", 0, 1), "celeste": ("#9fd3ee", 0, 1),
    "coral": ("#e08a6a", 0, 1), "dorado": ("#ffd04a", .6, 1), "luz": ("#ffd88a", 4, 1),
    "metal": ("#5c6670", 0, 1), "vela": ("#f4efe2", 0, 1), "casco": ("#6b4a33", 0, 1),
    "runa": ("#4fc3ff", 5, 1), "hierro": ("#2d3238", 0, 1),
    "rojo": ("#d94a4a", 0, 1), "amarillo": ("#f2c94c", 0, 1),
}


def grua(b, x, y, rz):
    with b.en(x, y, G, rz):
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.box(.7, .7, 22, (sx * 2.5, sy * 2.5, 0), "metal")
        b.box(7, 7, .8, (0, 0, 22), "metal")
        b.box(.8, 16, .8, (0, 6, 22.8), "metal")
        b.box(2, 2, 2.5, (0, -4, 22), "hierro")
        b.box(.15, .15, 8, (0, 12, 15), "metal")
        b.box(.8, .8, .8, (0, 12, 14.5), "hierro")


def isla_astilleros_brava():
    if CENTRO == HUB:
        yaw = 0.0
    else:
        yaw = math.atan2(HUB[1] - CENTRO[1], HUB[0] - CENTRO[0]) + PI / 2
    b = Constructor("Astilleros_Brava", CENTRO, yaw, PAL, seed=48)
    b.S = ESCALA
    rng = b.rng

    # --- sectores de tierra entre bahias ---
    sectores = []
    for i in range(3):
        a0 = BAHIAS[i] + MEDIO
        a1 = BAHIAS[(i + 1) % 3] - MEDIO + (2 * PI if i == 2 else 0)
        sectores.append((a0, a1))
        b.sector(36, 77, a0, a1, -9, 9, "roca")
        b.sector(38, 75, a0, a1, 0, G, "crema")
        b.sector(74.2, 76, a0, a1, G, .7, "muelle")
        b.sector(38, 39.2, a0, a1, G, .6, "muelle")
        b.sector(55, 59, a0, a1, G, .12, "adoquin")
    # laguna central y bahias abiertas al mar
    b.blob(38.5, -9, 3, "roca", 64)
    b.blob(39, -6, 6.8, "agua", 64)
    for ab in BAHIAS:
        b.sector(37, 84, ab - MEDIO, ab + MEDIO, -2, 2.8, "agua")

    # --- islote central con torre y cascadas ---
    b.blob(16, -6, G + 6, "blanca", 32)
    b.anillo(9, 10, G + .01, .12, "runa", 40)
    with b.en(0, 0, G):
        b.cyl(5.6, 5, 30, (0, 0, 0), "blanca", n=12)
        for z in (8, 16, 24):
            b.cyl(6.0, 6.0, 1.1, (0, 0, z), "azul", n=12)
        for z in (12, 20):
            for k in range(8):
                a = 2 * PI * k / 8
                b.box(.9, 1.2, 2.2, (5.4 * math.cos(a), 5.4 * math.sin(a), z), "luz", rz=a - PI / 2)
        b.cyl(7, 6, 2, (0, 0, 30), "azul", n=12)
        b.cyl(6.4, 0, 9, (0, 0, 32), "azul", n=12)
        b.cyl(1.2, 1.2, 1.2, (0, 0, 41), "dorado", n=8)
    for k in range(6):
        a = 2 * PI * k / 6 + PI / 6
        with b.en(16.1 * math.cos(a), 16.1 * math.sin(a), 0, a - PI / 2):
            b.box(3, .6, G + 6.5, (0, 0, -6), "cascada")
    b.tag("BOSS_Arena", (0, 0, G), 12)

    # --- puentes largos al islote ---
    for a in CENTROS_SECTOR:
        with b.en(25.5 * math.cos(a), 25.5 * math.sin(a), 0, a - PI / 2):
            b.box(7, 28, .7, (0, 0, G - .7), "madera_c")
            for sx in (-1, 1):
                b.box(.3, 28, 1, (sx * 3.4, 0, G), "madera")
            for k in range(-2, 3):
                for sx in (-1, 1):
                    b.cyl(.6, .6, 9, (sx * 3, k * 6, -6), "madera", n=6)
            for sx in (-1, 1):
                b.farol(sx * 3.4, 12, G, "luz", "hierro")
                b.farol(sx * 3.4, -12, G, "luz", "hierro")
    b.tag("NPC_Misiones", (25.5 * math.cos(CENTROS_SECTOR[0]), 25.5 * math.sin(CENTROS_SECTOR[0]), G), 2)

    # --- torres del reloj en el anillo + casas por filas ---
    torres = []
    for a in CENTROS_SECTOR:
        for s in (-1, 1):
            aa = a + s * .35
            x, y = 57 * math.cos(aa), 57 * math.sin(aa)
            torres.append((x, y))
            with b.en(x, y, G, aa - PI / 2):
                b.cyl(4.2, 3.6, 26, (0, 0, 0), "blanca", n=10)
                b.cyl(4.6, 4.6, 1, (0, 0, 20), "azul", n=10)
                b.cyl(5, 0, 8, (0, 0, 26), "azul", n=10)
                b.cyl(2, 2, .5, (0, 4.1, 20), "runa", n=14, rx=PI / 2)
    colores = ["crema", "blanca", "celeste", "coral"]
    for (a0, a1), ac in zip(sectores, CENTROS_SECTOR):
        for rr, hmin, hmax in ((45, 12, 19), (51, 9, 14), (63, 8, 12), (69, 6, 9)):
            n = int(rr * (a1 - a0) / 9.0)
            for k in range(n):
                a = a0 + .1 + (a1 - a0 - .2) * (k + .5) / n
                if abs(a - ac) < .13:
                    continue
                x, y = rr * math.cos(a), rr * math.sin(a)
                if any(math.hypot(x - tx, y - ty) < 7.5 for tx, ty in torres):
                    continue
                w, d, h = rng.uniform(6.5, 8.2), rng.uniform(4.5, 5.4), rng.uniform(hmin, hmax)
                with b.en(x, y, G, a - PI / 2):
                    b.box(w, d, h, (0, 0, 0), rng.choice(colores))
                    if rng.random() < .6:
                        b.gable(d + .8, w + .8, rng.uniform(2.8, 4), (0, 0, h), rng.choice(["teja", "azul"]), rz=PI / 2)
                    else:
                        b.cyl(max(w, d) * .78, 0, 4, (0, 0, h), rng.choice(["teja", "azul"]), n=4, rz=PI / 4)
                    for z in range(3, int(h) - 1, 4):
                        for sx in (-1, 1):
                            b.box(1.3, .3, 1.8, (sx * w / 4, d / 2 + .05, z), "luz" if rng.random() < .6 else "celeste")
                    b.box(1.4, .4, 2.6, (0, d / 2 + .05, 0), "madera")
                    b.box(w * .55, 1.8, .25, (0, d / 2 + .9, 3.2), rng.choice(["coral", "azul", "teja", "amarillo", "rojo"]))
                    if h > 10 and rng.random() < .6:
                        bx = rng.choice([-1, 1]) * w / 4
                        b.box(2.6, 1.3, .25, (bx, d / 2 + .65, 7.2), "madera")
                        b.box(2.6, .15, .9, (bx, d / 2 + 1.25, 7.45), "madera")
                    b.box(1.0, 1.0, 2.4, (w / 4, -d / 4, h + 1.5), "blanca")
        # farolas de la calle del puente
        for r in (44, 52, 62, 70):
            for s in (-1, 1):
                a = ac + s * .06
                b.farol(r * math.cos(a), r * math.sin(a), G, "luz", "hierro")
    for i, ac in enumerate(CENTROS_SECTOR):
        b.tag(f"MOB_Zona{i + 1}_Distrito", (57 * math.cos(ac), 57 * math.sin(ac), G), 14)

    # --- laguna viva: barcos, chorros de agua y noria ---
    for _ in range(9):
        ang = rng.uniform(0, 2 * PI)
        if any(ang_diff(ang, c) < .25 for c in CENTROS_SECTOR):
            continue
        r = rng.uniform(21, 33)
        x, y = r * math.cos(ang), r * math.sin(ang)
        if rng.random() < .35:
            b.barco(16, 5.5, 3, (x, y, 2.0), "casco", "vela", rz=ang + PI / 2, mastiles=1)
        else:
            b.casco(6.5, 2.4, .9, (x, y, .85), rng.choice(["madera_c", "azul", "coral"]), rz=ang + PI / 2)
    for k in range(6):
        ang = k * PI / 3
        with b.en(30 * math.cos(ang), 30 * math.sin(ang), 0):
            b.cyl(.9, 0, 11, (0, 0, .8), "cascada", n=6)
            b.anillo(1.6, 2.3, .8, .25, "cascada", 12)
    an = CENTROS_SECTOR[1] + .55
    with b.en(37.5 * math.cos(an), 37.5 * math.sin(an), G, an):
        b.cyl(6.5, 6.5, 1.2, (0, .6, 5), "madera", n=16, rx=PI / 2)
        b.cyl(1.2, 1.2, 3.2, (0, 1.6, 5), "metal", n=8, rx=PI / 2)
        for i in range(4):
            b.box(.5, .6, 13, (0, 0, 5), "madera_c", ry=i * PI / 4, c=True)
        for i in range(16):
            t = 2 * PI * i / 16
            b.box(1.2, 2.4, 1.2, (6.5 * math.cos(t), 0, 5 + 6.5 * math.sin(t)), "madera_c", c=True)
        for sy in (-2.2, 2.2):
            b.box(.8, .8, 9, (0, sy, -1), "madera")

    # --- Puerta de la Justicia: arco gigante con cortina de agua + aro luminoso ---
    with b.en(0, 0, G, CENTROS_SECTOR[0] - PI / 2):
        for sx in (-1, 1):
            b.box(3.5, 3.5, 18, (sx * 8.5, 13, 0), "blanca")
            b.box(4.2, 4.2, 1, (sx * 8.5, 13, 18), "azul")
            b.box(4.2, 4.2, 1, (sx * 8.5, 13, 0), "azul")
        b.box(21, 3.5, 3.5, (0, 13, 18.8), "blanca")
        b.box(3.4, 3.8, 3.2, (0, 13, 22.3), "runa")
        b.box(13.5, .6, 17, (0, 13, 0), "cascada")
    b.anillo(7.6, 8.5, G + 15, .5, "runa", 36)

    # --- faros guardianes en cada bahia + canones en el muelle + banderines ---
    for ab in BAHIAS:
        for s in (-1, 1):
            ang = ab + s * (MEDIO + .035)
            with b.en(71.5 * math.cos(ang), 71.5 * math.sin(ang), G, ang - PI / 2):
                b.cyl(3, 2.5, 24, (0, 0, 0), "blanca", n=8)
                b.cyl(3.2, 3.2, 1.2, (0, 0, 12), "azul", n=8)
                b.cyl(2.2, 2.2, 3, (0, 0, 24), "luz", n=8)
                b.cyl(3.2, 0, 4, (0, 0, 27), "azul", n=8)
    for deg in range(0, 360, 12):
        ang = math.radians(deg)
        if any(ang_diff(ang, ab) < MEDIO + .14 for ab in BAHIAS):
            continue
        with b.en(73 * math.cos(ang), 73 * math.sin(ang), G + .7, ang - PI / 2):
            b.box(2.4, 2.8, 1.0, (0, 0, 0), "madera")
            b.cyl(.6, .5, 3.6, (0, .4, 1.1), "hierro", n=8, rx=-(PI / 2 - .25))
    for ac in CENTROS_SECTOR:
        p1 = (57 * math.cos(ac - .35), 57 * math.sin(ac - .35))
        p2 = (57 * math.cos(ac + .35), 57 * math.sin(ac + .35))
        for k in range(1, 14):
            t = k / 14
            b.box(1.3, .12, 1.6, (p1[0] + (p2[0] - p1[0]) * t, p1[1] + (p2[1] - p1[1]) * t,
                                  G + 23 - 5 * (1 - (2 * t - 1) ** 2)),
                  ["rojo", "amarillo", "azul"][k % 3], c=True, rz=ac + PI / 2)

    # --- TREN MARITIMO: rail elevado en anillo sobre pilares, con locomotora y vagones ---
    RT, NS = 96.0, 144
    seg = 2 * RT * math.sin(PI / NS) * 1.03
    for i in range(NS):
        am = 2 * PI * (i + .5) / NS
        c, s = math.cos(am), math.sin(am)
        b.box(seg, 4.6, .7, (RT * c, RT * s, 15), "metal", rz=am - PI / 2)
        for off in (-1.4, 1.4):
            b.box(seg, .3, .3, ((RT + off) * c, (RT + off) * s, 15.7), "hierro", rz=am - PI / 2)
        if i % 4 == 0 and not any(ang_diff(am, ab) < MEDIO + .12 for ab in BAHIAS):
            b.cyl(1.3, 1.6, 17, (RT * c, RT * s, -4), "blanca", n=8)
            b.box(5.5, 5.5, 1.5, (RT * c, RT * s, 12.5), "azul", rz=am - PI / 2)
    t0 = math.radians(200)
    for k in range(6):
        am = t0 - k * .1
        with b.en(RT * math.cos(am), RT * math.sin(am), 15.7, am):
            if k == 0:
                b.box(3.8, 8, 3.8, (0, 0, 0), "azul")
                b.cyl(1.7, 1.7, 7, (0, -3.5, 1.9), "dorado", n=10, rx=-PI / 2)
                b.cyl(.5, .7, 2.2, (0, 2.8, 3.8), "hierro", n=6)
                b.box(3.9, 3.0, .4, (0, 2.5, 3.8), "teja")
            else:
                b.box(3.6, 9, 3.2, (0, 0, 0), "azul" if k % 2 else "blanca")
                b.gable(3.6, 9.4, 1.2, (0, 0, 3.2), "teja")
                for yy in (-3, 0, 3):
                    for sx in (-1, 1):
                        b.box(.3, 1.6, 1.2, (sx * 1.85, yy, 1.5), "luz")

    # --- flota anclada fuera + islotes con faro ---
    for _ in range(9):
        ang = rng.uniform(0, 2 * PI)
        r = rng.uniform(108, 150)
        b.barco(30, 9, 6, (r * math.cos(ang), r * math.sin(ang), 3.2), "casco", "vela",
                rz=rng.uniform(0, 2 * PI), mastiles=rng.choice([2, 3]))
    for deg in (70, 190, 310):
        ang = math.radians(deg)
        with b.en(128 * math.cos(ang), 128 * math.sin(ang), 0):
            b.blob(10, -6, 9, "roca", 12)
            b.cyl(2.4, 1.9, 18, (0, 0, 3), "blanca", n=8)
            b.cyl(2.5, 2.5, 1.2, (0, 0, 12), "azul", n=8)
            b.cyl(1.8, 1.8, 2.6, (0, 0, 21), "luz", n=8)
            b.cyl(2.6, 0, 3.5, (0, 0, 23.6), "azul", n=8)

    # --- bahias: A barco terminado, B en construccion, C flotilla ---
    for i, ab in enumerate(BAHIAS):
        with b.en(0, 0, 0, ab - PI / 2):
            for sx in (-1, 1):
                b.box(2.5, 36, .6, (sx * 11.8, 58, G - .6), "madera")
                for k in range(8):
                    b.cyl(.5, .5, 5, (sx * 11.8, 42 + k * 4.5, -3), "madera", n=6)
            if i == 0:
                b.barco(40, 12, 7, (0, 62, 3.2), "casco", "vela", mastiles=3)
                b.tag("SPAWN_Barco", (0, 78, G), 4)
            elif i == 1:
                b.casco(34, 10, 6, (0, 62, 3.0), "casco")
                for y in range(48, 77, 4):
                    for sx in (-1, 1):
                        b.box(.5, .5, 9, (sx * 5.2, y, 3.0), "madera_c")
                    b.box(10.4, .5, .5, (0, y, 12), "madera_c")
            else:
                for k, (x, y) in enumerate(((-4, 52), (3, 62), (-3, 72))):
                    b.casco(10, 3.6, 1.4, (x, y, .9), rng.choice(["madera_c", "azul"]), rz=rng.uniform(-.2, .2))
                    b.cyl(.3, .3, 6, (x, y, .9), "madera", n=5)
        for s in (-1, 1):
            xl, yl = 12.5 * s, 74
            c, sn = math.cos(ab - PI / 2), math.sin(ab - PI / 2)
            grua(b, xl * c - yl * sn, xl * sn + yl * c, ab - PI / 2 + (PI if s > 0 else 0) + PI / 2 * 0)

    # --- secreto: compuerta en el muelle exterior del distrito C ---
    sa = CENTROS_SECTOR[2] + .9
    sx_, sy_ = 73 * math.cos(sa), 73 * math.sin(sa)
    with b.en(sx_, sy_, 0):
        b.anillo(1.8, 2.6, G + .7, .15, "runa", 20)
    b.tag("SECRET_Compuerta", (sx_, sy_, G + .7), 3)


if __name__ == "__main__":
    isla_astilleros_brava()
    print("Astilleros Brava v48 creada.")

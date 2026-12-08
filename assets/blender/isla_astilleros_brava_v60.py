# -*- coding: utf-8 -*-
"""
isla_astilleros_brava_v60.py - Blender 5.x (1 unidad local = ESCALA studs).

ASTILLEROS BRAVA  (Water 7 / Enies Lobby del anime)
===================================================
Isla circular en colina escalonada, fiel al mapa de Water 7:

  * AQUA LAGUNA: tambor central muy alto con 12 arcos de los que cae agua al foso, paseo del borde,
    tres gradas con publico y una meseta con estanque. Encima, la FUENTE gigante de tres cuencos,
    laminas de agua y una aguja de cristal: es lo mas alto de la isla.
  * CANALES: foso anular, 3 diques de los astilleros (1, 2 y 3) abiertos al mar y 6 canales
    secundarios en cascada, con puentes de piedra en arco (estilo Rialto), compuertas y guirnaldas.
  * CIUDAD en 4 terrazas (sube hacia el centro) con edificios de piedra y tejados de boveda roja
    con arcos concentricos, calles anchas, explanadas abiertas junto a la muralla y la sede de Galley-La.
  * PUERTAS de los astilleros: dos torres numeradas, arco de piedra y hojas de madera abiertas.
  * TREN MARINO: estacion en la explanada de llegada y via recta sobre arcos hacia el mar.

Rendimiento: toda la geometria se agrupa por material (un objeto por material y etapa).
Robustez: cada etapa se ejecuta aislada; si una falla se avisa por consola y el resto se construye.
Uso: Run Script. Cambia CENTRO / ESCALA en la configuracion. El dique 1 mira al hub.

Marcadores (Empties, con propiedades): SPAWN_Jugador, ZONA_Segura, NPC_Misiones / NPC_Mision2 / NPC_Mision3
(nivel_req), NPC_Teletransporte, NPC_Raza, PRUEBA_Raza_Inicio, BOSS_Arena / BOSS_Entrada / BOSS_Camara,
MOB_Nivel1_Zona*, MOB_Nivel2_Zona*, RETO_Inicio / RETO_Check* / RETO_PiezaPuzzle, FLECHA_Destino,
SECRET_Compuerta / SECRET_Cofre_Viaducto / SECRET_Cofre_Muralla, SPAWN_Barco, ESTACION_Tren, HITO_SedeGalleyLa.
"""
import math
import random
from contextlib import contextmanager

import bpy

try:
    import bmesh
except ImportError:  # fuera de Blender
    bmesh = None

PI = math.pi
TAU = 2 * math.pi


# --------------------------------------------------------------------------
# UTILIDADES
# --------------------------------------------------------------------------
def _lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _hex(h):
    h = h.lstrip("#")
    return tuple(_lin(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4))


def ang_diff(a, b):
    return abs((a - b + PI) % TAU - PI)


def pol(r, a):
    return (r * math.cos(a), r * math.sin(a))


def rot2(x, y, a):
    c, s = math.cos(a), math.sin(a)
    return (x * c - y * s, x * s + y * c)


def lerp(a, b, t):
    return a + (b - a) * t


# --------------------------------------------------------------------------
# NUCLEO: constructor de mallas low-poly agrupadas por material
# --------------------------------------------------------------------------
ROUGH = {"agua": 0.12, "cascada": 0.05, "cristal": 0.04, "marfil": 0.7, "dorado": 0.3, "metal": 0.5, "bronce": 0.4}


def ambiente(coll):
    """Sol y cielo para que las capturas se vean bien (solo si no existen)."""
    try:
        if not bpy.data.objects.get("Astilleros_Sol"):
            sol = bpy.data.lights.new("Astilleros_Sol", "SUN")
            sol.energy = 3.2
            o = bpy.data.objects.new("Astilleros_Sol", sol)
            o.rotation_euler = (math.radians(52), 0.0, math.radians(35))
            coll.objects.link(o)
        if bpy.context.scene.world is None:
            w = bpy.data.worlds.new("Astilleros_Cielo")
            w.use_nodes = True
            bg = w.node_tree.nodes.get("Background")
            if bg:
                bg.inputs[0].default_value = (0.42, 0.68, 1.0, 1.0)
                bg.inputs[1].default_value = 1.1
            bpy.context.scene.world = w
    except Exception:
        pass


class Constructor:
    """Acumula geometria por material y la vuelca a Blender con commit()."""

    def __init__(self, nombre, centro, yaw, paleta, seed):
        self.nombre = nombre
        self.pal = paleta
        self.rng = random.Random(seed)
        self.cache = {}
        self.grupos = {}
        self.n_obj = 0
        viejo = bpy.data.collections.get(nombre)
        if viejo:
            for o in list(viejo.objects):
                bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.collections.remove(viejo)
        for coleccion in (bpy.data.meshes, bpy.data.materials):
            for item in list(coleccion):
                if item.name.startswith(nombre + "_") and getattr(item, "users", 0) == 0:
                    try:
                        coleccion.remove(item)
                    except Exception:
                        pass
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
                bsdf.inputs["Roughness"].default_value = ROUGH.get(clave, 0.9)
                if emit:
                    bsdf.inputs["Emission Color"].default_value = (r, g, b, 1)
                    bsdf.inputs["Emission Strength"].default_value = emit
                if alpha < 1:
                    bsdf.inputs["Alpha"].default_value = alpha
                    for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
                        try:
                            setattr(m, attr, val)
                            break
                        except Exception:
                            continue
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
        k = self.S
        x, y, z = x * k, y * k, z * k
        fx, fy, fz, frz = self.stack[0]
        c, s = math.cos(frz), math.sin(frz)
        return (x * c - y * s + fx, x * s + y * c + fy, z + fz)

    def _xf(self, verts, loc=(0, 0, 0), rz=0.0, rx=0.0, ry=0.0):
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

    def _push(self, mat, verts, caras):
        g = self.grupos.setdefault(mat, [[], []])
        off = len(g[0])
        g[0].extend(verts)
        g[1].extend([tuple(off + i for i in c) for c in caras])

    # ---- volcado a Blender ----
    def commit(self, etiqueta):
        hechos = []
        for mat, (verts, caras) in self.grupos.items():
            if not caras:
                continue
            nombre = f"{self.nombre}_{etiqueta}_{mat}"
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
            hechos.append(ob)
            self.n_obj += 1
        self.grupos = {}
        return hechos

    # ---- primitivas ----
    def box(self, sx, sy, sz, loc, mat, rz=0.0, rx=0.0, ry=0.0, c=False):
        z0 = -sz / 2 if c else 0.0
        v = []
        for z in (z0, z0 + sz):
            for x, y in ((-sx / 2, -sy / 2), (sx / 2, -sy / 2), (sx / 2, sy / 2), (-sx / 2, sy / 2)):
                v.append((x, y, z))
        f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        self._push(mat, self._xf(v, loc, rz, rx, ry), f)

    def cyl(self, rb, rt, h, loc, mat, n=12, rz=0.0, rx=0.0, ry=0.0):
        v = [(rb * math.cos(TAU * i / n), rb * math.sin(TAU * i / n), 0.0) for i in range(n)]
        f = [tuple(reversed(range(n)))]
        if rt > 0:
            v += [(rt * math.cos(TAU * i / n), rt * math.sin(TAU * i / n), h) for i in range(n)]
            f.append(tuple(range(n, 2 * n)))
            f += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        else:
            v.append((0.0, 0.0, h))
            f += [(i, (i + 1) % n, n) for i in range(n)]
        self._push(mat, self._xf(v, loc, rz, rx, ry), f)

    def hip(self, w, d, h, loc, mat, rz=0.0, tope=0.0):
        """Piramide truncada rectangular (tejado a cuatro aguas)."""
        a, b = w / 2, d / 2
        if tope <= 1e-4:
            v = [(-a, -b, 0), (a, -b, 0), (a, b, 0), (-a, b, 0), (0, 0, h)]
            f = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (3, 2, 1, 0)]
            self._push(mat, self._xf(v, loc, rz), f)
            return
        ta, tb = a * tope, b * tope
        v = [(-a, -b, 0), (a, -b, 0), (a, b, 0), (-a, b, 0),
             (-ta, -tb, h), (ta, -tb, h), (ta, tb, h), (-ta, tb, h)]
        f = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)]
        self._push(mat, self._xf(v, loc, rz), f)

    def gable(self, w, d, h, loc, mat, rz=0.0):
        v = [(-w / 2, -d / 2, 0), (w / 2, -d / 2, 0), (w / 2, d / 2, 0), (-w / 2, d / 2, 0),
             (0, -d / 2, h), (0, d / 2, h)]
        f = [(0, 3, 2, 1), (0, 4, 5, 3), (1, 2, 5, 4), (0, 1, 4), (3, 5, 2)]
        self._push(mat, self._xf(v, loc, rz), f)

    def prisma(self, pts, h, loc, mat, rz=0.0, z0=0.0):
        """Extruye un poligono (lista de (x,y)) de z0 a z0+h."""
        n = len(pts)
        v = [(x, y, z0) for x, y in pts] + [(x, y, z0 + h) for x, y in pts]
        f = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
        f += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        self._push(mat, self._xf(v, loc, rz), f)

    def lathe(self, perfil, loc, mat, n=16, rz=0.0, rx=0.0, ry=0.0, base=False):
        """Revoluciona una lista [(r, z), ...] (de abajo a arriba)."""
        v, anillos = [], []
        for r, z in perfil:
            if r < 1e-6:
                anillos.append(("p", len(v)))
                v.append((0.0, 0.0, z))
            else:
                anillos.append(("r", len(v)))
                v += [(r * math.cos(TAU * i / n), r * math.sin(TAU * i / n), z) for i in range(n)]
        f = []
        for (ta, ia), (tb, ib) in zip(anillos, anillos[1:]):
            if ta == "r" and tb == "r":
                f += [(ia + i, ia + (i + 1) % n, ib + (i + 1) % n, ib + i) for i in range(n)]
            elif ta == "r":
                f += [(ia + i, ia + (i + 1) % n, ib) for i in range(n)]
            elif tb == "r":
                f += [(ia, ib + (i + 1) % n, ib + i) for i in range(n)]
        if base and anillos[0][0] == "r":
            f.append(tuple(reversed(range(anillos[0][1], anillos[0][1] + n))))
        self._push(mat, self._xf(v, loc, rz, rx, ry), f)

    def esfera(self, r, loc, mat, n=10, achatar=1.0):
        perfil = [(0.0, -r * achatar)]
        m = max(3, n // 2)
        for k in range(1, m):
            t = -PI / 2 + PI * k / m
            perfil.append((r * math.cos(t), r * math.sin(t) * achatar))
        perfil.append((0.0, r * achatar))
        self.lathe(perfil, loc, mat, n=n)

    def beam(self, p0, p1, grosor, mat):
        """Viga de seccion cuadrada entre dos puntos locales."""
        dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        L = math.sqrt(dx * dx + dy * dy + dz * dz)
        if L < 1e-5:
            return
        ax = (dx / L, dy / L, dz / L)
        ref = (0.0, 0.0, 1.0) if abs(ax[2]) < 0.92 else (0.0, 1.0, 0.0)
        ux, uy, uz = (ax[1] * ref[2] - ax[2] * ref[1], ax[2] * ref[0] - ax[0] * ref[2],
                      ax[0] * ref[1] - ax[1] * ref[0])
        ul = math.sqrt(ux * ux + uy * uy + uz * uz)
        u = (ux / ul, uy / ul, uz / ul)
        w = (ax[1] * u[2] - ax[2] * u[1], ax[2] * u[0] - ax[0] * u[2], ax[0] * u[1] - ax[1] * u[0])
        h = grosor * 0.5
        v = []
        for p in (p0, p1):
            for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                v.append((p[0] + h * (su * u[0] + sv * w[0]), p[1] + h * (su * u[1] + sv * w[1]),
                          p[2] + h * (su * u[2] + sv * w[2])))
        f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        self._push(mat, self._xf(v), f)

    def sector(self, r0, r1, a0, a1, z0, h, mat, top=None, paso=PI / 40):
        """Sector anular. Lados y fondo con 'mat'; tapa superior con 'top'. r0 ~ 0 = sector pleno (abanico)."""
        completo = abs(a1 - a0) >= TAU - 1e-6
        pleno = r0 < 1e-3
        m = max(2, int(math.ceil(abs(a1 - a0) / paso)))
        z1 = z0 + h
        angs = [a0 + (a1 - a0) * k / m for k in range(m + 1)]
        cs = [(math.cos(a), math.sin(a)) for a in angs]
        v, f = [], []
        for (c, s_) in cs:
            v += [(r1 * c, r1 * s_, z0), (r1 * c, r1 * s_, z1), (r0 * c, r0 * s_, z0), (r0 * c, r0 * s_, z1)]
        for k in range(m):
            p, q = 4 * k, 4 * (k + 1)
            f.append((p, q, q + 1, p + 1))
            if not pleno:
                f.append((p + 2, p + 3, q + 3, q + 2))
        if not completo:
            f += [(0, 1, 3, 2), (4 * m, 4 * m + 2, 4 * m + 3, 4 * m + 1)] if not pleno else \
                 [(0, 1, 3), (4 * m, 4 * m + 3, 4 * m + 1)]
        self._push(mat, self._xf(v), f)
        tm = top or mat
        v, f = [], []
        if pleno:
            v.append((0.0, 0.0, z1))
            for (c, s_) in cs[:-1] if completo else cs:
                v.append((r1 * c, r1 * s_, z1))
            n = len(v) - 1
            for k in range(n if completo else n - 1):
                f.append((0, 1 + k, 1 + (k + 1) % n))
        else:
            for (c, s_) in cs:
                v += [(r1 * c, r1 * s_, z1), (r0 * c, r0 * s_, z1)]
            for k in range(m):
                p = 2 * k
                f.append((p, p + 2, p + 3, p + 1))
        self._push(tm, self._xf(v), f)

    def disco(self, r, z0, h, mat, n=48, top=None):
        self.sector(0.0, r, 0.0, TAU, z0, h, mat, top, paso=TAU / n)

    def loft(self, secciones, mat, cerrar=True, tapas=True, mats=None, loc=(0, 0, 0), rz=0.0):
        """Une secciones (listas de puntos 3D) con quads. 'mats' = material por arista."""
        n = len(secciones[0])
        v = [p for s in secciones for p in s]
        aristas = n if cerrar else n - 1
        por_mat = {}
        for i in range(len(secciones) - 1):
            for j in range(aristas):
                j2 = (j + 1) % n
                q = (i * n + j, i * n + j2, (i + 1) * n + j2, (i + 1) * n + j)
                por_mat.setdefault(mats[j] if mats else mat, []).append(q)
        if tapas and cerrar:
            por_mat.setdefault(mat if not mats else mats[0], []).extend(
                [tuple(reversed(range(n))), tuple(range((len(secciones) - 1) * n, len(secciones) * n))])
        w = self._xf(v, loc, rz)
        for m_, caras in por_mat.items():
            self._push(m_, w, caras)

    def superficie(self, fn, nu, nv, loc, mat, rz=0.0, rx=0.0, ry=0.0):
        """Superficie parametrica fn(u, v)->(x, y, z) con u,v en [0,1]."""
        v = [fn(i / nu, j / nv) for i in range(nu + 1) for j in range(nv + 1)]
        f = [(i * (nv + 1) + j, (i + 1) * (nv + 1) + j, (i + 1) * (nv + 1) + j + 1, i * (nv + 1) + j + 1)
             for i in range(nu) for j in range(nv)]
        self._push(mat, self._xf(v, loc, rz, rx, ry), f)

    def tag(self, nombre, loc, radio, **props):
        o = bpy.data.objects.new(nombre, None)
        o.empty_display_type = "SPHERE"
        o.empty_display_size = radio * self.S
        o.location = self._mundo(loc)
        o["radio"] = radio * self.S
        for k, v in props.items():
            o[k] = v
        self.coll.objects.link(o)
        return o


# --------------------------------------------------------------------------
# CONFIGURACION DE LA ISLA
# --------------------------------------------------------------------------
ESCALA = 3.4                   # 1 unidad local = 3.4 studs
CENTRO = (450.0, -260.0)
HUB = (0.0, 0.0)
G = 3.0                        # nivel de calle exterior
AGUA_Z = 0.8                   # superficie del agua
R_ISLA = 80.0                  # muralla exterior
R_TAMBOR = 29.0                # tambor central (Aqua Laguna)
R_CANAL_EXT = 34.0             # foso anular: 29 -> 34
R_PLAZA = 41.0                 # anillo de plaza: 34 -> 41
SH = 3.0                       # desplazamiento radial de la ciudad respecto al diseno base
Z_PLAZA = G + 12.0             # anillo de plaza
Z_RIM = Z_PLAZA + 6.0          # borde del tambor (paseo sobre las cascadas)
DZ = Z_RIM + 8.0               # meseta del tambor: estanque y fuente
RIM_W = 3.0                    # anchura del paseo del borde
R_MESETA = R_TAMBOR - RIM_W - 9.0   # radio de la meseta (3 gradas de 3 u)
PLAZA_R = 70.5 + SH            # centro de las plazas de distrito (sobre cada avenida)
# Terrazas de la colina: (radio interior, radio exterior, altura de calle). Sube hacia el centro.
NIVELES = ((R_PLAZA, 45.1 + SH, G + 9.0), (45.1 + SH, 51.6 + SH, G + 6.0),
           (51.6 + SH, 60.7 + SH, G + 3.0), (60.7 + SH, R_ISLA + .6, G))

BAHIAS = [math.radians(a) for a in (-90, 30, 150)]       # astilleros 1, 2, 3
MEDIO = math.radians(13)                                  # semiancho angular de cada dique
CENTROS = [math.radians(a) for a in (-30, 90, 210)]       # avenidas = puentes al tambor
OFF_CANAL = math.radians(22)                              # canales secundarios a +-22 deg
MEDIO_CANAL = math.radians(4.6)
FILAS = tuple(r + SH for r in (41.8, 48.6, 57.4, 64.0, 70.2))                    # radios de las filas de casas
PROF_FILA = 3.8
GAP_MIN = 2.0                  # callejon minimo entre casas de una fila (en unidades locales)
AVE_W = 8.0                    # ancho de las avenidas
ALTURAS = ((13, 20), (11, 17), (10, 15), (8, 13), (6, 10))
PUENTES_SEC = (53.4 + SH, 74.4 + SH)                                # radios de los puentes sobre canales
ARBOLES = False                                           # sin jardines ni arboles en la ciudad
MAR_VISIBLE = False                                       # True = anade un disco de mar de referencia

PAL = {
    "roca": ("#7d8a96", 0, 1), "roca_osc": ("#5f6b78", 0, 1),
    "piedra": ("#d9cdb9", 0, 1), "piedra_b": ("#c8bba6", 0, 1), "piedra_c": ("#e6dcca", 0, 1),
    "piedra_osc": ("#a99d8b", 0, 1), "piedra_seca": ("#8f8778", 0, 1),
    "muelle": ("#d3c6aa", 0, 1), "calle": ("#cbbb9c", 0, 1),
    "adoquin": ("#b9a98c", 0, 1), "adoquin_c": ("#e2d6bc", 0, 1),
    "marfil": ("#f6eedc", 0.1, 1), "blanca": ("#f1ede4", 0, 1), "arena": ("#e3cf9c", 0, 1),
    "agua": ("#2e92e3", 0, 1), "espuma": ("#e6f5ff", 0.3, 1),
    "cascada": ("#bdeeff", 1.2, .85), "cristal": ("#8fe3ff", 1.8, .8),
    "teja": ("#b8352c", 0, 1), "teja_osc": ("#86231f", 0, 1), "teja_c": ("#d4503c", 0, 1),
    "naranja": ("#da7a3a", 0, 1), "naranja_osc": ("#b25a28", 0, 1),
    "madera": ("#7a4e2d", 0, 1), "madera_c": ("#b0814f", 0, 1),
    "hierro": ("#2d3238", 0, 1), "metal": ("#5c6670", 0, 1), "oscuro": ("#262c38", 0, 1),
    "bronce": ("#b97945", 0.25, 1), "dorado": ("#ffd04a", .6, 1), "luz": ("#ffd88a", 4, 1),
    "vidrio": ("#33496d", 0, 1), "azul": ("#2f6fd6", 0, 1), "azul_noche": ("#20395f", 0.1, 1),
    "celeste": ("#9fd3ee", 0, 1), "turquesa": ("#32c6c3", 0.7, 1),
    "toldo_a": ("#c0392b", 0, 1), "toldo_b": ("#f2e6c9", 0, 1), "toldo_c": ("#2f6fd6", 0, 1),
    "verde": ("#5d8f4a", 0, 1), "verde_osc": ("#3f6e3a", 0, 1),
    "vela": ("#f4efe2", 0, 1), "vela_roja": ("#c9483c", 0, 1), "casco": ("#6b4a33", 0, 1),
    "casco_banda": ("#d9a93a", 0, 1), "cubierta": ("#a9824f", 0, 1),
    "runa": ("#4fc3ff", 5, 1), "tela_roja": ("#c84c45", 0.15, 1),
    "rojo": ("#d94a4a", 0, 1), "amarillo": ("#f2c94c", 0, 1),
    "gente_a": ("#d8584a", 0, 1), "gente_b": ("#e8c14a", 0, 1), "gente_c": ("#4a7fd6", 0, 1),
    "gente_d": ("#f1ede4", 0, 1), "gente_e": ("#5aa469", 0, 1), "grada": ("#cfc3ae", 0, 1),
    "mar": ("#2a86d8", 0, 1),
}


def nivel(r):
    """Altura de la calle a radio r (terrazas de la colina)."""
    if r < R_PLAZA:
        return Z_PLAZA
    for r0, r1, z in NIVELES:
        if r < r1:
            return z
    return G


def agua_top(r):
    """Superficie del agua de los canales secundarios a radio r (escalonada, con cascadas)."""
    return nivel(r) - 2.2


# --------------------------------------------------------------------------
# PIEZAS BASICAS
# --------------------------------------------------------------------------
def vault(b, ancho, largo, flecha, loc, mat="teja", rz=0.0, n=10, aros=True):
    """Boveda de canon (tejado rojo de las referencias). Eje a lo largo de y.
    Las dos cabeceras llevan arcos concentricos mas oscuros."""
    v, f = [], []
    for y in (-largo / 2, largo / 2):
        for k in range(n + 1):
            t = PI * k / n
            v.append((ancho / 2 * math.cos(t), y, flecha * math.sin(t)))
    m = n + 1
    for k in range(n):
        f.append((k, k + 1, m + k + 1, m + k))
    f.append(tuple(range(m)))
    f.append(tuple(reversed(range(m, 2 * m))))
    f.append((m - 1, 0, m, 2 * m - 1))
    b._push(mat, b._xf(v, loc, rz), f)
    if not aros:
        return
    # arcos concentricos en las cabeceras
    for end in (-1, 1):
        y = end * (largo / 2 + 0.04)
        for s0, s1 in ((0.86, 0.78), (0.64, 0.56), (0.42, 0.34)):
            vv, ff = [], []
            for k in range(n + 1):
                t = PI * k / n
                for s in (s0, s1):
                    vv.append((ancho / 2 * s * math.cos(t), y, flecha * s * math.sin(t)))
            for k in range(n):
                ff.append((2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1))
            b._push("teja_osc", b._xf(vv, loc, rz), ff)


def cupula(b, r, loc, mat="naranja", punta="dorado", n=10, achatar=1.0):
    perfil = [(r, 0.0)]
    for k in range(1, 6):
        t = PI / 2 * k / 6
        perfil.append((r * math.cos(t), r * math.sin(t) * achatar))
    perfil.append((0.0, r * achatar))
    b.lathe(perfil, loc, mat, n=n)
    b.cyl(r * 0.07, 0.0, r * 0.9, (loc[0], loc[1], loc[2] + r * achatar - 0.05), punta, n=5)


def numero(b, digito, loc, escala, mat_seg, mat_fondo, rz=0.0):
    """Digito de siete segmentos sobre una placa (mira hacia +y local)."""
    seg = {0: "abcdef", 1: "bc", 2: "abged", 3: "abgcd", 4: "fgbc", 5: "afgcd", 6: "afgedc",
           7: "abc", 8: "abcdefg", 9: "abcdfg"}[digito]
    s = escala
    with b.en(loc[0], loc[1], loc[2], rz):
        b.box(1.5 * s, 0.3 * s, 2.4 * s, (0, 0, 0), mat_fondo, c=True)
        pos = {"a": (0, .95, .85, .18), "g": (0, 0, .85, .18), "d": (0, -.95, .85, .18),
               "b": (.5, .47, .18, .85), "c": (.5, -.47, .18, .85),
               "f": (-.5, .47, .18, .85), "e": (-.5, -.47, .18, .85)}
        for k in seg:
            x, z, sw, sh = pos[k]
            b.box(sw * s, 0.25 * s, sh * s, (x * s, 0.2 * s, z * s), mat_seg, c=True)


def farol(b, x, y, z, alto=5.2):
    """Farola de poste de hierro con globo de cristal (como en las referencias)."""
    b.cyl(.6, .45, .7, (x, y, z), "piedra_osc", n=6)
    b.cyl(.2, .15, alto, (x, y, z + .6), "hierro", n=6)
    b.cyl(.45, .3, .35, (x, y, z + alto + .5), "hierro", n=6)
    b.esfera(.62, (x, y, z + alto + 1.2), "luz", n=8)
    b.cyl(.55, 0.0, .55, (x, y, z + alto + 1.75), "hierro", n=6)


def noray(b, x, y, z, rz=0.0):
    b.cyl(.34, .3, 1.0, (x, y, z), "hierro", n=6)
    b.cyl(.5, .42, .22, (x, y, z + 1.0), "hierro", n=6)


def arbol(b, x, y, z, rng, s=1.0, forzar=False):
    if not (ARBOLES or forzar):
        return
    b.cyl(.35 * s, .25 * s, 2.6 * s, (x, y, z), "madera", n=6)
    for dz, r in ((2.0, 2.0), (3.4, 1.55), (4.5, 1.0)):
        b.esfera(r * s, (x + rng.uniform(-.2, .2), y + rng.uniform(-.2, .2), z + dz * s + r * .55 * s),
                 "verde" if rng.random() < .6 else "verde_osc", n=8, achatar=.85)


def puesto(b, x, y, z, rz, color):
    with b.en(x, y, z, rz):
        b.box(3.2, 1.6, 1.2, (0, 0, 0), "madera_c")
        for sx in (-1, 1):
            b.cyl(.15, .15, 3.0, (sx * 1.7, 0, 0), "madera", n=5)
        for k in range(4):
            b.box(.95, 2.8, .12, (-1.5 + k * 1.0, 0, 2.85 - .1), "toldo_a" if (k + color) % 2 else "toldo_b",
                  rx=.12)
        b.box(.8, .5, .45, (-.8, 0, 1.2), "amarillo")
        b.box(.8, .5, .45, (.8, 0, 1.2), "rojo")


# --------------------------------------------------------------------------
# CASAS: fachada de piedra con ventanas de marco, balcones, toldo y boveda roja
# --------------------------------------------------------------------------
def fachada(b, ancho, alto, prof, rng, estilo, puerta):
    """Decora la cara +y (plano y=prof/2). Se llama dentro de un frame rotado."""
    nf = max(2, int(alto // 3.4))
    fh = alto / nf
    cols = max(1, int(ancho // 2.7))
    sp = ancho / cols
    yf = prof / 2
    arco = estilo["arco"]
    for fl in range(nf):
        for c in range(cols):
            x = -ancho / 2 + (c + .5) * sp
            if fl == 0 and puerta and c == cols // 2:
                # puerta con arco y toldo
                b.box(1.7, .3, 2.5, (x, yf + .05, 0), "madera")
                b.cyl(.85, .85, .3, (x, yf + .05, 2.5), "madera", n=10, rx=-PI / 2)
                b.esfera(.28, (x - 1.35, yf + .45, 2.9), "luz", n=6)
                b.esfera(.28, (x + 1.35, yf + .45, 2.9), "luz", n=6)
                if rng.random() < .5:      # letrero de tienda colgante
                    b.beam((x + 1.2, yf, 4.4), (x + 2.6, yf + 1.5, 4.4), .12, "hierro")
                    b.box(.14, 1.5, 1.1, (x + 2.6, yf + 1.5, 3.4), rng.choice(["madera_c", "azul", "teja_c"]))
                    b.esfera(.25, (x + 2.65, yf + 1.5, 3.9), "dorado", n=5)
                b.box(2.3, .22, 3.5, (x, yf + .02, 0), "marfil")
                for k in range(3):
                    b.box(.8, 1.9, .1, (x - .8 + k * .8, yf + 1.0, 3.6),
                          estilo["toldo_a"] if k % 2 == 0 else "toldo_b", rx=.35)
                continue
            z = fl * fh + (1.0 if fl == 0 else .9)
            lit = "luz" if rng.random() < .45 else "vidrio"
            b.box(1.55, .26, 2.15 if arco else 2.4, (x, yf + .02, z), "marfil")
            b.box(1.1, .32, 1.7 if arco else 2.0, (x, yf + .05, z + .25), lit)
            if arco:
                b.cyl(.78, .78, .26, (x, yf + .02, z + 2.15 - .35), "marfil", n=8, rx=-PI / 2)
                b.cyl(.55, .55, .32, (x, yf + .05, z + 1.95 - .05), lit, n=8, rx=-PI / 2)
            if estilo["frontones"] and fl >= 1:
                b.gable(2.0, .5, .75, (x, yf + .1, z + (2.15 if arco else 2.4) + .35), "piedra_c")
                b.box(1.7, .3, .22, (x, yf + .08, z - .22), "piedra_c")
            if estilo["postigos"]:
                for sx in (-1, 1):
                    b.box(.42, .2, 1.9, (x + sx * .95, yf + .05, z + .1), estilo["postigo_mat"])
            if fl >= 1 and rng.random() < estilo["balcon"] and c % 2 == 0:
                b.box(2.4, 1.1, .22, (x, yf + .55, z - .2), "piedra_c")
                b.box(2.4, .12, .75, (x, yf + 1.05, z), "hierro")
                for sx in (-1, 1):
                    b.box(.12, 1.0, .75, (x + sx * 1.15, yf + .55, z), "hierro")
    # cornisas
    b.box(ancho + .2, .45, .22, (0, yf + .1, fh * 1.0 - .05), "piedra_c")
    b.box(ancho + .5, .65, .5, (0, yf + .15, alto - .5), "marfil")


def casa(b, w, d, h, rng, fila, plazo_torre=False):
    cuerpo = rng.choice(["piedra", "piedra", "piedra_b", "piedra_c", "blanca"])
    estilo = {"arco": rng.random() < .6, "postigos": rng.random() < .4,
              "postigo_mat": rng.choice(["madera", "azul", "teja_osc"]),
              "balcon": .35 if h > 9 else .15, "toldo_a": rng.choice(["toldo_a", "toldo_c"]),
              "frontones": rng.random() < .4}
    b.box(w, d, h, (0, 0, 0), cuerpo)
    b.box(w + .35, d + .35, 1.0, (0, 0, 0), "piedra_osc")
    # esquinas reforzadas (contrafuertes)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box(.75, .75, h - .4, (sx * (w / 2 - .1), sy * (d / 2 - .1), 0), "piedra_c")
    # 4 caras decoradas
    with b.en(0, 0, 0, 0):
        fachada(b, w - 1.0, h - 1.0, d, rng, estilo, puerta=(fila % 2 == 0))
    with b.en(0, 0, 0, PI):
        fachada(b, w - 1.0, h - 1.0, d, rng, estilo, puerta=(fila % 2 == 1))
    for rz in (-PI / 2, PI / 2):
        with b.en(0, 0, 0, rz):
            fachada(b, d - 1.0, h - 1.0, w, rng, estilo, puerta=False)
    if rng.random() < .2 and w >= 5.4:   # soportal: columnas y cornisa en planta baja
        for k in range(4):
            xx = -w / 2 + .9 + k * (w - 1.8) / 3
            b.cyl(.3, .26, 3.3, (xx, d / 2 + 1.15, 0.9), "marfil", n=6)
        b.box(w + .2, 1.5, .4, (0, d / 2 + .75, 4.2), "piedra_c")
        b.box(w - .6, 1.5, .15, (0, d / 2 + .75, .75), "adoquin_c")
    # tejado
    t = rng.random()
    if t < .56:       # boveda roja, eje radial o tangencial
        if rng.random() < .65:
            vault(b, w + .9, d + .9, (w + .9) * .40, (0, 0, h), "teja_c" if rng.random() < .3 else "teja")
        else:
            vault(b, d + .9, w + .9, (d + .9) * .40, (0, 0, h), "teja", rz=PI / 2)
    elif t < .80:     # tejado naranja a cuatro aguas con cupula
        b.hip(w + .9, d + .9, 2.6, (0, 0, h), "naranja", tope=.3)
        b.box(w * .5, d * .5, .5, (0, 0, h + 2.55), "naranja_osc")
        cupula(b, min(w, d) * .24, (0, 0, h + 3.0), "naranja_osc", "dorado")
    elif t < .92:     # a dos aguas rojo
        b.gable(d + .9, w + .9, 3.0, (0, 0, h), "teja", rz=PI / 2)
    else:             # azotea con casetilla y pergola
        b.box(w + .5, d + .5, .5, (0, 0, h), "marfil")
        b.box(w * .45, d * .45, 2.4, (w * .15, -d * .1, h + .5), "piedra_c")
        vault(b, w * .45 + .6, d * .45 + .6, 1.2, (w * .15, -d * .1, h + 2.9), "teja")
    if rng.random() < .5:           # bajante de hierro en una esquina
        sx = rng.choice([-1, 1])
        b.cyl(.13, .13, h - .5, (sx * (w / 2 + .15), d / 2 + .15, 1.0), "hierro", n=5)
        b.cyl(.2, .2, .35, (sx * (w / 2 + .15), d / 2 + .15, h - .7), "hierro", n=5)
    if rng.random() < .55:
        cx = rng.choice([-1, 1]) * w * .3
        b.box(.9, .9, 2.2, (cx, -d * .22, h + 0.2), "piedra_b")
        b.box(1.15, 1.15, .25, (cx, -d * .22, h + 2.4), "piedra_osc")
        if rng.random() < .45:      # humo
            for j in range(3):
                b.esfera(.4 + .22 * j, (cx + .35 * j, -d * .22 + .25 * j, h + 3.3 + j * 1.0), "blanca", n=6)
    if rng.random() < .22:   # mastil con banderin
        b.cyl(.09, .07, 4.0, (w * .3, d * .2, h + .3), "madera", n=5)
        b.box(1.4, .08, .8, (w * .3 + .75, d * .2, h + 3.0), rng.choice(["rojo", "amarillo", "azul"]))


# --------------------------------------------------------------------------
# PUENTES
# --------------------------------------------------------------------------
def puente_arco(b, loc, rz, largo, ancho, flecha, peaje=False, espesor=4.2):
    """Puente de piedra en arco tipo Rialto. Eje a lo largo de y local; loc.z = nivel del paso en los extremos."""
    N = 18
    hw = ancho / 2
    with b.en(loc[0], loc[1], loc[2], rz):
        secs, tops = [], []
        for i in range(N + 1):
            t = -1 + 2 * i / N
            y = t * largo / 2
            zt = flecha * (1 - t * t)
            th = 0.9 + espesor * t * t
            secs.append([(-hw, y, zt), (hw, y, zt), (hw, y, zt - th), (-hw, y, zt - th)])
            tops.append((y, zt))
        b.loft(secs, "piedra_b", cerrar=True, tapas=True, mats=["adoquin_c", "piedra_b", "piedra_osc", "piedra_b"])
        # anillo de dovelas visible en la boca del arco (franja clara en los dos costados)
        for sx in (-1, 1):
            ss = []
            for i in range(N + 1):
                t = -1 + 2 * i / N
                y = t * largo / 2
                zt = flecha * (1 - t * t)
                th = 0.9 + espesor * t * t
                x = sx * (hw + .06)
                ss.append([(x, y, zt - th + .55), (x, y, zt - th)])
            b.loft(ss, "marfil", cerrar=False, tapas=False)
        # balaustrada
        for sx in (-1, 1):
            ss = []
            for i in range(N + 1):
                t = -1 + 2 * i / N
                y = t * largo / 2
                zt = flecha * (1 - t * t)
                x0 = sx * (hw - .28)
                ss.append([(x0 - .28, y, zt), (x0 + .28, y, zt), (x0 + .28, y, zt + 1.15), (x0 - .28, y, zt + 1.15)])
            b.loft(ss, "marfil", cerrar=True, tapas=True)
            for i in range(0, N + 1, 3):
                y, zt = tops[i]
                b.box(.85, .85, 1.7, (sx * (hw - .28), y, zt), "piedra_c")
        farol(b, hw - .1, -largo / 2 + .8, 0, 4.4)
        farol(b, -hw + .1, largo / 2 - .8, 0, 4.4)
        if peaje:
            zc = flecha
            ow = ancho + 1.4
            for sx in (-1, 1):
                b.box(1.25, 5.4, 5.2, (sx * (hw - .35), 0, zc), "piedra")
                b.box(1.3, .3, 2.2, (sx * (hw - .35), 2.8, zc + 1.8), "vidrio")
                b.box(1.3, .3, 2.2, (sx * (hw - .35), -2.8, zc + 1.8), "vidrio")
            b.box(ow, 5.6, 1.3, (0, 0, zc + 4.4), "piedra_c")
            b.box(ow - 1.0, 5.7, 1.4, (0, 0, zc + 4.7), "marfil")
            vault(b, ow + .8, 6.2, (ow + .8) * .42, (0, 0, zc + 5.7), "teja")
            b.cyl(.9, .9, .3, (0, 3.0, zc + 5.0), "dorado", n=12, rx=-PI / 2)
            b.cyl(.9, .9, .3, (0, -3.0, zc + 5.0), "dorado", n=12, rx=PI / 2)


def puente_escalinata(b, loc, rz, largo, ancho, z_alto):
    """Puente-escalinata: sube desde y=+largo/2 (z=0) hasta y=-largo/2 (z=z_alto)."""
    hw = ancho / 2
    N = 16
    with b.en(loc[0], loc[1], loc[2], rz):
        secs = []
        for i in range(N + 1):
            t = i / N                      # 0 en +y (bajo) -> 1 en -y (alto)
            y = (0.5 - t) * largo
            z = z_alto * t
            secs.append([(-hw, y, z - .25), (hw, y, z - .25), (hw, y, z - 2.2), (-hw, y, z - 2.2)])
        b.loft(secs, "piedra_b", cerrar=True, tapas=True, mats=["piedra_b", "piedra_b", "piedra_osc", "piedra_b"])
        peldanos = 18
        for i in range(peldanos):
            t = (i + .5) / peldanos
            y = (0.5 - t) * largo
            z = z_alto * t
            b.box(ancho, largo / peldanos + .05, z_alto / peldanos + .2, (0, y, z - z_alto / peldanos), "adoquin_c")
        for sx in (-1, 1):
            ss = []
            for i in range(N + 1):
                t = i / N
                y = (0.5 - t) * largo
                z = z_alto * t
                x0 = sx * (hw - .3)
                ss.append([(x0 - .3, y, z - .4), (x0 + .3, y, z - .4), (x0 + .3, y, z + 1.2), (x0 - .3, y, z + 1.2)])
            b.loft(ss, "marfil", cerrar=True, tapas=True)
            farol(b, sx * (hw - .3), largo / 2 - .5, 0, 4.6)
            farol(b, sx * (hw - .3), -largo / 2 + .5, z_alto, 4.6)


# --------------------------------------------------------------------------
# BARCOS (casco por secciones, velas curvas, jarcia)
# --------------------------------------------------------------------------
def perfil_casco(t, L, w, h):
    """Seccion transversal del casco en t in [0,1] (popa -> proa): lista de (x, z) y la posicion y."""
    if t < 0.55:
        bw = w / 2 * (0.78 + 0.22 * min(1.0, t / 0.3))
    else:
        bw = w / 2 * max(0.07, 1 - ((t - 0.55) / 0.45) ** 2.2)
    zd = 0.12 * h * t ** 3 + 0.2 * h * (1 - t) ** 2
    kd = 1 - 0.55 * ((2 * t - 1) ** 4)
    izq = [(-bw, zd), (-bw * .98, zd - .28 * h * kd), (-bw * .78, zd - .65 * h * kd),
           (-bw * .35, zd - .92 * h * kd)]
    pts = izq + [(0.0, zd - h * kd)] + [(-x, z) for x, z in reversed(izq)]
    return -L / 2 + t * L, pts, bw, zd


def casco_loft(b, L, w, h, N=11, t_max=1.0, mat="casco", banda="casco_banda"):
    secs, cub = [], []
    for i in range(N + 1):
        t = t_max * i / N
        y, pts, bw, zd = perfil_casco(t, L, w, h)
        secs.append([(x, y, z) for x, z in pts])
        cub.append([(-bw, y, zd + .03), (bw, y, zd + .03)])
    b.loft(secs, mat, cerrar=False, tapas=False, mats=[banda] + [mat] * 6 + [banda])
    b.loft(cub, "cubierta", cerrar=False, tapas=False)
    b._push(mat, b._xf(secs[0]), [tuple(range(9))])


def gondola(b, x, y, z, rz, rng):
    with b.en(x, y, z, rz):
        casco_loft(b, 6.4, 1.7, .9, N=6, mat=rng.choice(["madera_c", "azul", "teja", "casco"]), banda="marfil")
        b.cyl(.16, .12, 3.4, (0.6, -1.2, 0), "madera", n=5, rx=.5)


# --------------------------------------------------------------------------
# GRUAS Y ANDAMIOS
# --------------------------------------------------------------------------
def grua_pluma(b, x, y, rz, z=G):
    with b.en(x, y, z, rz):
        H = 24
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.beam((sx * 2.3, sy * 2.3, 0), (sx * 1.3, sy * 1.3, H), .6, "metal")
        for zz in range(3, H, 5):
            for sx in (-1, 1):
                b.beam((sx * (2.3 - zz * .04), -2.3 + zz * .04, zz), (-sx * (2.3 - (zz + 5) * .04), 2.3 - (zz + 5) * .04, zz + 5), .25, "hierro")
        b.box(4.2, 4.2, .6, (0, 0, H), "hierro", c=False)
        b.box(3.2, 3.6, 2.4, (0, 0, H + .6), "naranja_osc")
        b.box(2.4, .2, 1.2, (0, 1.8, H + 1.4), "vidrio")
        b.beam((0, 0, H + 3.4), (0, 20, H + 1.0), .7, "metal")
        b.beam((0, 0, H + 3.4), (0, -7, H + 1.8), .7, "metal")
        b.box(3, 3, 2.4, (0, -7, H + .7), "hierro")
        b.beam((0, 0, H + 6.5), (0, 20, H + 1.0), .15, "hierro")
        b.beam((0, 0, H + 6.5), (0, -7, H + 1.8), .15, "hierro")
        b.beam((0, 0, H + 3.4), (0, 0, H + 6.5), .5, "metal")
        b.beam((0, 17, H + 1.2), (0, 17, H - 9), .1, "hierro")
        b.box(.9, .9, .9, (0, 17, H - 10), "dorado")


def grua_portico(b, ancho, alto, y, z=G):
    for sx in (-1, 1):
        for dy in (-2.2, 2.2):
            b.beam((sx * ancho / 2, y + dy, z), (sx * ancho / 2, y + dy, z + alto), 1.0, "metal")
        b.beam((sx * ancho / 2, y - 2.2, z + 2), (sx * ancho / 2, y + 2.2, z + alto * .55), .35, "hierro")
        b.beam((sx * ancho / 2, y + 2.2, z + 2), (sx * ancho / 2, y - 2.2, z + alto * .55), .35, "hierro")
    for dy in (-2.2, 2.2):
        b.beam((-ancho / 2 - 1, y + dy, z + alto), (ancho / 2 + 1, y + dy, z + alto), 1.1, "metal")
    for i in range(8):
        x0 = -ancho / 2 + i * ancho / 8
        b.beam((x0, y - 2.2, z + alto), (x0 + ancho / 16, y, z + alto + 1.8), .3, "hierro")
        b.beam((x0 + ancho / 16, y, z + alto + 1.8), (x0 + ancho / 8, y - 2.2, z + alto), .3, "hierro")


# --------------------------------------------------------------------------
# TAMBOR CENTRAL + FUENTE MONUMENTAL (Aqua Laguna)
# --------------------------------------------------------------------------
def balaustre(b, z, r, h, n=16, mat="piedra_c"):
    """Pie en forma de jarron torneado (perfil por revolucion)."""
    perfil = [(r * .75, 0), (r * 1.0, h * .06), (r * .62, h * .16), (r * .5, h * .30), (r * .66, h * .45),
              (r * .5, h * .60), (r * .62, h * .74), (r * 1.0, h * .90), (r * .8, h)]
    b.lathe(perfil, (0, 0, z), mat, n=n)


def cuenco(b, z, r_borde, hondo, lobulos=20):
    """Cuenco gallonado con borde dorado, labios festoneados y lamina de agua."""
    b.lathe([(r_borde * .20, 0), (r_borde * .62, hondo * .26), (r_borde * .92, hondo * .78), (r_borde, hondo),
             (r_borde, hondo + .5), (r_borde - .7, hondo + .5), (r_borde - .7, hondo * .9),
             (r_borde * .64, hondo * .42), (0.0, hondo * .36)], (0, 0, z), "marfil", n=40)
    b.lathe([(r_borde + .02, hondo + .05), (r_borde + .12, hondo + .5)], (0, 0, z), "dorado", n=40)
    b.disco(r_borde - .8, z + hondo * .82, .2, "cascada", n=40)
    for k in range(lobulos):
        a = TAU * k / lobulos
        b.esfera(.55, ((r_borde + .1) * math.cos(a), (r_borde + .1) * math.sin(a), z + hondo + .45), "marfil", n=6)
        b.cyl(.3, .22, hondo * .55, ((r_borde * .93) * math.cos(a), (r_borde * .93) * math.sin(a), z + hondo * .22),
              "piedra_c", n=5)


def cortina_continua(b, r_alto, z_alto, r_bajo, z_bajo, n=40):
    """Cortina de agua formada por laminas curvas separadas (como en el anime): caen del borde de un cuenco
    abombandose hacia fuera. Dejan huecos para que se vea el cuenco."""
    nl = max(10, n * 2 // 3)
    ancho = TAU / nl * .62
    for k in range(nl):
        a0 = TAU * k / nl
        for mat, dr in (("cascada", 0.0), ("cristal", -.25)):
            def f(u, v, a0=a0, dr=dr):
                a = a0 + u * ancho
                r = lerp(r_alto, r_bajo, v) + dr + .9 * math.sin(PI * v ** .8) * (1 - v * .3)
                return (r * math.cos(a), r * math.sin(a), lerp(z_alto, z_bajo, v ** 1.15))
            b.superficie(f, 1, 7, (0, 0, 0), mat)


def chorros(b, z, r_ini, r_fin, alto, n, mat="cascada"):
    """Chorros en arco que salen del centro de un cuenco hacia el borde."""
    for k in range(n):
        a = TAU * k / n
        prev = None
        for j in range(9):
            t = j / 8
            r = lerp(r_ini, r_fin, t)
            p = (r * math.cos(a), r * math.sin(a), z + alto * 4 * t * (1 - t))
            if prev:
                b.beam(prev, p, .3, mat)
            prev = p


def aro_nichos(b, z, r, n, alto=1.4, ancho=1.3):
    """Hornacinas oscuras con arco en el costado de un cuenco o muro curvo."""
    for k in range(n):
        a = TAU * (k + .5) / n
        with b.en(0, 0, 0, a - PI / 2):
            b.box(ancho, .3, alto, (0, r, z), "oscuro")
            b.cyl(ancho / 2, ancho / 2, .3, (0, r, z + alto), "oscuro", n=8, rx=-PI / 2)


def fuente_monumental(b):
    """Aqua Laguna: fuente gigantesca (lo MAS alto de la isla) de tres cuencos enormes, cortinas de agua
    continuas que caen hasta el estanque, chorros en arco y una aguja de cristal."""
    z = DZ + .14
    # pedestal escalonado con paneles en relieve
    for k, (r, mat) in enumerate(((10.0, "marfil"), (9.2, "piedra_c"), (8.4, "marfil"))):
        b.cyl(r, r - .2, .5, (0, 0, z + .5 * k), mat, n=40)
    b.cyl(7.0, 6.4, 3.4, (0, 0, z + 1.5), "marfil", n=24)
    for k in range(12):
        a = TAU * (k + .5) / 12
        with b.en(0, 0, 0, a - PI / 2):
            b.box(3.2, .45, 2.2, (0, 6.7, z + 2.0), "piedra_c")
            b.box(2.7, .3, 1.8, (0, 6.95, z + 2.2), "azul_noche")
            b.esfera(.65, (0, 7.25, z + 3.0), "dorado", n=6)
            b.box(.55, .5, 2.4, (0, 7.5, z + .5), "cascada")
    b.cyl(7.2, 7.2, .4, (0, 0, z + 4.8), "dorado", n=24)
    # tallo 1 y cuenco 1 (enorme)
    balaustre(b, z + 5.0, 4.4, 10.0, n=20)
    b.cyl(4.0, 4.0, .6, (0, 0, z + 9.0), "dorado", n=20)
    cuenco(b, z + 12.0, 15.6, 4.8, 36)
    aro_nichos(b, z + 12.0 + 3.0, 14.3, 24)
    cortina_continua(b, 15.7, z + 12.0 + 4.9, 16.5, z + .1, n=48)
    chorros(b, z + 12.0 + 4.0, 3.6, 14.2, 4.6, 24)
    # tallo 2 y cuenco 2
    balaustre(b, z + 14.0, 3.6, 13.0, n=18)
    b.cyl(3.4, 3.4, .5, (0, 0, z + 21.0), "dorado", n=18)
    cuenco(b, z + 28.0, 10.6, 3.9, 30)
    aro_nichos(b, z + 28.0 + 1.6, 9.7, 18)
    cortina_continua(b, 10.7, z + 28.0 + 4.0, 11.4, z + 12.0 + 4.0, n=40)
    chorros(b, z + 28.0 + 3.2, 3.0, 9.4, 4.0, 18)
    # tallo 3 y cuenco 3
    balaustre(b, z + 30.0, 2.8, 12.0, n=16)
    b.cyl(2.6, 2.6, .45, (0, 0, z + 37.0), "dorado", n=16)
    cuenco(b, z + 44.0, 6.4, 3.2, 22)
    cortina_continua(b, 6.5, z + 44.0 + 3.3, 7.0, z + 28.0 + 3.3, n=32)
    chorros(b, z + 44.0 + 2.6, 2.2, 5.4, 3.6, 12)
    # aguja de cristal: nucleo, capas de hojas y aletas inclinadas
    z0 = z + 47.0
    b.cyl(3.4, 0.0, 58.0, (0, 0, z0), "cristal", n=6)
    b.cyl(2.4, 0.0, 66.0, (0, 0, z0), "cascada", n=6, rz=PI / 6)
    for dz_, rr, hh in ((1.0, 6.0, 24.0), (12.0, 5.0, 22.0), (23.0, 4.0, 20.0), (33.0, 3.0, 16.0), (42.0, 2.2, 12.0)):
        b.cyl(rr, 0.0, hh, (0, 0, z0 + dz_), "cristal", n=8, rz=dz_)
    for k in range(14):
        a = TAU * k / 14
        b.cyl(1.4, 0.0, 16 + 5 * (k % 3), (3.6 * math.cos(a), 3.6 * math.sin(a), z0 + 1.0), "cristal", n=5,
              rx=.34, rz=a + PI / 2)
    for k in range(8):
        a = TAU * k / 8 + .4
        b.cyl(.9, 0.0, 26 + 7 * (k % 2), (1.8 * math.cos(a), 1.8 * math.sin(a), z0 + 8.0), "cascada", n=5,
              rx=.22, rz=a + PI / 2)
    b.esfera(1.4, (0, 0, z0 + 66.0), "cascada", n=8)


def tambor(b, rng):
    """Tambor monumental: muro con arcos y cascadas, paseo del borde, tres gradas con publico
    y meseta con estanque. Las escalinatas de las avenidas suben hasta la meseta."""
    R = R_TAMBOR
    n_seg = 96
    b.disco(R, -9, Z_RIM + 9, "piedra_c", n=n_seg, top="arena")
    for zc in (7.0, 14.0, Z_RIM - .9):                   # cornisas del muro
        b.sector(R - .2, R + .7, 0, TAU, zc, .6, "marfil", paso=TAU / n_seg)
    # pilastras y arcos del muro (entre las cascadas)
    for k in range(24):
        ang = math.radians(7.5 + 15 * k)
        if any(ang_diff(ang, c) < .26 for c in CENTROS):
            continue
        esp = any(ang_diff(ang, math.radians(15 + 30 * j)) < .06 for j in range(12))
        with b.en(0, 0, 0, ang - PI / 2):
            if esp:
                continue
            for zz, hh in ((8.2, 2.8), (15.2, 2.8)):
                b.box(2.0, .3, hh, (0, R + .02, zz), "oscuro")
                b.cyl(1.0, 1.0, .3, (0, R + .02, zz + hh), "oscuro", n=10, rx=-PI / 2)
    for k in range(12):
        ang = math.radians(30 * k)
        if any(ang_diff(ang, c) < .2 for c in CENTROS):
            continue
        with b.en(0, 0, 0, ang - PI / 2):
            b.box(1.3, 1.1, Z_RIM + 1.0, (0, R - .1, 0), "piedra_c")
    # derrames: 12 arcos grandes bajo el borde, con cascadas que caen al foso
    for k in range(12):
        a = math.radians(15 + 30 * k)
        with b.en(0, 0, 0, a - PI / 2):
            b.box(4.0, .45, 6.0, (0, R + .05, Z_RIM - 8.4), "oscuro")
            b.cyl(2.0, 2.0, .45, (0, R + .05, Z_RIM - 2.4), "oscuro", n=14, rx=-PI / 2)
            b.box(3.2, .55, Z_RIM - 1.6, (0, R + .5, .8), "cascada")
            b.box(3.6, 1.6, .35, (0, R + .6, Z_RIM - 2.2), "cascada")
            b.box(4.6, .8, .5, (0, R + .35, Z_RIM - 1.5), "marfil")
            b.esfera(.6, (0, R + .3, Z_RIM - 1.0), "dorado", n=6)
    # paseo del borde: balaustrada y farolas (se abre en las escalinatas)
    paso = TAU / 72
    for k in range(72):
        am = (k + .5) * paso
        if any(ang_diff(am, c) < .2 for c in CENTROS):
            continue
        b.sector(R - .9, R - .1, k * paso, (k + 1) * paso, Z_RIM, 1.0, "marfil", paso=paso)
        if k % 3 == 1:
            x, y = pol(R - .5, am)
            b.cyl(.4, .34, 1.9, (x, y, Z_RIM), "marfil", n=6)
            b.esfera(.45, (x, y, Z_RIM + 2.1), "luz", n=6)
    # tres gradas con publico, subiendo hacia el centro
    gente = ["gente_a", "gente_b", "gente_c", "gente_d", "gente_e"]
    paso_g = TAU / 96
    for j in range(3):
        r_out = R - RIM_W - 3.0 * j
        top = Z_RIM + 2.0 * (j + 1)
        for k in range(96):
            am = (k + .5) * paso_g
            if any(ang_diff(am, c) < .19 for c in CENTROS):
                continue
            b.sector(r_out - 3.0, r_out, k * paso_g, (k + 1) * paso_g, Z_RIM, top - Z_RIM, "grada",
                     top=gente[(k * 7 + j * 3 + rng.randrange(3)) % 5], paso=paso_g)
    # meseta con estanque poco profundo
    b.disco(R_MESETA, Z_RIM, DZ - Z_RIM, "piedra_c", n=n_seg, top="arena")
    b.sector(R_MESETA - 1.0, R_MESETA, 0, TAU, DZ, .5, "marfil", paso=TAU / n_seg)
    b.disco(R_MESETA - 1.0, DZ, .14, "cascada", n=n_seg)
    b.sector(13.0, 13.6, 0, TAU, DZ + .14, .05, "runa", paso=TAU / 64)
    for r0_, w_ in ((10.6, .35), (11.8, .3), (14.4, .35)):        # ondas del estanque
        b.sector(r0_, r0_ + w_, 0, TAU, DZ + .14, .04, "espuma", paso=TAU / 64)
    b.sector(15.4, 16.9, 0, TAU, DZ + .14, .08, "espuma", paso=TAU / 64)   # espuma donde cae la cortina
    b.sector(R_TAMBOR - .2, R_TAMBOR + 1.4, 0, TAU, AGUA_Z, .04, "espuma", paso=TAU / n_seg)  # espuma al pie del muro
    for k in range(8):                                   # braseros y pilares de luz en el borde del estanque
        a = TAU * k / 8 + PI / 8
        x, y = pol(R_MESETA - .1, a)
        b.cyl(.7, .6, 2.2, (x, y, DZ), "marfil", n=8)
        if k % 2 == 0:
            b.cyl(1.0, .7, .6, (x, y, DZ + 2.2), "bronce", n=10)
            b.cyl(.7, 0.0, 2.4, (x, y, DZ + 2.8), "luz", n=6)
            b.cyl(.4, 0.0, 3.4, (x, y, DZ + 2.8), "dorado", n=5, rz=.4)
        else:
            b.esfera(.55, (x, y, DZ + 2.6), "luz", n=6)
    # escalinatas de las avenidas: del paseo del borde a la meseta, con portal en el borde
    run = (R - RIM_W) - R_MESETA
    n_st = int(round((DZ - Z_RIM) / .5))
    for c in CENTROS:
        with b.en(0, 0, 0, c):
            for k in range(1, n_st + 1):
                x0 = (R - RIM_W) - run * (k - .5) / n_st
                b.box(run / n_st + .03, 7.0, k * (DZ - Z_RIM) / n_st, (x0, 0, Z_RIM), "adoquin_c")
            for sy in (-1, 1):
                b.beam((R - RIM_W, sy * 3.8, Z_RIM + 1.0), (R_MESETA, sy * 3.8, DZ + 1.0), .5, "marfil")
                b.box(.9, .9, 1.8, (R - RIM_W + .2, sy * 3.8, Z_RIM - .2), "piedra_c")
                b.box(.9, .9, 1.8, (R_MESETA, sy * 3.8, DZ - .2), "piedra_c")
        x, y = pol(R - .2, c)
        with b.en(x, y, Z_RIM, c - PI / 2):
            for sx in (-1, 1):
                b.box(2.4, 2.6, 12, (sx * 5.2, 0, 0), "piedra_c")
                b.cyl(1.7, 1.7, .7, (sx * 5.2, 0, 12), "marfil", n=8)
                b.esfera(1.0, (sx * 5.2, 0, 13.5), "dorado", n=6)
            b.box(13.2, 2.6, 1.7, (0, 0, 11.0), "piedra_c")
            b.box(14.0, 3.0, .6, (0, 0, 12.7), "marfil")
            b.cyl(1.6, 1.6, .4, (0, 1.4, 11.2), "dorado", n=12, rx=-PI / 2)
            vault(b, 9.4, 3.2, 2.3, (0, 0, 13.2), "teja")
    fuente_monumental(b)
    b.tag("BOSS_Arena", (0, 0, DZ), 15)


# --------------------------------------------------------------------------
# ASTILLEROS
# --------------------------------------------------------------------------
@contextmanager
def marco_dique(b, ab):
    """Frame del dique: y = eje radial del dique (desplazado SH), x = tangente."""
    with b.en(0, 0, 0, ab - PI / 2):
        with b.en(0, SH, 0, 0):
            yield


@contextmanager
def marco_borde(b, ae):
    """Frame del borde radial de un dique: x = radio (desplazado SH), y = tangente."""
    with b.en(0, 0, 0, ae):
        with b.en(SH, 0, 0, 0):
            yield


def torre_puerta(b, x, y, rz, numero_dique, alto=26.0):
    """Torre cuadrada de la puerta de un astillero: sillar, troneras, almenas y placa numerada."""
    with b.en(x, y, G, rz):
        S = 9.0
        b.box(S + 1.6, S + 1.6, 1.6, (0, 0, 0), "piedra_osc")
        b.box(S, S, alto, (0, 0, 0), "piedra")
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.box(1.2, 1.2, alto + .8, (sx * (S / 2 - .1), sy * (S / 2 - .1), 0), "piedra_c")
        for zz in (7.0, 14.0, 21.0):
            b.box(S + .5, S + .5, .5, (0, 0, zz), "marfil")
        for zz in (4.0, 10.0, 17.0):
            for rz_ in (0, PI / 2, PI, -PI / 2):
                with b.en(0, 0, 0, rz_):
                    for xx in (-2.2, 2.2):
                        b.box(.8, .3, 2.2, (xx, S / 2 + .02, zz), "oscuro")
                        b.cyl(.4, .4, .3, (xx, S / 2 + .02, zz + 2.2), "oscuro", n=8, rx=-PI / 2)
        b.box(S + 1.2, S + 1.2, .7, (0, 0, alto), "marfil")
        for k in range(12):                                   # almenas
            a = TAU * k / 12
            r_ = S / 2 + .1
            b.box(1.3, 1.3, 1.6, (r_ * math.cos(a) * 1.0, r_ * math.sin(a) * 1.0, alto + .7), "piedra_c", rz=a)
        b.cyl(.14, .1, 6.0, (0, 0, alto + .7), "madera", n=5)
        b.box(.1, 3.0, 1.7, (0, 1.6, alto + 5.0), "rojo")
        # placa numerada en la cara exterior (+y local = hacia fuera del dique)
        numero(b, numero_dique, (0, S / 2 + .15, 17.0), 2.4, "dorado", "azul_noche")


def hojas_puerta(b, loc, rz, ancho, alto, abierta=1.35):
    """Dos hojas de puerta de madera con herrajes, abiertas contra los pilares."""
    with b.en(loc[0], loc[1], loc[2], rz):
        for sg in (-1, 1):
            with b.en(sg * ancho / 2, 0, 0, sg * abierta):
                b.box(ancho / 2, .9, alto, (-sg * ancho / 4, 0, 0), "madera")
                for k in range(4):
                    b.box(ancho / 2 + .1, 1.0, .4, (-sg * ancho / 4, 0, 1.6 + k * (alto - 3.6) / 3), "hierro")
                for k in range(5):
                    b.esfera(.28, (-sg * (1.0 + k * ancho / 9.5), .6, alto * .5), "bronce", n=5)
                b.box(.8, 1.2, alto + .6, (0, 0, 0), "metal")


def puerta_dique(b, i, ab):
    """Puerta monumental del astillero i: dos torres numeradas, arco de piedra con placa y hojas de madera."""
    r = R_ISLA - 3.0
    d_ang = MEDIO + .075
    for s in (-1, 1):
        ae = ab + s * d_ang
        x, y = pol(r, ae)
        torre_puerta(b, x, y, ae - PI / 2, i + 1)
    ra = r * math.cos(d_ang)
    xm, ym = pol(ra, ab)
    largo = 2 * r * math.sin(d_ang) - 9.0 + 2.0
    puente_arco(b, (xm, ym, G + 15.0), ab, largo, 7.0, 5.0, peaje=False, espesor=3.4)
    with b.en(xm, ym, G + 15.0, ab - PI / 2):
        numero(b, i + 1, (0, 3.9, 8.6), 3.0, "dorado", "azul_noche")
        b.box(largo * .5, 7.4, .5, (0, 0, 5.6), "marfil")
        for k in range(1, 12):
            xx = -largo / 2 + 2 + k * (largo - 4) / 12
            zz = 5.0 * (1 - (2 * xx / largo) ** 2)
            b.box(.9, .12, 1.4, (xx, -3.9, zz - .2), ["rojo", "amarillo", "azul"][k % 3], c=True)
    # hojas de la puerta, abiertas a lo largo de los muros del dique
    for s in (-1, 1):
        ae = ab + s * MEDIO
        with marco_borde(b, ae):
            b.box(15.0, 1.0, 17.0, (R_ISLA - SH - 11.0, -s * 1.1, AGUA_Z), "madera")
            for k in range(4):
                b.box(15.2, 1.1, .4, (R_ISLA - SH - 11.0, -s * 1.1, AGUA_Z + 1.5 + k * 4.2), "hierro")
            for k in range(6):
                b.esfera(.3, (R_ISLA - SH - 17.0 + k * 2.5, -s * 1.7, AGUA_Z + 9.0), "bronce", n=5)
            b.box(1.2, 1.4, 17.6, (R_ISLA - SH - 3.0, -s * 1.1, AGUA_Z), "metal")


def escalera_dique(b, ab, y, ancho=5.0):
    """Escalones del muelle al agua, a los dos lados del dique, a la altura y (en el frame del dique)."""
    xe = (y + SH) * math.tan(MEDIO) - .1
    with marco_dique(b, ab):
        for sx in (-1, 1):
            for k in range(5):
                top = G - k * .44
                b.box(.95, ancho, top - AGUA_Z, (sx * (xe - .5 - k * .95), y, AGUA_Z), "piedra_c")


def astillero(b, i, ab, rng):
    """Dique i (0 = muelle principal, 1 = dique seco, 2 = fondeadero). Muelles, grúas y puertas."""
    zp = 1.9
    for s in (-1, 1):
        ae = ab + s * MEDIO
        with marco_borde(b, ae):
            b.box(46, 2.2, .5, (60, -s * 1.5, zp - .5), "madera")
            for k in range(12):
                b.cyl(.35, .35, 5.0, (40 + k * 3.8, -s * 2.4, -2.5), "madera", n=6)
                noray(b, 40 + k * 3.8, -s * .9, zp)
            for k in range(6):
                b.box(1.4, 1.4, 1.4, (47 + k * 7.0, -s * 3.0, zp), "madera_c")
            for k in range(5):
                bx = 44 + k * 7.5
                b.cyl(.75, .75, 1.3, (bx, -s * 3.1, zp), "madera", n=8)
                b.cyl(.78, .78, .15, (bx, -s * 3.1, zp + .6), "hierro", n=8)
                b.box(1.3, 1.3, 1.3, (bx + 1.6, -s * 3.1, zp), "madera_c")
    with marco_dique(b, ab):
        if i != 1:
            for y in (54, 66):
                for s in (-1, 1):
                    x0 = s * ((y + SH) * math.tan(MEDIO) - 5.2)
                    b.box(9.0, 2.2, .45, (x0, y, zp - .45), "madera")
                    for k in range(3):
                        b.cyl(.3, .3, 5.0, (x0 - s * (k * 3.6 - 3.6), y + .9, -2.5), "madera", n=6)
                    noray(b, x0 + s * 3.8, y, zp)
            for (x, y) in ((-4, 60), (4, 62), (0, 70), (-6, 73), (6, 74)):
                b.esfera(.8, (x, y, AGUA_Z), "rojo", n=6)
                b.cyl(.12, .12, 1.8, (x, y, AGUA_Z + .5), "hierro", n=5)
        if i == 0:
            # embarcadero principal: pasarela en T con farolas, pilotes y portal de madera
            b.box(6.0, 16.0, .5, (0, 74.0, zp - .5), "madera")
            b.box(16.0, 3.4, .5, (0, 82.0, zp - .5), "madera")
            for k in range(7):
                for sx in (-1, 1):
                    b.cyl(.32, .32, 5.0, (sx * 2.7, 67.0 + k * 2.4, -2.5), "madera", n=6)
            for sx in (-7, -3, 3, 7):
                b.cyl(.32, .32, 5.0, (sx, 83.4, -2.5), "madera", n=6)
                farol(b, sx * .95, 80.9, zp, 3.4)
            for sx in (-1, 1):
                b.cyl(.4, .35, 7.0, (sx * 3.4, 67.5, zp), "madera", n=6)
            b.box(7.6, .5, .7, (0, 67.5, zp + 7.0), "madera")
            b.box(4.4, .2, 1.4, (0, 67.5, zp + 5.6), "azul")
            b.tag("SPAWN_Barco", (0, 81.5, zp + .3), 4)
        elif i == 1:
            for y in (45, 55, 65, 74):
                b.box(14, 1.2, .5, (0, y, AGUA_Z), "madera")
            for sx in (-3.2, 3.2):
                b.beam((sx, 41, AGUA_Z + .6), (sx, 80, AGUA_Z + .6), .5, "hierro")
        else:
            for (x, y) in ((8.5, 45), (-9, 58), (10, 72), (-3, 65)):
                gondola(b, x, y, AGUA_Z + .1, rng.uniform(-.4, .4), rng)
    # grúas
    if i == 1:
        with marco_dique(b, ab):
            grua_portico(b, 2 * (60 + SH) * math.tan(MEDIO) + 4, 30, 60, z=nivel(61 + SH))
    else:
        for s in (-1, 1):
            ae = ab + s * (MEDIO + .075)
            x, y = pol(61 + SH, ae)
            grua_pluma(b, x, y, ae - (PI if s > 0 else 0), z=nivel(61 + SH))
    escalera_dique(b, ab, 66.0)
    puerta_dique(b, i, ab)


def edificios_astillero(b, ab, rng):
    """Naves-taller de boveda a ambos lados del dique."""
    for s in (-1, 1):
        for rr in (47.0 + SH, 62.0 + SH):
            ae = ab + s * (MEDIO + .13)
            x, y = pol(rr, ae)
            with b.en(x, y, nivel(rr), ae):
                b.box(7.5, 14, 7.5, (0, 0, 0), "piedra_b")
                b.box(7.9, 14.4, 1.0, (0, 0, 0), "piedra_osc")
                vault(b, 8.6, 14.8, 4.0, (0, 0, 7.5), "teja")
                b.box(3.6, .3, 4.6, (-s * 0, 7.2, 0), "madera")
                for yy in (-4.5, 0, 4.5):
                    b.box(.3, 1.6, 1.8, (3.8, yy, 3.8), "luz")
                    b.box(.3, 1.6, 1.8, (-3.8, yy, 3.8), "luz")
                b.cyl(.5, .4, 4.0, (2.4, -5.0, 7.5), "piedra_b", n=6)


# --------------------------------------------------------------------------
# PROPS DE JUEGO: misiones, teletransporte, prueba de raza, reto, cofres
# --------------------------------------------------------------------------
def tablon_misiones(b, x, y, z, rz):
    """Tablon de misiones con techo, papeles y farol (NPC de misiones)."""
    with b.en(x, y, z, rz):
        b.box(5.4, 1.4, .4, (0, 0, 0), "piedra_osc")
        for sx in (-1, 1):
            b.box(.4, .4, 5.0, (sx * 2.3, 0, .4), "madera")
        b.box(4.8, .3, 2.9, (0, .1, 1.8), "madera_c")
        for k, (px, pz) in enumerate(((-1.5, 3.0), (-.3, 3.3), (1.2, 3.0), (-1.1, 2.1), (.8, 2.2))):
            b.box(1.0, .08, 1.0, (px, .3, pz), "marfil", rx=0, rz=.05 * (k - 2))
        b.box(5.8, 1.8, .4, (0, 0, 5.3), "teja")
        b.box(6.0, .3, .3, (0, .8, 5.3), "teja_osc")
        b.esfera(.45, (2.0, .9, 4.4), "luz", n=6)
        b.box(.3, .25, .9, (0, .45, 4.2), "dorado")
        b.esfera(.18, (0, .45, 3.9), "dorado", n=5)
        b.box(2.0, 1.0, 1.0, (0, -1.2, 0), "madera")
        b.box(1.0, .8, 1.0, (-2.4, -1.0, 0), "madera_c")


def pilar_teletransporte(b, x, y, z):
    """Pilar de teletransporte: aro de runas y cristal (NPC que guarda el punto de spawn)."""
    with b.en(x, y, z):
        b.cyl(3.2, 3.0, .6, (0, 0, 0), "piedra_c", n=18)
        b.sector(1.9, 2.7, 0, TAU, .6, .1, "runa", paso=TAU / 24)
        for k in range(6):
            a = TAU * k / 6
            b.cyl(.35, .3, 2.6, (3.5 * math.cos(a) * .0 + 2.9 * math.cos(a), 2.9 * math.sin(a), .6), "marfil", n=6)
            b.esfera(.4, (2.9 * math.cos(a), 2.9 * math.sin(a), 3.4), "luz", n=6)
        b.cyl(.9, .5, 1.4, (0, 0, .6), "piedra_osc", n=8)
        b.cyl(.8, 0.0, 5.0, (0, 0, 2.0), "cristal", n=6)
        b.esfera(.5, (0, 0, 7.3), "cascada", n=6)


def pabellon_prueba(b, x, y, z, rz=0.0):
    """Pabellon circular de la prueba de raza (NPC_Raza)."""
    with b.en(x, y, z, rz):
        b.cyl(5.6, 5.3, .8, (0, 0, 0), "marfil", n=20)
        b.cyl(5.0, 5.0, .25, (0, 0, .8), "piedra_c", n=20)
        b.sector(2.6, 3.2, 0, TAU, 1.0, .08, "runa", paso=TAU / 24)
        for k in range(8):
            a = TAU * k / 8 + PI / 8
            b.cyl(.5, .42, 6.0, (4.3 * math.cos(a), 4.3 * math.sin(a), 1.0), "marfil", n=8)
            b.box(1.3, 1.3, .5, (4.3 * math.cos(a), 4.3 * math.sin(a), 7.0), "piedra_c", rz=a)
        b.sector(3.3, 5.1, 0, TAU, 7.4, .7, "marfil", paso=TAU / 24)
        cupula(b, 4.6, (0, 0, 8.1), "naranja", "dorado", n=16, achatar=.9)
        b.cyl(.9, .8, 1.6, (0, 0, 1.0), "piedra_osc", n=10)
        b.esfera(.55, (0, 0, 3.0), "dorado", n=8)
        for sx in (-1, 1):
            b.cyl(.2, .2, 3.6, (sx * 5.4, 2.0, .0), "madera", n=5)
            b.box(.1, 1.2, 1.7, (sx * 5.4, 2.0, 2.0), "azul")


def cofre(b, x, y, z, rz=0.0):
    with b.en(x, y, z, rz):
        b.box(2.4, 1.5, 1.0, (0, 0, 0), "madera")
        vault(b, 1.5, 2.4, .75, (0, 0, 1.0), "madera", rz=PI / 2, aros=False)
        for sx in (-.9, .9):
            b.box(.22, 1.6, 1.0, (sx, 0, 0), "dorado")
            b.box(.22, 1.6, .18, (sx, 0, 1.0), "dorado")
        b.box(.35, .15, .55, (0, .8, .65), "dorado")
        for k in range(5):
            b.esfera(.28, (-.8 + k * .4, -.2 + (k % 2) * .3, 1.0 + (k % 3) * .06), "dorado", n=5)


def pieza_puzzle(b, x, y, z):
    """Pedestal con la pieza de puzzle (meta del reto)."""
    with b.en(x, y, z):
        b.cyl(1.7, 1.5, .8, (0, 0, 0), "piedra_c", n=12)
        b.sector(1.8, 2.5, 0, TAU, .8, .1, "runa", paso=TAU / 24)
        b.box(1.5, .4, 1.5, (0, 0, 2.2), "dorado", c=True)
        for dx, dy in ((.95, 0), (-.95, 0), (0, .0)):
            b.esfera(.4, (dx, dy, 2.2), "dorado", n=6)
        b.esfera(.4, (0, 0, 3.05), "dorado", n=6)
        b.cyl(.15, .15, 3.4, (0, 0, .8), "cristal", n=5)


def reto_astilleros(b, rng, ab):
    """RETO de Astilleros Brava (dique seco): ascenso en helice por pasarelas de madera alrededor de un
    mastil hasta el portico de la grua, travesia de la viga y la pieza de puzzle en el extremo."""
    rz = ab - PI / 2
    cy = 60.0
    zb = nivel(61 + SH) + 30.0              # altura de las vigas del portico
    zd = zb + .75                      # cubierta de paso sobre el portico
    ancho = 2 * (60 + SH) * math.tan(MEDIO) + 4
    with marco_dique(b, ab):
        # mastil central de hierro con anillos
        b.cyl(.9, .75, zd - AGUA_Z, (0, cy, AGUA_Z), "hierro", n=10)
        for k in range(1, 8):
            b.cyl(1.2, 1.2, .35, (0, cy, AGUA_Z + k * (zd - AGUA_Z) / 8), "metal", n=10)
        # pasarelas en helice
        n = 23
        for k in range(n):
            ang = -PI / 2 + PI / 4 * k
            px, py = 7.0 * math.cos(ang), cy + 7.0 * math.sin(ang)
            zt = 1.6 + 1.4 * k
            grande = k in (8, 16)
            sz = 4.6 if grande else 3.0
            with b.en(px, py, 0, ang + PI / 2):
                b.box(sz, sz, .4, (0, 0, zt - .4), "azul" if grande else "madera_c")
                b.box(sz + .3, .25, .2, (0, 0, zt - .55), "madera")
                b.cyl(.28, .28, zt - .4 - AGUA_Z, (0, 0, AGUA_Z), "madera", n=5)
            b.beam((px * .1, cy + (py - cy) * .1, zt - .3), (px * .86, cy + (py - cy) * .86, zt - .3), .22, "madera")
        # cubierta sobre el portico (desde x=-4.5 hasta el extremo) con barandillas
        x0, x1 = -4.5, ancho / 2 + .9
        b.box(x1 - x0, 5.0, .3, ((x0 + x1) / 2, cy, zb + .55), "madera_c")
        for sy in (-1, 1):
            b.box(x1 - x0, .18, .18, ((x0 + x1) / 2, cy + sy * 2.4, zb + 1.9), "madera")
            for k in range(0, int((x1 - x0) / 3.0) + 1):
                b.cyl(.12, .12, 1.4, (x0 + k * 3.0, cy + sy * 2.4, zb + .85), "madera", n=4)
        farol(b, x0 + .3, cy - 2.3, zb + .85, 3.6)
        farol(b, (x0 + x1) / 2, cy + 2.3, zb + .85, 3.6)
        pieza_puzzle(b, x1 - 2.2, cy, zb + .7)
        # arco de salida del reto
        for sx in (-1, 1):
            b.cyl(.5, .45, 6.2, (sx * 3.6, 46.0, AGUA_Z), "madera", n=6)
        b.box(8.2, .6, .8, (0, 46.0, AGUA_Z + 6.2), "madera")
        b.box(4.2, .2, 1.6, (0, 46.0, AGUA_Z + 5.0), "teja")
        b.esfera(.4, (-3.6, 46.0, AGUA_Z + 6.8), "luz", n=6)
        b.esfera(.4, (3.6, 46.0, AGUA_Z + 6.8), "luz", n=6)
        # tags del reto
        b.tag("RETO_Inicio", (0, 44.0, AGUA_Z + .5), 3)
        b.tag("FLECHA_Destino", (0, 44.0, AGUA_Z + .5), 2)
        b.tag("RETO_Check1", (7.0 * math.cos(-PI / 2 + PI / 4 * 8), cy + 7.0 * math.sin(-PI / 2 + PI / 4 * 8),
                              1.6 + 1.4 * 8 + 1.0), 2)
        b.tag("RETO_Check2", (7.0 * math.cos(-PI / 2 + PI / 4 * 16), cy + 7.0 * math.sin(-PI / 2 + PI / 4 * 16),
                              1.6 + 1.4 * 16 + 1.0), 2)
        b.tag("RETO_PiezaPuzzle", (x1 - 2.2, cy, zb + 2.0), 2)


# --------------------------------------------------------------------------
# EDIFICIO SINGULAR: SEDE DE GALLEY-LA (el gremio de astilleros)
# --------------------------------------------------------------------------
def engranaje(b, loc, r, mat="dorado", rz=0.0):
    """Emblema de engranaje (mira hacia +y local)."""
    with b.en(loc[0], loc[1], loc[2], rz):
        b.cyl(r, r, .4, (0, 0, 0), mat, n=16, rx=-PI / 2)
        b.cyl(r * .45, r * .45, .55, (0, 0, 0), "azul_noche", n=12, rx=-PI / 2)
        for k in range(10):
            a = TAU * k / 10
            b.box(r * .42, .4, r * .38, (r * 1.02 * math.cos(a), 0, r * 1.02 * math.sin(a)), mat, c=True, ry=-a)


def sede_galley_la(b, x, y, z, rz):
    """Gran edificio del gremio: nave principal con boveda roja, pabellon central con cupula,
    portal con puertas dobles, escalinata y emblema del gremio. Mira hacia +y local."""
    with b.en(x, y, z, rz):
        W, D = 20.0, 7.0
        b.box(W + .8, D + .8, 1.3, (0, 0, 0), "piedra_osc")
        b.box(W, D, 12.0, (0, 0, 0), "piedra")
        for sx in (-1, 1):
            b.box(2.4, D + .5, 12.3, (sx * (W / 2 - .7), 0, 0), "piedra_c")
        for fl in range(3):
            for sy in (-1, 1):
                for k in range(-4, 5):
                    xx = k * 2.1
                    if abs(xx) > W / 2 - 2.0 or (k == 0 and sy > 0 and fl < 2):
                        continue
                    zz = 1.8 + fl * 3.6
                    b.box(1.5, .28, 2.2, (xx, sy * (D / 2 + .02), zz), "marfil")
                    b.box(1.05, .34, 1.7, (xx, sy * (D / 2 + .05), zz + .3), "luz" if (k + fl) % 3 else "vidrio")
                    b.cyl(.55, .55, .3, (xx, sy * (D / 2 + .05), zz + 1.9), "marfil", n=8, rx=-PI / 2)
        # portal con pilastras, puertas dobles y frontón
        for sx in (-1, 1):
            b.cyl(.55, .5, 7.0, (sx * 3.2, D / 2 + 1.6, 1.0), "marfil", n=10)
            b.box(1.5, 1.5, .5, (sx * 3.2, D / 2 + 1.6, 8.0), "piedra_c")
        b.box(8.6, 3.0, .8, (0, D / 2 + 1.5, 8.5), "piedra_c")
        b.gable(8.6, 3.2, 1.9, (0, D / 2 + 1.5, 9.3), "teja", rz=PI / 2)
        for sx in (-1, 1):
            b.box(2.0, .35, 5.4, (sx * 1.05, D / 2 + .02, 1.0), "madera")
        b.cyl(2.1, 2.1, .35, (0, D / 2 + .02, 6.4), "madera", n=14, rx=-PI / 2)
        engranaje(b, (0, D / 2 + 1.7, 10.6), 1.5)
        for k in range(6):
            b.box(9.4 - k * .5, 1.0, .25, (0, D / 2 + 3.2 + k * .8, .9 - .25 * (k + 1)), "piedra_c")
        # boveda a lo largo con arcos en las cabeceras
        vault(b, D + 1.4, W + 1.4, (D + 1.4) * .42, (0, 0, 12.0), "teja", rz=PI / 2)
        # pabellon central con tambor y cupula
        b.cyl(5.0, 5.0, 8.0, (0, 0, 12.5), "piedra_c", n=20)
        for k in range(10):
            a = TAU * k / 10
            b.box(.9, .9, 8.0, (5.0 * math.cos(a), 5.0 * math.sin(a), 12.5), "piedra", rz=a)
            b.box(1.0, .35, 2.3, (4.95 * math.cos(a + .31), 4.95 * math.sin(a + .31), 15.0), "vidrio", rz=a + .31)
        b.cyl(5.6, 5.6, .6, (0, 0, 20.4), "marfil", n=20)
        cupula(b, 5.2, (0, 0, 21.0), "naranja", "dorado", n=20, achatar=.95)
        b.cyl(1.0, 1.0, 2.0, (0, 0, 26.0), "marfil", n=8)
        b.esfera(.9, (0, 0, 28.4), "dorado", n=6)
        for sx in (-1, 1):                         # mastiles con banderas
            b.cyl(.12, .1, 7.0, (sx * (W / 2 - 1.0), D / 2 - .6, 12.5), "madera", n=4)
            b.box(.1, 2.6, 1.5, (sx * (W / 2 - 1.0), D / 2 + .7, 17.8), "azul")


# --------------------------------------------------------------------------
# CIUDAD: parcelas, canales, casas por filas, plazas, puentes
# --------------------------------------------------------------------------
def sectores_tierra():
    res = []
    for i, ac in enumerate(CENTROS):
        a0 = BAHIAS[i] + MEDIO
        a1 = BAHIAS[(i + 1) % 3] - MEDIO + (TAU if i == 2 else 0)
        res.append((a0, a1, ac))
    return res


def bloques_de(a0, a1, ac):
    """Tres parcelas por sector: izquierda, central (avenida) y derecha."""
    return [(a0, ac - OFF_CANAL - MEDIO_CANAL, False),
            (ac - OFF_CANAL + MEDIO_CANAL, ac + OFF_CANAL - MEDIO_CANAL, True),
            (ac + OFF_CANAL + MEDIO_CANAL, a1, False)]


def bandas_agua():
    """(r0, r1, nivel de agua) de los canales secundarios, escalonados con las terrazas."""
    return [(r0, r1 if r1 < R_ISLA else R_ISLA + 5.0, z - 2.2) for r0, r1, z in NIVELES]


def base_isla(b):
    b.lathe([(0.0, -44), (48, -34), (74, -19), (R_ISLA + .8, -9), (R_ISLA + .8, -2.0)], (0, 0, 0), "roca", n=96)
    b.disco(R_ISLA + .8, -2.2, .2, "roca_osc", n=96)
    for zr_, rr_ in ((-12.0, R_ISLA - 1.2), (-20.0, R_ISLA - 6.6), (-27.0, R_ISLA - 17.0), (-33.0, R_ISLA - 30.0)):
        b.cyl(rr_ + .35, rr_ + .1, .9, (0, 0, zr_), "roca_osc", n=96)       # estratos de roca
    # canal anular (foso del tambor) y diques
    b.sector(R_TAMBOR - .3, R_CANAL_EXT + .3, 0, TAU, -2, 2.8, "agua", paso=TAU / 72)
    for i, ab in enumerate(BAHIAS):
        b.sector(R_CANAL_EXT - .2, R_ISLA + 11.0, ab - MEDIO, ab + MEDIO, -2, 2.8,
                 "piedra_seca" if i == 1 else "agua", paso=MEDIO / 3)
    for a0, a1, ac in sectores_tierra():
        # anillo de plaza: la cima de la colina
        b.sector(R_CANAL_EXT, R_PLAZA, a0, a1, -9, 9.0, "roca", paso=math.radians(4))
        b.sector(R_CANAL_EXT, R_PLAZA, a0, a1, 0, Z_PLAZA, "muelle", top="adoquin_c")
        for A0, A1, med in bloques_de(a0, a1, ac):
            for r0, r1, z in NIVELES:
                b.sector(r0, r1, A0, A1, -9, 9.0, "roca", paso=math.radians(4))
                b.sector(r0, r1, A0, A1, 0, z, "muelle", top="calle")
        for ca in (ac - OFF_CANAL, ac + OFF_CANAL):
            for r0, r1, zw in bandas_agua():
                b.sector(r0 - .1, r1, ca - MEDIO_CANAL, ca + MEDIO_CANAL, zw - 3.0, 3.0, "agua",
                         paso=MEDIO_CANAL / 2)


def cascadas_canales(b):
    """Cascadas en los saltos entre terrazas: el agua baja de la cima hasta el mar."""
    saltos = [(R_PLAZA, Z_PLAZA - .6, NIVELES[0][2] - 2.2)]
    for (r0, r1, z), (q0, q1, zq) in zip(NIVELES, NIVELES[1:]):
        saltos.append((r1, z - 2.2, zq - 2.2))
    for a0, a1, ac in sectores_tierra():
        for ca in (ac - OFF_CANAL, ac + OFF_CANAL):
            for rb, z_alto, z_bajo in saltos:
                ancho = 2 * rb * math.sin(MEDIO_CANAL) - .4
                with b.en(0, 0, 0, ca):
                    b.box(.7, ancho, z_alto - z_bajo, (rb + .15, 0, z_bajo), "cascada")
                    b.box(2.2, ancho, .08, (rb + 1.4, 0, z_bajo + .02), "espuma")


def escalera_avenida(b, ac, rb, z_alto, z_bajo, run=4.6, ancho=AVE_W):
    """Escalinata de la avenida en un salto de terraza: el peldano alto pegado al muro (radio rb)."""
    n = max(4, int(round((z_alto - z_bajo) / .5)))
    dz = (z_alto - z_bajo) / n
    with b.en(0, 0, 0, ac):
        for k in range(1, n + 1):
            x0 = rb + run * (1 - k / n)
            b.box(run / n + .02, ancho, k * dz, (x0 + run / (2 * n), 0, z_bajo), "adoquin_c")
        for sy in (-1, 1):
            b.beam((rb, sy * (ancho / 2 + .3), z_alto + .7), (rb + run, sy * (ancho / 2 + .3), z_bajo + .7), .5, "marfil")
            b.box(.9, .9, 1.7, (rb + .2, sy * (ancho / 2 + .3), z_alto - .2), "piedra_c")
            b.box(.9, .9, 1.4, (rb + run, sy * (ancho / 2 + .3), z_bajo - .2), "piedra_c")


def muros_terraza(b, rng):
    """Relieve de los muros de contencion: cornisa, balaustrada, pilastras y arcadas."""
    saltos = [(R_PLAZA, Z_PLAZA, NIVELES[0][2])]
    for (r0, r1, z), (q0, q1, zq) in zip(NIVELES, NIVELES[1:]):
        saltos.append((r1, z, zq))
    for a0, a1, ac in sectores_tierra():
        for A0, A1, med in bloques_de(a0, a1, ac):
            for rb, z_hi, z_lo in saltos:
                if rb == R_PLAZA:
                    A0_, A1_ = a0, a1          # el muro de la plaza recorre todo el sector
                    if (A0, A1, med) != bloques_de(a0, a1, ac)[0]:
                        continue
                else:
                    A0_, A1_ = A0, A1
                b.sector(rb - .8, rb, A0_, A1_, z_hi, .35, "marfil", paso=math.radians(4))
                b.sector(rb - .5, rb - .2, A0_, A1_, z_hi + 1.05, .15, "marfil", paso=math.radians(4))
                b.sector(rb, rb + .35, A0_, A1_, z_hi - .5, .5, "piedra_c", paso=math.radians(4))
                L = (A1_ - A0_) * rb
                m = int(L / 5.0)
                for k in range(m):
                    a = A0_ + (A1_ - A0_) * (k + .5) / m
                    if (med or rb == R_PLAZA) and ang_diff(a, ac) < (4.4 / rb):
                        continue
                    if rb == R_PLAZA and any(abs(((a - ca + PI) % TAU) - PI) < (6.0 / rb) for ca in
                                             (ac - OFF_CANAL, ac + OFF_CANAL)):
                        continue
                    x, y = pol(rb, a)
                    with b.en(x, y, z_lo, a - PI / 2):
                        h_ = z_hi - z_lo
                        b.box(.9, .7, h_ - .1, (-2.6, .15, 0), "piedra_c")
                        b.box(2.8, .3, h_ - 1.0, (0, .05, 0.1), "oscuro")
                        b.cyl(1.4, 1.4, .3, (0, .05, h_ - 1.0 + .1), "oscuro", n=10, rx=-PI / 2)
                        x2, y2 = pol(rb - .45, a)
                    xb, yb = pol(rb - .5, a)
                    b.box(.55, .55, 1.1, (xb, yb, z_hi + .35), "marfil", rz=a)


def detalles_suelo(b, rng):
    for a0, a1, ac in sectores_tierra():
        # damero azul/marfil en el anillo de plaza
        paso = math.radians(2.5)
        n = int((a1 - a0) / paso)
        for k in range(n):
            b.sector(R_CANAL_EXT + 1.6, R_CANAL_EXT + 3.6, a0 + k * paso, a0 + (k + 1) * paso, Z_PLAZA, .05,
                     "azul" if k % 2 else "marfil", paso=paso)
        for k in range(0, n, 2):
            b.sector(R_PLAZA - 3.2, R_PLAZA - 2.6, a0 + k * paso, a0 + (k + 1) * paso, Z_PLAZA, .05, "teja_c", paso=paso)
        # bordillo y balaustrada sobre el foso del tambor
        b.sector(R_CANAL_EXT, R_CANAL_EXT + .7, a0, a1, Z_PLAZA, .35, "marfil", paso=math.radians(4))
        b.sector(R_CANAL_EXT + .1, R_CANAL_EXT + .4, a0, a1, Z_PLAZA + 1.05, .15, "marfil", paso=math.radians(4))
        m = int((a1 - a0) * R_CANAL_EXT / 2.6)
        for k in range(m):
            a = a0 + (a1 - a0) * (k + .5) / m
            if ang_diff(a, ac) < .2 or any(ang_diff(a, ab) < MEDIO + .02 for ab in BAHIAS):
                continue
            x, y = pol(R_CANAL_EXT + .25, a)
            b.box(.45, .45, 1.1, (x, y, Z_PLAZA + .35), "marfil", rz=a)
        # arcadas del muro del foso (plaza -> canal) con cascadas cada tres
        for k in range(int((a1 - a0) / math.radians(7.5))):
            a = a0 + math.radians(4) + k * math.radians(7.5)
            if ang_diff(a, ac) < .2 or any(ang_diff(a, ab) < MEDIO + .06 for ab in BAHIAS) or a > a1 - .05:
                continue
            with b.en(0, 0, 0, a - PI / 2):
                b.box(3.0, .35, 6.0, (0, R_CANAL_EXT - .1, .9), "oscuro")
                b.cyl(1.5, 1.5, .35, (0, R_CANAL_EXT - .1, 6.9), "oscuro", n=10, rx=-PI / 2)
                b.box(1.0, .8, Z_PLAZA - .5, (-2.1, R_CANAL_EXT - .35, 0), "piedra_c")
                if k % 3 == 1:
                    b.box(1.8, .5, Z_PLAZA - 1.5, (0, R_CANAL_EXT - .45, 1.0), "cascada")
        # muralla baja con almenas, solo sobre tierra (los canales quedan abiertos al mar) y con hueco para el tren
        for A0, A1, med in bloques_de(a0, a1, ac):
            for t0, t1 in tramos_muralla(A0, A1):
                b.sector(R_ISLA - 1.4, R_ISLA, t0, t1, G, 1.5, "blanca", paso=math.radians(4))
                m = max(1, int((t1 - t0) * (R_ISLA - .7) / 2.6))
                for k in range(m):
                    a = t0 + (t1 - t0) * (k + .5) / m
                    x, y = pol(R_ISLA - .7, a)
                    b.box(1.1, 1.5, .9, (x, y, G + 1.5), "blanca", rz=a)
        # avenida: pavimento por terraza + escalinatas en los saltos
        with b.en(0, 0, 0, ac):
            for r0, r1, z in NIVELES:
                b.box(r1 - r0 - .2, AVE_W, .11, ((r0 + r1) / 2, 0, z), "adoquin_c")
                for sy in (-1, 1):
                    b.box(r1 - r0 - .2, .4, .14, ((r0 + r1) / 2, sy * AVE_W / 2, z), "marfil")
        escalera_avenida(b, ac, R_PLAZA, Z_PLAZA, NIVELES[0][2])
        for (r0, r1, z), (q0, q1, zq) in zip(NIVELES, NIVELES[1:]):
            escalera_avenida(b, ac, r1, z, zq)
        # farolas de la avenida y de los muelles
        for r in (41 + SH, 48 + SH, 54 + SH, 63 + SH, 70 + SH, 74 + SH):
            for sy in (-1, 1):
                x, y = rot2(r, sy * (AVE_W / 2 + .6), ac)
                farol(b, x, y, nivel(r))
        for ca in (ac - OFF_CANAL, ac + OFF_CANAL):
            for r in (41 + SH, 47 + SH, 58 + SH, 64 + SH, 69 + SH):
                for sgn in (-1, 1):
                    x, y = rot2(r, sgn * (r * math.sin(MEDIO_CANAL) + 1.0), ca)
                    farol(b, x, y, nivel(r), 4.4)
            for r in (40 + SH, 44.5 + SH, 49 + SH, 58 + SH, 62 + SH, 66 + SH, 69.5 + SH):
                for sgn in (-1, 1):
                    x, y = rot2(r, sgn * (r * math.sin(MEDIO_CANAL) + .5), ca)
                    noray(b, x, y, nivel(r))
            # espuma pegada a los muros, a la altura del agua de cada terraza
            for r0, r1, zw in bandas_agua():
                for sgn in (-1, 1):
                    with b.en(0, 0, zw + .01, ca):
                        rm = (r0 + r1) / 2
                        b.box(r1 - r0 - .3, .5, .04, (rm, sgn * (rm * math.sin(MEDIO_CANAL) - .3), 0), "espuma")


def es_explanada(ac, med, fi):
    """Filas exteriores sin casas: explanadas abiertas. El sector de llegada (hacia el hub) queda libre entero."""
    return fi >= 3 and (med or ac == CENTROS[0])


def hitos_ciudad(b):
    for nombre, x, y, a, r in puntos_hito():
        sede_galley_la(b, x, y, nivel(r), a - PI / 2 + PI)      # fachada hacia el tambor
        b.tag("HITO_SedeGalleyLa", (x, y, nivel(r) + 1.0), 6)


def calles_anulares(b):
    """Pavimento claro en los huecos entre filas de casas: son las calles para caminar."""
    mitad = PROF_FILA / 2 + .5
    huellas = [(rr - mitad, rr + mitad) for rr in FILAS]
    for a0, a1, ac in sectores_tierra():
        for A0, A1, med in bloques_de(a0, a1, ac):
            for r0, r1, z in NIVELES:
                libres, cur = [], r0
                for f0, f1 in huellas:
                    if f1 <= r0 or f0 >= r1:
                        continue
                    if f0 > cur:
                        libres.append((cur, f0))
                    cur = max(cur, f1)
                if cur < r1:
                    libres.append((cur, r1))
                for f0, f1 in libres:
                    if f1 - f0 < .8:
                        continue
                    b.sector(f0 + .1, f1 - .1, A0 + .012, A1 - .012, z, .05, "adoquin_c", paso=math.radians(4))
                    b.sector(f0 + .1, f0 + .35, A0 + .012, A1 - .012, z, .08, "marfil", paso=math.radians(4))
                    b.sector(f1 - .35, f1 - .1, A0 + .012, A1 - .012, z, .08, "marfil", paso=math.radians(4))


def explanadas(b, rng):
    """Grandes explanadas abiertas junto a la muralla (como la zona de inicio del antiguo Water 7)."""
    r0, r1 = NIVELES[-1][0] + .5, R_ISLA - 1.8
    for a0, a1, ac in sectores_tierra():
        for A0, A1, med in bloques_de(a0, a1, ac):
            if not es_explanada(ac, med, 3):
                continue
            aa, bb = A0 + .015, A1 - .015
            b.sector(r0, r1, aa, bb, G, .17, "adoquin_c", paso=math.radians(4))
            b.sector(r0, r0 + .5, aa, bb, G, .20, "marfil", paso=math.radians(4))
            b.sector(r1 - .5, r1, aa, bb, G, .20, "marfil", paso=math.radians(4))
            # damero en dos aros concentricos
            for rr_, ww in ((r0 + 3.2, 1.2), (r1 - 3.2, 1.2)):
                n = int((bb - aa) * rr_ / 2.4)
                for k in range(n):
                    b.sector(rr_, rr_ + ww, aa + (bb - aa) * k / n, aa + (bb - aa) * (k + 1) / n, G, .23,
                             "azul" if k % 2 else "marfil", paso=math.radians(4))
            # radios de adoquin claro
            n = max(2, int((bb - aa) / math.radians(5)))
            for k in range(1, n):
                a = aa + (bb - aa) * k / n
                if (med and ang_diff(a, ac) < (AVE_W / 2 + 1.2) / (68 + SH)) or ang_diff(a, angulo_tren()) < 5.0 / (68 + SH):
                    continue
                x, y = pol((r0 + r1) / 2, a)
                b.box(r1 - r0 - 1.2, .22, .23, (x, y, G), "marfil", rz=a)
            # arboles y bancos en el borde interior, farolas en el exterior
            L = (bb - aa) * (r0 + 1.6)
            for k in range(int(L / 7.5)):
                a = aa + (bb - aa) * (k + .5) / int(L / 7.5)
                if med and ang_diff(a, ac) < (AVE_W / 2 + 1.5) / r0:
                    continue
                x, y = pol(r0 + 1.6, a)
                if k % 2 == 0:
                    b.cyl(.9, .8, .9, (x, y, G), "piedra_c", n=8)
                    b.cyl(.6, .6, 1.8, (x, y, G + .9), "marfil", n=8)
                else:
                    b.box(2.4, .7, .5, (x, y, G + .3), "madera_c", rz=a + PI / 2)
            L2 = (bb - aa) * (r1 - 1.2)
            for k in range(int(L2 / 12)):
                a = aa + (bb - aa) * (k + .5) / int(L2 / 12)
                if med and ang_diff(a, ac) < (AVE_W / 2 + 1.5) / r1:
                    continue
                x, y = pol(r1 - 1.2, a)
                farol(b, x, y, G, 4.6)
            # monumento central (solo en bloques laterales; la plaza ocupa el eje)
            if not med:
                am = (A0 + A1) / 2
                x, y = pol((r0 + r1) / 2, am)
                with b.en(x, y, G):
                    b.disco(2.6, 0, .5, "marfil", n=16)
                    b.disco(1.7, .5, .5, "piedra_c", n=16)
                    b.box(1.3, 1.3, 7.0, (0, 0, 1.0), "blanca")
                    b.cyl(.9, 0.0, 2.2, (0, 0, 8.0), "dorado", n=4)


def zonas_juego(b, rng):
    """Spawn, misiones, teletransporte, prueba de raza, jefe, zonas de mobs y secretos."""
    def av(ac, x, y):
        return rot2(x, y, ac)

    ac0, ac1, ac2 = CENTROS
    # llegada: spawn del jugador + tablon de la mision 1 + pilar de teletransporte
    sx, sy = av(ac0, 68.0 + SH, -13.0)
    b.tag("SPAWN_Jugador", (sx, sy, G), 6)
    b.tag("ZONA_Segura", (*av(ac0, 68.0 + SH, 0.0), G), 22)
    x, y = av(ac0, 67.0 + SH, -7.6)
    tablon_misiones(b, x, y, G, ac0 + PI)
    b.tag("NPC_Misiones", (x, y, G), 3, mision=1, nivel_req=0)
    x, y = av(ac0, 67.0 + SH, 8.4)
    pilar_teletransporte(b, x, y, G)
    b.tag("NPC_Teletransporte", (x, y, G), 4)
    # mision 2 (nivel 15) y mision 3 (nivel 35) en las otras explanadas
    for ac, num, niv in ((ac1, 2, 15), (ac2, 3, 35)):
        x, y = av(ac, 67.0 + SH, -7.6)
        tablon_misiones(b, x, y, G, ac + PI)
        b.tag(f"NPC_Mision{num}", (x, y, G), 3, mision=num, nivel_req=niv)
    # prueba de raza: pabellon en el anillo de plaza del sector 3
    xr, yr = pol((R_CANAL_EXT + R_PLAZA) / 2 - .2, ac2 + .56)
    pabellon_prueba(b, xr, yr, Z_PLAZA, ac2 + .56 - PI / 2)
    b.tag("NPC_Raza", (xr, yr, Z_PLAZA + 1.0), 4)
    b.tag("PRUEBA_Raza_Inicio", (*pol(R_PLAZA - 1.6, ac2 + .56), Z_PLAZA), 3)
    # jefe: camara de presentacion y entrada a la arena (sobre el tambor)
    b.tag("BOSS_Camara", (*pol(R_MESETA - 1.0, ac1), DZ + 6.0), 2)
    b.tag("BOSS_Entrada", (*pol(R_MESETA + .5, ac1), DZ), 3)
    # zonas de mobs: nivel 1 en las explanadas (sectores 2 y 3), nivel 2 en las terrazas de la ciudad
    k = 0
    for ac in (ac1, ac2):
        for off in (-13.0, 13.0):
            k += 1
            b.tag(f"MOB_Nivel1_Zona{k}", (*av(ac, 68.0 + SH, off), G), 9, nivel_mob=1)
    for k, (ac, da, r) in enumerate(((ac0, -.64, 50.0 + SH), (ac0, .64, 50.0 + SH), (ac1, .64, 54.0 + SH), (ac2, -.64, 54.0 + SH)), 1):
        b.tag(f"MOB_Nivel2_Zona{k}", (*pol(r, ac + da), nivel(r)), 7, nivel_mob=2)


def guirnaldas(b, rng):
    """Banderines entre las farolas, cruzando los canales secundarios."""
    cols = ["rojo", "amarillo", "azul", "marfil", "teja_c"]
    for a0, a1, ac in sectores_tierra():
        for ca in (ac - OFF_CANAL, ac + OFF_CANAL):
            for r in (47.0 + SH, 58.0 + SH, 64.0 + SH, 69.0 + SH):
                z = nivel(r) + 5.4
                w = r * math.sin(MEDIO_CANAL) + 1.0
                with b.en(0, 0, 0, ca):
                    prev = None
                    for j in range(13):
                        t = j / 12
                        y = -w + 2 * w * t
                        zz = z - 1.4 * 4 * t * (1 - t)
                        p = (r, y, zz)
                        if prev:
                            b.beam(prev, p, .1, "hierro")
                        if 0 < j < 12:
                            b.box(.08, .55, .7, (r, y, zz - .75), cols[(j + int(r)) % 5])
                        prev = p


def compuertas_canal(b):
    """Compuertas de hierro con volante en el borde superior de cada salto de agua."""
    saltos = [(R_PLAZA, NIVELES[0][2] - 2.2)] + [(r1, z - 2.2) for (r0, r1, z) in NIVELES[:-1]]
    for a0, a1, ac in sectores_tierra():
        for ca in (ac - OFF_CANAL, ac + OFF_CANAL):
            for rb, zw in saltos:
                w = rb * math.sin(MEDIO_CANAL)
                with b.en(0, 0, 0, ca):
                    for sg in (-1, 1):
                        b.box(.9, .9, 3.6, (rb - .2, sg * (w - .3), zw - .4), "metal")
                    b.box(.8, 2 * w - .4, .45, (rb - .2, 0, zw + 3.2), "hierro")
                    b.cyl(.9, .9, .25, (rb - .2, 0, zw + 3.65), "bronce", n=10)


def paseo_exterior(b, rng):
    """Paseo de la muralla: arboles, bancos y farolas, y estandartes en las avenidas."""
    for a0, a1, ac in sectores_tierra():
        for A0, A1, med in bloques_de(a0, a1, ac):
            L = (A1 - A0) * (R_ISLA - 3.1)
            n = int(L / 6.0)
            for k in range(n):
                a = A0 + (A1 - A0) * (k + .5) / n
                if (ang_diff(a, ac) < (AVE_W / 2 + 1.0) / (R_ISLA - 3.1) or min(a - A0, A1 - a) < 4.2 / (R_ISLA - 3.1)
                        or ang_diff(a, angulo_tren()) < 5.0 / (R_ISLA - 3.1)):
                    continue
                x, y = pol(R_ISLA - 3.1, a)
                if k % 3 == 0:
                    b.box(1.5, 1.5, 1.5, (x, y, G), "madera_c", rz=a)
                    b.cyl(.7, .7, 1.2, (x + 1.2 * math.cos(a + PI / 2), y + 1.2 * math.sin(a + PI / 2), G), "madera", n=8)
                elif k % 3 == 1:
                    b.box(2.2, .7, .5, (x, y, G + .3), "madera_c", rz=a + PI / 2)
                else:
                    farol(b, x, y, G, 4.2)
        for r in (44.5 + SH, 56.0 + SH, 68.0 + SH):
            for sy in (-1, 1):
                x, y = rot2(r, sy * (AVE_W / 2 + 1.4), ac)
                z = nivel(r)
                b.cyl(.14, .1, 6.0, (x, y, z), "madera", n=5)
                b.box(.12, 1.4, 3.2, (x, y, z + 2.4), rng.choice(["rojo", "azul", "amarillo"]), rz=ac)


def puntos_hito():
    """Sede de Galley-La: en la terraza central del sector 2 (parcela izquierda), mirando hacia el tambor."""
    a0, a1, ac = sectores_tierra()[1]
    A0, A1, med = bloques_de(a0, a1, ac)[0]
    a = (A0 + A1) / 2
    r = FILAS[2]
    return [("sede", *pol(r, a), a, r)]


def casas_ciudad(b, rng):
    plazas = [pol(PLAZA_R, c) for c in CENTROS]
    hitos = [(h[1], h[2]) for h in puntos_hito()]
    n_casas = 0
    for a0, a1, ac in sectores_tierra():
        for A0, A1, med in bloques_de(a0, a1, ac):
            for fi, rr in enumerate(FILAS):
                if es_explanada(ac, med, fi):
                    continue
                m = 1.3 / rr
                lo, hi = A0 + m, A1 - m
                arco = rr * (hi - lo)
                if arco < 6:
                    continue
                anchos, tot = [], 0.0
                while True:
                    w = rng.uniform(4.6, 7.2)
                    if tot + w + GAP_MIN * (len(anchos) + 2) > arco:
                        break
                    anchos.append(w)
                    tot += w
                if not anchos:
                    continue
                gap = (arco - tot) / len(anchos)
                cur = 0.0
                for w in anchos:
                    centro = cur + (w + gap) / 2
                    cur += w + gap
                    a = lo + centro / rr
                    x, y = pol(rr, a)
                    if med and ang_diff(a, ac) < (AVE_W / 2 + .8 + w / 2) / rr:
                        continue
                    if any(math.hypot(x - px, y - py) < 8.2 + w * .3 for px, py in plazas):
                        continue
                    if any(math.hypot(x - px, y - py) < 12.5 + w * .3 for px, py in hitos):
                        continue
                    if rng.random() < .18:       # solar vacio (calle ancha), sin jardines
                        continue
                    h = rng.uniform(*ALTURAS[fi])
                    with b.en(x, y, nivel(rr), a - PI / 2):
                        casa(b, w, PROF_FILA, h, rng, fi)
                    n_casas += 1
    return n_casas


def plazas_distrito(b, rng):
    for i, ac in enumerate(CENTROS):
        x0, y0 = pol(PLAZA_R, ac)
        with b.en(x0, y0, nivel(PLAZA_R), ac):
            b.disco(5.0, 0, .30, "adoquin_c", n=32)
            b.sector(4.1, 4.5, 0, TAU, 0, .34, "azul", paso=TAU / 32)
            for k in range(12):
                a = TAU * k / 12
                b.box(1.1, .3, .14, (3.4 * math.cos(a), 3.4 * math.sin(a), .30), "teja_c", rz=a)
            # fuente central de tres niveles
            b.cyl(2.4, 2.2, .9, (0, 0, .3), "marfil", n=18)
            b.disco(2.0, .9, .1, "cascada", n=18)
            b.cyl(.55, .4, 2.2, (0, 0, .9), "piedra_c", n=10)
            b.lathe([(.4, 0), (1.6, .45), (2.0, .9), (1.7, .9), (1.2, .6), (0, .5)], (0, 0, 2.8), "marfil", n=14)
            b.cyl(.7, 0, 3.0, (0, 0, 3.4), "cristal", n=6)
            for k in range(8):
                a = TAU * (k + .5) / 8
                if ang_diff(a, 0) < .35 or ang_diff(a, PI) < .35:
                    continue
                cx, cy = 4.6 * math.cos(a), 4.6 * math.sin(a)
                b.cyl(.3, .25, 3.4, (cx, cy, 0), "marfil", n=8)
                b.cyl(.45, .45, .25, (cx, cy, 3.4), "bronce", n=8)
            for a in (PI / 4, -PI / 4, 3 * PI / 4, -3 * PI / 4):
                farol(b, 3.5 * math.cos(a), 3.5 * math.sin(a), 0, 4.6)
            for a in (PI / 2, -PI / 2):
                b.box(2.0, .6, .5, (0, 3.8 * math.sin(a), .3), "madera_c")
                arbol(b, 2.6, 3.9 * math.sin(a), 0, rng, .7)


def mercado_y_arboles(b, rng):
    r = (R_CANAL_EXT + R_PLAZA) / 2
    for a0, a1, ac in sectores_tierra():
        n = int((a1 - a0) * r / 7.5)
        for k in range(n):
            a = a0 + .05 + (a1 - a0 - .1) * (k + .5) / n
            if ang_diff(a, ac) < .2 or any(ang_diff(a, ca) < .13 for ca in (ac - OFF_CANAL, ac + OFF_CANAL)):
                continue
            x, y = pol(r, a)
            if k % 2 == 0:
                farol(b, x, y, Z_PLAZA, 4.4)
            else:
                puesto(b, x, y, Z_PLAZA, a - PI / 2, k)
        for k in range(10):
            a = a0 + (a1 - a0) * (k + .5) / 10
            if ang_diff(a, ac) < .2:
                continue
            x, y = pol(R_PLAZA - 1.6, a)
            b.box(2.0, .6, .5, (x, y, Z_PLAZA), "madera_c", rz=a)


def puentes_y_arcos(b, rng):
    # escalinatas al tambor (sobre el foso)
    for c in CENTROS:
        x, y = pol((R_TAMBOR + R_CANAL_EXT) / 2 + .6, c)
        puente_escalinata(b, (x, y, Z_PLAZA), c - PI / 2, R_CANAL_EXT - R_TAMBOR + 2.4, 7.0, DZ - Z_PLAZA)
    for k in range(7):                       # gondolas en el foso del tambor
        a = TAU * (k + .5) / 7
        if any(ang_diff(a, ab) < MEDIO + .05 for ab in BAHIAS):
            continue
        x, y = pol(25.0, a)
        gondola(b, x, y, AGUA_Z + .1, a + PI / 2, rng)
    # puentes de peaje sobre los diques, junto al foso (muy altos sobre el agua)
    for ab in BAHIAS:
        r = (R_CANAL_EXT + R_PLAZA) / 2
        x, y = pol(r, ab)
        largo = 2 * r * math.sin(MEDIO) + 3.4
        puente_arco(b, (x, y, Z_PLAZA), ab, largo, 6.4, 4.6, peaje=True, espesor=Z_PLAZA - .5)
    # puentes de piedra sobre los canales secundarios (a la altura de cada terraza)
    for a0, a1, ac in sectores_tierra():
        for ca in (ac - OFF_CANAL, ac + OFF_CANAL):
            for r in PUENTES_SEC:
                x, y = pol(r, ca)
                largo = 2 * r * math.sin(MEDIO_CANAL) + 3.6
                puente_arco(b, (x, y, nivel(r)), ca, largo, 3.0 if r < 60 + SH else 4.2, 2.6 + .12 * largo / 2)
            r = R_ISLA
            with b.en(0, 0, G, ca):
                hwc = r * math.sin(MEDIO_CANAL) + 1.6
                for sg in (-1, 1):
                    b.box(2.2, 2.2, 10.5, (r, sg * hwc, 0), "piedra_c")
                    b.cyl(1.5, 1.5, .6, (r, sg * hwc, 10.5), "marfil", n=8)
                    b.esfera(.8, (r, sg * hwc, 11.6), "dorado", n=6)
                b.box(2.4, 2 * hwc, 1.4, (r, 0, 9.6), "piedra_c")
                b.box(2.8, 2 * hwc + .6, .5, (r, 0, 11.0), "marfil")
                b.box(.5, 4.0, 2.6, (r + 1.3, 0, 7.0), "tela_roja")
                for sg in (-1, 1):                    # hojas de la puerta marina, abiertas contra el muro
                    b.box(6.5, .5, 9.0, (r - 4.2, sg * (r * math.sin(MEDIO_CANAL) - .5), -G + AGUA_Z + .2), "madera")
                    b.box(6.6, .6, .4, (r - 4.2, sg * (r * math.sin(MEDIO_CANAL) - .5), 4.0), "hierro")
            for r_ in (47.0 + SH, 58.0 + SH, 69.5 + SH):
                for off in (-1, 1):
                    if rng.random() < .6:
                        x, y = rot2(r_, off * (r_ * math.sin(MEDIO_CANAL) - 1.6), ca)
                        gondola(b, x, y, agua_top(r_) + .1, ca + PI / 2 + rng.uniform(-.06, .06), rng)


def rocas_borde(b, rng):
    """Peñascos al pie de la muralla: da relieve a la silueta de la isla."""
    for k in range(48):
        a = TAU * k / 48 + rng.uniform(-.03, .03)
        if any(ang_diff(a, ab) < MEDIO + .04 for ab in BAHIAS):
            continue
        r = 78.2 + rng.uniform(0, 2.0)
        x, y = pol(r, a)
        s = rng.uniform(1.8, 3.6)
        b.cyl(s * 1.6, s * .8, s * 2.4, (x, y, -5.5), "roca", n=6, rz=rng.uniform(0, 1))
        if rng.random() < .35:
            b.esfera(s * .6, (x, y, -5.5 + s * 2.4), "verde_osc", n=6, achatar=.6)


# --------------------------------------------------------------------------
# TREN MARITIMO: linea recta sobre arcos desde la estacion, saliendo por la muralla hacia el mar
# --------------------------------------------------------------------------
def angulo_tren():
    """Angulo de la via del tren: primera parcela del sector de llegada, a un cuarto de su anchura."""
    a0, a1, ac = sectores_tierra()[0]
    A0, A1, med = bloques_de(a0, a1, ac)[0]
    return A0 + .27 * (A1 - A0)


def tramos_muralla(A0, A1):
    """Trozos de muralla de una parcela, dejando el hueco de la via del tren."""
    at, g = angulo_tren(), 3.4 / (R_ISLA - .7)
    if A0 + .02 < at - g and at + g < A1 - .02:
        return [(A0, at - g), (at + g, A1)]
    return [(A0, A1)]


def tren_marino(b, rng):
    """Estacion en la explanada, tren detenido en el anden y via recta sobre arcos hacia el mar."""
    at = angulo_tren()
    r_est0, r_est1 = R_ISLA - 17.0, R_ISLA - 3.0
    largo_via = 84.0
    with b.en(0, 0, 0, at):                      # x = radio, y = tangente
        # anden y marquesina
        b.box(r_est1 - r_est0, 11.0, .6, ((r_est0 + r_est1) / 2, 0, G), "piedra_c")
        b.box(r_est1 - r_est0, 3.6, .35, ((r_est0 + r_est1) / 2, 0, G + .6), "adoquin_c")
        for k in range(5):
            xx = r_est0 + 2.0 + k * (r_est1 - r_est0 - 4.0) / 4
            for sy in (-1, 1):
                b.cyl(.38, .32, 6.2, (xx, sy * 4.9, G + .6), "marfil", n=8)
        for sy in (-1, 1):
            b.box(r_est1 - r_est0 + .6, .8, .5, ((r_est0 + r_est1) / 2, sy * 4.9, G + 6.8), "piedra_c")
        vault(b, 11.2, r_est1 - r_est0 + 1.0, 4.4, ((r_est0 + r_est1) / 2, 0, G + 7.3), "teja", rz=PI / 2)
        for k in range(3):
            farol(b, r_est0 + 4 + k * 4.5, 5.3, G + .6, 3.6)
        # cartel de la estacion y banco
        b.box(.35, 7.0, 2.2, (r_est0 + .6, 0, G + 8.6), "azul_noche")
        b.box(.4, 6.0, 1.4, (r_est0 + .6, 0, G + 9.0), "dorado")
        b.box(.7, 2.6, .5, (r_est0 + 5, -4.4, G + 1.0), "madera_c")
        # via: balasto, travesaños y carriles, saliendo por el hueco de la muralla
        r_ini, r_fin = r_est0 - 2.0, R_ISLA + largo_via
        zr = G + .6
        b.box(r_fin - r_ini, 3.6, .3, ((r_ini + r_fin) / 2, 0, zr - .3), "piedra_osc")
        for sy in (-1, 1):
            b.box(r_fin - r_ini, .2, .3, ((r_ini + r_fin) / 2, sy * 1.15, zr), "hierro")
        for k in range(int((r_fin - r_ini) / 1.6)):
            b.box(.5, 3.0, .15, (r_ini + .8 + k * 1.6, 0, zr - .05), "madera")
        b.box(1.0, 3.8, 1.4, (r_ini - .4, 0, zr - .2), "hierro")          # tope del final de via
        # viaducto: pilas y arcos bajos desde la muralla hacia el mar
        for k in range(int(largo_via / 9.0)):
            xx = R_ISLA + 3.0 + k * 9.0
            b.box(2.6, 4.2, G + 5.0, (xx, 0, -5.0), "piedra_b")
            b.box(3.2, 4.8, .5, (xx, 0, zr - .8), "marfil")
            for sy in (-1, 1):
                prev = None
                for j in range(8):
                    t = j / 7
                    p = (xx + 1.3 + 6.4 * t, sy * 1.9, zr - 1.0 - 2.4 * (1 - math.sin(PI * t)))
                    if prev:
                        b.beam(prev, p, .9, "piedra_b")
                    prev = p
        b.box(largo_via + 3.0, 4.4, .5, (R_ISLA + 3.0 + largo_via / 2, 0, zr - .8), "piedra_c")
        # arco de la muralla para el tren
        for sy in (-1, 1):
            b.box(2.0, 2.0, 9.0, (R_ISLA - .7, sy * 3.6, G), "piedra_c")
            b.cyl(1.4, 1.4, .5, (R_ISLA - .7, sy * 3.6, G + 9.0), "marfil", n=8)
        b.box(2.4, 8.8, 1.3, (R_ISLA - .7, 0, G + 8.2), "piedra_c")
        b.box(2.8, 9.4, .5, (R_ISLA - .7, 0, G + 9.5), "marfil")
        # tren detenido en el anden: locomotora y tres vagones
        x = r_est1 - 1.0
        for k in range(4):
            largo = 9.0 if k == 0 else 8.2
            x -= largo / 2
            with b.en(x, 0, zr):
                if k == 0:
                    b.box(largo, 3.4, 3.4, (0, 0, .35), "azul")
                    b.cyl(1.6, 1.6, 5.8, (-.4, 0, 1.9), "dorado", n=12, ry=PI / 2)
                    b.cyl(.55, .8, 2.4, (largo / 2 - 1.8, 0, 3.7), "hierro", n=8)
                    b.box(2.6, 3.6, .45, (-largo / 2 + 1.3, 0, 3.7), "teja")
                    b.esfera(.9, (largo / 2 + .3, 0, 1.9), "luz", n=6)
                else:
                    b.box(largo, 3.4, 3.2, (0, 0, .35), "azul" if k % 2 else "blanca")
                    vault(b, 3.6, largo + .4, 1.5, (0, 0, 3.55), "teja", rz=PI / 2)
                    for yy in (-2.8, 0, 2.8):
                        for sy in (-1, 1):
                            b.box(1.6, .3, 1.3, (yy, sy * 1.72, 1.8), "luz")
                for wx in (-largo * .32, largo * .32):
                    for sy in (-1, 1):
                        b.cyl(.55, .55, .25, (wx, sy * 1.5, .35), "hierro", n=10, rx=-PI / 2 * sy)
            x -= largo / 2 + .35
        b.tag("ESTACION_Tren", (r_est0 + 8.0, 0, G + 1.0), 6)
        b.tag("TREN_Via_Fin", (R_ISLA + largo_via - 2.0, 0, zr + .5), 4)
        # cofre secreto al final del viaducto
        b.box(7.0, 7.0, .5, (R_ISLA + largo_via + 1.8, 0, zr - 1.3), "madera")
        for sy in (-1, 1):
            for sx in (-1, 1):
                b.cyl(.35, .35, 6.0, (R_ISLA + largo_via + 1.8 + sx * 3.0, sy * 3.0, -4.5), "madera", n=6)
        cofre(b, R_ISLA + largo_via + 1.8, 0, zr - .8, rz=PI / 2)
        b.tag("SECRET_Cofre_Viaducto", (R_ISLA + largo_via + 1.8, 0, zr + .6), 2)


def cofre_muralla(b, rng):
    """Cofre secreto sobre una repisa de roca al pie de la muralla (se llega nadando)."""
    a = CENTROS[1] + .9
    x, y = pol(R_ISLA + 3.2, a)
    b.cyl(5.0, 4.2, 4.2, (x, y, -3.4), "roca", n=7)
    b.cyl(3.6, 3.0, .4, (x, y, .6), "roca_osc", n=7)
    cofre(b, x, y, .9, rz=a)
    b.tag("SECRET_Cofre_Muralla", (x, y, 2.0), 2)


def _etapa(b, nombre, *fns):
    """Ejecuta una etapa de construccion. Si algo falla, informa y sigue con el resto de la isla."""
    try:
        for fn in fns:
            fn()
    except Exception as exc:       # noqa: BLE001 - robustez: una pieza rota no debe abortar la isla entera
        import traceback
        print(f"[Astilleros] AVISO en etapa '{nombre}': {exc}")
        traceback.print_exc()
    b.commit(nombre)


MARCADORES_ESPERADOS = ("ESTACION_Tren", "HITO_SedeGalleyLa", "BOSS_Arena", "SPAWN_Jugador", "SPAWN_Barco", "NPC_Misiones", "NPC_Mision2", "NPC_Mision3",
                        "NPC_Teletransporte", "NPC_Raza", "RETO_Inicio", "RETO_PiezaPuzzle", "SECRET_Compuerta",
                        "MOB_Nivel1_Zona1", "MOB_Nivel2_Zona1")


def verificar(b):
    """Comprueba que existen todos los marcadores que usa el juego."""
    nombres = {o.name for o in b.coll.objects}
    faltan = [m for m in MARCADORES_ESPERADOS if m not in nombres]
    if faltan:
        print("[Astilleros] FALTAN marcadores:", ", ".join(faltan))
    return not faltan


def compuerta_secreta(b):
    """Trampilla oculta en el paseo de la muralla (secreto de la isla)."""
    x, y = pol(R_ISLA - 2.8, CENTROS[2] + .65)
    with b.en(x, y, G):
        b.box(3.0, 3.0, .12, (0, 0, .0), "madera")
        b.sector(1.9, 2.5, 0, TAU, 0, .2, "runa", paso=TAU / 20)
        b.cyl(.35, .35, .15, (0, -1.0, .12), "hierro", n=8)
    b.tag("SECRET_Compuerta", (x, y, G + .3), 3)


def isla_astilleros_brava():
    yaw = 0.0 if CENTRO == HUB else math.atan2(HUB[1] - CENTRO[1], HUB[0] - CENTRO[0]) + PI / 2
    b = Constructor("Astilleros_Brava", CENTRO, yaw, PAL, seed=59)
    b.S = ESCALA
    rng = b.rng
    contador = {"casas": 0}

    def casas():
        contador["casas"] = casas_ciudad(b, rng)

    _etapa(b, "Terreno", lambda: base_isla(b), lambda: cascadas_canales(b), lambda: detalles_suelo(b, rng),
           lambda: muros_terraza(b, rng), lambda: calles_anulares(b), lambda: explanadas(b, rng),
           lambda: paseo_exterior(b, rng), lambda: compuertas_canal(b), lambda: hitos_ciudad(b),
           lambda: rocas_borde(b, rng), lambda: cofre_muralla(b, rng))
    _etapa(b, "Tambor_Fuente", lambda: tambor(b, rng))
    _etapa(b, "Ciudad", casas)
    _etapa(b, "Plazas_Puentes", lambda: plazas_distrito(b, rng), lambda: mercado_y_arboles(b, rng),
           lambda: puentes_y_arcos(b, rng), lambda: guirnaldas(b, rng), lambda: zonas_juego(b, rng),
           lambda: compuerta_secreta(b))

    def astilleros():
        for i, ab in enumerate(BAHIAS):
            astillero(b, i, ab, rng)
            edificios_astillero(b, ab, rng)
            if i == 1:
                reto_astilleros(b, rng, ab)

    _etapa(b, "Astilleros", astilleros)
    _etapa(b, "Tren_Marino", lambda: tren_marino(b, rng))
    if MAR_VISIBLE:
        _etapa(b, "Mar", lambda: b.disco(150, -3, 3.8, "mar", n=96))
    ambiente(b.coll)
    ok = verificar(b)
    print(f"Astilleros Brava v60: {contador['casas']} casas, {b.n_obj} objetos, marcadores {'OK' if ok else 'INCOMPLETOS'}.")
    return b


if __name__ == "__main__":
    isla_astilleros_brava()

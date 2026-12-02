"""
Hub de islas de mision v48 para Blender 5.x.

Cambios frente a v47:
- Skypiea (Isla del Cielo, V24) y Sabaody (Arrecife Lunar, v14) sustituyen a las
  islas Altonube y Arrecife. Ambos mapas se integran como codigo fuente embebido
  y se ejecutan en un espacio de nombres aislado (no se usan scripts sueltos).
- Se eliminan todas las versiones antiguas de Altonube / Arrecife.
- Arabasta, Enies Lobby, Triller Park y Marine Ford no cambian.
- Escala de integracion: V48_SKY_SCALE y V48_SABA_SCALE (ver mas abajo).

Uso: Blender > Scripting > Open > hub_isla_v48.py > Run Script.
"""


import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

OUT_DIR = os.path.expanduser("~/claude-works-blender-out")
SEED = 7
DENSITY = 1.0  # 0.5 = la mitad de árboles, flores y rocas si Studio va lento
MERGE_EXPORT = False  # True = une las piezas de cada zona por material al exportar. Guarda el .blend antes
HUB_ZONES = False  # legado v7; no activar en v8 porque esos props ocuparían los campos de entrenamiento

ISLAND_R = 140.0
PLAZA_R = 26.0
PATCH_DIST = 92.0
PATCH_R = 30.0
AREA = (ISLAND_R / 100.0) ** 2
DIRS = {"oeste": (-1, 0), "este": (1, 0), "norte": (0, 1), "sur": (0, -1)}

# Islas de misiones: radio real 420, separadas 175 de borde a borde de la isla central.

# ---------- Paleta (0-255) ----------
GRASS = (120, 225, 70)
GRASS_2 = (95, 200, 60)
GRASS_3 = (75, 175, 55)
CLIFF = (150, 140, 180)
CLIFF_DARK = (105, 95, 140)
CRYSTAL = (185, 110, 255)
SAND = (250, 220, 150)
SAND_LIGHT = (255, 238, 190)
STONE = (200, 200, 215)
STONE_DARK = (120, 120, 138)
STONE_RING = [(200, 200, 215), (255, 190, 120), (170, 220, 255)]
WOOD = (240, 210, 160)
WOOD_DARK = (140, 95, 55)
PLANK = (190, 150, 100)
ROOF = (225, 55, 55)
ROOF_DARK = (170, 35, 40)
DOOR = (120, 70, 40)
WINDOW = (255, 240, 180)
BLUE = (60, 130, 235)
BLUE_DARK = (35, 90, 200)
WATER = (120, 220, 255)
GOLD = (255, 200, 60)
IRON = (60, 60, 75)
LAMP_GLOW = (255, 225, 150)
TRUNK = (150, 90, 50)
LEAVES = [(90, 230, 90), (60, 205, 120), (150, 240, 80)]
PINES = [(45, 165, 95), (35, 140, 85), (60, 185, 105)]
RAINBOW = [(255, 80, 160), (255, 210, 60), (80, 230, 255), (180, 110, 255), (255, 120, 40), (90, 230, 110)]
GREEN_PAD = (90, 230, 110)
RED_PAD = (255, 90, 90)
GREY_PAD = (150, 150, 165)
CANVAS = [(235, 60, 60), (250, 245, 235)]
SAFE_CYAN = (120, 230, 255)

FOUNTAIN_TIERS = [12.5, 9.8, 7.2, 5.0, 3.0]

# ---------- Materiales y piezas ----------
_materials = {}
_target = [None]  # colección donde caen las piezas nuevas


def lin(rgb):
    return tuple((v / 255.0) ** 2.2 for v in rgb) + (1.0,)


def material(rgb, rough=0.75, glow=0.0):
    key = (rgb, rough, glow)
    if key in _materials:
        return _materials[key]
    mat = bpy.data.materials.new(name=f"Hub_{len(_materials):03d}")
    try:
        mat.use_nodes = True
    except Exception:
        pass
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf is None:
        bsdf = nodes.new("ShaderNodeBsdfPrincipled")
        out = nodes.get("Material Output") or nodes.new("ShaderNodeOutputMaterial")
        mat.node_tree.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = lin(rgb)
    bsdf.inputs["Roughness"].default_value = rough
    if glow > 0.0:
        bsdf.inputs["Emission Color"].default_value = lin(rgb)
        bsdf.inputs["Emission Strength"].default_value = glow
    mat.diffuse_color = lin(rgb)
    _materials[key] = mat
    return mat


def into(collection):
    _target[0] = collection


def collection(name, parent):
    coll = bpy.data.collections.new(name)
    parent.children.link(coll)
    return coll


def group(name, loc, yaw=0.0):
    """Grupo vacío: lo que cuelga de él se mueve y gira junto."""
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = "PLAIN_AXES"
    obj.empty_display_size = 0.2
    obj.location = loc
    obj.rotation_euler = (0.0, 0.0, yaw)
    _target[0].objects.link(obj)
    return obj


def solid(name, build, loc, rgb, parent=None, rot=(0.0, 0.0, 0.0), rough=0.75, glow=0.0, smooth=False, scale=None):
    """Crea un objeto a partir de una función que rellena un bmesh."""
    bm = bmesh.new()
    build(bm)
    if scale is not None:
        bmesh.ops.scale(bm, vec=Vector(scale), verts=bm.verts[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for poly in mesh.polygons:
            poly.use_smooth = True
    mesh.materials.append(material(rgb, rough, glow))
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    _target[0].objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def _pydata(verts, faces):
    def build(bm):
        made = [bm.verts.new(v) for v in verts]
        for face in faces:
            try:
                bm.faces.new([made[i] for i in face])
            except ValueError:
                pass
    return build


def box(name, size, loc, rgb, parent=None, rot=(0.0, 0.0, 0.0), bevel=None, **kw):
    """Caja con aristas biseladas (aspecto de juguete). `bevel=0` la deja afilada."""
    sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
    verts = [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz),
             (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    inner = _pydata(verts, faces)
    smallest = min(size)
    width = bevel if bevel is not None else (min(smallest * 0.14, 0.3) if smallest >= 0.7 else 0.0)
    if width > 0.0:
        def build(bm):
            inner(bm)
            try:
                bmesh.ops.bevel(bm, geom=list(bm.verts) + list(bm.edges), offset=width, offset_type="OFFSET",
                                segments=1, profile=0.5, affect="EDGES")
            except Exception:
                pass
    else:
        build = inner
    return solid(name, build, loc, rgb, parent, rot, **kw)


def cone(name, r_bottom, r_top, depth, loc, rgb, parent=None, rot=(0.0, 0.0, 0.0), verts=16, **kw):
    def build(bm):
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=verts,
                              radius1=r_bottom, radius2=r_top, depth=depth, calc_uvs=False)
    return solid(name, build, loc, rgb, parent, rot, **kw)


def cyl(name, radius, depth, loc, rgb, parent=None, rot=(0.0, 0.0, 0.0), verts=24, **kw):
    return cone(name, radius, radius, depth, loc, rgb, parent, rot, verts, **kw)


def ball(name, radius, loc, rgb, parent=None, rot=(0.0, 0.0, 0.0), scale=None, **kw):
    def build(bm):
        bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=radius, calc_uvs=False)
    kw.setdefault("smooth", True)
    return solid(name, build, loc, rgb, parent, rot, scale=scale, **kw)


def ico(name, radius, loc, rgb, parent=None, rot=(0.0, 0.0, 0.0), scale=None, sub=1, **kw):
    def build(bm):
        bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=radius, calc_uvs=False)
    return solid(name, build, loc, rgb, parent, rot, scale=scale, **kw)


def torus(name, major, minor, loc, rgb, parent=None, rot=(0.0, 0.0, 0.0), ns=28, nm=8, **kw):
    def build(bm):
        ring = []
        for i in range(ns):
            a = 2 * math.pi * i / ns
            for j in range(nm):
                b = 2 * math.pi * j / nm
                d = major + minor * math.cos(b)
                ring.append(bm.verts.new((d * math.cos(a), d * math.sin(a), minor * math.sin(b))))
        for i in range(ns):
            for j in range(nm):
                p0 = i * nm + j
                p1 = ((i + 1) % ns) * nm + j
                p2 = ((i + 1) % ns) * nm + (j + 1) % nm
                p3 = i * nm + (j + 1) % nm
                bm.faces.new((ring[p0], ring[p1], ring[p2], ring[p3]))
    return solid(name, build, loc, rgb, parent, rot, **kw)


def blob(name, radius, depth, loc, rgb, parent=None, noise=0.08, seg=36, seed=0, taper=0.0, **kw):
    """Disco de borde irregular (orgánico). `taper` estrecha la base."""
    rng = random.Random(seed)
    radii = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        wob = 1.0 + noise * math.sin(a * 3 + seed) + noise * 0.6 * math.sin(a * 5 + seed * 2) + rng.uniform(-noise, noise) * 0.5
        radii.append(radius * wob)
    h = depth / 2
    verts = []
    for i, r in enumerate(radii):
        a = 2 * math.pi * i / seg
        verts.append((math.cos(a) * r, math.sin(a) * r, h))
    for i, r in enumerate(radii):
        a = 2 * math.pi * i / seg
        verts.append((math.cos(a) * r * (1.0 - taper), math.sin(a) * r * (1.0 - taper), -h))
    faces = [tuple(range(seg)), tuple(reversed(range(seg, 2 * seg)))]
    for i in range(seg):
        j = (i + 1) % seg
        faces.append((i, seg + i, seg + j, j))
    return solid(name, _pydata(verts, faces), loc, rgb, parent, **kw)


def wedge(name, radius, a0, a1, thick, loc, rgb, parent=None, rot=(0.0, 0.0, 0.0), steps=6, **kw):
    """Porción de pastel (un gajo de la ruleta), con grosor en Z."""
    t = thick / 2
    verts = [(0, 0, t), (0, 0, -t)]
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        x, y = math.cos(a) * radius, math.sin(a) * radius
        verts.append((x, y, t))
        verts.append((x, y, -t))
    faces = []
    for i in range(steps):
        f0, f1 = 2 + 2 * i, 2 + 2 * (i + 1)
        faces += [(0, f0, f1), (1, f1 + 1, f0 + 1), (f0, f0 + 1, f1 + 1, f1)]
    last = 2 + 2 * steps
    faces += [(0, 1, 3, 2), (0, last, last + 1, 1)]
    return solid(name, _pydata(verts, faces), loc, rgb, parent, rot, **kw)


def star(name, outer, thick, loc, rgb, parent=None, rot=(0.0, 0.0, 0.0), **kw):
    inner = outer * 0.45
    t = thick / 2
    verts = [(0, 0, t), (0, 0, -t)]
    for i in range(10):
        a = math.pi / 2 + i * math.pi / 5
        r = outer if i % 2 == 0 else inner
        verts.append((math.cos(a) * r, math.sin(a) * r, t))
        verts.append((math.cos(a) * r, math.sin(a) * r, -t))
    faces = []
    for i in range(10):
        f0, f1 = 2 + 2 * i, 2 + 2 * ((i + 1) % 10)
        faces += [(0, f0, f1), (1, f1 + 1, f0 + 1), (f0, f0 + 1, f1 + 1, f1)]
    return solid(name, _pydata(verts, faces), loc, rgb, parent, rot, **kw)


def prism_triangle(name, x, half, base_z, rise, thick, loc, rgb, parent):
    """Triángulo del hastial, con grosor en X."""
    a, b = x - thick / 2, x + thick / 2
    verts = [(a, -half, base_z), (a, half, base_z), (a, 0, base_z + rise),
             (b, -half, base_z), (b, half, base_z), (b, 0, base_z + rise)]
    faces = [(0, 1, 2), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)]
    return solid(name, _pydata(verts, faces), loc, rgb, parent)


# ---------- Piezas pequeñas ----------
def lamp(name, loc):
    root = group(name, loc)
    cyl("Poste", 0.35, 7.0, (0, 0, 3.5), IRON, root, verts=8, rough=0.5)
    cyl("Base", 0.8, 0.8, (0, 0, 0.4), IRON, root, verts=8, rough=0.5)
    box("Jaula", (1.5, 1.5, 1.7), (0, 0, 7.8), IRON, root, rough=0.5)
    ball("Luz", 0.95, (0, 0, 7.8), LAMP_GLOW, root, glow=4.0)
    cone("Capuchon", 1.3, 0.0, 1.1, (0, 0, 9.1), IRON, root, verts=8, rough=0.5)
    return root


def crate(name, loc, size, yaw=0.0):
    root = group(name, loc, yaw)
    box("Caja", (size, size, size), (0, 0, size / 2), PLANK, root, rough=0.9)
    for sign in (-1, 1):
        box("Refuerzo", (size * 1.04, size * 0.12, size * 1.04), (0, sign * size * 0.4, size / 2), WOOD_DARK, root, rough=0.9)
    return root


def barrel(name, loc):
    root = group(name, loc)
    cone("Barril", 1.25, 1.25, 2.6, (0, 0, 1.3), WOOD_DARK, root, verts=12, rough=0.9)
    for z in (0.55, 2.05):
        cone("Aro", 1.32, 1.32, 0.18, (0, 0, z), IRON, root, verts=12, rough=0.5)
    return root


def crystals(name, loc, rng, count=4):
    root = group(name, loc)
    for index in range(count):
        height = rng.uniform(3.0, 7.0)
        tilt = (rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), 0.0)
        offset = (rng.uniform(-1.6, 1.6), rng.uniform(-1.6, 1.6), height / 2)
        cone(f"Cristal{index}", rng.uniform(0.8, 1.4), 0.0, height, offset, CRYSTAL, root, rot=tilt, verts=6, rough=0.2, glow=1.4)
    return root


# ---------- Casas ----------
def cabin(name, loc, yaw, s=1.0, accent=WOOD_DARK, accent_glow=0.0):
    """Cabaña de troncos. La puerta mira a -Y antes de girar. `s` la agranda."""
    root = group(name, loc, yaw)

    def at(x, y, z):
        return (x * s, y * s, z * s)

    def sz(x, y, z):
        return (x * s, y * s, z * s)

    box(f"{name}_Base", sz(6.8, 6.8, 0.8), at(0, 0, 0.4), STONE_DARK, root, rough=0.95)
    box(f"{name}_Cuerpo", sz(5.4, 5.4, 4.6), at(0, 0, 3.1), WOOD_DARK, root, rough=0.9)
    for row in range(6):
        z = 1.1 + row * 0.75
        tone = WOOD if row % 2 == 0 else (225, 190, 140)
        for side in (-1, 1):
            cyl(f"{name}_TroncoFB", 0.42 * s, 6.9 * s, at(0, side * 2.7, z), tone, root, rot=(0.0, math.pi / 2, 0.0), verts=10, rough=0.85)
            cyl(f"{name}_TroncoLado", 0.42 * s, 6.9 * s, at(side * 2.7, 0, z + 0.37), tone, root, rot=(math.pi / 2, 0.0, 0.0), verts=10, rough=0.85)
    box(f"{name}_Marco", sz(2.3, 0.3, 3.7), at(0, -3.05, 2.65), WOOD_DARK, root)
    box(f"{name}_Puerta", sz(1.7, 0.3, 3.3), at(0, -3.15, 2.45), DOOR, root)
    ball(f"{name}_Pomo", 0.14 * s, at(0.55, -3.35, 2.4), GOLD, root, glow=0.6)
    box(f"{name}_Escalon1", sz(3.2, 1.5, 0.4), at(0, -3.9, 0.2), STONE, root, rough=0.95)
    box(f"{name}_Escalon2", sz(2.6, 1.0, 0.8), at(0, -4.1, 0.4), STONE, root, rough=0.95)
    ball(f"{name}_Farol", 0.38 * s, at(1.75, -3.35, 3.6), LAMP_GLOW, root, glow=4.0)
    for x in (-2.0, 2.0):
        box(f"{name}_MarcoV", sz(1.9, 0.2, 1.9), at(x, -3.05, 3.7), WOOD_DARK, root)
        box(f"{name}_Ventana", sz(1.5, 0.2, 1.5), at(x, -3.15, 3.7), WINDOW, root, glow=2.0)
        box(f"{name}_Maceta", sz(1.7, 0.5, 0.45), at(x, -3.45, 2.7), WOOD_DARK, root)
        for k in (-0.5, 0.0, 0.5):
            ball(f"{name}_Flor", 0.2 * s, at(x + k, -3.45, 3.05), RAINBOW[int((x + k + 5) * 3) % len(RAINBOW)], root, glow=0.8)
    for side in (-1, 1):
        box(f"{name}_VentanaLado", sz(0.2, 1.5, 1.5), at(side * 3.1, 0, 3.7), WINDOW, root, glow=2.0)
    box(f"{name}_Cartel", sz(3.6, 0.3, 0.9), at(0, -3.4, 5.05), accent, root, glow=accent_glow)
    pitch = math.radians(48)
    half = 3.35
    rise = half * math.tan(pitch)
    length = half / math.cos(pitch)
    for side, tag in ((-1, "A"), (1, "B")):
        box(f"{name}_Tejado{tag}", sz(7.8, length, 0.55), at(0, side * half / 2, 5.4 + rise / 2 + 0.15), ROOF, root, rot=(-side * pitch, 0.0, 0.0))
        box(f"{name}_Alero{tag}", sz(7.9, 0.4, 0.45), at(0, side * (half + 0.15), 5.35), ROOF_DARK, root)
    for side in (-1, 1):
        for k in range(1, 6):
            t = -length / 2 + k * length / 6
            py = side * half / 2 + t * (-side * math.cos(pitch))
            pz = 5.4 + rise / 2 + 0.15 + t * math.sin(pitch)
            ny, nz = side * math.sin(pitch) * 0.3, math.cos(pitch) * 0.3
            box(f"{name}_Teja", sz(7.9, 0.45, 0.12), at(0, py + ny, pz + nz), ROOF_DARK, root, rot=(-side * pitch, 0.0, 0.0), bevel=0.0)
    cyl(f"{name}_Cumbrera", 0.42 * s, 7.9 * s, at(0, 0, 5.4 + rise + 0.25), ROOF_DARK, root, rot=(0.0, math.pi / 2, 0.0), verts=8)
    for sign in (-1, 1):
        prism_triangle(f"{name}_Hastial", sign * 3.0 * s, 3.0 * s, 5.4 * s, 3.0 * math.tan(pitch) * s, 0.3 * s, (0, 0, 0), WOOD, root)
    box(f"{name}_Chimenea", sz(1.3, 1.3, 3.2), at(-2.1, 1.2, 7.3), STONE_DARK, root, rough=0.95)
    box(f"{name}_ChimeneaTapa", sz(1.7, 1.7, 0.3), at(-2.1, 1.2, 9.0), IRON, root)
    return root


def stall(name, loc, yaw):
    """Puesto de tienda con toldo a rayas."""
    root = group(name, loc, yaw)
    box("Mostrador", (7, 2.2, 2.4), (0, 0, 1.2), WOOD, root, rough=0.85)
    box("Tapa", (7.4, 2.6, 0.3), (0, 0, 2.5), WOOD_DARK, root)
    for x in (-3.3, 3.3):
        box("Poste", (0.4, 0.4, 5.6), (x, -1.0, 2.8), WOOD_DARK, root)
    for index in range(7):
        x = -3.0 + index
        box(f"Toldo{index}", (1.0, 3.6, 0.25), (x, -0.4, 5.9), CANVAS[index % 2], root, rot=(math.radians(-16), 0.0, 0.0))
    for index in range(3):
        ball(f"Fruta{index}", 0.5, (-1.6 + index * 1.6, 0.1, 3.0), RAINBOW[index], root, glow=0.6)
    return root


def arch(name, loc, yaw, rgb):
    """Arco de madera con cartel y gema luminosa: marca la entrada a cada zona."""
    root = group(name, loc, yaw)
    for x in (-5.5, 5.5):
        box("Pilar", (1.4, 1.4, 10.0), (x, 0, 5.0), WOOD_DARK, root)
        box("Zocalo", (2.2, 2.2, 1.0), (x, 0, 0.5), STONE_DARK, root, rough=0.95)
    box("Viga", (13.4, 1.6, 1.6), (0, 0, 10.2), WOOD, root)
    box("CartelArco", (8.0, 0.6, 2.4), (0, -0.2, 7.9), rgb, root, glow=1.2)
    ball("Gema", 1.3, (0, 0, 12.6), rgb, root, glow=3.0)
    cone("Remate", 1.1, 0.0, 1.6, (0, 0, 11.8), rgb, root, verts=6, glow=1.0)
    return root


def pad(name, loc, rgb):
    root = group(name, loc)
    torus("Aro", 2.7, 0.35, (0, 0, 0.7), rgb, root, glow=4.0, rough=0.3)
    cyl("Disco", 2.5, 0.2, (0, 0, 0.35), rgb, root, glow=1.2, rough=0.3)
    return root


# ---------- Piezas de jugabilidad ----------
def safe_ring(name, x, y, r, parent=None):
    """Zona segura: anillo cian en el suelo y un Empty ZonaSegura_<name> con el radio en el nombre del anillo."""
    torus(f"Zona_{name}", r, 0.3, (x, y, 0.4), SAFE_CYAN, parent, ns=40, nm=5, glow=2.0, rough=0.2)
    empty_at(parent, f"ZonaSegura_{name}", x, y, 0.3, size=1.2)


def secret_room(name, x, y, yaw, rgb):
    """Sala secreta: muro de piedra con puerta oscura y gema que brilla."""
    g = group(f"Sala_{name}", (x, y, 0.0), yaw)
    box("Muro", (6.0, 5.0, 4.5), (0, 0, 2.25), STONE_DARK, g, rough=0.95, bevel=0.0)
    box("Entrada", (0.5, 2.6, 3.4), (3.0, 0, 1.7), DOOR, g, bevel=0.0)
    ball("Gema", 0.9, (0, 0, 5.2), rgb, g, glow=3.0)
    empty_at(None, f"Sala_Secreta_{name}", x, y, 0.3, size=1.0)


# ---------- Isla central ----------
def island():
    """Isla con terrazas irregulares, acantilado de rocas azuladas y mar con espuma."""
    root = group("Isla", (0, 0, 0))
    blob("Cesped", ISLAND_R, 3.0, (0, 0, -1.5), GRASS, root, noise=0.035, seg=64, seed=1, rough=0.9)
    blob("CespedClaro", ISLAND_R - 7, 0.5, (0, 0, 0.05), (135, 235, 80), root, noise=0.05, seg=48, seed=2, rough=0.9)
    blob("Terraza1", ISLAND_R + 8, 4.0, (0, 0, -5.0), GRASS_2, root, noise=0.05, seg=64, seed=3, taper=0.03, rough=0.9)
    blob("Terraza2", ISLAND_R + 16, 4.0, (0, 0, -9.0), GRASS_3, root, noise=0.06, seg=64, seed=4, taper=0.04, rough=0.9)
    blob("Terraza3", ISLAND_R + 22, 4.0, (0, 0, -13.0), CLIFF, root, noise=0.06, seg=64, seed=5, taper=0.05, rough=0.95)
    blob("Roca", ISLAND_R + 24, 6.0, (0, 0, -18.0), CLIFF, root, noise=0.05, seg=64, seed=6, taper=0.08, rough=0.95)
    cone("RocaBase", 30.0, ISLAND_R + 24, 55.0, (0, 0, -48.5), CLIFF_DARK, root, verts=64, rough=0.95)
    rng = random.Random(SEED + 1)
    for index in range(80):
        angle = index * 2 * math.pi / 80 + rng.uniform(-0.05, 0.05)
        m = (angle - math.pi / 4) % (math.pi / 2)
        if min(m, math.pi / 2 - m) < 0.1:
            continue
        radius = ISLAND_R + rng.uniform(16, 27)
        size = rng.uniform(6.0, 14.0)
        ico(f"RocaBorde{index:02d}", size, (math.cos(angle) * radius, math.sin(angle) * radius, rng.uniform(-16, -6)),
            CLIFF if index % 2 else CLIFF_DARK, root, rot=(0.0, 0.0, rng.uniform(0, 6.28)),
            scale=(1.0, rng.uniform(0.8, 1.1), rng.uniform(0.8, 1.3)), rough=0.95)
    for index in range(60):
        angle = rng.uniform(0, 2 * math.pi)
        radius = ISLAND_R + rng.choice((4, 12))
        z = -3.0 if radius < ISLAND_R + 8 else -7.0
        ico(f"MataBorde{index:02d}", rng.uniform(3.0, 5.0), (math.cos(angle) * radius, math.sin(angle) * radius, z),
            rng.choice((GRASS, GRASS_2, LEAVES[0])), root, scale=(1.0, 1.0, 0.45), sub=1, rough=0.9)
    for index in range(10):
        angle = index * 2 * math.pi / 10 + rng.uniform(-0.2, 0.2)
        radius = ISLAND_R + rng.uniform(2, 8)
        crystals(f"CristalesBorde{index:02d}", (math.cos(angle) * radius, math.sin(angle) * radius, -2.0), rng, count=rng.randint(2, 3))
    # Toda la isla central es zona segura (sin PvP). El anillo marca el borde.
    safe_ring("IslaCentral", 0, 0, ISLAND_R - 1.5, root)
    return root


def plaza():
    root = group("PlazaCentral", (0, 0, 0))
    cyl("Suelo", PLAZA_R, 0.5, (0, 0, 0.25), SAND_LIGHT, root, verts=48, rough=0.95)
    rng = random.Random(SEED + 2)
    for index in range(40):
        angle = index * 2 * math.pi / 40
        ico(f"PiedraPlaza{index:02d}", 1.5, (math.cos(angle) * (PLAZA_R - 0.4), math.sin(angle) * (PLAZA_R - 0.4), 0.5),
            STONE_RING[index % 3], root, scale=(1.0, 1.0, 0.55), rough=0.9)
    for index in range(12):
        angle = index * 2 * math.pi / 12
        box(f"Baldosa{index:02d}", (2.4, 2.4, 0.2), (math.cos(angle) * 17, math.sin(angle) * 17, 0.55), RAINBOW[index % len(RAINBOW)],
            root, rot=(0.0, 0.0, angle), glow=2.2, rough=0.3)
    for ring_r, count in ((10.5, 14), (14.5, 18), (18.5, 22), (21.8, 26)):
        for index in range(count):
            angle = index * 2 * math.pi / count + ring_r
            cx_, cy_ = math.cos(angle) * ring_r, math.sin(angle) * ring_r
            cyl(f"Adoquin{int(ring_r)}_{index}", 1.45, 0.35, (cx_, cy_, 0.6), STONE_DARK if index % 2 else STONE, root, verts=10, rough=0.95)
            cyl(f"AdoquinCentro{int(ring_r)}_{index}", 0.7, 0.4, (cx_, cy_, 0.65), IRON, root, verts=8, rough=0.9)
    fnt = group("Fuente", (0, 0, 0.5))
    for index, radius in enumerate(FOUNTAIN_TIERS, start=1):
        base = 0.4 + (index - 1) * 1.8
        cyl(f"FuentePiso{index}", radius, 1.0, (0, 0, base + 0.5), BLUE if index % 2 else BLUE_DARK, fnt, verts=40, rough=0.3)
        cyl(f"FuenteAgua{index}", radius - 1.2, 0.25, (0, 0, base + 1.05), WATER, fnt, verts=40, rough=0.1, glow=1.6)
    top = 0.4 + (len(FOUNTAIN_TIERS) - 1) * 1.8 + 1.2
    cyl("FuentePilar", 0.7, top - 1.2, (0, 0, (top + 1.2) / 2), BLUE_DARK, fnt, verts=12, rough=0.3)
    ico("FuenteGema", 1.6, (0, 0, top + 2.2), WATER, fnt, scale=(0.8, 0.8, 1.4), glow=4.0, rough=0.1)
    for index in range(10):
        angle = index * 2 * math.pi / 10
        ball(f"Chorro{index}", 0.35, (math.cos(angle) * 3.2, math.sin(angle) * 3.2, top + 0.6 + (index % 3) * 1.1), WATER, fnt, glow=4.0)
    for index in range(16):
        angle = rng.uniform(0, 2 * math.pi)
        radius = rng.uniform(4, 15)
        ball(f"Luciernaga{index}", 0.28, (math.cos(angle) * radius, math.sin(angle) * radius, rng.uniform(5, 13)), LAMP_GLOW, root, glow=5.0)
    for index in range(8):
        angle = index * 2 * math.pi / 8 + math.pi / 8
        lamp(f"FarolaPlaza{index}", (math.cos(angle) * (PLAZA_R - 3), math.sin(angle) * (PLAZA_R - 3), 0.5))
    for index in range(4):
        angle = index * math.pi / 2 + math.pi / 4
        bench = group(f"Banco{index}", (math.cos(angle) * 16.2, math.sin(angle) * 16.2, 0.9), angle + math.pi / 2)
        box("Asiento", (5.0, 1.5, 0.4), (0, 0, 1.0), PLANK, bench, bevel=0.0)
        box("Respaldo", (5.0, 0.3, 1.4), (0, 0.7, 1.9), WOOD_DARK, bench, bevel=0.0)
        for sx in (-2.0, 2.0):
            box("Pata", (0.4, 1.2, 1.0), (sx, 0, 0.4), IRON, bench, bevel=0.0)
    lamp_r = PLAZA_R - 3
    for index in range(8):
        a0 = index * 2 * math.pi / 8 + math.pi / 8
        a1 = (index + 1) * 2 * math.pi / 8 + math.pi / 8
        for k in range(1, 8):
            t = k / 8
            x = lamp_r * (math.cos(a0) + (math.cos(a1) - math.cos(a0)) * t)
            y = lamp_r * (math.sin(a0) + (math.sin(a1) - math.sin(a0)) * t)
            z = 8.2 - 1.3 * math.sin(math.pi * t)
            cone(f"Banderin{index}_{k}", 0.5, 0.0, 1.1, (x, y, z - 0.5), RAINBOW[(index + k) % len(RAINBOW)], root, rot=(math.pi, 0.0, 0.0), verts=3, glow=0.6)
    return root


def patches():
    """Cuatro círculos de arena con anillo de piedras, caminos y farolas."""
    root = group("CirculosArena", (0, 0, 0))
    rng = random.Random(SEED + 3)
    for tag, (dx, dy) in DIRS.items():
        cx, cy = dx * PATCH_DIST, dy * PATCH_DIST
        blob(f"Arena_{tag}", PATCH_R, 0.4, (cx, cy, 0.2), SAND, root, noise=0.12, seg=48, seed=10 + len(tag), rough=0.95)
        blob(f"ArenaClara_{tag}", PATCH_R * 0.62, 0.15, (cx, cy, 0.42), SAND_LIGHT, root, noise=0.15, seg=36, seed=20 + len(tag), rough=0.95)
        for k in range(10):
            ang = rng.uniform(0, 2 * math.pi)
            dist = rng.uniform(3, PATCH_R - 5)
            ico(f"Guijarro_{tag}{k}", rng.uniform(0.5, 1.0), (cx + math.cos(ang) * dist, cy + math.sin(ang) * dist, 0.5), STONE_DARK, root, scale=(1.0, 1.0, 0.4), rough=0.95)
        for index in range(26):
            angle = index * 2 * math.pi / 26 + rng.uniform(-0.04, 0.04)
            ico(f"PiedraArena_{tag}{index:02d}", rng.uniform(1.2, 1.9), (cx + math.cos(angle) * (PATCH_R - 0.4), cy + math.sin(angle) * (PATCH_R - 0.4), 0.45),
                STONE_RING[index % 3], root, scale=(1.0, 1.0, 0.6), rough=0.9)
        start, end = PLAZA_R + 1.0, PATCH_DIST - PATCH_R + 2.0
        steps = int((end - start) / 2.9)
        for index in range(steps + 1):
            d = start + index * 2.9
            for k, lateral in enumerate((-5.0, -2.5, 0.0, 2.5, 5.0)):
                jl = lateral + rng.uniform(-0.4, 0.4)
                jd = d + rng.uniform(-0.5, 0.5)
                shade = (STONE, STONE_DARK, (170, 170, 188))[(index + k) % 3]
                cyl(f"Adoq_{tag}{index}_{k}", rng.uniform(1.2, 1.55), 0.3, (dx * jd + (-dy) * jl, dy * jd + dx * jl, 0.2), shade, root, verts=9, rough=0.95)
        for side in (-1, 1):
            d = (start + end) / 2 + 2
            lamp(f"FarolaCamino_{tag}{side}", (dx * d + (-dy) * side * 9, dy * d + dx * side * 9, 0.2))
    return root


def modes_zone():
    """Oeste: tres casas de modalidad con su pad de entrada delante."""
    root = group("ZonaModalidades", (0, 0, 0))
    cx = -PATCH_DIST
    specs = (("Oleadas", 17, GREEN_PAD), ("Jefes", 0, RED_PAD), ("Proximamente", -17, GREY_PAD))
    for tag, y, rgb in specs:
        cabin(f"Casa_{tag}", (cx - 8, y, 0.4), yaw=math.pi / 2, s=1.6, accent=rgb, accent_glow=1.5 if tag != "Proximamente" else 0.0)
        pad(f"Pad_{tag}", (cx + 2.5, y, 0.4), rgb)
    arch("Arco_Modalidades", (cx + 24, 0, 0), math.pi / 2, GREEN_PAD)
    crate("Cajas_Modalidades1", (cx - 6, 27, 0.4), 2.4, 0.4)
    crate("Cajas_Modalidades2", (cx - 6, -27, 0.4), 2.0, -0.3)
    barrel("Barril_Modalidades1", (cx - 6, 29, 0.4))
    barrel("Barril_Modalidades2", (cx - 6, -29, 0.4))
    return root


def shop_zone():
    """Este: casa de la tienda y puestos de mercado."""
    root = group("ZonaTienda", (0, 0, 0))
    cx = PATCH_DIST
    cabin("Casa_Tienda", (cx + 10, 0, 0.4), yaw=-math.pi / 2, s=2.2, accent=GOLD, accent_glow=1.5)
    stall("Puesto1", (cx - 6, 18, 0.4), -math.pi / 2)
    stall("Puesto2", (cx - 6, -18, 0.4), -math.pi / 2)
    arch("Arco_Tienda", (cx - 24, 0, 0), math.pi / 2, GOLD)
    for index, (x, y) in enumerate(((cx + 4, 16), (cx + 4, -16), (cx + 8, 20))):
        crate(f"Cajas_Tienda{index}", (x, y, 0.4), 2.2, index * 0.6)
    barrel("Barril_Tienda1", (cx + 8, -20, 0.4))
    barrel("Barril_Tienda2", (cx + 10, -22, 0.4))
    return root


def wheel_zone():
    """Norte: ruleta con gajos de colores, aro dorado y puntero."""
    root = group("ZonaRuleta", (0, 0, 0))
    cy = PATCH_DIST
    cyl("PlataformaRuleta", 13.0, 1.2, (0, cy, 0.9), STONE_DARK, root, verts=40, rough=0.95)
    cyl("PlataformaRuletaTop", 11.0, 0.4, (0, cy, 1.7), STONE, root, verts=40, rough=0.95)
    axle_z = 17.0
    for sx in (-1, 1):
        for sy in (-1, 1):
            lean = math.radians(28.5)
            box(f"Pata{sx}{sy}", (1.6, 1.6, 17.0), (sx * 5.6, cy + sy * 3.0, 10.0), WOOD_DARK, root, rot=(0.0, lean if sx < 0 else -lean, 0.0))
    wheel = group("Rueda", (0, cy - 0.5, axle_z))
    count = len(RAINBOW) + 4
    colors = RAINBOW + [GOLD, (255, 255, 255), (60, 130, 235), (255, 90, 90)]
    for index in range(count):
        a0 = index * 2 * math.pi / count
        a1 = (index + 1) * 2 * math.pi / count - 0.015
        wedge(f"Gajo{index}", 11.0, a0, a1, 1.6, (0, 0, 0), colors[index % len(colors)], wheel, rot=(math.pi / 2, 0.0, 0.0), glow=0.5, rough=0.4)
        mid = (a0 + a1) / 2
        ball(f"Clavija{index}", 0.5, (math.cos(mid) * 11.6, -1.0, math.sin(mid) * 11.6), GOLD, wheel, glow=1.5)
    torus("AroRuleta", 11.3, 0.75, (0, 0, 0), GOLD, wheel, rot=(math.pi / 2, 0.0, 0.0), glow=0.8, rough=0.3)
    ball("CentroRuleta", 2.4, (0, -1.2, 0), GOLD, wheel, glow=1.5, rough=0.3)
    cone("Puntero", 0.0, 1.8, 3.4, (0, cy - 1.4, axle_z + 13.4), RED_PAD, root, verts=8, glow=2.5)
    arch("Arco_Ruleta", (0, cy - 24, 0), 0.0, (180, 110, 255))
    return root


def boards_zone():
    """Sur: tres tableros de clasificación con pantalla luminosa."""
    root = group("ZonaTableros", (0, 0, 0))
    cy = -PATCH_DIST
    cyl("PlataformaTableros", 25.0, 0.6, (0, cy, 0.7), STONE, root, verts=40, rough=0.95)
    for index, x in enumerate((-20, 0, 20)):
        board = group(f"Tablero{index}", (x, cy, 0.9))
        for px in (-5.5, 5.5):
            box("Poste", (1.2, 1.2, 12.0), (px, 0, 6.0), IRON, board, rough=0.5)
        box("Marco", (12.0, 1.0, 8.6), (0, 0, 11.5), BLUE_DARK, board)
        box("Pantalla", (10.4, 0.3, 7.0), (0, 0.6, 11.5), (80, 180, 255), board, glow=1.4, rough=0.2)
        box("Cabecera", (12.4, 1.2, 1.3), (0, 0, 16.4), GOLD, board, glow=0.6)
        for row in range(4):
            box(f"Fila{row}", (7.6 - row * 0.8, 0.25, 0.55), (0, 0.8, 13.4 - row * 1.5), (230, 245, 255), board, glow=2.0, rough=0.2)
    arch("Arco_Tableros", (0, cy + 24, 0), 0.0, (80, 180, 255))
    return root


def gem_trail():
    """Fila de estrellas y gemas flotantes de colores."""
    root = group("GemasFlotantes", (0, 0, 0))
    for index in range(9):
        d = 34 + index * 6.5
        x, y = d / math.sqrt(2) + 4.95, -d / math.sqrt(2) + 4.95
        z = 4.2 + math.sin(index) * 0.9
        rgb = RAINBOW[index % len(RAINBOW)]
        if index % 2 == 0:
            star(f"Estrella{index}", 2.6, 0.9, (x, y, z), rgb, root, rot=(math.pi / 2, 0.0, index * 0.4), glow=1.6, rough=0.3)
        else:
            ico(f"Gema{index}", 1.9, (x, y, z), rgb, root, scale=(0.8, 0.8, 1.4), glow=1.8, rough=0.2)
        cyl(f"Pedestal{index}", 0.9, 0.5, (x, y, 0.25), STONE_DARK, root, verts=10)
    return root


# ---------- Naturaleza ----------
def diag_block(x, y, margin):
    """Corredor libre en las 4 diagonales (caminos hacia los puentes)."""
    for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
        if x * sx + y * sy > 0 and abs(x * sy - y * sx) / math.sqrt(2) < 8 + margin:
            return True
    return False


def free_spot(x, y, margin):
    r = math.hypot(x, y)
    if r < PLAZA_R + 6 + margin or r > ISLAND_R - 6 - margin:
        return False
    for dx, dy in DIRS.values():
        if math.hypot(x - dx * PATCH_DIST, y - dy * PATCH_DIST) < PATCH_R + 4 + margin:
            return False
    if r < PATCH_DIST and (abs(x) < 7 + margin or abs(y) < 7 + margin):
        return False
    if diag_block(x, y, margin):
        return False
    return True


def scatter(count, margin, rng):
    spots = []
    for _ in range(count * 8):
        if len(spots) >= count:
            break
        angle = rng.uniform(0, 2 * math.pi)
        radius = math.sqrt(rng.uniform((PLAZA_R + 6) ** 2, (ISLAND_R - 6) ** 2))
        x, y = math.cos(angle) * radius, math.sin(angle) * radius
        if free_spot(x, y, margin):
            spots.append((x, y))
    return spots


def round_tree(index, loc, rng):
    sc = rng.uniform(1.1, 1.7)
    root = group(f"Arbol{index:02d}", loc, rng.uniform(0, 6.28))
    cone("Tronco", 0.95 * sc, 0.6 * sc, 4.4 * sc, (0, 0, 2.2 * sc), TRUNK, root, verts=8, rough=0.9)
    leaves = LEAVES[rng.randrange(len(LEAVES))]
    ico("Copa", 3.6 * sc, (0, 0, 6.6 * sc), leaves, root, scale=(1.0, 1.0, 0.9), sub=2, smooth=True, rough=0.9)
    ico("CopaLado", 2.5 * sc, (2.0 * sc, 0.8 * sc, 5.4 * sc), leaves, root, sub=1, rough=0.9)
    ico("CopaAlta", 2.3 * sc, (-0.6 * sc, -0.8 * sc, 9.2 * sc), leaves, root, sub=1, rough=0.9)


def pine_tree(index, loc, rng):
    sc = rng.uniform(1.1, 1.7)
    root = group(f"Pino{index:02d}", loc, rng.uniform(0, 6.28))
    cone("Tronco", 0.8 * sc, 0.6 * sc, 3.0 * sc, (0, 0, 1.5 * sc), TRUNK, root, verts=8, rough=0.9)
    color = PINES[rng.randrange(len(PINES))]
    for level, (radius, height) in enumerate(((4.8, 4.6), (3.9, 4.2), (3.0, 3.8), (2.0, 3.4))):
        cone(f"Piso{level}", radius * sc, 0.0, height * sc, (0, 0, (4.2 + level * 2.8) * sc), color, root, verts=9, rough=0.9)


def bush(index, loc, rng):
    root = group(f"Seto{index:02d}", loc)
    color = LEAVES[rng.randrange(len(LEAVES))]
    size = rng.uniform(1.6, 2.6)
    ico("SetoA", size, (0, 0, size * 0.6), color, root, sub=2, smooth=True, rough=0.9)
    ico("SetoB", size * 0.7, (size * 0.9, size * 0.3, size * 0.4), color, root, sub=1, rough=0.9)
    if rng.random() < 0.5:
        for k in range(3):
            ball(f"Baya{k}", 0.25, (rng.uniform(-size, size), -size * 0.8, size * rng.uniform(0.5, 1.0)), RAINBOW[rng.randrange(len(RAINBOW))], root, glow=0.8)


def rock(index, loc, rng):
    size = rng.uniform(1.5, 4.2)
    ico(f"Piedra{index:02d}", size, (loc[0], loc[1], size * 0.3), CLIFF if index % 2 else STONE_DARK, None,
        rot=(0.0, 0.0, rng.uniform(0, 6.28)), scale=(1.0, rng.uniform(0.7, 1.1), rng.uniform(0.55, 0.85)), rough=0.95)


def flower_patch(index, loc, rng):
    root = group(f"Flores{index:02d}", loc)
    ico("Mata", 1.3, (0, 0, 0.4), GRASS_3, root, scale=(1.0, 1.0, 0.5), sub=1, rough=0.9)
    for k in range(4):
        a = k * 2 * math.pi / 4
        ico(f"Flor{k}", 0.4, (math.cos(a) * 0.9, math.sin(a) * 0.9, 0.9), RAINBOW[(index + k) % len(RAINBOW)], root, sub=1, glow=1.0, rough=0.4)


def rim_ok(x, y):
    for dx, dy in DIRS.values():
        if math.hypot(x - dx * PATCH_DIST, y - dy * PATCH_DIST) < PATCH_R + 3:
            return False
    return not diag_block(x, y, 2)


def tuft(index, loc, rng):
    root = group(f"Hierba{index:03d}", loc, rng.uniform(0, 6.28))
    color = rng.choice((GRASS_3, GRASS_2, (60, 160, 50)))
    for k in range(3):
        a = k * 2.1
        cone("Hoja", 0.3, 0.0, rng.uniform(0.9, 1.5), (math.cos(a) * 0.35, math.sin(a) * 0.35, 0.6), color, root,
             rot=(rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), 0.0), verts=4, rough=0.9)


def mushroom(index, loc, rng):
    root = group(f"Seta{index:02d}", loc)
    sc = rng.uniform(0.8, 1.5)
    cyl("Pie", 0.35 * sc, 1.2 * sc, (0, 0, 0.6 * sc), (250, 240, 220), root, verts=8)
    ball("Sombrero", 1.0 * sc, (0, 0, 1.3 * sc), (225, 55, 55), root, scale=(1.0, 1.0, 0.6))
    for k in range(4):
        a = k * 1.6
        ball("Punto", 0.2 * sc, (math.cos(a) * 0.65 * sc, math.sin(a) * 0.65 * sc, 1.65 * sc), (255, 255, 255), root)


def campfire(name, loc):
    root = group(name, loc)
    for k in range(9):
        a = k * 2 * math.pi / 9
        ico(f"Piedra{k}", 0.65, (math.cos(a) * 1.8, math.sin(a) * 1.8, 0.35), STONE if k % 2 else STONE_DARK, root, scale=(1.0, 1.0, 0.7), rough=0.95)
    for k in range(3):
        a = k * 2.1
        cyl(f"Leno{k}", 0.28, 2.6, (math.cos(a) * 0.45, math.sin(a) * 0.45, 0.6), TRUNK, root, rot=(math.radians(70), 0.0, a), verts=8, rough=0.9)
    cone("Llama", 0.9, 0.0, 2.6, (0, 0, 1.6), (255, 150, 40), root, verts=6, glow=5.0)
    cone("LlamaInterior", 0.5, 0.0, 1.7, (0, 0, 1.3), (255, 230, 100), root, verts=6, glow=6.0)
    return root


def nature():
    rng = random.Random(SEED + 4)
    root = group("Naturaleza", (0, 0, 0))
    for k in range(int(16 * DENSITY * AREA)):
        radius = rng.uniform(7, 15)
        spot = scatter(1, radius, rng)
        if spot:
            blob(f"CespedParche{k}", radius, 0.1, (spot[0][0], spot[0][1], 0.33 + k * 0.008),
                 rng.choice(((140, 235, 85), GRASS_2, (105, 215, 60))), root, noise=0.15, seg=24, seed=k + 30, rough=0.9)
    for index, (x, y) in enumerate(scatter(int(70 * DENSITY * AREA), 3, rng)):
        (round_tree if index % 5 < 3 else pine_tree)(index, (x, y, 0), rng)
    rim = random.Random(SEED + 9)
    index = 200
    for k in range(int(100 * DENSITY * AREA)):
        angle = rim.uniform(0, 2 * math.pi)
        radius = rim.uniform(ISLAND_R - 13, ISLAND_R - 4)
        x, y = math.cos(angle) * radius, math.sin(angle) * radius
        if rim_ok(x, y):
            (pine_tree if k % 3 else round_tree)(index, (x, y, 0), rim)
            index += 1
    for index, (x, y) in enumerate(scatter(int(30 * DENSITY * AREA), 1, rng)):
        bush(index, (x, y, 0), rng)
    for index, (x, y) in enumerate(scatter(int(26 * DENSITY * AREA), 1, rng)):
        rock(index, (x, y), rng)
    for index, (x, y) in enumerate(scatter(int(60 * DENSITY * AREA), 0, rng)):
        flower_patch(index, (x, y, 0.1), rng)
    for index, (x, y) in enumerate(scatter(int(150 * DENSITY * AREA), -1, rng)):
        tuft(index, (x, y, 0.1), rng)
    for index, (x, y) in enumerate(scatter(int(14 * DENSITY * AREA), 1, rng)):
        mushroom(index, (x, y, 0.1), rng)
    giant_tree((-30, 70, 0.1))
    return root


def bridge(name, angle, r0, r1):
    """Puente de cuerda con tablas, desde la isla central hasta una isla de misiones."""
    root = group(name, (0, 0, 0), angle)
    length = r1 - r0
    for i in range(int(length / 1.3)):
        box(f"Tabla{i}", (1.0, 8.0, 0.35), (r0 + 0.65 + i * 1.3, 0, -0.15), PLANK if i % 2 else WOOD, root, bevel=0.0)
    for side in (-1, 1):
        box("CuerdaAlta", (length, 0.22, 0.22), ((r0 + r1) / 2, side * 4.1, 2.2), WOOD_DARK, root, bevel=0.0)
        for j in range(int(length / 7) + 1):
            box("Poste", (0.6, 0.6, 2.8), (r0 + j * 7, side * 4.1, 1.1), WOOD_DARK, root, bevel=0.0)
    return root


# ---------- Islas de misiones (lugares de anime) ----------
# Se construyen en el espacio de diseño (radio 70, centro en 0,0, +X hacia fuera) y luego
# place_island() las escala x3.43, las gira y las coloca. Cada una tiene su colección.
def hills(root, rng, rgb, count, ok):
    placed = 0
    for _ in range(count * 8):
        if placed >= count:
            break
        x, y = rng.uniform(-60, 60), rng.uniform(-60, 60)
        if math.hypot(x, y) > 58 or not ok(x, y):
            continue
        ico("Colina", rng.uniform(5, 10), (x, y, 0.2), rgb, root, scale=(1.3, 1.0, 0.3), sub=2, smooth=True, rough=0.9)
        placed += 1


def camel(root, x, y, yaw):
    g = sgroup(root, "Camello", (x, y, 0.1), yaw)
    col = (205, 160, 100)
    box("Cuerpo", (4.2, 1.8, 1.8), (0, 0, 2.8), col, g)
    ball("Joroba", 1.0, (0.2, 0, 4.2), col, g, scale=(1.0, 0.9, 1.1))
    ball("Joroba2", 0.9, (-1.3, 0, 4.0), col, g)
    box("Cuello", (0.8, 0.8, 2.6), (2.4, 0, 4.0), col, g, rot=(0.0, 0.4, 0.0), bevel=0.0)
    ball("Cabeza", 0.8, (3.1, 0, 5.2), col, g, scale=(1.4, 1.0, 1.0))
    for sx in (-1.4, 1.4):
        for sy in (-0.6, 0.6):
            box("Pata", (0.5, 0.5, 2.0), (sx, sy, 1.0), (180, 135, 85), g, bevel=0.0)


def giant_tree(loc):
    root = group("ArbolGigante", loc)
    cone("Tronco", 4.2, 2.2, 24, (0, 0, 12), TRUNK, root, verts=10, rough=0.9)
    for k in range(5):
        a = k * 2 * math.pi / 5
        cone("Raiz", 1.6, 0.4, 7, (math.cos(a) * 3.8, math.sin(a) * 3.8, 1.5), TRUNK, root, rot=(math.sin(a) * 0.9, -math.cos(a) * 0.9, 0.0), verts=6, rough=0.9)
    rng = random.Random(SEED + 31)
    for k, (dx, dy, dz, r) in enumerate(((0, 0, 30, 14), (9, 3, 26, 9), (-8, -4, 27, 10), (3, -9, 24, 8), (-3, 9, 25, 8), (0, 0, 38, 9))):
        ico(f"Copa{k}", r, (dx, dy, dz), LEAVES[k % 3], root, sub=2, smooth=True, rough=0.9)
    for k in range(16):
        a = rng.uniform(0, 2 * math.pi)
        d = rng.uniform(6, 13)
        ball("Fruta", 0.7, (math.cos(a) * d, math.sin(a) * d, rng.uniform(22, 32)), GOLD, root, glow=3.0)
    for k in range(14):
        a = k * 2 * math.pi / 14
        ico("PiedraArbol", 1.2, (math.cos(a) * 12, math.sin(a) * 12, 0.5), STONE if k % 2 else STONE_DARK, root, scale=(1.0, 1.0, 0.6), rough=0.95)
        ball("FlorArbol", 0.4, (math.cos(a + 0.2) * 10, math.sin(a + 0.2) * 10, 0.5), RAINBOW[k % len(RAINBOW)], root, glow=1.0)
    return root


SKIN = (255, 220, 185)


def lw(c, yaw, x, y):
    """Local de una isla -> mundo."""
    ca, sa = math.cos(yaw), math.sin(yaw)
    return (c[0] + x * ca - y * sa, c[1] + x * sa + y * ca)


def sgroup(parent, name, loc, yaw=0.0):
    obj = group(name, loc, yaw)
    obj.parent = parent
    return obj


def empty_at(root, name, x, y, z=0.3, size=0.8):
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = "PLAIN_AXES"
    obj.empty_display_size = size
    obj.location = (x, y, z)
    _target[0].objects.link(obj)
    obj.parent = root
    return obj


def marker(root, name, x, y, rgb, r=2.2):
    cyl(f"{name}_Disco", r, 0.2, (x, y, 0.15), rgb, root, verts=16, glow=1.5, rough=0.3)
    torus(f"{name}_Aro", r, 0.22, (x, y, 0.3), rgb, root, ns=20, nm=6, glow=3.0, rough=0.3)
    empty_at(root, name, x, y)


def ore_node(root, name, x, y, rgb, rng):
    for k in range(3):
        a, d = rng.uniform(0, 6.28), rng.uniform(0.6, 1.8)
        ico(f"{name}_Roca{k}", rng.uniform(0.9, 1.6), (x + math.cos(a) * d, y + math.sin(a) * d, 0.6), STONE_DARK, root, scale=(1.0, 1.0, 0.8), rough=0.95)
    for k in range(3):
        cone(f"{name}_Cristal{k}", rng.uniform(0.5, 0.9), 0.0, rng.uniform(2.0, 3.6), (x + rng.uniform(-0.8, 0.8), y + rng.uniform(-0.8, 0.8), 1.8),
             rgb, root, rot=(rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 0.0), verts=6, glow=1.6, rough=0.2)
    empty_at(root, name, x, y)


def boss_arena(root, x, y, floor, trim, glow, radius=14.0, pillars=10):
    cyl("Jefe_Suelo", radius, 0.7, (x, y, 0.35), floor, root, verts=48, rough=0.9)
    torus("Jefe_Anillo", radius - 0.6, 0.5, (x, y, 0.8), glow, root, ns=48, nm=6, glow=2.5, rough=0.3)
    torus("Jefe_AnilloInt", radius * 0.55, 0.3, (x, y, 0.8), trim, root, ns=40, nm=6, rough=0.4)
    for k in range(pillars):
        a = k * 2 * math.pi / pillars
        px, py = x + math.cos(a) * (radius + 1.5), y + math.sin(a) * (radius + 1.5)
        box("Jefe_Pilar", (2.0, 2.0, 8.0), (px, py, 4.0), trim, root, rot=(0.0, 0.0, a))
        ball("Jefe_Orbe", 0.9, (px, py, 8.8), glow, root, glow=3.0)
    marker(root, "Jefe_Arena", x, y, glow, r=3.0)


def stone_path(root, rng, x0, x1, half=4.0, colors=(STONE, STONE_DARK, (170, 170, 188)), z=0.15):
    n = int(abs(x1 - x0) / 2.9)
    sgn = 1 if x1 > x0 else -1
    for i in range(n + 1):
        for k, lat in enumerate((-half, -half / 2, 0.0, half / 2, half)):
            cyl("Adoq", rng.uniform(1.1, 1.5), 0.3, (x0 + sgn * i * 2.9 + rng.uniform(-0.5, 0.5), lat + rng.uniform(-0.4, 0.4), z),
                colors[(i + k) % len(colors)], root, verts=9, rough=0.95)


def anime_base(name, top, side, cliff, cliff_dark, seed):
    """Base de isla de misiones en espacio de diseño (radio 70, centro en el origen, +X hacia fuera)."""
    root = group(name, (0, 0, 0))
    R = MISSION_R
    blob("Suelo", R, 3.0, (0, 0, -1.5), top, root, noise=0.05, seg=56, seed=seed, rough=0.9)
    blob("Terraza", R + 6, 4.0, (0, 0, -5.0), side, root, noise=0.06, seg=56, seed=seed + 1, taper=0.04, rough=0.9)
    blob("Roca", R + 9, 6.0, (0, 0, -10.0), cliff, root, noise=0.07, seg=56, seed=seed + 2, taper=0.1, rough=0.95)
    cone("RocaBase", 10.0, R + 9, 34.0, (0, 0, -30.0), cliff_dark, root, verts=56, rough=0.95)
    rng = random.Random(seed)
    for k in range(30):
        a = k * 2 * math.pi / 30 + rng.uniform(-0.05, 0.05)
        if abs(a % (2 * math.pi) - math.pi) < 0.22:
            continue
        r = R + rng.uniform(8, 15)
        ico(f"RocaBorde{k}", rng.uniform(4.0, 8.5), (math.cos(a) * r, math.sin(a) * r, rng.uniform(-12, -5)),
            cliff if k % 2 else cliff_dark, root, rot=(0.0, 0.0, rng.uniform(0, 6.28)), scale=(1.0, 1.0, rng.uniform(0.8, 1.2)), rough=0.95)
    empty_at(root, "Entrada", -R + 5, 0)
    return root


# ----- Wano -----
def torii(root, x, y, s=1.0, rgb=(215, 50, 50)):
    for sy in (-1, 1):
        cyl("ToriiPilar", 0.6 * s, 9 * s, (x, y + sy * 3.4 * s, 4.5 * s), rgb, root, verts=10)
    box("ToriiViga", (1.2 * s, 9.8 * s, 0.9 * s), (x, y, 9.0 * s), (30, 30, 40), root, bevel=0.0)
    box("ToriiViga2", (1.0 * s, 8.0 * s, 0.6 * s), (x, y, 7.2 * s), rgb, root, bevel=0.0)


def pagoda(root, x, y, base, wall, roof, gold, tiers=4):
    box("PagodaBase", (base + 5, base + 5, 3.0), (x, y, 1.5), STONE_DARK, root, rough=0.95)
    z = 3.0
    for i in range(tiers):
        w = base * (1 - 0.17 * i)
        box(f"Piso{i}", (w, w, 4.0), (x, y, z + 2.0), wall, root, rough=0.85)
        cone(f"Tejado{i}", (w + 3.2) / math.sqrt(2), 0.0, 3.0, (x, y, z + 5.0), roof, root, rot=(0.0, 0.0, math.pi / 4), verts=4, rough=0.6)
        z += 4.6
    cone("Remate", 0.9, 0.0, 3.0, (x, y, z + 2.2), gold, root, verts=8, rough=0.3, glow=0.6)
    for sy in (-1, 1):
        ball("Shachi", 0.8, (x, y + sy * 1.5, z + 0.8), gold, root, rough=0.3, glow=0.5)


def jhouse(root, name, x, y, yaw, s=1.0):
    g = sgroup(root, name, (x, y, 0.1), yaw)
    box("Paredes", (7 * s, 6 * s, 3.4 * s), (0, 0, 1.7 * s), (205, 165, 115), g, rough=0.85)
    cone("Tejado", 8.6 * s / math.sqrt(2), 0.0, 3.4 * s, (0, 0, 5.1 * s), (55, 72, 98), g, rot=(0.0, 0.0, math.pi / 4), verts=4, rough=0.6)
    box("Puerta", (1.6 * s, 0.3, 2.4 * s), (0, -3.05 * s, 1.3 * s), DOOR, g, bevel=0.0)
    for sx in (-2.2, 2.2):
        box("Papel", (1.5 * s, 0.25, 1.3 * s), (sx * s, -3.05 * s, 2.2 * s), WINDOW, g, glow=1.5, bevel=0.0)
    ball("Farolillo", 0.5 * s, (2.6 * s, -3.4 * s, 3.0 * s), (230, 50, 50), g, glow=4.0)
    return g


def bamboo(root, x, y, rng):
    h = rng.uniform(9, 15)
    cyl("Bambu", 0.22, h, (x, y, h / 2), (110, 190, 80), root, verts=6)
    for k in range(int(h // 3)):
        cyl("Nudo", 0.3, 0.18, (x, y, 2.5 + k * 3), (80, 150, 60), root, verts=6)
    cone("Hoja", 0.9, 0.0, 2.2, (x, y, h + 0.5), (140, 210, 90), root, rot=(0.3, 0.0, rng.uniform(0, 6)), verts=4)


def sakura(root, x, y, rng):
    sc = rng.uniform(0.9, 1.4)
    cone("Tronco", 0.8 * sc, 0.5 * sc, 4.5 * sc, (x, y, 2.2 * sc), (110, 75, 60), root, verts=8, rough=0.9)
    for k, (dx, dy, dz, r) in enumerate(((0, 0, 6.5, 3.6), (2.2, 0.8, 5.4, 2.5), (-1.8, -1.0, 8.3, 2.4))):
        ico(f"Flor{k}", r * sc, (x + dx * sc, y + dy * sc, dz * sc), (255, 170, 205) if k % 2 == 0 else (255, 205, 228), root, sub=2, smooth=True, rough=0.9)


# ----- Marineford -----
def cannon(root, x, y, yaw):
    g = sgroup(root, "Canon", (x, y, 0.15), yaw)
    box("Afuste", (3.0, 1.8, 0.9), (0, 0, 0.9), WOOD_DARK, g, bevel=0.0)
    cyl("Tubo", 0.8, 4.2, (0.6, 0, 1.7), IRON, g, rot=(0.0, math.pi / 2 - 0.15, 0.0), verts=12, rough=0.4)
    for sy in (-1, 1):
        cyl("Rueda", 0.9, 0.3, (0, sy * 1.0, 0.9), WOOD_DARK, g, rot=(math.pi / 2, 0.0, 0.0), verts=10)


def ship(root, x, y, yaw):
    g = sgroup(root, "Barco", (x, y, 0.15), yaw)
    for k in (-4, 0, 4):
        box("Cuna", (1.0, 5.0, 1.2), (k, 0, 0.6), WOOD_DARK, g, bevel=0.0)
    box("Casco", (16, 5.6, 3.2), (0, 0, 2.8), (140, 95, 55), g, rough=0.9)
    cone("Proa", 2.8, 0.0, 4.0, (10.0, 0, 2.8), (140, 95, 55), g, rot=(0.0, math.pi / 2, 0.0), verts=4)
    box("Cubierta", (15, 5.0, 0.4), (0, 0, 4.5), PLANK, g, bevel=0.0)
    for k, mx in enumerate((-3, 3)):
        cyl("Mastil", 0.35, 13, (mx, 0, 11), WOOD_DARK, g, verts=8)
        box("Vela", (0.3, 4.6, 6.0), (mx + 0.3, 0, 12), (250, 248, 240), g, bevel=0.0)
        box("VelaRaya", (0.32, 4.6, 1.0), (mx + 0.3, 0, 14.2), (40, 80, 160), g, bevel=0.0)
    box("Bandera", (0.2, 2.0, 1.2), (-3, 0, 17.6), (40, 80, 160), g, glow=0.4, bevel=0.0)


# ----- Alabasta -----
def palm(root, x, y, rng):
    h, lean = rng.uniform(9, 13), rng.uniform(-0.25, 0.25)
    cyl("Tronco", 0.55, h, (x + math.sin(lean) * h / 2, y, math.cos(lean) * h / 2), (150, 105, 65), root, rot=(0.0, lean, 0.0), verts=8, rough=0.9)
    tx, tz = x + math.sin(lean) * h, math.cos(lean) * h
    for k in range(7):
        a = k * 2 * math.pi / 7
        ico("Fronda", 1.0, (tx + math.cos(a) * 1.8, y + math.sin(a) * 1.8, tz - 0.2), (60, 170, 80), root, rot=(0.0, 0.45, a), scale=(2.6, 0.55, 0.15), rough=0.9)
    ball("Coco", 0.5, (tx, y, tz - 0.6), (110, 75, 40), root)


def cactus(root, x, y, rng):
    h = rng.uniform(3.5, 6.5)
    cyl("Cactus", 0.6, h, (x, y, h / 2), (70, 160, 80), root, verts=8)
    for sy in (-1, 1):
        cyl("Brazo", 0.4, 1.8, (x, y + sy * 1.2, h * 0.55), (70, 160, 80), root, rot=(math.pi / 2, 0.0, 0.0), verts=8)
        cyl("BrazoSube", 0.4, 1.6, (x, y + sy * 2.0, h * 0.55 + 0.8), (70, 160, 80), root, verts=8)


def onion_tower(root, x, y, h, r, dome, gold):
    cyl("Torre", r, h, (x, y, h / 2), (235, 205, 150), root, verts=16, rough=0.85)
    cyl("TorreAnillo", r + 0.4, 0.6, (x, y, h), gold, root, verts=16, glow=0.3, rough=0.3)
    ball("Cupula", r * 1.2, (x, y, h + r * 0.9), dome, root, scale=(1.0, 1.0, 1.3), rough=0.4)
    cone("Aguja", 0.4, 0.0, 3.0, (x, y, h + r * 2.4), gold, root, verts=6, glow=0.5, rough=0.3)


# ----- Punk Hazard (mitad hielo, mitad lava) -----


def npc(parent, name, x, y, outfit, hair):
    g = sgroup(parent, name, (x, y, 0.6))
    for sx in (-0.5, 0.5):
        box("Pierna", (0.8, 0.8, 2.2), (sx, 0, 1.1), (50, 50, 70), g, bevel=0.0)
    box("Torso", (2.0, 1.2, 2.6), (0, 0, 3.5), outfit, g)
    for sx in (-1.4, 1.4):
        box("Brazo", (0.7, 0.7, 2.4), (sx, 0, 3.6), outfit, g, bevel=0.0)
    ball("Cabeza", 1.1, (0, 0, 5.8), SKIN, g)
    ball("Pelo", 1.2, (0, 0.2, 6.2), hair, g, scale=(1.0, 1.0, 0.7))
    box("Signo", (0.5, 0.5, 1.5), (0, 0, 9.0), GOLD, g, glow=2.0, bevel=0.0)
    ball("SignoPunto", 0.38, (0, 0, 7.6), GOLD, g, glow=2.0)
    empty_at(parent, f"NPC_{name}", x, y, 0.6)


def mission_head(index, spec):
    """Plataforma del NPC de misiones en la isla principal, al final del camino diagonal."""
    sx, sy = spec["dir"]
    angle = math.atan2(sy, sx)
    r = ISLAND_R - 16
    root = group(f"PuestoMision_{spec['zone']}", (math.cos(angle) * r, math.sin(angle) * r, 0.1), angle)
    cyl("Plataforma", 11, 0.6, (0, 0, 0.3), STONE, root, verts=32, rough=0.95)
    torus("PlataformaAro", 10.4, 0.35, (0, 0, 0.7), spec["rgb"], root, ns=36, nm=6, glow=2.5, rough=0.3)
    cyl("PlataformaCentro", 4.5, 0.2, (0, 0, 0.7), spec["rgb"], root, verts=24, glow=1.0, rough=0.3)
    npc(root, f"Mision_{spec['zone']}", 0, 0, spec["outfit"], spec["hair"])
    for sy_ in (-1, 1):
        box("PostePanel", (0.6, 0.6, 4.2), (-4, -8 + sy_ * 2.6, 2.1), WOOD_DARK, root, bevel=0.0)
    box("TablonMisiones", (0.5, 6.0, 3.0), (-4, -8, 3.4), PLANK, root, bevel=0.0)
    for k in range(3):
        box("Nota", (0.2, 1.3, 1.6), (-4.3, -8 + (k - 1) * 1.8, 3.4), (250, 245, 225), root, bevel=0.0)
    box("TablonBanda", (0.55, 6.2, 0.8), (-4, -8, 5.2), spec["rgb"], root, glow=0.6, bevel=0.0)
    for sy_ in (-1, 1):
        lx, ly = lw((0, 0), angle, 6, sy_ * 8)
        lamp(f"FarolaMision_{index}_{sy_}", (math.cos(angle) * r + lx, math.sin(angle) * r + ly, 0.1))
    ax, ay = lw((0, 0), angle, ISLAND_R - 3, 0)
    arch(f"ArcoMision_{index}", (ax, ay, 0.0), angle + math.pi / 2, spec["rgb"])
    return root


def diag_roads():
    root = group("CaminosDiagonales", (0, 0, 0))
    rng = random.Random(SEED + 11)
    for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
        angle = math.atan2(sy, sx)
        d = PLAZA_R + 2
        index = 0
        while d < ISLAND_R - 26:
            for k, lat in enumerate((-3.6, -1.2, 1.2, 3.6)):
                x, y = lw((0, 0), angle, d + rng.uniform(-0.4, 0.4), lat + rng.uniform(-0.3, 0.3))
                cyl("AdoqDiag", rng.uniform(1.1, 1.5), 0.3, (x, y, 0.2), (STONE, STONE_DARK, (170, 170, 188))[(index + k) % 3], root, verts=9, rough=0.95)
            d += 2.9
            index += 1
    return root


def village():
    """Ocho casas alrededor de la plaza, entre los caminos."""
    root = group("Aldea", (0, 0, 0))
    for k in range(8):
        a = math.radians(22.5 + 45 * k)
        cabin(f"CasaAldea{k}", (math.cos(a) * 52, math.sin(a) * 52, 0.1), yaw=a - math.pi / 2, s=1.25, accent=RAINBOW[k % len(RAINBOW)], accent_glow=0.8)
    return root


# ---------- Montaje ----------
def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    for mesh in list(bpy.data.meshes):
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        if mat.users == 0:
            bpy.data.materials.remove(mat)
    _materials.clear()


def build_vista(vista):
    """Mar, sol, cielo y cámara. Solo para mirar: no se exporta."""
    into(vista)
    cyl("Mar", 2400.0, 1.0, (0, 0, -48), (70, 200, 255), None, verts=64, rough=0.1, glow=0.15)
    for k, (rad, alpha_rgb) in enumerate(((ISLAND_R + 40, (200, 245, 255)), (ISLAND_R + 55, (150, 225, 255)))):
        torus(f"Espuma{k}", rad, 1.2, (0, 0, -47.2), alpha_rgb, None, ns=72, nm=6, rough=0.3, glow=0.4)
    blob("HaloIsla", ISLAND_R + 62, 0.3, (0, 0, -47.4), (120, 230, 255), None, noise=0.05, seg=64, seed=70, rough=0.1, glow=0.2)
    for index, spec in enumerate(MISSIONS):
        sx, sy = spec["dir"]
        blob(f"Halo_{spec['zone']}", MISSION_REAL_R + 38, 0.3, (sx * MISSION_D / math.sqrt(2), sy * MISSION_D / math.sqrt(2), -47.4),
             (120, 230, 255), None, noise=0.06, seg=48, seed=71 + index, rough=0.1, glow=0.2)
    cloud_rng = random.Random(SEED + 21)
    for k in range(14):
        a, r, z = cloud_rng.uniform(0, 2 * math.pi), cloud_rng.uniform(980, 1400), cloud_rng.uniform(80, 160)
        puff = group(f"Nube{k}", (math.cos(a) * r, math.sin(a) * r, z))
        for j in range(cloud_rng.randint(4, 7)):
            ball("Bola", cloud_rng.uniform(8, 14), (j * 8 - 20, cloud_rng.uniform(-4, 4), cloud_rng.uniform(-3, 3)), (255, 255, 255), puff,
                 scale=(1.4, 1.0, 0.7), rough=1.0)
    light = bpy.data.lights.new("Sol", "SUN")
    light.energy = 3.5
    sun = bpy.data.objects.new("Sol", light)
    sun.rotation_euler = (math.radians(50), 0.0, math.radians(35))
    vista.objects.link(sun)
    cam_data = bpy.data.cameras.new("Camara")
    cam = bpy.data.objects.new("Camara", cam_data)
    cam.location = (820, -1000, 680)
    cam.rotation_euler = (Vector((0, 0, 0)) - Vector(cam.location)).to_track_quat("-Z", "Y").to_euler()
    vista.objects.link(cam)
    scene = bpy.context.scene
    scene.camera = cam
    try:
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.look = "None"
    except Exception:
        pass
    world = scene.world or bpy.data.worlds.new("Cielo")
    scene.world = world
    try:
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        if bg is not None:
            bg.inputs["Color"].default_value = lin((135, 206, 250))
            bg.inputs["Strength"].default_value = 1.0
    except Exception:
        pass


def preview_view():
    """Deja la vista 3D en Material Preview, mirando el archipiélago desde arriba."""
    try:
        for window in bpy.context.window_manager.windows:
            for area in window.screen.areas:
                if area.type != "VIEW_3D":
                    continue
                for space in area.spaces:
                    if space.type != "VIEW_3D":
                        continue
                    space.shading.type = "MATERIAL"
                    space.clip_end = 6000.0
                    for attr in ("show_relationship_lines", "show_floor", "show_axis_x", "show_axis_y", "show_extras"):
                        try:
                            setattr(space.overlay, attr, False)
                        except Exception:
                            pass
                    region = space.region_3d
                    region.view_location = (0, 0, 0)
                    region.view_distance = 4200.0
                    # Vista casi cenital: evita que la perspectiva oculte unas islas detras de otras.
                    region.view_rotation = Vector((0.18, -0.24, -1.0)).to_track_quat("-Z", "Y")
    except Exception as error:
        print(f"[hub_isla] no pude ajustar la vista: {error}")


def tri_count(objects):
    total = 0
    for obj in objects:
        if obj.type == "MESH":
            total += sum(len(poly.vertices) - 2 for poly in obj.data.polygons)
    return total


def triangles(coll):
    return tri_count(coll.all_objects)


def export_merged(name, coll):
    """Une las piezas de la colección por material y deja los Empties sueltos."""
    bpy.context.view_layer.update()
    objs = list(coll.all_objects)
    data = {}
    for obj in objs:
        if obj.type != "MESH" or not obj.data.materials:
            continue
        mat = obj.data.materials[0]
        verts, faces = data.setdefault(mat, ([], []))
        mw = obj.matrix_world
        base = len(verts)
        verts.extend(tuple(mw @ v.co) for v in obj.data.vertices)
        faces.extend(tuple(base + i for i in poly.vertices) for poly in obj.data.polygons)
    empties = [obj for obj in objs if obj.type == "EMPTY"]
    out = bpy.data.collections.new(f"{name}_unido")
    bpy.context.scene.collection.children.link(out)
    made, meshes = [], []
    try:
        for index, (mat, (verts, faces)) in enumerate(data.items()):
            mesh = bpy.data.meshes.new(f"{name}_malla{index:03d}")
            mesh.from_pydata(verts, [], faces)
            mesh.update()
            mesh.materials.append(mat)
            obj = bpy.data.objects.new(f"{name}_{mat.name}", mesh)
            out.objects.link(obj)
            made.append(obj)
            meshes.append(mesh)
        export(name, coll, made + empties)
    finally:
        for obj in made:
            bpy.data.objects.remove(obj, do_unlink=True)
        for mesh in meshes:
            bpy.data.meshes.remove(mesh)
        bpy.data.collections.remove(out)


def export_any(name, coll):
    if MERGE_EXPORT:
        try:
            export_merged(name, coll)
            return
        except Exception as error:
            print(f"[hub_isla] no se pudo unir {name} ({error}); exporto sin unir")
    export(name, coll)


def export(name, coll, objects=None):
    objects = list(coll.all_objects) if objects is None else objects
    if not objects:
        return
    try:
        bpy.ops.object.select_all(action="DESELECT")
        for obj in objects:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = objects[0]
        path = os.path.join(OUT_DIR, f"{name}.fbx")
        bpy.ops.export_scene.fbx(
            filepath=path,
            use_selection=True,
            object_types={"MESH", "EMPTY"},
            axis_forward="-Z",
            axis_up="Y",
            apply_unit_scale=True,
            add_leaf_bones=False,
            path_mode="COPY",
            embed_textures=False,
        )
        print(f"[hub_isla] {name}.fbx  ({len(objects)} objetos, {tri_count(objects)} triángulos)")
    except Exception as error:
        print(f"[hub_isla] falló la exportación de {name}: {error}")


def build():
    clear_scene()
    try:
        bpy.context.scene.name = f"Hub {VERSION}"
    except Exception:
        pass
    scene_root = bpy.context.scene.collection
    hub = collection("Hub", scene_root)
    vista = collection("Vista", scene_root)
    zone_names = ["Isla", "Plaza", "CamposEntrenamiento", "Modalidades", "Tienda", "Ruleta", "Tableros", "Naturaleza"] + [m["zone"] for m in MISSIONS]
    zones = {name: collection(name, hub) for name in zone_names}

    into(zones["Isla"])
    island()
    into(zones["Plaza"])
    plaza()
    patches()
    into(zones["CamposEntrenamiento"])
    training_fields()
    into(zones["Plaza"])
    gem_trail()
    campfire("Hoguera1", (-64, -30, 0.1))
    campfire("Hoguera2", (64, 30, 0.1))
    village()
    diag_roads()
    for index, spec in enumerate(CENTRAL_MISSION_HEADS):
        mission_head(index, spec)
    into(zones["Naturaleza"])
    nature()
    for index, spec in enumerate(MISSIONS):
        into(zones[spec["zone"]])
        mission_island(index, spec)
    build_vista(vista)
    return hub, zones


def main():
    print(f"[hub_isla] versión {VERSION}")
    hub, zones = build()
    os.makedirs(OUT_DIR, exist_ok=True)
    preview_view()
    print(f"[hub_isla] total: {triangles(hub)} triángulos")
    export_any("hub_completo", hub)
    for name, coll in zones.items():
        export_any(name.lower(), coll)
    print(f"[hub_isla] listo. Archivos en {OUT_DIR}")


# --- Helpers y paleta de islas de misión v8 (radio real 240) ---
# ======================================================================
# Islas de misiones a tamaño real (radio 240).
# Cada isla se construye en su propio espacio local: centro en (0, 0),
# +X hacia fuera y el puente llega por -X. Después place_island() la gira
# y la coloca. Los edificios se hacen a escala de jugador (puerta ~6 studs).
# ======================================================================
SNOW = (240, 248, 255)
ICE = (150, 205, 245)
LAVA = (255, 95, 20)
OBSIDIAN = (48, 40, 62)
MARBLE = (236, 240, 246)
NAVY = (40, 80, 160)
J_RED = (215, 50, 50)
J_ROOF = (55, 72, 98)
J_WALL = (246, 240, 222)
ADOBE = (235, 205, 150)
BLUE_A = (60, 140, 220)
BONE = (232, 226, 210)
INK = (30, 30, 40)
SLATE = (55, 72, 98)


def cnt(n):
    return max(1, int(n * DENSITY))


def grow(obj, s):
    """Escala un grupo entero (lo que cuelga de él crece con él)."""
    obj.scale = (s, s, s)
    return obj


def seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def dist_line(x, y, pts):
    return min(seg_dist(x, y, a[0], a[1], b[0], b[1]) for a, b in zip(pts, pts[1:]))


def y_at(pts, x):
    """Altura (y) de una polilínea creciente en x."""
    for a, b in zip(pts, pts[1:]):
        if a[0] <= x <= b[0] and b[0] != a[0]:
            return a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0])
    return pts[-1][1] if x > pts[-1][0] else pts[0][1]


class Keep:
    """Zonas ocupadas: así los árboles y las rocas no pisan edificios ni caminos."""

    def __init__(self):
        self.circles, self.rects, self.lines = [], [], []

    def circle(self, x, y, r):
        self.circles.append((x, y, r))

    def rect(self, x0, x1, y0, y1):
        self.rects.append((min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)))

    def line(self, pts, w):
        self.lines.append((pts, w))

    def blocked(self, x, y, m=0.0):
        for cx, cy, r in self.circles:
            if math.hypot(x - cx, y - cy) < r + m:
                return True
        for x0, x1, y0, y1 in self.rects:
            if x0 - m < x < x1 + m and y0 - m < y < y1 + m:
                return True
        for pts, w in self.lines:
            for a, b in zip(pts, pts[1:]):
                if seg_dist(x, y, a[0], a[1], b[0], b[1]) < w + m:
                    return True
        return False


def spots(rng, n, keep, m=0.0, claim=0.0, rmax=205.0, xr=(-230, 230), yr=(-230, 230), extra=None):
    """Puntos libres al azar. Con claim>0 cada punto elegido reserva un círculo (para que no se solapen)."""
    out = []
    for _ in range(n * 25):
        if len(out) >= n:
            break
        x, y = rng.uniform(*xr), rng.uniform(*yr)
        if math.hypot(x, y) > rmax or keep.blocked(x, y, m):
            continue
        if extra is not None and not extra(x, y):
            continue
        out.append((x, y))
        if claim > 0.0:
            keep.circle(x, y, claim)
    return out


def smooth(pts, per=8):
    """Curva suave (Catmull-Rom) que pasa por todos los puntos."""
    if len(pts) < 3:
        return [tuple(p) for p in pts]
    P = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(per):
            t = k / per
            t2, t3 = t * t, t * t * t
            out.append(tuple(
                0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                       + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3)
                for j in (0, 1)))
    out.append(tuple(pts[-1]))
    return out


# ---------- Suelo, caminos y agua ----------
_layer = [0]


def ground(root, name, x, y, r, rgb, seed=0, sx=1.0, sy=1.0, noise=0.08, rot=0.0, **kw):
    """Mancha de suelo de color (capas casi planas que no tapan los caminos)."""
    _layer[0] += 1
    z = 0.04 + (_layer[0] % 25) * 0.006
    kw.setdefault("rough", 0.95)
    obj = blob(name, r, 0.3, (x, y, z), rgb, root, noise=noise, seg=40, seed=seed, **kw)
    obj.scale = (sx, sy, 1.0)
    obj.rotation_euler = (0.0, 0.0, rot)
    return obj


def ribbon(name, pts, width, z, rgb, parent=None, thick=0.3, **kw):
    """Cinta sólida que sigue una polilínea (caminos, ríos, ríos de lava)."""
    n = len(pts)
    verts = []
    hw, t = width / 2.0, thick / 2.0
    for i, p in enumerate(pts):
        a, b = pts[max(0, i - 1)], pts[min(n - 1, i + 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln, dx / ln
        verts += [(p[0] + nx * hw, p[1] + ny * hw, z + t), (p[0] - nx * hw, p[1] - ny * hw, z + t),
                  (p[0] - nx * hw, p[1] - ny * hw, z - t), (p[0] + nx * hw, p[1] + ny * hw, z - t)]
    last = 4 * (n - 1)
    faces = [(0, 1, 2, 3), (last + 3, last + 2, last + 1, last)]
    for i in range(n - 1):
        a, b = 4 * i, 4 * (i + 1)
        faces += [(a, b, b + 1, a + 1), (a + 1, b + 1, b + 2, a + 2), (a + 2, b + 2, b + 3, a + 3), (a + 3, b + 3, b, a)]
    kw.setdefault("rough", 0.9)
    return solid(name, _pydata(verts, faces), (0.0, 0.0, 0.0), rgb, parent, **kw)


def road(root, pts, width, edge, mid, keep=None):
    ribbon("CaminoBorde", pts, width, 0.22, edge, root, thick=0.3, rough=0.95)
    ribbon("Camino", pts, width * 0.82, 0.3, mid, root, thick=0.3, rough=0.95)
    if keep is not None:
        keep.line(pts, width / 2 + 2)


def water(root, name, pts, width, rgb=(90, 200, 235), glow=0.4):
    ribbon(name, pts, width, 0.2, rgb, root, thick=0.7, glow=glow, rough=0.1)


def isle_base(name, top, side, cliff, cliff_dark, seed):
    """Base de isla de misiones a tamaño real: suelo, terrazas, acantilado, rocas del borde y embarcadero."""
    root = group(name, (0, 0, 0))
    R = R_ISLE
    blob("Suelo", R, 3.0, (0, 0, -1.5), top, root, noise=0.03, seg=96, seed=seed, rough=0.9)
    blob("Terraza", R + 10, 5.0, (0, 0, -5.5), side, root, noise=0.04, seg=96, seed=seed + 1, taper=0.03, rough=0.9)
    blob("Roca", R + 16, 9.0, (0, 0, -12.5), cliff, root, noise=0.05, seg=96, seed=seed + 2, taper=0.08, rough=0.95)
    cone("RocaBase", 40.0, R + 16, 56.0, (0, 0, -45.0), cliff_dark, root, verts=64, rough=0.95)
    rng = random.Random(seed)
    n = 64
    for k in range(n):
        a = k * 2 * math.pi / n + rng.uniform(-0.03, 0.03)
        if abs(a % (2 * math.pi) - math.pi) < 0.1:
            continue
        r = R + rng.uniform(12, 26)
        ico(f"RocaBorde{k}", rng.uniform(9.0, 20.0), (math.cos(a) * r, math.sin(a) * r, rng.uniform(-22, -8)),
            cliff if k % 2 else cliff_dark, root, rot=(0.0, 0.0, rng.uniform(0, 6.28)),
            scale=(1.0, 1.0, rng.uniform(0.8, 1.25)), rough=0.95)
    for k in range(36):
        a = rng.uniform(0, 2 * math.pi)
        if abs(a % (2 * math.pi) - math.pi) < 0.12:
            continue
        r = R + rng.choice((3, 9))
        ico(f"MataBorde{k}", rng.uniform(4.0, 7.0), (math.cos(a) * r, math.sin(a) * r, -3.5), side, root,
            scale=(1.0, 1.0, 0.45), rough=0.9)
    cyl("Embarcadero", 24.0, 1.0, (-R + 10, 0, 0.5), STONE, root, verts=32, rough=0.95)
    torus("EmbarcaderoAro", 23.0, 0.5, (-R + 10, 0, 1.1), STONE_DARK, root, ns=40, nm=5, rough=0.95)
    empty_at(root, "Entrada", -R + 12, 0)
    return root


# ---------- Piezas pequeñas a escala de isla ----------
def fence_line(root, pts, rgb=WOOD_DARK, h=2.6, gap=5.0, rail=PLANK):
    for a, b in zip(pts, pts[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        if length < 0.1:
            continue
        yaw = math.atan2(dy, dx)
        for z in (h * 0.45, h * 0.85):
            box("Valla", (length, 0.35, 0.4), ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, z), rail, root,
                rot=(0.0, 0.0, yaw), bevel=0.0, rough=0.9)
        n = max(1, int(length / gap))
        for i in range(n + 1):
            t = i / n
            box("PosteValla", (0.55, 0.55, h), (a[0] + dx * t, a[1] + dy * t, h / 2), rgb, root, bevel=0.0, rough=0.9)


def banner(root, x, y, rgb, h=16.0, w=4.5, yaw=0.0, trim=(250, 250, 250)):
    g = sgroup(root, "Estandarte", (x, y, 0.1), yaw)
    cyl("Mastil", 0.35, h, (0, 0, h / 2), IRON, g, verts=6)
    box("Tela", (0.25, w, h * 0.55), (0.3, w / 2 + 0.3, h * 0.68), rgb, g, glow=0.3, bevel=0.0)
    box("TelaBanda", (0.3, w, 0.9), (0.3, w / 2 + 0.3, h * 0.68 + h * 0.18), trim, g, bevel=0.0)
    ball("Remate", 0.6, (0, 0, h + 0.4), GOLD, g, glow=1.0)
    return g


def tent(root, x, y, yaw, rgb, s=1.0):
    g = sgroup(root, "Tienda", (x, y, 0.1), yaw)
    cone("Lona", 8.0 * s, 0.0, 7.5 * s, (0, 0, 3.75 * s), rgb, g, rot=(0.0, 0.0, math.pi / 4), verts=4, rough=0.9)
    box("Entrada", (0.4 * s, 3.0 * s, 4.2 * s), (-5.6 * s, 0, 2.1 * s), (60, 45, 40), g, bevel=0.0)
    cyl("Mastil", 0.25 * s, 3.0 * s, (0, 0, 8.4 * s), WOOD_DARK, g, verts=6)
    return g


def camp(root, cx, cy, rgb, rng):
    """Campamento de la entrada (zona segura): hoguera, tiendas, cajas y farolas."""
    campfire("Hoguera_Entrada", (cx, cy, 0.1))
    for k, (dx, dy) in enumerate(((-16, 14), (-16, -14), (10, 20), (10, -20))):
        tent(root, cx + dx, cy + dy, math.atan2(-dy, -dx) + math.pi, rgb if k % 2 == 0 else (235, 225, 200), 1.0)
    for k in range(3):
        crate(f"CajasCampamento{k}", (cx + 12 + k * 3, cy + 6 - k * 5, 0.1), rng.uniform(2.2, 3.0), rng.uniform(0, 3))
    barrel("BarrilCampamento1", (cx + 14, cy - 12, 0.1))
    barrel("BarrilCampamento2", (cx + 16.5, cy - 11, 0.1))
    for sy in (-1, 1):
        lamp(f"FarolaCampamento{sy}", (cx + 4, cy + sy * 28, 0.1))


def spawn_zone(root, tag, cx, cy, rgb=(255, 90, 90), n=3, r=15.0, rng=None):
    """Zona de mobs: anillo en el suelo y n Empties Spawn_Mob_<tag>_<k>."""
    rng = rng or random.Random(int(abs(cx) * 7 + abs(cy) * 13))
    torus(f"Zona_{tag}", r, 0.4, (cx, cy, 0.5), rgb, root, ns=40, nm=5, glow=1.2, rough=0.3)
    for k in range(n):
        a = k * 2 * math.pi / n + rng.uniform(0, 1)
        d = r * 0.45
        px, py = cx + math.cos(a) * d, cy + math.sin(a) * d
        cyl(f"Spawn_{tag}_{k + 1}_Disco", 3.0, 0.3, (px, py, 0.3), rgb, root, verts=16, glow=1.5, rough=0.3)
        torus(f"Spawn_{tag}_{k + 1}_Aro", 3.0, 0.3, (px, py, 0.5), rgb, root, ns=20, nm=5, glow=3.0, rough=0.3)
        empty_at(root, f"Spawn_Mob_{tag}_{k + 1}", px, py)


def ore_node2(root, name, x, y, rgb, rng, s=2.4):
    g = sgroup(root, f"{name}_Mena", (x, y, 0.1))
    for k in range(4):
        a, d = rng.uniform(0, 6.28), rng.uniform(0.8, 2.2) * s
        ico(f"Roca{k}", rng.uniform(0.9, 1.6) * s, (math.cos(a) * d, math.sin(a) * d, 0.6 * s), STONE_DARK, g,
            scale=(1.0, 1.0, 0.8), rough=0.95)
    for k in range(4):
        cone(f"Cristal{k}", rng.uniform(0.5, 0.9) * s, 0.0, rng.uniform(2.0, 3.6) * s,
             (rng.uniform(-1, 1) * s, rng.uniform(-1, 1) * s, 1.8 * s), rgb, g,
             rot=(rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 0.0), verts=6, glow=1.6, rough=0.2)
    empty_at(root, name, x, y)


def boss_arena2(root, x, y, floor, trim, glow, radius=30.0, pillars=12, ph=18.0):
    cyl("Jefe_Suelo", radius, 1.0, (x, y, 0.5), floor, root, verts=64, rough=0.9)
    torus("Jefe_Anillo", radius - 1.2, 0.9, (x, y, 1.0), glow, root, ns=64, nm=6, glow=2.5, rough=0.3)
    torus("Jefe_AnilloInt", radius * 0.55, 0.5, (x, y, 1.0), trim, root, ns=48, nm=6, rough=0.4)
    for k in range(pillars):
        a = k * 2 * math.pi / pillars
        px, py = x + math.cos(a) * (radius + 3.0), y + math.sin(a) * (radius + 3.0)
        box("Jefe_Pilar", (3.4, 3.4, ph), (px, py, ph / 2), trim, root, rot=(0.0, 0.0, a))
        ball("Jefe_Orbe", 1.8, (px, py, ph + 1.8), glow, root, glow=3.0)
    cyl("Jefe_Marca", 5.0, 0.3, (x, y, 1.1), glow, root, verts=24, glow=1.5, rough=0.3)
    empty_at(root, "Jefe_Arena", x, y)


def secret_hut(name, x, y, rgb, wall=STONE_DARK):
    """Sala secreta: caseta de piedra escondida entre rocas, puerta con runa y gema que brilla."""
    yaw = math.atan2(-y, -x)  # la puerta mira al centro de la isla
    g = group(f"Sala_{name}", (x, y, 0.0), yaw)
    box("Muro", (16, 13, 9), (0, 0, 4.5), wall, g, rough=0.95, bevel=0.0)
    box("Techo", (18, 15, 1.2), (0, 0, 9.6), IRON, g, bevel=0.0)
    box("MarcoRuna", (0.5, 6.6, 7.6), (8.0, 0, 3.8), rgb, g, glow=1.6, bevel=0.0)
    box("Entrada", (0.6, 5.0, 6.2), (8.2, 0, 3.1), DOOR, g, bevel=0.0)
    ball("Gema", 1.8, (0, 0, 11.8), rgb, g, glow=3.0)
    for sy in (-1, 1):
        cyl("Antorcha", 0.3, 3.0, (8.6, sy * 4.6, 1.5), WOOD_DARK, g, verts=6)
        ball("Llama", 0.6, (8.6, sy * 4.6, 3.3), (255, 170, 60), g, glow=4.0)
    for k, (dx, dy, r) in enumerate(((-9, -6, 5.0), (-9, 6, 4.5), (-4, -9, 4.0), (-4, 9, 4.2), (2, -10, 3.4))):
        ico(f"Roca{k}", r, (dx, dy, r * 0.4), STONE_DARK if k % 2 else CLIFF, g, scale=(1.0, 1.0, 0.8), rough=0.95)
    empty_at(None, f"Sala_Secreta_{name}", x, y, 0.3, size=1.0)


# ---------- Vegetación a escala de isla ----------
def tree_round(i, x, y, rng, sc=None, col=None, trunk=TRUNK):
    sc = sc or rng.uniform(1.4, 2.2)
    g = group(f"Arbol{i}", (x, y, 0.1), rng.uniform(0, 6.28))
    cone("Tronco", 0.95 * sc, 0.6 * sc, 4.4 * sc, (0, 0, 2.2 * sc), trunk, g, verts=8, rough=0.9)
    col = col or rng.choice(LEAVES)
    ico("Copa", 3.6 * sc, (0, 0, 6.6 * sc), col, g, scale=(1.0, 1.0, 0.9), sub=2, smooth=True, rough=0.9)
    ico("CopaLado", 2.5 * sc, (2.0 * sc, 0.8 * sc, 5.4 * sc), col, g, sub=1, rough=0.9)
    ico("CopaAlta", 2.3 * sc, (-0.6 * sc, -0.8 * sc, 9.2 * sc), col, g, sub=1, rough=0.9)
    return g


def tree_pine(i, x, y, rng, sc=None, col=None, snow=False):
    sc = sc or rng.uniform(1.4, 2.2)
    g = group(f"Pino{i}", (x, y, 0.1), rng.uniform(0, 6.28))
    cone("Tronco", 0.8 * sc, 0.6 * sc, 3.0 * sc, (0, 0, 1.5 * sc), TRUNK, g, verts=8, rough=0.9)
    col = col or rng.choice(PINES)
    for level, (radius, height) in enumerate(((4.8, 4.6), (3.9, 4.2), (3.0, 3.8), (2.0, 3.4))):
        z = (4.2 + level * 2.8) * sc
        cone(f"Piso{level}", radius * sc, 0.0, height * sc, (0, 0, z), col, g, verts=9, rough=0.9)
        if snow:
            cone(f"Nieve{level}", radius * sc * 0.78, 0.0, height * sc * 0.5, (0, 0, z + height * sc * 0.25), SNOW, g, verts=9, rough=0.9)
    return g


def sakura_big(i, x, y, rng, sc=None):
    sc = sc or rng.uniform(1.4, 2.3)
    g = group(f"Sakura{i}", (x, y, 0.1), rng.uniform(0, 6.28))
    cone("Tronco", 0.9 * sc, 0.5 * sc, 5.0 * sc, (0, 0, 2.5 * sc), (110, 75, 60), g, verts=8, rough=0.9)
    for k, (dx, dy, dz, r) in enumerate(((0, 0, 7.2, 4.0), (2.8, 1.0, 6.0, 2.9), (-2.4, -1.2, 9.2, 2.8), (-1.5, 2.6, 6.2, 2.6))):
        ico(f"Flor{k}", r * sc, (dx * sc, dy * sc, dz * sc), (255, 170, 205) if k % 2 == 0 else (255, 205, 228), g, sub=2, smooth=True, rough=0.9)
    for k in range(5):
        a = rng.uniform(0, 6.28)
        d = rng.uniform(3, 7) * sc
        cyl("Petalos", rng.uniform(0.5, 1.0) * sc, 0.05, (math.cos(a) * d, math.sin(a) * d, 0.1), (255, 190, 215), g, verts=6)
    return g


def hills2(root, rng, keep, rgb, count, rmin=14, rmax=30, extra=None, rmax_pos=205):
    for k, (x, y) in enumerate(spots(rng, count, keep, m=rmax * 0.6, claim=rmax * 0.8, rmax=rmax_pos, extra=extra)):
        ico(f"Colina{k}", rng.uniform(rmin, rmax), (x, y, 0.2), rgb, root, scale=(1.4, 1.0, 0.22), sub=2, smooth=True, rough=0.9)


# ---------- Edificios genéricos ----------
def hall(root, name, x, y, yaw, w, d, h, wall, roof, trim=WOOD_DARK, door_rgb=DOOR, pitch_deg=34.0, glow_win=1.6):
    """Edificio alargado con tejado a dos aguas. La puerta mira a -Y antes de girar."""
    g = sgroup(root, name, (x, y, 0.1), yaw)
    box("Zocalo", (w + 1.6, d + 1.6, 1.2), (0, 0, 0.6), STONE_DARK, g, rough=0.95)
    top = 1.2 + h
    box("Cuerpo", (w, d, h), (0, 0, 1.2 + h / 2), wall, g, rough=0.85)
    dh = min(6.4, h - 0.8)
    box("Marco", (4.2, 0.5, dh + 0.5), (0, -d / 2 - 0.1, 1.2 + (dh + 0.5) / 2), trim, g, bevel=0.0)
    box("Puerta", (3.4, 0.6, dh), (0, -d / 2 - 0.25, 1.2 + dh / 2), door_rgb, g, bevel=0.0)
    nwin = max(1, int(w // 9))
    for i in range(nwin):
        wx = (i - (nwin - 1) / 2) * (w / nwin)
        if abs(wx) < 3.8:
            continue
        box("Ventana", (2.6, 0.5, 2.8), (wx, -d / 2 - 0.15, 1.2 + h * 0.62), WINDOW, g, glow=glow_win, bevel=0.0)
    pitch = math.radians(pitch_deg)
    half = d / 2 + 1.4
    rise = half * math.tan(pitch)
    length = half / math.cos(pitch)
    for side, tag in ((-1, "A"), (1, "B")):
        box(f"Tejado{tag}", (w + 2.6, length, 0.7), (0, side * half / 2, top + rise / 2 + 0.2), roof, g,
            rot=(-side * pitch, 0.0, 0.0), bevel=0.0, rough=0.7)
    cyl("Cumbrera", 0.45, w + 2.8, (0, 0, top + rise + 0.45), trim, g, rot=(0.0, math.pi / 2, 0.0), verts=8)
    for sign in (-1, 1):
        prism_triangle("Hastial", sign * (w / 2 - 0.15), d / 2, top, (d / 2) * math.tan(pitch), 0.3, (0, 0, 0), wall, g)
    return g


def jhouse2(root, name, x, y, yaw, w=15.0, d=13.0, h=6.4, wall=J_WALL, roof=J_ROOF, floors=1):
    """Casa japonesa: zócalo de piedra, postes, paredes de papel y tejado de pirámide. 1 o 2 pisos."""
    g = sgroup(root, name, (x, y, 0.1), yaw)
    box("Base", (w + 2, d + 2, 1.2), (0, 0, 0.6), STONE_DARK, g, rough=0.95)
    z = 1.2
    for f in range(floors):
        ww, dd = w * (1 - 0.2 * f), d * (1 - 0.2 * f)
        box(f"Piso{f}", (ww, dd, h), (0, 0, z + h / 2), wall, g, rough=0.85)
        for cx, cy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            cyl("Poste", 0.45, h, (cx * ww / 2, cy * dd / 2, z + h / 2), WOOD_DARK, g, verts=8)
        rh = h * (0.55 if f < floors - 1 else 0.85)
        cone(f"Tejado{f}", (ww + 5.0) / math.sqrt(2), 0.0, rh, (0, 0, z + h + rh / 2 - 0.2), roof, g,
             rot=(0.0, 0.0, math.pi / 4), verts=4, rough=0.6)
        z += h * 0.78
    box("Puerta", (3.2, 0.4, 5.4), (0, -d / 2 - 0.2, 1.2 + 2.7), DOOR, g, bevel=0.0)
    for sx in (-1, 1):
        box("Papel", (2.8, 0.3, 2.8), (sx * w * 0.32, -d / 2 - 0.2, 1.2 + h * 0.6), WINDOW, g, glow=1.6, bevel=0.0)
    ball("Farolillo", 0.8, (w * 0.18, -d / 2 - 0.9, 1.2 + h * 0.8), (230, 50, 50), g, glow=4.0)
    cone("Remate", 0.5, 0.0, 1.8, (0, 0, z + h * 0.85 + h * 0.2 + 0.2), GOLD, g, verts=6, glow=0.5)
    return g


def adobe(root, name, x, y, yaw, w, d, h, dome=None, awning=None):
    """Casa de adobe de Alabasta: cubo con parapeto, puerta con arco, ventanas oscuras y cúpula opcional."""
    g = sgroup(root, name, (x, y, 0.1), yaw)
    box("Cuerpo", (w, d, h), (0, 0, h / 2), ADOBE, g, rough=0.9)
    box("Parapeto", (w + 1.2, d + 1.2, 1.0), (0, 0, h + 0.5), (245, 220, 170), g, bevel=0.0)
    box("Puerta", (3.4, 0.5, 5.6), (0, -d / 2 - 0.1, 2.8), (70, 45, 30), g, bevel=0.0)
    ball("PuertaArco", 1.7, (0, -d / 2 - 0.1, 5.6), (70, 45, 30), g, scale=(1.0, 0.15, 1.0))
    for sx in (-1, 1):
        box("Ventana", (1.6, 0.4, 2.2), (sx * w * 0.32, -d / 2 - 0.1, h * 0.66), (60, 40, 30), g, bevel=0.0)
    if awning is not None:
        box("Toldo", (w * 0.62, 3.0, 0.3), (0, -d / 2 - 1.5, 6.6), awning, g, rot=(math.radians(-14), 0.0, 0.0), bevel=0.0)
    if dome is not None:
        ball("Cupula", min(w, d) * 0.4, (0, 0, h + 1.0), dome, g, scale=(1.0, 1.0, 0.9), rough=0.4)
        cone("CupulaPunta", 0.4, 0.0, 2.2, (0, 0, h + 1.0 + min(w, d) * 0.4 * 0.9 + 0.8), GOLD, g, verts=6, glow=0.5)
    return g


def stone_lantern(root, x, y, s=2.0):
    g = sgroup(root, "FaroPiedra", (x, y, 0.1))
    cyl("Pie", 0.7 * s, 3.0 * s, (0, 0, 1.5 * s), STONE, g, verts=8, rough=0.95)
    box("Caja", (1.4 * s, 1.4 * s, 1.2 * s), (0, 0, 3.4 * s), STONE_DARK, g, rough=0.95)
    ball("Luz", 0.55 * s, (0, 0, 3.4 * s), (255, 120, 70), g, glow=4.0)
    cone("Techo", 1.3 * s, 0.0, 0.9 * s, (0, 0, 4.4 * s), SLATE, g, verts=4, rot=(0.0, 0.0, math.pi / 4))
    return g


def arch_bridge(root, x, y, length, width, rgb, yaw=0.0, rise=3.4, segs=10):
    """Puente de arco con barandillas. Se cruza a lo largo de X local."""
    g = sgroup(root, "PuenteArco", (x, y, 0.1), yaw)
    seg_len = length / segs

    def hh(t):
        return 0.5 + rise * math.sin(math.pi * t)

    for i in range(segs):
        z0, z1 = hh(i / segs), hh((i + 1) / segs)
        xm, zm = -length / 2 + (i + 0.5) * seg_len, (z0 + z1) / 2
        ang = math.atan2(z1 - z0, seg_len)
        box("Tablon", (seg_len * 1.12, width, 0.7), (xm, 0, zm), rgb, g, rot=(0.0, -ang, 0.0), bevel=0.0)
        for sy in (-1, 1):
            yy = sy * (width / 2 - 0.3)
            box("Baranda", (seg_len * 1.1, 0.4, 0.45), (xm, yy, zm + 2.6), rgb, g, rot=(0.0, -ang, 0.0), bevel=0.0)
            cyl("PosteBaranda", 0.28, 2.8, (xm, yy, zm + 1.3), rgb, g, verts=6)
    return g


def deck_bridge(root, x0, x1, y, width, deck, rail, gate_rgb=None):
    """Puente recto de tablones con barandillas y puerta en cada extremo."""
    length = x1 - x0
    for i in range(int(length / 2.2)):
        box("Tabla", (2.0, width, 0.7), (x0 + 1.1 + i * 2.2, y, 0.5), deck if i % 2 else rail, root, bevel=0.0)
    for sy in (-1, 1):
        box("Baranda", (length, 0.6, 0.6), ((x0 + x1) / 2, y + sy * (width / 2 - 0.4), 3.4), rail, root, bevel=0.0)
        for j in range(int(length / 6) + 1):
            box("Poste", (0.8, 0.8, 3.6), (x0 + j * 6, y + sy * (width / 2 - 0.4), 1.9), rail, root, bevel=0.0)
    if gate_rgb is not None:
        for gx in (x0 + 1.0, x1 - 1.0):
            for sy in (-1, 1):
                cyl("PilarPuerta", 0.7, 12.0, (gx, y + sy * (width / 2), 6.0), gate_rgb, root, verts=10)
            box("VigaPuerta", (1.4, width + 3.0, 1.0), (gx, y, 12.0), INK, root, bevel=0.0)


def cannon2(root, x, y, yaw, s=2.2):
    g = sgroup(root, "Canon", (x, y, 0.15), yaw)
    box("Afuste", (3.0, 1.8, 0.9), (0, 0, 0.9), WOOD_DARK, g, bevel=0.0)
    cyl("Tubo", 0.8, 4.2, (0.6, 0, 1.7), IRON, g, rot=(0.0, math.pi / 2 - 0.15, 0.0), verts=12, rough=0.4)
    for sy in (-1, 1):
        cyl("Rueda", 0.9, 0.3, (0, sy * 1.0, 0.9), WOOD_DARK, g, rot=(math.pi / 2, 0.0, 0.0), verts=10)
    return grow(g, s)


def ship2(root, x, y, yaw, s=2.4):
    g = sgroup(root, "Barco", (x, y, 0.15), yaw)
    for k in (-4, 0, 4):
        box("Cuna", (1.0, 5.0, 1.2), (k, 0, 0.6), WOOD_DARK, g, bevel=0.0)
    box("Casco", (16, 5.6, 3.2), (0, 0, 2.8), (140, 95, 55), g, rough=0.9)
    cone("Proa", 2.8, 0.0, 4.0, (10.0, 0, 2.8), (140, 95, 55), g, rot=(0.0, math.pi / 2, 0.0), verts=4)
    box("Cubierta", (15, 5.0, 0.4), (0, 0, 4.5), PLANK, g, bevel=0.0)
    for mx in (-3, 3):
        cyl("Mastil", 0.35, 13, (mx, 0, 11), WOOD_DARK, g, verts=8)
        box("Vela", (0.3, 4.6, 6.0), (mx + 0.3, 0, 12), (250, 248, 240), g, bevel=0.0)
        box("VelaRaya", (0.32, 4.6, 1.0), (mx + 0.3, 0, 14.2), NAVY, g, bevel=0.0)
    box("Bandera", (0.2, 2.0, 1.2), (-3, 0, 17.6), NAVY, g, glow=0.4, bevel=0.0)
    return grow(g, s)


def lighthouse(root, x, y, rgb=NAVY):
    g = sgroup(root, "Faro", (x, y, 0.1))
    cone("Torre", 9.0, 6.0, 46.0, (0, 0, 23.0), (244, 247, 250), g, verts=16, rough=0.8)
    for z in (10.0, 24.0, 38.0):
        cone("Franja", 8.0 - z * 0.065, 7.7 - z * 0.065, 4.0, (0, 0, z), rgb, g, verts=16, rough=0.8)
    cyl("Linterna", 6.4, 5.0, (0, 0, 48.5), (180, 235, 255), g, verts=16, glow=2.5, rough=0.2)
    cone("Techo", 7.6, 0.0, 6.0, (0, 0, 54.0), rgb, g, verts=16, rough=0.6)
    ball("Luz", 2.2, (0, 0, 48.5), LAMP_GLOW, g, glow=6.0)
    return g


def sphinx(root, x, y, yaw, s=1.0):
    g = sgroup(root, "Esfinge", (x, y, 0.1), yaw)
    col = (235, 205, 150)
    box("Cuerpo", (14, 6, 4), (0, 0, 2.0), col, g, rough=0.9)
    for sy in (-1, 1):
        box("Pata", (7, 1.8, 2), (9.0, sy * 1.8, 1.0), col, g, bevel=0.0, rough=0.9)
    box("Pecho", (4, 5.2, 6.4), (6.2, 0, 4.4), col, g, rough=0.9)
    ball("Cabeza", 2.6, (6.4, 0, 8.6), col, g, rough=0.9)
    box("Tocado", (3.2, 6.0, 3.6), (6.0, 0, 8.4), BLUE_A, g, rough=0.7)
    return grow(g, s)


def kanabo(root, x, y, s=1.0, tilt=0.18):
    """Garrote gigante de oni con pinchos."""
    g = sgroup(root, "Kanabo", (x, y, 0.1))
    cone("Mango", 1.6 * s, 3.4 * s, 30.0 * s, (0, 0, 15.0 * s), (70, 60, 80), g, rot=(tilt, 0.0, 0.0), verts=10, rough=0.6)
    for k in range(10):
        a = k * 2 * math.pi / 10
        cone("Pincho", 0.9 * s, 0.0, 3.0 * s, (math.cos(a) * 3.4 * s, math.sin(a) * 3.4 * s, (22 + (k % 3) * 3) * s), IRON, g,
             rot=(math.sin(a) * 1.3, -math.cos(a) * 1.3, 0.0), verts=5, rough=0.4)
    return g


def scatter_into(rng, keep, n, fn, m=4.0, claim=3.0, extra=None, rmax=214.0):
    for i, (x, y) in enumerate(spots(rng, n, keep, m=m, claim=claim, rmax=rmax, extra=extra)):
        fn(i, x, y)


# ======================================================================
# ISLA CENTRAL - campos de entrenamiento y tutorial
# Norte/sur: muñecos inmortales + medidor de daño. Este/oeste: mobs tutorial.
# ======================================================================
HAY = (235, 200, 90)
STRAW = (225, 190, 100)


def training_dummy(root, name, x, y, yaw):
    """Muñeco visual de práctica; la invulnerabilidad real se configura en Roblox."""
    g = sgroup(root, name, (x, y, 0.45), yaw)
    cyl("Base", 2.8, 0.6, (0, 0, 0.3), STONE_DARK, g, verts=16, rough=0.95)
    torus("AroInmortal", 2.5, 0.2, (0, 0, 0.7), GOLD, g, ns=24, nm=5, glow=2.5, rough=0.3)
    cyl("Poste", 0.7, 5.6, (0, 0, 3.4), WOOD_DARK, g, verts=8, rough=0.9)
    cyl("Cuerpo", 1.7, 4.2, (0, 0, 4.6), STRAW, g, verts=12, rough=0.95)
    box("Brazos", (0.8, 6.6, 0.8), (0, 0, 5.7), WOOD_DARK, g, bevel=0.0)
    ball("Cabeza", 1.3, (0, 0, 7.5), (215, 180, 120), g, rough=0.95)
    cyl("Diana", 1.25, 0.15, (1.72, 0, 5.0), RED_PAD, g,
        rot=(0.0, math.pi / 2, 0.0), verts=16, glow=0.6)
    torus("DianaAro", 1.25, 0.1, (1.8, 0, 5.0), (255, 255, 255), g,
          rot=(0.0, math.pi / 2, 0.0), ns=16, nm=4)
    empty_at(None, f"Dummy_Inmortal_{name}", x, y, 0.5, size=1.0)
    return g


def dps_board(root, name, x, y, yaw):
    """Marcador de daño con barras luminosas."""
    g = sgroup(root, name, (x, y, 0.45), yaw)
    for px in (-6.0, 6.0):
        box("Poste", (1.2, 1.2, 12.0), (px, 0, 6.0), IRON, g, rough=0.5)
    box("Marco", (15.0, 1.0, 9.0), (0, 0, 11.5), BLUE_DARK, g)
    box("Pantalla", (13.2, 0.3, 7.2), (0, 0.6, 11.5), (30, 60, 130), g, glow=0.8, rough=0.2)
    box("Cabecera", (15.4, 1.2, 1.4), (0, 0, 16.6), GOLD, g, glow=0.6)
    for row in range(4):
        wdt = 10.0 - row * 1.9
        box(f"Barra{row}", (wdt, 0.25, 0.9),
            (-(10.0 - wdt) / 2, 0.8, 13.4 - row * 1.8),
            RAINBOW[(row * 2) % len(RAINBOW)], g, glow=2.2, rough=0.2)
    ball("Espada", 0.9, (0, 0.8, 8.4), (230, 240, 255), g, glow=2.0)
    empty_at(None, f"Tablero_Dano_{name}", x, y, 0.5, size=1.0)


def dummy_field(root, tag, cx, cy, rng):
    a_out = math.atan2(cy, cx)
    for k in range(5):
        a = a_out + (k - 2) * 0.55
        px, py = cx + math.cos(a) * 15.0, cy + math.sin(a) * 15.0
        training_dummy(root, f"{tag}_{k + 1}", px, py,
                       math.atan2(cy - py, cx - px))
    bx, by = cx + math.cos(a_out) * 25.0, cy + math.sin(a_out) * 25.0
    dps_board(root, tag, bx, by, math.atan2(cy - by, cx - bx) - math.pi / 2)
    for sign in (-1, 1):
        a = a_out + math.pi + sign * 0.42
        ex, ey = cx + math.cos(a) * 22.0, cy + math.sin(a) * 22.0
        cyl("Paca", 1.6, 2.4, (ex, ey, 1.6), HAY, root,
            rot=(math.pi / 2, 0.0, a), verts=12, rough=0.95)
        banner(root, cx + math.cos(a) * 26.5, cy + math.sin(a) * 26.5,
               (230, 70, 70), h=13.0, yaw=a + math.pi / 2)
    for k in range(4):
        a = a_out + math.pi / 2 + k * 0.3 + rng.uniform(-0.1, 0.1)
        wx, wy = cx + math.cos(a) * 24.0, cy + math.sin(a) * 24.0
        box("Rastrel", (3.4, 0.6, 2.4), (wx, wy, 1.7), WOOD_DARK,
            root, rot=(0.0, 0.0, a), bevel=0.0)
        for j in (-1, 0, 1):
            cyl("EspadaMadera", 0.18, 3.0,
                (wx + j * 0.9 * -math.sin(a), wy + j * 0.9 * math.cos(a), 1.9),
                PLANK, root, verts=6)


def tutorial_field(root, tag, cx, cy, rng):
    a_in = math.atan2(-cy, -cx)
    pts = []
    for k in range(25):
        a = a_in + 0.55 + (2 * math.pi - 1.1) * k / 24.0
        pts.append((cx + math.cos(a) * 24.0, cy + math.sin(a) * 24.0))
    fence_line(root, pts, gap=4.5)
    for sign in (-1, 1):
        a = a_in + sign * 0.5
        px, py = cx + math.cos(a) * 24.0, cy + math.sin(a) * 24.0
        cyl("PilarCorral", 0.7, 8.0, (px, py, 4.0), WOOD_DARK, root, verts=8)
        ball("FarolCorral", 0.9, (px, py, 8.6), LAMP_GLOW, root, glow=4.0)
    for k in range(5):
        a = a_in + math.pi + (k - 2) * 0.7
        px, py = cx + math.cos(a) * 12.0, cy + math.sin(a) * 12.0
        cyl(f"Spawn_Tutorial_{tag}_{k + 1}_Disco", 3.0, 0.3,
            (px, py, 0.55), GREEN_PAD, root, verts=16, glow=1.5, rough=0.3)
        torus(f"Spawn_Tutorial_{tag}_{k + 1}_Aro", 3.0, 0.3,
              (px, py, 0.75), GREEN_PAD, root, ns=20, nm=5, glow=3.0, rough=0.3)
        empty_at(None, f"Spawn_Mob_Tutorial_{tag}_{k + 1}", px, py, 0.6)
    sx, sy = cx + math.cos(a_in + 0.9) * 27.0, cy + math.sin(a_in + 0.9) * 27.0
    cyl("PosteCartel", 0.4, 5.0, (sx, sy, 2.5), WOOD_DARK, root, verts=6)
    box("CartelTutorial", (5.2, 0.5, 2.6), (sx, sy, 5.6), GREEN_PAD, root,
        rot=(0.0, 0.0, a_in + 0.9 + math.pi / 2), glow=1.2)
    for k in range(3):
        a = a_in + math.pi + (k - 1) * 1.1
        cyl("Paca", 1.6, 2.4,
            (cx + math.cos(a) * 20.5, cy + math.sin(a) * 20.5, 1.6),
            HAY, root, rot=(math.pi / 2, 0.0, a), verts=12, rough=0.95)
        ico("Piedra", 1.6,
            (cx + math.cos(a + 0.5) * 18.0, cy + math.sin(a + 0.5) * 18.0, 0.6),
            STONE_DARK, root, scale=(1.0, 1.0, 0.6), rough=0.95)


def training_fields():
    """Los antiguos cuatro destinos cardinales se convierten en dos campos de prueba y dos tutoriales."""
    root = group("CamposEntrenamiento", (0, 0, 0))
    rng = random.Random(SEED + 41)
    for tag, (dx, dy) in DIRS.items():
        cx, cy = dx * PATCH_DIST, dy * PATCH_DIST
        if tag in ("norte", "sur"):
            dummy_field(root, tag, cx, cy, rng)
        else:
            tutorial_field(root, tag, cx, cy, rng)
    return root


# ======================================================================
# WANO  -  Capital Flor (oeste) + Onigashima (este)
# ======================================================================
def torii2(root, x, y, s=1.0, rgb=J_RED, yaw=0.0):
    g = sgroup(root, "Torii", (x, y, 0.1), yaw)
    for sy in (-1, 1):
        cyl("Pilar", 0.6 * s, 9 * s, (0, sy * 3.4 * s, 4.5 * s), rgb, g, verts=10)
    box("Kasagi", (1.2 * s, 9.8 * s, 0.9 * s), (0, 0, 9.0 * s), INK, g, bevel=0.0)
    box("Nuki", (1.0 * s, 8.0 * s, 0.6 * s), (0, 0, 7.2 * s), rgb, g, bevel=0.0)
    return g


def bamboo2(root, x, y, rng):
    h = rng.uniform(18, 30)
    cyl("Bambu", 0.45, h, (x, y, h / 2), (110, 190, 80), root, verts=6)
    for k in range(int(h // 5)):
        cyl("Nudo", 0.6, 0.3, (x, y, 3.0 + k * 5), (80, 150, 60), root, verts=6)
    cone("Hoja", 1.8, 0.0, 4.4, (x, y, h + 0.8), (140, 210, 90), root, rot=(0.3, 0.0, rng.uniform(0, 6)), verts=4)

def dead_tree(i, x, y, rng, sc=None, col=(60, 48, 56)):
    sc = sc or rng.uniform(1.2, 2.0)
    g = group(f"ArbolMuerto{i}", (x, y, 0.1), rng.uniform(0, 6.28))
    cone("Tronco", 0.9 * sc, 0.35 * sc, 9 * sc, (0, 0, 4.5 * sc), col, g, verts=6, rough=0.95)
    for k in range(3):
        a = k * 2.1
        cone("Rama", 0.35 * sc, 0.1 * sc, 5 * sc, (math.cos(a) * 1.6 * sc, math.sin(a) * 1.6 * sc, 8 * sc), col, g,
             rot=(-math.sin(a) * 0.9, math.cos(a) * 0.9, 0.0), verts=5, rough=0.95)
    return g


def yagura(root, x, y):
    """Torre del tambor de la plaza (madera roja, tambor dorado y tejado de pizarra)."""
    g = sgroup(root, "TorreTambor", (x, y, 0.1))
    box("Base", (22, 22, 3.0), (0, 0, 1.5), STONE, g, rough=0.95)
    box("BaseAlta", (18, 18, 3.0), (0, 0, 4.5), STONE_DARK, g, rough=0.95)
    for cx, cy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        cyl("Poste", 0.9, 14.0, (cx * 7.5, cy * 7.5, 13.5), J_RED, g, verts=10)
    box("Suelo", (17, 17, 0.8), (0, 0, 9.0), WOOD_DARK, g)
    for sy in (-1, 1):
        box("Barandilla", (17, 0.5, 1.4), (0, sy * 8.4, 10.0), J_RED, g, bevel=0.0)
        box("BarandillaX", (0.5, 17, 1.4), (sy * 8.4, 0, 10.0), J_RED, g, bevel=0.0)
    cyl("Tambor", 3.6, 3.2, (0, 0, 13.0), J_RED, g, rot=(math.pi / 2, 0.0, 0.0), verts=20)
    torus("TamborAro", 3.6, 0.35, (0, 1.65, 13.0), GOLD, g, rot=(math.pi / 2, 0.0, 0.0), glow=0.6)
    torus("TamborAro2", 3.6, 0.35, (0, -1.65, 13.0), GOLD, g, rot=(math.pi / 2, 0.0, 0.0), glow=0.6)
    cone("Tejado", 17.0, 0.0, 8.0, (0, 0, 24.0), SLATE, g, rot=(0.0, 0.0, math.pi / 4), verts=4, rough=0.6)
    cone("Remate", 0.8, 0.0, 3.0, (0, 0, 29.5), GOLD, g, verts=6, glow=0.6)
    return g


def shogun_castle(root, x, y, yaw):
    """Castillo del Shogun: podio de piedra, 5 pisos con tejados curvos y delfines dorados."""
    g = sgroup(root, "CastilloShogun", (x, y, 0.1), yaw)  # la entrada mira a -Y local
    box("Podio0", (74, 74, 5.0), (0, 0, 2.5), (150, 150, 160), g, rough=0.95)
    box("Podio1", (60, 60, 5.0), (0, 0, 7.5), (172, 172, 182), g, rough=0.95)
    for k in range(5):
        box(f"Escalon{k}", (14 - k * 0.6, 3.0, 1.0), (0, -38.0 - (4 - k) * 3.0 + 6, 0.5 + k * 1.0), STONE, g, bevel=0.0)
    for sx in (-1, 1):
        box("MuroPodio", (60, 3.0, 5.0), (0, sx * 28.0, 12.5), J_WALL, g, bevel=0.0)
        box("MuroPodioX", (3.0, 60, 5.0), (sx * 28.0, 0, 12.5), J_WALL, g, bevel=0.0)
        box("TejaMuro", (62, 4.0, 1.0), (0, sx * 28.0, 15.5), SLATE, g, bevel=0.0)
        box("TejaMuroX", (4.0, 62, 1.0), (sx * 28.0, 0, 15.5), SLATE, g, bevel=0.0)
    z = 10.0
    for k, w in enumerate((36, 30, 24, 18, 12)):
        box(f"Piso{k}", (w, w, 8.0), (0, 0, z + 4.0), J_WALL, g, rough=0.85)
        box(f"Franja{k}", (w + 0.4, w + 0.4, 1.0), (0, 0, z + 1.0), J_RED, g, bevel=0.0)
        for sx in (-1, 1):
            box("Ventana", (3.0, 0.4, 3.0), (sx * w * 0.25, -w / 2 - 0.2, z + 4.6), WINDOW, g, glow=1.6, bevel=0.0)
        cone(f"Tejado{k}", (w + 11.0) / math.sqrt(2), 0.0, 6.0, (0, 0, z + 8.0 + 2.2), SLATE, g, rot=(0.0, 0.0, math.pi / 4), verts=4, rough=0.6)
        z += 8.0 + 1.6
    cone("Remate", 1.2, 0.0, 5.0, (0, 0, z + 3.0), GOLD, g, verts=6, glow=0.8)
    for sy in (-1, 1):
        ball("Shachi", 1.6, (0, sy * 3.0, z - 1.2), GOLD, g, scale=(0.7, 0.7, 1.5), glow=0.6, rough=0.3)
    box("Puerta", (7.0, 0.6, 7.0), (0, -30.5, 14.0), DOOR, g, bevel=0.0)
    return g


# ======================================================================
# MARINEFORD - Cuartel general de la Marina (edición a tamaño real)
# ======================================================================
def justice_statue(root, x, y, s=1.0):
    g = sgroup(root, "EstatuaJusticia", (x, y, 0.3))
    cyl("Base", 5.5, 1.6, (0, 0, 0.8), (205, 210, 222), g, verts=24, rough=0.9)
    box("Pedestal", (5, 5, 5), (0, 0, 4.1), MARBLE, g, rough=0.8)
    box("Cuerpo", (3.4, 2.4, 9), (0, 0, 11.1), (244, 247, 250), g, rough=0.8)
    ball("Cabeza", 1.7, (0, 0, 17.0), MARBLE, g, rough=0.8)
    box("Brazos", (0.9, 9.0, 0.9), (0, 0, 14.6), MARBLE, g, bevel=0.0)
    for sy in (-1, 1):
        cyl("Plato", 1.7, 0.2, (0, sy * 4.2, 13.4), GOLD, g, verts=12, glow=0.5, rough=0.3)
    box("Balanza", (0.5, 0.5, 3.4), (0, 0, 16.2), GOLD, g, glow=0.4, bevel=0.0)
    return grow(g, s)


def scaffold(root, x, y):
    """Cadalso: gradas de mármol, plataforma de madera y vigas cruzadas."""
    g = sgroup(root, "Cadalso", (x, y, 0.1))
    for k, w in enumerate((34, 28, 22)):
        box(f"Grada{k}", (w, w, 3.0), (0, 0, 1.5 + k * 3.0), (215, 218, 228), g, rough=0.85)
    box("Plataforma", (14, 14, 1.0), (0, 0, 9.5), WOOD_DARK, g)
    for rot in (math.radians(35), -math.radians(35)):
        box("CruzViga", (1.2, 1.2, 20), (0, 0, 19.5), (60, 60, 75), g, rot=(rot, 0.0, 0.0), bevel=0.0)
    for sy in (-1, 1):
        box("Poste", (1.4, 1.4, 22), (0, sy * 6.0, 21.0), WOOD_DARK, g)
    box("Viga", (1.4, 14, 1.4), (0, 0, 31.5), WOOD_DARK, g)
    return g


def marine_hq(root):
    """Muralla con puerta, torre central con cúpula azul, alas y torres de esquina."""
    for sy in (-1, 1):
        box("Muralla", (14, 98, 28), (150, sy * 61, 14), MARBLE, root, rough=0.8)
        for y in range(16, 110, 6):
            box("Almena", (2.4, 2.8, 2.8), (150, sy * y, 29.4), MARBLE, root, bevel=0.0)
        cyl("TorreEsquina", 10, 40, (150, sy * 118, 20), MARBLE, root, verts=20, rough=0.8)
        cone("TorreEsquinaTecho", 12.5, 0.0, 14, (150, sy * 118, 47), NAVY, root, verts=20, rough=0.6)
        cyl("EmblemaMuro", 6.0, 0.8, (142.8, sy * 61, 18), NAVY, root, rot=(0.0, math.pi / 2, 0.0), verts=24, glow=0.2)
        star("EmblemaEstrella", 4.2, 0.4, (142.2, sy * 61, 18), (250, 250, 250), root, rot=(0.0, math.pi / 2, 0.0))
        banner(root, 140, sy * 30, NAVY, h=22.0, w=6.0)
    for sy in (-1, 1):
        cyl("PilarPuerta", 4.5, 34, (150, sy * 15, 17), (214, 219, 230), root, verts=16, rough=0.8)
        ball("PilarOrbe", 3.0, (150, sy * 15, 35.5), NAVY, root, glow=0.6)
    box("DintelPuerta", (16, 36, 6), (150, 0, 31), MARBLE, root, bevel=0.0)
    box("Puerta", (2.0, 24, 26), (150, 0, 13), (50, 60, 90), root, bevel=0.0, glow=0.3)
    cyl("TorreCentral", 24, 62, (200, 0, 31), MARBLE, root, verts=32, rough=0.8)
    ball("Domo", 27, (200, 0, 62), NAVY, root, scale=(1.0, 1.0, 0.8), rough=0.5)
    cone("Aguja", 1.4, 0.0, 12, (200, 0, 90), GOLD, root, verts=8, glow=0.8)
    cyl("EmblemaTorre", 9.0, 1.0, (175.6, 0, 46), NAVY, root, rot=(0.0, math.pi / 2, 0.0), verts=32, glow=0.2)
    star("EstrellaTorre", 6.4, 0.5, (175.0, 0, 46), (250, 250, 250), root, rot=(0.0, math.pi / 2, 0.0))
    for sy in (-1, 1):
        box("Ala", (44, 60, 34), (195, sy * 58, 17), MARBLE, root, rough=0.8)
        box("AlaTecho", (46, 62, 2.0), (195, sy * 58, 35), NAVY, root, bevel=0.0)
        box("AlaVentanas", (0.6, 50, 3.0), (172.8, sy * 58, 22), WINDOW, root, glow=1.5, bevel=0.0)
        box("AlaVentanas2", (0.6, 50, 3.0), (172.8, sy * 58, 10), WINDOW, root, glow=1.5, bevel=0.0)


# ======================================================================
# ALABASTA  -  Alubarna (ciudad amurallada con palacio), oasis, pirámides y desierto
# ======================================================================
SAND_S = (235, 205, 150)
GOLDC = (255, 200, 60)


def palm2(root, x, y, rng):
    h, lean = rng.uniform(16, 24), rng.uniform(-0.25, 0.25)
    cyl("Tronco", 0.9, h, (x + math.sin(lean) * h / 2, y, math.cos(lean) * h / 2), (150, 105, 65), root, rot=(0.0, lean, 0.0), verts=8, rough=0.9)
    tx, tz = x + math.sin(lean) * h, math.cos(lean) * h
    for k in range(7):
        a = k * 2 * math.pi / 7
        ico("Fronda", 2.0, (tx + math.cos(a) * 3.6, y + math.sin(a) * 3.6, tz - 0.4), (60, 170, 80), root, rot=(0.0, 0.45, a), scale=(2.6, 0.55, 0.15), rough=0.9)
    ball("Coco", 0.9, (tx, y, tz - 1.2), (110, 75, 40), root)


def cactus2(i, x, y, rng):
    g = group(f"Cactus{i}", (x, y, 0.1), rng.uniform(0, 6.28))
    h = rng.uniform(7, 13)
    cyl("Cactus", 1.0, h, (0, 0, h / 2), (70, 160, 80), g, verts=8)
    for sy in (-1, 1):
        cyl("Brazo", 0.7, 3.2, (0, sy * 2.1, h * 0.55), (70, 160, 80), g, rot=(math.pi / 2, 0.0, 0.0), verts=8)
        cyl("BrazoSube", 0.7, 3.0, (0, sy * 3.6, h * 0.55 + 1.5), (70, 160, 80), g, verts=8)
    return g


def dune(i, x, y, rng):
    ico(f"Duna{i}", rng.uniform(14, 28), (x, y, 0.2), (240, 205, 130), None, rot=(0.0, 0.0, rng.uniform(0, 3.14)),
        scale=(1.8, 1.1, 0.2), sub=2, smooth=True, rough=0.95)


def camel2(root, x, y, yaw, s=1.6):
    g = sgroup(root, "Camello", (x, y, 0.1), yaw)
    col = (205, 160, 100)
    box("Cuerpo", (4.2, 1.8, 1.8), (0, 0, 2.8), col, g)
    ball("Joroba", 1.0, (0.2, 0, 4.2), col, g, scale=(1.0, 0.9, 1.1))
    ball("Joroba2", 0.9, (-1.3, 0, 4.0), col, g)
    box("Cuello", (0.8, 0.8, 2.6), (2.4, 0, 4.0), col, g, rot=(0.0, 0.4, 0.0), bevel=0.0)
    ball("Cabeza", 0.8, (3.1, 0, 5.2), col, g, scale=(1.4, 1.0, 1.0))
    for sx in (-1.4, 1.4):
        for sy in (-0.6, 0.6):
            box("Pata", (0.5, 0.5, 2.0), (sx, sy, 1.0), (180, 135, 85), g, bevel=0.0)
    return grow(g, s)


def onion2(root, x, y, h, r, dome, gold):
    cyl("Torre", r, h, (x, y, h / 2), SAND_S, root, verts=20, rough=0.85)
    cyl("TorreAnillo", r + 0.6, 1.0, (x, y, h), gold, root, verts=20, glow=0.3, rough=0.3)
    ball("Cupula", r * 1.25, (x, y, h + r * 1.0), dome, root, scale=(1.0, 1.0, 1.3), rough=0.4)
    cone("Aguja", 0.6, 0.0, 5.0, (x, y, h + r * 2.6), gold, root, verts=6, glow=0.5)


def pyramid(root, x, y, r, yaw=0.0):
    cone("Piramide", r, 0.0, r, (x, y, r / 2), (225, 185, 115), root, rot=(0.0, 0.0, math.pi / 4 + yaw), verts=4, rough=0.9)
    cone("PiramideCima", r * 0.12, 0.0, r * 0.14, (x, y, r * 0.93), GOLDC, root, rot=(0.0, 0.0, math.pi / 4 + yaw), verts=4, glow=0.6, rough=0.3)
    ex, ey = x - math.cos(yaw) * r * 0.66, y - math.sin(yaw) * r * 0.66
    box("PiramideEntrada", (1.6, 6.0, 7.0), (ex, ey, 3.6), (60, 40, 30), root, rot=(0.0, 0.0, yaw), bevel=0.0)


# ======================================================================
# PUNK HAZARD - Isla partida entre hielo, magma y laboratorio abandonado
# ======================================================================


# ======================================================================
# MONTAJE v8 - islas de misión construidas directamente a radio 240.
# La entrada de cada isla está en -X local y el puente llega por ese lado.
# Las salas secretas y la lógica de misiones quedan preparadas para una fase posterior.
# ======================================================================


def place_island(coll, c, yaw, k=1.0):
    """Gira y traslada una isla ya modelada a tamaño real; k se mantiene por compatibilidad."""
    bpy.context.view_layer.update()
    T = Matrix.Translation((c[0], c[1], 0.0)) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Diagonal((k, k, k, 1.0))
    objs = list(coll.all_objects)
    worlds = [(obj, obj.matrix_world.copy()) for obj in objs]
    for obj in objs:
        obj.parent = None
    for obj, world in worlds:
        obj.matrix_world = T @ world


# ======================================================================
# V9 - RECONSTRUCCION DE LAS CUATRO ISLAS DE MISION
# La isla central, sus caminos y sus zonas de entrenamiento permanecen intactos.
# Los cuatro destinos crecen a radio 300 y reciben una composicion propia,
# con hitos reconocibles, barrios, rutas y espacios de juego bien separados.
# ======================================================================


# Paleta complementaria
V9_STEEL = (92, 105, 125)
V9_STEEL_DARK = (48, 58, 76)
V9_WHITE = (238, 242, 246)
V9_CREAM = (246, 232, 198)
V9_BRASS = (204, 160, 74)
V9_RED = (170, 45, 54)
V9_BLUE = (55, 105, 175)
V9_BLUE_LIGHT = (120, 185, 225)
V9_SANDSTONE = (194, 151, 99)
V9_SAND_LIGHT = (238, 207, 145)
V9_TURQUOISE = (65, 175, 190)
V9_DARK_WATER = (45, 120, 165)
V9_CHARCOAL = (42, 42, 52)
V9_ICE = (178, 222, 247)
V9_ICE_DARK = (95, 155, 198)
V9_MAGMA = (255, 88, 24)
V9_MAGMA_LIGHT = (255, 174, 64)
V9_WANO_WOOD = (105, 62, 54)
V9_WANO_RED = (183, 45, 55)
V9_WANO_ROOF = (48, 57, 78)


def v9_arc_points(cx, cy, radius, a0, a1, count=32):
    return [(cx + math.cos(a0 + (a1 - a0) * i / count) * radius,
             cy + math.sin(a0 + (a1 - a0) * i / count) * radius)
            for i in range(count + 1)]


def v9_wall_path(root, name, pts, height=18.0, thickness=5.0, rgb=V9_STEEL,
                 trim=V9_WHITE, crenels=True, crenel_step=8.0):
    """Muralla decorativa segmentada; sin mecanismos ni piezas funcionales."""
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        if length < 0.5:
            continue
        yaw = math.atan2(dy, dx)
        mx, my = (a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5
        box(f"{name}_Tramo{i:02d}", (length + 1.0, thickness, height),
            (mx, my, height * 0.5), rgb, root, rot=(0.0, 0.0, yaw), bevel=0.0, rough=0.88)
        box(f"{name}_Coronacion{i:02d}", (length + 1.2, thickness + 1.2, 1.4),
            (mx, my, height + 0.4), trim, root, rot=(0.0, 0.0, yaw), bevel=0.0, rough=0.82)
        if crenels:
            n = max(1, int(length / crenel_step))
            for j in range(1, n):
                t = j / n
                px, py = a[0] + dx * t, a[1] + dy * t
                box(f"{name}_Almena{i:02d}_{j:02d}", (2.8, thickness + 1.0, 3.2),
                    (px, py, height + 2.2), trim, root, bevel=0.0, rough=0.82)


def v9_round_tower(root, name, x, y, radius=9.0, height=28.0,
                   wall=V9_WHITE, roof=V9_BLUE, band=V9_BRASS):
    cyl(f"{name}_Base", radius + 1.8, 2.4, (x, y, 1.2), V9_STEEL_DARK, root, verts=20, rough=0.85)
    cyl(f"{name}_Fuste", radius, height, (x, y, height * 0.5 + 2.0), wall, root, verts=20, rough=0.78)
    for z in (height * 0.35, height * 0.72):
        torus(f"{name}_Banda", radius + 0.25, 0.55, (x, y, z + 2.0), band, root, ns=24, nm=5, rough=0.5)
    cyl(f"{name}_Mirador", radius + 1.8, 2.2, (x, y, height + 3.1), wall, root, verts=20, rough=0.78)
    cone(f"{name}_Techo", radius + 2.6, 0.7, 9.0, (x, y, height + 8.5), roof, root, verts=12, rough=0.55)
    ball(f"{name}_Remate", 1.5, (x, y, height + 13.2), band, root, glow=0.5, rough=0.35)


def v9_pagoda(root, name, x, y, base=58.0, floors=5,
               wall=V9_WHITE, roof=V9_BLUE, trim=V9_RED, gold=V9_BRASS):
    """Torre-palacio escalonada de tejados superpuestos y aleros visibles."""
    box(f"{name}_Plataforma0", (base + 20, base + 20, 5.0), (x, y, 2.5), V9_STEEL_DARK, root, bevel=0.0, rough=0.9)
    box(f"{name}_Plataforma1", (base + 10, base + 10, 4.0), (x, y, 7.0), V9_STEEL, root, bevel=0.0, rough=0.85)
    z = 9.0
    for k in range(floors):
        w = base * (1.0 - 0.135 * k)
        d = w * 0.86
        h = max(7.0, 10.0 - k * 0.45)
        box(f"{name}_Piso{k}", (w, d, h), (x, y, z + h / 2), wall, root, rough=0.82)
        box(f"{name}_Friso{k}", (w + 1.8, d + 1.8, 1.4), (x, y, z + 1.2), trim, root, bevel=0.0, rough=0.6)
        for sx in (-1, 1):
            for sy in (-1, 1):
                cyl(f"{name}_Columna{k}", 0.8 if k < 2 else 0.55, h,
                    (x + sx * (w / 2 - 1.2), y + sy * (d / 2 - 1.2), z + h / 2), trim, root, verts=8)
        roof_r = (w + 16.0) / math.sqrt(2.0)
        cone(f"{name}_Tejado{k}", roof_r, 0.0, 7.0, (x, y, z + h + 3.3), roof,
             root, rot=(0.0, 0.0, math.pi / 4), verts=4, rough=0.58)
        box(f"{name}_Alero{k}", (w + 17.0, 1.0, 0.9), (x, y - d * 0.48, z + h + 0.5), trim, root, bevel=0.0)
        z += h + 5.0
    cone(f"{name}_Aguja", 2.0, 0.0, 11.0, (x, y, z + 6.0), gold, root, verts=8, glow=0.55, rough=0.35)
    for sy in (-1, 1):
        ball(f"{name}_RemateLateral", 1.8, (x, y + sy * 5.0, z - 1.0), gold, root, scale=(0.8, 0.8, 1.4), rough=0.35)


def v9_stair_flight(root, name, x, y, yaw, steps=12, run=7.0, rise=1.8,
                    width=15.0, stone=V9_CREAM, rail=V9_SANDSTONE):
    """Escalinata monumental con descansos y balaustradas laterales."""
    g = sgroup(root, name, (x, y, 0.1), yaw)
    for k in range(steps):
        box(f"Peldaño{k:02d}", (run + 0.8, width, 0.9),
            (k * run + run * 0.5, 0, k * rise + 0.45), stone, g, bevel=0.0, rough=0.9)
        for side in (-1, 1):
            if k % 2 == 0:
                box(f"Balaustre{k:02d}_{side}", (1.2, 1.2, 1.5),
                    (k * run + run * 0.5, side * (width * 0.5 + 1.0), k * rise + 0.75), rail, g, bevel=0.0)
    box("Descanso", (run * 1.8, width + 3.0, 1.2),
        (steps * run + run * 0.6, 0, steps * rise + 0.6), stone, g, bevel=0.0)
    return g


def v9_clocktower(root, x, y, scale=1.0, wall=V9_WHITE, roof=V9_BLUE, trim=V9_BRASS):
    """Torre del reloj de Alubarna, alta y visible desde el exterior de la ciudad."""
    g = sgroup(root, "TorreRelojAlubarna", (x, y, 0.1))
    cyl("Base", 12 * scale, 4 * scale, (0, 0, 2 * scale), V9_SANDSTONE, g, verts=20)
    box("Cuerpo", (18 * scale, 18 * scale, 48 * scale), (0, 0, 28 * scale), wall, g, rough=0.85)
    for z in (10, 28, 46):
        box("Cornisa", (20 * scale, 20 * scale, 2 * scale), (0, 0, z * scale), trim, g, bevel=0.0)
    for side in (-1, 1):
        cyl("DiscoReloj", 6.3 * scale, 0.5 * scale,
            (0, side * 9.25 * scale, 35 * scale), V9_BLUE, g,
            rot=(math.pi / 2, 0.0, 0.0), verts=32, rough=0.35)
        torus("AroReloj", 6.0 * scale, 0.45 * scale,
              (0, side * 9.6 * scale, 35 * scale), trim, g,
              rot=(math.pi / 2, 0.0, 0.0), ns=32, nm=6, rough=0.4)
        box("AgujaRelojV", (0.4 * scale, 0.25 * scale, 4.4 * scale),
            (0, side * 9.8 * scale, 36 * scale), V9_WHITE, g, bevel=0.0)
        box("AgujaRelojH", (3.4 * scale, 0.25 * scale, 0.4 * scale),
            (1.2 * scale, side * 9.8 * scale, 35 * scale), V9_WHITE, g, bevel=0.0)
    cone("Techo", 13 * scale, 0.0, 12 * scale, (0, 0, 58 * scale), roof, g, verts=8, rough=0.6)
    cone("Aguja", 1.2 * scale, 0.0, 8 * scale, (0, 0, 68 * scale), trim, g, verts=8, glow=0.45)
    return g


def v9_palace(root, x, y):
    """Palacio real de Alubarna: patio elevado, cuerpo central y cuatro cúpulas."""
    box("Palacio_TerrazaExterior", (112, 90, 4), (x, y, 2), V9_SANDSTONE, root, bevel=0.0)
    box("Palacio_Terraza", (96, 76, 3), (x, y, 5.5), V9_CREAM, root, bevel=0.0)
    box("Palacio_AlaIzq", (30, 58, 24), (x - 31, y, 18), V9_WHITE, root, rough=0.8)
    box("Palacio_AlaDer", (30, 58, 24), (x + 31, y, 18), V9_WHITE, root, rough=0.8)
    box("Palacio_Cuerpo", (52, 62, 32), (x, y, 22), V9_WHITE, root, rough=0.8)
    box("Palacio_Fachada", (58, 4, 36), (x, y - 31, 22), V9_CREAM, root, bevel=0.0)
    box("Palacio_Puerta", (12, 1.0, 17), (x, y - 33.3, 10.5), (72, 49, 37), root, bevel=0.0)
    # Columnata de entrada y ventanas arqueadas sugeridas con volúmenes limpios.
    for sx in (-1, 1):
        for k in range(4):
            px = x + sx * (17 + k * 4.2)
            cyl("Palacio_Columna", 1.0, 20, (px, y - 34.0, 12), V9_SANDSTONE, root, verts=12)
            ball("Palacio_Capitel", 1.4, (px, y - 34.0, 22.2), V9_BRASS, root, scale=(1.1, 1.1, 0.45))
    # Gran cúpula azul central y cúpulas menores.
    cyl("Palacio_BaseCupula", 25, 5, (x, y, 40), V9_SANDSTONE, root, verts=32)
    ball("Palacio_CupulaCentral", 29, (x, y, 58), V9_BLUE, root, scale=(1.0, 1.0, 0.78), rough=0.4)
    cone("Palacio_AgujaCentral", 1.4, 0.0, 12, (x, y, 82), V9_BRASS, root, verts=8, glow=0.5)
    for sx, sy in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        tx, ty = x + sx * 39, y + sy * 29
        cyl("Palacio_TorreCupulaBase", 10, 22, (tx, ty, 15), V9_CREAM, root, verts=20)
        ball("Palacio_TorreCupula", 11, (tx, ty, 29), V9_BLUE, root, scale=(1, 1, 0.9), rough=0.4)
        cone("Palacio_TorreAguja", 0.9, 0.0, 8, (tx, ty, 39), V9_BRASS, root, verts=8)
    for k in range(9):
        box("Palacio_Escalon", (9.5, 54 - k * 3.0, 1.0),
            (x - 57 - k * 4.0, y, 0.5 + k * 0.55), V9_CREAM, root, bevel=0.0)


def v9_marine_hq(root, x, y):
    """Cuartel general de Marineford como una fortaleza escalonada rematada por pagoda."""
    # Basamento de fortaleza de tres niveles.
    box("HQ_Zocalo0", (112, 112, 8), (x, y, 4), V9_STEEL_DARK, root, bevel=0.0)
    box("HQ_Zocalo1", (100, 100, 8), (x, y, 12), V9_STEEL, root, bevel=0.0)
    box("HQ_Zocalo2", (86, 86, 7), (x, y, 19.5), V9_WHITE, root, bevel=0.0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            v9_round_tower(root, f"HQ_TorreEsquina_{sx}_{sy}", x + sx * 48, y + sy * 48,
                           radius=7.5, height=24, wall=V9_WHITE, roof=V9_BLUE, band=V9_BRASS)
    # Alas del edificio principal y escalinata frontal.
    box("HQ_AlaNorte", (78, 20, 22), (x, y + 32, 38), V9_WHITE, root)
    box("HQ_AlaSur", (78, 20, 22), (x, y - 32, 38), V9_WHITE, root)
    box("HQ_AlaIzq", (20, 48, 22), (x - 39, y, 38), V9_WHITE, root)
    box("HQ_AlaDer", (20, 48, 22), (x + 39, y, 38), V9_WHITE, root)
    for k in range(8):
        box("HQ_Escalon", (8, 30 - k * 2.4, 1.1), (x - 57 - k * 4.0, y, 0.6 + k * 0.55), V9_WHITE, root, bevel=0.0)
    v9_pagoda(root, "CuartelPagoda", x, y, base=56, floors=5,
              wall=V9_WHITE, roof=V9_BLUE, trim=V9_STEEL, gold=V9_BRASS)
    box("HQ_EmblemaPanel", (2.0, 32, 13), (x - 57.2, y, 36), V9_BLUE, root, bevel=0.0)
    star("HQ_Emblema", 7.5, 0.8, (x - 58.5, y, 37), V9_WHITE, root,
         rot=(0.0, math.pi / 2, 0.0), rough=0.45)


def v9_lab_section(root, name, x, y, w, d, h, wall=V9_WHITE, accent=V9_BLUE):
    """Módulo industrial de laboratorio con niveles, lucernario y canalizaciones exteriores."""
    box(f"{name}_Cimentacion", (w + 7, d + 7, 3), (x, y, 1.5), V9_STEEL_DARK, root, bevel=0.0)
    box(f"{name}_Edificio", (w, d, h), (x, y, 3 + h / 2), wall, root, rough=0.72)
    box(f"{name}_Franja", (w + 1.5, d + 1.5, 2.2), (x, y, 4.2), accent, root, bevel=0.0)
    box(f"{name}_Techo", (w + 4, d + 4, 2.0), (x, y, h + 4), V9_STEEL, root, bevel=0.0)
    for k in range(max(2, int(w // 18))):
        wx = x - w * 0.36 + k * (w * 0.72 / max(1, int(w // 18) - 1))
        box(f"{name}_Ventana", (4.0, 0.7, 5.0), (wx, y - d / 2 - 0.4, h * 0.55 + 3), V9_BLUE_LIGHT, root,
            glow=0.55, bevel=0.0, rough=0.3)
    for k in range(2):
        cx = x - w * 0.25 + k * w * 0.5
        cyl(f"{name}_Chimenea", 2.2, 11, (cx, y + d * 0.25, h + 9), V9_STEEL_DARK, root, verts=12)
        torus(f"{name}_BocaChimenea", 2.2, 0.45, (cx, y + d * 0.25, h + 14.5), accent, root, ns=16, nm=5)
    return (x, y, w, d, h)


def v9_sakura_cluster(root, rng, points, scale=1.4):
    for i, (x, y, sc) in enumerate(points):
        sakura_big(9000 + i, x, y, rng, sc=sc * scale)


# ----------------------------------------------------------------------
# WANO: puerto y Capital Flor -> puente rojo -> Onigashima y fortaleza craneal.
# ----------------------------------------------------------------------


# ----------------------------------------------------------------------
# MARINEFORD: bahia de media luna, muralla, Plaza Oris y cuartel-pagoda.
# ----------------------------------------------------------------------


# ----------------------------------------------------------------------
# ALABASTA: Alubarna en una meseta, cinco accesos, palacio y torre del reloj.
# ----------------------------------------------------------------------


# ----------------------------------------------------------------------
# PUNK HAZARD: lago central, glaciar y complejo cientifico, caldera y ruinas.
# ----------------------------------------------------------------------


# Reemplazar solo las definiciones de las cuatro islas. El hub central no cambia.


# ======================================================================
# V10 - RECONSTRUCCION DE DESTINOS DE MISION (solo las cuatro islas).
# La isla central, sus caminos y campos de entrenamiento se conservan.
# ======================================================================
# Keep the mission island centres at the v9 positions so the central island, its NPC pads,
# diagonal paths and bridge origins do not move. The larger islands reduce the shore gap to 115 studs.

V10_IVORY = (235, 231, 214)
V10_STONE = (166, 170, 179)
V10_STEEL = (92, 105, 125)
V10_STEEL_DARK = (48, 57, 72)
V10_BLUE = (60, 130, 220)
V10_BLUE_LIGHT = (120, 185, 225)
V10_STONE_DARK = (75, 79, 91)
V10_NAVY = (34, 69, 119)
V10_GOLD = (218, 172, 82)
V10_RED = (161, 42, 48)
V10_WANO_RED = V10_RED
V10_SAND = (227, 194, 139)
V10_SAND_DARK = (174, 123, 75)
V10_CREAM = (246, 232, 198)
V10_WATER = (54, 145, 190)
V10_ICE = (196, 230, 247)
V10_ICE_SHADOW = (108, 159, 194)
V10_LAVA = (255, 91, 23)
V10_LAVA_CORE = (255, 184, 70)
V10_TURQUOISE = (65, 175, 190)
V10_WANO_WOOD = (117, 62, 52)
V10_WANO_ROOF = (48, 51, 72)
V10_WANO_PAPER = (242, 226, 190)
V10_ONI = (58, 48, 68)
V10_ONI_BONE = (218, 211, 195)


def v10_gate(root, name, x, y, width=34.0, height=24.0, wall=V10_IVORY,
             roof=V10_NAVY, trim=V10_GOLD, yaw=0.0):
    """Puerta monumental abierta: torres laterales y dintel, sin bloquear el paso."""
    g = sgroup(root, name, (x, y, 0.1), yaw)
    for side in (-1, 1):
        py = side * width * 0.5
        cyl("TorreBase", 5.2, 2.2, (0, py, 1.1), V10_SAND_DARK if wall == V10_SAND else V10_STONE_DARK, g, verts=18)
        cyl("TorreFuste", 4.0, height - 4.0, (0, py, height * 0.5), wall, g, verts=18, rough=0.82)
        torus("TorreCornisa", 4.1, 0.65, (0, py, height - 2.0), trim, g, ns=20, nm=5)
        cone("TorreTejado", 5.7, 0.4, 7.0, (0, py, height + 1.5), roof, g, verts=8)
    box("Dintel", (7.0, width + 10.0, 4.0), (0, 0, height - 1.0), wall, g, bevel=0.0)
    box("Friso", (7.5, width + 11.0, 1.7), (0, 0, height + 1.8), trim, g, bevel=0.0)
    box("DovelaCentral", (5.0, 8.0, 5.0), (0, 0, height + 5.0), roof, g, bevel=0.0)
    return g


def v10_open_hall(root, name, x, y, w, d, h, wall=V10_IVORY,
                  trim=V10_GOLD, floor=V10_STONE, front_gap=16.0):
    """Edificio explorable sin techo: patio interior y acceso legible desde arriba."""
    box(f"{name}_Cimentacion", (w + 8, d + 8, 3), (x, y, 1.5), V10_STONE_DARK, root, bevel=0.0)
    box(f"{name}_Pavimento", (w, d, 1.0), (x, y, 3.2), floor, root, bevel=0.0)
    wall_t = 3.0
    box(f"{name}_MuroIzq", (wall_t, d, h), (x - w / 2, y, 3 + h / 2), wall, root, bevel=0.0)
    box(f"{name}_MuroDer", (wall_t, d, h), (x + w / 2, y, 3 + h / 2), wall, root, bevel=0.0)
    box(f"{name}_MuroFondo", (w, wall_t, h), (x, y + d / 2, 3 + h / 2), wall, root, bevel=0.0)
    side_len = max(4.0, (w - front_gap) * 0.5)
    box(f"{name}_FrenteA", (side_len, wall_t, h), (x - (front_gap + side_len) / 2, y - d / 2, 3 + h / 2), wall, root, bevel=0.0)
    box(f"{name}_FrenteB", (side_len, wall_t, h), (x + (front_gap + side_len) / 2, y - d / 2, 3 + h / 2), wall, root, bevel=0.0)
    for side in (-1, 1):
        for k in range(3):
            yy = y - d * 0.28 + k * d * 0.28
            cyl(f"{name}_Columna{side}_{k}", 1.4, h + 2, (x + side * (w / 2 + 1.5), yy, 4 + h / 2), trim, root, verts=10)
    box(f"{name}_Umbral", (2.0, front_gap, 2.0), (x - 1, y - d / 2 - 1.5, 3.0), trim, root, bevel=0.0)
    return (x, y, w, d, h)


def v10_boss_arena(root, name, x, y, radius, floor, trim, glow, z=0.0, pillars=8):
    """Arena legible y separada: plataforma, tres anillos y marcador de jefe."""
    cyl(f"{name}_Plataforma", radius, 2.0, (x, y, z + 1.0), floor, root, verts=64, rough=0.82)
    torus(f"{name}_AnilloExterior", radius - 2.0, 1.3, (x, y, z + 2.2), trim, root, ns=64, nm=6)
    torus(f"{name}_AnilloInterior", radius * 0.68, 0.85, (x, y, z + 2.3), glow, root, ns=56, nm=6, glow=1.5)
    torus(f"{name}_Centro", radius * 0.28, 0.65, (x, y, z + 2.4), trim, root, ns=40, nm=5)
    for k in range(pillars):
        a = 2 * math.pi * k / pillars
        px, py = x + math.cos(a) * (radius + 2.0), y + math.sin(a) * (radius + 2.0)
        box(f"{name}_Pilar{k}", (3.0, 3.0, 12.0), (px, py, z + 7.0), trim, root, rot=(0, 0, a), bevel=0.0)
        ball(f"{name}_Luz{k}", 1.4, (px, py, z + 13.5), glow, root, glow=2.0)
    empty_at(root, f"Jefe_{name}", x, y, z + 2.4, size=1.2)


def v10_columned_court(root, name, x, y, w, d, columns=8, stone=V10_IVORY, trim=V10_GOLD):
    """Patio abierto con columnata y pavimento geométrico, sin casas de relleno."""
    box(f"{name}_Suelo", (w, d, 1.2), (x, y, 0.6), stone, root, bevel=0.0)
    for side in (-1, 1):
        for k in range(columns):
            py = y - d * 0.42 + k * (d * 0.84 / max(1, columns - 1))
            cyl(f"{name}_Columna{side}_{k}", 2.0, 15.0, (x + side * w * 0.46, py, 8.1), trim, root, verts=12)
            cyl(f"{name}_Capitel{side}_{k}", 2.8, 1.2, (x + side * w * 0.46, py, 15.8), stone, root, verts=12)
    for k in range(1, 4):
        box(f"{name}_Franja{k}", (w * 0.76, 1.2, 0.25), (x, y - d * 0.4 + k * d * 0.2, 1.35), trim, root, bevel=0.0)


def v10_broken_ruin(root, name, x, y, w, d, h, stone=V10_STONE_DARK):
    """Ruina concreta: dos muros fragmentados y vigas caídas, sin escombros aleatorios."""
    box(f"{name}_Base", (w + 8, d + 8, 1.5), (x, y, 0.75), stone, root, bevel=0.0)
    box(f"{name}_Muro1", (w, 3.0, h), (x - w * 0.25, y + d / 2, h / 2), stone, root, bevel=0.0)
    box(f"{name}_Muro2", (3.0, d * 0.55, h * 0.65), (x + w / 2, y - d * 0.2, h * 0.33), stone, root, bevel=0.0)
    for k in range(3):
        box(f"{name}_VigaCaida{k}", (w * 0.32, 2.8, 2.8),
            (x - w * 0.25 + k * w * 0.23, y - d * 0.24, 2.0 + k * 0.6), V10_SAND_DARK,
            root, rot=(0.12 * (k - 1), 0.0, 0.18 * (k - 1)), bevel=0.0)

# ----------------------------------------------------------------------
# PUNK HAZARD: hielo NE, fuego SO, lago-crater central y laboratorio PH-006.
# ----------------------------------------------------------------------
def v10_spawn_zone(root, tag, cx, cy, rgb, z=0.5, n=4, r=17.0, rng=None):
    """Zona de aparición ajustable en altura para patios elevados, interiores y azoteas."""
    rng = rng or random.Random(int(abs(cx) * 7 + abs(cy) * 13))
    torus(f"Zona_{tag}", r, 0.4, (cx, cy, z), rgb, root, ns=40, nm=5, glow=1.2, rough=0.3)
    for k in range(n):
        a = k * 2 * math.pi / n + rng.uniform(0, 1)
        d = r * 0.45
        px, py = cx + math.cos(a) * d, cy + math.sin(a) * d
        cyl(f"Spawn_{tag}_{k + 1}_Disco", 3.0, 0.3, (px, py, z - 0.2), rgb, root,
            verts=16, glow=1.5, rough=0.3)
        torus(f"Spawn_{tag}_{k + 1}_Aro", 3.0, 0.3, (px, py, z), rgb, root,
              ns=20, nm=5, glow=3.0, rough=0.3)
        empty_at(root, f"Spawn_Mob_{tag}_{k + 1}", px, py, z + 0.1)


# ----------------------------------------------------------------------
# ALABASTA: entrada del desierto, ciudad de cuatro bloques y palacio real.
# ----------------------------------------------------------------------

# ----------------------------------------------------------------------
# MARINEFORD: bahia de luna creciente, muro envolvente, Oris Plaza y HQ.
# ----------------------------------------------------------------------

# ----------------------------------------------------------------------
# WANO: Capital Flor al oeste y Onigashima al este.
# Big Mom: Live Floor. Kaido: azotea de la Cúpula del Cráneo.
# ----------------------------------------------------------------------


# La disposición de las cuatro islas conserva los centros, NPCs y caminos de v9.


# ======================================================================
# HUB ISLA v11 - rediseño arquitectónico de las cuatro islas de misión
# La isla central, sus caminos y campos de entrenamiento se conservan.
# ======================================================================
# Se conservan los centros de las cuatro islas respecto al hub: los NPC y
# los caminos de la isla central no se desplazan. La separación de costa es 85.

V11_WHITE = (241, 243, 244)
V11_MARBLE = (213, 220, 229)
V11_STONE = (166, 170, 179)
V11_STEEL = (103, 119, 139)
V11_STEEL_DARK = (43, 53, 70)
V11_NAVY = (35, 67, 117)
V11_BLUE = (76, 151, 218)
V11_BLUE_LIGHT = (148, 209, 239)
V11_GOLD = (224, 179, 91)
V11_RED = (169, 50, 54)
V11_SAND = (230, 198, 143)
V11_SAND_LIGHT = (248, 229, 187)
V11_SAND_DARK = (167, 119, 72)
V11_WATER = (56, 158, 194)
V11_WATER_LIGHT = (126, 211, 224)
V11_ICE = (197, 230, 247)
V11_ICE_BLUE = (119, 177, 215)
V11_LAVA = (255, 91, 24)
V11_LAVA_CORE = (255, 188, 69)
V11_BASALT = (57, 48, 57)
V11_BASALT_LIGHT = (93, 73, 72)
V11_WANO_WOOD = (123, 69, 54)
V11_WANO_PAPER = (242, 226, 190)
V11_WANO_ROOF = (48, 52, 73)
V11_ONI = (51, 43, 61)
V11_BONE = (218, 210, 192)
V11_BONE_DARK = (113, 106, 105)


def v11_columns(root, name, x0, x1, y, count, h, stone, trim, radius=2.2):
    """Columnata arquitectónica repetida como conjunto, no como relleno aleatorio."""
    if count < 2:
        count = 2
    for i in range(count):
        x = x0 + (x1 - x0) * i / (count - 1)
        cyl(f"{name}_Columna{i}", radius, h, (x, y, h * 0.5), stone, root, verts=12, rough=0.82)
        cyl(f"{name}_Capitel{i}", radius * 1.35, 1.3, (x, y, h + 0.65), trim, root, verts=12)
        cyl(f"{name}_Basa{i}", radius * 1.35, 1.0, (x, y, 0.5), trim, root, verts=12)


def v11_dome_tower(root, name, x, y, radius=9.0, height=28.0,
                   wall=V11_SAND_LIGHT, dome=V11_BLUE, trim=V11_GOLD):
    """Torre cilíndrica con cúpula reconocible y una puerta visible."""
    cyl(f"{name}_Basamento", radius + 2.0, 3.0, (x, y, 1.5), V11_SAND_DARK, root, verts=20)
    cyl(f"{name}_Fuste", radius, height, (x, y, height * 0.5 + 2.0), wall, root, verts=24, rough=0.84)
    for z in (height * 0.32, height * 0.73):
        torus(f"{name}_Cornisa", radius + 0.45, 0.65, (x, y, z + 2.0), trim, root, ns=24, nm=5)
    cyl(f"{name}_TamborCupula", radius * 1.05, 2.0, (x, y, height + 3.0), wall, root, verts=24)
    ball(f"{name}_Cupula", radius * 1.12, (x, y, height + radius * 0.72 + 3.0), dome,
         root, scale=(1.0, 1.0, 0.72), rough=0.38)
    cone(f"{name}_Aguja", 0.85, 0.0, 7.0, (x, y, height + radius * 1.52 + 3.0), trim, root, verts=8)
    box(f"{name}_Puerta", (0.8, radius * 0.78, height * 0.42),
        (x - radius + 0.5, y, height * 0.21 + 1.0), (74, 52, 38), root, bevel=0.0)


def v11_gate(root, name, x, y, width=40.0, height=28.0,
             wall=V11_WHITE, roof=V11_NAVY, trim=V11_GOLD, yaw=0.0):
    """Arco de acceso abierto. Las hojas no bloquean la ruta del jugador."""
    g = sgroup(root, name, (x, y, 0.1), yaw)
    for side in (-1, 1):
        yy = side * width * 0.5
        cyl("TorreBase", 5.8, 2.4, (0, yy, 1.2), V11_STEEL_DARK, g, verts=18)
        box("Torre", (8.0, 8.0, height - 3.0), (0, yy, (height - 3.0) * 0.5 + 2.0), wall, g)
        box("Cornisa", (10.0, 10.0, 1.8), (0, yy, height + 0.1), trim, g, bevel=0.0)
        cone("Tejado", 7.5, 0.5, 8.0, (0, yy, height + 4.8), roof, g, verts=8)
    box("Dintel", (6.0, width + 15.0, 4.5), (0, 0, height - 1.0), wall, g, bevel=0.0)
    box("Friso", (7.0, width + 17.0, 1.6), (0, 0, height + 1.8), trim, g, bevel=0.0)
    box("Clave", (5.0, 8.0, 5.0), (0, 0, height + 5.0), roof, g, bevel=0.0)
    return g


def v11_open_hall(root, name, x, y, w, d, h, wall=V11_WHITE,
                  trim=V11_GOLD, floor=V11_MARBLE, front_gap=18.0, columns=3):
    """Edificio de paredes abiertas hacia la cámara: permite ver la distribución interior."""
    box(f"{name}_Cimiento", (w + 10, d + 10, 4.0), (x, y, 2.0), V11_STEEL_DARK, root, bevel=0.0)
    box(f"{name}_Pavimento", (w, d, 1.2), (x, y, 4.0), floor, root, bevel=0.0)
    t = 3.5
    box(f"{name}_MuroIzq", (t, d, h), (x - w / 2, y, 4.6 + h / 2), wall, root, bevel=0.0)
    box(f"{name}_MuroDer", (t, d, h), (x + w / 2, y, 4.6 + h / 2), wall, root, bevel=0.0)
    box(f"{name}_MuroFondo", (w, t, h), (x, y + d / 2, 4.6 + h / 2), wall, root, bevel=0.0)
    side_len = max(6.0, (w - front_gap) * 0.5)
    box(f"{name}_FrenteA", (side_len, t, h), (x - (front_gap + side_len) / 2, y - d / 2, 4.6 + h / 2), wall, root, bevel=0.0)
    box(f"{name}_FrenteB", (side_len, t, h), (x + (front_gap + side_len) / 2, y - d / 2, 4.6 + h / 2), wall, root, bevel=0.0)
    for side in (-1, 1):
        for k in range(columns):
            yy = y - d * 0.32 + k * (d * 0.64 / max(1, columns - 1))
            cyl(f"{name}_Columna{side}_{k}", 1.7, h + 2.0,
                (x + side * (w / 2 + 1.7), yy, 5.6 + h / 2), trim, root, verts=12)
    box(f"{name}_Umbral", (2.0, front_gap, 1.8), (x, y - d / 2 - 1.5, 4.0), trim, root, bevel=0.0)
    # Techo perimetral bajo, en cuatro piezas, deja el patio visible desde arriba.
    box(f"{name}_AleroFondo", (w + 8, 5, 2.0), (x, y + d / 2 + 1, h + 6), trim, root, bevel=0.0)
    for side in (-1, 1):
        box(f"{name}_AleroLateral{side}", (5, d + 6, 2.0), (x + side * (w / 2 + 1), y, h + 6), trim, root, bevel=0.0)
    return (x, y, w, d, h)


def v11_arena(root, name, x, y, r, floor, trim, glow, z=0.0, pillars=8):
    """Arena de jefe con perímetro, anillos de suelo y Empty claramente identificable."""
    cyl(f"{name}_Plataforma", r, 2.4, (x, y, z + 1.2), floor, root, verts=64, rough=0.82)
    torus(f"{name}_AroExterior", r - 2, 1.5, (x, y, z + 2.6), trim, root, ns=64, nm=6)
    torus(f"{name}_AroInterior", r * 0.68, 0.9, (x, y, z + 2.8), glow, root, ns=56, nm=6, glow=1.2)
    torus(f"{name}_Centro", r * 0.28, 0.75, (x, y, z + 2.9), trim, root, ns=40, nm=5)
    for k in range(pillars):
        a = 2 * math.pi * k / pillars
        px, py = x + math.cos(a) * (r + 3), y + math.sin(a) * (r + 3)
        cyl(f"{name}_Pilar{k}", 1.8, 11, (px, py, z + 7.5), trim, root, verts=10)
        ball(f"{name}_Luz{k}", 1.1, (px, py, z + 13.5), glow, root, glow=1.8)
    empty_at(root, f"Jefe_{name}", x, y, z + 3.0, size=1.4)


def v11_raised_platform(root, name, x, y, radius, height, side, top):
    """Meseta con paredes inclinadas y superficie superior plana."""
    cone(f"{name}_Talud", radius + 18, radius - 4, height, (x, y, height * 0.5), side,
         root, verts=72, rough=0.95)
    cyl(f"{name}_Corona", radius, 3.0, (x, y, height + 1.2), top, root, verts=72, rough=0.9)
    torus(f"{name}_Borde", radius - 2, 1.6, (x, y, height + 2.9), V11_GOLD, root, ns=72, nm=6)


def v11_sand_district(root, name, x, y, w, d, wall=V11_SAND_LIGHT, roof=V11_BLUE):
    """Conjunto bajo de mercado/cuartel con patio, arcadas y dos alas."""
    v11_open_hall(root, name, x, y, w, d, 19, wall=wall, trim=roof,
                  floor=(225, 204, 163), front_gap=20, columns=4)
    box(f"{name}_PatioTecho", (w * 0.36, 3, 5), (x, y + d * 0.1, 8), roof, root, bevel=0.0)
    for side in (-1, 1):
        v11_dome_tower(root, f"{name}_Torre{side}", x + side * (w * 0.36), y + d * 0.36,
                       radius=5.0, height=16, wall=wall, dome=roof, trim=V11_GOLD)


def v11_turret(root, name, x, y, h=22.0, stone=V11_STEEL_DARK, trim=V11_GOLD):
    """Torre de vigilancia decorativa; no representa un mecanismo funcional."""
    cyl(f"{name}_Base", 7.5, 2.5, (x, y, 1.25), stone, root, verts=16)
    cyl(f"{name}_Cuerpo", 5.5, h, (x, y, h * 0.5 + 2), V11_STEEL, root, verts=16)
    cyl(f"{name}_Mirador", 8, 2.4, (x, y, h + 3.2), V11_WHITE, root, verts=16)
    cone(f"{name}_Techo", 8.5, 1.0, 8.0, (x, y, h + 8.4), V11_NAVY, root, verts=8)
    banner(root, x + 1, y, V11_NAVY, h=13, w=3.0)


# ----------------------------------------------------------------------
# PUNK HAZARD: isla dividida por el desastre climático, no por una mancha oscura.
# ----------------------------------------------------------------------


# ----------------------------------------------------------------------
# ALABASTA: la llegada ya es una zona jugable; Alubarna ocupa la meseta.
# ----------------------------------------------------------------------


# ----------------------------------------------------------------------
# MARINEFORD: bahía al frente, Plaza Oris y fortaleza-pagoda al fondo.
# ----------------------------------------------------------------------


# ----------------------------------------------------------------------
# WANO: capital al oeste; Onigashima como complejo escalonado al este.
# Big Mom: Live Floor; Kaido: azotea de la Cúpula del Cráneo.
# ----------------------------------------------------------------------


# Mantener exactamente las cuatro diagonales actuales y actualizar solo los builders.


# ======================================================================
# HUB ISLA v14 - revisión de topografía, accesos, arenas e interiores
# La isla central conserva la geometría y los constructores originales.
# ======================================================================
MISSION_REAL_R = 420.0
MISSION_R = 70.0
MISSION_SCALE = MISSION_REAL_R / MISSION_R  # compatibilidad con builders anteriores
R_ISLE = MISSION_REAL_R
BRIDGE_GAP = 175.0
MISSION_D = ISLAND_R + BRIDGE_GAP + MISSION_REAL_R

V12_WHITE = (241, 244, 247)
V12_MARBLE = (213, 221, 231)
V12_STEEL = (92, 111, 134)
V12_STEEL_DARK = (39, 51, 69)
V12_NAVY = (34, 66, 116)
V12_BLUE = (71, 151, 218)
V12_BLUE_LIGHT = (147, 211, 243)
V12_GOLD = (224, 181, 93)
V12_RED = (170, 49, 53)
V12_SAND = (229, 197, 141)
V12_SAND_LIGHT = (248, 229, 187)
V12_SAND_DARK = (158, 111, 69)
V12_WATER = (56, 157, 196)
V12_WATER_LIGHT = (129, 213, 232)
V12_ICE = (197, 230, 248)
V12_ICE_BLUE = (116, 178, 221)
V12_LAVA = (255, 91, 24)
V12_LAVA_GOLD = (255, 190, 67)
V12_BASALT = (55, 47, 57)
V12_BASALT_LIGHT = (92, 72, 72)
V12_WANO_WOOD = (119, 68, 51)
V12_WANO_PAPER = (242, 226, 190)
V12_WANO_ROOF = (48, 52, 73)
V12_BONE = (224, 216, 199)
V12_BONE_SHADE = (127, 119, 112)


def v12_wrap_angle(a):
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def v12_radius(profile, angle, radius=None):
    """Perfil costero propio. Marineford tiene una mordida profunda de media luna."""
    r0 = float(radius or R_ISLE)
    wobble = 1.0 + 0.016 * math.sin(3.0 * angle + 0.4) + 0.012 * math.sin(7.0 * angle - 0.7)
    if profile == "marineford":
        delta = abs(v12_wrap_angle(angle - math.pi))
        notch = 0.62 * math.exp(-((delta / 0.82) ** 2))
        return r0 * max(0.36, wobble - notch)
    if profile == "wano":
        return r0 * (0.98 + 0.020 * math.sin(2.0 * angle + 0.8)
                     + 0.012 * math.cos(5.0 * angle - 0.2) + 0.006 * math.sin(9.0 * angle))
    if profile == "alabasta":
        return r0 * (0.96 + 0.028 * math.cos(4.0 * angle + 0.3)
                     + 0.018 * math.sin(7.0 * angle + 0.8))
    if profile == "punk":
        return r0 * (0.98 + 0.020 * math.sin(2.0 * angle - 0.9)
                     + 0.012 * math.cos(6.0 * angle + 0.5))
    return r0 * wobble


def v12_ring_mesh(name, profile, radius, ring_a, ring_b, rgb, seed=0):
    """Malla lateral entre dos anillos de costa, para acantilados sin una base circular genérica."""
    count = 112
    verts = []
    for scale, z in (ring_a, ring_b):
        for i in range(count):
            a = 2.0 * math.pi * i / count
            rr = v12_radius(profile, a, radius) * scale
            verts.append((math.cos(a) * rr, math.sin(a) * rr, z))
    faces = []
    for i in range(count):
        j = (i + 1) % count
        faces.append((i, j, count + j, count + i))
    return solid(name, _pydata(verts, faces), (0, 0, 0), rgb, None, rough=0.93)


def v12_landmass(root, name, profile, top, terrace, cliff, deep, seed=0):
    """Costa radial facetada; la forma de cada isla deja de ser un disco idéntico."""
    n = 112
    verts = [(0.0, 0.0, 0.18)]
    for i in range(n):
        a = 2.0 * math.pi * i / n
        rr = v12_radius(profile, a)
        verts.append((math.cos(a) * rr, math.sin(a) * rr, 0.18))
    faces = [(0, i + 1, (i + 1) % n + 1) for i in range(n)]
    solid(f"{name}_Superficie", _pydata(verts, faces), (0, 0, 0), top, root, rough=0.94)

    def shell(s1, z1, s2, z2, rgb, suffix):
        vv = []
        for scale, z in ((s1, z1), (s2, z2)):
            for i in range(n):
                a = 2.0 * math.pi * i / n
                rr = v12_radius(profile, a) + (scale - 1.0) * R_ISLE
                vv.append((math.cos(a) * rr, math.sin(a) * rr, z))
        ff = []
        for i in range(n):
            j = (i + 1) % n
            ff.append((i, j, n + j, n + i))
        solid(f"{name}_{suffix}", _pydata(vv, ff), (0, 0, 0), rgb, root, rough=0.96)

    shell(1.000, -0.5, 1.025, -5.0, terrace, "Terraza")
    shell(1.025, -5.0, 1.065, -15.0, cliff, "Acantilado")
    shell(1.065, -15.0, 0.48, -54.0, deep, "TaludInferior")

    rng = random.Random(seed + 810)
    for i in range(88):
        a = (i + rng.uniform(-0.25, 0.25)) * 2.0 * math.pi / 88
        rr = v12_radius(profile, a) + rng.uniform(7.0, 18.0)
        size = rng.uniform(7.0, 15.0)
        ico(f"{name}_RocaCosta{i:02d}", size,
            (math.cos(a) * rr, math.sin(a) * rr, rng.uniform(-14, -5)),
            cliff if i % 2 else deep, root,
            rot=(0, 0, rng.uniform(0, 6.28)),
            scale=(rng.uniform(0.8, 1.25), rng.uniform(0.75, 1.2), rng.uniform(0.8, 1.35)), rough=0.96)
    for i in range(28):
        a = rng.uniform(0, 2.0 * math.pi)
        rr = v12_radius(profile, a) - rng.uniform(3, 18)
        ico(f"{name}_PiedraBorde{i:02d}", rng.uniform(3.0, 6.5),
            (math.cos(a) * rr, math.sin(a) * rr, 0.15), terrace, root,
            scale=(1.0, 1.0, 0.42), rough=0.9)
    empty_at(root, "Entrada", -R_ISLE + 12, 0, 0.6)


def v12_half_patch(root, name, side, radius, rgb, z=0.28, seed=0):
    """Parche de bioma semicircular: cubre media isla sin dejar enormes manchas grises."""
    n = 64
    start, end = (-math.pi / 2, math.pi / 2) if side > 0 else (math.pi / 2, 3 * math.pi / 2)
    cx = side * radius * 0.42
    verts = [(cx, 0.0, z)]
    rng = random.Random(seed + 19)
    boundary = []
    for i in range(n + 1):
        a = start + (end - start) * i / n
        wobble = 1.0 + 0.008 * math.sin(5 * a + seed) + rng.uniform(-0.003, 0.003)
        rr = radius * wobble
        boundary.append((math.cos(a) * rr, math.sin(a) * rr, z))
    verts.extend(boundary)
    faces = [(0, i + 1, i + 2) for i in range(n)]
    solid(name, _pydata(verts, faces), (0, 0, 0), rgb, root, rough=0.95)


def v12_block(root, name, x, y, w, d, wall, roof, trim, floors=1, courtyard=True):
    """Bloque urbano de patio: alas, accesos, tejados y una función reconocible."""
    base_z = 0.8
    box(f"{name}_Zocalo", (w + 8, d + 8, 2.0), (x, y, base_z), V12_SAND_DARK, root, bevel=0.0)
    box(f"{name}_Pavimento", (w, d, 1.0), (x, y, 2.3), V12_SAND_LIGHT, root, bevel=0.0)
    wall_h = 13.0 + floors * 4.0
    wing_w = max(16.0, w * 0.27)
    wing_d = max(12.0, d * 0.23)
    for side in (-1, 1):
        xx = x + side * (w * 0.34)
        box(f"{name}_Ala{side}", (wing_w, d * 0.72, wall_h), (xx, y + d * 0.05, 2.8 + wall_h / 2), wall, root)
        box(f"{name}_TejadoAla{side}", (wing_w + 5, d * 0.78, 3.0), (xx, y + d * 0.05, wall_h + 4.0), roof, root, bevel=0.0)
        for k in range(3):
            box(f"{name}_Ventana{side}_{k}", (0.8, 4.0, 4.5),
                (xx - side * (wing_w * 0.5 + 0.5), y - d * 0.19 + k * d * 0.18, 8.0), trim, root, bevel=0.0)
    back_w = w * 0.56
    box(f"{name}_CuerpoFondo", (back_w, wing_d, wall_h + 4), (x, y + d * 0.34, 4.0 + (wall_h + 4) / 2), wall, root)
    cone(f"{name}_TejadoFondo", back_w * 0.68, 0.0, 7.0,
         (x, y + d * 0.34, wall_h + 11), roof, root, verts=4, rot=(0, 0, math.pi / 4))
    if courtyard:
        cyl(f"{name}_Pozo", 5.0, 1.0, (x, y - d * 0.04, 3.0), V12_WATER, root, verts=24, rough=0.16)
        torus(f"{name}_PozoAro", 5.5, 0.7, (x, y - d * 0.04, 3.6), trim, root, ns=24, nm=5)
        for side in (-1, 1):
            for k in range(4):
                yy = y - d * 0.28 + k * d * 0.18
                cyl(f"{name}_Arcada{side}_{k}", 1.2, 11, (x + side * w * 0.18, yy, 8.2), trim, root, verts=10)
    v11_dome_tower(root, f"{name}_TorreA", x - w * 0.43, y + d * 0.38, 5.0, 16, wall, roof, trim)
    v11_dome_tower(root, f"{name}_TorreB", x + w * 0.43, y + d * 0.38, 5.0, 16, wall, roof, trim)


def v12_japanese_hall(root, name, x, y, w, d, h, wall=V12_WANO_PAPER,
                      roof=V12_WANO_ROOF, trim=V12_RED, yaw=0.0, open_front=True):
    """Pabellón japonés con tejado de aleros dobles, patio frontal y fachada visible."""
    g = sgroup(root, name, (x, y, 0.1), yaw)
    box("Cimiento", (w + 9, d + 9, 3), (0, 0, 1.5), V12_WANO_WOOD, g, bevel=0.0)
    box("Suelo", (w, d, 1.0), (0, 0, 3.4), wall, g, bevel=0.0)
    t = 3.0
    box("MuroFondo", (w, t, h), (0, d / 2, 3.8 + h / 2), wall, g, bevel=0.0)
    for side in (-1, 1):
        box(f"MuroLateral{side}", (t, d, h), (side * w / 2, 0, 3.8 + h / 2), wall, g, bevel=0.0)
        for k in range(3):
            yy = -d * 0.3 + k * d * 0.3
            cyl(f"Columna{side}_{k}", 1.5, h + 1, (side * (w / 2 + 0.6), yy, 4.2 + h / 2), trim, g, verts=10)
    if not open_front:
        box("MuroFrontalA", (w * 0.38, t, h), (-w * 0.31, -d / 2, 3.8 + h / 2), wall, g, bevel=0.0)
        box("MuroFrontalB", (w * 0.38, t, h), (w * 0.31, -d / 2, 3.8 + h / 2), wall, g, bevel=0.0)
    box("AleroFondo", (w + 13, 9, 2.2), (0, d / 2 + 1, h + 5.5), roof, g, bevel=0.0)
    box("AleroFrontal", (w + 13, 9, 2.2), (0, -d / 2 - 1, h + 5.5), roof, g, bevel=0.0)
    for side in (-1, 1):
        box(f"AleroLateral{side}", (9, d + 8, 2.2), (side * (w / 2 + 1), 0, h + 5.5), roof, g, bevel=0.0)
    cone("TechoSuperior", max(w, d) * 0.68, 0.0, 9.0, (0, 0, h + 11), roof, g,
         verts=4, rot=(0, 0, math.pi / 4))
    cone("Remate", 2.0, 0.0, 5.0, (0, 0, h + 18), trim, g, verts=8)
    return g


def v12_skull_facade(root, x, y, z, scale=1.0):
    """Calavera monumental orientada hacia el puente: cráneo, cuencas, pómulos, mandíbula y cuernos."""
    # El eje -X es la cara visible desde la entrada de Onigashima.
    ico("Onigashima_CalaveraFrente", 86 * scale, (x, y, z + 42 * scale), V12_BONE, root,
        scale=(0.28, 1.02, 0.82), sub=2, rough=0.82)
    ico("Onigashima_Mandibula", 55 * scale, (x + 1 * scale, y, z - 24 * scale), V12_BONE_SHADE, root,
        scale=(0.24, 0.98, 0.34), sub=2, rough=0.88)
    for side in (-1, 1):
        ico(f"Onigashima_Pomulo{side}", 31 * scale,
            (x - 5 * scale, y + side * 48 * scale, z + 9 * scale), V12_BONE, root,
            scale=(0.26, 0.95, 0.7), sub=1, rough=0.84)
        ball(f"Onigashima_CuencaOcular{side}", 25 * scale,
             (x - 23 * scale, y + side * 35 * scale, z + 50 * scale), (27, 24, 31), root,
             scale=(0.18, 1.08, 0.82), rough=0.48)
        ico(f"Onigashima_ArcoCeja{side}", 24 * scale,
            (x - 25 * scale, y + side * 36 * scale, z + 77 * scale), V12_BONE_SHADE, root,
            scale=(0.17, 1.35, 0.34), sub=1)
        cone(f"Onigashima_Cuerno{side}", 24 * scale, 1.0 * scale, 112 * scale,
             (x + 26 * scale, y + side * 87 * scale, z + 83 * scale), V12_BONE,
             root, rot=(side * 0.38, -0.25, side * 0.12), verts=10, rough=0.78)
    ico("Onigashima_Nariz", 17 * scale, (x - 24 * scale, y, z + 19 * scale), (35, 29, 34), root,
        scale=(0.16, 0.62, 0.82), sub=1)
    for i in range(9):
        yy = (i - 4) * 9.0 * scale
        box(f"Onigashima_Diente{i}", (5.0 * scale, 4.6 * scale, 12.0 * scale),
            (x - 20 * scale, y + yy, z - 19 * scale), V12_BONE, root, bevel=0.0)
    # Dos placas laterales dan continuidad entre calavera y montaña.
    for side in (-1, 1):
        ico(f"Onigashima_Temporal{side}", 34 * scale,
            (x + 13 * scale, y + side * 66 * scale, z + 25 * scale), V12_BONE_SHADE, root,
            scale=(0.38, 0.7, 0.95), sub=1, rough=0.9)


def v12_fortress_quarter(root, name, x, y, w, d, wall, roof, trim):
    """Complejo fortificado con patio y torres, diseñado como hito y no como casa de relleno."""
    box(f"{name}_Plataforma", (w + 20, d + 20, 6), (x, y, 3), V12_STEEL_DARK, root, bevel=0.0)
    box(f"{name}_Patio", (w, d, 1.2), (x, y, 6.6), V12_MARBLE, root, bevel=0.0)
    for side in (-1, 1):
        box(f"{name}_Ala{side}", (w * 0.26, d * 0.78, 28), (x + side * w * 0.34, y, 21), wall, root)
        box(f"{name}_TejadoAla{side}", (w * 0.29, d * 0.84, 5), (x + side * w * 0.34, y, 37), roof, root, bevel=0.0)
    box(f"{name}_Fondo", (w * 0.6, d * 0.22, 38), (x, y + d * 0.36, 26), wall, root)
    v9_pagoda(root, f"{name}_Torre", x, y + d * 0.18, base=min(w, d) * 0.55,
              floors=4, wall=wall, roof=roof, trim=trim, gold=V12_GOLD)
    for side in (-1, 1):
        v11_dome_tower(root, f"{name}_TorreVigia{side}", x + side * (w * 0.48), y - d * 0.4,
                       radius=7.5, height=25, wall=wall, dome=roof, trim=trim)


# ----------------------------------------------------------------------
# PUNK HAZARD: hielo y fuego ocupan toda la isla; el instituto está en hielo,
# el cráter central es pequeño y la zona volcánica tiene una silueta propia.
# ----------------------------------------------------------------------
# ----------------------------------------------------------------------
# V13 helpers: topografía, edificios abiertos y arenas legibles desde arriba.
# ----------------------------------------------------------------------
def v13_sector_patch(root, name, profile, center_angle, rgb, radius=None, z=0.38, seed=0, overlap=0.012):
    """Mitad de bioma definida por un eje diagonal, recortada al perfil de costa."""
    n = 104
    r0 = float(radius or R_ISLE)
    start = center_angle - math.pi / 2.0 - overlap
    end = center_angle + math.pi / 2.0 + overlap
    verts = [(0.0, 0.0, z)]
    rng = random.Random(seed + 47)
    for i in range(n + 1):
        a = start + (end - start) * i / n
        edge = v12_radius(profile, a, r0) - 2.5
        edge *= 1.0 + 0.003 * math.sin(11 * a + seed) + rng.uniform(-0.0015, 0.0015)
        verts.append((math.cos(a) * edge, math.sin(a) * edge, z))
    faces = [(0, i + 1, i + 2) for i in range(n)]
    solid(name, _pydata(verts, faces), (0, 0, 0), rgb, root, rough=0.96)


def v13_open_building(root, name, x, y, w, d, h, wall, trim, floor, front="south", columns=4):
    """Edificio de cubierta parcial y fachada abierta: el interior se reconoce desde cámara aérea."""
    box(f"{name}_Cimiento", (w + 10, d + 10, 4), (x, y, 2), V12_STEEL_DARK, root, bevel=0.0)
    box(f"{name}_Suelo", (w, d, 1.2), (x, y, 4.5), floor, root, bevel=0.0)
    t = 3.6
    wall_z = 4.8 + h * 0.5
    box(f"{name}_MuroFondo", (w, t, h), (x, y + d * 0.5, wall_z), wall, root, bevel=0.0)
    if front == "south":
        side_x = (-1, 1)
        for side in side_x:
            box(f"{name}_MuroLateral{side}", (t, d, h), (x + side * w * 0.5, y, wall_z), wall, root, bevel=0.0)
        for side in (-1, 1):
            box(f"{name}_Frente{side}", (w * 0.22, t, h), (x + side * w * 0.39, y - d * 0.5, wall_z), wall, root, bevel=0.0)
        for i in range(columns):
            px = x - w * 0.38 + i * (w * 0.76 / max(1, columns - 1))
            cyl(f"{name}_ColumnaEntrada{i}", 1.65, h + 2, (px, y - d * 0.5 - 1.2, 5 + h * 0.5), trim, root, verts=12)
    else:
        for side in (-1, 1):
            box(f"{name}_MuroFrontal{side}", (t, d * 0.22, h), (x + side * w * 0.5, y - d * 0.39, wall_z), wall, root, bevel=0.0)
        for i in range(columns):
            py = y - d * 0.38 + i * (d * 0.76 / max(1, columns - 1))
            cyl(f"{name}_ColumnaEntrada{i}", 1.65, h + 2, (x - w * 0.5 - 1.2, py, 5 + h * 0.5), trim, root, verts=12)
    # Marcos superiores: dan lectura arquitectónica sin tapar la vista interior.
    box(f"{name}_DintelFondo", (w + 5, 5, 2.3), (x, y + d * 0.5, h + 6), trim, root, bevel=0.0)
    for side in (-1, 1):
        box(f"{name}_DintelLateral{side}", (5, d + 5, 2.3), (x + side * w * 0.5, y, h + 6), trim, root, bevel=0.0)
    return (x, y, w, d, h)


def v13_stair_segment(root, name, x, y, z, yaw, steps, run, rise, width, stone, rail):
    """Tramo de escalera con altura de peldaño controlada y transformacion independiente."""
    segment = sgroup(root, name, (x, y, z), yaw)
    v9_stair_flight(segment, f"{name}_Peldaños", 0, 0, 0.0, steps=steps, run=run,
                    rise=rise, width=width, stone=stone, rail=rail)
    return segment


def v13_boss_arena(root, name, x, y, radius, z, floor, rim, accent, seed=0, stands=True):
    """Arena elevada de jefe con accesos, marcas de suelo y gradas compactas."""
    cyl(f"{name}_Base", radius + 11, 5.0, (x, y, z - 1.5), V12_STEEL_DARK, root, verts=72, rough=0.86)
    cyl(f"{name}_Piso", radius, 1.8, (x, y, z + 1.0), floor, root, verts=72, rough=0.82)
    torus(f"{name}_AnilloExterior", radius - 4, 2.2, (x, y, z + 2.1), rim, root, ns=80, nm=8)
    torus(f"{name}_AnilloInterior", radius * 0.62, 1.0, (x, y, z + 2.2), accent, root, ns=64, nm=6)
    for i in range(8):
        a = i * 2 * math.pi / 8
        px, py = x + math.cos(a) * (radius - 13), y + math.sin(a) * (radius - 13)
        box(f"{name}_MarcaRadial{i}", (radius * 0.20, 1.0, 0.18), (px, py, z + 2.05), accent,
            root, rot=(0, 0, a), bevel=0.0)
    for i in range(4):
        a = i * math.pi / 2 + math.pi / 4
        px, py = x + math.cos(a) * (radius + 4), y + math.sin(a) * (radius + 4)
        cyl(f"{name}_Pilar{i}", 3.0, 15.0, (px, py, z + 8.0), rim, root, verts=12)
        ball(f"{name}_Luz{i}", 1.5, (px, py, z + 16.0), accent, root, glow=0.8)
    if stands:
        for i in range(8):
            a = i * math.pi / 4
            px, py = x + math.cos(a) * (radius + 15), y + math.sin(a) * (radius + 15)
            box(f"{name}_Grada{i}", (radius * 0.34, 8.0, 4.0), (px, py, z + 2.0), rim,
                root, rot=(0, 0, a + math.pi / 2), bevel=0.0)
    empty_at(root, f"Jefe_{name}", x, y, z + 2.4, size=1.5)


def v13_gate_square(root, name, x, y, width, height, wall, roof, trim, yaw=0.0):
    """Puerta urbana abierta con dos torres y arco, dimensionada para lectura a distancia."""
    v11_gate(root, name, x, y, width=width, height=height, wall=wall, roof=roof, trim=trim, yaw=yaw)
    for side in (-1, 1):
        px = x - math.sin(yaw) * side * (width * 0.5 + 13)
        py = y + math.cos(yaw) * side * (width * 0.5 + 13)
        v11_dome_tower(root, f"{name}_TorreExterior{side}", px, py, radius=6.0,
                       height=height * 0.72, wall=wall, dome=roof, trim=trim)


def v13_rock_spire(root, name, x, y, radius, height, base_rgb, peak_rgb, seed=0):
    """Espolón rocoso de silueta irregular, con dos planos y una cresta."""
    ico(f"{name}_Masa", radius, (x, y, height * 0.18), base_rgb, root,
        scale=(1.2, 0.92, 0.62), sub=2, smooth=True, rough=0.95)
    cone(f"{name}_Pico", radius * 0.88, 0.0, height, (x + radius * 0.12, y - radius * 0.08, height * 0.48),
         peak_rgb, root, rot=(0.06, -0.11, seed * 0.23), verts=7, rough=0.9)
    cone(f"{name}_Cresta", radius * 0.45, 0.0, height * 0.58,
         (x - radius * 0.42, y + radius * 0.26, height * 0.32), base_rgb,
         root, rot=(-0.05, 0.18, seed * 0.31), verts=6, rough=0.93)


def v13_flagstone_court(root, name, x, y, w, d, stone, trim, z=0.0, rows=7):
    """Patio de piedra con juntas y escalones de borde; detalle funcional, no relleno vegetal."""
    box(f"{name}_Base", (w, d, 1.4), (x, y, z + 0.7), stone, root, bevel=0.0)
    for i in range(1, rows):
        yy = y - d * 0.5 + i * d / rows
        box(f"{name}_JuntaH{i}", (w - 4, 0.45, 0.12), (x, yy, z + 1.43), trim, root, bevel=0.0)
    for side in (-1, 1):
        box(f"{name}_Borde{side}", (2.4, d + 3, 1.8), (x + side * (w / 2), y, z + 1.0), trim, root, bevel=0.0)


def v14_pipe_run(root, name, pts, width, z, metal, highlight):
    """Tubería industrial elevada con soportes y juntas; cada tramo sigue la ruta."""
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        if length < 1.0:
            continue
        yaw = math.atan2(dy, dx)
        mx, my = (a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5
        box(f"{name}_Tramo{i}", (length + 2.0, width, width), (mx, my, z), metal, root,
            rot=(0.0, 0.0, yaw), bevel=0.0, rough=0.38)
        box(f"{name}_Linea{i}", (length + 1.0, max(0.7, width * 0.16), max(0.7, width * 0.16)),
            (mx, my, z + width * 0.32), highlight, root, rot=(0.0, 0.0, yaw), bevel=0.0, glow=0.35)
        support_count = max(1, int(length / 24.0))
        for k in range(support_count + 1):
            t = k / support_count
            px, py = a[0] + dx * t, a[1] + dy * t
            box(f"{name}_Soporte{i}_{k}", (2.4, 2.4, z - 2.0), (px, py, (z - 2.0) * 0.5), metal,
                root, bevel=0.0)
            torus(f"{name}_Junta{i}_{k}", width * 0.62, 0.75,
                  (px, py, z), highlight, root, rot=(0.0, math.pi / 2, yaw), ns=12, nm=5)


def v14_bench_rows(root, name, x, y, rows, span, run, z, wood, trim, yaw=0.0):
    """Gradas de público escalonadas para teatros y arenas, sin masas de relleno."""
    for row in range(rows):
        yy = row * run
        zz = z + row * 1.35
        box(f"{name}_Fila{row}", (span, 5.2, 2.2), (x, y + yy, zz), wood,
            root, rot=(0.0, 0.0, yaw), bevel=0.0)
        box(f"{name}_Frente{row}", (span, 0.9, 0.8), (x, y + yy - 2.2, zz - 0.6), trim,
            root, rot=(0.0, 0.0, yaw), bevel=0.0)


def v14_sign(root, name, x, y, z, width, height, face, frame):
    """Rótulo de zona legible desde arriba con marco y placa de color."""
    box(f"{name}_Marco", (2.4, width + 4.0, height + 4.0), (x, y, z), frame, root, bevel=0.0)
    box(f"{name}_Placa", (1.2, width, height), (x - 1.6, y, z), face, root, bevel=0.0, rough=0.5)
    box(f"{name}_Acento", (1.4, width * 0.66, 1.5), (x - 2.35, y, z + height * 0.28), frame,
        root, bevel=0.0, glow=0.25)


# ======================================================================
# V15 - arquitectura escénica y rutas de exploración (sin relleno genérico)
# ======================================================================

def v15_route(root, name, pts, width, edge, surface, markers=None):
    """Ruta de exploración legible con hitos de piedra en cruces y cambios de dirección."""
    pts = [tuple(p) for p in pts]
    path = smooth(pts, 8) if len(pts) >= 3 else pts
    road(root, path, width, edge, surface)
    if markers:
        for i, (x, y) in enumerate(pts[1:-1:2]):
            for side in (-1, 1):
                px, py = x, y + side * (width * 0.72)
                cyl(f"{name}_Hito{i}_{side}", 1.65, 5.5, (px, py, 2.75), markers, root, verts=10)
                ball(f"{name}_Luz{i}_{side}", 1.0, (px, py, 5.7), markers, root, glow=0.8)
    return path


def v15_dock(root, name, x, y, length, width, yaw, deck, trim, z=0.0, piles=7):
    """Muelle naval con vigas, pilotes, bolardos y defensas; no es una plataforma plana."""
    g = sgroup(root, name, (x, y, z), yaw)
    box(f"{name}_Tablero", (length, width, 4.0), (0, 0, 2.0), deck, g, bevel=0.0, rough=0.86)
    box(f"{name}_VigaCentral", (length - 8, 4.0, 4.5), (0, 0, -0.5), trim, g, bevel=0.0)
    for side in (-1, 1):
        box(f"{name}_Borde{side}", (length, 2.8, 3.2), (0, side * (width * 0.5 - 1.0), 2.0), trim, g, bevel=0.0)
        for i in range(piles):
            px = -length * 0.44 + i * (length * 0.88 / max(1, piles - 1))
            cyl(f"{name}_Pilote{side}_{i}", 2.1, 15.0, (px, side * (width * 0.42), -6.0), V12_STEEL_DARK, g, verts=10)
    for px in (-length * 0.34, length * 0.34):
        for side in (-1, 1):
            cyl(f"{name}_Bolardo{px}_{side}", 2.0, 5.0, (px, side * (width * 0.30), 6.0), trim, g, verts=12)
            torus(f"{name}_Defensa{px}_{side}", 2.8, 0.65, (px, side * (width * 0.30), 3.7), deck, g, ns=16, nm=5)
    return g


def v15_crane(root, name, x, y, span, height, metal, accent, yaw=0.0, z=0.0):
    """Grúa de astillero de gran escala, con pórtico, pasarela, carro y gancho."""
    g = sgroup(root, name, (x, y, z), yaw)
    leg_h = height - 12.0
    for side in (-1, 1):
        sx = side * span * 0.5
        box(f"{name}_Pata{side}", (7.5, 8.5, leg_h), (sx, 0, leg_h * 0.5), metal, g, bevel=0.0)
        box(f"{name}_Pie{side}", (17.0, 18.0, 4.0), (sx, 0, 2.0), accent, g, bevel=0.0)
        box(f"{name}_Diagonal{side}", (5.0, 7.0, height * 0.54), (sx * 0.62, 0, height * 0.36), accent,
            g, rot=(0.0, 0.0, -side * 0.22), bevel=0.0)
    box(f"{name}_VigaSuperior", (span + 20, 10.0, 9.0), (0, 0, height - 5.0), metal, g, bevel=0.0)
    box(f"{name}_Pasarela", (span + 8, 16.0, 2.0), (0, 0, height - 11.0), accent, g, bevel=0.0)
    box(f"{name}_Carro", (20.0, 18.0, 8.0), (0, 0, height - 15.0), metal, g, bevel=0.0)
    box(f"{name}_Cable", (1.7, 1.7, 19.0), (0, 0, height - 28.0), accent, g, bevel=0.0)
    cone(f"{name}_Gancho", 3.4, 0.0, 7.0, (0, 0, height - 40.0), accent, g, verts=8)
    for side in (-1, 1):
        box(f"{name}_Escalera{side}", (3.0, 3.0, height * 0.66),
            (side * span * 0.5, 8.0, height * 0.36), accent, g, bevel=0.0)
    return g


def v15_rotunda(root, name, x, y, radius, wall_h, stone, trim, floor, z=0.0, segments=20, openings=(0, 5, 10, 15)):
    """Recinto circular con puertas abiertas, muro segmentado, balconada y cuatro torres."""
    cyl(f"{name}_Cimiento", radius + 10, 5.0, (x, y, z + 2.5), V12_STEEL_DARK, root, verts=segments * 3)
    cyl(f"{name}_Pavimento", radius - 5, 1.5, (x, y, z + 5.5), floor, root, verts=segments * 3)
    torus(f"{name}_AnilloPiso", radius - 8, 1.5, (x, y, z + 6.5), trim, root, ns=segments * 4, nm=6)
    chord = 2.0 * (radius - 2.0) * math.sin(math.pi / segments)
    for i in range(segments):
        if i in openings:
            continue
        a = i * 2.0 * math.pi / segments
        px, py = x + math.cos(a) * (radius - 2.0), y + math.sin(a) * (radius - 2.0)
        yaw = a + math.pi / 2.0
        box(f"{name}_Muro{i}", (chord + 1.2, 5.0, wall_h),
            (px, py, z + 6.5 + wall_h * 0.5), stone, root, rot=(0.0, 0.0, yaw), bevel=0.0)
        box(f"{name}_Coronacion{i}", (chord + 2.0, 6.5, 2.5),
            (px, py, z + wall_h + 7.0), trim, root, rot=(0.0, 0.0, yaw), bevel=0.0)
    # Las torres se colocan en las esquinas diagonales, nunca delante de las cuatro puertas.
    for i, a in enumerate((math.pi * 0.25, math.pi * 0.75, math.pi * 1.25, math.pi * 1.75)):
        px, py = x + math.cos(a) * (radius + 1.0), y + math.sin(a) * (radius + 1.0)
        cyl(f"{name}_Torre{i}", 6.0, wall_h + 9.0, (px, py, z + (wall_h + 9.0) * 0.5), trim, root, verts=16)
        cone(f"{name}_Techo{i}", 8.0, 0.0, 12.0, (px, py, z + wall_h + 15.0), stone, root, verts=8)
    # Cada abertura tiene tres peldaños radiales que sí alcanzan el pavimento superior.
    for i, a in enumerate((0.0, math.pi * 0.5, math.pi, math.pi * 1.5)):
        for step in range(3):
            dist = radius + 14.0 - step * 5.5
            px, py = x + math.cos(a) * dist, y + math.sin(a) * dist
            box(f"{name}_Escalinata{i}_{step}", (21.0, 16.0, 2.0),
                (px, py, z + 1.1 + step * 2.05), trim,
                root, rot=(0.0, 0.0, a), bevel=0.0)
    return (x, y, radius, z + 6.3)


def v15_channel(root, name, pts, width, wall_h, stone, water_rgb, z=0.0):
    """Canal de mampostería con agua, bordes y contrafuertes; sigue puntos de control."""
    pts = [tuple(p) for p in pts]
    path = smooth(pts, 8) if len(pts) >= 3 else pts
    ribbon(f"{name}_Agua", path, width, z + 1.2, water_rgb, root, thick=0.75, rough=0.16, glow=0.12)
    for idx, (a, b) in enumerate(zip(path, path[1:])):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        if length < 1.0:
            continue
        yaw = math.atan2(dy, dx)
        nx, ny = -dy / length, dx / length
        mx, my = (a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5
        for side in (-1, 1):
            ox, oy = mx + nx * side * (width * 0.5 + 2.0), my + ny * side * (width * 0.5 + 2.0)
            box(f"{name}_Pretil{idx}_{side}", (length + 2.0, 4.0, wall_h),
                (ox, oy, z + wall_h * 0.5), stone, root, rot=(0.0, 0.0, yaw), bevel=0.0)
    for i, (x, y) in enumerate(pts[1:-1:2]):
        cyl(f"{name}_Contrafuerte{i}", 2.4, wall_h + 6.0, (x, y, z + (wall_h + 6.0) * 0.5), stone, root, verts=10)
    return path


def v15_anchor_crest(root, name, x, y, z, scale, shaft, trim):
    """Emblema naval abstracto en forma de ancla; solo señalética monumental."""
    g = sgroup(root, name, (x, y, z), 0.0)
    box(f"{name}_Vara", (3.6 * scale, 3.6 * scale, 30.0 * scale),
        (0.0, 0.0, 18.0 * scale), shaft, g, bevel=0.0)
    box(f"{name}_Travesano", (4.0 * scale, 27.0 * scale, 4.0 * scale),
        (0.0, 0.0, 27.0 * scale), trim, g, bevel=0.0)
    torus(f"{name}_AroSuperior", 7.0 * scale, 1.6 * scale,
          (0.0, 0.0, 37.0 * scale), trim, g, ns=32, nm=7)
    for side in (-1, 1):
        box(f"{name}_Brazo{side}", (4.0 * scale, 22.0 * scale, 4.0 * scale),
            (side * 8.0 * scale, 0.0, 5.0 * scale), shaft,
            g, rot=(0.0, 0.0, side * 0.42), bevel=0.0)
        cone(f"{name}_Punta{side}", 3.2 * scale, 0.0, 8.0 * scale,
             (side * 16.0 * scale, 0.0, 2.0 * scale), trim,
             g, rot=(0.0, side * 0.55, side * 0.42), verts=8)
    return g


def v16_monument_gate(root, name, x, y, width, height, depth, stone, trim, crown, yaw=0.0, z=0.0):
    """Puerta monumental abierta: dos bastiones, dintel, remates y emblema; conserva libre el paso."""
    g = sgroup(root, name, (x, y, z), yaw)
    box(f"{name}_Plinto", (depth + 12.0, width + 24.0, 4.0), (0, 0, 2.0),
        V12_STEEL_DARK, g, bevel=0.0)
    for side in (-1, 1):
        sy = side * width * 0.5
        box(f"{name}_Bastion{side}", (depth, 12.0, height - 8.0),
            (0, sy, (height - 8.0) * 0.5 + 4.0), stone, g, bevel=0.0)
        box(f"{name}_Moldura{side}", (depth + 7.0, 16.0, 3.2),
            (0, sy, height - 2.0), trim, g, bevel=0.0)
        cone(f"{name}_Remate{side}", 7.5, 0.0, 11.0,
             (0, sy, height + 5.0), crown, g, verts=8)
        # Alas cortas en profundidad, sin cerrar la avenida.
        box(f"{name}_AlaMuro{side}", (depth * 1.8, 8.0, height * 0.46),
            (depth * 0.48, side * (width * 0.5 + 11.0), height * 0.23 + 2.0),
            stone, g, bevel=0.0)
    box(f"{name}_Dintel", (depth + 9.0, width + 14.0, 8.0),
        (0, 0, height - 1.5), trim, g, bevel=0.0)
    box(f"{name}_Cresta", (depth + 3.0, 20.0, 13.0),
        (0, 0, height + 9.0), crown, g, bevel=0.0)
    torus(f"{name}_Sello", 6.0, 1.4, (0, 0, height + 17.0), trim, g,
          rot=(math.pi / 2.0, 0.0, 0.0), ns=28, nm=6)
    return g


def punk_island(seed):
    """Punk Hazard: fuego al sudoeste, hielo al nordeste, canal diagonal y PH-006 en la montaña."""
    rng = random.Random(seed)
    root = group("Isla_PunkHazard", (0, 0, 0))
    v12_landmass(root, "PunkHazard", "punk", (72, 72, 82), (83, 83, 98), (58, 52, 64), (29, 25, 34), seed)

    # La división climática es diagonal (NE congelado / SO volcánico), no dos manchas verticales.
    v13_sector_patch(root, "PH_BiomaHielo_NE", "punk", math.pi / 4, (177, 215, 239), seed=seed + 1)
    v13_sector_patch(root, "PH_BiomaFuego_SO", "punk", 5 * math.pi / 4, (93, 61, 58), seed=seed + 2)
    divide = smooth([(-290, 290), (-224, 224), (-150, 150), (-75, 75), (0, 0), (74, -74), (155, -155), (228, -228), (290, -290)], 8)
    ribbon("PH_CanalClimatico", divide, 23, 0.60, V12_WATER, root, thick=0.85, rough=0.14, glow=0.18)
    ribbon("PH_BordeCanalNorte", smooth([(-292, 298), (-175, 193), (-34, 53), (110, -91), (290, -276)], 8),
           3.0, 1.12, V12_ICE_BLUE, root, thick=0.35, rough=0.3)
    ribbon("PH_BordeCanalSur", smooth([(-300, 264), (-184, 145), (-45, 6), (90, -129), (275, -298)], 8),
           3.0, 1.12, V12_LAVA_GOLD, root, thick=0.35, rough=0.22, glow=0.55)
    ground(root, "PH_LagoCentral", 0, 0, 86, V12_WATER, seed + 3,
           sx=1.06, sy=0.94, noise=0.018, rough=0.12, glow=0.12)
    torus("PH_LagoOrillaHielo", 86, 4.0, (0, 0, 0.85), V12_ICE_BLUE, root, ns=88, nm=8, rough=0.2)
    torus("PH_LagoOrillaBasalto", 78, 2.0, (0, 0, 0.98), V12_BASALT, root, ns=80, nm=6, rough=0.35)
    # Tres cruces de piedra conectan ambos lados del canal sin tapar el lago.
    arch_bridge(root, -6, 0, 126, 14, V12_STEEL, yaw=math.pi / 4, rise=7.0, segs=18)
    arch_bridge(root, 112, -118, 78, 12, V12_ICE_BLUE, yaw=math.pi / 4, rise=5.0, segs=14)
    arch_bridge(root, -128, 128, 78, 12, V12_BASALT_LIGHT, yaw=math.pi / 4, rise=5.0, segs=14)

    # Entrada G-5 al noroeste: control de acceso y fortín con patio abierto.
    road(root, smooth([(-414, 0), (-375, 22), (-333, 46), (-290, 71), (-247, 91)], 9),
         19, V12_STEEL_DARK, V12_STEEL)
    v13_gate_square(root, "PH_G5_PuertaNoroeste", -322, 61, 58, 34, V12_STEEL, V12_NAVY, V12_LAVA, yaw=0.42)
    v12_fortress_quarter(root, "PH_G5_FortinControl", -248, 75, 112, 82,
                         V12_STEEL, V12_NAVY, V12_LAVA)
    v13_open_building(root, "PH_G5_OficinaComunicaciones", -235, 155, 72, 42, 22,
                      V12_STEEL, V12_LAVA, V12_STEEL_DARK, front="south", columns=3)
    for i, x in enumerate((-302, -270, -238, -206)):
        box(f"PH_G5_MojonAcceso{i}", (8, 8, 13), (x, 21 + i * 7, 6.5), V12_STEEL_DARK, root)
        ball(f"PH_G5_LuzAcceso{i}", 1.8, (x, 21 + i * 7, 14), V12_LAVA_GOLD, root, glow=0.8)

    # Región helada NE: paredones, glaciares y cuevas de escala monumental.
    for i, data in enumerate(((76, 268, 82, 42), (160, 240, 82, 42), (248, 150, 68, 34),
                              (263, 65, 66, 31), (58, 187, 64, 30))):
        x, y, h, r = data
        v13_rock_spire(root, f"PH_GlacierPeak{i}", x, y, r, h, V12_ICE_BLUE, V12_ICE, seed + i)
        for k in range(3):
            xx = x + (k - 1) * r * 0.40
            cone(f"PH_GlacierShard{i}_{k}", r * 0.14, 0, h * 0.34,
                 (xx, y - r * 0.44, h * 0.18), (238, 249, 255), root,
                 rot=(0.10 * k, -0.14 * (k - 1), 0.23 * k), verts=6, rough=0.12)
    v9_wall_path(root, "PH_GlaciarBarrera", [(24, 178), (67, 250), (156, 306), (246, 275), (314, 211)],
                 height=28, thickness=14, rgb=V12_ICE_BLUE, trim=(240, 250, 255), crenels=False)
    # Cueva de hielo como entrada en una pared, con una galería que se ve desde arriba.
    v13_open_building(root, "PH_CuevaCristal", 54, 236, 78, 48, 25,
                      V12_ICE_BLUE, V12_WHITE, V12_STEEL_DARK, front="south", columns=2)
    for i, (x, y, h) in enumerate(((19, 215, 31), (42, 207, 23), (85, 208, 28), (111, 219, 18))):
        cone(f"PH_CuevaEstalactita{i}", 6.0, 0.0, h, (x, y, h * 0.5), V12_ICE, root, verts=6, rough=0.12)

    # PH-006 en la base de la montaña NE. Los cinco módulos conectados rodean patios y cámaras.
    v11_raised_platform(root, "PH006_MesetaLaboratorio", 204, 139, 155, 25,
                        V12_STEEL_DARK, V12_STEEL)
    lab_group = sgroup(root, "PH006_Conjunto", (57.12, 38.92, 27.0))
    # Compacta el recinto alrededor de su centro para que murallas, módulos y tanques
    # queden dentro de la meseta; no se reduce la escala de la isla ni del resto del hub.
    lab_group.scale = (0.72, 0.72, 1.0)
    v9_wall_path(lab_group, "PH006_Muralla", [(45, 44), (363, 44), (363, 245), (310, 286), (82, 286), (45, 245), (45, 44)],
                 height=17, thickness=7, rgb=V12_STEEL_DARK, trim=V12_ICE_BLUE, crenels=False)
    v13_gate_square(lab_group, "PH006_PuertaExterior", 45, 150, 50, 29,
                    V12_STEEL, V12_NAVY, V12_ICE_BLUE, yaw=math.pi / 2)
    # Tres alas inferiores y dos salas superiores, unidas por pasarelas.
    v9_lab_section(lab_group, "PH006_A", 104, 93, 86, 56, 32, wall=(226, 239, 248), accent=V12_NAVY)
    v9_lab_section(lab_group, "PH006_B", 204, 93, 91, 64, 42, wall=(216, 233, 245), accent=V12_BLUE)
    v9_lab_section(lab_group, "PH006_C", 306, 93, 80, 56, 32, wall=(226, 239, 248), accent=V12_ICE_BLUE)
    v9_lab_section(lab_group, "PH006_D", 144, 218, 91, 59, 35, wall=(219, 235, 246), accent=V12_ICE_BLUE)
    v9_lab_section(lab_group, "PH006_R", 260, 218, 91, 59, 40, wall=(207, 227, 242), accent=V12_NAVY)
    for i, (x0, x1, y) in enumerate(((147, 161, 93), (247, 260, 93), (189, 213, 218), (235, 275, 160))):
        box(f"PH006_Pasarela{i}", (x1 - x0 + 15, 15, 2.4), ((x0 + x1) / 2, y, 3.2), V12_ICE_BLUE, lab_group, bevel=0.0)
    # Cámara central de acceso libre, maquinaria, cápsulas y pasillo técnico.
    v13_open_building(lab_group, "PH006_CamaraCentral", 204, 160, 102, 66, 26,
                      (191, 216, 234), V12_BLUE, (62, 91, 120), front="south", columns=4)
    for i, (x, y) in enumerate(((164, 146), (190, 146), (216, 146), (242, 146),
                                (164, 174), (242, 174))):
        cyl(f"PH006_Capsula{i}", 5.1, 20, (x, y, 15), (127, 188, 219), lab_group, verts=24, rough=0.18)
        torus(f"PH006_CapsulaAro{i}", 5.2, 0.75, (x, y, 24), (233, 248, 255), lab_group, ns=24, nm=5)
    for i in range(5):
        box(f"PH006_Consola{i}", (12, 5, 7), (112 + i * 36, 57, 8), V12_STEEL_DARK, lab_group, bevel=0.0)
        box(f"PH006_Pantalla{i}", (8, 0.7, 4), (112 + i * 36, 54, 9.5), V12_BLUE_LIGHT, lab_group, glow=0.65, bevel=0.0)
    for i, (x, y) in enumerate(((76, 254), (337, 255), (82, 61), (335, 62))):
        cyl(f"PH006_TanqueExterior{i}", 9.0, 26, (x, y, 13), V12_STEEL, lab_group, verts=24, rough=0.32)
        torus(f"PH006_TanqueAro{i}", 9.4, 0.8, (x, y, 25), V12_ICE_BLUE, lab_group, ns=24, nm=5)
    box("PH006_Letrero", (2.5, 64, 20), (89, 265, 26), V12_NAVY, lab_group, bevel=0.0)
    box("PH006_LetreroLuz", (2.8, 42, 2.2), (91, 265, 37), V12_ICE, lab_group, glow=0.6, bevel=0.0)
    empty_at(root, "Entrada_Laboratorio_PH006", 91.68, 146.92, 28)
    for tag, x, y in (("A", 131.99, 105.88), ("B", 204.0, 105.88), ("C", 277.44, 105.88),
                      ("D", 160.8, 195.88), ("R", 244.32, 195.88)):
        empty_at(root, f"Sector_PH006_{tag}", x, y, 28)

    # Puerto natural delante del laboratorio; un canal conecta el embarcadero al lago central.
    ground(root, "PH_PuertoNatural", 245, 285, 26, V12_WATER, seed + 7,
           sx=1.05, sy=0.65, noise=0.02, rough=0.12)
    box("PH_PuertoMuelle", (86, 15, 3.2), (220, 286, 1.6), V12_STEEL, root, bevel=0.0)
    box("PH_PuertoMuelleLateral", (15, 54, 3.2), (183, 255, 1.6), V12_STEEL_DARK, root, bevel=0.0)
    for i in range(8):
        box(f"PH_PuertoPilote{i}", (3, 3, 15), (184 + i * 11, 286, -3), V12_STEEL_DARK, root, bevel=0.0)
    water(root, "PH_RioPuerto", smooth([(245, 264), (225, 228), (202, 195), (176, 158), (126, 112), (72, 64), (32, 29)], 8),
          15, rgb=V12_WATER_LIGHT, glow=0.15)
    ship2(root, 232, 280, math.pi / 2, s=1.8)
    v14_sign(root, "PH_PuertoRotulo", 280, 266, 13, 30, 13, V12_NAVY, V12_ICE_BLUE)

    # Región volcánica SO: cono principal, cráter, tubos de lava y antigua zona industrial.
    ground(root, "PH_CampoBasaltoSO", -180, -150, 155, V12_BASALT, seed + 9,
           sx=1.0, sy=0.95, noise=0.05)
    vx, vy = -215.0, -175.0
    v13_rock_spire(root, "PH_VolcanPrincipal", vx, vy, 88, 184, (53, 43, 48), (73, 52, 49), seed + 10)
    cyl("PH_CalderaAnillo", 54, 12, (vx, vy, 174), V12_BASALT_LIGHT, root, verts=64)
    cyl("PH_CalderaLava", 40, 2.0, (vx, vy, 181), V12_LAVA, root, verts=64, glow=1.55, rough=0.16)
    torus("PH_CalderaBorde", 47, 4.0, (vx, vy, 182.3), V12_LAVA_GOLD, root, ns=64, nm=8, glow=1.35)
    for i, pts in enumerate((([(vx, vy - 48), (-251, -247), (-296, -270), (-340, -224)]),
                             ([(-171, -160), (-126, -190), (-82, -231), (-26, -270)]),
                             ([(-244, -123), (-286, -91), (-330, -62), (-365, -30)]))):
        line = smooth(pts, 8)
        ribbon(f"PH_LavaRio{i}", line, 16 if i == 0 else 12, 0.76, V12_LAVA, root,
               thick=0.8, glow=1.25, rough=0.16)
        ribbon(f"PH_LavaNucleo{i}", line, 4.0, 1.28, V12_LAVA_GOLD, root,
               thick=0.35, glow=1.8, rough=0.16)
    v13_open_building(root, "PH_PlantaGeotermica", -107, -282, 88, 61, 26,
                      V12_BASALT_LIGHT, V12_LAVA, V12_STEEL_DARK, front="south", columns=3)
    v14_pipe_run(root, "PH_TuberiaGeotermica", [(vx, vy), (-180, -215), (-145, -253), (-107, -282)],
                 8.5, 15.0, V12_STEEL_DARK, V12_LAVA_GOLD)
    # Estación de medición térmica: un edificio de servicio concreto entre el lago y la planta.
    v13_open_building(root, "PH_EstacionMedicionTermica", -54, -154, 72, 48, 22,
                      V12_BASALT_LIGHT, V12_LAVA_GOLD, V12_STEEL_DARK, front="south", columns=3)
    v13_flagstone_court(root, "PH_PatioInstrumentacion", -54, -211, 92, 38,
                        V12_BASALT, V12_LAVA_GOLD, z=0.2, rows=4)
    for i, (x, y) in enumerate(((-94, -250), (-130, -250), (-166, -250))):
        cyl(f"PH_Conducto{i}", 3.0, 68, (x, y, 20), V12_STEEL_DARK, root,
            rot=(math.pi / 2, 0, 0), verts=16)
        torus(f"PH_ConductoAro{i}", 3.4, 0.65, (x, y - 31, 20), V12_LAVA, root, ns=20, nm=5)
    # Pluma de gas estilizada: formas traslúcidas de lectura ambiental, no árboles ni edificios de relleno.
    for i, (x, y, r, z) in enumerate(((-300, -125, 28, 45), (-278, -101, 34, 61), (-250, -116, 25, 83))):
        ball(f"PH_NubeGas{i}", r, (x, y, z), (153, 111, 165), root,
             scale=(1.0, 0.78, 1.6), glow=0.18, rough=0.35)
    v13_boss_arena(root, "Arena_Punk_Hielo", 310, 72, 45, 1.0,
                   (170, 207, 230), V12_ICE_BLUE, V12_WHITE, seed + 11)
    v13_boss_arena(root, "Arena_Punk_Magma", -304, -157, 43, 1.0,
                   (79, 58, 62), V12_LAVA, V12_LAVA_GOLD, seed + 12)
    for tag, x, y, rgb, z in (("Punk_G5", -248, 75, V12_LAVA, 0.7),
                              ("Punk_PH006", 204, 139, V12_BLUE, 29.8),
                              ("Punk_Puerto", 245, 285, V12_WATER_LIGHT, 0.8),
                              ("Punk_Lago", 0, 0, V12_WATER, 1.2),
                              ("Punk_Caldera", vx, vy, V12_LAVA_GOLD, 183.5)):
        v10_spawn_zone(root, tag, x, y, rgb, z=z, n=4, r=17, rng=rng)
    empty_at(root, "Entrada_PunkHazard", -408, 0, 0.6)
    empty_at(root, "Jefe_PunkHazard_Hielo", 310, 72, 3.5)
    empty_at(root, "Jefe_PunkHazard_Magma", -304, -157, 3.5)
    # V15: complejo de contención de Smiley en el cuadrante sudeste.
    # Es un hito industrial jugable, no una zona rellenada con objetos pequeños.
    v15_route(root, "PH_RutaLaboratorioEste",
              [(88, 18), (132, 72), (174, 105), (204, 139)], 15,
              V12_STEEL_DARK, V12_STEEL, markers=V12_ICE_BLUE)
    v15_route(root, "PH_RutaCampoSmiley",
              [(76, -45), (128, -84), (182, -124), (220, -158)], 15,
              V12_BASALT, V12_STEEL, markers=V12_LAVA_GOLD)
    # Reactor criogénico visible en la entrada de la cueva de cristal.
    cyl("PH_Criocamara_ReactorBase", 17, 4, (54, 236, 3.2), V12_STEEL_DARK, root, verts=40)
    cyl("PH_Criocamara_Reactor", 11, 25, (54, 236, 16.8), V12_ICE_BLUE, root, verts=32, rough=0.16)
    ball("PH_Criocamara_Nucleo", 7.5, (54, 236, 31), V12_ICE, root, glow=0.85, rough=0.12)
    for i in range(3):
        torus(f"PH_Criocamara_Anillo{i}", 15.0 - i * 2.2, 0.85,
              (54, 236, 17.0 + i * 7.0), V12_WHITE, root,
              rot=(0.12 * i, 0.0, 0.28 * i), ns=36, nm=6)
    for i, a in enumerate((0.0, math.pi * 0.5, math.pi, math.pi * 1.5)):
        px, py = 54 + math.cos(a) * 28, 236 + math.sin(a) * 28
        cyl(f"PH_Criocamara_Pilar{i}", 3.0, 19, (px, py, 9.5), V12_STEEL, root, verts=12)
        ball(f"PH_Criocamara_Luz{i}", 1.7, (px, py, 20), V12_ICE, root, glow=1.0)

    smiley_x, smiley_y = 247.0, -190.0
    v15_rotunda(root, "PH_Smiley_RecintoContencion", smiley_x, smiley_y, 67, 25,
                V12_STEEL_DARK, V12_LAVA_GOLD, (67, 91, 83), z=0.2,
                segments=24, openings=(0, 6, 12, 18))
    cyl("PH_Smiley_PozaContencion", 27, 1.8, (smiley_x, smiley_y, 7.2), (104, 170, 125), root,
        verts=64, rough=0.18, glow=0.25)
    torus("PH_Smiley_AroPoza", 28, 2.0, (smiley_x, smiley_y, 8.3), V12_LAVA_GOLD, root,
          ns=64, nm=8, glow=0.55)
    # Núcleo de gas estilizado, contenido dentro del recinto circular.
    ball("PH_Smiley_Nucleo", 15, (smiley_x, smiley_y, 29), (151, 185, 143), root,
         scale=(1.0, 0.92, 1.18), rough=0.28, glow=0.25)
    for i, (x, y) in enumerate(((205, -190), (289, -190), (247, -232), (247, -148))):
        cyl(f"PH_Smiley_Tanque{i}", 7.0, 22, (x, y, 18), V12_STEEL, root, verts=24, rough=0.34)
        torus(f"PH_Smiley_TanqueAro{i}", 7.5, 0.8, (x, y, 29), V12_ICE_BLUE, root, ns=24, nm=5)
        box(f"PH_Smiley_Consola{i}", (12, 7, 7), (x, y - 12, 10), V12_STEEL_DARK, root, bevel=0.0)
    for i, (x, y, r, h) in enumerate(((190, -236, 16, 40), (302, -228, 19, 50), (302, -150, 13, 36))):
        cyl(f"PH_Smiley_TorreGas{i}", 5.0, h, (x, y, h * 0.5), V12_STEEL_DARK, root, verts=12)
        ball(f"PH_Smiley_GasLuz{i}", 3.0, (x, y, h + 2), V12_LAVA_GOLD, root, glow=1.0)
        ball(f"PH_Smiley_Vapor{i}", r, (x, y, h + 21), (142, 171, 151), root,
             scale=(1.0, 0.85, 1.55), rough=0.4, glow=0.15)
    # Tubería perimetral: enlaza laboratorio, estación térmica y contención sin cruzar el lago.
    v14_pipe_run(root, "PH_TuberiaContencion", [(284, 132), (344, 68), (354, -18), (323, -105), (278, -158)],
                 7.0, 16.0, V12_STEEL_DARK, V12_LAVA_GOLD)
    v10_spawn_zone(root, "Punk_Smiley_Contencion", smiley_x, smiley_y, V12_LAVA_GOLD,
                   z=9.8, n=4, r=21, rng=rng)
    # V16: esclusa industrial de doble marco en el acceso al recinto de Smiley.
    smiley_yaw = math.atan2(-34.0, 46.0)
    v16_monument_gate(root, "PH_Smiley_Esclusa", 181, -122, 76, 43, 18,
                      V12_STEEL_DARK, V12_ICE_BLUE, V12_LAVA_GOLD, yaw=smiley_yaw)
    v15_route(root, "PH_RutaInteriorSmiley", [(204, -139), (220, -158), (235, -176), (247, -190)],
              13, V12_STEEL_DARK, V12_STEEL, markers=V12_LAVA_GOLD)
    # Pasarela de observación sobre el canal: enlaza la cueva con la meseta de PH-006.
    v15_route(root, "PH_RutaObservacionCanal", [(82, 205), (116, 188), (147, 164), (177, 144)],
              12, V12_STEEL, V12_ICE, markers=V12_ICE_BLUE)
    empty_at(root, "Entrada_Smiley_Contencion", 180, -122, 0.8)
    empty_at(root, "Jefe_Punk_Smiley", smiley_x, smiley_y, 10.0, size=1.8)
    empty_at(root, "Entrada_CuevaCristal", 54, 196, 0.8)

    return root


# ----------------------------------------------------------------------
# ALABASTA: desierto de llegada -> cinco escalinatas -> ciudad completa en
# una meseta rocosa. Los barrios ocupan el vacío sin repetir casas al azar.
# ----------------------------------------------------------------------
def alabasta_island(seed):
    """Alabasta: desierto de llegada y Alubarna organizada en cuatro bloques alrededor del palacio."""
    rng = random.Random(seed)
    root = group("Isla_Alabasta", (0, 0, 0))
    v12_landmass(root, "Alabasta", "alabasta", (235, 203, 143), (216, 172, 115), (164, 114, 77), (118, 76, 49), seed)

    # Llegada del oeste: garganta, arcos de roca, caravanas, pozo y puesto de descanso.
    ground(root, "Alabasta_ValleEntrada", -280, -12, 153, (229, 194, 129), seed + 2,
           sx=1.12, sy=0.92, noise=0.035)
    v15_route(root, "Alabasta_RutaReal", [(-414, 0), (-374, -8), (-333, -1), (-294, 10),
              (-254, 21), (-215, 26), (-174, 28), (-130, 23)], 24,
              V12_SAND_DARK, V12_SAND_LIGHT, markers=V12_GOLD)
    v9_wall_path(root, "Alabasta_GargantaNorte", [(-395, 45), (-365, 102), (-316, 151), (-254, 169), (-204, 143)],
                 height=37, thickness=19, rgb=(179, 127, 79), trim=V12_SAND, crenels=False)
    v9_wall_path(root, "Alabasta_GargantaSur", [(-395, -45), (-364, -102), (-317, -147), (-260, -165), (-204, -139)],
                 height=32, thickness=18, rgb=(152, 103, 70), trim=V12_SAND_DARK, crenels=False)
    # Dos arcos de roca y tres dunas grandes dan una silueta desértica sin llenar con objetos pequeños.
    for i, (x, y, r) in enumerate(((-325, 145, 30), (-305, -150, 34), (-221, 175, 35))):
        ico(f"Alabasta_MesaRocosa{i}", r, (x, y, 0.2), V12_SAND_DARK, root,
            scale=(1.55, 0.7, 0.35), sub=2, smooth=True, rough=0.95)
    arch("Alabasta_ArcoCaravanero", (-306, 33, 0), math.pi / 2, V12_GOLD)
    # Puesto de guardia y explanada caravanera que ocupan el tramo inicial del camino.
    v13_open_building(root, "Alabasta_PuestoGuardiaOeste", -183, 111, 68, 46, 22,
                      V12_SAND_LIGHT, V12_BLUE, V12_SAND_DARK, front="south", columns=3)
    v13_flagstone_court(root, "Alabasta_ExplanadaCaravanas", -266, 21, 86, 54,
                        V12_SAND_LIGHT, V12_GOLD, z=0.2, rows=5)
    for i, (x, y) in enumerate(((-374, 28), (-374, -28))):
        box(f"Alabasta_PilonEntrada{i}", (8, 8, 34), (x, y, 17), V12_SAND_DARK, root, bevel=0.0)
        cone(f"Alabasta_PuntaEntrada{i}", 7.0, 0.0, 12, (x, y, 40), V12_GOLD, root, verts=4)
    cyl("Caravana_PozoBase", 15, 3, (-310, -70, 1.5), V12_SAND_DARK, root, verts=32)
    torus("Caravana_PozoAro", 14, 1.3, (-310, -70, 3.1), V12_GOLD, root, ns=32, nm=6)
    cyl("Caravana_Agua", 10, 0.5, (-310, -70, 3.2), V12_WATER, root, verts=32, rough=0.15)
    tent(root, -360, -80, 0.2, V12_RED, s=2.0)
    tent(root, -340, -23, 0.8, V12_BLUE, s=1.9)
    tent(root, -258, -93, 1.4, V12_GOLD, s=1.8)
    camel2(root, -278, -125, 0.0, s=2.0)
    v13_open_building(root, "Caravana_Posada", -225, -83, 78, 48, 22,
                      V12_SAND_LIGHT, V12_RED, V12_SAND_DARK, front="south", columns=3)
    v14_sign(root, "Alabasta_RotuloCaravanas", -205, -42, 18, 38, 14, V12_BLUE, V12_GOLD)
    v14_pipe_run(root, "Alabasta_AcueductoEntrada",
                 [(-310, -70), (-281, -43), (-248, -18), (-218, 9)],
                 5.0, 8.0, V12_SAND_DARK, V12_WATER)

    # Alubarna: meseta a altura moderada, muralla octogonal, cuatro puertas y escalinatas alineadas.
    city_x, city_y = 78.0, 18.0
    city_radius = 229.0
    city_height = 43.0
    v11_raised_platform(root, "Alubarna_Meseta", city_x, city_y, city_radius, city_height,
                        (169, 116, 76), (239, 217, 177))
    city = sgroup(root, "Alubarna_Ciudad", (0, 0, city_height + 2.7))
    ground(city, "Alubarna_Suelo", city_x, city_y, city_radius - 15, V12_SAND_LIGHT, seed + 3, noise=0.012)
    gate_angles = (math.pi, math.pi / 2, 0.0, -math.pi / 2)
    for i, a in enumerate(gate_angles):
        a0, a1 = a + 0.16, a + math.pi / 2 - 0.16
        pts = v9_arc_points(city_x, city_y, city_radius - 16, a0, a1, 22)
        v9_wall_path(city, f"Alubarna_MurallaSector{i}", pts, height=23, thickness=9,
                     rgb=(232, 210, 170), trim=V12_SAND_DARK, crenels=True, crenel_step=9)
        gx, gy = city_x + math.cos(a) * (city_radius - 16), city_y + math.sin(a) * (city_radius - 16)
        v13_gate_square(city, f"Alubarna_Puerta{i + 1}", gx, gy, 52, 33,
                        V12_SAND_LIGHT, V12_BLUE, V12_GOLD, yaw=a)
        sx, sy = city_x + math.cos(a) * 292, city_y + math.sin(a) * 292
        v9_stair_flight(root, f"Alubarna_Escalinata{i + 1}", sx, sy, a + math.pi,
                        steps=17, run=5.0, rise=2.75, width=31, stone=V12_SAND_LIGHT, rail=V12_GOLD)

    # Ejes urbanos entre las cuatro manzanas; no se usan casas aleatorias para llenar el terreno.
    main_routes = [
        [(city_x - 204, city_y), (city_x - 130, city_y), (city_x - 62, city_y), (city_x, city_y)],
        [(city_x, city_y), (city_x + 60, city_y), (city_x + 130, city_y), (city_x + 203, city_y)],
        [(city_x, city_y + 202), (city_x, city_y + 130), (city_x, city_y + 65), (city_x, city_y)],
        [(city_x, city_y), (city_x, city_y - 65), (city_x, city_y - 130), (city_x, city_y - 202)],
    ]
    for i, pts in enumerate(main_routes):
        road(city, pts, 16, V12_SAND_DARK, (255, 242, 210))
    torus("Alubarna_AnilloCentral", 72, 2.2, (city_x, city_y, 1.8), V12_GOLD, city, ns=80, nm=6)

    # Palacio Real centrado: patios escalonados, cuatro pabellones de esquina y cúpula azul.
    px, py = city_x, city_y + 12
    box("Alubarna_Palacio_Plataforma0", (148, 128, 7), (px, py, 4), V12_SAND_DARK, city, bevel=0.0)
    box("Alubarna_Palacio_Plataforma1", (132, 112, 5), (px, py, 10), V12_SAND_LIGHT, city, bevel=0.0)
    v9_wall_path(city, "Alubarna_Palacio_Muralla", [(px - 65, py - 52), (px + 65, py - 52),
        (px + 65, py + 52), (px - 65, py + 52), (px - 65, py - 52)], height=20, thickness=6,
        rgb=V12_SAND_LIGHT, trim=V12_GOLD, crenels=False)
    for side in (-1, 1):
        box(f"Alubarna_Palacio_Ala{side}", (38, 90, 39), (px + side * 46, py, 31), V12_SAND_LIGHT, city)
        box(f"Alubarna_Palacio_Alero{side}", (45, 97, 3), (px + side * 46, py, 52), V12_BLUE, city, bevel=0.0)
    box("Alubarna_PalacioCuerpo", (82, 92, 53), (px, py, 37), (249, 240, 220), city)
    box("Alubarna_PalacioFachada", (89, 4, 54), (px, py - 48, 38), V12_SAND_LIGHT, city, bevel=0.0)
    box("Alubarna_PalacioPuerta", (17, 1, 24), (px, py - 51, 17), (70, 45, 32), city, bevel=0.0)
    v11_columns(city, "Alubarna_PalacioColumnas", px - 35, px + 35, py - 53, 9, 36,
                V12_SAND_DARK, V12_GOLD, radius=1.7)
    cyl("Alubarna_PalacioCupulaBase", 40, 8, (px, py, 66), V12_SAND_DARK, city, verts=48)
    ball("Alubarna_PalacioCupula", 43, (px, py, 96), V12_BLUE, city, scale=(1.0, 1.0, 0.78), rough=0.34)
    cone("Alubarna_PalacioAguja", 2.6, 0, 20, (px, py, 126), V12_GOLD, city, verts=8)
    for sx, sy in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        v11_dome_tower(city, "Alubarna_PalacioTorre", px + sx * 61, py + sy * 47,
                       radius=11.5, height=33, wall=V12_SAND_LIGHT, dome=V12_BLUE, trim=V12_GOLD)

    # La Torre del Reloj y la plaza se sitúan al sur del palacio, como hito público separado.
    plaza_x, plaza_y = city_x, city_y - 91
    cyl("Alubarna_PlazaReloj", 51, 2.0, (plaza_x, plaza_y, 1.7), (255, 240, 204), city, verts=72)
    torus("Alubarna_PlazaRelojBorde", 48, 1.4, (plaza_x, plaza_y, 2.9), V12_GOLD, city, ns=72, nm=6)
    cyl("Alubarna_Fuente", 12, 2.4, (plaza_x, plaza_y, 3.7), V12_WATER, city, verts=32, rough=0.15)
    v9_clocktower(city, plaza_x + 45, plaza_y - 8, scale=1.55,
                  wall=V12_SAND_LIGHT, roof=V12_BLUE, trim=V12_GOLD)
    v13_flagstone_court(city, "Alubarna_PatioPalacio", city_x, city_y + 91, 116, 48,
                        V12_SAND_LIGHT, V12_GOLD, z=0.3, rows=6)

    # Cuatro bloques canónicos, cada uno con un uso reconocible y una plaza secundaria.
    # Norte: Parlamento de Medi y patio administrativo.
    v13_open_building(city, "Alubarna_BloqueNorte_ParlamentoMedi", city_x, city_y + 159,
                      112, 63, 31, V12_SAND_LIGHT, V12_BLUE, V12_SAND_DARK, columns=5)
    cyl("Alubarna_Parlamento_Dais", 13, 2.0, (city_x, city_y + 147, 6.0), V12_BLUE, city, verts=32)
    for i in range(5):
        box(f"Alubarna_ParlamentoBanco{i}", (19, 4, 2.4),
            (city_x - 39 + i * 19.5, city_y + 172, 6.2), V12_SAND_DARK, city, bevel=0.0)
    v13_flagstone_court(city, "Alubarna_BloqueNorte_Plaza", city_x - 65, city_y + 154,
                        42, 66, V12_SAND, V12_GOLD, z=0.2, rows=5)
    # Este: Polka Street, mercado lineal y baños públicos.
    v13_open_building(city, "Alubarna_BloqueEste_Banos", city_x + 157, city_y + 49,
                      88, 65, 26, V12_SAND_LIGHT, V12_BLUE, V12_SAND_DARK, front="west", columns=4)
    for i, (x, y, r) in enumerate(((city_x + 143, city_y + 40, 13),
                                  (city_x + 174, city_y + 40, 12),
                                  (city_x + 143, city_y + 64, 10))):
        cyl(f"Alubarna_Banos_Piscina{i}", r, 1.2, (x, y, 5.8), V12_WATER, city, verts=28, rough=0.12)
        torus(f"Alubarna_Banos_Aro{i}", r + 1.2, 0.8, (x, y, 6.5), V12_GOLD, city, ns=28, nm=5)
    for i in range(6):
        stall(f"Alubarna_PolkaPuesto{i}", (city_x + 128 + (i % 2) * 49, city_y - 40 - (i // 2) * 28, 0.2),
              math.pi / 2)
    v13_flagstone_court(city, "Alubarna_PolkaPlaza", city_x + 155, city_y - 107,
                        74, 45, V12_SAND_LIGHT, V12_RED, z=0.2, rows=4)
    # Sur: calle popular y patio de la guardia real.
    v13_open_building(city, "Alubarna_BloqueSur_CuartelReal", city_x - 6, city_y - 163,
                      106, 66, 27, V12_SAND, V12_NAVY, V12_SAND_DARK, columns=4)
    for i in range(4):
        box(f"Alubarna_Guardia_Banco{i}", (15, 5, 2.0),
            (city_x - 39 + i * 25, city_y - 170, 6.0), V12_NAVY, city, bevel=0.0)
        box(f"Alubarna_Guardia_Estandarte{i}", (1.0, 4.5, 14),
            (city_x - 43 + i * 28, city_y - 188, 12), V12_BLUE, city, bevel=0.0)
    v13_boss_arena(city, "Arena_Alubarna_Rebeldes", city_x + 105, city_y - 159,
                   34, 0.5, (217, 188, 143), V12_GOLD, V12_RED, seed + 4, stands=False)
    # Oeste: bazar cubierto y zona de artesanos.
    v13_open_building(city, "Alubarna_BloqueOeste_Bazar", city_x - 158, city_y + 13,
                      94, 72, 28, V12_SAND_LIGHT, V12_RED, V12_SAND_DARK, columns=4)
    v10_columned_court(city, "Alubarna_BloqueOeste_Artesanos", city_x - 155, city_y - 99,
                       78, 50, columns=6, stone=V12_SAND_LIGHT, trim=V12_GOLD)

    # Cisterna y canales de agua que alimentan plaza y baños.
    for i, (x, y) in enumerate(((city_x - 166, city_y + 173), (city_x + 167, city_y + 167),
                                (city_x + 174, city_y - 170), (city_x - 164, city_y - 169))):
        cyl(f"Alubarna_Cisterna{i}", 12, 2, (x, y, 1.2), V12_SAND_DARK, city, verts=28)
        cyl(f"Alubarna_CisternaAgua{i}", 9.5, 0.5, (x, y, 2.5), V12_WATER, city, verts=28, rough=0.15)
        torus(f"Alubarna_CisternaAro{i}", 11.5, 0.7, (x, y, 2.9), V12_GOLD, city, ns=28, nm=5)
    water(root, "Alabasta_AcequiaEntrada", smooth([(-225, 45), (-180, 34), (-131, 18), (-70, -5), (-20, -40)], 8),
          9, rgb=V12_WATER, glow=0.1)

    # Oasis de Yuba y Tumba Real exteriores, conectados por una calzada de losas.
    ground(root, "Yuba_OasisPrado", -224, -250, 62, (119, 170, 105), seed + 7,
           sx=1.22, sy=0.82, noise=0.035)
    ground(root, "Yuba_OasisAgua", -224, -250, 41, V12_WATER, seed + 8,
           sx=1.2, sy=0.78, noise=0.025, rough=0.13)
    for i, (x, y) in enumerate(((-266, -242), (-236, -210), (-187, -247), (-219, -289))):
        palm2(root, x, y, rng)
    v13_open_building(root, "Yuba_PosadaOasis", -131, -294, 72, 48, 21,
                      V12_SAND, V12_GOLD, V12_SAND_DARK, columns=3)
    v12_fortress_quarter(root, "Alabasta_TumbaReyes", 238, -242, 88, 60,
                         V12_SAND, V12_SAND_DARK, V12_GOLD)
    for i in range(8):
        x = 200 + i * 11
        cyl(f"Tumba_Columna{i}", 2.5, 28, (x, -279, 14), V12_SAND_LIGHT, root, verts=12)
        box(f"Tumba_Capitel{i}", (6, 6, 2), (x, -279, 29), V12_GOLD, root, bevel=0.0)
    v13_boss_arena(root, "Arena_Alabasta_Desierto", 330, 116, 42, 1.0,
                   (221, 190, 143), V12_GOLD, V12_RED, seed + 9, stands=False)
    v10_spawn_zone(root, "Alabasta_Alubarna", city_x, city_y, V12_GOLD, z=city_height + 5.2, n=4, r=18, rng=rng)
    v10_spawn_zone(root, "Alabasta_Yuba", -224, -250, V12_BLUE, z=0.8, n=4, r=16, rng=rng)
    empty_at(root, "Entrada_Alabasta", -408, 0, 0.6)
    empty_at(root, "Entrada_Alubarna", city_x - 210, city_y, city_height + 3.0)
    empty_at(root, "Entrada_TumbaReyes", 238, -242, 0.6)
    # V15: aproximación real a Alubarna, con guardianes monumentales y agua conducida.
    sphinx(root, -236, 62, 0.0, s=2.0)
    sphinx(root, -236, -20, 0.0, s=2.0)
    for i, (x, y, h) in enumerate(((-195, 106, 34), (-164, 103, 26), (-195, -104, 30), (-164, -101, 24))):
        box(f"Alabasta_Entrada_Obelisco{i}", (5.0, 5.0, h), (x, y, h * 0.5), V12_SAND_DARK, root, bevel=0.0)
        cone(f"Alabasta_Entrada_ObeliscoPunta{i}", 4.0, 0.0, 8.0, (x, y, h + 4), V12_GOLD, root, verts=4)
    # Acequia de mampostería desde Yuba hasta la garganta occidental de la capital.
    v15_channel(root, "Alabasta_AcequiaReal", [(-224, -250), (-260, -190), (-292, -124),
                  (-310, -70), (-276, -37), (-226, -10), (-174, 11), (-133, 18)],
                8.0, 4.8, V12_SAND_DARK, V12_WATER, z=0.3)
    arch_bridge(root, -191, 8, 34, 12, V12_GOLD, yaw=math.pi / 2, rise=3.0, segs=10)
    # Depósito de agua y terraza de llegada: zona de transición antes de la gran escalinata.
    v15_rotunda(root, "Alabasta_CisternaEntrada", -113, 264, 31, 16,
                V12_SAND_DARK, V12_GOLD, V12_SAND_LIGHT, z=0.2,
                segments=16, openings=(0, 4, 8, 12))
    cyl("Alabasta_CisternaEntrada_Agua", 20, 1.0, (-113, 264, 8.2), V12_WATER, root,
        verts=48, rough=0.14)
    torus("Alabasta_CisternaEntrada_Aro", 22, 1.2, (-113, 264, 8.9), V12_GOLD, root, ns=48, nm=6)
    # Colosseum de la frontera oriental: recinto cerrado con puertas y gradas alrededor de una arena propia.
    col_x, col_y = 302.0, -151.0
    v15_rotunda(root, "Alabasta_ColiseoReal", col_x, col_y, 58, 24,
                V12_SAND_DARK, V12_GOLD, V12_SAND_LIGHT, z=0.3,
                segments=28, openings=(0, 7, 14, 21))
    v13_boss_arena(root, "Arena_Alabasta_Coliseo", col_x, col_y, 39, 6.8,
                   V12_SAND_LIGHT, V12_GOLD, V12_RED, seed + 22, stands=False)
    for side in (-1, 1):
        v14_bench_rows(root, f"Alabasta_Coliseo_Grada{side}", col_x, col_y + side * 42,
                       rows=4, span=66, run=5.0, z=8.0, wood=V12_SAND_DARK, trim=V12_GOLD,
                       yaw=0.0)
    for i, a in enumerate((0.0, math.pi * 0.5, math.pi, math.pi * 1.5)):
        px, py = col_x + math.cos(a) * 80, col_y + math.sin(a) * 80
        banner(root, px, py, V12_BLUE, h=22, w=5, trim=V12_GOLD, yaw=a)
    v15_route(root, "Alabasta_RutaColiseo", [(267, -75), (286, -105), (302, -151)], 14,
              V12_SAND_DARK, V12_SAND_LIGHT, markers=V12_GOLD)
    v10_spawn_zone(root, "Alabasta_Coliseo", col_x, col_y, V12_GOLD, z=9.3, n=4, r=19, rng=rng)
    empty_at(root, "Entrada_ColiseoAlabasta", col_x, col_y - 54, 0.8)
    empty_at(root, "Jefe_ColiseoAlabasta", col_x, col_y, 10.0, size=1.6)
    # V16: puerta ceremonial en el último tramo de la ruta del desierto.
    v16_monument_gate(root, "Alabasta_PuertaGranAlubarna", -194, 18, 88, 47, 19,
                      V12_SAND_LIGHT, V12_GOLD, V12_BLUE, yaw=0.0)
    # Calzada elevada que comunica Alubarna con la Tumba de los Reyes, sin cruzar el oasis.
    v15_route(root, "Alabasta_CalzadaTumba", [(160, -165), (190, -190), (215, -213), (238, -220)],
              15, V12_SAND_DARK, V12_SAND_LIGHT, markers=V12_GOLD)
    v16_monument_gate(root, "Alabasta_PuertaTumba", 238, -194, 78, 42, 18,
                      V12_SAND_DARK, V12_GOLD, V12_SAND_LIGHT, yaw=math.pi / 2.0)
    # Patio de orientación en la salida este de la ciudad: cuatro pilonos grandes, sin casas de relleno.
    for i, (x, y) in enumerate(((284, -112), (320, -112), (284, -151), (320, -151))):
        box(f"Alabasta_Coliseo_Pilono{i}", (7.0, 7.0, 22.0), (x, y, 11.0), V12_SAND_DARK, root, bevel=0.0)
        cone(f"Alabasta_Coliseo_PilonoPunta{i}", 5.0, 0.0, 8.0, (x, y, 26.0), V12_GOLD, root, verts=4)

    return root


# ----------------------------------------------------------------------
# MARINEFORD: isla en media luna, bahía delante de Oris Plaza y HQ detrás.
# La pared de la bahía mira al mar y el acceso por puente queda en su portón.
# ----------------------------------------------------------------------
def marineford_island(seed):
    """Marineford: media luna portuaria, bahía amurallada, Oris Plaza y cuartel en la retaguardia."""
    rng = random.Random(seed)
    root = group("Isla_Marineford", (0, 0, 0))
    v12_landmass(root, "Marineford", "marineford", (192, 201, 214), (151, 165, 186),
                 (101, 116, 140), (45, 55, 75), seed)

    # Bahía profunda abierta al oeste; la costa ya no es un disco completo con agua encima.
    ground(root, "Marine_BahiaInterior", -274, 0, 165, V12_WATER, seed + 1,
           sx=1.0, sy=1.16, noise=0.012, rough=0.11, glow=0.12)
    ground(root, "Marine_BocaBahia", -374, 0, 86, (66, 171, 209), seed + 2,
           sx=1.12, sy=0.9, noise=0.012, rough=0.1)
    torus("Marine_BordeAgua", 157, 3.4, (-274, 0, 0.8), V12_WATER_LIGHT, root,
          ns=112, nm=8, rough=0.15).scale = (1.0, 1.16, 1.0)
    # Espigón desde el puente hasta el paso del muro; el camino no acaba en el agua.
    box("Marine_EspigonEntrada", (286, 28, 4), (-273, 0, 1.8), V12_STEEL, root, bevel=0.0)
    for i in range(18):
        xx = -414 + i * 15.0
        for sy in (-1, 1):
            cyl(f"Marine_EspigonPilar{i}_{sy}", 2.1, 16, (xx, sy * 11, -5), V12_STEEL_DARK, root, verts=8)

    # Encircling Wall: arco interior este de la bahía con una puerta central hacia Oris.
    bay_cx, bay_cy, bay_r = -274.0, 0.0, 158.0
    upper = v9_arc_points(bay_cx, bay_cy, bay_r, -math.pi / 2, -0.12, 38)
    lower = v9_arc_points(bay_cx, bay_cy, bay_r, 0.12, math.pi / 2, 38)
    v9_wall_path(root, "Marine_MuroEnvolventeN", upper, height=47, thickness=15,
                 rgb=V12_STEEL_DARK, trim=V12_STEEL, crenels=True, crenel_step=7)
    v9_wall_path(root, "Marine_MuroEnvolventeS", lower, height=47, thickness=15,
                 rgb=V12_STEEL_DARK, trim=V12_STEEL, crenels=True, crenel_step=7)
    v13_gate_square(root, "Marine_PuertaMuroInterior", bay_cx + bay_r, 0, 78, 41,
                    V12_WHITE, V12_NAVY, V12_GOLD, yaw=0.0)
    # Bastiones y torres de vigilancia siguen el arco en vez de dispersarse por el terreno.
    for i, a in enumerate((-1.42, -1.08, -0.74, -0.38, 0.38, 0.74, 1.08, 1.42)):
        tx, ty = bay_cx + math.cos(a) * (bay_r + 4), math.sin(a) * (bay_r + 4)
        v11_turret(root, f"Marine_BastionBahia{i}", tx, ty, h=32, stone=V12_STEEL_DARK, trim=V12_GOLD)
        box(f"Marine_BateriaMuro{i}", (22, 12, 3), (tx, ty, 47), V12_STEEL, root, bevel=0.0)

    # Dársenas y flota dentro de la bahía: barcos y muelles como referencias de escala.
    for i, (x, y, length) in enumerate(((-320, 94, 120), (-320, -94, 120), (-246, 0, 92), (-365, 0, 74))):
        box(f"Marine_Muelle{i}", (length, 18, 3.2), (x, y, 1.6), V12_STEEL, root, bevel=0.0)
        for k in range(8):
            xx = x - length * 0.42 + k * length * 0.12
            cyl(f"Marine_MuellePilote{i}_{k}", 1.7, 13, (xx, y, -3), V12_STEEL_DARK, root, verts=8)
    ship2(root, -347, 128, math.pi / 2, s=2.8)
    ship2(root, -348, -130, math.pi / 2, s=2.8)
    ship2(root, -246, 56, math.pi / 2, s=2.4)
    ship2(root, -245, -58, math.pi / 2, s=2.4)

    # Avenida recta: puerta de bahía -> Plaza Oris -> cadalso -> cuartel general.
    avenue = smooth([(-414, 0), (-366, 0), (-325, 0), (-274, 0), (-224, 0), (-170, 0), (-108, 0), (-45, 0), (25, 0), (95, 0), (162, 0), (218, 0)], 8)
    road(root, avenue, 27, V12_STEEL_DARK, V12_MARBLE)
    # Oris Plaza: amplio espacio vacío y legible, rodeado por town blocks pero sin invadir el centro.
    box("Oris_Plataforma", (172, 145, 5), (61, 0, 2.5), V12_STEEL_DARK, root, bevel=0.0)
    box("Oris_Pavimento", (163, 136, 2.2), (61, 0, 6.1), V12_WHITE, root, bevel=0.0)
    for x in (-10, 25, 60, 95, 130):
        box(f"Oris_JuntaLongitudinal{x}", (0.65, 128, 0.14), (x, 0, 7.3), V12_MARBLE, root, bevel=0.0)
    for y in (-50, -25, 25, 50):
        box(f"Oris_JuntaTransversal{y}", (155, 0.65, 0.14), (61, y, 7.3), V12_MARBLE, root, bevel=0.0)
    # Campana del Buey se ubica en el frente, antes del cadalso.
    for sy in (-1, 1):
        cyl("Oris_CampanaPilar", 3.2, 27, (3, sy * 18, 14), V12_STEEL_DARK, root, verts=12)
    box("Oris_CampanaViga", (4, 46, 4), (3, 0, 28), V12_STEEL_DARK, root, bevel=0.0)
    cone("Oris_Campana", 9, 5, 13, (3, 0, 19), V12_GOLD, root, verts=24)
    torus("Oris_CampanaAro", 7.8, 0.9, (3, 0, 12), V12_GOLD, root, ns=28, nm=6)
    # Patíbulo y escalinata monumental al fondo de la plaza.
    box("Oris_CadalsoBase", (74, 58, 10), (130, 0, 12), V12_STEEL_DARK, root, bevel=0.0)
    box("Oris_CadalsoNivel2", (61, 48, 7), (130, 0, 20.5), V12_WHITE, root, bevel=0.0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cyl("Oris_CadalsoColumna", 3.5, 45, (130 + sx * 25, sy * 16, 44), V12_STEEL, root, verts=12)
    box("Oris_CadalsoDintel", (65, 48, 6), (130, 0, 68), V12_STEEL_DARK, root, bevel=0.0)
    v9_pagoda(root, "Oris_CadalsoTejado", 130, 0, base=48, floors=2,
              wall=V12_WHITE, roof=V12_NAVY, trim=V12_STEEL, gold=V12_GOLD)
    v9_stair_flight(root, "Oris_Escalinata", 76, 0, 0.0, steps=13, run=4.5, rise=1.6,
                    width=36, stone=V12_WHITE, rail=V12_GOLD)

    # Cuatro distritos militares y civiles con patios, fachadas abiertas y plazas pequeñas.
    v12_fortress_quarter(root, "Marine_TownNorte", 20, 188, 99, 72,
                         V12_WHITE, V12_NAVY, V12_GOLD)
    v13_open_building(root, "Marine_Administracion", 153, 191, 94, 69, 29,
                      V12_WHITE, V12_NAVY, V12_MARBLE, front="south", columns=5)
    # Interior de mando visible: mesa cartográfica, monolito de órdenes y bancos laterales.
    box("Marine_Administracion_MapaBase", (54, 28, 3), (153, 186, 7.0), V12_STEEL_DARK, root, bevel=0.0)
    box("Marine_Administracion_Mapa", (46, 21, 0.8), (153, 186, 9.0), V12_BLUE, root, bevel=0.0, glow=0.2)
    for i in range(4):
        box(f"Marine_Administracion_Banco{i}", (14, 4, 2), (120 + i * 22, 213, 7), V12_NAVY, root, bevel=0.0)
    v12_fortress_quarter(root, "Marine_BarraconesSur", 18, -190, 111, 78,
                         V12_WHITE, V12_NAVY, V12_GOLD)
    v13_open_building(root, "Marine_Enfermeria", 153, -190, 96, 70, 29,
                      V12_WHITE, V12_RED, V12_MARBLE, front="south", columns=4)
    for i in range(4):
        xx = 119 + i * 22
        box(f"Marine_Enfermeria_Cama{i}", (15, 23, 2.0), (xx, -193, 7.0), V12_WHITE, root, bevel=0.0)
        box(f"Marine_Enfermeria_Sabana{i}", (13, 15, 0.7), (xx, -196, 8.3), V12_BLUE_LIGHT, root, bevel=0.0)
        cyl(f"Marine_Enfermeria_Poste{i}", 1.4, 8, (xx - 6, -181, 10), V12_RED, root, verts=10)
    v10_columned_court(root, "Marine_PatioInstruccion", -103, 188, 93, 69,
                       columns=8, stone=V12_MARBLE, trim=V12_NAVY)
    v13_flagstone_court(root, "Marine_PlazaAdministrativa", 212, 188, 57, 63,
                        V12_MARBLE, V12_GOLD, z=0.2, rows=6)
    # Ejes transversales que conectan enfermería, barracones, administración y Oris.
    road(root, smooth([(18, 142), (75, 145), (130, 144), (185, 144), (224, 120)], 7),
         13, V12_STEEL, V12_MARBLE)
    road(root, smooth([(18, -145), (78, -146), (142, -145), (204, -130)], 7),
         13, V12_STEEL, V12_MARBLE)
    v13_boss_arena(root, "Marine_ArenaAcademia", -100, -190, 39, 0.8,
                   V12_MARBLE, V12_NAVY, V12_GOLD, seed + 3, stands=False)
    # HQ elevado al fondo: cuatro bastiones-montaña, muralla de contención y pagoda principal.
    hqx, hqy = 292.0, 0.0
    v11_raised_platform(root, "MarineHQ_Meseta", hqx, hqy, 104, 49, V12_STEEL_DARK, V12_WHITE)
    box("MarineHQ_PlataformaAlta", (174, 162, 11), (hqx, hqy, 56), V12_STEEL, root, bevel=0.0)
    hq_top = sgroup(root, "MarineHQ_EstructuraSuperior", (0, 0, 61.5))
    v9_wall_path(hq_top, "MarineHQ_MurallaAlta", [(hqx - 91, -75), (hqx + 91, -75),
        (hqx + 91, 75), (hqx - 91, 75), (hqx - 91, -75)], height=31, thickness=8,
        rgb=V12_WHITE, trim=V12_NAVY, crenels=True, crenel_step=10)
    for i, (sx, sy) in enumerate(((-1, -1), (-1, 1), (1, -1), (1, 1))):
        bx, by = hqx + sx * 82, sy * 68
        v13_rock_spire(hq_top, f"MarineHQ_BastionRocoso{i}", bx, by, 22, 46,
                       V12_STEEL_DARK, V12_STEEL, seed + i)
        v11_dome_tower(hq_top, f"MarineHQ_TorreVigia{i}", bx, by, radius=8.5, height=34,
                       wall=V12_WHITE, dome=V12_NAVY, trim=V12_GOLD)
    v9_pagoda(hq_top, "MarineHQ_GranPagoda", hqx, hqy, base=139, floors=7,
              wall=V12_WHITE, roof=V12_NAVY, trim=V12_STEEL, gold=V12_GOLD)
    # Patio ceremonial frontal con escalones laterales y estandartes de la Marina.
    v13_flagstone_court(hq_top, "MarineHQ_PatioCeremonial", hqx, -48, 112, 42,
                        V12_WHITE, V12_NAVY, z=0.6, rows=6)
    for i, x in enumerate((hqx - 62, hqx - 31, hqx + 31, hqx + 62)):
        banner(hq_top, x, -69, V12_NAVY, h=24, w=6, trim=V12_GOLD)
    box("MarineHQ_EmblemaPanel", (2.6, 88, 27), (hqx - 91, 0, 35), V12_NAVY, hq_top, bevel=0.0)
    star("MarineHQ_Emblema", 16, 1.0, (hqx - 93, 0, 37), V12_WHITE, hq_top,
         rot=(0, math.pi / 2, 0), rough=0.35)
    v13_gate_square(hq_top, "MarineHQ_PuertaFortaleza", hqx - 91, 0, 76, 42,
                    V12_WHITE, V12_NAVY, V12_GOLD, yaw=0.0)
    v13_stair_segment(root, "MarineHQ_EscalinataA", 148, -46, 0.0, 0.0,
                      steps=11, run=3.0, rise=1.9, width=23, stone=V12_WHITE, rail=V12_NAVY)
    v13_stair_segment(root, "MarineHQ_EscalinataB", 181, -46, 21.0, math.pi / 2,
                      steps=10, run=3.0, rise=1.9, width=23, stone=V12_WHITE, rail=V12_NAVY)
    v13_stair_segment(root, "MarineHQ_EscalinataC", 181, -16, 40.0, 0.0,
                      steps=11, run=3.0, rise=1.9, width=23, stone=V12_WHITE, rail=V12_NAVY)

    # Paseo costero, faros y estandartes refuerzan la silueta militar de la media luna.
    for i, (x, y) in enumerate(((-82, 274), (68, 274), (220, 274), (-82, -274), (68, -274), (220, -274))):
        banner(root, x, y, V12_NAVY, h=23, w=6, trim=V12_GOLD)
    lighthouse(root, -66, 326, V12_NAVY)
    lighthouse(root, -66, -326, V12_NAVY)
    for tag, x, y, rgb, z in (("Marine_Bahia", -274, 0, V12_WATER_LIGHT, 0.9),
                              ("Marine_Oris", 61, 0, V12_RED, 7.4),
                              ("Marine_Cuartel", hqx, hqy, V12_NAVY, 70.0)):
        v10_spawn_zone(root, tag, x, y, rgb, z=z, n=4, r=18, rng=rng)
    empty_at(root, "Entrada_BahiaMarineford", -408, 0, 0.6)
    empty_at(root, "Entrada_OrisPlaza", -112, 0, 0.6)
    empty_at(root, "Jefe_Marineford_Oris", 130, 0, 7.5)
    empty_at(root, "Jefe_Marineford_HQ", hqx, hqy, 70.0)
    # V15: la secuencia de entrada se reconoce antes de llegar a la bahía.
    v13_gate_square(root, "Marine_PuertaEntradaExterior", -382, 0, 78, 42,
                    V12_STEEL, V12_NAVY, V12_GOLD, yaw=0.0)
    v15_anchor_crest(root, "Oris_EmblemaMarina", 57, 38, 7.5, 0.62, V12_NAVY, V12_GOLD)
    # Astillero septentrional: dársena, muelle de reparación y grúa de gran escala.
    ground(root, "Marine_Astillero_Darsena", -190, 266, 61, V12_WATER, seed + 18,
           sx=1.22, sy=0.68, noise=0.012, rough=0.12, glow=0.08)
    torus("Marine_Astillero_BordeDarsena", 48, 2.2, (-190, 266, 0.9), V12_WATER_LIGHT, root,
          ns=72, nm=6, rough=0.16).scale = (1.22, 0.68, 1.0)
    v15_dock(root, "Marine_Astillero_MuellePrincipal", -205, 264, 96, 20, 0.0,
             V12_STEEL, V12_WHITE, z=0.8, piles=9)
    v15_dock(root, "Marine_Astillero_MuelleLateral", -125, 246, 62, 16, math.pi / 2,
             V12_STEEL_DARK, V12_GOLD, z=0.8, piles=6)
    ship2(root, -205, 264, math.pi / 2, s=1.9)
    v15_crane(root, "Marine_Astillero_GrúaPortal", -205, 271, 96, 54,
              V12_STEEL_DARK, V12_GOLD, yaw=0.0, z=1.0)
    v15_route(root, "Marine_RutaAstillero", [(-116, 144), (-138, 184), (-166, 222), (-190, 245)],
              15, V12_STEEL_DARK, V12_MARBLE, markers=V12_NAVY)
    # Plaza de formación junto al cuartel: marcas de alineación y graderío, sin invadir Oris.
    v13_flagstone_court(root, "Marine_PatioFormacionSuperior", 45, 275, 105, 54,
                        V12_MARBLE, V12_NAVY, z=0.4, rows=7)
    v15_route(root, "Marine_RutaPatioFormacion", [(18, 225), (28, 245), (45, 253)], 13,
              V12_STEEL_DARK, V12_MARBLE, markers=V12_GOLD)
    # V16: umbral monumental de Oris y conexión pavimentada con la escalinata del HQ.
    v16_monument_gate(root, "Marine_PuertaOris", -22, 0, 84, 46, 18,
                      V12_WHITE, V12_NAVY, V12_GOLD, yaw=0.0)
    v15_route(root, "Marine_RutaEscalinataHQ", [(218, 0), (207, -15), (188, -30), (166, -42), (148, -46)],
              16, V12_STEEL_DARK, V12_MARBLE, markers=V12_NAVY)
    # Cuatro hitos de alineación en la llegada al cuartel, colocados fuera del eje de paso.
    for i, y in enumerate((-76, -45, 45, 76)):
        cyl(f"MarineHQ_HitoAvenida{i}", 3.0, 15.0, (188, y, 7.5), V12_GOLD, root, verts=12)
        ball(f"MarineHQ_HitoAvenidaLuz{i}", 1.5, (188, y, 16.0), V12_NAVY, root, glow=0.9)
    for i in range(5):
        x = 5 + i * 20
        box(f"Marine_PatioFormacion_Marca{i}", (2.2, 34, 0.25), (x, 268, 1.45), V12_GOLD, root, bevel=0.0)
    for tag, x, y, rgb, z in (("Marine_Astillero", -190, 266, V12_NAVY, 1.2),
                              ("Marine_PatioFormacion", 45, 275, V12_GOLD, 1.4)):
        v10_spawn_zone(root, tag, x, y, rgb, z=z, n=4, r=16, rng=rng)
    empty_at(root, "Entrada_AstilleroMarineford", -205, 236, 0.8)
    empty_at(root, "Entrada_PatioFormacionMarineford", 45, 244, 0.8)

    return root


# ----------------------------------------------------------------------
# WANO: Capital Flor al oeste; canal y puente; Onigashima al este con
# calavera integrada, Live Floor de Big Mom y azotea de Kaido independientes.
# ----------------------------------------------------------------------
def wano_island(seed):
    """Wano: Capital Flor al oeste y Onigashima al este, conectadas por un canal y tres puentes."""
    rng = random.Random(seed)
    root = group("Isla_Wano", (0, 0, 0))
    v12_landmass(root, "Wano", "wano", (99, 163, 82), (78, 132, 70), (104, 88, 97), (52, 45, 62), seed)
    v13_sector_patch(root, "Wano_CapitalFlorTerritorio", "wano", math.pi, (112, 181, 91), seed=seed + 1)
    v13_sector_patch(root, "Wano_OnigashimaTerritorio", "wano", 0.0, (64, 53, 73), seed=seed + 2)

    # Canal que separa físicamente los dos territorios; tres puentes rojos sirven como rutas.
    canal = smooth([(12, -410), (1, -330), (17, -245), (4, -160), (18, -72), (0, 18), (17, 111), (1, 204), (18, 302), (8, 407)], 10)
    water(root, "Wano_CanalEntreTerritorios", canal, 27, rgb=V12_WATER, glow=0.18)
    for i, y in enumerate((-224, -20, 190)):
        arch_bridge(root, 10, y, 92, 18, V12_RED, yaw=math.pi / 2, rise=7.0, segs=16)
        for side in (-1, 1):
            v13_gate_square(root, f"Wano_Guardapuente{i}_{side}", 10, y + side * 47,
                            24, 15, V12_WANO_PAPER, V12_WANO_ROOF, V12_RED, yaw=math.pi / 2)

    # Capital Flor: recinto urbano, avenida principal, plaza del tambor y cuatro barrios.
    cap_x, cap_y = -204.0, 0.0
    v9_wall_path(root, "Wano_MurallaCapital", [(-350, -150), (-332, -205), (-250, -235), (-135, -220),
        (-62, -165), (-52, 160), (-135, 222), (-252, 235), (-333, 195), (-350, 150)],
        height=17, thickness=8, rgb=V12_WANO_WOOD, trim=V12_RED, crenels=False)
    avenue = smooth([(-410, 0), (-360, 0), (-319, 5), (-277, -5), (-236, 0), (-195, 4), (-150, 0), (-105, 0), (-58, 0)], 9)
    road(root, avenue, 24, V12_WANO_WOOD, (229, 205, 167))
    for x, scale in ((-356, 2.5), (-304, 1.8), (-245, 1.8), (-185, 1.6), (-118, 1.5)):        torii2(root, x, y_at(avenue, x), scale, rgb=V12_RED)
    cyl("Wano_PlazaFlorBase", 76, 2.0, (cap_x, cap_y, 1.0), V12_WANO_PAPER, root, verts=64)
    torus("Wano_PlazaFlorAnillo", 71, 1.6, (cap_x, cap_y, 2.2), V12_RED, root, ns=72, nm=6)
    yagura(root, cap_x, cap_y)
    for k in range(8):
        a = k * 2.0 * math.pi / 8
        stall(f"Wano_MercadoPuesto{k}", (cap_x + math.cos(a) * 89, cap_y + math.sin(a) * 89, 0.2), a - math.pi / 2)
    v13_open_building(root, "Wano_BanosPublicos", -313, 143, 88, 60, 25,
                      V12_WANO_PAPER, V12_WANO_ROOF, V12_WANO_WOOD, columns=4)
    for i, (x, y, r) in enumerate(((-334, 132, 10), (-312, 132, 11), (-290, 132, 9))):
        cyl(f"Wano_Banos_Piscina{i}", r, 1.2, (x, y, 5.8), V12_WATER, root, verts=24, rough=0.14)
        torus(f"Wano_Banos_Aro{i}", r + 1.0, 0.7, (x, y, 6.4), V12_RED, root, ns=24, nm=5)
    v13_open_building(root, "Wano_TeatroKabuki", -309, -148, 102, 66, 28,
                      V12_WANO_PAPER, V12_RED, V12_WANO_WOOD, columns=5)
    box("Wano_Kabuki_Escenario", (52, 16, 5), (-309, -164, 8), V12_RED, root, bevel=0.0)
    v14_bench_rows(root, "Wano_Kabuki_Gradas", -309, -142,
                   rows=5, span=72, run=4.2, z=6, wood=V12_WANO_WOOD, trim=V12_GOLD)
    v13_open_building(root, "Wano_DojoSamurai", -111, -148, 84, 61, 24,
                      V12_WANO_PAPER, V12_WANO_ROOF, V12_RED, columns=4)
    for i in range(3):
        box(f"Wano_Dojo_Tatami{i}", (54, 13, 1.0), (-111, -162 + i * 15, 5.5),
            (221, 204, 169), root, bevel=0.0)
        torus(f"Wano_Dojo_Marca{i}", 6.0, 0.6, (-111, -155 + i * 15, 6.2), V12_RED,
              root, ns=24, nm=5)
    for i in range(4):
        box(f"Wano_Dojo_Armero{i}", (3, 19, 10), (-144 + i * 22, -124, 9), V12_WANO_WOOD, root, bevel=0.0)
    v10_columned_court(root, "Wano_PatioArtesanos", -111, 151, 89, 61,
                       columns=7, stone=V12_WANO_PAPER, trim=V12_RED)
    v13_open_building(root, "Wano_CasaTe", -206, 214, 72, 49, 20,
                      V12_WANO_PAPER, V12_RED, V12_GOLD, columns=3)
    v9_sakura_cluster(root, rng, [(-353, 220, 1.1), (-285, 250, 1.0), (-354, -230, 1.05), (-234, -260, 0.95)])

    # Ciudadela del Shogun: foso azul, plataforma de piedra, muralla y pagoda sobre una meseta.
    sh_x, sh_y = -90.0, 185.0
    ground(root, "Wano_FosoCastillo", sh_x, sh_y, 115, V12_WATER, seed + 4,
           sx=1.0, sy=0.76, noise=0.025, rough=0.14)
    v11_raised_platform(root, "Wano_MesetaShogun", sh_x, sh_y, 156, 42, (106, 88, 93), (158, 143, 136))
    shogun_top = sgroup(root, "Wano_CiudadelaShogunSuperior", (0, 0, 45.0))
    v9_wall_path(shogun_top, "Wano_MurallaShogun", [(-202, 105), (-176, 82), (-8, 82), (20, 112),
        (20, 260), (-10, 288), (-174, 288), (-202, 260), (-202, 105)],
        height=24, thickness=9, rgb=V12_WANO_PAPER, trim=V12_WANO_ROOF, crenels=True, crenel_step=9)
    v13_gate_square(shogun_top, "Wano_PuertaShogun", -202, 185, 64, 34,
                    V12_WANO_PAPER, V12_WANO_ROOF, V12_RED, yaw=0.0)
    for i, (x, y) in enumerate(((-178, 108), (-10, 108), (-10, 260), (-178, 260))):
        v11_dome_tower(shogun_top, f"Wano_TorreShogun{i}", x, y, radius=9, height=29,
                       wall=V12_WANO_PAPER, dome=V12_WANO_ROOF, trim=V12_RED)
    v9_pagoda(shogun_top, "Wano_CastilloShogun", sh_x, sh_y, base=92, floors=6,
              wall=V12_WANO_PAPER, roof=V12_WANO_ROOF, trim=V12_RED, gold=V12_GOLD)
    v9_stair_flight(root, "Wano_EscalinataShogun", -312, 185, 0.0, steps=18, run=6.0, rise=2.35,
                    width=29, stone=V12_WANO_PAPER, rail=V12_RED)

    # Onigashima: montaña volcánica y calavera visible desde el acceso oeste.
    v13_rock_spire(root, "Onigashima_MontanaPrincipal", 230, 24, 116, 196,
                   (48, 40, 60), (76, 61, 83), seed + 5)
    v13_rock_spire(root, "Onigashima_CrestaNorte", 290, 145, 55, 116,
                   (58, 47, 70), (84, 68, 92), seed + 6)
    v13_rock_spire(root, "Onigashima_CrestaSur", 294, -120, 55, 109,
                   (54, 44, 66), (80, 63, 86), seed + 7)
    v12_skull_facade(root, 132, 5, 82, scale=1.00)
    v13_gate_square(root, "Onigashima_PuertaCalavera", 118, 5, 72, 43,
                    V12_BONE, V12_RED, V12_GOLD, yaw=0.0)
    arch_bridge(root, 48, 5, 150, 28, V12_RED, yaw=0.0, rise=11.0, segs=22)
    for x in (-24, 13, 52, 88):
        torii2(root, x, 5, 1.85 if x != 52 else 2.3, rgb=V12_RED)

    # Base de la Cúpula del Cráneo: muros concéntricos, patio abierto y edificio central de varios niveles.
    dome_x, dome_y = 235.0, 35.0
    v11_raised_platform(root, "Onigashima_MesetaCranio", dome_x, dome_y, 160, 49,
                        (49, 41, 58), (76, 62, 84))
    dome_top = sgroup(root, "Onigashima_CupulaSuperior", (51.7, 7.7, 52.0))
    # Los muros y pabellones se reducen alrededor del centro para no desbordar la meseta.
    dome_top.scale = (0.78, 0.78, 1.0)
    v9_wall_path(dome_top, "Onigashima_MurallaCranio", [(143, -62), (169, -91), (350, -91),
        (378, -62), (378, 157), (349, 185), (169, 185), (143, 157), (143, -62)],
        height=27, thickness=10, rgb=(60, 49, 72), trim=V12_RED, crenels=False)
    v12_fortress_quarter(dome_top, "Onigashima_CastilloCranio", dome_x, dome_y, 145, 118,
                         (75, 61, 84), (39, 32, 49), V12_RED)
    # Salones abiertos y patios perimetrales, como anillo de edificios alrededor del núcleo.
    v13_open_building(dome_top, "Onigashima_SalonBanquetes", 169, -62, 72, 52, 27,
                      (75, 61, 83), V12_RED, (45, 37, 54), columns=4)
    v13_open_building(dome_top, "Onigashima_ArmeriaVisual", 350, -62, 58, 48, 24,
                      (75, 61, 83), V12_GOLD, (45, 37, 54), front="west", columns=3)
    v13_open_building(dome_top, "Onigashima_Prision", 169, 157, 82, 52, 25,
                      (72, 59, 80), V12_RED, (43, 36, 52), columns=4)
    v13_open_building(dome_top, "Onigashima_PatioOriental", 302, 150, 65, 46, 25,
                      (77, 62, 85), V12_GOLD, (45, 37, 55), front="west", columns=3)
    v13_flagstone_court(dome_top, "Onigashima_PatioGuardia", 298, 104, 56, 32,
                        (76, 63, 84), V12_RED, z=1.2, rows=4)
    v10_columned_court(dome_top, "Onigashima_PatioCentral", dome_x, dome_y + 36, 112, 58,
                       columns=8, stone=(84, 70, 91), trim=V12_RED)

    # Big Mom: Live Floor dentro de la Cúpula, en el nivel inferior abierto al patio.
    bm_x, bm_y, bm_z = 248.26, -34.42, 3.0
    v13_flagstone_court(dome_top, "Onigashima_LiveFloor", 252.0, -54.0, 126, 91,
                        (73, 60, 82), V12_RED, z=1.0, rows=8)
    v13_boss_arena(dome_top, "Arena_BigMom_LiveFloor", 252.0, -54.0, 51, bm_z,
                   (101, 76, 91), V12_GOLD, V12_RED, seed + 8, stands=True)
    for side in (-1, 1):
        for k in range(4):
            x, y = 252.0 + (k - 1.5) * 27, -54.0 + side * 44
            cyl(f"LiveFloor_Columna{side}_{k}", 3.4, 27, (x, y, 17), V12_RED, dome_top, verts=12)
            torus(f"LiveFloor_Capitel{side}_{k}", 4.0, 0.7, (x, y, 31), V12_GOLD, dome_top, ns=20, nm=5)
    box("LiveFloor_Escenario", (66, 18, 11), (252.0, 16.0, 9), (88, 48, 61), dome_top, bevel=0.0)
    v14_bench_rows(dome_top, "LiveFloor_GradasNorte", 252.0, 8.0, 4, 72, 8.0, 2.0,
                   (61, 51, 72), V12_RED)
    v13_open_building(dome_top, "Onigashima_EntradaLiveFloor", 252, -108, 78, 32, 19,
                      (78, 64, 86), V12_RED, (48, 39, 57), columns=3)
    # V16: vestíbulo de entrada y pasillo interior a la arena de Big Mom.
    v16_monument_gate(dome_top, "Onigashima_PuertaLiveFloor", 252, -119, 88, 31, 16,
                      (73, 60, 82), V12_GOLD, V12_RED, yaw=math.pi / 2.0, z=1.0)
    live_route = sgroup(dome_top, "Onigashima_RutaInteriorLiveFloor", (0, 0, 4.7))
    v15_route(live_route, "LiveFloor_PaseoArena", [(252, -101), (252, -84), (252, -68), (252, -54)],
              14, V12_RED, V12_MARBLE, markers=V12_GOLD)

    # Kaido: azotea en la cima de la Cúpula, muy por encima del Live Floor.
    roof_x, roof_y, roof_z = 255.0, 54.0, 173.5
    cyl("Kaido_AzoteaBase", 91, 22, (roof_x, roof_y, roof_z - 11), (43, 37, 54), root, verts=80)
    cyl("Kaido_AzoteaPiso", 84, 3.5, (roof_x, roof_y, roof_z + 1.7), V12_MARBLE, root, verts=80)
    torus("Kaido_AzoteaAnillo", 79, 2.4, (roof_x, roof_y, roof_z + 3.5), V12_RED, root, ns=80, nm=8)
    v13_boss_arena(root, "Arena_Kaido_Azotea", roof_x, roof_y, 66, roof_z + 3.8,
                   (77, 69, 85), V12_RED, V12_GOLD, seed + 9, stands=False)
    for i in range(12):
        a = i * 2 * math.pi / 12
        px, py = roof_x + math.cos(a) * 94, roof_y + math.sin(a) * 94
        ico(f"Kaido_AzoteaEscombro{i}", 7.5, (px, py, roof_z + 2), (60, 51, 68), root,
            scale=(1.5, 0.8, 0.5), sub=1, rough=0.95)
    v13_stair_segment(root, "Kaido_AscensoTramoA", 132, -20, 0.0, 0.0,
                      steps=22, run=3.9, rise=2.0, width=21, stone=V12_MARBLE, rail=V12_RED)
    v13_stair_segment(root, "Kaido_AscensoTramoB", 218, -20, 44.0, math.pi / 2,
                      steps=22, run=3.9, rise=2.0, width=21, stone=V12_MARBLE, rail=V12_RED)
    v13_stair_segment(root, "Kaido_AscensoTramoC", 218, 66, 88.0, 0.0,
                      steps=22, run=3.9, rise=2.0, width=21, stone=V12_MARBLE, rail=V12_RED)
    # El último tramo gira en diagonal y termina dentro del anillo de la azotea.
    v13_stair_segment(root, "Kaido_AscensoTramoD", 304, 66, 132.0, 3.0 * math.pi / 4,
                      steps=22, run=3.9, rise=2.0, width=21, stone=V12_MARBLE, rail=V12_RED)
    # Arena exterior independiente en la terraza sudeste, sin sobresalir del litoral.
    v13_boss_arena(root, "Arena_OnigashimaExterior", 284, -222, 31, 1.0,
                   (72, 60, 79), V12_RED, V12_GOLD, seed + 10, stands=False)

    live_floor_global_x = dome_x + 0.78 * (252.0 - dome_x)
    live_floor_global_y = dome_y + 0.78 * (-54.0 - dome_y)
    patio_global_x = dome_x + 0.78 * (302.0 - dome_x)
    patio_global_y = dome_y + 0.78 * (150.0 - dome_y)
    for tag, x, y, rgb, z in (("Wano_CapitalFlor", cap_x, cap_y, V12_RED, 2.0),
                              ("Wano_CastilloShogun", sh_x, sh_y, V12_GOLD, 47.8),
                              ("Wano_Onigashima", 118, 5, V12_BONE, 0.8),
                              ("Wano_LiveFloor_BigMom", live_floor_global_x, live_floor_global_y, V12_RED, 57.4),
                              ("Wano_Azotea_Kaido", roof_x, roof_y, V12_GOLD, roof_z + 8),
                              ("Wano_PatioOriental", patio_global_x, patio_global_y, V12_RED, 52.8),
                              ("Wano_ArenaExterior", 284, -222, V12_GOLD, 2.0)):
        v10_spawn_zone(root, tag, x, y, rgb, z=z, n=4, r=18, rng=rng)
    empty_at(root, "Entrada_Onigashima", 92, 5, 0.6)
    empty_at(root, "Jefe_Wano_BigMom", live_floor_global_x, live_floor_global_y, 57.4, size=1.6)
    empty_at(root, "Jefe_Wano_Kaido", roof_x, roof_y, roof_z + 7.0, size=1.8)
    # V15: completar el flanco sudeste de Onigashima con puerto y patio de los Piratas de las Bestias.
    # El muelle aprovecha la costa libre; no se rellena el sector con casas ni árboles.
    ground(root, "Onigashima_PuertoDarsena", 333, -210, 30, V12_WATER, seed + 24,
           sx=1.12, sy=0.72, noise=0.018, rough=0.12)
    torus("Onigashima_PuertoBorde", 27, 2.0, (333, -210, 0.9), V12_WATER_LIGHT, root,
          ns=64, nm=6).scale = (1.12, 0.72, 1.0)
    v15_dock(root, "Onigashima_PuertoBestias_Muelle", 333, -210, 56, 14, 0.82,
             V12_WANO_WOOD, V12_RED, z=0.8, piles=7)
    ship2(root, 333, -210, 0.82, s=1.65)
    v15_crane(root, "Onigashima_PuertoBestias_Grúa", 320, -175, 72, 43,
              V12_WANO_WOOD, V12_RED, yaw=0.82, z=0.8)
    # Patio exterior de reunión de la guarnición, separado del Live Floor y de la azotea.
    beast_x, beast_y = 345.0, -125.0
    v15_rotunda(root, "Onigashima_PatioBestias", beast_x, beast_y, 36, 20,
                (59, 49, 69), V12_RED, (91, 73, 91), z=0.2,
                segments=24, openings=(0, 6, 12, 18))
    v13_boss_arena(root, "Arena_Onigashima_PatioBestias", beast_x, beast_y, 24, 6.8,
                   (79, 63, 84), V12_RED, V12_GOLD, seed + 24, stands=False)
    for i, (x, y) in enumerate(((309, -125), (381, -125), (345, -89))):
        banner(root, x, y, V12_RED, h=25, w=6, trim=V12_GOLD, yaw=math.pi / 2)
    v16_monument_gate(root, "Onigashima_PuertaPatioBestias", 345, -168, 76, 42, 18,
                      (59, 49, 69), V12_RED, V12_GOLD, yaw=math.pi / 2.0)
    v15_route(root, "Onigashima_RutaPuerto", [(345, -169), (340, -184), (336, -198), (333, -202)],
              13, V12_WANO_WOOD, V12_WANO_PAPER, markers=V12_RED)
    v15_route(root, "Onigashima_RutaPatioBestias", [(378, -65), (365, -90), (354, -108), (345, -125)],
              13, V12_BASALT, V12_WANO_PAPER, markers=V12_GOLD)
    # El Live Floor gana un anillo de grada y cuatro accesos marcados dentro de la Cúpula.
    v15_rotunda(dome_top, "Onigashima_LiveFloor_AnilloGradas", 252.0, -54.0, 68, 17,
                (56, 47, 67), V12_GOLD, (91, 73, 91), z=1.2,
                segments=24, openings=(0, 6, 12, 18))
    for i, a in enumerate((math.pi * 0.25, math.pi * 0.75, math.pi * 1.25, math.pi * 1.75)):
        px, py = 252 + math.cos(a) * 83, -54 + math.sin(a) * 83
        box(f"LiveFloor_PuenteAcceso{i}", (22, 12, 3), (px, py, 7.5), V12_RED,
            dome_top, rot=(0.0, 0.0, a), bevel=0.0)
    # La azotea tiene cuatro hitos de piedra y una huella de entrada inequívoca desde la escalera.
    for i, a in enumerate((math.pi * 0.25, math.pi * 0.75, math.pi * 1.25, math.pi * 1.75)):
        px, py = roof_x + math.cos(a) * 72, roof_y + math.sin(a) * 72
        v13_rock_spire(root, f"Kaido_Azotea_PilarRoto{i}", px, py, 9, 28,
                       (55, 48, 66), (87, 72, 91), seed + 30 + i)
    kaido_roof_walk = sgroup(root, "Kaido_RutaAzoteaElevada",
                             (roof_x, roof_y, roof_z + 3.2))
    v15_route(kaido_roof_walk, "Kaido_RutaAzotea",
              [(-12, 73), (-9, 52), (-5, 29), (0, 0)],
              17, V12_RED, V12_MARBLE, markers=V12_GOLD)
    for tag, x, y, rgb, z in (("Wano_PuertoBestias", 333, -210, V12_RED, 1.2),
                              ("Wano_PatioBestias", beast_x, beast_y, V12_GOLD, 9.8)):
        v10_spawn_zone(root, tag, x, y, rgb, z=z, n=4, r=16, rng=rng)
    empty_at(root, "Entrada_PuertoBestias_Onigashima", 345, -170, 0.8)
    empty_at(root, "Jefe_PatioBestias_Onigashima", beast_x, beast_y, 10.0)

    return root


def mission_island(index, spec):
    """Construye a radio 420, orienta la entrada local hacia el puente y deja el hub central intacto."""
    sx, sy = spec["dir"]
    angle = math.atan2(sy, sx)
    c = (sx * MISSION_D / math.sqrt(2.0), sy * MISSION_D / math.sqrt(2.0))
    spec["build"](SEED + 311 + index * 23)
    safe_ring(f"{spec['zone']}_Entrada", -R_ISLE + 12, 0, 18.0)
    place_island(_target[0], c, angle, 1.0)
    bridge(f"Puente_{spec['zone']}", angle, ISLAND_R - 6, MISSION_D - MISSION_REAL_R + 2)


# ======================================================================
# HUB ISLA v17 - primer mundo en anillo, sin puentes entre islas
# La isla inicial conserva su geometria base. Los mapas no definidos quedan
# como bloqueos neutros; Wano y Punk Hazard permanecen como builders futuros.
# ======================================================================

MISSION_REAL_R = 420.0
MISSION_R = 70.0
MISSION_SCALE = MISSION_REAL_R / MISSION_R
R_ISLE = MISSION_REAL_R

V17_INTERISLAND_BRIDGES = False
V17_COAST_ENVELOPE = 520.0
# Envolvente conservadora: incluye la isla alargada de Thriller Park y el anillo de Enies Lobby.
V17_COAST_GAP = 360.0
V17_RING_RADIUS = 2.0 * V17_COAST_ENVELOPE + V17_COAST_GAP
V17_START_ANGLE = -math.pi / 2.0
V17_ISLAND_COUNT = 6
V17_BLOCK_TOP = (165, 176, 184)
V17_BLOCK_TERRACE = (119, 134, 148)
V17_BLOCK_CLIFF = (76, 91, 108)
V17_BLOCK_DEEP = (43, 55, 70)
V17_PRISON_STONE = (76, 86, 101)
V17_PRISON_METAL = (125, 145, 165)


def v17_placeholder_island(seed, label):
    """Bloqueo topografico neutro; no decide bioma, arquitectura ni misiones."""
    root = group(f"Isla_Pendiente_{label}", (0, 0, 0))
    v12_landmass(root, f"GeometriaPendiente_{label}", "neutral",
                 V17_BLOCK_TOP, V17_BLOCK_TERRACE,
                 V17_BLOCK_CLIFF, V17_BLOCK_DEEP, seed)
    empty_at(root, f"DISENO_PENDIENTE_{label}", 0.0, 0.0, 2.0, size=2.0)
    return root


def v17_add_abismo_carcelario(root, seed):
    """Interior modular bajo Bastion; solo geometria base y marcadores de conexion."""
    prison = sgroup(root, "AbismoCarcelario_Interior", (0.0, 0.0, -112.0))
    floor = (58, 68, 84)
    trim = (105, 121, 142)
    box("Abismo_SueloGeneral", (190, 134, 3.0), (0, 0, 1.5), floor, prison, bevel=0.0)
    box("Abismo_MuroNorte", (190, 5, 28), (0, 64.5, 15), V17_PRISON_STONE, prison, bevel=0.0)
    box("Abismo_MuroSur", (190, 5, 28), (0, -64.5, 15), V17_PRISON_STONE, prison, bevel=0.0)
    box("Abismo_MuroEste", (5, 134, 28), (92.5, 0, 15), V17_PRISON_STONE, prison, bevel=0.0)
    box("Abismo_MuroOeste", (5, 134, 28), (-92.5, 0, 15), V17_PRISON_STONE, prison, bevel=0.0)
    box("Abismo_PasilloCentral", (180, 29, 1.2), (0, 0, 3.6), trim, prison, bevel=0.0)

    # Doce celdas de referencia, seis a cada lado del pasillo.
    for side in (-1, 1):
        cell_y = side * 39.0
        for index, cell_x in enumerate((-77.0, -46.2, -15.4, 15.4, 46.2, 77.0)):
            tag = f"Abismo_Celda_{'N' if side > 0 else 'S'}_{index + 1:02d}"
            box(f"{tag}_Suelo", (27, 42, 1.2), (cell_x, cell_y, 2.6), trim, prison, bevel=0.0)
            box(f"{tag}_Fondo", (27, 2, 21), (cell_x, side * 59.0, 13.5), V17_PRISON_STONE, prison, bevel=0.0)
            for sx in (-1, 1):
                box(f"{tag}_Lateral{sx}", (2, 42, 21), (cell_x + sx * 13.5, cell_y, 13.5), V17_PRISON_STONE, prison, bevel=0.0)
            # Reja frontal de lectura visual; no incorpora mecanicas de combate.
            for bar in range(7):
                bx = cell_x - 11.0 + bar * (22.0 / 6.0)
                cyl(f"{tag}_Barra{bar:02d}", 0.28, 18.0, (bx, side * 17.0, 12.0),
                    V17_PRISON_METAL, prison, verts=8, rough=0.48)
            box(f"{tag}_Dintel", (27, 2, 2.0), (cell_x, side * 17.0, 23.5), trim, prison, bevel=0.0)

    # Acceso y salida quedan como puntos de referencia; la conexion jugable se definira despues.
    empty_at(prison, "Abismo_EntradaInterior_PENDIENTE_CONEXION", -84.0, 0.0, 1.0, size=1.8)
    empty_at(prison, "Abismo_SalidaInterior_PENDIENTE_CONEXION", 84.0, 0.0, 1.0, size=1.8)
    empty_at(root, "AbismoCarcelario_ConectorSuperficie_PENDIENTE", 0.0, 0.0, -53.0, size=2.2)
    return prison


def v17_bastion_island(seed):
    """Conserva el mapa Marineford existente como base de Marine Ford y anade el interior."""
    root = marineford_island(seed)
    v17_add_abismo_carcelario(root, seed + 701)
    root.name = "Isla_Marine_Ford"
    return root


def _v17_mission_spec(order, zone, label, builder, rgb, outfit, hair):
    angle = V17_START_ANGLE + order * (2.0 * math.pi / V17_ISLAND_COUNT)
    return {
        "zone": zone,
        "label": label,
        "dir": (math.cos(angle), math.sin(angle)),
        "angle": angle,
        "build": builder,
        "rgb": rgb,
        "outfit": outfit,
        "hair": hair,
    }


# Orden narrativo del primer mundo. Los cuatro mapas sin geometria aprobada
# se representan con terreno neutro y quedan marcados para diseno posterior.
# Wano y Punk Hazard siguen definidos en el archivo, pero no se instancian aqui.


def v43_design_markers(label):
    """Marcadores vacios del diseno v4 (seccion 6) en coordenadas locales de la isla.

    +X hacia fuera de la isla, el puente llega por -X. Posiciones provisionales:
    revisar en la captura de Blender antes de dar por buenas.
    """
    slots = V44_SLOTS
    for tipo, deg, r in slots:
        a = math.radians(deg)
        empty_at(None, f"Marcador_{label}_{tipo}", math.cos(a) * r, math.sin(a) * r, 0.3, size=2.0)


def mission_island(index, spec):
    """Coloca cada destino en el anillo; no crea puentes entre la isla inicial y las islas."""
    angle = spec["angle"]
    c = (math.cos(angle) * V17_RING_RADIUS,
         math.sin(angle) * V17_RING_RADIUS)
    spec["build"](SEED + 311 + index * 23)
    v43_design_markers(spec["label"])
    safe_ring(f"{spec['zone']}_Entrada", -R_ISLE + 12.0, 0.0, 18.0)
    place_island(_target[0], c, angle, 1.0)


# La isla inicial mantiene sus builders originales. El cambio de seis puestos
# de destino se limita a los marcadores de mision y no altera su topografia.


# ======================================================================
# HUB ISLA v19 - cuatro destinos nuevos del primer mundo
# Los mapas Arabasta y Marine Ford conservan sus builders.
# La isla inicial recupera exactamente los cuatro puestos del v16.
# ======================================================================


V19_CLOUD_TOP = (226, 238, 245)
V19_CLOUD_SIDE = (176, 204, 224)
V19_CLOUD_CLIFF = (114, 151, 181)
V19_CLOUD_DEEP = (61, 93, 124)
V19_SKY_GOLD = (224, 190, 112)
V19_SKY_BLUE = (93, 167, 211)

V19_BRAVA_TOP = (151, 160, 166)
V19_BRAVA_SIDE = (102, 117, 128)
V19_BRAVA_CLIFF = (62, 77, 89)
V19_BRAVA_DEEP = (35, 48, 61)
V19_BRAVA_WATER = (39, 130, 157)
V19_BRAVA_METAL = (75, 91, 107)
V19_BRAVA_COPPER = (182, 112, 67)

V19_FOREST_TOP = (58, 83, 72)
V19_FOREST_SIDE = (48, 67, 63)
V19_FOREST_CLIFF = (37, 52, 57)
V19_FOREST_DEEP = (25, 34, 43)
V19_FOREST_MOSS = (74, 112, 83)
V19_FOREST_GLOW = (133, 211, 159)
V19_FOREST_WOOD = (73, 55, 55)
V19_FOREST_STONE = (84, 88, 98)

V19_REEF_TOP = (208, 211, 185)
V19_REEF_SIDE = (126, 164, 164)
V19_REEF_CLIFF = (77, 119, 129)
V19_REEF_DEEP = (36, 76, 91)
V19_REEF_WATER = (46, 167, 183)
V19_REEF_CORAL = (230, 125, 139)
V19_REEF_CORAL_ALT = (244, 179, 125)
V19_REEF_LILAC = (164, 145, 207)
V19_REEF_PEARL = (235, 239, 226)


_v18_v12_radius = v12_radius

def v12_radius(profile, angle, radius=None):
    """Extiende los perfiles de costa sin cambiar los cuatro mapas ya existentes."""
    r0 = float(radius or R_ISLE)
    if profile == "astilleros":
        wobble = 0.985 + 0.020 * math.sin(2.0 * angle + 0.25)
        wobble += 0.015 * math.cos(7.0 * angle - 0.7)
        inlet = 0.105 * math.exp(-((v12_wrap_angle(angle) / 0.52) ** 2))
        return r0 * max(0.80, wobble - inlet)
    if profile == "bosque":
        wobble = 0.955 + 0.036 * math.sin(5.0 * angle + 0.2)
        wobble += 0.023 * math.cos(3.0 * angle - 0.8) + 0.012 * math.sin(11.0 * angle)
        return r0 * wobble
    return _v18_v12_radius(profile, angle, r0)


def v19_cloud_bank(root, name, seed, count=24, radius=382.0, zmin=-18.0, zmax=-7.0):
    """Nubes de volumen bajo las cornisas; dejan libre el acceso y la lectura del terreno."""
    rng = random.Random(seed)
    for i in range(count):
        a = 2.0 * math.pi * i / count + rng.uniform(-0.10, 0.10)
        r = rng.uniform(radius - 22.0, radius + 24.0)
        x, y = math.cos(a) * r, math.sin(a) * r
        z = rng.uniform(zmin, zmax)
        g = sgroup(root, f"{name}_{i:02d}", (x, y, z), rng.uniform(0.0, 6.28))
        for k in range(rng.randint(3, 5)):
            ball(f"Bulto{k}", rng.uniform(13.0, 22.0),
                 (rng.uniform(-13.0, 13.0), rng.uniform(-11.0, 11.0), rng.uniform(-2.0, 3.0)),
                 V19_CLOUD_TOP, g, scale=(1.35, 1.0, 0.72), rough=0.98)


def v19_twisted_tree(root, name, x, y, height, seed, trunk=V19_FOREST_WOOD,
                     canopy=V19_FOREST_MOSS, glow=False):
    """Árbol antiguo de tronco retorcido, ramas asimétricas y copa recortada."""
    rng = random.Random(seed)
    g = sgroup(root, name, (x, y, 0.0), rng.uniform(0.0, 6.28))
    cone("Tronco", height * 0.105, height * 0.045, height * 0.74,
         (0.0, 0.0, height * 0.37), trunk, g, verts=9, rough=0.98)
    for side in (-1, 1):
        for k in range(2):
            yaw = side * rng.uniform(0.55, 1.05) + k * 0.38
            cone(f"Raiz{side}_{k}", height * 0.055, 0.8, height * 0.30,
                 (side * height * 0.075, (k - 0.5) * height * 0.10, height * 0.11),
                 trunk, g, rot=(0.10 * side, 0.20 * side, yaw), verts=7, rough=0.98)
    for i in range(4):
        a = i * math.pi * 0.5 + rng.uniform(-0.28, 0.28)
        reach = height * rng.uniform(0.20, 0.34)
        cone(f"Rama{i}", height * 0.052, 0.65, reach,
             (math.cos(a) * reach * 0.40, math.sin(a) * reach * 0.40, height * rng.uniform(0.55, 0.72)),
             trunk, g, rot=(math.sin(a) * 0.72, -math.cos(a) * 0.72, a), verts=7, rough=0.98)
    for i in range(5):
        a = i * 2.0 * math.pi / 5.0 + rng.uniform(-0.2, 0.2)
        p = (math.cos(a) * height * 0.20, math.sin(a) * height * 0.20, height * rng.uniform(0.68, 0.86))
        ico(f"Copa{i}", height * rng.uniform(0.14, 0.21), p,
            canopy if not glow or i % 2 else V19_FOREST_GLOW, g,
            scale=(1.0, 0.92, 0.78), sub=1, rough=0.94,
            glow=0.18 if glow and i % 2 else 0.0)
    if glow:
        ball("LuzInterior", height * 0.045, (0.0, 0.0, height * 0.78),
             V19_FOREST_GLOW, g, glow=1.8, rough=0.25)
    return g


def v19_coral_cluster(root, name, x, y, scale, seed, palette=None):
    """Colonia de coral ramificado con varios perfiles y puntas diferenciadas."""
    palette = palette or (V19_REEF_CORAL, V19_REEF_CORAL_ALT, V19_REEF_LILAC)
    rng = random.Random(seed)
    g = sgroup(root, name, (x, y, 0.0), rng.uniform(0.0, 6.28))
    for i in range(5):
        a = i * 2.0 * math.pi / 5.0 + rng.uniform(-0.22, 0.22)
        h = scale * rng.uniform(0.62, 1.18)
        px, py = math.cos(a) * scale * 0.18, math.sin(a) * scale * 0.18
        cone(f"Brazo{i}", scale * 0.17, scale * 0.055, h,
             (px, py, h * 0.5), palette[i % len(palette)], g,
             rot=(math.sin(a) * 0.36, -math.cos(a) * 0.36, a), verts=7, rough=0.5)
        ball(f"Punta{i}", scale * 0.10, (px + math.cos(a) * h * 0.25,
             py + math.sin(a) * h * 0.25, h * 0.92),
             palette[(i + 1) % len(palette)], g, scale=(1.0, 1.0, 1.25), rough=0.45)
    cyl("Base", scale * 0.34, scale * 0.14, (0.0, 0.0, scale * 0.07),
        V19_REEF_SIDE, g, verts=10, rough=0.8)
    return g


def v19_vertical_ring(root, name, x, y, z, radius, trim, yaw=0.0, minor=2.2):
    """Aro arquitectónico vertical para puertas celestes y monumentos lunares."""
    torus(name, radius, minor, (x, y, z), trim, root,
          rot=(math.pi / 2.0, 0.0, yaw), ns=64, nm=8, rough=0.48)
    for side in (-1, 1):
        px = x + math.cos(yaw) * side * radius
        py = y + math.sin(yaw) * side * radius
        cyl(f"{name}_Soporte{side}", 3.0, z, (px, py, z * 0.5),
            trim, root, verts=12, rough=0.65)


def astilleros_brava_island(seed):
    """Enies Lobby: ciudad portuaria industrial, canales, diques secos y grúas."""
    rng = random.Random(seed)
    root = group("Isla_Enies_Lobby", (0, 0, 0))
    v12_landmass(root, "EniesLobby_Terreno", "astilleros",
                 V19_BRAVA_TOP, V19_BRAVA_SIDE, V19_BRAVA_CLIFF, V19_BRAVA_DEEP, seed)
    # Canal principal y dársena: la ciudad se organiza alrededor del agua de trabajo.
    canal = [(-365, -126), (-286, -106), (-204, -82), (-122, -46),
             (-42, -4), (42, 34), (132, 76), (221, 130), (324, 187)]
    v15_channel(root, "Brava_CanalPrincipal", canal, 39, 9,
                V19_BRAVA_METAL, V19_BRAVA_WATER, z=0.25)
    ground(root, "Brava_DarsenaNorte", 86, 236, 70, V19_BRAVA_WATER, seed + 1,
           sx=1.24, sy=0.74, noise=0.012, rough=0.14, glow=0.10)
    torus("Brava_BordeDarsenaNorte", 61, 2.2, (86, 236, 1.0), V12_WATER_LIGHT,
          root, ns=80, nm=7, rough=0.18).scale = (1.24, 0.74, 1.0)
    ground(root, "Brava_DiqueSecoSur", 210, -196, 74, (89, 113, 123), seed + 2,
           sx=1.20, sy=0.72, noise=0.018, rough=0.5)

    v15_route(root, "Brava_RutaDeEntrada",
              [(-406, 0), (-350, -22), (-296, -46), (-242, -66), (-186, -91)],
              18, V19_BRAVA_CLIFF, (190, 190, 181), markers=V19_BRAVA_COPPER)
    v16_monument_gate(root, "Brava_PuertaDeAstilleros", -310, -36, 72, 43, 16,
                      V19_BRAVA_METAL, V19_BRAVA_COPPER, V12_GOLD, yaw=-0.28)

    # Barrio de almacenes en el oeste, con patios abiertos y puertas de carga.
    for i, (x, y, w, d) in enumerate(((-214, 146, 72, 54), (-118, 188, 82, 60),
                                      (-228, 238, 66, 54), (-104, -202, 76, 58))):
        v13_open_building(root, f"Brava_Almacen{i}", x, y, w, d, 25 + (i % 2) * 5,
                          V19_BRAVA_SIDE, V19_BRAVA_COPPER, (174, 177, 170),
                          front="south", columns=4)
        for k in range(3):
            box(f"Brava_Almacen{i}_Porton{k}", (1.2, 8, 12),
                (x - w * 0.28 + k * w * 0.28, y - d * 0.5 - 1.2, 10),
                V19_BRAVA_METAL, root, bevel=0.0)
    # Diques y grúas de carga, con barcos en reparación.
    v15_dock(root, "Brava_MuelleCentral", -70, -68, 116, 22, 0.0,
             V19_BRAVA_METAL, V19_BRAVA_COPPER, z=1.0, piles=9)
    v15_dock(root, "Brava_MuelleDarsena", 96, 235, 92, 20, math.pi / 2,
             V19_BRAVA_SIDE, V19_BRAVA_COPPER, z=1.0, piles=8)
    v15_dock(root, "Brava_MuelleEste", 258, 135, 80, 18, math.pi / 2,
             V19_BRAVA_METAL, V12_GOLD, z=1.0, piles=7)
    v15_crane(root, "Brava_GruaPortalNorte", 86, 236, 88, 51,
              V19_BRAVA_DEEP, V19_BRAVA_COPPER, yaw=0.0, z=1.0)
    v15_crane(root, "Brava_GruaPortalSur", -68, -66, 82, 45,
              V19_BRAVA_DEEP, V12_GOLD, yaw=0.0, z=1.0)
    ship2(root, -70, -68, math.pi / 2, s=1.45)
    ship2(root, 96, 235, 0.0, s=1.2)
    # Puente de servicio interno: conecta los dos lados del canal sin salir de la isla.
    bridge = sgroup(root, "Brava_PuenteServicio", (9, 5, 8.0), -0.10)
    box("Tablero", (78, 16, 4), (0, 0, 0), (168, 164, 151), bridge, bevel=0.0)
    for side in (-1, 1):
        box(f"Pretil{side}", (78, 2.0, 5.0), (0, side * 7.0, 4.2), V19_BRAVA_COPPER, bridge, bevel=0.0)
        for k in range(7):
            x = -34 + k * 11.3
            box(f"Poste{side}_{k}", (1.8, 1.8, 7), (x, side * 7.0, 4.5), V19_BRAVA_DEEP, bridge, bevel=0.0)
    # Plaza de gremios y torre del reloj, como foco urbano de navegación.
    v13_flagstone_court(root, "Brava_PlazaGremios", 175, -68, 95, 78,
                        (171, 168, 154), V19_BRAVA_COPPER, z=0.3, rows=8)
    v13_open_building(root, "Brava_CasaDeGremios", 176, -154, 90, 49, 31,
                      V19_BRAVA_SIDE, V19_BRAVA_COPPER, (177, 175, 161), columns=5)
    cyl("Brava_TorreReloj_Base", 18, 42, (292, -44, 21), V19_BRAVA_DEEP, root, verts=12)
    cyl("Brava_TorreReloj_Cuerpo", 12, 36, (292, -44, 60), V19_BRAVA_SIDE, root, verts=12)
    cone("Brava_TorreReloj_Techo", 17, 0, 26, (292, -44, 91), V19_BRAVA_COPPER, root, verts=8)
    for side in (-1, 1):
        box(f"Brava_RelojMarco{side}", (1.8, 9, 9), (279.3, -44 + side * 0.5, 68), V19_BRAVA_COPPER, root, bevel=0.0)
    for i, (x, y) in enumerate(((-346, 88), (-282, 300), (4, 319), (326, -246))):
        cyl(f"Brava_Chimenea{i}", 8, 38 + i * 4, (x, y, 19 + i * 2), V19_BRAVA_DEEP, root, verts=12)
        torus(f"Brava_BocaChimenea{i}", 8, 1.8, (x, y, 39 + i * 4), V19_BRAVA_COPPER, root, ns=24, nm=6)
        ball(f"Brava_Vapor{i}", 11, (x + 5, y + 4, 49 + i * 4), (157, 167, 171), root,
             scale=(1.5, 1.1, 0.7), rough=0.95)
    for i in range(18):
        x, y = rng.uniform(-250, 260), rng.uniform(-300, 300)
        if abs(y - (0.42 * x + 27)) < 46 or math.hypot(x, y) > 360:
            continue
        box(f"Brava_Carga{i}", (rng.uniform(7, 12), rng.uniform(6, 10), rng.uniform(5, 11)),
            (x, y, 3.0), V19_BRAVA_COPPER if i % 3 == 0 else V19_BRAVA_METAL,
            root, bevel=0.0)
    empty_at(root, "Hito_AstilleroCentral", 175, -68, 2.0, size=1.5)
    empty_at(root, "Hito_DarsenaNorte", 86, 236, 2.0, size=1.5)
    return root


def bosque_espectral_island(seed):
    """Triller Park: bosque antiguo, ciénaga luminosa, mansión y necrópolis."""
    rng = random.Random(seed)
    root = group("Isla_Triller_Park", (0, 0, 0))
    v12_landmass(root, "TrillerPark_Terreno", "bosque",
                 V19_FOREST_TOP, V19_FOREST_SIDE, V19_FOREST_CLIFF, V19_FOREST_DEEP, seed)
    # Ciénaga central con pequeñas pozas y una orilla de raíces.
    ground(root, "Bosque_CienagaCentral", 34, -18, 106, (34, 88, 83), seed + 1,
           sx=1.18, sy=0.80, noise=0.025, rough=0.16, glow=0.13)
    torus("Bosque_OrillaCienaga", 96, 2.7, (34, -18, 1.0), V19_FOREST_MOSS,
          root, ns=84, nm=7, rough=0.6).scale = (1.18, 0.80, 1.0)
    for i, (x, y, r) in enumerate(((-214, -164, 34), (222, -154, 29), (254, 160, 27), (-250, 198, 31))):
        ground(root, f"Bosque_Poza{i}", x, y, r, (37, 103, 91), seed + 10 + i,
               sx=1.15, sy=0.75, noise=0.02, rough=0.15, glow=0.1)
        torus(f"Bosque_PozaBorde{i}", r * 0.9, 1.6, (x, y, 0.75), V19_FOREST_GLOW,
              root, ns=48, nm=6, rough=0.3, glow=0.28)
    v15_route(root, "Bosque_SendaDeFaroles",
              [(-406, 0), (-344, 18), (-290, 40), (-232, 36), (-180, 8),
               (-124, -22), (-66, -48), (22, -62), (104, -54), (166, -16)],
              15, V19_FOREST_DEEP, (105, 117, 101), markers=V19_FOREST_GLOW)
    v16_monument_gate(root, "Bosque_PortalDeRaices", -300, 30, 66, 40, 14,
                      V19_FOREST_STONE, V19_FOREST_MOSS, V19_FOREST_GLOW, yaw=0.25)

    # Mansión señorial al este del claro: fachada abierta, alas y torres altas.
    v13_open_building(root, "Bosque_MansionUmbria", 174, 86, 126, 84, 39,
                      V19_FOREST_WOOD, V19_FOREST_STONE, (72, 76, 77),
                      front="south", columns=5)
    for side in (-1, 1):
        x = 174 + side * 70
        cyl(f"Bosque_MansionTorre{side}", 10, 56, (x, 135, 28), V19_FOREST_STONE, root, verts=12)
        cone(f"Bosque_MansionTorreTecho{side}", 14, 0, 23, (x, 135, 67), V19_FOREST_WOOD, root, verts=8)
        ball(f"Bosque_MansionVentana{side}", 2.5, (x, 126, 38), V19_FOREST_GLOW, root, glow=1.0)
    v13_open_building(root, "Bosque_CapillaDelSilencio", -6, 224, 76, 52, 29,
                      V19_FOREST_STONE, V19_FOREST_MOSS, (64, 75, 72), columns=4)
    v15_rotunda(root, "Bosque_CriptaDeLaLuna", -205, -208, 38, 19,
                V19_FOREST_STONE, V19_FOREST_MOSS, (55, 66, 67),
                z=0.2, segments=20, openings=(0, 5, 10, 15))

    # Necrópolis legible desde arriba: hileras de lápidas, no bloques aleatorios.
    for row in range(4):
        y = -286 + row * 22
        for col in range(6):
            x = 124 + col * 27
            if (row + col) % 2:
                x += 5
            box(f"Bosque_Lapida_{row}_{col}", (5.5, 2.8, 8 + ((row + col) % 3) * 2),
                (x, y, 4.5 + ((row + col) % 3)), V19_FOREST_STONE, root, bevel=0.0)
            ball(f"Bosque_LapidaRuna_{row}_{col}", 0.9, (x, y - 1.6, 9.0),
                 V19_FOREST_GLOW, root, glow=0.8)
    # Árboles con copas fragmentadas; se mantienen libres los patios y las sendas.
    tree_sites = [
        (-350, 190), (-314, 260), (-252, 320), (-176, 304), (-95, 325), (12, 330),
        (100, 308), (208, 292), (292, 244), (342, 160), (350, 64), (332, -66),
        (304, -246), (218, -330), (104, -330), (-18, -328), (-145, -320), (-260, -274),
        (-344, -190), (-362, -90), (-336, 85), (-254, 116), (-246, -20), (-285, -115),
        (270, 218), (280, -300), (-70, 258), (42, 268), (-360, 20), (356, -160)
    ]
    for i, (x, y) in enumerate(tree_sites):
        if math.hypot(x - 174, y - 86) < 112 or math.hypot(x - 34, y + 18) < 115:
            continue
        v19_twisted_tree(root, f"Bosque_ArbolAnciano{i:02d}", x, y,
                         rng.uniform(40, 68), seed + 40 + i,
                         glow=(i % 4 == 0))
    # Raíces expuestas y hongos luminosos en los bordes de la ciénaga.
    for i in range(24):
        a = i * 2.0 * math.pi / 24
        x, y = 34 + math.cos(a) * 116, -18 + math.sin(a) * 84
        cone(f"Bosque_RaizCienaga{i}", 4.2, 0.7, 18,
             (x, y, 7.0), V19_FOREST_WOOD, root,
             rot=(math.sin(a) * 0.55, -math.cos(a) * 0.55, a), verts=7, rough=0.98)
    for i in range(34):
        a = rng.uniform(0.0, 2.0 * math.pi)
        r = rng.uniform(115.0, 345.0)
        x, y = math.cos(a) * r, math.sin(a) * r
        if math.hypot(x - 174, y - 86) < 82 or math.hypot(x - 34, y + 18) < 92:
            continue
        stem_h = rng.uniform(3.0, 7.0)
        cone(f"Bosque_HongoTallo{i}", 1.2, 0.8, stem_h,
             (x, y, stem_h * 0.5), (148, 157, 138), root, verts=7)
        ball(f"Bosque_HongoSombrero{i}", rng.uniform(3.0, 5.5),
             (x, y, stem_h + 1.0), V19_FOREST_GLOW,
             root, scale=(1.2, 1.2, 0.42), glow=1.2, rough=0.36)
    for i, (x, y) in enumerate(((-80, 118), (18, -192), (277, 10), (-280, -206))):
        ball(f"Bosque_FuegoFatuo{i}", 4.2, (x, y, 15 + i * 3), V19_FOREST_GLOW,
             root, scale=(0.7, 0.7, 1.6), glow=2.4, rough=0.2)
    empty_at(root, "Hito_Bosque_Mansion", 174, 86, 2.0, size=1.6)
    empty_at(root, "Hito_Bosque_Cripta", -205, -208, 2.0, size=1.4)
    return root


# Restauración del aspecto de los cuatro puestos de misión originales del v16.
# Estos puestos están en la isla inicial; no se sustituyen por los seis destinos.
CENTRAL_MISSION_HEADS = (
    {"zone": "Isla_Wano", "dir": (1, 1), "rgb": (183, 45, 55),
     "outfit": (60, 80, 140), "hair": (30, 30, 40)},
    {"zone": "Isla_Marineford", "dir": (-1, 1), "rgb": (40, 80, 160),
     "outfit": (245, 245, 250), "hair": (200, 150, 60)},
    {"zone": "Isla_Alabasta", "dir": (-1, -1), "rgb": (60, 140, 220),
     "outfit": (235, 205, 150), "hair": (90, 60, 40)},
    {"zone": "Isla_PunkHazard", "dir": (1, -1), "rgb": (255, 110, 30),
     "outfit": (225, 230, 235), "hair": (255, 255, 255)},
)

# Los seis destinos en el orden narrativo confirmado del primer mundo.

# ======================================================================
# Todas las funciones, builders y datos de v19 quedan definidos antes
# de ejecutar main(). Ningun archivo anterior se sobrescribe.
# ======================================================================


# ======================================================================
# HUB ISLA v22 - reconstruccion de cuatro mapas con composicion completa
# Inspiracion ambiental transformada en escenarios originales.
# No introduce jefes, misiones, retos, secretos ni sistemas no definidos.
# ======================================================================


# Perfiles propios para la silueta de cada mapa.
_v22_previous_radius = v12_radius

def v12_radius(profile, angle, radius=None):
    r0 = float(radius or R_ISLE)
    wob = 1.0 + 0.016 * math.sin(3.0 * angle + 0.4) + 0.012 * math.sin(7.0 * angle - 0.7)
    if profile == "brava_v22":
        return r0 * (0.965 + 0.024 * math.sin(2.0 * angle + 0.7)
                     + 0.018 * math.cos(5.0 * angle - 0.2)
                     - 0.055 * math.exp(-((v12_wrap_angle(angle + 0.15) / 0.42) ** 2)))
    if profile == "bosque_v22":
        return r0 * (0.945 + 0.035 * math.sin(5.0 * angle + 0.1)
                     + 0.025 * math.cos(3.0 * angle - 0.7)
                     + 0.014 * math.sin(9.0 * angle))
    return _v22_previous_radius(profile, angle, r0)


# ---------- Paletas de entorno: materiales mates, metal y acentos controlados ----------
V22_SKY_STONE = (196, 215, 225)
V22_SKY_LIGHT = (235, 239, 225)
V22_SKY_GOLD = (218, 174, 76)
V22_SKY_GOLD_DARK = (148, 105, 48)
V22_SKY_GREEN = (82, 143, 111)
V22_SKY_JADE = (100, 169, 148)
V22_SKY_CLIFF = (99, 132, 158)
V22_SKY_CLOUD = (220, 237, 244)
V22_SKY_BLUE = (105, 183, 217)

V22_BRAVA_STONE = (178, 169, 148)
V22_BRAVA_LIGHT = (220, 211, 190)
V22_BRAVA_ROOF = (156, 77, 58)
V22_BRAVA_ROOF_DARK = (99, 54, 50)
V22_BRAVA_WATER = (36, 119, 150)
V22_BRAVA_EDGE = (74, 109, 124)
V22_BRAVA_COPPER = (174, 111, 66)
V22_BRAVA_JADE = (111, 157, 145)
V22_BRAVA_IVORY = (225, 222, 204)

V22_GLOOM_STONE = (68, 73, 82)
V22_GLOOM_STONE_LIGHT = (100, 105, 113)
V22_GLOOM_DARK = (32, 38, 48)
V22_GLOOM_WOOD = (66, 49, 48)
V22_GLOOM_IRON = (79, 83, 91)
V22_GLOOM_MIST = (126, 145, 159)
V22_GLOOM_MOSS = (70, 91, 79)
V22_GLOOM_WINDOW = (188, 156, 112)

V22_MANGROVE_BARK = (102, 79, 57)
V22_MANGROVE_BARK_LIGHT = (142, 106, 73)
V22_MANGROVE_LEAF = (66, 139, 94)
V22_MANGROVE_LEAF_LIGHT = (112, 174, 111)
V22_MANGROVE_LEAF_DARK = (42, 105, 83)
V22_MANGROVE_WATER = (46, 137, 157)
V22_MANGROVE_STONE = (189, 184, 157)
V22_MANGROVE_ROOF = (177, 104, 76)
V22_MANGROVE_BUBBLE = (186, 229, 232)
V22_MANGROVE_BUBBLE_PINK = (230, 192, 213)


# ---------- Piezas reutilizables para arquitectura y siluetas ----------

def v22_house(root, name, x, y, w, d, h, wall, roof, trim, floors=2,
              yaw=0.0, stilts=False, foundation=V22_BRAVA_STONE, z=0.0):
    """Casa modular de ciudad: zocalo, plantas, ventanas profundas y cubierta inclinada."""
    g = sgroup(root, name, (x, y, z), yaw)
    base_z = 4.0 if stilts else 1.8
    if stilts:
        for sx in (-1, 1):
            for sy in (-1, 1):
                cyl(f"Pilar{sx}_{sy}", 2.2, 15.0,
                    (sx * (w * 0.38), sy * (d * 0.36), -4.5),
                    V22_BRAVA_EDGE, g, verts=10, rough=0.86)
    box("Zocalo", (w + 8, d + 8, 3.2), (0, 0, base_z), foundation, g, bevel=0.0)
    floor_h = max(11.0, h / max(1, floors))
    for floor in range(floors):
        zc = base_z + 2.2 + floor_h * (floor + 0.5)
        box(f"Volumen{floor}", (w, d, floor_h), (0, 0, zc), wall, g, bevel=0.25)
        # Fachada principal con vanos oscuros y marcos verticales.
        for col in range(3):
            xx = -w * 0.30 + col * w * 0.30
            box(f"Ventana{floor}_{col}", (w * 0.12, 0.8, floor_h * 0.40),
                (xx, -d * 0.505, zc + 0.1), V22_BRAVA_ROOF_DARK, g, bevel=0.0)
            for side in (-1, 1):
                box(f"Marco{floor}_{col}_{side}", (1.0, 1.5, floor_h * 0.45),
                    (xx + side * w * 0.067, -d * 0.53, zc + 0.1), trim, g, bevel=0.0)
        box(f"Friso{floor}", (w + 2, d + 2, 1.5),
            (0, 0, base_z + 2.2 + floor_h * (floor + 1)), trim, g, bevel=0.0)
    # Techo de cuatro faldones y alero pronunciado.
    roof_z = base_z + 2.2 + floor_h * floors
    box("Alero", (w + 12, d + 12, 2.5), (0, 0, roof_z + 1.0), roof, g, bevel=0.0)
    cone("Cubierta", max(w, d) * 0.53, 0.0, max(9.0, h * 0.32),
         (0, 0, roof_z + 7.0), roof, g, rot=(0, 0, math.pi / 4), verts=4, rough=0.78)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cyl(f"Esquina{sx}_{sy}", 1.4, floor_h * floors + 2,
                (sx * (w * 0.46), sy * (d * 0.46), base_z + 2.0 + floor_h * floors * 0.5),
                trim, g, verts=8)
    return g


def v22_bridge(root, name, a, b, z, width=14.0, deck=V22_BRAVA_STONE,
               rail=V22_BRAVA_COPPER, supports=4):
    """Pasarela interna entre dos barrios, con vigas, soportes y barandillas."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    if length < 1.0:
        return None
    yaw = math.atan2(dy, dx)
    mx, my = (a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5
    g = sgroup(root, name, (mx, my, z), yaw)
    box("Tablero", (length, width, 4.0), (0, 0, 0), deck, g, bevel=0.0)
    box("VigaInferior", (length, 3.0, 5.0), (0, 0, -4.0), rail, g, bevel=0.0)
    for side in (-1, 1):
        box(f"Barandilla{side}", (length, 1.5, 5.0),
            (0, side * (width * 0.5 - 0.8), 3.5), rail, g, bevel=0.0)
        for k in range(supports + 1):
            px = -length * 0.46 + k * (length * 0.92 / max(1, supports))
            box(f"Poste{side}_{k}", (1.5, 1.5, 5.6),
                (px, side * (width * 0.5 - 0.8), 3.6), rail, g, bevel=0.0)
    for k in range(supports + 1):
        px = -length * 0.44 + k * (length * 0.88 / max(1, supports))
        cyl(f"PilarAgua{k}", 2.8, max(8.0, z - 4.0),
            (px, 0, -(z - 4.0) * 0.5 - 2.0), V22_BRAVA_EDGE, g, verts=10)
    return g


def v22_arch_ring(root, name, radius, height, thickness, stone, trim,
                  segments=48, center=(0.0, 0.0), z=0.0, gaps=()):
    """Muralla poligonal segmentada; gaps contiene angulos centrales que quedan abiertos."""
    cx, cy = center
    chord = 2.0 * radius * math.sin(math.pi / segments)
    for i in range(segments):
        a = i * 2.0 * math.pi / segments
        if any(abs(v12_wrap_angle(a - gap)) < (2.0 * math.pi / segments) * 1.65 for gap in gaps):
            continue
        x, y = cx + math.cos(a) * radius, cy + math.sin(a) * radius
        yaw = a + math.pi / 2.0
        box(f"{name}_Tramo{i:02d}", (chord + 1.8, thickness, height),
            (x, y, z + height * 0.5), stone, root, rot=(0, 0, yaw), bevel=0.0)
        if i % 2 == 0:
            box(f"{name}_Coronacion{i:02d}", (chord * 0.42, thickness + 3.0, 4.0),
                (x, y, z + height + 2.0), trim, root, rot=(0, 0, yaw), bevel=0.0)
    return chord


def v22_mangrove(root, name, x, y, height, radius, seed, platforms=True):
    """Manglar monumental: tronco alto, raices contrafuertes y copas escalonadas."""
    rng = random.Random(seed)
    g = sgroup(root, name, (x, y, 0.0), rng.uniform(-0.15, 0.15))
    trunk_r = radius * 0.27
    cone("TroncoPrincipal", trunk_r, trunk_r * 0.46, height,
         (0, 0, height * 0.5), V22_MANGROVE_BARK, g, verts=18, rough=0.94)
    # Raices radiales anchas, visibles desde el nivel del agua.
    for i in range(7):
        a = i * 2.0 * math.pi / 7.0 + rng.uniform(-0.12, 0.12)
        length = radius * rng.uniform(0.82, 1.13)
        cone(f"RaizContrafuerte{i}", trunk_r * 0.62, 1.2, length,
             (math.cos(a) * length * 0.42, math.sin(a) * length * 0.42, 4.0),
             V22_MANGROVE_BARK_LIGHT, g,
             rot=(math.sin(a) * 0.18, -math.cos(a) * 0.18, a), verts=10, rough=0.96)
    # Ramas abiertas bajo las copas para que se lea la escala del arbol.
    for i in range(5):
        a = i * 2.0 * math.pi / 5.0
        length = radius * rng.uniform(0.62, 0.86)
        cone(f"Rama{i}", trunk_r * 0.36, 2.2, length,
             (math.cos(a) * length * 0.36, math.sin(a) * length * 0.36, height * 0.72),
             V22_MANGROVE_BARK, g,
             rot=(math.sin(a) * 0.82, -math.cos(a) * 0.82, a), verts=9, rough=0.94)
    # Copas en varios niveles, no una esfera unica.
    for i in range(8):
        a = i * 2.0 * math.pi / 8.0
        dist = radius * rng.uniform(0.38, 0.70)
        z = height * rng.uniform(0.78, 0.98)
        size = radius * rng.uniform(0.28, 0.43)
        ico(f"Copa{i}", size,
            (math.cos(a) * dist, math.sin(a) * dist, z),
            V22_MANGROVE_LEAF if i % 2 else V22_MANGROVE_LEAF_LIGHT,
            g, scale=(1.12, 0.92, 0.76), sub=2, smooth=True, rough=0.93)
    ball("NucleoCopa", radius * 0.38, (0, 0, height * 0.92),
         V22_MANGROVE_LEAF_DARK, g, scale=(1.0, 1.0, 0.82), rough=0.95)
    if platforms:
        for level, scale in ((0, 0.66), (1, 0.54)):
            z = height * (0.32 + level * 0.23)
            torus(f"PlataformaAnular{level}", radius * scale, 3.0,
                  (0, 0, z), V22_MANGROVE_STONE, g, ns=56, nm=7, rough=0.82)
            for k in range(8):
                a = k * 2.0 * math.pi / 8.0
                px, py = math.cos(a) * radius * scale, math.sin(a) * radius * scale
                cyl(f"ColumnaPlataforma{level}_{k}", 2.5, 10.0,
                    (px, py, z - 6.0), V22_MANGROVE_BARK, g, verts=10)
    return g


def v22_bubble(root, name, x, y, z, radius, seed):
    """Burbuja grande con reflejo orbital; material opalino sin transparencia falsa."""
    palette = (V22_MANGROVE_BUBBLE, V22_MANGROVE_BUBBLE_PINK, (216, 221, 239))
    rgb = palette[seed % len(palette)]
    ball(name, radius, (x, y, z), rgb, root, scale=(1.0, 1.0, 1.04),
         rough=0.16, glow=0.12)
    torus(f"{name}_Brillo", radius * 0.73, max(0.35, radius * 0.026),
          (x, y - radius * 0.28, z + radius * 0.05), (245, 250, 249), root,
          rot=(math.radians(22), math.radians(62), 0.0), ns=28, nm=5,
          rough=0.18, glow=0.28)


def v22_dead_tree(root, name, x, y, height, seed, girth=8.0):
    """Arbol seco con ramas angulosas y copa ausente, para un bosque de silueta quebrada."""
    rng = random.Random(seed)
    g = sgroup(root, name, (x, y, 0.0), rng.uniform(-0.3, 0.3))
    cone("Tronco", girth, girth * 0.36, height,
         (0, 0, height * 0.5), V22_GLOOM_WOOD, g, verts=9, rough=0.98)
    for i in range(5):
        a = i * 2.0 * math.pi / 5.0 + rng.uniform(-0.2, 0.2)
        length = height * rng.uniform(0.22, 0.38)
        cone(f"Rama{i}", girth * 0.42, 0.6, length,
             (math.cos(a) * length * 0.36, math.sin(a) * length * 0.36,
              height * rng.uniform(0.62, 0.84)),
             V22_GLOOM_WOOD, g,
             rot=(math.sin(a) * 0.95, -math.cos(a) * 0.95, a), verts=7, rough=0.98)
    return g


def v22_chain_line(root, name, a, b, links=24, radius=2.2, metal=V22_GLOOM_IRON):
    """Cadena escenica de grandes eslabones entre torres; sin mecanica asociada."""
    dx, dy, dz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    length = math.sqrt(dx * dx + dy * dy + dz * dz)
    yaw = math.atan2(dy, dx)
    pitch = math.atan2(dz, math.hypot(dx, dy))
    for i in range(links):
        t = (i + 0.5) / links
        x, y, z = a[0] + dx * t, a[1] + dy * t, a[2] + dz * t
        torus(f"{name}_Eslabon{i:02d}", radius, radius * 0.28, (x, y, z),
              metal, root, rot=(math.pi / 2.0 - pitch, 0.0, yaw + (i % 2) * 0.35),
              ns=10, nm=5, rough=0.65)


def v22_ferris_wheel(root, name, x, y, z, radius, frame, cabin):
    """Rueda panoramica vertical con radios y cabinas; hito de parque, no sistema funcional."""
    torus(f"{name}_Aro", radius, 3.0, (x, y, z),
          frame, root, rot=(math.pi / 2.0, 0.0, 0.0), ns=64, nm=8)
    for i in range(12):
        a = i * 2.0 * math.pi / 12.0
        px, pz = x + math.cos(a) * radius, z + math.sin(a) * radius
        box(f"{name}_Radio{i}", (radius * 1.88, 2.2, 2.2),
            (x, y, z), frame, root, rot=(0.0, a, 0.0), bevel=0.0)
        ball(f"{name}_Cabina{i}", 4.0, (px, y, pz), cabin,
             root, scale=(1.0, 0.82, 1.0), rough=0.4)
    for side in (-1, 1):
        box(f"{name}_Soporte{side}", (5.0, 5.0, radius * 0.95),
            (x + side * radius * 0.28, y, z * 0.5), frame,
            root, rot=(0.0, 0.0, side * 0.25), bevel=0.0)
    cyl(f"{name}_Eje", 6.0, 15.0, (x, y, z), cabin, root,
        rot=(math.pi / 2.0, 0.0, 0.0), verts=20)


def v22_step_pyramid(root, name, x, y, base_w, base_d, stone, trim, floors=5):
    """Plataforma ceremonial de niveles escalonados con fachadas, escalinatas y remate."""
    for i in range(floors):
        scale = 1.0 - i * 0.145
        w, d = base_w * scale, base_d * scale
        h = 15.0 if i < 3 else 12.0
        z = 2.0 + i * 15.0 + h * 0.5
        box(f"{name}_Nivel{i}", (w, d, h), (x, y, z),
            stone if i % 2 == 0 else trim, root, bevel=0.0)
        for side in (-1, 1):
            for k in range(5):
                px = x - w * 0.38 + k * w * 0.19
                box(f"{name}_Pilastra{i}_{side}_{k}", (2.2, 2.2, h + 3.0),
                    (px, y + side * (d * 0.5 - 2.2), z), trim, root, bevel=0.0)
    top_z = 2.0 + (floors - 1) * 15.0 + 16.0
    for side in (-1, 1):
        for step in range(12):
            yy = y - base_d * 0.5 - 3.0 + step * 3.0
            zz = 2.0 + step * 1.35
            box(f"{name}_Escalon{side}_{step}", (base_w * 0.19, 3.6, 2.0),
                (x + side * base_w * 0.28, yy, zz), trim, root, bevel=0.0)
    box(f"{name}_SantuarioSuperior", (base_w * 0.31, base_d * 0.29, 28.0),
        (x, y, top_z + 14.0), V22_SKY_LIGHT, root, bevel=0.0)
    cone(f"{name}_Remate", base_w * 0.16, 0.0, 22.0,
         (x, y, top_z + 39.0), trim, root, verts=4)
    return top_z + 28.0


def v22_waterfront_district(root, name, cx, cy, radius, count, seed):
    """Manzanas de casas escalonadas que siguen una curva de canal."""
    rng = random.Random(seed)
    for i in range(count):
        a = i * 2.0 * math.pi / count + rng.uniform(-0.09, 0.09)
        r = radius + rng.uniform(-14.0, 14.0)
        x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
        tangent = a + math.pi / 2.0
        w, d = rng.uniform(23, 34), rng.uniform(22, 33)
        floors = rng.choice((2, 2, 3))
        v22_house(root, f"{name}_Casa{i:02d}", x, y, w, d,
                  rng.uniform(24, 38), V22_BRAVA_LIGHT if i % 2 else V22_BRAVA_STONE,
                  V22_BRAVA_ROOF if i % 3 else V22_BRAVA_ROOF_DARK,
                  V22_BRAVA_COPPER, floors=floors, yaw=tangent,
                  stilts=(i % 3 == 0))
    return count


# ======================================================================
# ======================================================================


# ======================================================================
# 2) ASTILLEROS BRAVA - ciudad de canales y distrito judicial monumental
# ======================================================================

def astilleros_brava_island(seed):
    rng = random.Random(seed)
    root = group("Isla_Enies_Lobby", (0, 0, 0))
    v12_landmass(root, "EniesLobby_Terreno", "brava_v22",
                 V22_BRAVA_STONE, V22_BRAVA_EDGE, V22_BRAVA_ROOF_DARK, (42, 55, 67), seed)
    # Water Seven adaptado como ciudad que crece por terrazas sobre el agua.
    city_x, city_y = -105.0, 8.0
    ground(root, "Brava_LagunaInterior", city_x, city_y, 78, V22_BRAVA_WATER, seed + 1,
           sx=1.05, sy=0.93, noise=0.015, rough=0.15, glow=0.08)
    for radius, color, minor in ((88, V22_BRAVA_IVORY, 7.0), (151, V22_BRAVA_EDGE, 8.0),
                                 (220, V22_BRAVA_STONE, 5.5)):
        torus(f"Brava_CanalAnillo_{radius}", radius, minor,
              (city_x, city_y, 1.2), color, root, ns=112, nm=8, rough=0.18)
    # Puentes cortos y plazas radiales conectan los barrios entre canales.
    for i, a in enumerate((0.0, math.pi * 0.5, math.pi, math.pi * 1.5)):
        x1, y1 = city_x + math.cos(a) * 75, city_y + math.sin(a) * 75
        x2, y2 = city_x + math.cos(a) * 160, city_y + math.sin(a) * 160
        v22_bridge(root, f"Brava_PuenteAnular{i}", (x1, y1), (x2, y2), 8.0,
                   width=18, deck=V22_BRAVA_LIGHT, rail=V22_BRAVA_COPPER, supports=4)
    # El gran elevador/fuente es el centro visual de la ciudad.
    cyl("Brava_Fuente_PlataformaBaja", 76, 8, (city_x, city_y, 9), V22_BRAVA_EDGE, root, verts=80)
    cyl("Brava_Fuente_PlataformaMedia", 54, 8, (city_x, city_y, 22), V22_BRAVA_LIGHT, root, verts=72)
    cyl("Brava_Fuente_PlataformaAlta", 32, 8, (city_x, city_y, 35), V22_BRAVA_IVORY, root, verts=64)
    torus("Brava_Fuente_AroBajo", 69, 3.5, (city_x, city_y, 14), V22_BRAVA_COPPER, root, ns=88, nm=7)
    torus("Brava_Fuente_AroAlto", 43, 2.5, (city_x, city_y, 28), V22_BRAVA_JADE, root, ns=80, nm=7)
    cyl("Brava_FuenteColumna", 12, 82, (city_x, city_y, 79), V22_BRAVA_IVORY, root, verts=32)
    cone("Brava_FuenteRemate", 26, 4, 44, (city_x, city_y, 136), V22_BRAVA_JADE, root, verts=12)
    for i in range(12):
        a = i * 2.0 * math.pi / 12
        x, y = city_x + math.cos(a) * 50, city_y + math.sin(a) * 50
        box(f"Brava_FuenteContrafuerte{i}", (7, 7, 26), (x, y, 34),
            V22_BRAVA_COPPER, root, rot=(0, 0, a), bevel=0.0)
    # Distritos residenciales de tres alturas alrededor de los anillos de agua.
    v22_waterfront_district(root, "Brava_BarrioBajo", city_x, city_y, 113, 18, seed + 10)
    v22_waterfront_district(root, "Brava_BarrioAlto", city_x, city_y, 192, 24, seed + 20)
    # Mercado y plaza de gremios con casas abiertas a los canales.
    v13_flagstone_court(root, "Brava_PlazaGremios", -70, -228, 112, 74,
                        V22_BRAVA_LIGHT, V22_BRAVA_COPPER, z=0.35, rows=8)
    v22_house(root, "Brava_CasaDeGremios", -70, -228, 72, 48, 38,
              V22_BRAVA_IVORY, V22_BRAVA_ROOF, V22_BRAVA_COPPER, floors=3, yaw=0.0)
    for i, (x, y) in enumerate(((-184, -226), (-145, -274), (-15, -278), (42, -218))):
        v22_house(root, f"Brava_PuestoMercado{i}", x, y, 26, 24, 20,
                  V22_BRAVA_LIGHT, V22_BRAVA_ROOF_DARK, V22_BRAVA_COPPER,
                  floors=1, yaw=rng.uniform(-0.25, 0.25))
    # Barrio de astilleros separado de los canales de vivienda: diques y andamios.
    ground(root, "Brava_DarsenaDeConstruccion", -240, 220, 55, V22_BRAVA_WATER, seed + 30,
           sx=1.2, sy=0.7, noise=0.012, rough=0.14)
    v15_dock(root, "Brava_MuelleNorte", -240, 220, 112, 22, 0.0,
             V22_BRAVA_EDGE, V22_BRAVA_COPPER, z=1.0, piles=9)
    v15_dock(root, "Brava_MuelleOeste", -240, 220, 78, 18, math.pi / 2,
             V22_BRAVA_STONE, V22_BRAVA_IVORY, z=1.0, piles=7)
    v15_crane(root, "Brava_GruaPortalPrincipal", -240, 220, 102, 64,
              V22_BRAVA_ROOF_DARK, V22_BRAVA_COPPER, yaw=0.0, z=1.2)
    v15_crane(root, "Brava_GruaSecundaria", -185, 288, 70, 46,
              V22_BRAVA_EDGE, V22_BRAVA_COPPER, yaw=0.18, z=1.0)
    # Casco en reparacion: masa naval estilizada, gradas y quilla.
    g = sgroup(root, "Brava_CascoEnConstruccion", (-240, 220, 4.0), 0.0)
    ico("Casco", 54, (0, 0, 6), V22_BRAVA_ROOF_DARK, g,
        scale=(1.4, 0.65, 0.45), sub=2, rough=0.65)
    box("Cubierta", (88, 26, 4), (0, 0, 21), V22_BRAVA_STONE, g, bevel=0.0)
    for i in range(6):
        x = -34 + i * 13.6
        box(f"Costilla{i}", (3, 30, 18), (x, 0, 10),
            V22_BRAVA_COPPER, g, bevel=0.0)
    # Via de tren maritimo y estacion: corredor de transporte, sin animacion ni sistema.
    rail_pts = [(-395, -120), (-340, -176), (-265, -205), (-190, -200),
                (-110, -178), (-32, -132), (26, -76), (58, -14)]
    for i, (a, b) in enumerate(zip(rail_pts, rail_pts[1:])):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        yaw = math.atan2(dy, dx)
        mx, my = (a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5
        for side in (-1, 1):
            box(f"Brava_ViaTren_{i}_{side}", (length + 2, 1.5, 1.8),
                (mx - math.sin(yaw) * side * 4.0, my + math.cos(yaw) * side * 4.0, 4.5),
                V22_BRAVA_COPPER, root, rot=(0, 0, yaw), bevel=0.0)
    v22_house(root, "Brava_EstacionMar", -352, -104, 54, 34, 26,
              V22_BRAVA_IVORY, V22_BRAVA_ROOF_DARK, V22_BRAVA_COPPER, floors=2)
    # Enies Lobby reimaginado como recinto judicial elevado y separado de Water 7.
    court_x, court_y = 238.0, 78.0
    torus("Brava_AnilloCascada", 112, 15, (court_x, court_y, 0.8),
          V22_BRAVA_WATER, root, ns=112, nm=10, rough=0.14, glow=0.12)
    # Cortina de agua vertical bajo la isla elevada, visible desde el exterior.
    for i in range(32):
        a = i * 2.0 * math.pi / 32.0
        x, y = court_x + math.cos(a) * 112, court_y + math.sin(a) * 112
        chord = 2.0 * 112 * math.sin(math.pi / 32.0)
        box(f"Brava_CascadaJudicial{i:02d}", (chord + 1.5, 2.4, 48),
            (x, y, -13.0), V22_BRAVA_WATER, root,
            rot=(0.0, 0.0, a + math.pi / 2.0), bevel=0.0, rough=0.16, glow=0.10)
    cyl("Brava_RecintoJudicial_Base", 106, 24, (court_x, court_y, 18),
        V22_BRAVA_EDGE, root, verts=96, rough=0.82)
    cyl("Brava_RecintoJudicial_Terraza", 91, 4, (court_x, court_y, 32),
        V22_BRAVA_IVORY, root, verts=96, rough=0.75)
    torus("Brava_RecintoJudicial_Corona", 91, 3.0, (court_x, court_y, 35),
          V22_BRAVA_COPPER, root, ns=96, nm=8)
    v22_step_pyramid(root, "Brava_PalacioDeJusticia", court_x, court_y + 5,
                     112, 90, V22_BRAVA_IVORY, V22_BRAVA_JADE, floors=4, z_base=34.0)
    # Palacio central, dos torres de ley y una torre posterior de vigilancia.
    for i, dx in enumerate((-53, 53)):
        cyl(f"Brava_TorreJudicial{i}", 13, 98, (court_x + dx, court_y + 5, 83),
            V22_BRAVA_IVORY, root, verts=20)
        cone(f"Brava_TorreJudicialCima{i}", 18, 0, 28,
             (court_x + dx, court_y + 5, 145), V22_BRAVA_JADE, root, verts=8)
        torus(f"Brava_TorreJudicialAro{i}", 13, 2.4,
              (court_x + dx, court_y + 5, 124), V22_BRAVA_COPPER, root, ns=40, nm=7)
    cyl("Brava_TorreDeLey", 16, 128, (court_x, court_y + 58, 91),
        V22_BRAVA_EDGE, root, verts=20)
    cone("Brava_TorreDeLeyCorona", 23, 0, 35,
         (court_x, court_y + 58, 172), V22_BRAVA_COPPER, root, verts=8)
    # Pasarela principal desde el distrito urbano al recinto judicial.
        # Dos puentes levantados cruzan la zona de cascada y unen los distritos dentro del mapa.
    v22_bridge(root, "Brava_PuenteJudicialOeste", (50, 8), (132, 68), 19,
               width=20, deck=V22_BRAVA_IVORY, rail=V22_BRAVA_COPPER, supports=2)
    v22_bridge(root, "Brava_PuenteJudicialSur", (150, -20), (205, -20), 19,
               width=18, deck=V22_BRAVA_IVORY, rail=V22_BRAVA_COPPER, supports=2)
    v16_monument_gate(root, "Brava_PuertaDelTribunal", 238, -17, 72, 43, 18,
                      V22_BRAVA_IVORY, V22_BRAVA_COPPER, V22_BRAVA_JADE, yaw=0.0, z=32)
    # Faros, torres de agua y depósitos completan el perfil industrial del puerto.
    for i, (x, y, h) in enumerate(((-350, 285, 53), (-170, 314, 42), (10, 332, 38), (345, -190, 46))):
        cyl(f"Brava_Deposito{i}", 10, h, (x, y, h * 0.5), V22_BRAVA_EDGE, root, verts=16)
        torus(f"Brava_DepositoAro{i}", 10, 1.6, (x, y, h - 4), V22_BRAVA_COPPER, root, ns=28, nm=6)
        cone(f"Brava_DepositoTecho{i}", 12, 0, 12, (x, y, h + 5), V22_BRAVA_ROOF, root, verts=8)
    empty_at(root, "Hito_Brava_FuenteCentral", city_x, city_y, 4, size=1.7)
    empty_at(root, "Hito_Brava_Astillero", -240, 220, 4, size=1.5)
    empty_at(root, "Hito_Brava_RecintoJudicial", court_x, court_y, 37, size=1.7)
    return root


# ======================================================================
# 3) BOSQUE ESPECTRAL - navio-fortaleza, bosque muerto y mansion
# ======================================================================

def bosque_espectral_island(seed):
    rng = random.Random(seed)
    root = group("Isla_Triller_Park", (0, 0, 0))
    v12_landmass(root, "TrillerPark_CascoIsla", "bosque_v22",
                 V22_GLOOM_DARK, V22_GLOOM_STONE, V22_GLOOM_STONE_LIGHT, (22, 28, 38), seed)
    # Silueta de muralla exterior con una gran boca de entrada hacia el oeste.
    v22_arch_ring(root, "Bosque_MurallaExterior", 358, 35, 20,
                  V22_GLOOM_STONE, V22_GLOOM_IRON, segments=56, gaps=(math.pi,))
    v22_arch_ring(root, "Bosque_MurallaInterior", 270, 24, 14,
                  V22_GLOOM_STONE_LIGHT, V22_GLOOM_IRON, segments=44,
                  gaps=(math.pi, 0.0, math.pi * 0.5))
    # Torres en el perimetro, remates rotos y contrafuertes inclinados.
    for i in range(12):
        a = i * 2.0 * math.pi / 12.0
        if i == 6:  # deja libre el hueco de la boca oeste
            continue
        x, y = math.cos(a) * 358, math.sin(a) * 358
        h = 44 + (i % 3) * 12
        cyl(f"Bosque_TorreExterior{i}", 10, h, (x, y, h * 0.5),
            V22_GLOOM_STONE_LIGHT, root, verts=12)
        cone(f"Bosque_TorreExteriorPunta{i}", 14, 0, 22,
             (x, y, h + 10), V22_GLOOM_DARK, root, verts=8)
        box(f"Bosque_BalconTorre{i}", (25, 25, 4), (x, y, h * 0.55),
            V22_GLOOM_IRON, root, bevel=0.0)
    # Boca del navio: dos torres, arco pesado, quilla y dientes de piedra.
    v16_monument_gate(root, "Bosque_BocaDelNavio", -355, 0, 98, 62, 26,
                      V22_GLOOM_STONE_LIGHT, V22_GLOOM_IRON, V22_GLOOM_WINDOW, yaw=0.0)
    ico("Bosque_PopaProaEsculpida", 62, (-385, 0, 25), V22_GLOOM_DARK, root,
        scale=(0.55, 1.55, 0.72), sub=2, rough=0.92)
    for side in (-1, 1):
        for k in range(5):
            cone(f"Bosque_DienteBoca{side}_{k}", 5.0, 0.5, 22,
                 (-340 + k * 5, side * (31 + (k % 2) * 3), 34),
                 V22_GLOOM_STONE_LIGHT, root, rot=(0.15 * side, 0.0, 0.0), verts=8)
    # Torres altas de amarre y cadenas que convergen hacia la mansion.
    chain_towers = []
    for i, a in enumerate((math.pi * 0.25, math.pi * 0.75, math.pi * 1.25, math.pi * 1.75)):
        x, y = math.cos(a) * 335, math.sin(a) * 335
        cyl(f"Bosque_TorreAmarre{i}", 8.0, 82, (x, y, 41), V22_GLOOM_IRON, root, verts=14)
        cone(f"Bosque_TorreAmarrePunta{i}", 12, 0, 18, (x, y, 91), V22_GLOOM_STONE, root, verts=8)
        chain_towers.append((x, y, 92))
    # Patio anular de agua oscura y pared fragmentada entre bosque y mansion.
    torus("Bosque_FosoInterior", 251, 10, (0, 0, 1.2), (31, 56, 67),
          root, ns=112, nm=10, rough=0.18)
    for i in range(26):
        a = i * 2.0 * math.pi / 26.0
        if abs(v12_wrap_angle(a - math.pi)) < 0.28 or abs(v12_wrap_angle(a)) < 0.25:
            continue
        x, y = math.cos(a) * 268, math.sin(a) * 268
        box(f"Bosque_MuroInteriorRoto{i}", (42, 8, 15 + (i % 3) * 4),
            (x, y, 9), V22_GLOOM_STONE_LIGHT, root,
            rot=(0, 0, a + math.pi / 2), bevel=0.0)
    # Mansion central: gran volumen escalonado con torres, pinaculos y ventanas encendidas.
    manor_x, manor_y = 40.0, 35.0
    box("Bosque_Mansion_Plataforma", (190, 144, 9), (manor_x, manor_y, 5),
        V22_GLOOM_DARK, root, bevel=0.0)
    box("Bosque_Mansion_Cuerpo", (132, 84, 62), (manor_x, manor_y, 42),
        V22_GLOOM_STONE, root, bevel=0.0)
    box("Bosque_Mansion_AlaOeste", (42, 112, 42), (manor_x - 82, manor_y, 32),
        V22_GLOOM_STONE_LIGHT, root, bevel=0.0)
    box("Bosque_Mansion_AlaEste", (42, 112, 42), (manor_x + 82, manor_y, 32),
        V22_GLOOM_STONE_LIGHT, root, bevel=0.0)
    box("Bosque_Mansion_Fachada", (104, 4, 54), (manor_x, manor_y - 43, 42),
        V22_GLOOM_STONE_LIGHT, root, bevel=0.0)
    box("Bosque_Mansion_Portal", (23, 2, 31), (manor_x, manor_y - 46, 25),
        V22_GLOOM_DARK, root, bevel=0.0)
    box("Bosque_Mansion_TejadoCentral", (146, 98, 9), (manor_x, manor_y, 78),
        V22_GLOOM_IRON, root, bevel=0.0)
    for i in range(9):
        x = manor_x - 48 + i * 12
        box(f"Bosque_Mansion_Ventana{i}", (5.5, 1.8, 20),
            (x, manor_y - 45, 50), V22_GLOOM_WINDOW, root,
            bevel=0.0, glow=0.18, rough=0.42)
    for i, (dx, dy, height) in enumerate(((-80, -52, 92), (80, -52, 108),
                                          (-80, 52, 96), (80, 52, 114))):
        cyl(f"Bosque_Mansion_Torre{i}", 13, height, (manor_x + dx, manor_y + dy, height * 0.5),
            V22_GLOOM_STONE_LIGHT, root, verts=16)
        cone(f"Bosque_Mansion_TorreTecho{i}", 18, 0, 32,
             (manor_x + dx, manor_y + dy, height + 14), V22_GLOOM_DARK, root, verts=8)
        torus(f"Bosque_Mansion_Cornisa{i}", 13, 2.2,
              (manor_x + dx, manor_y + dy, height - 12), V22_GLOOM_IRON, root, ns=32, nm=6)
    cyl("Bosque_Mansion_TorreReloj", 19, 126, (manor_x, manor_y + 20, 116),
        V22_GLOOM_STONE_LIGHT, root, verts=20)
    cone("Bosque_Mansion_TorreRelojTecho", 26, 0, 42,
         (manor_x, manor_y + 20, 199), V22_GLOOM_DARK, root, verts=8)
    torus("Bosque_Mansion_Reloj", 13, 2.2, (manor_x, manor_y - 0.6, 142),
          V22_GLOOM_WINDOW, root, rot=(math.pi / 2, 0, 0), ns=40, nm=7)
    # Escalinata frontal y avenida despejada desde la boca al patio.
    for i in range(18):
        w = 34 + i * 2.4
        y = -62 + i * 5.8
        z = 2 + i * 0.65
        box(f"Bosque_Escalinata{i}", (w, 5.8, 2.0), (manor_x, y, z),
            V22_GLOOM_STONE_LIGHT, root, bevel=0.0)
    v15_route(root, "Bosque_AvenidaDeLaNiebla",
              [(-340, 0), (-292, 0), (-245, 3), (-198, 10), (-150, 16),
               (-105, 20), (-48, 26), (manor_x - 20, manor_y - 58)],
              18, V22_GLOOM_DARK, V22_GLOOM_STONE_LIGHT, markers=V22_GLOOM_WINDOW)
    # Cadena monumental desde las cuatro torres exteriores hasta las torres de la mansion.
    manor_anchors = ((manor_x - 80, manor_y - 52, 95), (manor_x + 80, manor_y - 52, 110),
                     (manor_x - 80, manor_y + 52, 100), (manor_x + 80, manor_y + 52, 116))
    for i, (a, b) in enumerate(zip(chain_towers, manor_anchors)):
        v22_chain_line(root, f"Bosque_CadenaAmarre{i}", a, b, links=24, radius=2.8)
    # Bosque muerto denso en anillos, con un corredor de llegada y claros de arquitectura.
    tree_sites = []
    for ring, count in ((145, 20), (205, 26), (315, 36)):
        for i in range(count):
            a = i * 2.0 * math.pi / count + rng.uniform(-0.06, 0.06)
            r = ring + rng.uniform(-12, 12)
            x, y = math.cos(a) * r, math.sin(a) * r
            if math.hypot(x - manor_x, y - manor_y) < 128:
                continue
            if x < -190 and abs(y) < 42:
                continue
            tree_sites.append((x, y))
    for i, (x, y) in enumerate(tree_sites):
        if i % 2 == 0:
            v22_dead_tree(root, f"Bosque_ArbolMuerto{i:02d}", x, y,
                          rng.uniform(32, 58), seed + 80 + i, girth=rng.uniform(5.5, 9.0))
        else:
            ico(f"Bosque_RocaRaiz{i:02d}", rng.uniform(8, 14), (x, y, 6),
                V22_GLOOM_MOSS, root, scale=(1.3, 0.9, 0.6), sub=1, rough=0.98)
    # Cementerio lateral con mausoleos bajos y estelas; sin iconografia ajena.
    grave_x, grave_y = 178.0, -178.0
    box("Bosque_CementerioBase", (130, 104, 3), (grave_x, grave_y, 1.5),
        V22_GLOOM_DARK, root, bevel=0.0)
    v22_arch_ring(root, "Bosque_CementerioMuro", 70, 9, 4,
                  V22_GLOOM_STONE, V22_GLOOM_IRON, segments=28,
                  center=(grave_x, grave_y), z=2, gaps=(math.pi,))
    for row in range(4):
        for col in range(6):
            x = grave_x - 47 + col * 18
            y = grave_y - 28 + row * 18
            box(f"Bosque_Estela_{row}_{col}", (7, 3.2, 10 + (row + col) % 3 * 2),
                (x, y, 8), V22_GLOOM_STONE_LIGHT, root, bevel=0.0)
            cone(f"Bosque_EstelaPunta_{row}_{col}", 4.0, 0.0, 5.0,
                 (x, y, 15), V22_GLOOM_IRON, root, verts=4)
    for i, (x, y) in enumerate(((145, -218), (205, -218), (235, -155))):
        v13_open_building(root, f"Bosque_Mausoleo{i}", x, y, 30, 22, 16,
                          V22_GLOOM_STONE, V22_GLOOM_IRON, V22_GLOOM_DARK,
                          columns=2)
    # Neblina baja en placas, sin llenar el escenario de esferas.
    for i in range(18):
        a = i * 2.0 * math.pi / 18
        x, y = math.cos(a) * rng.uniform(205, 335), math.sin(a) * rng.uniform(205, 335)
        ball(f"Bosque_BancoNiebla{i}", rng.uniform(18, 29), (x, y, 8 + rng.uniform(-1, 5)),
             V22_GLOOM_MIST, root, scale=(1.9, 1.1, 0.44), rough=0.98)
    empty_at(root, "Hito_Bosque_Mansion", manor_x, manor_y, 4, size=1.8)
    empty_at(root, "Hito_Bosque_Cementerio", grave_x, grave_y, 3, size=1.4)
    return root


# ======================================================================
# ======================================================================


# ---------- Actualizacion de los seis destinos: el resto conserva v21 ----------

# Las cuatro plataformas de mision del hub siguen siendo las del v16.
# Los mapas nuevos se limitan a sus propias colecciones de destino.


# ======================================================================
# HUB ISLA v24 - lectura de acceso, cascada judicial y conexiones de manglar
# ======================================================================


def v22_step_pyramid(root, name, x, y, base_w, base_d, stone, trim,
                     floors=5, z_base=0.0):
    """Plataforma ceremonial escalonada; z_base permite montarla sobre una meseta."""
    for i in range(floors):
        scale = 1.0 - i * 0.145
        w, d = base_w * scale, base_d * scale
        h = 15.0 if i < 3 else 12.0
        z = z_base + 2.0 + i * 15.0 + h * 0.5
        box(f"{name}_Nivel{i}", (w, d, h), (x, y, z),
            stone if i % 2 == 0 else trim, root, bevel=0.0)
        for side in (-1, 1):
            for k in range(5):
                px = x - w * 0.38 + k * w * 0.19
                box(f"{name}_Pilastra{i}_{side}_{k}", (2.2, 2.2, h + 3.0),
                    (px, y + side * (d * 0.5 - 2.2), z), trim, root, bevel=0.0)
    top_z = z_base + 2.0 + (floors - 1) * 15.0 + 16.0
    for side in (-1, 1):
        for step in range(12):
            yy = y - base_d * 0.5 - 3.0 + step * 3.0
            zz = z_base + 2.0 + step * 1.35
            box(f"{name}_Escalon{side}_{step}", (base_w * 0.19, 3.6, 2.0),
                (x + side * base_w * 0.28, yy, zz), trim, root, bevel=0.0)
    box(f"{name}_SantuarioSuperior", (base_w * 0.31, base_d * 0.29, 28.0),
        (x, y, top_z + 14.0), V22_SKY_LIGHT, root, bevel=0.0)
    cone(f"{name}_Remate", base_w * 0.16, 0.0, 22.0,
         (x, y, top_z + 39.0), trim, root, verts=4)
    return top_z + 28.0


def v22_ferris_wheel(root, name, x, y, z, radius, frame, cabin):
    """Rueda vertical con soportes completos desde el suelo hasta el eje."""
    torus(f"{name}_Aro", radius, 3.0, (x, y, z),
          frame, root, rot=(math.pi / 2.0, 0.0, 0.0), ns=64, nm=8)
    for i in range(12):
        a = i * 2.0 * math.pi / 12.0
        px, pz = x + math.cos(a) * radius, z + math.sin(a) * radius
        box(f"{name}_Radio{i}", (radius * 1.88, 2.2, 2.2),
            (x, y, z), frame, root, rot=(0.0, a, 0.0), bevel=0.0)
        ball(f"{name}_Cabina{i}", 4.0, (px, y, pz), cabin,
             root, scale=(1.0, 0.82, 1.0), rough=0.4)
    for side in (-1, 1):
        box(f"{name}_Soporte{side}", (5.0, 5.0, z),
            (x + side * radius * 0.28, y, z * 0.5), frame,
            root, rot=(0.0, 0.0, side * 0.25), bevel=0.0)
    cyl(f"{name}_Eje", 6.0, 15.0, (x, y, z), cabin,
        root, rot=(math.pi / 2.0, 0.0, 0.0), verts=20)


# ======================================================================
# HUB ISLA v24 - ultima pasada de composicion de los cuatro mapas
# ======================================================================


# ======================================================================
# HUB ISLA v25 - reconstruccion de siluetas y composicion de los destinos
# Referencias ambientales: ciudad celeste antigua, metropolis canalizada,
# barco-fortaleza gotico y archipielago de manglares.
# Construccion original: no copia assets, personajes ni planos exactos.
# ======================================================================


_v24_radius = v12_radius

def v12_radius(profile, angle, radius=None):
    """Perfiles polares exclusivos de los cuatro mapas reconstruidos."""
    r0 = float(radius or R_ISLE)
    wob = 1.0 + 0.012 * math.sin(3.0 * angle + 0.3) + 0.009 * math.cos(7.0 * angle - 0.5)
    if profile == "brava_v25":
        return r0 * (0.955 + 0.022 * math.sin(3.0 * angle + 0.55)
                     + 0.018 * math.cos(6.0 * angle - 0.2)
                     - 0.045 * math.exp(-((v12_wrap_angle(angle + 0.05) / 0.42) ** 2)))
    if profile == "bosque_v25":
        # El casco es largo en X y mas estrecho en Y: silueta de navio.
        ellipse = 1.0 / math.sqrt((math.cos(angle) / 1.035) ** 2
                                  + (math.sin(angle) / 0.815) ** 2)
        return r0 * ellipse * (0.985 + 0.010 * math.sin(5.0 * angle + 0.2))
    return _v24_radius(profile, angle, r0)


# ---------- Paletas de entorno: una identidad material por mapa ----------
V25_SKY_STONE = (196, 209, 195)
V25_SKY_OLD = (133, 146, 119)
V25_SKY_GOLD = (213, 171, 75)
V25_SKY_GOLD_LIGHT = (241, 211, 126)
V25_SKY_GOLD_DARK = V22_SKY_GOLD_DARK
V25_SKY_CLIFF = (99, 127, 139)
V25_SKY_CLOUD = (220, 237, 244)
V25_SKY_LEAF = (66, 122, 91)
V25_SKY_LEAF_LIGHT = (112, 163, 117)
V25_SKY_SHRINE = (226, 225, 198)

V25_W7_STONE = (188, 180, 161)
V25_W7_IVORY = (225, 215, 191)
V25_W7_ROOF = (155, 68, 51)
V25_W7_ROOF_DARK = (91, 48, 47)
V25_W7_WATER = (30, 116, 151)
V25_W7_WATER_LIGHT = (81, 169, 190)
V25_W7_COPPER = (173, 111, 67)
V25_W7_TRIM = (120, 139, 137)
V25_W7_SHADOW = (52, 69, 77)

V25_TB_HULL = (38, 42, 52)
V25_TB_HULL_LIGHT = (75, 78, 83)
V25_TB_STONE = (82, 83, 91)
V25_TB_STONE_LIGHT = (116, 113, 116)
V25_TB_WOOD = (66, 49, 48)
V25_TB_IRON = (45, 50, 60)
V25_TB_WATER = (27, 49, 65)
V25_TB_WINDOW = (187, 145, 95)
V25_TB_MIST = (126, 138, 150)

V25_SABA_WATER = (37, 125, 151)
V25_SABA_DEEP = (24, 80, 107)
V25_SABA_ROOT = (116, 83, 53)
V25_SABA_ROOT_LIGHT = (160, 119, 72)
V25_SABA_LEAF = (60, 143, 88)
V25_SABA_LEAF_LIGHT = (110, 181, 115)
V25_SABA_LEAF_DARK = (39, 101, 73)
V25_SABA_STONE = (206, 196, 165)
V25_SABA_ROOF = (180, 101, 77)
V25_SABA_BUBBLE = (192, 230, 235)
V25_SABA_PINK = (235, 192, 214)
V25_SABA_LILAC = (169, 166, 218)


# ---------- Geometria auxiliar: segmentos inclinados, velas y murallas ----------

def v25_segment(root, name, a, b, radius_a, radius_b, rgb, parent=None, verts=12, rough=0.88):
    """Cono entre dos puntos 3D: ramas, raices, vigas y contrafuertes."""
    va, vb = Vector(a), Vector(b)
    delta = vb - va
    if delta.length < 0.01:
        return None
    rotation = delta.to_track_quat("Z", "Y").to_euler()
    mid = (va + vb) * 0.5
    return cone(name, radius_a, radius_b, delta.length, tuple(mid), rgb, parent,
                rot=rotation, verts=verts, rough=rough)


def v25_sail(root, name, x, y, z, width, height, rgb, yaw=0.0):
    """Vela triangular de tela tensada, sin emblemas ni marcas preexistentes."""
    verts = [(-width * 0.5, 0.0, 0.0), (width * 0.5, 0.0, 0.0),
             (width * 0.18, 0.0, height * 0.78), (0.0, 0.0, height)]
    faces = [(0, 1, 2), (0, 2, 3)]
    solid(name, _pydata(verts, faces), (x, y, z), rgb, root,
          rot=(0.0, 0.0, yaw), rough=0.72)
    cyl(f"{name}_Verga", 1.4, width + 7, (x, y, z + 1.0), V25_TB_WOOD,
        root, rot=(0.0, math.pi / 2.0, yaw), verts=10)


def v25_ellipse_wall(root, name, rx, ry, height, thickness, stone, trim,
                     segments=72, z=0.0, opening_angle=None, opening_width=0.0):
    """Muralla sobre una elipse, con hueco real en la zona de entrada."""
    pts = []
    for i in range(segments + 1):
        a = i * 2.0 * math.pi / segments
        pts.append((rx * math.cos(a), ry * math.sin(a), a))
    for i in range(segments):
        x1, y1, a1 = pts[i]
        x2, y2, a2 = pts[i + 1]
        amid = (a1 + a2) * 0.5
        if opening_angle is not None and abs(v12_wrap_angle(amid - opening_angle)) < opening_width:
            continue
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        mx, my = (x1 + x2) * 0.5, (y1 + y2) * 0.5
        yaw = math.atan2(dy, dx)
        box(f"{name}_Tramo{i:02d}", (length + 1.2, thickness, height),
            (mx, my, z + height * 0.5), stone, root,
            rot=(0.0, 0.0, yaw), bevel=0.0)
        if i % 2 == 0:
            box(f"{name}_Crenela{i:02d}", (max(4.0, length * 0.42), thickness + 3.0, 3.2),
                (mx, my, z + height + 1.6), trim, root,
                rot=(0.0, 0.0, yaw), bevel=0.0)


def v25_tiered_tower(root, name, x, y, base_w, base_d, total_h, stone, trim,
                     levels=5, z_base=0.0):
    """Torre monumental con base configurable para plataformas elevadas."""
    floor_h = total_h / levels
    for i in range(levels):
        scale = 1.0 - i * 0.105
        w, d = base_w * scale, base_d * scale
        zc = z_base + i * floor_h + floor_h * 0.5 + 2.0
        box(f"{name}_Cuerpo{i}", (w, d, floor_h), (x, y, zc),
            stone if i % 2 == 0 else V25_W7_IVORY, root, bevel=0.0)
        box(f"{name}_Cornisa{i}", (w + 5.0, d + 5.0, 3.2),
            (x, y, z_base + (i + 1) * floor_h + 2.0), trim, root, bevel=0.0)
        for side in (-1, 1):
            for j in range(3):
                px = x - w * 0.28 + j * w * 0.28
                box(f"{name}_VentanaX{i}_{side}_{j}", (w * 0.11, 1.0, floor_h * 0.36),
                    (px, y + side * (d * 0.5 + 0.8), zc), V25_W7_SHADOW, root, bevel=0.0)
                py = y - d * 0.27 + j * d * 0.27
                box(f"{name}_VentanaY{i}_{side}_{j}", (1.0, d * 0.11, floor_h * 0.36),
                    (x + side * (w * 0.5 + 0.8), py, zc), V25_W7_SHADOW, root, bevel=0.0)
    box(f"{name}_Azotea", (base_w * 0.82, base_d * 0.82, 4.0),
        (x, y, z_base + total_h + 5.0), trim, root, bevel=0.0)
    cone(f"{name}_Remate", max(base_w, base_d) * 0.23, 0.0, 22.0,
         (x, y, z_base + total_h + 18.0), trim, root, verts=8)


def v25_ring_water(root, name, cx, cy, inner_r, outer_r, z, rgb, segments=112):
    """Canal anular de agua relleno, no solo una linea decorativa de borde."""
    verts = []
    for radius in (inner_r, outer_r):
        for i in range(segments):
            a = 2.0 * math.pi * i / segments
            verts.append((cx + math.cos(a) * radius, cy + math.sin(a) * radius, z))
    faces = []
    for i in range(segments):
        j = (i + 1) % segments
        faces.append((i, j, segments + j, segments + i))
    solid(name, _pydata(verts, faces), (0, 0, 0), rgb, root, rough=0.14, glow=0.08)


def v25_arch_column(root, name, x, y, height, radius, stone, cap):
    """Columna con plinto, fuste, capitel y anillo."""
    cyl(f"{name}_Plinto", radius * 1.45, 3.0, (x, y, 1.5), cap, root, verts=16)
    cyl(f"{name}_Fuste", radius, height - 5.0, (x, y, (height + 1.0) * 0.5),
        stone, root, verts=16)
    torus(f"{name}_Capitel", radius * 1.18, radius * 0.22,
          (x, y, height - 2.5), cap, root, ns=24, nm=6)


def v25_mangrove(root, name, x, y, pad_z, height, radius, seed, deck_levels=(0.34, 0.57)):
    """Manglar de escala monumental con raices altas, plataformas y copa en varios pisos."""
    rng = random.Random(seed)
    g = sgroup(root, name, (x, y, pad_z), rng.uniform(-0.09, 0.09))
    trunk = radius * 0.27
    v25_segment(g, "TroncoBase", (0, 0, 0), (0, 0, height * 0.43),
                trunk * 1.42, trunk * 0.95, V25_SABA_ROOT, g, verts=20)
    v25_segment(g, "TroncoMedio", (0, 0, height * 0.40), (radius * 0.08, 0, height * 0.78),
                trunk * 0.96, trunk * 0.55, V25_SABA_ROOT, g, verts=18)
    v25_segment(g, "TroncoAlto", (radius * 0.08, 0, height * 0.76),
                (radius * 0.11, radius * 0.04, height),
                trunk * 0.58, trunk * 0.33, V25_SABA_ROOT_LIGHT, g, verts=16)
    # Contrafuertes que bajan hasta el agua y forman los arcos caracteristicos.
    for i in range(9):
        a = i * 2.0 * math.pi / 9.0
        reach = radius * rng.uniform(0.95, 1.32)
        start = (math.cos(a) * trunk * 0.24, math.sin(a) * trunk * 0.24, height * 0.36)
        end = (math.cos(a) * reach, math.sin(a) * reach, -12.0)
        v25_segment(g, f"RaizArco{i}", start, end,
                    trunk * 0.40, 1.1, V25_SABA_ROOT_LIGHT if i % 3 == 0 else V25_SABA_ROOT,
                    g, verts=10)
    # Ramas y copas horizontales en tres coronas.
    for i in range(7):
        a = i * 2.0 * math.pi / 7.0
        reach = radius * rng.uniform(0.7, 1.05)
        p0 = (radius * 0.05, 0, height * 0.70)
        p1 = (math.cos(a) * reach * 0.54, math.sin(a) * reach * 0.54, height * 0.88)
        p2 = (math.cos(a) * reach, math.sin(a) * reach, height * 0.94)
        v25_segment(g, f"Rama{i}", p0, p1, trunk * 0.32, trunk * 0.17, V25_SABA_ROOT, g, verts=10)
        v25_segment(g, f"RamaPunta{i}", p1, p2, trunk * 0.18, 1.2, V25_SABA_ROOT_LIGHT, g, verts=8)
        ico(f"CopaPrincipal{i}", radius * rng.uniform(0.31, 0.44),
            (p2[0], p2[1], height * 0.98),
            V25_SABA_LEAF if i % 2 else V25_SABA_LEAF_LIGHT, g,
            scale=(1.25, 0.9, 0.58), sub=2, smooth=True, rough=0.94)
    for level, scale in enumerate(deck_levels):
        z = height * scale
        deck_r = radius * (0.67 if level == 0 else 0.53)
        cyl(f"PlataformaCircular{level}", deck_r, 5.0, (0, 0, z),
            V25_SABA_STONE, g, verts=64, rough=0.84)
        torus(f"PlataformaBorde{level}", deck_r, 2.3, (0, 0, z + 2.7),
              V25_SABA_ROOT_LIGHT, g, ns=64, nm=7)
        for k in range(12):
            a = k * 2.0 * math.pi / 12.0
            px, py = math.cos(a) * deck_r, math.sin(a) * deck_r
            cyl(f"ColumnaSoporte{level}_{k}", 2.3, 10.0,
                (px, py, z - 6.0), V25_SABA_ROOT, g, verts=10)
    return g


def v25_grove_islet(root, name, x, y, radius, seed, color=V25_SABA_STONE):
    """Islote rocoso individual bajo cada manglar, con talud y raiz sumergida."""
    rng = random.Random(seed)
    blob(f"{name}_BaseSuperior", radius, 10.0, (x, y, 3.0), color, root,
         noise=0.055, seg=56, seed=seed, taper=0.10, rough=0.94)
    blob(f"{name}_BordeInferior", radius * 1.12, 12.0, (x, y, -5.0),
         V25_SABA_ROOT, root, noise=0.06, seg=56, seed=seed + 1, taper=0.32, rough=0.97)
    for i in range(5):
        a = i * 2.0 * math.pi / 5.0 + rng.uniform(-0.1, 0.1)
        reach = radius * rng.uniform(0.7, 1.0)
        v25_segment(root, f"{name}_RaizSubmarina{i}",
                    (x, y, -4.0),
                    (x + math.cos(a) * reach, y + math.sin(a) * reach, -20.0),
                    7.0, 1.4, V25_SABA_ROOT, root, verts=9)


def v25_vertical_waterfall(root, name, cx, cy, radius, height, rgb, segments=72):
    """Cortina de agua vertical segmentada alrededor de una plataforma."""
    for i in range(segments):
        a = i * 2.0 * math.pi / segments
        b = (i + 1) * 2.0 * math.pi / segments
        x1, y1 = cx + math.cos(a) * radius, cy + math.sin(a) * radius
        x2, y2 = cx + math.cos(b) * radius, cy + math.sin(b) * radius
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        yaw = math.atan2(dy, dx)
        mx, my = (x1 + x2) * 0.5, (y1 + y2) * 0.5
        box(f"{name}_{i:02d}", (length + 1.0, 3.2, height),
            (mx, my, 0.0), rgb, root, rot=(0.0, 0.0, yaw),
            bevel=0.0, rough=0.15, glow=0.10)


# ======================================================================
# ======================================================================


# ======================================================================
# ASTILLEROS BRAVA: Water Seven como ciudad-canal + Enies como isla judicial
# ======================================================================

def astilleros_brava_island(seed):
    rng = random.Random(seed)
    root = group("Isla_Enies_Lobby", (0, 0, 0))
    v12_landmass(root, "EniesLobby_Territorio", "brava_v25",
                 V25_W7_STONE, V25_W7_TRIM, V25_W7_SHADOW, (30, 45, 58), seed)
    # WATER SEVEN: el distrito residencial ocupa el oeste y el centro.
    city_x, city_y = -148.0, -18.0
    for radius, color, minor in ((74, V25_W7_IVORY, 8.0), (128, V25_W7_WATER, 10.0),
                                 (184, V25_W7_TRIM, 7.0)):
        torus(f"Brava_CanalAnillo{int(radius)}", radius, minor,
              (city_x, city_y, 0.7), color, root, ns=112, nm=10, rough=0.16)
    v25_ring_water(root, "Brava_CanalCircularInterior", city_x, city_y, 82, 104, 0.62, V25_W7_WATER)
    v25_ring_water(root, "Brava_CanalCircularMedio", city_x, city_y, 137, 163, 0.60, V25_W7_WATER)
    v25_ring_water(root, "Brava_CanalCircularExterior", city_x, city_y, 174, 193, 0.58, V25_W7_WATER)
    # Cuatro canales radiales atraviesan la ciudad y desembocan en el anillo exterior.
    canal_paths = (
        [(city_x - 8, city_y), (city_x - 62, city_y + 22), (city_x - 120, city_y + 53), (-356, 80)],
        [(city_x + 8, city_y), (city_x + 63, city_y - 20), (city_x + 120, city_y - 45), (42, -105)],
        [(city_x, city_y + 8), (city_x + 5, city_y + 65), (city_x + 10, city_y + 130), (-112, 180)],
        [(city_x, city_y - 8), (city_x - 18, city_y - 64), (city_x - 38, city_y - 125), (-210, -220)],
    )
    for i, pts in enumerate(canal_paths):
        v15_channel(root, f"Brava_CanalRadial{i}", pts, 24, 8,
                    V25_W7_TRIM, V25_W7_WATER, z=0.2)
    ground(root, "Brava_LagunaCentral", city_x, city_y, 73, V25_W7_WATER,
           seed + 1, sx=1.0, sy=0.9, noise=0.01, rough=0.12, glow=0.10)
    # Multi-tier fountain / cascade is the Water Seven skyline signature.
    for i, data in enumerate(((84, 11, 7), (66, 23, 7), (48, 36, 7), (32, 49, 7), (17, 61, 8))):
        radius, z, depth = data
        cyl(f"Brava_FuenteNivel{i}", radius, depth,
            (city_x, city_y, z), V25_W7_IVORY if i % 2 else V25_W7_TRIM, root, verts=80)
        torus(f"Brava_FuenteBorde{i}", radius - 3, 2.3,
              (city_x, city_y, z + depth * 0.5 + 1.0), V25_W7_COPPER, root, ns=88, nm=7)
        if i > 0:
            cone(f"Brava_FuenteCascada{i}", radius * 0.82, radius * 0.56, 18,
                 (city_x, city_y, z - 10), V25_W7_WATER_LIGHT, root, verts=48, rough=0.18, glow=0.12)
    cyl("Brava_FuenteAguja", 8.5, 58, (city_x, city_y, 98),
        V25_W7_TRIM, root, verts=24)
    cone("Brava_FuenteAgujaRemate", 17, 0, 28,
         (city_x, city_y, 140), V25_W7_COPPER, root, verts=12)
    # Barrios de fachadas estrechas y tejados curvos, siguiendo el borde de los canales.
    house_sites = [
        (-330, -100, 32, 26, 0.3), (-292, -44, 35, 27, 0.2), (-245, 50, 32, 28, -0.25),
        (-198, 104, 34, 29, -0.15), (-102, 120, 31, 26, 0.2), (-38, 104, 33, 25, -0.35),
        (-24, 39, 29, 24, 0.0), (-48, -74, 35, 29, 0.6), (-104, -132, 31, 26, -0.4),
        (-208, -161, 34, 28, 0.15), (-275, -172, 31, 26, -0.35),
        (-355, 12, 29, 25, 0.25), (-220, 177, 29, 26, -0.25), (-98, 204, 34, 28, 0.0),
    ]
    for i, (x, y, w, d, yaw) in enumerate(house_sites):
        v22_house(root, f"Brava_CasaCanal{i:02d}", x, y, w, d, 29 + (i % 3) * 5,
                  V25_W7_IVORY if i % 2 else V25_W7_STONE,
                  V25_W7_ROOF if i % 3 else V25_W7_ROOF_DARK,
                  V25_W7_COPPER, floors=2 + (i % 2), yaw=yaw,
                  foundation=V25_W7_TRIM)
    # Plazas, escalinatas y puentes cortos sobre los canales.
    for i, (x, y) in enumerate(((-275, 84), (-84, 152), (-42, -146), (-260, -214))):
        cyl(f"Brava_PlazaCanal{i}", 28, 2.5, (x, y, 2.0), V25_W7_IVORY, root, verts=40)
        torus(f"Brava_PlazaCanalBorde{i}", 25, 1.8, (x, y, 3.5),
              V25_W7_COPPER, root, ns=40, nm=6)
    for i, (a, b) in enumerate((((-250, 4), (-90, 40)), ((-170, 105), (-155, -86)),
                                 ((-260, -115), (-120, -150)), ((-110, 178), (-40, 85)))):
        v22_bridge(root, f"Brava_PuenteCanal{i}", a, b, 5.5,
                   width=14, deck=V25_W7_IVORY, rail=V25_W7_COPPER, supports=3)
    # ASTILLEROS: slipways, diques y talleres en el extremo noroeste.
    ground(root, "Brava_DarsenaMayor", -335, 235, 67, V25_W7_WATER, seed + 20,
           sx=1.30, sy=0.78, noise=0.01, rough=0.14)
    v15_dock(root, "Brava_MuelleGranDique", -335, 235, 126, 23, 0.0,
             V25_W7_TRIM, V25_W7_COPPER, z=1.0, piles=10)
    v15_dock(root, "Brava_MuelleLateral", -335, 235, 90, 20, math.pi / 2,
             V25_W7_SHADOW, V25_W7_IVORY, z=1.0, piles=8)
    v15_crane(root, "Brava_GruaPrincipal", -335, 235, 116, 72,
              V25_W7_SHADOW, V25_W7_COPPER, yaw=0.0, z=1.0)
    v15_crane(root, "Brava_GruaSecundaria", -265, 300, 70, 47,
              V25_W7_TRIM, V25_W7_COPPER, yaw=0.15, z=1.0)
    v22_house(root, "Brava_TallerNaval", -273, 175, 68, 48, 33,
              V25_W7_STONE, V25_W7_ROOF_DARK, V25_W7_COPPER, floors=2)
    # Casco en construccion sobre una grada inclinada.
    g = sgroup(root, "Brava_CascoNaval", (-335, 235, 3.5), 0.0)
    ico("Casco", 57, (0, 0, 15), V25_W7_ROOF_DARK, g,
        scale=(1.75, 0.66, 0.48), sub=2, rough=0.62)
    box("Cubierta", (102, 29, 5), (0, 0, 31), V25_W7_STONE, g, bevel=0.0)
    for i in range(9):
        x = -44 + i * 11
        v25_segment(g, f"CostillaCasco{i}", (x, -18, 6), (x, 18, 6),
                    2.0, 1.1, V25_W7_COPPER, g, verts=8)
    # Tren maritimo: via que sale del puerto y se dirige al este.
    rail_pts = [(-396, 126), (-350, 86), (-298, 48), (-242, 18), (-180, -6),
                (-116, -10), (-45, 5), (28, 32), (98, 56)]
    for i, (a, b) in enumerate(zip(rail_pts, rail_pts[1:])):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length, yaw = math.hypot(dx, dy), math.atan2(dy, dx)
        mx, my = (a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5
        for side in (-1, 1):
            box(f"Brava_TrenVia{i}_{side}", (length, 1.8, 2.1),
                (mx - math.sin(yaw) * side * 4.2, my + math.cos(yaw) * side * 4.2, 3.3),
                V25_W7_COPPER, root, rot=(0, 0, yaw), bevel=0.0)
    # ENIES LOBBY: plataforma judicial independiente sobre un enorme vacio circular.
    court_x, court_y = 222.0, 82.0
    cyl("Brava_VacioJudicial", 145, 2.2, (court_x, court_y, 0.72),
        V25_W7_SHADOW, root, verts=112, rough=0.14)
    torus("Brava_AnilloVacio", 137, 8, (court_x, court_y, -29),
          V25_W7_WATER, root, ns=112, nm=10, rough=0.12, glow=0.15)
    v25_vertical_waterfall(root, "Brava_CatarataEnies", court_x, court_y, 125, 96,
                           V25_W7_WATER_LIGHT, segments=72)
    cyl("Brava_IslaJudicial_Cimiento", 113, 36, (court_x, court_y, 25),
        V25_W7_SHADOW, root, verts=112, rough=0.86)
    cyl("Brava_IslaJudicial_Terraza", 104, 5, (court_x, court_y, 45),
        V25_W7_IVORY, root, verts=112, rough=0.78)
    torus("Brava_IslaJudicial_Corona", 103, 3.5, (court_x, court_y, 48),
          V25_W7_COPPER, root, ns=112, nm=8)
    # Escalera y puertas principales en la cara oeste de la isla judicial.
    for i in range(14):
        yy = court_y - 34 + i * 5
        xx = court_x - 150 + i * 3.5
        box(f"Brava_EscaleraJudicial{i}", (28, 5.5, 2.1),
            (xx, yy, 8 + i * 2.0), V25_W7_IVORY, root, bevel=0.0)
    v16_monument_gate(root, "Brava_PuertaIslaJudicial", court_x - 104, court_y,
                      62, 45, 20, V25_W7_IVORY, V25_W7_ROOF_DARK, V25_W7_COPPER)
    # Palacio de Justicia bajo y ancho, con plaza exterior y arcadas.
    v13_flagstone_court(root, "Brava_PlazaJusticia", court_x, court_y, 126, 98,
                        V25_W7_IVORY, V25_W7_COPPER, z=48, rows=9)
    v25_tiered_tower(root, "Brava_PalacioJusticia", court_x, court_y + 8,
                     86, 67, 82, V25_W7_IVORY, V25_W7_COPPER, levels=4, z_base=48.0)
    for i, dx in enumerate((-49, 49)):
        cyl(f"Brava_TorreJudicial{i}", 12, 128, (court_x + dx, court_y + 40, 112),
            V25_W7_TRIM, root, verts=24)
        cone(f"Brava_TorreJudicialCorona{i}", 17, 0, 30,
             (court_x + dx, court_y + 40, 190), V25_W7_ROOF_DARK, root, verts=10)
    # Torre de la Judicatura: el elemento mas alto del conjunto, detras del palacio.
    v25_tiered_tower(root, "Brava_TorreJudicatura", court_x + 5, court_y + 55,
                     58, 52, 178, V25_W7_TRIM, V25_W7_COPPER, levels=7, z_base=48.0)
    # Puertas monumentales al este, flanqueadas por torres dobles.
    v16_monument_gate(root, "Brava_PuertasDelHorizonte", 340, court_y + 12,
                      88, 66, 26, V25_W7_IVORY, V25_W7_ROOF_DARK, V25_W7_COPPER, yaw=0.0, z=48)
    for side in (-1, 1):
        cyl(f"Brava_PuertaHorizonteTorre{side}", 14, 76,
            (340, court_y + 12 + side * 67, 86), V25_W7_IVORY, root, verts=20)
        cone(f"Brava_PuertaHorizontePunta{side}", 20, 0, 24,
             (340, court_y + 12 + side * 67, 136), V25_W7_COPPER, root, verts=8)
    # El corredor elevado conecta la estacion del tren maritimo con la entrada judicial.
    v22_bridge(root, "Brava_PuenteDelTrenAEnies", (86, 45), (126, 76), 18,
               width=18, deck=V25_W7_IVORY, rail=V25_W7_COPPER, supports=3)
    empty_at(root, "Hito_Brava_Fuente", city_x, city_y, 4, size=1.8)
    empty_at(root, "Hito_Brava_Astillero", -335, 235, 4, size=1.6)
    empty_at(root, "Hito_Brava_Justicia", court_x, court_y, 50, size=1.8)
    return root


# ======================================================================
# BOSQUE ESPECTRAL: casco-nave, muralla-boca, foso, cadenas y mansion mastil
# ======================================================================

def bosque_espectral_island(seed):
    rng = random.Random(seed)
    root = group("Isla_Triller_Park", (0, 0, 0))
    v12_landmass(root, "TrillerPark_CascoInterior", "bosque_v25",
                 V25_TB_HULL, V25_TB_STONE, V25_TB_STONE_LIGHT, (19, 25, 36), seed)
    # Anillo de agua negra entre el casco y la isla interior.
    torus("Bosque_FosoMarinoExterior", 333, 17, (0, 0, -1.5),
          V25_TB_WATER, root, ns=112, nm=10, rough=0.12).scale = (1.035, 0.815, 1.0)
    torus("Bosque_FosoMarinoInterior", 249, 11, (0, 0, 0.0),
          V25_TB_WATER, root, ns=112, nm=9, rough=0.14).scale = (1.035, 0.815, 1.0)
    # Casco exterior en bandas: no es una simple muralla circular.
    v25_ellipse_wall(root, "Bosque_CascoBordaExterior", 394, 311, 43, 18,
                     V25_TB_HULL, V25_TB_HULL_LIGHT, segments=80,
                     z=-3, opening_angle=math.pi, opening_width=0.22)
    v25_ellipse_wall(root, "Bosque_BarandillaCubierta", 385, 304, 9, 8,
                     V25_TB_IRON, V25_TB_HULL_LIGHT, segments=80,
                     z=41, opening_angle=math.pi, opening_width=0.22)
    # Cuadernas y tablones del casco en la cara exterior.
    for i in range(32):
        a = i * 2.0 * math.pi / 32
        if abs(v12_wrap_angle(a - math.pi)) < 0.22:
            continue
        x, y = math.cos(a) * 391, math.sin(a) * 307
        v25_segment(root, f"Bosque_Cuaderna{i}", (x, y, -8),
                    (x * 0.985, y * 0.985, 37), 3.8, 2.2,
                    V25_TB_HULL_LIGHT, root, verts=10)
        for row in range(3):
            torus(f"Bosque_OjoBuey{i}_{row}", 3.3, 0.8,
                  (x * (0.992 - row * 0.005), y * (0.992 - row * 0.005), 7 + row * 13),
                  V25_TB_IRON, root, rot=(math.pi / 2, 0, a), ns=16, nm=5)
    # Proa abierta hacia el oeste: dos mandibulas curvas y una boca navegable.
    for side in (-1, 1):
        v25_segment(root, f"Bosque_Mandibula{side}_Raiz",
                    (-366, side * 32, 8), (-421, side * 82, 28),
                    21, 15, V25_TB_HULL, root, verts=16)
        v25_segment(root, f"Bosque_Mandibula{side}_Punta",
                    (-421, side * 82, 28), (-399, side * 48, 63),
                    15, 7, V25_TB_HULL_LIGHT, root, verts=14)
        for k in range(7):
            x = -381 + k * 7
            y = side * (34 + (k % 2) * 8)
            v25_segment(root, f"Bosque_DienteBoca{side}_{k}",
                        (x, y, 37), (x + 5, y * 0.74, 18),
                        6.3, 0.7, V25_TB_STONE_LIGHT, root, verts=9)
    v16_monument_gate(root, "Bosque_BocaEntrada", -370, 0, 92, 56, 23,
                      V25_TB_STONE_LIGHT, V25_TB_HULL, V25_TB_WINDOW, yaw=0.0)
    # Muelle interior para recibir barcos dentro del casco.
    v15_dock(root, "Bosque_MuelleEntrada", -316, 0, 84, 26, math.pi / 2,
             V25_TB_HULL_LIGHT, V25_TB_IRON, z=0.0, piles=8)
    # Mástiles auxiliares sobre las amurallas y velas sin insignias.
    for i, (x, y, h, yaw) in enumerate(((-180, 280, 126, 0.0), (175, 280, 112, 0.0),
                                        (-180, -280, 105, 0.0), (180, -280, 119, 0.0))):
        cyl(f"Bosque_MastilAux{i}", 5.6, h, (x, y, h * 0.5),
            V25_TB_WOOD, root, verts=14)
        v25_sail(root, f"Bosque_VelaAux{i}", x, y, h * 0.48, 70, 58,
                 V25_TB_HULL_LIGHT, yaw)
    # Muralla interior de piedra y segundo foso.
    v25_ellipse_wall(root, "Bosque_MurallaInterior", 252, 198, 28, 12,
                     V25_TB_STONE, V25_TB_IRON, segments=64, z=1,
                     opening_angle=math.pi, opening_width=0.18)
    torus("Bosque_FosoInteriorAgua", 238, 8, (0, 0, 0.8),
          V25_TB_WATER, root, ns=112, nm=8, rough=0.15).scale = (1.035, 0.815, 1.0)
    for i, a in enumerate((math.pi * 0.5, 0.0, math.pi * 1.5)):
        x, y = 252 * math.cos(a), 198 * math.sin(a)
        v16_monument_gate(root, f"Bosque_PuertaMurallaInterior{i}", x, y,
                          42, 28, 13, V25_TB_STONE_LIGHT, V25_TB_IRON,
                          V25_TB_WINDOW, yaw=a)
    # Mansion central (Hogback's manor) con alas, torres y laboratorio.
    manor_x, manor_y = 40.0, 24.0
    box("Bosque_MansionCimiento", (178, 142, 9), (manor_x, manor_y, 5),
        V25_TB_HULL, root, bevel=0.0)
    v22_house(root, "Bosque_MansionPrincipal", manor_x, manor_y,
              128, 82, 70, V25_TB_STONE_LIGHT, V25_TB_HULL,
              V25_TB_WINDOW, floors=3, foundation=V25_TB_IRON)
    for i, (dx, dy, h) in enumerate(((-75, -55, 96), (75, -55, 116),
                                     (-75, 55, 102), (75, 55, 126))):
        cyl(f"Bosque_MansionTorre{i}", 13, h,
            (manor_x + dx, manor_y + dy, h * 0.5), V25_TB_STONE, root, verts=18)
        cone(f"Bosque_MansionTorreTecho{i}", 19, 0, 32,
             (manor_x + dx, manor_y + dy, h + 13), V25_TB_HULL, root, verts=10)
        torus(f"Bosque_MansionCornisa{i}", 13, 2.2,
              (manor_x + dx, manor_y + dy, h - 10), V25_TB_IRON, root, ns=32, nm=6)
    # Torre-mastil central muy alta, integrada en la mansión.
    mast_x, mast_y = manor_x + 8, manor_y + 18
    cyl("Bosque_MastilMansionBase", 16, 46, (mast_x, mast_y, 92),
        V25_TB_WOOD, root, verts=20)
    cyl("Bosque_MastilPrincipal", 8.0, 250, (mast_x, mast_y, 223),
        V25_TB_WOOD, root, verts=18)
    for i, z in enumerate((145, 205, 265, 326)):
        cyl(f"Bosque_MastilVerga{i}", 3.5, 104 - i * 12,
            (mast_x, mast_y, z), V25_TB_IRON, root,
            rot=(0.0, math.pi / 2.0, 0.0), verts=10)
        v25_sail(root, f"Bosque_VelaMastil{i}", mast_x, mast_y,
                 z - 34, 88 - i * 12, 66 - i * 8,
                 V25_TB_HULL_LIGHT if i % 2 == 0 else V25_TB_HULL, yaw=0.0)
    cone("Bosque_MastilPunta", 7.0, 0.0, 33,
         (mast_x, mast_y, 365), V25_TB_IRON, root, verts=12)
    # Cadenas monumentales desde los cuatro costados del casco al mastil.
    chain_anchors = [(-290, -220, 53), (-290, 220, 53),
                     (290, -220, 53), (290, 220, 53)]
    for i, a in enumerate(chain_anchors):
        b = (mast_x, mast_y, 292 if i % 2 == 0 else 315)
        steps = 30
        for k in range(steps):
            t = (k + 0.5) / steps
            px = a[0] + (b[0] - a[0]) * t
            py = a[1] + (b[1] - a[1]) * t
            pz = a[2] + (b[2] - a[2]) * t
            torus(f"Bosque_Cadena{i}_{k}", 3.2, 0.85, (px, py, pz),
                  V25_TB_IRON, root, rot=(0.3, 0.4, 0.2 + (k % 2) * 0.3),
                  ns=10, nm=5)
    # Bosque muerto como masa continua entre los muros y la mansion.
    tree_sites = []
    for ring, count in ((148, 18), (198, 26), (300, 38)):
        for i in range(count):
            a = i * 2.0 * math.pi / count + rng.uniform(-0.045, 0.045)
            x, y = math.cos(a) * ring * 1.03, math.sin(a) * ring * 0.81
            if math.hypot(x - manor_x, y - manor_y) < 117:
                continue
            if x < -220 and abs(y) < 52:
                continue
            tree_sites.append((x, y))
    for i, (x, y) in enumerate(tree_sites):
        h = rng.uniform(34, 62)
        girth = rng.uniform(5.0, 9.0)
        v22_dead_tree(root, f"Bosque_ArbolMuerto{i:02d}", x, y, h,
                      seed + 50 + i, girth=girth)
        if i % 4 == 0:
            ball(f"Bosque_LuzFantasma{i}", 2.4, (x + 4, y - 3, h * 0.7),
                 V25_TB_WINDOW, root, glow=1.5)
    # Jardin interior y cementerio en el cuadrante sureste.
    garden_x, garden_y = 170.0, -150.0
    cyl("Bosque_JardinMarquesa", 72, 3, (garden_x, garden_y, 2),
        V25_TB_STONE, root, verts=72)
    torus("Bosque_JardinMarquesaBorde", 67, 2.6,
          (garden_x, garden_y, 4), V25_TB_WINDOW, root, ns=72, nm=7)
    for i in range(16):
        a = i * 2.0 * math.pi / 16
        x, y = garden_x + math.cos(a) * 49, garden_y + math.sin(a) * 49
        v27_gloom_garden_tree(root, f"Bosque_JardinArbol{i}", x, y, 3, 24, seed + 300 + i)
    grave_x, grave_y = 190.0, -255.0
    box("Bosque_CementerioBase", (118, 62, 3), (grave_x, grave_y, 1.5),
        V25_TB_HULL, root, bevel=0.0)
    for row in range(3):
        for col in range(7):
            x, y = grave_x - 47 + col * 15, grave_y - 18 + row * 17
            box(f"Bosque_Tumba{row}_{col}", (6.2, 3.0, 10 + (row + col) % 3 * 2),
                (x, y, 7), V25_TB_STONE_LIGHT, root, bevel=0.0)
    # Laboratorio lateral, en una torre de piedra separada.
    v13_open_building(root, "Bosque_LaboratorioAnatomia", -175, 136, 74, 56, 36,
                      V25_TB_STONE, V25_TB_IRON, V25_TB_HULL, columns=4)
    for i in range(4):
        x = -206 + i * 20
        cyl(f"Bosque_LabTubo{i}", 3.2, 24, (x, 136, 50),
            V25_TB_WINDOW, root, verts=12, glow=0.25, rough=0.25)
    # Niebla en franjas bajas que deja visible la lectura del terreno.
    for i in range(12):
        a = i * 2.0 * math.pi / 12
        x, y = math.cos(a) * 295, math.sin(a) * 232
        ball(f"Bosque_BancoNiebla{i}", 18, (x, y, 7),
             V25_TB_MIST, root, scale=(2.0, 1.0, 0.30), rough=0.98)
    empty_at(root, "Hito_Bosque_MansionMastil", mast_x, mast_y, 10, size=2.0)
    empty_at(root, "Hito_Bosque_Boca", -372, 0, 8, size=1.8)
    return root


# ======================================================================
# ======================================================================


# ---------- Los cuatro builders v25 sustituyen a los anteriores ----------


# ======================================================================
# HUB ISLA v26 - cotas, agua y enlaces entre plataformas corregidos
# ======================================================================


# ======================================================================
# HUB ISLA v27 - vegetacion especifica para Upper Yard y el jardin gotico
# ======================================================================


def v27_sky_tree(root, name, x, y, height, radius, seed):
    """Arbol ancestral de Upper Yard: tronco macizo, copa extendida y lianas celestes."""
    rng = random.Random(seed)
    g = sgroup(root, name, (x, y, 0.0), rng.uniform(-0.15, 0.15))
    trunk = radius * 0.25
    v25_segment(g, "TroncoInferior", (0, 0, 0), (0, 0, height * 0.48),
                trunk * 1.35, trunk, V25_SKY_OLD, g, verts=16)
    v25_segment(g, "TroncoSuperior", (0, 0, height * 0.45),
                (radius * 0.06, 0, height * 0.88),
                trunk, trunk * 0.48, V25_SKY_OLD, g, verts=14)
    # Contrafuertes de raíces sobre el suelo, de perfil más ancho que el tronco.
    for i in range(6):
        a = i * 2.0 * math.pi / 6
        reach = radius * rng.uniform(0.8, 1.15)
        v25_segment(g, f"Raiz{i}",
                    (0, 0, height * 0.20),
                    (math.cos(a) * reach, math.sin(a) * reach, 1.0),
                    trunk * 0.44, 1.0, V25_SKY_OLD, g, verts=9)
    # Brazos largos y copas irregulares en varios planos.
    for i in range(7):
        a = i * 2.0 * math.pi / 7
        reach = radius * rng.uniform(0.95, 1.35)
        p0 = (radius * 0.04, 0, height * 0.72)
        p1 = (math.cos(a) * reach * 0.52, math.sin(a) * reach * 0.52, height * 0.88)
        p2 = (math.cos(a) * reach, math.sin(a) * reach, height * 0.91)
        v25_segment(g, f"Rama{i}", p0, p1, trunk * 0.32, trunk * 0.17,
                    V25_SKY_OLD, g, verts=9)
        v25_segment(g, f"RamaExterior{i}", p1, p2, trunk * 0.18, 1.0,
                    V25_SKY_OLD, g, verts=8)
        ico(f"Copa{i}", radius * rng.uniform(0.35, 0.48),
            (p2[0], p2[1], height * 0.96),
            V25_SKY_LEAF if i % 2 else V25_SKY_LEAF_LIGHT, g,
            scale=(1.35, 1.0, 0.66), sub=2, smooth=True, rough=0.94)
    # Lianas finas colgantes que aportan verticalidad de selva húmeda.
    for i in range(5):
        a = i * 2.0 * math.pi / 5
        x0, y0 = math.cos(a) * radius * 0.72, math.sin(a) * radius * 0.72
        for j in range(4):
            z1 = height * (0.72 - j * 0.13)
            z2 = z1 - height * 0.11
            v25_segment(g, f"Liana{i}_{j}",
                        (x0, y0, z1), (x0 + 2.5 * math.sin(j + i), y0, z2),
                        1.0, 0.55, V25_SKY_LEAF, g, verts=6)
    return g


def v27_gloom_garden_tree(root, name, x, y, base_z, height, seed):
    """Árbol retorcido de jardín espectral, con follaje gris-violeta apagado."""
    rng = random.Random(seed)
    g = sgroup(root, name, (x, y, base_z), rng.uniform(-0.18, 0.18))
    girth = rng.uniform(4.5, 6.8)
    v25_segment(g, "Tronco", (0, 0, 0), (0, 0, height * 0.72),
                girth, girth * 0.36, V25_TB_WOOD, g, verts=9)
    for i in range(6):
        a = i * 2.0 * math.pi / 6
        reach = rng.uniform(12.0, 20.0)
        p0 = (0, 0, height * 0.56)
        p1 = (math.cos(a) * reach * 0.55, math.sin(a) * reach * 0.55, height * 0.77)
        p2 = (math.cos(a) * reach, math.sin(a) * reach, height * rng.uniform(0.68, 0.88))
        v25_segment(g, f"Rama{i}", p0, p1, girth * 0.45, girth * 0.22,
                    V25_TB_WOOD, g, verts=8)
        v25_segment(g, f"RamaPunta{i}", p1, p2, girth * 0.22, 0.7,
                    V25_TB_WOOD, g, verts=7)
        ico(f"HojaMarchita{i}", rng.uniform(5.5, 8.5),
            (p2[0], p2[1], p2[2]), V25_TB_MIST, g,
            scale=(1.25, 0.82, 0.42), sub=1, rough=0.98)
    for i in range(3):
        a = i * 2.0 * math.pi / 3
        ball(f"FlorFantasma{i}", 1.6,
             (math.cos(a) * 7.0, math.sin(a) * 7.0, height * 0.58),
             V25_TB_WINDOW, g, glow=0.65, rough=0.4)
    return g


# ======================================================================
# HUB ISLA v27 - etiqueta de versión única y ejecución al final del archivo
# ======================================================================


# ======================================================================
# HUB ISLA v29 - entrega consolidada con version unica
# ======================================================================


# ======================================================================

# ======================================================================
# HUB ISLA v30 - identidad visual, landmark pass y densidad de mundo
# Esta capa conserva los builders de v29 y añade arquitectura reconocible.
# ======================================================================


def v30_train_car(parent, name, x, y, z, locomotive=False):
    g = sgroup(parent, name, (x, y, z), 0.0)
    box("Bastidor", (38, 13, 4), (0, 0, 7), V25_W7_SHADOW, g, bevel=0.0)
    box("Carroceria", (34, 12, 10), (0, 0, 14), V25_W7_IVORY, g, bevel=0.0)
    box("Techo", (36, 14, 2.5), (0, 0, 20.0), V25_W7_ROOF, g, bevel=0.0)
    for side in (-1, 1):
        for j in range(4):
            px = -11.0 + j * 7.3
            box(f"Ventana{side}_{j}", (4.4, 0.7, 4.2),
                (px, side * 6.15, 15.0), V25_W7_WATER, g, bevel=0.0,
                rough=0.22, glow=0.08)
        for wheel_x in (-12.0, 12.0):
            cyl(f"Rueda{side}_{wheel_x}", 4.1, 2.0,
                (wheel_x, side * 5.8, 4.3), V25_W7_SHADOW, g,
                rot=(math.pi / 2.0, 0.0, 0.0), verts=18)
            torus(f"RuedaAro{side}_{wheel_x}", 3.1, 0.65,
                  (wheel_x, side * 6.9, 4.3), V25_W7_COPPER, g,
                  rot=(math.pi / 2.0, 0.0, 0.0), ns=20, nm=6)
    if locomotive:
        cyl("Caldera", 5.5, 22.0, (4.0, 0.0, 17.0),
            V25_W7_ROOF_DARK, g, rot=(0.0, math.pi / 2.0, 0.0), verts=24)
        cone("NarizCaldera", 5.5, 3.6, 8.0, (17.0, 0.0, 17.0),
             V25_W7_COPPER, g, rot=(0.0, math.pi / 2.0, 0.0), verts=20)
        cyl("Chimenea", 2.8, 9.0, (10.0, 0.0, 26.0),
            V25_W7_SHADOW, g, verts=14)
        cone("BocaChimenea", 4.4, 3.2, 3.5, (10.0, 0.0, 32.0),
             V25_W7_COPPER, g, verts=14)
        ball("Faro", 3.0, (21.0, 0.0, 17.0),
             V25_W7_WATER_LIGHT, g, glow=0.7)
        for i in range(3):
            ball(f"Humo{i}", 4.2 + i * 1.1,
                 (10.0 - i * 2.5, 0.0, 39.0 + i * 7.0),
                 V25_W7_WATER_LIGHT, g, scale=(1.0, 0.9, 1.2),
                 rough=0.98, glow=0.12)
    return g


def v30_astilleros_upgrade(root, seed):
    # Tren maritimo completo sobre la linea ya existente: locomotora y dos vagones.
    train = sgroup(root, "V30_Brava_TrenMaritimo", (-176.0, -5.0, 0.0), -0.20)
    v30_train_car(train, "V30_Brava_Locomotora", -30.0, 0.0, 0.0, True)
    v30_train_car(train, "V30_Brava_Vagon01", 8.0, 0.0, 0.0, False)
    v30_train_car(train, "V30_Brava_Vagon02", 46.0, 0.0, 0.0, False)
    # Compuerta de esclusa en el canal oriental, con dos torres de control.
    lock_x, lock_y = 36.0, -105.0
    box("V30_Brava_CompuertaAgua", (4.0, 25.0, 16.0),
        (lock_x, lock_y, 10.0), V25_W7_SHADOW, root, bevel=0.0)
    box("V30_Brava_VigaCompuerta", (10.0, 42.0, 5.0),
        (lock_x, lock_y, 43.0), V25_W7_COPPER, root, bevel=0.0)
    for side in (-1, 1):
        y = lock_y + side * 22.0
        box(f"V30_Brava_TorreEsclusa{side}", (16.0, 16.0, 38.0),
            (lock_x, y, 22.0), V25_W7_IVORY, root, bevel=0.0)
        box(f"V30_Brava_VentanaEsclusa{side}", (1.2, 8.0, 12.0),
            (lock_x + 8.5, y, 25.0), V25_W7_SHADOW, root, bevel=0.0)
        cone(f"V30_Brava_TechoEsclusa{side}", 10.0, 0.0, 13.0,
             (lock_x, y, 48.0), V25_W7_ROOF_DARK, root, verts=4)
        torus(f"V30_Brava_AnilloEsclusa{side}", 5.2, 1.4,
              (lock_x, y, 35.0), V25_W7_COPPER, root, ns=24, nm=6)
    # Colonnata perimetral elevada que hace legible la plaza judicial de Enies.
    court_x, court_y = 222.0, 82.0
    radius = 92.0
    for i in range(16):
        a = i * 2.0 * math.pi / 16.0
        x, y = court_x + math.cos(a) * radius, court_y + math.sin(a) * radius
        cyl(f"V30_Enies_ColumnaPerimetral{i}", 3.2, 54.0,
            (x, y, 75.0), V25_W7_IVORY, root, verts=16)
        cyl(f"V30_Enies_Capitel{i}", 5.0, 4.0,
            (x, y, 104.0), V25_W7_COPPER, root, verts=16)
        if i % 2 == 0:
            ball(f"V30_Enies_LuzColumna{i}", 3.0,
                 (x, y, 109.0), V25_W7_WATER_LIGHT, root, glow=0.65)
    torus("V30_Enies_CoronaColumnata", radius, 2.0,
          (court_x, court_y, 106.0), V25_W7_COPPER, root, ns=96, nm=8)
    # Tres bloques portuarios de escala mayor para cerrar los vacios del skyline.
    for i, (x, y, yaw) in enumerate(((-300, -230, 0.15), (-22, -232, -0.18),
                                     (62, 218, 0.25))):
        v22_house(root, f"V30_Brava_BarrioEscalonado{i}", x, y,
                  52.0, 42.0, 62.0, V25_W7_IVORY,
                  V25_W7_ROOF_DARK if i == 1 else V25_W7_ROOF,
                  V25_W7_COPPER, floors=3, yaw=yaw,
                  foundation=V25_W7_TRIM)
        for side in (-1, 1):
            cyl(f"V30_Brava_TorreBarrio{i}_{side}", 5.0, 28.0,
                (x + side * 22.0, y, 76.0), V25_W7_TRIM, root, verts=12)
            cone(f"V30_Brava_PuntaBarrio{i}_{side}", 8.0, 0.0, 14.0,
                 (x + side * 22.0, y, 97.0), V25_W7_COPPER, root, verts=8)
    empty_at(root, "Hito_v30_TrenMaritimo", -176, -5, 8, size=2.0)
    empty_at(root, "Hito_v30_Exclusa", lock_x, lock_y, 4, size=1.6)


def v30_bosque_upgrade(root, seed):
    # Cabrestantes y anclajes monumentales: las cadenas tienen un origen visible.
    anchors = [(-290.0, -220.0, 53.0), (-290.0, 220.0, 53.0),
               (290.0, -220.0, 53.0), (290.0, 220.0, 53.0)]
    for i, (x, y, z) in enumerate(anchors):
        box(f"V30_Bosque_AnclajePlinto{i}", (24.0, 24.0, 8.0),
            (x, y, z - 4.0), V25_TB_HULL, root, bevel=0.0)
        for side in (-1, 1):
            cyl(f"V30_Bosque_AnclajeBollard{i}_{side}", 3.0, 22.0,
                (x + side * 7.0, y, z + 10.0), V25_TB_IRON, root, verts=12)
        torus(f"V30_Bosque_AnclajeAro{i}", 7.0, 1.8,
              (x, y, z + 13.0), V25_TB_IRON, root, ns=28, nm=7)
    # Gran rueda de gobierno en la popa: transforma el extremo oriental
    # de la silueta en la parte trasera reconocible de un navio.
    wheel_x, wheel_y, wheel_z = 336.0, -12.0, 63.0
    cyl("V30_Bosque_RuedaSoporte", 5.0, 32.0,
        (wheel_x, wheel_y, 42.0), V25_TB_WOOD, root, verts=14)
    torus("V30_Bosque_RuedaGobierno", 23.0, 2.8,
          (wheel_x, wheel_y, wheel_z), V25_TB_HULL_LIGHT, root,
          rot=(math.pi / 2.0, 0.0, 0.0), ns=56, nm=8)
    for i in range(10):
        a = i * 2.0 * math.pi / 10.0
        p0 = (wheel_x, wheel_y, wheel_z)
        p1 = (wheel_x + math.cos(a) * 22.0, wheel_y,
              wheel_z + math.sin(a) * 22.0)
        v25_segment(root, f"V30_Bosque_RadioRueda{i}", p0, p1,
                    1.8, 1.2, V25_TB_WOOD, root, verts=8)
        box(f"V30_Bosque_Empunadura{i}", (3.0, 3.0, 7.0),
            (p1[0], p1[1], p1[2] + math.sin(a) * 2.0),
            V25_TB_HULL_LIGHT, root, bevel=0.0)
    # Escalinata procesional y arco de entrada de la mansion.
    for i in range(10):
        y = -71.0 + i * 4.2
        z = 2.0 + i * 1.15
        box(f"V30_Bosque_EscalonMansion{i}", (48.0, 5.0, 2.0),
            (40.0, y, z), V25_TB_STONE_LIGHT, root, bevel=0.0)
    for side in (-1, 1):
        x = 40.0 + side * 29.0
        cyl(f"V30_Bosque_PilarEntrada{side}", 3.6, 29.0,
            (x, -29.0, 17.0), V25_TB_IRON, root, verts=14)
        cone(f"V30_Bosque_PuntaEntrada{side}", 6.0, 0.0, 12.0,
             (x, -29.0, 37.0), V25_TB_HULL, root, verts=8)
    v25_segment(root, "V30_Bosque_DintelMansion",
                (11.0, -29.0, 30.0), (69.0, -29.0, 30.0),
                4.0, 4.0, V25_TB_IRON, root, verts=12)
    # Mausoleo del cementerio con tejado alto y vidrieras espectrales.
    grave_x, grave_y = 190.0, -255.0
    box("V30_Bosque_MausoleoBase", (52.0, 34.0, 5.0),
        (grave_x, grave_y, 5.0), V25_TB_IRON, root, bevel=0.0)
    box("V30_Bosque_Mausoleo", (44.0, 27.0, 22.0),
        (grave_x, grave_y, 18.0), V25_TB_STONE, root, bevel=0.0)
    cone("V30_Bosque_MausoleoTecho", 29.0, 0.0, 24.0,
         (grave_x, grave_y, 41.0), V25_TB_HULL, root, verts=4)
    for side in (-1, 1):
        box(f"V30_Bosque_MausoleoVidriera{side}", (8.0, 1.0, 12.0),
            (grave_x + side * 12.0, grave_y - 14.2, 19.0),
            V25_TB_WINDOW, root, bevel=0.0, glow=0.35)
        ball(f"V30_Bosque_MausoleoLuz{side}",
             2.8, (grave_x + side * 12.0, grave_y - 16.0, 20.0),
             V25_TB_WINDOW, root, glow=1.0)
    # Cuatro faroles de niebla en los accesos interiores.
    for i, (x, y) in enumerate(((-210, 115), (210, 115), (-210, -120), (210, -120))):
        box(f"V30_Bosque_FarolPedestal{i}", (10.0, 10.0, 8.0),
            (x, y, 4.0), V25_TB_HULL, root, bevel=0.0)
        cyl(f"V30_Bosque_FarolColumna{i}", 2.5, 28.0,
            (x, y, 22.0), V25_TB_IRON, root, verts=12)
        ball(f"V30_Bosque_FarolLuz{i}", 5.0,
             (x, y, 39.0), V25_TB_WINDOW, root, glow=1.15)
    empty_at(root, "Hito_v30_RuedaPopa", wheel_x, wheel_y, wheel_z, size=1.8)
    empty_at(root, "Hito_v30_Mausoleo", grave_x, grave_y, 8, size=1.6)


def v30_minor_mangrove(root, name, x, y, height, radius, seed):
    rng = random.Random(seed)
    g = sgroup(root, name, (x, y, 2.0), rng.uniform(-0.06, 0.06))
    trunk = radius * 0.22
    v25_segment(g, "Tronco", (0, 0, 0), (0, 0, height),
                trunk, trunk * 0.48, V25_SABA_ROOT, g, verts=10)
    # Raices mas cortas que las de los doce groves principales.
    for i in range(4):
        a = i * 2.0 * math.pi / 4.0
        reach = radius * rng.uniform(0.9, 1.2)
        v25_segment(g, f"Raiz{i}",
                    (0, 0, height * 0.34),
                    (math.cos(a) * reach, math.sin(a) * reach, -10.0),
                    trunk * 0.55, 0.65, V25_SABA_ROOT_LIGHT, g, verts=8)
    # Copa compacta de cuatro ramas y cinco masas foliares.
    for i in range(4):
        a = i * 2.0 * math.pi / 4.0 + 0.2
        reach = radius * rng.uniform(0.72, 1.05)
        p0 = (0, 0, height * 0.70)
        p1 = (math.cos(a) * reach * 0.58, math.sin(a) * reach * 0.58, height * 0.88)
        p2 = (math.cos(a) * reach, math.sin(a) * reach, height * 0.95)
        v25_segment(g, f"Rama{i}", p0, p1, trunk * 0.35, trunk * 0.16,
                    V25_SABA_ROOT, g, verts=8)
        v25_segment(g, f"RamaPunta{i}", p1, p2, trunk * 0.17, 0.65,
                    V25_SABA_ROOT_LIGHT, g, verts=7)
        ico(f"Copa{i}", radius * rng.uniform(0.34, 0.43),
            (p2[0], p2[1], height * 0.98),
            V25_SABA_LEAF if i % 2 else V25_SABA_LEAF_LIGHT, g,
            scale=(1.25, 0.92, 0.62), sub=1, smooth=True, rough=0.94)
    ico("CopaCentral", radius * 0.36, (0, 0, height * 0.98),
        V25_SABA_LEAF_LIGHT, g, scale=(1.15, 1.0, 0.68), sub=1,
        smooth=True, rough=0.94)
    return g


# Conservar cada builder anterior como base inmutable y añadir una mejora v30.
_v29_astilleros_brava_island = astilleros_brava_island
_v29_bosque_espectral_island = bosque_espectral_island


def astilleros_brava_island(seed):
    root = _v29_astilleros_brava_island(seed)
    v30_astilleros_upgrade(root, seed)
    return root


def bosque_espectral_island(seed):
    root = _v29_bosque_espectral_island(seed)
    v30_bosque_upgrade(root, seed)
    return root


# Sustituir tambien las referencias guardadas en MISSIONS por los builders v30.


# ======================================================================
# HUB ISLA v33 - arquitectura de distrito, movilidad y verticalidad
# Nueva pasada de produccion sobre la capa v32; no toca el hub inicial.
# ======================================================================

def v33_cloud_bridge(root, name, a, b, width, deck_rgb, rail_rgb):
    dx, dy = b[0] - a[0], b[1] - a[1]
    distance = math.hypot(dx, dy)
    if distance < 1.0:
        return None
    yaw = math.atan2(dy, dx)
    nx, ny = -math.sin(yaw), math.cos(yaw)
    steps = max(4, int(distance / 15.0))
    for i in range(steps):
        t = (i + 0.5) / steps
        x, y, z = (a[0] + dx * t, a[1] + dy * t, a[2] + (b[2] - a[2]) * t)
        segment_len = distance / steps + 1.0
        box(f"{name}_Loseta{i:02d}", (segment_len, width, 3.2),
            (x, y, z), deck_rgb, root, rot=(0.0, 0.0, yaw), bevel=0.0)
        if i % 2 == 0:
            for side in (-1, 1):
                px, py = x + nx * side * (width * 0.42), y + ny * side * (width * 0.42)
                v25_segment(root, f"{name}_Poste{i}_{side}",
                            (px, py, z + 1.5), (px, py, z + 8.5),
                            1.1, 0.8, rail_rgb, root, verts=8)
    for side in (-1, 1):
        p0 = (a[0] + nx * side * (width * 0.42), a[1] + ny * side * (width * 0.42), a[2] + 8.5)
        p1 = (b[0] + nx * side * (width * 0.42), b[1] + ny * side * (width * 0.42), b[2] + 8.5)
        v25_segment(root, f"{name}_Pasamanos{side}", p0, p1, 1.5, 1.5,
                    rail_rgb, root, verts=8)
    return distance


def v33_cloud_outpost(root, name, x, y, z, radius, seed):
    blob(f"{name}_Nube", radius, 14.0, (x, y, z - 8.0), V25_SKY_CLOUD,
         root, noise=0.035, seg=56, seed=seed, rough=0.96)
    cyl(f"{name}_Terraza", radius * 0.78, 4.5, (x, y, z), V25_SKY_STONE, root, verts=56)
    torus(f"{name}_Borde", radius * 0.74, 2.0, (x, y, z + 2.7),
          V25_SKY_GOLD, root, ns=56, nm=7)
    for i in range(6):
        a = i * 2.0 * math.pi / 6.0
        px, py = x + math.cos(a) * radius * 0.53, y + math.sin(a) * radius * 0.53
        cyl(f"{name}_Columna{i}", 2.2, 20.0, (px, py, z + 12.0),
            V25_SKY_OLD, root, verts=12)
        ball(f"{name}_Luz{i}", 2.5, (px, py, z + 24.0),
             V25_SKY_GOLD_LIGHT, root, glow=0.45)
    box(f"{name}_Santuario", (radius * 0.72, radius * 0.58, 8.0),
        (x, y, z + 29.0), V25_SKY_SHRINE, root, bevel=0.0)
    cone(f"{name}_Techo", radius * 0.48, 0.0, 22.0,
         (x, y, z + 44.0), V25_SKY_GOLD, root, verts=6)
    return (x, y, z)


def v33_gondola(root, name, x, y, yaw, seed):
    g = sgroup(root, name, (x, y, 2.8), yaw)
    ico("Casco", 11.0, (0, 0, 0), V25_W7_ROOF_DARK, g,
        scale=(1.75, 0.48, 0.32), sub=2, rough=0.54)
    box("Bancada", (12.0, 4.0, 1.8), (0, 0, 3.8),
        V25_W7_COPPER, g, bevel=0.0)
    box("Asiento", (8.0, 3.2, 3.0), (-3.0, 0, 5.2),
        V25_W7_IVORY, g, bevel=0.0)
    for side in (-1, 1):
        v25_segment(g, f"Remo{side}", (0, side * 2.0, 4.0),
                    (7.0, side * 10.0, 3.5), 1.1, 0.55,
                    V25_W7_COPPER, g, verts=8)
    ball("FarolProa", 1.8, (16.5, 0, 4.0), V25_W7_WATER_LIGHT, g, glow=0.4)
    return g


def v33_station(root, x, y):
    box("V33_Brava_Estacion_Plataforma", (78.0, 26.0, 3.0),
        (x, y, 2.0), V25_W7_IVORY, root, bevel=0.0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cyl(f"V33_Brava_Estacion_Columna{sx}_{sy}", 2.0, 27.0,
                (x + sx * 31.0, y + sy * 8.0, 16.0),
                V25_W7_COPPER, root, verts=12)
    box("V33_Brava_Estacion_Techo", (86.0, 33.0, 4.0),
        (x, y, 31.0), V25_W7_ROOF_DARK, root, bevel=0.0)
    box("V33_Brava_Estacion_Fascia", (87.0, 2.2, 7.0),
        (x, y - 16.0, 26.0), V25_W7_IVORY, root, bevel=0.0)
    cyl("V33_Brava_Estacion_Reloj", 8.0, 3.0,
        (x, y - 18.0, 41.0), V25_W7_COPPER, root,
        rot=(math.pi / 2.0, 0.0, 0.0), verts=32)
    ball("V33_Brava_Estacion_CentroReloj", 2.0,
         (x, y - 20.0, 41.0), V25_W7_WATER_LIGHT, root, glow=0.35)


def v33_astilleros_upgrade(root, seed):
    # Barcas en movimiento visual por los canales: la ciudad deja de parecer vacia.
    city_x, city_y = -148.0, -18.0
    boat_sites = (
        (94.0, 0.25), (94.0, 2.55), (150.0, 1.25), (150.0, 4.30),
        (184.0, 2.05), (184.0, 5.20), (150.0, 5.85), (94.0, 4.65)
    )
    for i, (radius, angle) in enumerate(boat_sites):
        x, y = city_x + math.cos(angle) * radius, city_y + math.sin(angle) * radius
        v33_gondola(root, f"V33_Brava_Gondola{i:02d}", x, y,
                    angle + math.pi * 0.5, seed + 1000 + i)
    # Estacion terminal del tren maritimo, junto a la via de llegada.
    v34_station(root, 30.0, 145.0)
    # Faroles urbanos y bolardos de amarre alrededor del anillo residencial.
    for i in range(12):
        a = i * 2.0 * math.pi / 12.0
        x, y = city_x + math.cos(a) * 207.0, city_y + math.sin(a) * 207.0
        cyl(f"V33_Brava_Farol{i}", 1.8, 17.0, (x, y, 10.0),
            V25_W7_COPPER, root, verts=10)
        box(f"V33_Brava_FarolBrazo{i}", (8.0, 1.4, 1.6),
            (x + 2.5, y, 18.0), V25_W7_COPPER, root, bevel=0.0)
        ball(f"V33_Brava_FarolLuz{i}", 3.0,
             (x + 5.5, y, 17.0), V25_W7_WATER_LIGHT, root, glow=0.65)
    # Cuatro pequeños embarcaderos para conectar la calle con el agua.
    for i, (x, y, yaw) in enumerate(((-238, 88, 0.0), (-92, 176, 0.0),
                                     (-46, -145, math.pi / 2), (-295, -90, math.pi / 2))):
        v15_dock(root, f"V33_Brava_MuelleBarrio{i}", x, y, 34.0, 12.0,
                 yaw, V25_W7_TRIM, V25_W7_COPPER, z=1.0, piles=4)
    # Una segunda grua ligera, mas baja, da escala al gran dique.
    for i, x in enumerate((-378.0, -300.0)):
        cyl(f"V33_Brava_PilonDique{i}", 4.0, 32.0,
            (x, 250.0, 17.0), V25_W7_SHADOW, root, verts=12)
        v25_segment(root, f"V33_Brava_BrazoDique{i}",
                    (x, 250, 33), (x + 22, 250, 65),
                    4.0, 2.0, V25_W7_COPPER, root, verts=10)


def v33_bosque_upgrade(root, seed):
    # Puente de acceso a la toldilla de popa, elevado por encima del casco.
    for i in range(10):
        t = (i + 0.5) / 10.0
        x = 225.0 + 43.0 * t
        z = 4.0 + 39.0 * t
        box(f"V33_Bosque_EscaleraPopa{i}", (12.0, 15.0, 2.2),
            (x, 0.0, z), V25_TB_STONE_LIGHT, root, rot=(0.0, 0.0, 0.0), bevel=0.0)
    # Plataforma de popa, barandillas y cabina del timonel.
    box("V33_Bosque_ToldillaBase", (92.0, 78.0, 8.0),
        (306.0, 0.0, 46.0), V25_TB_HULL, root, bevel=0.0)
    box("V33_Bosque_ToldillaCubierta", (84.0, 70.0, 3.0),
        (306.0, 0.0, 51.5), V25_TB_WOOD, root, bevel=0.0)
    for yside in (-1, 1):
        box(f"V33_Bosque_ToldillaBarandaY{yside}", (88.0, 2.4, 9.0),
            (306.0, yside * 36.0, 57.0), V25_TB_IRON, root, bevel=0.0)
    box("V33_Bosque_ToldillaBarandaPopa", (2.4, 72.0, 9.0),
        (351.0, 0.0, 57.0), V25_TB_IRON, root, bevel=0.0)
    v22_house(root, "V33_Bosque_CabinaTimonel", 282.0, 0.0,
              48.0, 38.0, 43.0, V25_TB_STONE_LIGHT,
              V25_TB_HULL, V25_TB_WINDOW, floors=2,
              foundation=V25_TB_IRON, z=54.0)
    for side in (-1, 1):
        ball(f"V33_Bosque_FarolToldilla{side}", 4.2,
             (327.0, side * 23.0, 68.0), V25_TB_WINDOW, root, glow=0.9)
    # Figura de proa espectral: rostro de piedra y cuernos estilizados.
    ball("V33_Bosque_FiguraProa_Cara", 18.0, (-404.0, 0.0, 74.0),
         V25_TB_STONE_LIGHT, root, scale=(0.75, 1.0, 1.0), rough=0.8)
    for side in (-1, 1):
        ball(f"V33_Bosque_FiguraProa_Ojo{side}", 3.7,
             (-415.0, side * 7.0, 77.0), V25_TB_WINDOW, root, glow=0.7)
        v25_segment(root, f"V33_Bosque_FiguraProa_Cuerno{side}",
                    (-411.0, side * 11.0, 82.0),
                    (-421.0, side * 20.0, 100.0),
                    5.0, 0.8, V25_TB_HULL_LIGHT, root, verts=10)
    # Mirador circular en el mastil: plataforma, aro y cuatro soportes.
    mast_x, mast_y = 48.0, 42.0
    cyl("V33_Bosque_CofaBase", 18.0, 4.0, (mast_x, mast_y, 343.0),
        V25_TB_WOOD, root, verts=32)
    torus("V33_Bosque_CofaBaranda", 17.0, 1.7,
          (mast_x, mast_y, 354.0), V25_TB_IRON, root, ns=40, nm=7)
    for i in range(4):
        a = i * math.pi * 0.5
        x, y = mast_x + math.cos(a) * 14.0, mast_y + math.sin(a) * 14.0
        cyl(f"V33_Bosque_CofaPoste{i}", 1.5, 11.0,
            (x, y, 349.0), V25_TB_IRON, root, verts=8)
    empty_at(root, "Hito_v33_Bosque_Toldilla", 306, 0, 56, size=1.8)


def v33_minor_mangrove(root, name, x, y, height, radius, seed):
    # Variante compacta: conserva la silueta de manglar y reduce piezas por arbol.
    rng = random.Random(seed)
    g = sgroup(root, name, (x, y, 2.0), rng.uniform(-0.06, 0.06))
    trunk = radius * 0.22
    v25_segment(g, "Tronco", (0, 0, 0), (0, 0, height),
                trunk, trunk * 0.45, V25_SABA_ROOT, g, verts=9)
    for i in range(3):
        a = i * 2.0 * math.pi / 3.0
        reach = radius * rng.uniform(0.92, 1.14)
        v25_segment(g, f"Raiz{i}", (0, 0, height * 0.34),
                    (math.cos(a) * reach, math.sin(a) * reach, -9.0),
                    trunk * 0.52, 0.6, V25_SABA_ROOT_LIGHT, g, verts=7)
        p0 = (0, 0, height * 0.69)
        p2 = (math.cos(a) * reach, math.sin(a) * reach, height * 0.95)
        v25_segment(g, f"Rama{i}", p0, p2, trunk * 0.34, 0.55,
                    V25_SABA_ROOT_LIGHT, g, verts=7)
        ico(f"Copa{i}", radius * rng.uniform(0.32, 0.39), p2,
            V25_SABA_LEAF if i % 2 else V25_SABA_LEAF_LIGHT, g,
            scale=(1.2, 0.92, 0.62), sub=1, smooth=True, rough=0.94)
    ico("CopaCentral", radius * 0.34, (0, 0, height * 0.97),
        V25_SABA_LEAF_LIGHT, g, scale=(1.15, 1.0, 0.66), sub=1,
        smooth=True, rough=0.94)
    return g


def v33_canopy_bridge(root, name, a, b, za, zb, width=12.0):
    dx, dy = b[0] - a[0], b[1] - a[1]
    distance = math.hypot(dx, dy)
    if distance < 1.0:
        return None
    yaw = math.atan2(dy, dx)
    nx, ny = -math.sin(yaw), math.cos(yaw)
    steps = max(4, int(distance / 13.0))
    for i in range(steps):
        t = (i + 0.5) / steps
        x, y = a[0] + dx * t, a[1] + dy * t
        z = za + (zb - za) * t
        box(f"{name}_Tablon{i:02d}", (distance / steps + 1.2, width, 3.2),
            (x, y, z), V25_SABA_STONE, root, rot=(0.0, 0.0, yaw), bevel=0.0)
        if i % 2 == 0:
            for side in (-1, 1):
                px, py = x + nx * side * (width * 0.44), y + ny * side * (width * 0.44)
                v25_segment(root, f"{name}_Poste{i}_{side}",
                            (px, py, z + 1.6), (px, py, z + 7.5),
                            0.9, 0.7, V25_SABA_ROOT, root, verts=7)
    for side in (-1, 1):
        p0 = (a[0] + nx * side * width * 0.44, a[1] + ny * side * width * 0.44, za + 7.5)
        p1 = (b[0] + nx * side * width * 0.44, b[1] + ny * side * width * 0.44, zb + 7.5)
        v25_segment(root, f"{name}_Cable{side}", p0, p1, 1.0, 1.0,
                    V25_SABA_ROOT_LIGHT, root, verts=7)
    mid = (a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5, (za + zb) * 0.5 + 13.0
    ball(f"{name}_BurbujaLuz", 4.0, mid, V25_SABA_BUBBLE, root, glow=0.55)
    return distance


def v33_bubble_lift(root, name, x, y, low_z, high_z):
    # Elevador de burbuja entre el paseo inferior y la copa habitable.
    if high_z - low_z < 12.0:
        return
    radius = 8.0
    torus(f"{name}_AroInferior", radius, 1.3, (x, y, low_z + 2.0),
          V25_SABA_ROOT_LIGHT, root, ns=28, nm=6)
    torus(f"{name}_AroSuperior", radius, 1.3, (x, y, high_z + 2.0),
          V25_SABA_ROOT_LIGHT, root, ns=28, nm=6)
    for side in (-1, 1):
        for forward in (-1, 1):
            px, py = x + side * 5.3, y + forward * 5.3
            v25_segment(root, f"{name}_Guia{side}_{forward}",
                        (px, py, low_z + 3.0), (px, py, high_z + 1.0),
                        0.65, 0.65, V25_SABA_ROOT, root, verts=7)
    count = max(3, int((high_z - low_z) / 15.0))
    for i in range(count):
        z = low_z + 5.0 + i * (high_z - low_z - 10.0) / max(1, count - 1)
        ball(f"{name}_Burbuja{i}", 4.2, (x, y, z),
             V25_SABA_BUBBLE, root, scale=(1.0, 1.0, 1.14),
             rough=0.16, glow=0.16)
    cyl(f"{name}_PlataformaAlta", 12.0, 3.0,
        (x, y, high_z + 2.0), V25_SABA_STONE, root, verts=32)


# Reducir el coste de los 49 manglares satelite sin quitar ninguno de ellos.
v30_minor_mangrove = v33_minor_mangrove

# Conservar los builders v32 y superponer una nueva capa v33.
_v32_astilleros_brava_island = astilleros_brava_island
_v32_bosque_espectral_island = bosque_espectral_island


def astilleros_brava_island(seed):
    root = _v32_astilleros_brava_island(seed)
    v33_astilleros_upgrade(root, seed)
    return root


def bosque_espectral_island(seed):
    root = _v32_bosque_espectral_island(seed)
    v33_bosque_upgrade(root, seed)
    return root


# ======================================================================
# HUB ISLA v33 - produccion visual, rutas de copa y vida urbana
# ===================================================================

# ======================================================================
# HUB ISLA v34 - estacion conectada, nodo central y optimizacion fina
# ======================================================================

def v34_track_branch(root, name, pts):
    # Ramal ferroviario con traviesas y dos carriles, unido al tramo v25.
    pts=[tuple(p) for p in pts]
    for seg,(a,b) in enumerate(zip(pts,pts[1:])):
        dx,dy=b[0]-a[0],b[1]-a[1]
        length=math.hypot(dx,dy)
        if length<1.0:
            continue
        yaw=math.atan2(dy,dx)
        nx,ny=-math.sin(yaw),math.cos(yaw)
        count=max(2,int(length/7.0))
        for i in range(count):
            t=(i+0.5)/count
            x=a[0]+dx*t
            y=a[1]+dy*t
            box(f"{name}_Traviesa{seg}_{i}",(5.5,14.0,1.3),
                (x,y,3.0),V25_W7_SHADOW,root,rot=(0.0,0.0,yaw),bevel=0.0)
        for side in (-1,1):
            box(f"{name}_Carril{seg}_{side}",(length+1.0,1.5,1.4),
                ((a[0]+b[0])*0.5+nx*side*4.2,
                 (a[1]+b[1])*0.5+ny*side*4.2,4.0),
                V25_W7_COPPER,root,rot=(0.0,0.0,yaw),bevel=0.0)


def v34_station(root,x,y):
    # Andenes laterales: deja despejado el corredor ferroviario central.
    for side in (-1,1):
        box(f"V34_Brava_Anden{side}",(78.0,9.0,3.0),
            (x,y+side*13.0,2.0),V25_W7_IVORY,root,bevel=0.0)
        for j in range(5):
            px=x-31.0+j*15.5
            box(f"V34_Brava_BordeAnden{side}_{j}",(11.0,1.0,1.2),
                (px,y+side*17.0,4.0),V25_W7_COPPER,root,bevel=0.0)
    # Cubierta alta apoyada fuera de la caja libre de los trenes.
    for sx in (-1,1):
        for sy in (-1,1):
            cyl(f"V34_Brava_ColumnaEstacion{sx}_{sy}",1.8,28.0,
                (x+sx*34.0,y+sy*17.0,16.0),V25_W7_COPPER,root,verts=12)
    box("V34_Brava_CubiertaEstacion",(92.0,43.0,4.0),
        (x,y,31.0),V25_W7_ROOF_DARK,root,bevel=0.0)
    box("V34_Brava_FasciaEstacion",(82.0,2.0,6.0),
        (x,y-21.0,26.0),V25_W7_IVORY,root,bevel=0.0)
    cyl("V34_Brava_RelojEstacion",7.5,3.0,
        (x,y-23.0,42.0),V25_W7_COPPER,root,
        rot=(math.pi/2.0,0.0,0.0),verts=32)
    ball("V34_Brava_RelojLuz",1.8,
         (x,y-25.0,42.0),V25_W7_WATER_LIGHT,root,glow=0.4)
    v34_track_branch(root,"V34_Brava_RamalEstacion",
                     [(98.0,56.0),(80.0,78.0),(62.0,100.0),(43.0,122.0),(x,y)])


# Conservar los builders v33 y sumar solo las correcciones v34.
_v33_astilleros_brava_island=astilleros_brava_island
_v33_bosque_espectral_island=bosque_espectral_island


def astilleros_brava_island(seed):
    return _v33_astilleros_brava_island(seed)


def bosque_espectral_island(seed):
    return _v33_bosque_espectral_island(seed)


# ======================================================================
# v38 - Arabasta: oasis con palmeras, dunas y cactus alrededor de la
# ruta y la torre de cupulas de Alubarna. Se envuelve el builder v37 sin
# tocar su geometria base.
# ======================================================================
_v37_alabasta_island = alabasta_island


def v38_arabasta_additions(root, seed):
    rng = random.Random(seed + 3801)
    # Oasis: anillo de palmeras alrededor del pozo de la caravana (-310, -70).
    for k in range(7):
        a = k * 2 * math.pi / 7 + 0.3
        palm2(root, -310 + math.cos(a) * 24, -70 + math.sin(a) * 24, rng)
    # Dunas suaves fuera de la ruta y de la meseta de la ciudad.
    dune_points = ((-372, 140), (-430, -128), (-214, -186), (-262, 196), (-404, 30))
    for i, (x, y) in enumerate(dune_points):
        dune(900 + i, x, y, rng)
    # Cactus junto al camino de entrada.
    for i, (x, y) in enumerate(((-352, 6), (-238, 48), (-196, -118), (-292, -186))):
        cactus2(800 + i, x, y, rng)
    # Cuatro torres de cupula sobre la meseta de Alubarna, a media distancia del palacio.
    city_x, city_y, city_height = 78.0, 18.0, 43.0
    towers = sgroup(root, "Alubarna_TorresCupula", (0, 0, city_height + 2.7))
    for i, a in enumerate((math.pi / 4, 3 * math.pi / 4, 5 * math.pi / 4, 7 * math.pi / 4)):
        tx, ty = city_x + math.cos(a) * 150, city_y + math.sin(a) * 150
        onion2(towers, tx, ty, 26, 5.5, V12_BLUE_LIGHT, V12_GOLD)


def alabasta_island(seed):
    root = _v37_alabasta_island(seed)
    v38_arabasta_additions(root, seed)
    return root


# ======================================================================
# v39 - Pasada visual de las seis islas de mision: torre-hito central
# con cupula, banderas de color alrededor y paleta propia por isla.
# Se envuelve cada builder sin tocar su geometria interna.
# ======================================================================
V39_LANDMARK = {
    "Arabasta": ((236, 200, 130), (70, 140, 220), (224, 181, 93)),
    "Enies_Lobby": ((205, 205, 218), (180, 40, 50), (230, 190, 90)),
    "Triller_Park": ((120, 95, 140), (95, 75, 120), (180, 240, 120)),
    "Marine_Ford": ((150, 160, 175), (40, 50, 70), (200, 200, 210)),
}


def v39_landmark(root, key, seed):
    """Torre-hito central y anillo de banderas. Coordenadas locales de la isla."""
    wall, dome, trim = V39_LANDMARK[key]
    v11_dome_tower(root, f"V39_{key}_Hito", 0.0, 0.0, radius=14.0, height=110.0,
                   wall=wall, dome=dome, trim=trim)
    rng = random.Random(seed + 3901)
    for i in range(8):
        a = i * math.pi / 4 + rng.uniform(-0.08, 0.08)
        x, y = math.cos(a) * 62.0, math.sin(a) * 62.0
        banner(root, x, y, dome if i % 2 else trim, h=28.0, w=5.0, yaw=a)


def _v39_with_landmark(builder, key):
    def wrapped(seed):
        root = builder(seed)
        v39_landmark(root, key, seed)
        return root
    return wrapped


# v40: Arabasta ya tiene su hito (palacio de Alubarna); sin torre extra.
# v41: la torre-hito de v39 caia sobre la avenida de Oris; se quita en Marine Ford.


# ======================================================================
# v40 - Arabasta: relieve real. Campos de dunas con altura (mallas de
# altura que mueren a ras del suelo en su borde) y mesetas de roca
# escalonadas. Solo ocupa las bandas norte y sur, fuera de Alubarna, de la
# ruta de entrada y de las construcciones existentes.
# ======================================================================
V40_SAND = (238, 205, 140)
V40_STRATA = ((186, 134, 86), (214, 166, 108), (160, 110, 72), (232, 196, 140))


def _v40_smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def v40_dune_field(root, name, cx, cy, rx, ry, rot, amp, seed, rgb=V40_SAND,
                   rings=24, segs=72, coast_margin=24.0):
    """Campo de dunas elíptico. Devuelve height_at(x, y) para apoyar objetos encima.

    El borde de la malla queda a z=0.22 (casi a ras del suelo base), así que no hay
    escalón visible. Los vértices que se saldrían de la costa se acercan al centro.
    """
    cr, sr = math.cos(rot), math.sin(rot)
    a1 = 0.55 + seed * 0.37

    def raw(x, y):
        d1 = x * math.cos(a1) + y * math.sin(a1)
        d2 = -x * math.sin(a1) + y * math.cos(a1)
        crest = math.sin(d1 * 0.045 + 1.8 * math.sin(d2 * 0.02 + seed))
        swell = math.sin(x * 0.013 + seed) * math.sin(y * 0.011 - seed)
        return amp * (0.6 + 0.4 * crest) + 0.25 * amp * (0.5 + 0.5 * swell)

    def mask(rho):
        return _v40_smoothstep((1.0 - rho) / 0.45)

    def height_at(x, y):
        dx, dy = x - cx, y - cy
        u = (dx * cr + dy * sr) / rx
        v = (-dx * sr + dy * cr) / ry
        return 0.22 + mask(math.hypot(u, v)) * raw(x, y)

    verts = [(cx, cy, 0.22 + raw(cx, cy))]
    for r in range(1, rings + 1):
        rho = r / rings
        for s in range(segs):
            t = 2.0 * math.pi * s / segs
            u, v = rho * rx * math.cos(t), rho * ry * math.sin(t)
            x, y = cx + u * cr - v * sr, cy + u * sr + v * cr
            limit = v12_radius("alabasta", math.atan2(y, x)) - coast_margin
            dist = math.hypot(x, y)
            if dist > limit:
                x, y = x * limit / dist, y * limit / dist
            verts.append((x, y, 0.22 + mask(rho) * raw(x, y)))
    faces = [(0, 1 + s, 1 + (s + 1) % segs) for s in range(segs)]
    for r in range(1, rings):
        a0, b0 = 1 + (r - 1) * segs, 1 + r * segs
        for s in range(segs):
            n = (s + 1) % segs
            faces.append((a0 + s, b0 + s, b0 + n, a0 + n))
    solid(name, _pydata(verts, faces), (0, 0, 0), rgb, root, rough=0.95, smooth=True)
    return height_at


def v40_mesa(root, name, x, y, radius, height, tiers=4, seed=0, z=0.2):
    """Meseta erosionada: tiers de roca estratificada que se estrechan hacia arriba."""
    rng = random.Random(seed + 4001)
    tier_h = height / tiers
    for i in range(tiers):
        r_bot = radius * (1.0 - 0.17 * i)
        r_top = radius * (1.0 - 0.17 * (i + 1)) + radius * 0.05
        cone(f"{name}_Estrato{i}", r_bot, r_top, tier_h,
             (x + rng.uniform(-1.5, 1.5), y + rng.uniform(-1.5, 1.5), z + tier_h * (i + 0.5)),
             V40_STRATA[(i + seed) % len(V40_STRATA)], root, rot=(0.0, 0.0, rng.uniform(0, 6.28)),
             verts=11, rough=0.95)
    cyl(f"{name}_Cima", radius * (1.0 - 0.17 * tiers) + radius * 0.1, 1.4,
        (x, y, z + height + 0.5), V12_SAND_LIGHT, root, verts=11, rough=0.9)


def v40_arabasta_relief(root, seed):
    rng = random.Random(seed + 4040)
    north = v40_dune_field(root, "V40_DunasNorte", 95.0, 332.0, 150.0, 62.0, 0.0, 17.0, 1.0)
    south = v40_dune_field(root, "V40_DunasSur", 45.0, -325.0, 125.0, 52.0, 0.1, 15.0, 2.0)
    # Cactus sobre las dunas, a la altura real del terreno.
    for i, (fx, fy, fn) in enumerate(((95.0, 332.0, north), (45.0, -325.0, south))):
        for k in range(6):
            x = fx + rng.uniform(-80.0, 80.0)
            y = fy + rng.uniform(-24.0, 24.0)
            g = cactus2(700 + i * 10 + k, x, y, rng)
            g.location.z = fn(x, y) - 0.2
    # Mesetas de roca en los extremos de las bandas.
    mesas = ((-85.0, 322.0, 22, 60), (40.0, 362.0, 24, 85), (150.0, 340.0, 20, 55),
             (214.0, 276.0, 26, 70), (-70.0, -340.0, 24, 62), (140.0, -315.0, 22, 66))
    for i, (x, y, r, h) in enumerate(mesas):
        v40_mesa(root, f"V40_Meseta{i}", x, y, r, h, tiers=4, seed=i)
    v13_rock_spire(root, "V40_EspolonSur", -10.0, -365.0, 18, 80,
                   (186, 134, 86), (160, 110, 72), seed=3)


_v39_alabasta_island = alabasta_island


def alabasta_island(seed):
    root = _v39_alabasta_island(seed)
    v40_arabasta_relief(root, seed)
    return root


# ======================================================================
# v41 - Marine Ford: relieve real. Colinas de piedra en terrazas (mallas de
# altura que mueren a ras del suelo en su borde), espolones de roca y
# pinares. Solo ocupa las esquinas noreste/sureste detras de la fortaleza y
# las bandas norte/sur de la costa; no toca la bahia, Oris, el HQ ni los
# distritos.
# ======================================================================
V41_STONE = (138, 152, 176)
V41_ROCK_A = (92, 111, 134)
V41_ROCK_B = (61, 76, 100)


def v41_relief_field(root, name, profile, cx, cy, rx, ry, rot, amp, seed,
                     rgb=V41_STONE, style="terrace", steps=4,
                     rings=24, segs=72, coast_margin=24.0, lake=None):
    """Campo de relieve elíptico. style='terrace' escalona la altura en `steps` niveles.

    Devuelve height_at(x, y). El borde de la malla queda a z=0.22, a ras del suelo base.
    Los vértices que se saldrían de la costa se acercan al centro.
    """
    cr, sr = math.cos(rot), math.sin(rot)
    a1 = 0.55 + seed * 0.37

    def raw(x, y):
        d1 = x * math.cos(a1) + y * math.sin(a1)
        d2 = -x * math.sin(a1) + y * math.cos(a1)
        crest = math.sin(d1 * 0.03 + 1.6 * math.sin(d2 * 0.018 + seed))
        swell = math.sin(x * 0.017 + seed) * math.sin(y * 0.015 - seed)
        t = 0.5 + 0.5 * (0.65 * crest + 0.35 * swell)
        t = max(0.0, min(1.0, t))
        if style == "terrace":
            s = t * steps
            k = math.floor(s)
            t = (k + _v40_smoothstep((s - k - 0.4) / 0.25)) / steps
        if lake is not None:
            # Hoyo plano de radio 0.55*r que sube hasta altura completa en 1.15*r.
            d = math.hypot(x - lake[0], y - lake[1])
            t *= _v40_smoothstep((d - lake[2] * 0.55) / (lake[2] * 0.6))
        return amp * t

    def mask(rho):
        return _v40_smoothstep((1.0 - rho) / 0.4)

    def height_at(x, y):
        dx, dy = x - cx, y - cy
        u = (dx * cr + dy * sr) / rx
        v = (-dx * sr + dy * cr) / ry
        return 0.22 + mask(math.hypot(u, v)) * raw(x, y)

    verts = [(cx, cy, 0.22 + raw(cx, cy))]
    for r in range(1, rings + 1):
        rho = r / rings
        for s in range(segs):
            t = 2.0 * math.pi * s / segs
            u, v = rho * rx * math.cos(t), rho * ry * math.sin(t)
            x, y = cx + u * cr - v * sr, cy + u * sr + v * cr
            limit = v12_radius(profile, math.atan2(y, x)) - coast_margin
            dist = math.hypot(x, y)
            if dist > limit:
                x, y = x * limit / dist, y * limit / dist
            verts.append((x, y, 0.22 + mask(rho) * raw(x, y)))
    faces = [(0, 1 + s, 1 + (s + 1) % segs) for s in range(segs)]
    for r in range(1, rings):
        a0, b0 = 1 + (r - 1) * segs, 1 + r * segs
        for s in range(segs):
            n = (s + 1) % segs
            faces.append((a0 + s, b0 + s, b0 + n, a0 + n))
    solid(name, _pydata(verts, faces), (0, 0, 0), rgb, root, rough=0.95, smooth=True)
    return height_at


def v41_marine_ford_relief(root, seed):
    rng = random.Random(seed + 4141)
    fields = (
        # (nombre, cx, cy, rx, ry, rot, amp, spire)
        ("NE", 305.0, 205.0, 50.0, 62.0, 0.0, 28.0, (310.0, 215.0, 20, 80)),
        ("SE", 305.0, -205.0, 50.0, 62.0, 0.0, 28.0, (310.0, -215.0, 20, 80)),
        ("N", 130.0, 345.0, 70.0, 32.0, 0.0, 22.0, (105.0, 352.0, 16, 62)),
        ("S", 130.0, -345.0, 70.0, 32.0, 0.0, 22.0, (105.0, -352.0, 16, 62)),
    )
    for i, (tag, cx, cy, rx, ry, rot, amp, spire) in enumerate(fields):
        fn = v41_relief_field(root, f"V41_Colinas{tag}", "marineford",
                              cx, cy, rx, ry, rot, amp, 1.0 + i)
        sx, sy, sr_, sh = spire
        v13_rock_spire(root, f"V41_Espolon{tag}", sx, sy, sr_, sh,
                       V41_ROCK_A, V41_ROCK_B, seed=i)
        # Pinar en las terrazas, a la altura real del terreno.
        for k in range(7):
            x = cx + rng.uniform(-0.7, 0.7) * rx
            y = cy + rng.uniform(-0.7, 0.7) * ry
            g = tree_pine(900 + i * 20 + k, x, y, rng, sc=rng.uniform(2.6, 3.6))
            g.location.z = fn(x, y) - 0.1
    # Segundo espolon en cada flanco de la bahia, lejos de las dársenas.
    v13_rock_spire(root, "V41_EspolonCostaN", 188.0, 318.0, 15, 58, V41_ROCK_A, V41_ROCK_B, seed=5)
    v13_rock_spire(root, "V41_EspolonCostaS", 188.0, -318.0, 15, 58, V41_ROCK_A, V41_ROCK_B, seed=6)


_v40_bastion_island = v17_bastion_island


def v17_bastion_island(seed):
    root = _v40_bastion_island(seed)
    v41_marine_ford_relief(root, seed)
    return root


# ======================================================================
# lago en el cuadrante noreste (la zona que el bosque gigante deja libre) y
# dos lomas en el anillo interior. Los santuarios, el campanario y las
# pasarelas siguen flotando muy por encima de esta capa.
# ======================================================================
V42_MEADOW = (112, 163, 117)
V42_MEADOW_LIGHT = (140, 182, 128)


# ======================================================================
# v44 - Pasada grande sobre las seis islas de mision.
#
# Cada isla se construye igual que en v43 y despues recibe una capa nueva:
#   1. Se escanea lo que ya ocupa el suelo (edificios, agua, plazas) en una
#      cuadricula de 6 studs. Nada nuevo se coloca encima de lo existente.
#   2. Relieve alto (hasta 40-60 studs) con cuatro tonos segun altura y
#      pendiente (hierba/arena, media, cima, roca), en vez de un color plano.
#   3. Acantilados y espolones de roca en la costa.
#   4. Identidad propia por isla (dunas y mesas, arcoiris e islotes, cascadas,
#      niebla y tumbas, manglares y burbujas, bateria y atalayas).
#   5. Espuma y olas rotas alrededor de la costa.
#   6. Variacion de tono por objeto (tres niveles) para que no se vea plano.
# Todo lo nuevo se llama V44_* para poder localizarlo o borrarlo.
# ======================================================================
V44_CELL = 6.0
V44_HALF = 450.0
V44_N = int(2.0 * V44_HALF / V44_CELL)
V44_TAU = 2.0 * math.pi

# Posiciones locales de los marcadores de jugabilidad (seccion 6 del diseno v4):
# (tipo, angulo en grados, radio en studs). Se reservan para que el relieve no los entierre.
V44_SLOTS = (
    ("JEFE", 0.0, 110.0),
    ("FLECHA", 60.0, 120.0),
    ("RETO", 150.0, 150.0),
    ("PUZZLE", 200.0, 130.0),
    ("SECRETO", 270.0, 140.0),
    ("RAZA", 320.0, 100.0),
)

V44_WATER_WORDS = ("agua", "water", "lago", "laguna", "lake", "bahia", "canal", "darsena", "dársena", "fuente", "pozo", "oasis")
V44_GROUND_WORDS = ("superficie", "terraza", "acantilado", "talud", "terreno", "territorio",
                    "meseta", "casco", "fondo", "banco", "base", "isla")

# Paletas de cuatro tonos: (bajo, medio, cima, roca)
V44_PAL = {
    "Arabasta": {
        "dune": ((240, 206, 132), (228, 184, 112), (246, 222, 160), (190, 138, 88)),
        "mesa": ((212, 160, 100), (192, 136, 86), (236, 200, 140), (150, 100, 68)),
    },
    "Enies_Lobby": {
        "terrace": ((126, 168, 110), (158, 190, 128), (214, 206, 176), (146, 136, 122)),
    },
    "Triller_Park": {
        "grave": ((64, 58, 82), (84, 74, 104), (122, 110, 142), (44, 38, 58)),
    },
    "Marine_Ford": {
        "terrace": ((108, 136, 124), (138, 158, 150), (216, 224, 234), (96, 110, 134)),
    },
}

# ---------- Variacion de tono por objeto (aspecto pintado a mano) ----------
_v44_jitter = [None]
_v44_material_base = material


def material(rgb, rough=0.75, glow=0.0):
    rng = _v44_jitter[0]
    if rng is not None and glow <= 0.0:
        level = rng.choice((0, 1, 1, 2))
        if level != 1:
            k = 0.94 if level == 0 else 1.06
            warm = -3 if level == 0 else 3
            rgb = (max(0, min(255, int(rgb[0] * k + warm))),
                   max(0, min(255, int(rgb[1] * k))),
                   max(0, min(255, int(rgb[2] * k - warm))))
    return _v44_material_base(rgb, rough, glow)


# ---------- Cuadricula de ocupacion ----------
class V44Occ:
    """Que hay ya en el suelo de una isla (coordenadas locales)."""
    FREE, BUILT, HILL = 0, 1, 2

    def __init__(self, profile):
        self.profile = profile
        self.cells = bytearray(V44_N * V44_N)
        self.heights = {}
        self.props = []

    def idx(self, x, y):
        i = int((x + V44_HALF) // V44_CELL)
        j = int((y + V44_HALF) // V44_CELL)
        if 0 <= i < V44_N and 0 <= j < V44_N:
            return j * V44_N + i
        return -1

    def block_rect(self, x0, y0, x1, y1, pad=0.0):
        i0 = max(0, int((x0 - pad + V44_HALF) // V44_CELL))
        i1 = min(V44_N - 1, int((x1 + pad + V44_HALF) // V44_CELL))
        j0 = max(0, int((y0 - pad + V44_HALF) // V44_CELL))
        j1 = min(V44_N - 1, int((y1 + pad + V44_HALF) // V44_CELL))
        for j in range(j0, j1 + 1):
            base = j * V44_N
            for i in range(i0, i1 + 1):
                self.cells[base + i] = self.BUILT

    def _disc_cells(self, x, y, r):
        i0 = max(0, int((x - r + V44_HALF) // V44_CELL))
        i1 = min(V44_N - 1, int((x + r + V44_HALF) // V44_CELL))
        j0 = max(0, int((y - r + V44_HALF) // V44_CELL))
        j1 = min(V44_N - 1, int((y + r + V44_HALF) // V44_CELL))
        rr = (r + V44_CELL * 0.5) ** 2
        for j in range(j0, j1 + 1):
            cy = -V44_HALF + (j + 0.5) * V44_CELL
            for i in range(i0, i1 + 1):
                cx = -V44_HALF + (i + 0.5) * V44_CELL
                if (cx - x) ** 2 + (cy - y) ** 2 <= rr:
                    yield j * V44_N + i

    def block_disc(self, x, y, r):
        for k in self._disc_cells(x, y, r):
            self.cells[k] = self.BUILT

    def coast(self, a):
        return v12_radius(self.profile, a)

    def inside(self, x, y, margin=0.0):
        return math.hypot(x, y) <= self.coast(math.atan2(y, x)) - margin

    def _ellipse_cells(self, cx, cy, rx, ry, rot):
        cr, sr = math.cos(rot), math.sin(rot)
        big = max(rx, ry) + V44_CELL
        i0 = max(0, int((cx - big + V44_HALF) // V44_CELL))
        i1 = min(V44_N - 1, int((cx + big + V44_HALF) // V44_CELL))
        j0 = max(0, int((cy - big + V44_HALF) // V44_CELL))
        j1 = min(V44_N - 1, int((cy + big + V44_HALF) // V44_CELL))
        for j in range(j0, j1 + 1):
            py = -V44_HALF + (j + 0.5) * V44_CELL - cy
            for i in range(i0, i1 + 1):
                px = -V44_HALF + (i + 0.5) * V44_CELL - cx
                u = (px * cr + py * sr) / rx
                v = (-px * sr + py * cr) / ry
                if u * u + v * v <= 1.0:
                    yield j * V44_N + i

    def ellipse_free(self, cx, cy, rx, ry, rot, pad=8.0, margin=34.0):
        rx, ry = rx + pad, ry + pad
        cr, sr = math.cos(rot), math.sin(rot)
        for s in range(24):
            t = V44_TAU * s / 24.0
            x = cx + rx * math.cos(t) * cr - ry * math.sin(t) * sr
            y = cy + rx * math.cos(t) * sr + ry * math.sin(t) * cr
            if not self.inside(x, y, margin):
                return False
        for k in self._ellipse_cells(cx, cy, rx, ry, rot):
            if self.cells[k] != self.FREE:
                return False
        return True

    def claim_hill(self, cx, cy, rx, ry, rot, fn):
        for k in self._ellipse_cells(cx, cy, rx + 4.0, ry + 4.0, rot):
            if self.cells[k] == self.FREE:
                self.cells[k] = self.HILL
                self.heights[k] = fn

    def ground_z(self, x, y):
        fn = self.heights.get(self.idx(x, y))
        return fn(x, y) if fn else 0.18

    def can_put(self, x, y, r, allow_hill=True, margin=8.0):
        if not self.inside(x, y, margin):
            return False
        for k in self._disc_cells(x, y, r):
            c = self.cells[k]
            if c == self.BUILT or (c == self.HILL and not allow_hill):
                return False
        rr = r + 0.0
        for (px, py, pr) in self.props:
            if (x - px) ** 2 + (y - py) ** 2 < (rr + pr) ** 2:
                return False
        return True

    def take(self, x, y, r, allow_hill=True, margin=8.0):
        if self.can_put(x, y, r, allow_hill, margin):
            self.props.append((x, y, r))
            return True
        return False

    def pick(self, rng, r, ring=(0.12, 0.92), allow_hill=True, tries=80, margin=8.0):
        for _ in range(tries):
            a = rng.uniform(0.0, V44_TAU)
            rr = self.coast(a) * rng.uniform(*ring)
            x, y = math.cos(a) * rr, math.sin(a) * rr
            if self.can_put(x, y, r, allow_hill, margin):
                return x, y
        return None

    def free_fraction(self):
        free = sum(1 for c in self.cells if c == self.FREE)
        return free


def v44_scan(coll, occ):
    """Marca en la cuadricula todo lo que la isla ya tiene construido."""
    bpy.context.view_layer.update()
    marked = 0
    for obj in coll.all_objects:
        if obj.type != "MESH":
            continue
        if obj.get("V46_LAND_SURFACE", False):
            continue  # la superficie propia no debe bloquear el vestido ni la vegetacion
        try:
            mw = obj.matrix_world
            pts = [mw @ Vector(c) for c in obj.bound_box]
        except Exception:
            continue
        xs = [p.x for p in pts]
        ys = [p.y for p in pts]
        zs = [p.z for p in pts]
        x0, x1, y0, y1, z0, z1 = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
        if z1 < -1.0 or z0 > 40.0:
            continue  # bajo la cubierta o flotando muy alto
        big = (x1 - x0) > 140.0 or (y1 - y0) > 140.0
        name = obj.name.lower()
        if big:
            if any(w in name for w in V44_WATER_WORDS):
                pass
            elif z1 < 4.0 or any(w in name for w in V44_GROUND_WORDS):
                bluish = False
                try:
                    c = obj.data.materials[0].diffuse_color
                    bluish = c[2] > c[0] * 1.25 and c[2] > 0.15
                except Exception:
                    pass
                if not (bluish and z1 < 1.5):
                    continue  # suelo, terraza o mancha de bioma
        occ.block_rect(x0, y0, x1, y1, pad=3.0)
        marked += 1
    return marked


def v44_reserve(occ):
    occ.block_disc(-R_ISLE + 12.0, 0.0, 40.0)
    for _tipo, deg, r in V44_SLOTS:
        a = math.radians(deg)
        occ.block_disc(math.cos(a) * r, math.sin(a) * r, 16.0)


# ---------- Relieve con cuatro tonos ----------
def v44_terrain(root, name, profile, cx, cy, rx, ry, rot, amp, seed, palette,
                style="smooth", steps=4, rings=22, segs=64, coast_margin=24.0):
    """Campo de relieve elíptico. La malla se parte en cuatro objetos por altura y pendiente.

    Devuelve height_at(x, y). La cima alcanza `amp` studs (se normaliza).
    """
    cr, sr = math.cos(rot), math.sin(rot)
    a1 = 0.55 + seed * 0.37

    def raw(x, y):
        d1 = x * math.cos(a1) + y * math.sin(a1)
        d2 = -x * math.sin(a1) + y * math.cos(a1)
        crest = math.sin(d1 * 0.03 + 1.6 * math.sin(d2 * 0.018 + seed))
        swell = math.sin(x * 0.017 + seed) * math.sin(y * 0.015 - seed)
        t = 0.5 + 0.5 * (0.65 * crest + 0.35 * swell)
        t = max(0.0, min(1.0, t))
        if style == "terrace":
            s = t * steps
            k = math.floor(s)
            t = (k + _v40_smoothstep((s - k - 0.4) / 0.25)) / steps
        return t

    def mask(rho):
        return _v40_smoothstep((1.0 - rho) / 0.45)

    # Normaliza para que la cima llegue de verdad a `amp`.
    peak = 0.05
    for a in range(0, 48):
        for b in range(0, 14):
            t = V44_TAU * a / 48.0
            rho = b / 14.0
            x = cx + rho * rx * math.cos(t) * cr - rho * ry * math.sin(t) * sr
            y = cy + rho * rx * math.cos(t) * sr + rho * ry * math.sin(t) * cr
            peak = max(peak, raw(x, y) * mask(rho))
    gain = max(1.0, min(2.4, 1.0 / peak))

    def height_at(x, y):
        dx, dy = x - cx, y - cy
        u = (dx * cr + dy * sr) / rx
        v = (-dx * sr + dy * cr) / ry
        return 0.22 + amp * gain * mask(math.hypot(u, v)) * raw(x, y)

    verts = [(cx, cy, 0.22 + amp * gain * raw(cx, cy))]
    for r in range(1, rings + 1):
        rho = r / rings
        for s in range(segs):
            t = V44_TAU * s / segs
            u, v = rho * rx * math.cos(t), rho * ry * math.sin(t)
            x, y = cx + u * cr - v * sr, cy + u * sr + v * cr
            limit = v12_radius(profile, math.atan2(y, x)) - coast_margin
            dist = math.hypot(x, y)
            if dist > limit:
                x, y = x * limit / dist, y * limit / dist
            verts.append((x, y, 0.22 + amp * gain * mask(rho) * raw(x, y)))
    faces = [(0, 1 + s, 1 + (s + 1) % segs) for s in range(segs)]
    for r in range(1, rings):
        a0, b0 = 1 + (r - 1) * segs, 1 + r * segs
        for s in range(segs):
            n = (s + 1) % segs
            faces.append((a0 + s, b0 + s, b0 + n, a0 + n))

    groups = ([], [], [], [])  # bajo, medio, cima, roca
    for f in faces:
        zs = [verts[i][2] for i in f]
        edge = max(math.hypot(verts[f[i]][0] - verts[f[(i + 1) % len(f)]][0],
                              verts[f[i]][1] - verts[f[(i + 1) % len(f)]][1]) for i in range(len(f)))
        drop = max(zs) - min(zs)
        t = (sum(zs) / len(zs) - 0.22) / max(1.0, amp)
        if drop > 0.95 * max(edge, 0.5):
            cls = 3
        elif t < 0.30:
            cls = 0
        elif t < 0.64:
            cls = 1
        else:
            cls = 2
        groups[cls].append(f)
    suffix = ("Base", "Media", "Cima", "Roca")
    for cls, fs in enumerate(groups):
        if not fs:
            continue
        remap = {}
        vv = []
        ff = []
        for f in fs:
            face = []
            for i in f:
                if i not in remap:
                    remap[i] = len(vv)
                    vv.append(verts[i])
                face.append(remap[i])
            ff.append(tuple(face))
        solid(f"{name}_{suffix[cls]}", _pydata(vv, ff), (0, 0, 0), palette[cls], root,
              rough=0.95, smooth=(style == "smooth"))
    return height_at


def v44_hill(root, occ, rng, tag, sizes, amp, palette, style, seed, steps=4,
             ring=(0.18, 0.84), aspect=(0.6, 1.0)):
    """Busca un hueco libre (del tamano mas grande al mas pequeno) y levanta una colina."""
    for rmin, rmax in tuple(sizes) + ((26.0, 38.0),):
        for _ in range(140):
            a = rng.uniform(0.0, V44_TAU)
            rr = occ.coast(a) * rng.uniform(*ring)
            cx, cy = math.cos(a) * rr, math.sin(a) * rr
            rx = rng.uniform(rmin, rmax)
            ry = rx * rng.uniform(*aspect)
            rot = rng.uniform(0.0, math.pi)
            if not occ.ellipse_free(cx, cy, rx, ry, rot, pad=(8.0 if rmin > 30.0 else 4.0)):
                continue
            fn = v44_terrain(root, f"V44_{tag}", occ.profile, cx, cy, rx, ry, rot, amp,
                             seed, palette, style, steps)
            occ.claim_hill(cx, cy, rx, ry, rot, fn)
            return {"fn": fn, "cx": cx, "cy": cy, "rx": rx, "ry": ry, "rot": rot, "amp": amp}
    return None


def v44_scatter_hill(occ, rng, hill, count, place, rho_max=0.78, t_lo=0.0, t_hi=0.9, r=5.0):
    """Reparte `count` elementos sobre una colina, a la altura real del terreno."""
    cr, sr = math.cos(hill["rot"]), math.sin(hill["rot"])
    placed = 0
    for _ in range(count * 14):
        if placed >= count:
            break
        a = rng.uniform(0.0, V44_TAU)
        rho = rho_max * math.sqrt(rng.random())
        u, v = rho * hill["rx"] * math.cos(a), rho * hill["ry"] * math.sin(a)
        x, y = hill["cx"] + u * cr - v * sr, hill["cy"] + u * sr + v * cr
        z = hill["fn"](x, y)
        t = (z - 0.22) / max(1.0, hill["amp"])
        if t < t_lo or t > t_hi:
            continue
        if not occ.take(x, y, r):
            continue
        place(x, y, z)
        placed += 1
    return placed


def v44_scatter_free(occ, rng, count, place, r=5.0, ring=(0.15, 0.92), allow_hill=True):
    placed = 0
    for _ in range(count):
        spot = occ.pick(rng, r, ring, allow_hill)
        if spot is None:
            continue
        occ.take(spot[0], spot[1], r, allow_hill)
        place(spot[0], spot[1], occ.ground_z(spot[0], spot[1]))
        placed += 1
    return placed


def v44_lift(g, z):
    g.location.z = z - 0.1
    return g


def v44_tree(kind, i, x, y, z, rng, sc, col=None, trunk=None):
    if kind == "pine":
        g = tree_pine(i, x, y, rng, sc=sc, col=col)
    elif kind == "dead":
        g = dead_tree(i, x, y, rng, sc=sc, col=col or (60, 48, 56))
    elif kind == "sakura":
        g = sakura_big(i, x, y, rng, sc=sc)
    else:
        g = tree_round(i, x, y, rng, sc=sc, col=col, trunk=trunk or TRUNK)
    return v44_lift(g, z)


# ---------- Costa: acantilados, espolones y espuma ----------
def v44_rim(root, occ, rng, count, cols, hmin, hmax, tag="Risco"):
    """Espolones de roca pegados a la costa: dan silueta de acantilado."""
    placed = 0
    for _ in range(count * 5):
        if placed >= count:
            break
        a = rng.uniform(0.0, V44_TAU)
        rr = occ.coast(a) - rng.uniform(12.0, 26.0)
        x, y = math.cos(a) * rr, math.sin(a) * rr
        rad = rng.uniform(7.0, 15.0)
        if not occ.take(x, y, rad + 2.0, allow_hill=False, margin=4.0):
            continue
        v13_rock_spire(root, f"V44_{tag}{placed}", x, y, rad, rng.uniform(hmin, hmax),
                       cols[0], cols[1], seed=placed)
        placed += 1
    return placed


def v44_foam(root, occ, rng):
    """Olas rotas alrededor de la costa, a nivel del mar (z = -47)."""
    arcs = 0
    for ring_i, (off, width, col) in enumerate(((26.0, 3.2, (238, 252, 255)),
                                                 (46.0, 2.4, (205, 242, 255)),
                                                 (68.0, 1.8, (172, 232, 255)))):
        a = rng.uniform(0.0, V44_TAU)
        end = a + V44_TAU
        while a < end:
            span = rng.uniform(0.10, 0.30)
            gap = rng.uniform(0.05, 0.16)
            pts = []
            for s in range(8):
                t = a + span * s / 7.0
                rr = occ.coast(t) + off + 2.5 * math.sin(t * 9.0 + ring_i)
                pts.append((math.cos(t) * rr, math.sin(t) * rr))
            ribbon(f"V44_Espuma{ring_i}", pts, width, -47.2, col, root, thick=0.3, rough=0.3, glow=0.5)
            arcs += 1
            a += span + gap
    return arcs


def v44_waterfall(root, occ, rng, a, name):
    """Arroyo que corre hasta el borde y cae al mar siguiendo la pared de la isla."""
    rr = occ.coast(a)
    ca, sa = math.cos(a), math.sin(a)
    pts = [(ca * r, sa * r) for r in (rr - 84.0, rr - 56.0, rr - 28.0, rr - 4.0)]
    for r in range(int(rr - 90), int(rr - 2), 6):
        if not occ.can_put(ca * r, sa * r, 6.0, allow_hill=False, margin=0.0):
            return False
    occ.take(ca * (rr - 44.0), sa * (rr - 44.0), 18.0, allow_hill=False, margin=0.0)
    water = (96, 200, 240)
    ribbon(f"{name}_Orilla", pts, 11.0, 0.23, (236, 250, 255), root, thick=0.25, rough=0.5)
    ribbon(f"{name}_Arroyo", pts, 7.0, 0.32, water, root, thick=0.3, rough=0.15, glow=0.4)
    # Caida por la pared (dos tramos) y chorro libre hasta el mar.
    for (d0, z0, d1, z1) in ((0.0, 0.3, 10.5, -5.0), (10.5, -5.0, 27.3, -15.0)):
        dx, dz = d1 - d0, z1 - z0
        length = math.hypot(dx, dz)
        theta = math.atan2(-dz, dx)
        mx, mz = (d0 + d1) / 2.0 + 0.9, (z0 + z1) / 2.0 + 0.6
        box(f"{name}_Caida", (length, 7.0, 1.3), (ca * (rr + mx), sa * (rr + mx), mz), water, root,
            rot=(0.0, theta, a), glow=0.5, bevel=0.0)
    box(f"{name}_Chorro", (1.6, 7.0, 31.0), (ca * (rr + 28.2), sa * (rr + 28.2), -30.5), (170, 224, 248), root,
        rot=(0.0, 0.0, a), glow=0.55, bevel=0.0)
    for k in range(4):
        ball(f"{name}_Espuma{k}", rng.uniform(2.6, 4.4),
             (ca * (rr + 29.0) + rng.uniform(-3, 3), sa * (rr + 29.0) + rng.uniform(-3, 3), -46.5 + k * 0.4),
             (244, 252, 255), root, scale=(1.4, 1.4, 0.5), rough=0.5, glow=0.4)
    return True


def v44_waterfalls(root, occ, rng, count, name):
    done = 0
    for _ in range(count * 14):
        if done >= count:
            break
        a = rng.uniform(0.0, V44_TAU)
        if abs(v12_wrap_angle(a - math.pi)) < 0.35:
            continue  # la entrada mira al hub
        if v44_waterfall(root, occ, rng, a, f"V44_{name}{done}"):
            done += 1
    return done


# ---------- Piezas de identidad ----------
def v44_rainbow(root, cx, cy, yaw, radius, z0=-2.0):
    """Arcoiris vertical hecho de segmentos de cilindro; sus patas apoyan en el suelo."""
    colors = ((235, 72, 82), (250, 152, 62), (250, 226, 84), (112, 206, 112),
              (82, 172, 236), (96, 112, 222), (162, 102, 216))
    nseg = 22
    for bi, col in enumerate(colors):
        rr = radius - bi * 2.7
        for s in range(nseg):
            am = math.pi * (s + 0.5) / nseg
            u, zz = math.cos(am) * rr, math.sin(am) * rr
            ln = 2.0 * rr * math.sin(math.pi / (2 * nseg)) * 1.08
            cylinder_loc = (cx + u * math.cos(yaw), cy + u * math.sin(yaw), z0 + zz)
            cyl(f"V44_Arcoiris{bi}", 1.45, ln, cylinder_loc, col, root,
                rot=(0.0, -am, yaw), verts=8, rough=0.35, glow=0.45)


def v44_float_islet(root, x, y, z, s, rng, leaf, with_fall=True):
    g = sgroup(root, "V44_Islote", (x, y, z))
    cone("Roca", 3.0 * s, 14.0 * s, 24.0 * s, (0, 0, -12.0 * s), (150, 160, 172), g, verts=9, rough=0.95)
    cone("RocaOscura", 2.0 * s, 9.0 * s, 20.0 * s, (3.0 * s, 1.0 * s, -14.0 * s), (112, 122, 140), g, verts=7, rough=0.95)
    cyl("Cesped", 14.6 * s, 1.8 * s, (0, 0, 0.9 * s), (126, 196, 124), g, verts=18, rough=0.9)
    for k in range(3):
        ico("Nube", rng.uniform(4.0, 7.0) * s, (rng.uniform(-8, 8) * s, rng.uniform(-8, 8) * s, -22.0 * s),
            (244, 250, 252), g, scale=(1.6, 1.2, 0.5), sub=1, rough=1.0)
    if with_fall:
        box("Cascada", (1.8 * s, 4.0 * s, 22.0 * s), (13.0 * s, 0, -9.0 * s), (160, 220, 246), g, glow=0.5, bevel=0.0)
    gt = tree_round(980 + int(x) % 50, x, y, rng, sc=2.2 * s, col=leaf, trunk=V25_SKY_OLD)
    gt.location.z = z + 1.6 * s
    return g


def v44_mangrove(root, x, y, h, rng, leaf, wood):
    g = sgroup(root, "V44_Mangle", (x, y, 0.1), rng.uniform(0.0, V44_TAU))
    cone("Tronco", 2.6, 1.5, h, (0, 0, 4.0 + h / 2.0), wood, g, verts=8, rough=0.9)
    zh = h * 0.55
    for k in range(7):
        a = k * V44_TAU / 7.0 + rng.uniform(-0.2, 0.2)
        reach = rng.uniform(8.0, 13.0)
        length = math.hypot(reach, zh)
        beta = -math.atan2(reach, zh)
        cone("Raiz", 0.4, 1.5, length, (math.cos(a) * reach / 2.0, math.sin(a) * reach / 2.0, zh / 2.0 + 1.0),
             wood, g, rot=(0.0, beta, a), verts=6, rough=0.9)
    for (dx, dy, dz, rr) in ((0, 0, h + 7.0, 8.5), (5.0, 2.0, h + 3.0, 6.0), (-4.0, -3.0, h + 5.0, 6.5)):
        ico("Copa", rr, (dx, dy, dz), leaf, g, scale=(1.2, 1.2, 0.8), sub=2, smooth=True, rough=0.9)
    return g


def v44_tombstone(root, x, y, z, rng):
    g = sgroup(root, "V44_Lapida", (x, y, z), rng.uniform(0.0, V44_TAU))
    stone = (122, 126, 138)
    h = rng.uniform(3.2, 5.6)
    box("Losa", (1.0, 2.6, h), (0, 0, h / 2.0), stone, g, rot=(0.0, rng.uniform(-0.12, 0.12), 0.0), bevel=0.0, rough=0.95)
    ball("Remate", 1.3, (0, 0, h), stone, g, scale=(0.4, 1.0, 0.8), rough=0.95)
    box("Tierra", (3.0, 4.2, 0.5), (0.3, 0, 0.25), (52, 44, 60), g, bevel=0.0)
    if rng.random() < 0.35:
        box("Cruz", (0.8, 0.8, 6.5), (-2.0, 0, 3.2), (96, 84, 80), g, bevel=0.0)
        box("CruzBrazo", (0.8, 3.4, 0.8), (-2.0, 0, 4.6), (96, 84, 80), g, bevel=0.0)
    return g


def v44_fog(root, x, y, z, rng, rgb=(152, 142, 176)):
    g = sgroup(root, "V44_Niebla", (x, y, z))
    for _ in range(rng.randint(3, 5)):
        ball("Bruma", rng.uniform(9.0, 16.0), (rng.uniform(-14, 14), rng.uniform(-10, 10), rng.uniform(0, 2)),
             rgb, g, scale=(1.6, 1.2, 0.28), rough=1.0, glow=0.06)
    return g


def v44_dust_devil(root, x, y, z, rng):
    for k in range(9):
        ball(f"V44_Remolino{k}", 6.0 + k * 2.6,
             (x + math.sin(k * 0.9) * k * 1.4, y + math.cos(k * 0.9) * k * 1.4, z + 5.0 + k * 7.0),
             (226 - k * 2, 196 - k * 2, 142), root, scale=(1.0, 1.0, 0.34), rough=1.0)


def v44_obelisk(root, x, y, z, rng):
    g = sgroup(root, "V44_Obelisco", (x, y, z), rng.uniform(0.0, V44_TAU))
    h = rng.uniform(16.0, 26.0)
    box("Fuste", (3.4, 3.4, h), (0, 0, h / 2.0), (226, 196, 140), g, rough=0.9)
    cone("Punta", 2.6, 0.0, 4.0, (0, 0, h + 2.0), GOLD, g, verts=4, rot=(0.0, 0.0, math.pi / 4), glow=0.6)
    box("Base", (5.4, 5.4, 1.6), (0, 0, 0.8), (190, 150, 100), g, bevel=0.0)
    return g


def v44_bubble(root, x, y, z, r, rng):
    cols = ((255, 190, 220), (190, 235, 255), (200, 255, 225), (255, 238, 190), (226, 205, 255))
    ball("V44_Burbuja", r, (x, y, z), rng.choice(cols), root, rough=0.1, glow=0.5)
    ball("V44_BurbujaBrillo", r * 0.22, (x - r * 0.35, y - r * 0.3, z + r * 0.4), (255, 255, 255), root, glow=1.0)


def v44_wisp(root, x, y, z, rng):
    ball("V44_Fuego", rng.uniform(0.9, 1.7), (x, y, z), (150, 255, 170), root, glow=4.0)


def v44_pumpkin(root, x, y, z, rng):
    g = sgroup(root, "V44_Calabaza", (x, y, z), rng.uniform(0.0, V44_TAU))
    s = rng.uniform(1.4, 2.4)
    ball("Cuerpo", 1.9 * s, (0, 0, 1.4 * s), (240, 130, 40), g, scale=(1.0, 1.0, 0.8), glow=0.8, rough=0.7)
    box("Cara", (0.4, 1.8 * s, 0.7 * s), (1.7 * s, 0, 1.5 * s), (255, 235, 140), g, glow=3.0, bevel=0.0)
    cyl("Tallo", 0.3 * s, 0.9 * s, (0, 0, 2.7 * s), (80, 110, 60), g, verts=6)
    return g


# ---------- Vestido de cada isla ----------
def v44_dress_arabasta(root, occ, rng, seed):
    pal = V44_PAL["Arabasta"]
    hills = []
    for k in range(cnt(5)):
        h = v44_hill(root, occ, rng, f"Duna{k}", ((72, 112), (54, 80)), rng.uniform(36, 46),
                     pal["dune"], "smooth", seed + k)
        if h:
            hills.append(h)
    for k in range(cnt(3)):
        h = v44_hill(root, occ, rng, f"Mesa{k}", ((50, 76), (38, 54)), rng.uniform(50, 60),
                     pal["mesa"], "terrace", seed + 20 + k, steps=3, aspect=(0.7, 1.0))
        if h:
            hills.append(h)
            v44_scatter_hill(occ, rng, h, 5, lambda x, y, z: ico(
                "V44_Roca", rng.uniform(3.0, 6.0), (x, y, z + 1.0), (176, 126, 84), root,
                scale=(1.3, 1.0, 0.7), sub=1, rough=0.95), r=6.0, t_lo=0.4)
    spots = {
        "cactus": v44_scatter_free(occ, rng, cnt(26), lambda x, y, z: v44_lift(cactus2(900 + int(x) % 97, x, y, rng), z), r=4.0),
    }
    # Oasis con palmeras y camellos.
    oasis = occ.pick(rng, 44.0, ring=(0.25, 0.8), allow_hill=False)
    if oasis:
        occ.take(oasis[0], oasis[1], 44.0, allow_hill=False)
        ox, oy = oasis
        blob("V44_OasisArena", 38.0, 0.3, (ox, oy, 0.27), (236, 214, 156), root, noise=0.06, seed=seed + 9, rough=0.95)
        blob("V44_OasisAgua", 27.0, 0.3, (ox, oy, 0.36), (64, 178, 214), root, noise=0.07, seed=seed + 10, rough=0.12, glow=0.18)
        for k in range(10):
            a = k * V44_TAU / 10.0 + rng.uniform(-0.15, 0.15)
            palm2(root, ox + math.cos(a) * rng.uniform(29, 37), oy + math.sin(a) * rng.uniform(29, 37), rng)
        for k in range(2):
            camel2(root, ox + 26.0 + k * 6.0, oy - 30.0 + k * 4.0, rng.uniform(0.0, V44_TAU))
        spots["oasis"] = 1
    # Ruinas: piramide y obeliscos.
    ruin = occ.pick(rng, 40.0, ring=(0.3, 0.8), allow_hill=False)
    if ruin:
        occ.take(ruin[0], ruin[1], 40.0, allow_hill=False)
        pyramid(root, ruin[0], ruin[1], 32.0, yaw=rng.uniform(0.0, 1.5))
        for k in range(6):
            a = k * V44_TAU / 6.0
            v44_obelisk(root, ruin[0] + math.cos(a) * 42.0, ruin[1] + math.sin(a) * 42.0, 0.1, rng)
        spots["ruinas"] = 1
    dev = occ.pick(rng, 22.0, ring=(0.3, 0.85), allow_hill=False)
    if dev:
        occ.take(dev[0], dev[1], 22.0, allow_hill=False)
        v44_dust_devil(root, dev[0], dev[1], 0.2, rng)
        spots["remolino"] = 1
    caravan = occ.pick(rng, 30.0, ring=(0.3, 0.85), allow_hill=False)
    if caravan:
        occ.take(caravan[0], caravan[1], 30.0, allow_hill=False)
        yaw = rng.uniform(0.0, V44_TAU)
        for k in range(5):
            camel2(root, caravan[0] + math.cos(yaw) * k * 9.0, caravan[1] + math.sin(yaw) * k * 9.0, yaw)
    spots["risco"] = v44_rim(root, occ, rng, cnt(46), ((196, 144, 92), (152, 106, 70)), 26, 64)
    spots["colinas"] = len(hills)
    return spots


def v44_dress_enies(root, occ, rng, seed):
    pal = V44_PAL["Enies_Lobby"]["terrace"]
    hills = []
    for k in range(cnt(5)):
        h = v44_hill(root, occ, rng, f"Terraza{k}", ((58, 90), (44, 62)), rng.uniform(46, 58),
                     pal, "terrace", seed + k, steps=4)
        if h:
            hills.append(h)
            warm = ((255, 176, 92), (255, 140, 96), (240, 196, 96))
            v44_scatter_hill(occ, rng, h, 6, lambda x, y, z: v44_tree(
                "pine", 700 + int(x) % 60, x, y, z, rng, rng.uniform(2.6, 3.6)), r=7.0, t_hi=0.8)
            v44_scatter_hill(occ, rng, h, 4, lambda x, y, z: v44_tree(
                "round", 760 + int(x) % 60, x, y, z, rng, rng.uniform(2.4, 3.2), col=rng.choice(warm)),
                r=7.0, t_hi=0.6)
    out = {"colinas": len(hills)}
    out["cascadas"] = v44_waterfalls(root, occ, rng, 3, "CascadaJusticia")
    # Faros y baterias de canones en la costa.
    lights = 0
    for _ in range(40):
        if lights >= 2:
            break
        a = rng.uniform(0.0, V44_TAU)
        if abs(v12_wrap_angle(a - math.pi)) < 0.3:
            continue
        rr = occ.coast(a) - 26.0
        x, y = math.cos(a) * rr, math.sin(a) * rr
        if occ.take(x, y, 14.0, allow_hill=False):
            lighthouse(root, x, y, (200, 62, 62))
            lights += 1
    out["faros"] = lights
    batteries = 0
    for _ in range(60):
        if batteries >= 3:
            break
        a = rng.uniform(0.0, V44_TAU)
        rr = occ.coast(a) - 18.0
        x, y = math.cos(a) * rr, math.sin(a) * rr
        if not occ.take(x, y, 18.0, allow_hill=False):
            continue
        for k in (-1, 0, 1):
            tx, ty = -math.sin(a) * k * 8.0, math.cos(a) * k * 8.0
            cannon2(root, x + tx, y + ty, a)
        batteries += 1
    out["baterias"] = batteries
    red_gold = ((200, 56, 60), (236, 190, 84), (240, 240, 244))
    out["estandartes"] = v44_scatter_free(occ, rng, cnt(14), lambda x, y, z: banner(
        root, x, y, rng.choice(red_gold), h=24.0, w=5.0, yaw=rng.uniform(0.0, V44_TAU)), r=5.0, ring=(0.3, 0.9), allow_hill=False)
    out["risco"] = v44_rim(root, occ, rng, cnt(40), ((150, 140, 126), (112, 104, 96)), 22, 52)
    return out


def v44_dress_marine(root, occ, rng, seed):
    pal = V44_PAL["Marine_Ford"]["terrace"]
    hills = []
    for k in range(cnt(5)):
        h = v44_hill(root, occ, rng, f"Pena{k}", ((56, 88), (42, 60)), rng.uniform(48, 60),
                     pal, "terrace", seed + k, steps=4)
        if h:
            hills.append(h)
            v44_scatter_hill(occ, rng, h, 8, lambda x, y, z: v44_tree(
                "pine", 820 + int(x) % 60, x, y, z, rng, rng.uniform(2.8, 3.8)), r=7.0, t_hi=0.75)
            top = (h["cx"], h["cy"])
            if occ.take(top[0], top[1], 12.0):
                g = banner(root, top[0], top[1], (40, 56, 96), h=30.0, w=6.0, yaw=rng.uniform(0, V44_TAU),
                           trim=(240, 244, 250))
                v44_lift(g, h["fn"](top[0], top[1]))
    out = {"colinas": len(hills)}
    towers = 0
    for _ in range(60):
        if towers >= 3:
            break
        a = rng.uniform(0.0, V44_TAU)
        rr = occ.coast(a) - 28.0
        x, y = math.cos(a) * rr, math.sin(a) * rr
        if occ.take(x, y, 14.0, allow_hill=False):
            lighthouse(root, x, y, NAVY)
            towers += 1
    out["atalayas"] = towers
    batteries = 0
    for _ in range(80):
        if batteries >= 4:
            break
        a = rng.uniform(0.0, V44_TAU)
        rr = occ.coast(a) - 18.0
        x, y = math.cos(a) * rr, math.sin(a) * rr
        if not occ.take(x, y, 18.0, allow_hill=False):
            continue
        for k in (-1, 0, 1):
            cannon2(root, x - math.sin(a) * k * 8.0, y + math.cos(a) * k * 8.0, a)
        batteries += 1
    out["baterias"] = batteries
    out["estandartes"] = v44_scatter_free(occ, rng, cnt(16), lambda x, y, z: banner(
        root, x, y, rng.choice(((40, 56, 96), (240, 244, 250), (60, 90, 150))), h=26.0, w=5.0,
        yaw=rng.uniform(0.0, V44_TAU)), r=5.0, ring=(0.3, 0.9), allow_hill=False)
    out["estatuas"] = v44_scatter_free(occ, rng, 2, lambda x, y, z: justice_statue(root, x, y, 1.2),
                                       r=14.0, ring=(0.3, 0.8), allow_hill=False)
    out["risco"] = v44_rim(root, occ, rng, cnt(40), ((98, 112, 134), (62, 76, 100)), 24, 58)
    return out


def v44_dress_triller(root, occ, rng, seed):
    pal = V44_PAL["Triller_Park"]["grave"]
    hills = []
    for k in range(cnt(3)):
        h = v44_hill(root, occ, rng, f"Cerro{k}", ((50, 80), (36, 52)), rng.uniform(38, 50),
                     pal, "smooth", seed + k)
        if h:
            hills.append(h)
            v44_scatter_hill(occ, rng, h, 6, lambda x, y, z: v44_tree(
                "dead", 600 + int(x) % 70, x, y, z, rng, rng.uniform(2.8, 4.4)), r=6.0, t_hi=0.8)
    out = {"colinas": len(hills)}
    out["muertos"] = v44_scatter_free(occ, rng, cnt(40), lambda x, y, z: v44_tree(
        "dead", 650 + int(x) % 70, x, y, z, rng, rng.uniform(2.6, 4.6),
        col=rng.choice(((60, 48, 56), (74, 60, 70), (46, 38, 48)))), r=6.0)
    out["lapidas"] = v44_scatter_free(occ, rng, cnt(36), lambda x, y, z: v44_tombstone(root, x, y, z, rng), r=4.0)
    out["niebla"] = v44_scatter_free(occ, rng, cnt(30), lambda x, y, z: v44_fog(root, x, y, z + 1.5, rng), r=16.0)
    out["fuegos"] = v44_scatter_free(occ, rng, cnt(44), lambda x, y, z: v44_wisp(root, x, y, z + rng.uniform(5.0, 26.0), rng), r=2.5)
    out["calabazas"] = v44_scatter_free(occ, rng, cnt(10), lambda x, y, z: v44_pumpkin(root, x, y, z, rng), r=4.0)
    out["cristales"] = v44_scatter_free(occ, rng, cnt(8), lambda x, y, z: crystals("V44_Cristal", (x, y, z), rng, 5), r=5.0)
    out["risco"] = v44_rim(root, occ, rng, cnt(34), ((70, 62, 92), (40, 34, 56)), 20, 52)
    return out


V44_DRESS = {
    "Arabasta": ("alabasta", v44_dress_arabasta),
    "Enies_Lobby": ("brava_v25", v44_dress_enies),
    "Triller_Park": ("bosque_v25", v44_dress_triller),
    "Marine_Ford": ("marineford", v44_dress_marine),
}


def v44_wrap(label, builder):
    profile, dress = V44_DRESS[label]

    def wrapped(seed):
        _v44_jitter[0] = random.Random(seed + 4400)
        try:
            root = builder(seed)
            coll = _target[0]
            before = tri_count(coll.all_objects)
            occ = V44Occ(profile)
            marked = v44_scan(coll, occ)
            v44_reserve(occ)
            rng = random.Random(seed + 4444)
            try:
                result = dress(root, occ, rng, seed)
            except Exception as error:
                import traceback
                traceback.print_exc()
                print(f"[v44] {label}: fallo en el vestido, la isla queda como v43: {error}")
                result = {}
            try:
                result["olas"] = v44_foam(root, occ, rng)
            except Exception as error:
                print(f"[v44] {label}: fallo en la espuma: {error}")
            after = tri_count(coll.all_objects)
            print(f"[v44] {label}: {marked} objetos escaneados, +{after - before} triangulos, {result}")
        finally:
            _v44_jitter[0] = None
        return root
    return wrapped


# ======================================================================
# HUB ISLA v37 (renombrado de misiones) - toldilla, cabina y rueda de popa alineadas
# ======================================================================


# ==========================================================================
# HUB ISLA V45 - reconstruccion de cuatro destinos desde cero
#
# Enies Lobby y Triller Park conservan sus builders de v44.
# Se mantienen radio, entrada -X, orden de misiones, zonas y slots de juego.
# ==========================================================================

V45_SAND = (224, 184, 116)
V45_SAND_PALE = (245, 220, 166)
V45_SAND_DARK = (139, 91, 57)
V45_AZURE = (50, 132, 196)
V45_AZURE_LIGHT = (122, 202, 232)
V45_BRASS = (207, 165, 82)
V45_IVORY = (246, 235, 207)
V45_CLOUD = (234, 245, 249)
V45_CLOUD_SHADE = (173, 202, 218)
V45_SKY_BLUE = (94, 171, 216)
V45_SKY_GOLD = (246, 205, 112)
V45_REEF = (63, 165, 153)
V45_REEF_LIGHT = (140, 222, 194)
V45_CORAL = (242, 137, 147)
V45_LILAC = (185, 143, 205)
V45_MARINE = (45, 70, 111)
V45_MARINE_DARK = (29, 43, 69)
V45_MARINE_LIGHT = (223, 232, 241)
V45_RED = (177, 52, 62)
V45_GOLD = (224, 184, 91)


def v45_house(root, name, x, y, yaw, w, d, h, wall, roof, trim, floors=1, dome=None):
    """Casa de ciudad con zocalo, frisos, ventanas profundas y tejado con silueta."""
    g = sgroup(root, name, (x, y, 0.15), yaw)
    base_h = 1.8
    box(f"{name}_Zocalo", (w + 3.0, d + 3.0, base_h),
        (0, 0, base_h * 0.5), trim, g, bevel=0.0, rough=0.88)
    floor_h = h / max(1, floors)
    for floor in range(floors):
        z = base_h + floor * floor_h
        box(f"{name}_Muro{floor}", (w, d, floor_h),
            (0, 0, z + floor_h * 0.5), wall, g, bevel=0.0, rough=0.82)
        box(f"{name}_Friso{floor}", (w + 1.5, d + 1.5, 1.1),
            (0, 0, z + 1.0), trim, g, bevel=0.0)
        for col in range(max(1, int(w // 12))):
            wx = -w * 0.32 + col * (w * 0.64 / max(1, int(w // 12) - 1))
            box(f"{name}_VentanaMarco", (3.4, 0.75, 4.2),
                (wx, -d * 0.5 - 0.35, z + floor_h * 0.56), trim, g, bevel=0.0)
            box(f"{name}_Ventana", (2.4, 0.35, 3.1),
                (wx, -d * 0.5 - 0.78, z + floor_h * 0.56), V45_AZURE_LIGHT, g,
                bevel=0.0, glow=0.25, rough=0.35)
        for side in (-1, 1):
            box(f"{name}_Contrafuerte", (1.3, 1.4, floor_h + 0.5),
                (side * (w * 0.5 - 1.0), -d * 0.5 + 2.0, z + floor_h * 0.5),
                trim, g, bevel=0.0)
    box(f"{name}_Puerta", (4.8, 0.75, min(8.0, h * 0.62)),
        (0, -d * 0.5 - 0.65, base_h + min(8.0, h * 0.62) * 0.5),
        V45_SAND_DARK, g, bevel=0.0)
    box(f"{name}_Dintel", (7.0, 1.2, 1.5),
        (0, -d * 0.5 - 0.7, base_h + min(8.0, h * 0.62) + 0.5),
        trim, g, bevel=0.0)
    if dome is not None:
        top_z = base_h + h
        box(f"{name}_TamborCupula", (w * 0.48, d * 0.48, 3.0),
            (0, 0, top_z + 1.2), trim, g, bevel=0.0)
        ball(f"{name}_Cupula", min(w, d) * 0.28,
             (0, 0, top_z + 4.0), dome, g, scale=(1.0, 1.0, 0.82), rough=0.38)
        cone(f"{name}_Aguja", 0.8, 0.0, 4.5,
             (0, 0, top_z + 8.0), trim, g, verts=8, glow=0.25)
    else:
        cone(f"{name}_Tejado", max(w, d) * 0.57, 0.0, max(4.0, h * 0.32),
             (0, 0, base_h + h + max(2.0, h * 0.16)), roof, g,
             rot=(0.0, 0.0, math.pi / 4.0), verts=4, rough=0.68)
    return g


def v45_buttress_gate(root, name, x, y, yaw, width, height, stone, trim, crest):
    """Puerta abierta de gran lectura: machones, arco estratificado y emblema."""
    g = sgroup(root, name, (x, y, 0.15), yaw)
    for side in (-1, 1):
        xx = side * width * 0.5
        box(f"{name}_Plinto{side}", (13, 16, 3), (0, xx, 1.5), trim, g, bevel=0.0)
        box(f"{name}_Machon{side}", (10, 11, height - 5),
            (0, xx, (height - 5) * 0.5 + 3), stone, g, bevel=0.0)
        box(f"{name}_Cornisa{side}", (13, 14, 2.3),
            (0, xx, height - 1.5), trim, g, bevel=0.0)
        cone(f"{name}_Remate{side}", 7.0, 0.0, 9.0,
             (0, xx, height + 4.0), crest, g, verts=8)
    box(f"{name}_Dintel", (9, width + 15, 6),
        (0, 0, height - 1.0), stone, g, bevel=0.0)
    box(f"{name}_Friso", (11, width + 18, 2),
        (0, 0, height + 2.0), trim, g, bevel=0.0)
    torus(f"{name}_Sello", 5.2, 1.0, (0, 0, height + 5.5),
          crest, g, rot=(math.pi / 2.0, 0, 0), ns=24, nm=6)
    return g


def v45_court_lighting(root, name, x, y, rx, ry, count, stone, glow, z=0.3):
    """Faroles de plaza distribuidos en elipse, con bases, columnas y globos."""
    for k in range(count):
        a = 2.0 * math.pi * k / count
        px, py = x + math.cos(a) * rx, y + math.sin(a) * ry
        cyl(f"{name}_Base{k}", 2.0, 1.0, (px, py, z + 0.5), stone, root, verts=10)
        cyl(f"{name}_Fuste{k}", 0.65, 8.0, (px, py, z + 5.0), stone, root, verts=8)
        torus(f"{name}_Aro{k}", 1.2, 0.25, (px, py, z + 8.4), glow, root, ns=12, nm=4)
        ball(f"{name}_Luz{k}", 1.35, (px, py, z + 9.2), glow, root, glow=2.0)


def v45_arabasta_palace(root, x, y):
    """Palacio de Alubarna: gran zocalo escalonado, cinco cupulas y fachada ceremonial."""
    box("V45_Alubarna_Podio0", (158, 132, 7), (x, y, 3.5), V45_SAND_DARK, root, bevel=0.0)
    box("V45_Alubarna_Podio1", (142, 116, 5), (x, y, 9.5), V45_IVORY, root, bevel=0.0)
    box("V45_Alubarna_Patio", (126, 100, 1.5), (x, y, 12.7), V45_SAND_PALE, root, bevel=0.0)
    # Cuerpo principal y alas, deliberadamente escalonados.
    box("V45_Alubarna_AlaOeste", (34, 88, 30), (x - 49, y, 29), V45_IVORY, root, bevel=0.0)
    box("V45_Alubarna_AlaEste", (34, 88, 30), (x + 49, y, 29), V45_IVORY, root, bevel=0.0)
    box("V45_Alubarna_Cuerpo", (76, 80, 46), (x, y + 2, 37), V45_IVORY, root, bevel=0.0)
    box("V45_Alubarna_Fachada", (80, 5, 48), (x, y - 40, 37), V45_SAND_PALE, root, bevel=0.0)
    box("V45_Alubarna_Puerta", (15, 1.0, 22), (x, y - 43, 24), V45_SAND_DARK, root, bevel=0.0)
    # Columnata de entrada en tres niveles.
    for side in (-1, 1):
        for k in range(5):
            px = x + side * (19 + k * 7.0)
            cyl(f"V45_Alubarna_Columna{side}_{k}", 1.7, 29,
                (px, y - 46, 26), V45_BRASS, root, verts=12)
            cyl(f"V45_Alubarna_Capitel{side}_{k}", 2.5, 1.8,
                (px, y - 46, 41), V45_SAND_PALE, root, verts=12)
    # Gran cúpula y cuatro cúpulas de esquina con remates finos.
    cyl("V45_Alubarna_Tambor", 34, 8, (x, y + 4, 63), V45_BRASS, root, verts=40)
    ball("V45_Alubarna_CupulaCentral", 36, (x, y + 4, 83), V45_AZURE,
         root, scale=(1, 1, 0.78), rough=0.34)
    cone("V45_Alubarna_AgujaCentral", 2.0, 0.0, 17,
         (x, y + 4, 112), V45_BRASS, root, verts=10, glow=0.5)
    for sx, sy in ((-1,-1),(-1,1),(1,-1),(1,1)):
        tx, ty = x + sx * 55, y + sy * 33
        cyl("V45_Alubarna_Torre", 8.0, 30, (tx, ty, 29), V45_IVORY, root, verts=16)
        cyl("V45_Alubarna_TamborTorre", 9.0, 3.0, (tx, ty, 45), V45_BRASS, root, verts=16)
        ball("V45_Alubarna_CupulaTorre", 10.0, (tx, ty, 53), V45_AZURE,
             root, scale=(1, 1, 0.86), rough=0.35)
        cone("V45_Alubarna_PuntaTorre", 0.9, 0.0, 10, (tx, ty, 64), V45_BRASS, root, verts=8)
    # Escalinata frontal que llega a la puerta sin atravesar el patio.
    for k in range(13):
        w = 31 + k * 4.0
        box(f"V45_Alubarna_Escalon{k}", (w, 5.5, 1.2),
            (x, y - 49 - k * 4.6, 12.0 + k * 0.55), V45_SAND_PALE, root, bevel=0.0)
    v45_court_lighting(root, "V45_Alubarna_Luz", x, y - 30, 66, 48, 12, V45_BRASS, V45_AZURE_LIGHT, z=13.0)


def v45_alabasta_island(seed):
    """Arabasta V45: Alubarna amurallada, oasis de caravanas, ruinas y gran palacio."""
    rng = random.Random(seed + 4501)
    root = group("Isla_Arabasta", (0, 0, 0))
    v46_landmass(root, "V46_Arabasta_Terreno", "alabasta",
                 (235, 202, 139), (213, 164, 104), (154, 105, 70), (99, 65, 46), seed)

    # La ruta real atraviesa un cañón de arenisca y desemboca en la ciudad.
    v15_route(root, "V45_Arabasta_RutaReal",
              [(-407, 0), (-365, -12), (-322, 6), (-276, 27), (-224, 36),
               (-173, 31), (-124, 26), (-74, 30), (-26, 40), (26, 43)], 22,
              (145, 96, 59), V45_SAND_PALE, markers=V45_BRASS)
    v45_buttress_gate(root, "V45_Arabasta_PuertaCanyon", -286, 21, math.pi / 2,
                      46, 34, V45_SAND, V45_BRASS, V45_AZURE)
    v9_wall_path(root, "V45_Arabasta_CanyonNorte",
                 [(-394, 45),(-360, 105),(-307, 151),(-250, 168),(-205, 134)],
                 height=31, thickness=18, rgb=(179,127,81), trim=V45_SAND_PALE, crenels=False)
    v9_wall_path(root, "V45_Arabasta_CanyonSur",
                 [(-393,-48),(-361,-106),(-311,-151),(-254,-167),(-207,-137)],
                 height=29, thickness=17, rgb=(163,111,72), trim=V45_SAND, crenels=False)
    # Ciudad de Alubarna, con una muralla poligonal y cuatro puertas de barrio.
    city = [(17,-105),(75,-151),(237,-133),(294,-77),(296,103),(246,151),
            (81,157),(21,111),(17,-105)]
    v9_wall_path(root, "V45_Alubarna_Muralla", city, height=28, thickness=8,
                 rgb=V45_SAND_DARK, trim=V45_BRASS, crenels=True, crenel_step=9)
    for i,(x,y,yaw) in enumerate(((18,5,0),(154,-148,math.pi/2),(294,8,math.pi),(160,154,-math.pi/2))):
        v45_buttress_gate(root, f"V45_Alubarna_PuertaBarrio{i}", x,y,yaw,
                          34,27,V45_IVORY,V45_BRASS,V45_AZURE)

    # La plaza central une los barrios; el palacio domina la lectura a distancia.
    v13_flagstone_court(root, "V45_Alubarna_PlazaReal", 154, 25, 144, 116,
                        V45_IVORY, V45_BRASS, z=0.25, rows=10)
    torus("V45_Alubarna_CompasPlaza", 24, 1.3, (154,25,2.1), V45_AZURE,
          root, ns=64, nm=7, glow=0.25)
    star("V45_Alubarna_EstrellaPlaza", 15, 1.2, (154,25,2.9), V45_BRASS, root, rough=0.4)
    v45_arabasta_palace(root, 177, 44)
    v9_clocktower(root, 60, -74, scale=1.25, wall=V45_IVORY, roof=V45_AZURE, trim=V45_BRASS)

    # Barrios construidos en manzanas: mercado, artesanos, viviendas y administración.
    blocks = [
        ("MercadoNorte", 72, 105, 3, V45_SAND_PALE, V45_AZURE),
        ("MercadoSur", 75, -93, 2, V45_IVORY, V45_RED),
        ("Artesanos", 244, -86, 2, V45_SAND_PALE, V45_RED),
        ("ViviendasEste", 250, 91, 2, V45_IVORY, V45_AZURE),
        ("Administracion", 34, 84, 2, V45_IVORY, V45_BRASS),
    ]
    for block, cx, cy, floors, wall, roof in blocks:
        for row in range(2):
            for col in range(3):
                x = cx + (col - 1) * 24
                y = cy + (row - 0.5) * 25
                if math.hypot(x - 177, y - 44) < 88:
                    continue
                v45_house(root, f"V45_Alubarna_{block}_{row}_{col}", x, y,
                          rng.uniform(-0.08,0.08), rng.uniform(15,19), rng.uniform(12,16),
                          rng.uniform(13,18) * floors, wall, roof, V45_BRASS, floors=floors,
                          dome=V45_AZURE if (row+col)%3==0 else None)
    # Toldos del zoco y galerías laterales, sin invadir el eje central.
    for i in range(9):
        x = 43 + (i % 3) * 21
        y = 116 + (i // 3) * 10
        tent(root, x, y, 0.1 * (i % 2), V45_RED if i%2 else V45_AZURE, s=1.15)
    for side in (-1,1):
        v13_open_building(root, f"V45_Alubarna_Galeria{side}", 111, side*105,
                          70, 30, 18, V45_SAND, V45_BRASS, V45_SAND_DARK,
                          front="south", columns=4)

    # Oasis de caravanas al norte-oeste, separado del tejido urbano.
    ground(root, "V45_Arabasta_OasisArena", -103, 226, 73, V45_SAND_PALE, seed+8,
           sx=1.15, sy=0.82, noise=0.025, rough=0.95)
    ground(root, "V45_Arabasta_OasisAgua", -103, 226, 47, (54,158,198), seed+9,
           sx=1.08, sy=0.76, noise=0.018, rough=0.12, glow=0.18)
    torus("V45_Arabasta_OasisOrilla", 44, 2.0, (-103,226,0.9), V45_AZURE_LIGHT,
          root, ns=72, nm=6, rough=0.2)
    for i in range(12):
        a = 2*math.pi*i/12
        palm2(root, -103+math.cos(a)*57, 226+math.sin(a)*58, rng)
    for i in range(4):
        camel2(root, -167+i*13, 173+(i%2)*14, 0.2)
    v15_route(root, "V45_Arabasta_RutaOasis", [(-250,82),(-214,125),(-172,165),(-128,194)], 12,
              V45_SAND_DARK,V45_SAND_PALE,markers=V45_BRASS)

    # Templo enterrado y pirámide de las ruinas orientales.
    pyramid(root, 305, 214, 39, yaw=0.25)
    v9_wall_path(root, "V45_Arabasta_RuinasMuro",
                 [(232,166),(252,146),(310,148),(333,183),(330,232),(286,248),(236,228),(232,166)],
                 height=12, thickness=5, rgb=V45_SAND_DARK, trim=V45_BRASS, crenels=False)
    for i,(x,y) in enumerate(((258,178),(350,178),(350,250),(258,250))):
        v11_dome_tower(root,f"V45_Arabasta_Obelisco{i}",x,y,radius=4.2,height=18,
                       wall=V45_SAND_PALE,dome=V45_AZURE,trim=V45_BRASS)
    secret_hut("Arabasta_TumbaSolar", -236,-210,V45_AZURE,V45_SAND_DARK)
    v13_boss_arena(root, "V45_Arabasta_ArenaDunas", 286,-170,31,0.6,
                   V45_SAND_DARK,V45_BRASS,V45_AZURE,seed+20,stands=True)
    v15_route(root, "V45_Arabasta_RutaRuinas",
              [(206,88),(245,111),(277,151),(305,183)], 12,
              V45_SAND_DARK,V45_SAND_PALE,markers=V45_BRASS)
    v10_spawn_zone(root,"V45_Arabasta_Oasis", -103,226,V45_AZURE,z=1.1,n=4,r=18,rng=rng)
    empty_at(root,"Entrada_Alubarna",18,5,1.0)
    empty_at(root,"Jefe_Arabasta_Ruinas",286,-170,3.0)
    return root


def v45_sky_bridge(root, name, a, b, width, deck, trim, rise=9.0):
    """Pasarela elevada con tablones, barandillas que siguen el arco y pilares de apoyo."""
    dx,dy=b[0]-a[0],b[1]-a[1]
    length=math.hypot(dx,dy)
    yaw=math.atan2(dy,dx)
    g=sgroup(root,name,((a[0]+b[0])*0.5,(a[1]+b[1])*0.5,0.0),yaw)
    segs=max(8,int(length/12))
    seg_len=length/segs

    def deck_z(t):
        return 3.0+rise*math.sin(math.pi*t)

    for k in range(segs):
        t0=k/segs
        t1=(k+1)/segs
        tm=(t0+t1)*0.5
        z0,z1=deck_z(t0),deck_z(t1)
        z=deck_z(tm)
        angle=math.atan2(z1-z0,seg_len)
        xm=-length/2+(k+0.5)*seg_len
        box(f"{name}_Tablon{k}",(seg_len+1.2,width,2.0),(xm,0,z),deck,g,
            rot=(0,-angle,0),bevel=0.0)
        for side in (-1,1):
            box(f"{name}_Baranda{side}_{k}",(seg_len+0.8,0.9,0.8),
                (xm,side*(width*0.5),z+2.9),trim,g,
                rot=(0,-angle,0),bevel=0.0)

    for side in (-1,1):
        for k in range(segs+1):
            t=k/segs
            x=-length/2+t*length
            z=deck_z(t)
            cyl(f"{name}_Poste{side}_{k}",0.48,3.4,
                (x,side*width*0.5,z+1.7),trim,g,verts=8)
    for t in (0.25,0.5,0.75):
        z=deck_z(t)
        x=-length/2+t*length
        cyl(f"{name}_Pilar{t}",1.6,z,(x,0,z*0.5),V45_CLOUD_SHADE,g,verts=10)
    return g


def v45_bubble_lift(root, name, x, y, height, accent, seed=0):
    """Ascensor de burbuja con anillos concéntricos, jaula abierta y plataforma."""
    rng=random.Random(seed)
    cyl(f"{name}_Base",10,3,(x,y,1.5),V45_REEF,root,verts=24)
    torus(f"{name}_BaseAro",9,0.8,(x,y,3.3),accent,root,ns=32,nm=6)
    for k in range(8):
        a=2*math.pi*k/8
        px,py=x+math.cos(a)*7.0,y+math.sin(a)*7.0
        cyl(f"{name}_Guia{k}",0.55,height,(px,py,height*0.5),V45_REEF,root,verts=8)
    for z in (height*0.28,height*0.56,height*0.84):
        torus(f"{name}_AroGuia{z:.0f}",7.4,0.45,(x,y,z),accent,root,ns=28,nm=5)
    ball(f"{name}_Burbuja",5.2,(x,y,height*0.58),V45_CLOUD,root,
         scale=(1,1,1.25),rough=0.1,glow=0.2)
    cyl(f"{name}_Plataforma",8.0,1.4,(x,y,height*0.58-4.5),V45_REEF_LIGHT,root,verts=24)
    for k in range(4):
        a=2*math.pi*k/4
        ball(f"{name}_Luz{k}",1.25,(x+math.cos(a)*8.5,y+math.sin(a)*8.5,height*0.58),
             accent,root,glow=1.0)


def v45_marine_hq(root, x, y):
    """Cuartel general en cinco terrazas, con murallas, bastiones y emblema de justicia."""
    # El conjunto arranca sobre la coronacion de la meseta V45.
    root = sgroup(root, "V45_MarineHQ_Elevado", (0, 0, 56.0))
    # Escalon de base, plaza elevada y edificio principal.
    for level,(w,d,z,h,col) in enumerate(((186,166,4,7,V45_MARINE_DARK),
                                           (168,148,11,7,V45_MARINE),
                                           (148,128,18,7,V45_MARINE_LIGHT))):
        box(f"V45_MarineHQ_Plataforma{level}",(w,d,h),(x,y,z),col,root,bevel=0.0)
        box(f"V45_MarineHQ_Moldura{level}",(w+2,d+2,1.2),(x,y,z+h*0.5),V45_GOLD,root,bevel=0.0)
    # Patio interior abierto.
    box("V45_MarineHQ_Patio",(118,96,2),(x,y,23),V45_MARINE_LIGHT,root,bevel=0.0)
    # Torre central de mando, con tres cuerpos y ventanas verticales.
    for level,(w,d,h,z) in enumerate(((86,68,34,24),(68,56,30,58),(51,43,27,88))):
        box(f"V45_MarineHQ_Cuerpo{level}",(w,d,h),(x,y,z+h*0.5),V45_MARINE,root,bevel=0.0)
        box(f"V45_MarineHQ_Faja{level}",(w+3,d+3,2),(x,y,z+2),V45_GOLD,root,bevel=0.0)
        for side in (-1,1):
            for k in range(4):
                wy=y-d*0.5-0.8
                wx=x+side*(w*0.32)
                box(f"V45_MarineHQ_Ventana{level}_{side}_{k}",(5,1.0,7),
                    (wx,wy,z+8+k*5),V45_AZURE,root,bevel=0.0,glow=0.18)
    # Coronacion de la torre y gran estrella naval.
    cyl("V45_MarineHQ_CupulaBase",31,5,(x,y,117),V45_GOLD,root,verts=32)
    ball("V45_MarineHQ_Cupula",32,(x,y,137),V45_MARINE_DARK,root,
         scale=(1,1,0.68),rough=0.4)
    cone("V45_MarineHQ_Aguja",3,0,27,(x,y,160),V45_GOLD,root,verts=8,glow=0.4)
    box("V45_MarineHQ_EmblemaPanel",(3,72,35),(x-44,y,72),V45_MARINE_DARK,root,bevel=0.0)
    star("V45_MarineHQ_Emblema",19,1.1,(x-46,y,75),V45_MARINE_LIGHT,root,
         rot=(0,math.pi/2,0),rough=0.3)
    # Cuatro bastiones de esquina con miradores.
    for sx,sy in ((-1,-1),(-1,1),(1,-1),(1,1)):
        bx,by=x+sx*78,y+sy*66
        cyl("V45_MarineHQ_BastionBase",14,7,(bx,by,27),V45_MARINE_DARK,root,verts=24)
        cyl("V45_MarineHQ_Bastion",10,35,(bx,by,48),V45_MARINE_LIGHT,root,verts=20)
        torus("V45_MarineHQ_BastionAro",11,1.2,(bx,by,65),V45_GOLD,root,ns=24,nm=6)
        cone("V45_MarineHQ_BastionTecho",14,0,17,(bx,by,74),V45_MARINE,root,verts=8)
    # La escalera de acceso se coloca desde el terreno exterior, en el builder principal.


def v45_marineford_island(seed):
    """Marineford V45: bahia de media luna, tres defensas, Plaza Oris y cuartel monumental."""
    rng=random.Random(seed+4504)
    root=group("Isla_Marine_Ford",(0,0,0))
    v46_landmass(root,"V46_Marineford_Terreno","marineford",
                 (195,207,222),(151,168,190),(93,110,137),(42,55,78),seed)

    # Bahia de media luna abierta hacia la entrada occidental.
    ground(root,"V45_Marineford_Bahia", -260,0,164,(53,137,181),seed+1,
           sx=1.05,sy=1.14,noise=0.012,rough=0.1,glow=0.14)
    torus("V45_Marineford_BahiaOrilla",153,3.4,(-260,0,0.85),(115,204,226),
          root,ns=112,nm=8,rough=0.14).scale=(1.05,1.14,1.0)
    ground(root,"V45_Marineford_Boca", -374,0,86,(65,162,200),seed+2,
           sx=1.12,sy=0.9,noise=0.012,rough=0.1)
    # Espigon principal y muelles interiores.
    box("V45_Marineford_Espigon",(268,27,4),(-279,0,1.8),V45_MARINE,root,bevel=0.0)
    for i in range(18):
        xx=-408+i*14.5
        for side in (-1,1):
            cyl(f"V45_Marineford_EspigonPilote{i}_{side}",2.0,15,(xx,side*10,-4),
                V45_MARINE_DARK,root,verts=8)
    for i,(x,y,length) in enumerate(((-327,94,126),(-327,-94,126),(-245,0,96),(-366,0,72))):
        v15_dock(root,f"V45_Marineford_Muelle{i}",x,y,length,18,math.pi/2,
                 V45_MARINE,V45_GOLD,z=0.8,piles=9)
    ship2(root,-344,126,math.pi/2,s=2.65)
    ship2(root,-344,-128,math.pi/2,s=2.65)
    ship2(root,-248,58,math.pi/2,s=2.25)
    ship2(root,-248,-58,math.pi/2,s=2.25)

    # Tres arcos defensivos escalonados. La puerta central alinea todos los ejes.
    for i,(cx,radius,start,end,height) in enumerate(((-258,154,-1.34,1.34,43),
                                                       (-112,190,-1.20,1.20,33),
                                                       (70,179,-1.02,1.02,24))):
        pts=v9_arc_points(cx,0,radius,start,end,42)
        v9_wall_path(root,f"V45_Marineford_Muralla{i}",pts,height=height,
                     thickness=13 if i==0 else 9,rgb=V45_MARINE_DARK if i==0 else V45_MARINE,
                     trim=V45_GOLD if i==0 else V45_MARINE_LIGHT,crenels=True,crenel_step=8)
        for j in range(7):
            a=start+(end-start)*(j+0.5)/7
            tx,ty=cx+math.cos(a)*(radius+3),math.sin(a)*(radius+3)
            v11_turret(root,f"V45_Marineford_TorreMuro{i}_{j}",tx,ty,
                       h=height+13,stone=V45_MARINE_DARK,trim=V45_GOLD)
    v45_buttress_gate(root,"V45_Marineford_PuertaExterior",-380,0,math.pi/2,
                      68,43,V45_MARINE,V45_GOLD,V45_MARINE_LIGHT)
    v45_buttress_gate(root,"V45_Marineford_PuertaBahia",-108,0,math.pi/2,
                      74,48,V45_MARINE_LIGHT,V45_GOLD,V45_MARINE)
    v45_buttress_gate(root,"V45_Marineford_PuertaOris",74,0,math.pi/2,
                      84,50,V45_MARINE_LIGHT,V45_GOLD,V45_RED)

    # Avenida naval: puerto -> muralla -> Plaza Oris -> cadalso -> cuartel.
    v15_route(root,"V45_Marineford_AvenidaJusticia",
              [(-407,0),(-366,0),(-325,0),(-275,0),(-218,0),(-160,0),
               (-100,0),(-38,0),(25,0),(92,0),(151,0),(215,0)],26,
              V45_MARINE_DARK,V45_MARINE_LIGHT,markers=V45_GOLD)
    # Plaza Oris: gran elipse con un motivo naval, no un simple rectangulo plano.
    box("V45_Marineford_OrisZocalo",(190,162,7),(84,0,3.5),V45_MARINE_DARK,root,bevel=0.0)
    box("V45_Marineford_OrisPiso",(178,150,2.4),(84,0,8.2),V45_MARINE_LIGHT,root,bevel=0.0)
    for x in range(0,171,24):
        box(f"V45_Marineford_OrisJuntaX{x}",(0.65,138,0.16),(x,0,9.5),V45_GOLD,root,bevel=0.0)
    for y in range(-60,61,24):
        box(f"V45_Marineford_OrisJuntaY{y}",(166,0.65,0.16),(84,y,9.5),V45_GOLD,root,bevel=0.0)
    torus("V45_Marineford_OrisEmblemaAro",41,2.2,(84,0,10.3),V45_MARINE,root,ns=72,nm=8)
    star("V45_Marineford_OrisEmblema",29,1.5,(84,0,11.0),V45_GOLD,root,rough=0.3)
    v45_court_lighting(root,"V45_Marineford_OrisFarol",84,0,83,66,16,V45_MARINE,V45_GOLD,z=9.5)

    # Cadalso central y grada de ceremonia al fondo de la plaza.
    box("V45_Marineford_CadalsoBase",(82,61,9),(152,0,15),V45_MARINE_DARK,root,bevel=0.0)
    box("V45_Marineford_CadalsoNivel2",(70,50,6),(152,0,22.5),V45_MARINE_LIGHT,root,bevel=0.0)
    for sx in (-1,1):
        for sy in (-1,1):
            cyl("V45_Marineford_CadalsoColumna",4.0,47,(152+sx*27,sy*17,48),
                V45_MARINE,root,verts=14)
            torus("V45_Marineford_CadalsoCapitel",5.3,0.9,(152+sx*27,sy*17,70),
                  V45_GOLD,root,ns=20,nm=5)
    box("V45_Marineford_CadalsoDintel",(72,49,7),(152,0,73),V45_MARINE_DARK,root,bevel=0.0)
    v14_bench_rows(root,"V45_Marineford_Gradas",152,-42,5,96,8,9,V45_MARINE,V45_GOLD)
    for k in range(12):
        x=106+k*8
        cyl(f"V45_Marineford_CadalsoEscalon{k}",1.0,1.0,(x,-34,5+k*0.5),V45_GOLD,root,verts=8)

    # Cuatro distritos militares alrededor de Oris.
    v13_open_building(root,"V45_Marineford_Administracion",250,160,103,76,34,
                      V45_MARINE_LIGHT,V45_MARINE,V45_MARINE_DARK,front="south",columns=6)
    v13_open_building(root,"V45_Marineford_Enfermeria",250,-160,99,74,31,
                      V45_MARINE_LIGHT,V45_RED,V45_MARINE_DARK,front="south",columns=5)
    v12_fortress_quarter(root,"V45_Marineford_Barracones",28,188,112,78,
                         V45_MARINE_LIGHT,V45_MARINE,V45_GOLD)
    v10_columned_court(root,"V45_Marineford_PatioFormacion",-98,188,102,72,
                        columns=10,stone=V45_MARINE_LIGHT,trim=V45_GOLD)
    for i in range(5):
        x=210+i*20
        box(f"V45_Marineford_Cama{i}",(13,23,2),(x,-164,5),V45_MARINE_LIGHT,root,bevel=0.0)
        box(f"V45_Marineford_Sabana{i}",(11,15,0.7),(x,-166,6.3),V45_SKY_BLUE,root,bevel=0.0)
    v15_route(root,"V45_Marineford_RutaNorte",[(23,140),(80,143),(155,144),(218,150),(250,160)],13,
              V45_MARINE,V45_MARINE_LIGHT,markers=V45_GOLD)
    v15_route(root,"V45_Marineford_RutaSur",[(23,-140),(84,-144),(157,-145),(220,-153),(250,-160)],13,
              V45_MARINE,V45_MARINE_LIGHT,markers=V45_RED)

    # El cuartel general ocupa una meseta posterior, elevada y fortificada.
    v11_raised_platform(root,"V45_Marineford_MesetaHQ",287,15,125,53,V45_MARINE_DARK,V45_MARINE_LIGHT)
    v45_marine_hq(root,287,15)
    hq_top=sgroup(root,"V45_Marineford_HQMurallaElevada",(287,15,56.0))
    hq_top.scale=(0.85,0.85,1.0)
    v9_wall_path(hq_top,"V45_Marineford_HQMuralla",
                 [(-87,-97),(87,-97),(101,-83),(101,81),(87,97),(-87,97),(-99,81),(-99,-83),(-87,-97)],
                 height=31,thickness=10,rgb=V45_MARINE_DARK,trim=V45_GOLD,crenels=True,crenel_step=9)
    v45_buttress_gate(hq_top,"V45_Marineford_HQGate",-93,0,math.pi/2,74,43,
                      V45_MARINE_LIGHT,V45_GOLD,V45_MARINE)
    # Tres tramos enlazados suben desde Oris hasta el umbral del cuartel.
    v13_stair_segment(root,"V45_Marineford_HQEscaleraA",151,-42,0,0,steps=10,run=5.0,rise=2.6,
                      width=29,stone=V45_MARINE_LIGHT,rail=V45_GOLD)
    v13_stair_segment(root,"V45_Marineford_HQEscaleraB",201,-42,26,math.pi/2,steps=10,run=5.0,rise=2.9,
                      width=28,stone=V45_MARINE_LIGHT,rail=V45_GOLD)
    v13_stair_segment(root,"V45_Marineford_HQEscaleraC",201,8,55,0,steps=5,run=3.0,rise=0.3,
                      width=27,stone=V45_MARINE_LIGHT,rail=V45_GOLD)
    v15_route(hq_top,"V45_Marineford_AscensoHQ",
              [(-93,0),(-65,0),(-40,0),(-9,0)],13,
              V45_MARINE_DARK,V45_MARINE_LIGHT,markers=V45_GOLD)

    # Torres de costa y baterias distribuidas en el arco defensivo.
    for i,(x,y) in enumerate(((-80,320),(70,337),(230,305),(-80,-320),(70,-337),(230,-305))):
        lighthouse(root,x,y,V45_MARINE)
        banner(root,x+16,y,V45_RED,h=25,w=6,trim=V45_GOLD,yaw=math.pi/2)
    for i,(x,y,yaw) in enumerate((
        (-180, 220, math.atan2(220, -180)),
        (-180, -220, math.atan2(-220, -180)),
        (22, 275, math.atan2(275, 22)),
        (22, -275, math.atan2(-275, 22)),
        (338, 222, math.atan2(222, 338)),
        (338, -222, math.atan2(-222, 338)),
    )):
        cannon2(root,x,y,yaw,s=1.8)
        cannon2(root,x+8,y+8,yaw,s=1.45)
    # Astillero septentrional y patio de flota.
    ground(root,"V45_Marineford_DarsenaNorte",-186,265,59,(48,133,174),seed+17,
           sx=1.25,sy=0.72,noise=0.014,rough=0.12)
    v15_dock(root,"V45_Marineford_AstilleroMuelle",-190,263,112,20,0.0,
             V45_MARINE,V45_GOLD,z=0.8,piles=9)
    v15_crane(root,"V45_Marineford_GrúaAstillero",-190,273,104,57,V45_MARINE_DARK,V45_GOLD,z=1.0)
    ship2(root,-190,263,math.pi/2,s=1.75)
    for tag,x,y,rgb,z in (("V45_Marineford_Bahia",-260,0,V45_SKY_BLUE,1.0),
                          ("V45_Marineford_Oris",84,0,V45_RED,11.5),
                          ("V45_Marineford_HQ",287,15,V45_MARINE,80.0),
                          ("V45_Marineford_Astillero",-190,263,V45_GOLD,1.2)):
        v10_spawn_zone(root,tag,x,y,rgb,z=z,n=4,r=18,rng=rng)
    v13_boss_arena(root,"V45_Marineford_ArenaOris",84,0,34,11.2,
                   V45_MARINE_LIGHT,V45_GOLD,V45_RED,seed+20,stands=False)
    secret_hut("Marineford_ArchivoSecreto", -72,-246,V45_GOLD,V45_MARINE_DARK)
    empty_at(root,"Entrada_Marineford_Bahia",-380,0,1.0)
    empty_at(root,"Entrada_Marineford_Oris", -108,0,1.0)
    empty_at(root,"Jefe_Marineford_Oris",84,0,14.0)
    empty_at(root,"Jefe_Marineford_HQ",287,15,80.0)
    return root


# --------------------------------------------------------------------------

# ==========================================================================
# HUB ISLA V46 - costas topograficas + integracion de los mapas completos
# Enies Lobby usa Astilleros Brava v49; Thriller Park usa Bosque Espectral v50.
# Los cuatro builders V45 conservan su arquitectura y reciben una costa mas organica.
# ==========================================================================

def v46_landmass(root, name, profile, top, terrace, cliff, deep, seed=0):
    """Isla con costa organica, terrazas de playa y varios escalones de acantilado."""
    rng = random.Random(seed + 4607)
    n = 128
    rings = 16

    def coast(a):
        base = v12_radius(profile, a)
        if profile == "alabasta":
            factor = (1.0 + 0.040 * math.sin(3.0*a + seed*0.13)
                      + 0.026 * math.sin(7.0*a - seed*0.07)
                      + 0.018 * math.cos(2.0*a + 0.4))
        elif profile == "marineford":
            factor = (1.0 + 0.026 * math.sin(5.0*a + seed*0.12)
                      + 0.018 * math.sin(9.0*a - 0.2))
        else:
            factor = 1.0 + 0.035 * math.sin(5.0*a + seed*0.1)
        return max(150.0, base * factor)

    def shoreline_z(rho, a):
        # El centro y las zonas de edificios siguen siendo transitables.
        t = max(0.0, min(1.0, (rho - 0.88) / 0.12))
        t = t*t*(3.0 - 2.0*t)
        swell = 0.55 + 0.45 * math.sin(4.0*a + seed*0.19)
        return 0.18 + t * (1.5 + 1.7*swell)

    verts = [(0.0, 0.0, 0.18)]
    radial = [0.0]
    for ri in range(1, rings + 1):
        rho = ri / rings
        for si in range(n):
            a = 2.0 * math.pi * si / n
            r = coast(a) * rho
            verts.append((math.cos(a)*r, math.sin(a)*r, shoreline_z(rho, a)))
            radial.append(rho)

    faces_by_band = ([], [], [])
    radial_faces = ([], [], [])
    for si in range(n):
        faces_by_band[0].append((0, 1+si, 1+(si+1)%n))
        radial_faces[0].append(0.0)
    for ri in range(1, rings):
        a0, b0 = 1 + (ri-1)*n, 1 + ri*n
        rho_mid = (ri + 0.5) / rings
        band = 0 if rho_mid < 0.78 else (1 if rho_mid < 0.93 else 2)
        for si in range(n):
            sj = (si+1)%n
            faces_by_band[band].append((a0+si, b0+si, b0+sj, a0+sj))
            radial_faces[band].append(rho_mid)

    band_mats = (top, terrace, top)
    for bi, faces in enumerate(faces_by_band):
        if not faces:
            continue
        used = sorted({idx for face in faces for idx in face})
        remap = {old:new for new,old in enumerate(used)}
        local_verts = [verts[idx] for idx in used]
        local_faces = [tuple(remap[idx] for idx in face) for face in faces]
        obj = solid(f"{name}_Superficie{bi}", _pydata(local_verts, local_faces),
                    (0,0,0), band_mats[bi], root, rough=0.94, smooth=True)
        obj["V46_LAND_SURFACE"] = True

    def shell(scale_a, z_a, scale_b, z_b, rgb, suffix):
        vv = []
        for scale, z in ((scale_a,z_a),(scale_b,z_b)):
            for si in range(n):
                a = 2.0*math.pi*si/n
                rr = coast(a)*scale
                vv.append((math.cos(a)*rr, math.sin(a)*rr, z))
        ff = []
        for si in range(n):
            sj = (si+1)%n
            ff.append((si,sj,n+sj,n+si))
        solid(f"{name}_{suffix}", _pydata(vv,ff), (0,0,0), rgb, root, rough=0.96)

    # Cuatro cornisas escalonadas hacen que la isla tenga espesor y silueta desde lejos.
    shell(1.000, 0.10, 1.025, -5.0, terrace, "TerrazaCosta")
    shell(1.025, -5.0, 1.066, -17.0, cliff, "AcantiladoAlto")
    shell(1.066, -17.0, 1.078, -31.0, cliff, "CornisaRocosa")
    shell(1.078, -31.0, 0.92, -52.0, deep, "AcantiladoBajo")
    shell(0.92, -52.0, 0.52, -88.0, deep, "RaizRocosa")

    for i in range(72):
        a = 2.0*math.pi*(i+rng.uniform(-0.25,0.25))/72
        rr = coast(a) + rng.uniform(8.0,20.0)
        size = rng.uniform(5.0,13.0)
        ico(f"{name}_RocaBorde{i:02d}", size,
            (math.cos(a)*rr, math.sin(a)*rr, rng.uniform(-27.0,-8.0)),
            cliff if i%2 else deep, root,
            rot=(0,0,rng.uniform(0,6.28)),
            scale=(rng.uniform(0.8,1.3),rng.uniform(0.75,1.2),rng.uniform(0.75,1.35)),
            rough=0.96)

    # Entradas y misiones siguen usando el mismo sistema local del hub.
    empty_at(root, "Entrada", -R_ISLE+12.0, 0.0, 0.6)


# Los mapas individuales se ejecutan en espacios aislados para que sus clases,
# paletas y constructores no interfieran con las funciones del hub principal.
V46_ENIES_SOURCE = "# -*- coding: utf-8 -*-\n\"\"\"\nisla_astilleros_brava_v48.py - Blender 5.x (1 unidad = 1 stud)\n\nUNA SOLA ISLA, autocontenida. Concepto nuevo (Water 7 / Enies Lobby):\nuna isla-DONUT: ciudad en anillo alrededor de una laguna interior, con una torre\ncentral sobre un islote (cascadas incluidas), tres puentes largos hacia ella y tres\nBAHIAS que cortan el anillo: una con barco terminado, otra con barco en construccion\n(costillas y andamios) y otra con flotilla. Silueta distinta a cualquier otra isla.\n\nUso: Run Script. Cambia CENTRO para moverla; el muelle principal (bahia A) mira al hub.\nMarcadores (Empties): BOSS_Arena, MOB_Zona*, SECRET_Compuerta, SPAWN_Barco, NPC_Misiones.\n\"\"\"\nimport math\nimport random\nfrom contextlib import contextmanager\n\nimport bpy\n\ntry:\n    import bmesh\nexcept ImportError:  # fuera de Blender\n    bmesh = None\n\n# --------------------------------------------------------------------------\n# CONFIGURACION\n# --------------------------------------------------------------------------\nRADIO = 70.0\nPI = math.pi\n\n\n# --------------------------------------------------------------------------\n# NUCLEO: constructor de mallas low-poly (flat shading, sin operadores bpy.ops)\n# --------------------------------------------------------------------------\ndef _lin(c):\n    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4\n\n\ndef _hex(h):\n    h = h.lstrip(\"#\")\n    return tuple(_lin(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4))\n\n\ndef ang_diff(a, b):\n    return abs((a - b + PI) % (2 * PI) - PI)\n\n\nclass Constructor:\n    def __init__(self, nombre, centro, yaw, paleta, seed):\n        self.nombre = nombre\n        self.pal = paleta\n        self.rng = random.Random(seed)\n        self.n = 0\n        self.cache = {}\n        viejo = bpy.data.collections.get(nombre)\n        if viejo:\n            for o in list(viejo.objects):\n                bpy.data.objects.remove(o, do_unlink=True)\n            bpy.data.collections.remove(viejo)\n        self.coll = bpy.data.collections.new(nombre)\n        bpy.context.scene.collection.children.link(self.coll)\n        self.S = 1.0\n        self.stack = [(centro[0], centro[1], 0.0, yaw)]\n\n    # ---- materiales ----\n    def mat(self, clave):\n        if clave in self.cache:\n            return self.cache[clave]\n        hexa, emit, alpha = self.pal[clave]\n        r, g, b = _hex(hexa)\n        m = bpy.data.materials.new(f\"{self.nombre}_{clave}\")\n        m.diffuse_color = (r, g, b, alpha)\n        try:\n            m.use_nodes = True\n            bsdf = m.node_tree.nodes.get(\"Principled BSDF\")\n            if bsdf:\n                bsdf.inputs[\"Base Color\"].default_value = (r, g, b, 1)\n                bsdf.inputs[\"Roughness\"].default_value = 0.9\n                if emit:\n                    bsdf.inputs[\"Emission Color\"].default_value = (r, g, b, 1)\n                    bsdf.inputs[\"Emission Strength\"].default_value = emit\n                if alpha < 1:\n                    bsdf.inputs[\"Alpha\"].default_value = alpha\n        except Exception:\n            pass\n        self.cache[clave] = m\n        return m\n\n    # ---- transformaciones ----\n    @contextmanager\n    def en(self, x=0.0, y=0.0, z=0.0, rz=0.0):\n        self.stack.append((x, y, z, rz))\n        try:\n            yield\n        finally:\n            self.stack.pop()\n\n    def _mundo(self, p):\n        x, y, z = p\n        for fx, fy, fz, frz in reversed(self.stack[1:]):\n            c, s = math.cos(frz), math.sin(frz)\n            x, y = x * c - y * s, x * s + y * c\n            x += fx\n            y += fy\n            z += fz\n        k = self.S  # escala global de la isla (el centro no se escala)\n        x, y, z = x * k, y * k, z * k\n        fx, fy, fz, frz = self.stack[0]\n        c, s = math.cos(frz), math.sin(frz)\n        return (x * c - y * s + fx, x * s + y * c + fy, z + fz)\n\n    def _xf(self, verts, loc, rz, rx, ry):\n        cx, sx = math.cos(rx), math.sin(rx)\n        cy, sy = math.cos(ry), math.sin(ry)\n        cz, sz = math.cos(rz), math.sin(rz)\n        out = []\n        for x, y, z in verts:\n            y, z = y * cx - z * sx, y * sx + z * cx\n            x, z = x * cy + z * sy, -x * sy + z * cy\n            x, y = x * cz - y * sz, x * sz + y * cz\n            out.append(self._mundo((x + loc[0], y + loc[1], z + loc[2])))\n        return out\n\n    def _add(self, tipo, verts, caras, mat):\n        self.n += 1\n        nombre = f\"{self.nombre}_{tipo}_{self.n:04d}\"\n        me = bpy.data.meshes.new(nombre)\n        me.from_pydata(verts, [], caras)\n        me.update()\n        if bmesh:\n            bm = bmesh.new()\n            bm.from_mesh(me)\n            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)\n            bm.to_mesh(me)\n            bm.free()\n        ob = bpy.data.objects.new(nombre, me)\n        ob.data.materials.append(self.mat(mat))\n        self.coll.objects.link(ob)\n        return ob\n\n    # ---- primitivas ----\n    def box(self, sx, sy, sz, loc, mat, rz=0.0, rx=0.0, ry=0.0, c=False):\n        z0 = -sz / 2 if c else 0.0\n        v = []\n        for z in (z0, z0 + sz):\n            for x, y in ((-sx / 2, -sy / 2), (sx / 2, -sy / 2), (sx / 2, sy / 2), (-sx / 2, sy / 2)):\n                v.append((x, y, z))\n        f = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]\n        return self._add(\"box\", self._xf(v, loc, rz, rx, ry), f, mat)\n\n    def cyl(self, rb, rt, h, loc, mat, n=12, rz=0.0, rx=0.0, ry=0.0):\n        v = [(rb * math.cos(2 * PI * i / n), rb * math.sin(2 * PI * i / n), 0.0) for i in range(n)]\n        f = [tuple(range(n))]\n        if rt > 0:\n            v += [(rt * math.cos(2 * PI * i / n), rt * math.sin(2 * PI * i / n), h) for i in range(n)]\n            f.append(tuple(range(n, 2 * n)))\n            f += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]\n        else:\n            v.append((0.0, 0.0, h))\n            f += [(i, (i + 1) % n, n) for i in range(n)]\n        return self._add(\"cil\", self._xf(v, loc, rz, rx, ry), f, mat)\n\n    def gable(self, w, d, h, loc, mat, rz=0.0):\n        v = [(-w / 2, -d / 2, 0), (w / 2, -d / 2, 0), (w / 2, d / 2, 0), (-w / 2, d / 2, 0),\n             (0, -d / 2, h), (0, d / 2, h)]\n        f = [(0, 1, 2, 3), (0, 3, 5, 4), (1, 2, 5, 4), (0, 1, 4), (3, 2, 5)]\n        return self._add(\"tejado\", self._xf(v, loc, rz, 0, 0), f, mat)\n\n    def casco(self, L, w, h, loc, mat, rz=0.0, rx=0.0):\n        \"\"\"Casco de barco: cubierta z=0, quilla z=-h, proa hacia +y.\"\"\"\n        top = [(-w / 2, -L / 2), (w / 2, -L / 2), (w / 2, L * 0.15), (0, L / 2), (-w / 2, L * 0.15)]\n        bot = [(-w * .28, -L * .45), (w * .28, -L * .45), (w * .28, L * .1), (0, L * .42), (-w * .28, L * .1)]\n        v = [(x, y, 0.0) for x, y in top] + [(x, y, -h) for x, y in bot]\n        f = [(0, 1, 2, 3, 4), (5, 6, 7, 8, 9)]\n        f += [(i, (i + 1) % 5, 5 + (i + 1) % 5, 5 + i) for i in range(5)]\n        return self._add(\"casco\", self._xf(v, loc, rz, rx, 0), f, mat)\n\n    def forma(self, n, ruido):\n        return [1.0 + ruido * (self.rng.random() * 2 - 1) for _ in range(n)]\n\n    def blob(self, r, z0, h, mat, n=64, forma=None):\n        forma = forma or [1.0] * n\n        v = []\n        for z in (z0, z0 + h):\n            v += [(r * forma[i] * math.cos(2 * PI * i / n), r * forma[i] * math.sin(2 * PI * i / n), z)\n                  for i in range(n)]\n        f = [tuple(range(n)), tuple(range(n, 2 * n))]\n        f += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]\n        return self._add(\"suelo\", v, f, mat)\n\n    def anillo(self, r0, r1, z0, h, mat, n=64):\n        v = []\n        for r, z in ((r1, z0), (r1, z0 + h), (r0, z0), (r0, z0 + h)):\n            v += [(r * math.cos(2 * PI * i / n), r * math.sin(2 * PI * i / n), z) for i in range(n)]\n        f = []\n        for i in range(n):\n            j = (i + 1) % n\n            f += [(n + i, n + j, 3 * n + j, 3 * n + i), (i, j, 2 * n + j, 2 * n + i),\n                  (i, j, n + j, n + i), (2 * n + i, 2 * n + j, 3 * n + j, 3 * n + i)]\n        return self._add(\"anillo\", v, f, mat)\n\n    def tag(self, nombre, loc, radio):\n        o = bpy.data.objects.new(nombre, None)\n        o.empty_display_type = \"SPHERE\"\n        o.empty_display_size = radio * self.S\n        o.location = self._mundo(loc)\n        o[\"radio\"] = radio * self.S\n        self.coll.objects.link(o)\n        return o\n\n    # ---- piezas reutilizables ----\n    def farol(self, x, y, z, luz, poste=\"hierro\"):\n        self.cyl(.3, .25, 5.0, (x, y, z), poste, n=6)\n        self.box(1.1, 1.1, 1.4, (x, y, z + 5.0), luz)\n        self.cyl(.9, 0, .9, (x, y, z + 6.4), poste, n=4, rz=PI / 4)\n\n    def barco(self, L, w, h, loc, casco, vela, rz=0.0, rx=0.0, mastiles=2, rota=False):\n        self.casco(L, w, h, loc, casco, rz=rz, rx=rx)\n        with self.en(loc[0], loc[1], loc[2], rz):\n            for k in range(mastiles):\n                y = (k - (mastiles - 1) / 2) * L * 0.32\n                alto = 20 if not rota else 9 + 5 * k\n                self.cyl(.5, .35, alto, (0, y, 0), \"madera\", n=6)\n                if not rota:\n                    self.box(w * .95, .3, alto * .55, (0, y + .5, alto * .28), vela)\n                    self.box(w * 1.1, .4, .4, (0, y + .5, alto * .83), \"madera\")\n                else:\n                    self.box(w * .7, .2, 7, (0, y + .5, 2.5), vela, rx=.12)\n\n\n\nESCALA = 2.5   # 1.0 = tamano pequeno anterior; 2.5 = isla real (~385 studs de diametro)\nCENTRO = (450.0, -260.0)\nHUB = (0.0, 0.0)\nG = 3.0\nBAHIAS = [math.radians(a) for a in (-90, 30, 150)]\nMEDIO = math.radians(13)           # semiancho angular de cada bahia\nCENTROS_SECTOR = [math.radians(a) for a in (-30, 90, 210)]  # tambien son los puentes\n\n\ndef sector(self, r0, r1, a0, a1, z0, h, mat):\n    m = max(2, int(abs(a1 - a0) / (PI / 32)))\n    v = []\n    for k in range(m + 1):\n        a = a0 + (a1 - a0) * k / m\n        c, s = math.cos(a), math.sin(a)\n        v += [(r1 * c, r1 * s, z0), (r1 * c, r1 * s, z0 + h), (r0 * c, r0 * s, z0), (r0 * c, r0 * s, z0 + h)]\n    f = []\n    for k in range(m):\n        p, q = 4 * k, 4 * (k + 1)\n        f += [(p + 1, q + 1, q + 3, p + 3), (p, q, q + 2, p + 2), (p, q, q + 1, p + 1), (p + 2, q + 2, q + 3, p + 3)]\n    f += [(0, 1, 3, 2), (4 * m, 4 * m + 1, 4 * m + 3, 4 * m + 2)]\n    return self._add(\"sector\", self._xf(v, (0, 0, 0), 0, 0, 0), f, mat)\n\n\ndef blob_tri(self, r, z0, h, mat, n=64, forma=None):\n    \"\"\"Disco irregular con tapas triangulares (sin n-gonos).\"\"\"\n    forma = forma or [1.0] * n\n    v = []\n    for z in (z0, z0 + h):\n        v += [(r * forma[i] * math.cos(2 * PI * i / n), r * forma[i] * math.sin(2 * PI * i / n), z) for i in range(n)]\n    v += [(0, 0, z0), (0, 0, z0 + h)]\n    f = []\n    for i in range(n):\n        j = (i + 1) % n\n        f += [(2 * n, j, i), (2 * n + 1, n + i, n + j), (i, j, n + j, n + i)]\n    return self._add(\"suelo\", self._xf(v, (0, 0, 0), 0, 0, 0), f, mat)\n\n\nConstructor.sector = sector\nConstructor.blob = blob_tri\n\nPAL = {\n    \"roca\": (\"#7f8e9b\", 0, 1), \"muelle\": (\"#c9b99a\", 0, 1), \"blanca\": (\"#f1ede4\", 0, 1),\n    \"crema\": (\"#e6d3a3\", 0, 1), \"agua\": (\"#35b8ea\", 0, 1), \"cascada\": (\"#bdeeff\", 1.2, .85),\n    \"madera\": (\"#8a5a35\", 0, 1), \"madera_c\": (\"#b98550\", 0, 1), \"adoquin\": (\"#a89f8c\", 0, 1),\n    \"teja\": (\"#c9562f\", 0, 1), \"azul\": (\"#2f6fd6\", 0, 1), \"celeste\": (\"#9fd3ee\", 0, 1),\n    \"coral\": (\"#e08a6a\", 0, 1), \"dorado\": (\"#ffd04a\", .6, 1), \"luz\": (\"#ffd88a\", 4, 1),\n    \"metal\": (\"#5c6670\", 0, 1), \"vela\": (\"#f4efe2\", 0, 1), \"casco\": (\"#6b4a33\", 0, 1),\n    \"runa\": (\"#4fc3ff\", 5, 1), \"hierro\": (\"#2d3238\", 0, 1),\n    \"rojo\": (\"#d94a4a\", 0, 1), \"amarillo\": (\"#f2c94c\", 0, 1),\n}\n\n\ndef grua(b, x, y, rz):\n    with b.en(x, y, G, rz):\n        for sx in (-1, 1):\n            for sy in (-1, 1):\n                b.box(.7, .7, 22, (sx * 2.5, sy * 2.5, 0), \"metal\")\n        b.box(7, 7, .8, (0, 0, 22), \"metal\")\n        b.box(.8, 16, .8, (0, 6, 22.8), \"metal\")\n        b.box(2, 2, 2.5, (0, -4, 22), \"hierro\")\n        b.box(.15, .15, 8, (0, 12, 15), \"metal\")\n        b.box(.8, .8, .8, (0, 12, 14.5), \"hierro\")\n\n\ndef isla_astilleros_brava():\n    if CENTRO == HUB:\n        yaw = 0.0\n    else:\n        yaw = math.atan2(HUB[1] - CENTRO[1], HUB[0] - CENTRO[0]) + PI / 2\n    b = Constructor(\"Astilleros_Brava\", CENTRO, yaw, PAL, seed=_HUB_SEED)\n    b.S = ESCALA\n    rng = b.rng\n\n    # --- sectores de tierra entre bahias ---\n    sectores = []\n    for i in range(3):\n        a0 = BAHIAS[i] + MEDIO\n        a1 = BAHIAS[(i + 1) % 3] - MEDIO + (2 * PI if i == 2 else 0)\n        sectores.append((a0, a1))\n        b.sector(36, 77, a0, a1, -9, 9, \"roca\")\n        b.sector(38, 75, a0, a1, 0, G, \"crema\")\n        b.sector(74.2, 76, a0, a1, G, .7, \"muelle\")\n        b.sector(38, 39.2, a0, a1, G, .6, \"muelle\")\n        b.sector(55, 59, a0, a1, G, .12, \"adoquin\")\n    # laguna central y bahias abiertas al mar\n    b.blob(38.5, -9, 3, \"roca\", 64)\n    b.blob(39, -6, 6.8, \"agua\", 64)\n    for ab in BAHIAS:\n        b.sector(37, 84, ab - MEDIO, ab + MEDIO, -2, 2.8, \"agua\")\n\n    # --- islote central con torre y cascadas ---\n    b.blob(16, -6, G + 6, \"blanca\", 32)\n    b.anillo(9, 10, G + .01, .12, \"runa\", 40)\n    with b.en(0, 0, G):\n        b.cyl(5.6, 5, 30, (0, 0, 0), \"blanca\", n=12)\n        for z in (8, 16, 24):\n            b.cyl(6.0, 6.0, 1.1, (0, 0, z), \"azul\", n=12)\n        for z in (12, 20):\n            for k in range(8):\n                a = 2 * PI * k / 8\n                b.box(.9, 1.2, 2.2, (5.4 * math.cos(a), 5.4 * math.sin(a), z), \"luz\", rz=a - PI / 2)\n        b.cyl(7, 6, 2, (0, 0, 30), \"azul\", n=12)\n        b.cyl(6.4, 0, 9, (0, 0, 32), \"azul\", n=12)\n        b.cyl(1.2, 1.2, 1.2, (0, 0, 41), \"dorado\", n=8)\n    for k in range(6):\n        a = 2 * PI * k / 6 + PI / 6\n        with b.en(16.1 * math.cos(a), 16.1 * math.sin(a), 0, a - PI / 2):\n            b.box(3, .6, G + 6.5, (0, 0, -6), \"cascada\")\n    b.tag(\"BOSS_Arena\", (0, 0, G), 12)\n\n    # --- puentes largos al islote ---\n    for a in CENTROS_SECTOR:\n        with b.en(25.5 * math.cos(a), 25.5 * math.sin(a), 0, a - PI / 2):\n            b.box(7, 28, .7, (0, 0, G - .7), \"madera_c\")\n            for sx in (-1, 1):\n                b.box(.3, 28, 1, (sx * 3.4, 0, G), \"madera\")\n            for k in range(-2, 3):\n                for sx in (-1, 1):\n                    b.cyl(.6, .6, 9, (sx * 3, k * 6, -6), \"madera\", n=6)\n            for sx in (-1, 1):\n                b.farol(sx * 3.4, 12, G, \"luz\", \"hierro\")\n                b.farol(sx * 3.4, -12, G, \"luz\", \"hierro\")\n    b.tag(\"NPC_Misiones\", (25.5 * math.cos(CENTROS_SECTOR[0]), 25.5 * math.sin(CENTROS_SECTOR[0]), G), 2)\n\n    # --- torres del reloj en el anillo + casas por filas ---\n    torres = []\n    for a in CENTROS_SECTOR:\n        for s in (-1, 1):\n            aa = a + s * .35\n            x, y = 57 * math.cos(aa), 57 * math.sin(aa)\n            torres.append((x, y))\n            with b.en(x, y, G, aa - PI / 2):\n                b.cyl(4.2, 3.6, 26, (0, 0, 0), \"blanca\", n=10)\n                b.cyl(4.6, 4.6, 1, (0, 0, 20), \"azul\", n=10)\n                b.cyl(5, 0, 8, (0, 0, 26), \"azul\", n=10)\n                b.cyl(2, 2, .5, (0, 4.1, 20), \"runa\", n=14, rx=PI / 2)\n    colores = [\"crema\", \"blanca\", \"celeste\", \"coral\"]\n    for (a0, a1), ac in zip(sectores, CENTROS_SECTOR):\n        for rr, hmin, hmax in ((45, 12, 19), (51, 9, 14), (63, 8, 12), (69, 6, 9)):\n            n = int(rr * (a1 - a0) / 9.0)\n            for k in range(n):\n                a = a0 + .1 + (a1 - a0 - .2) * (k + .5) / n\n                if abs(a - ac) < .13:\n                    continue\n                x, y = rr * math.cos(a), rr * math.sin(a)\n                if any(math.hypot(x - tx, y - ty) < 7.5 for tx, ty in torres):\n                    continue\n                w, d, h = rng.uniform(6.5, 8.2), rng.uniform(4.5, 5.4), rng.uniform(hmin, hmax)\n                with b.en(x, y, G, a - PI / 2):\n                    b.box(w, d, h, (0, 0, 0), rng.choice(colores))\n                    if rng.random() < .6:\n                        b.gable(d + .8, w + .8, rng.uniform(2.8, 4), (0, 0, h), rng.choice([\"teja\", \"azul\"]), rz=PI / 2)\n                    else:\n                        b.cyl(max(w, d) * .78, 0, 4, (0, 0, h), rng.choice([\"teja\", \"azul\"]), n=4, rz=PI / 4)\n                    for z in range(3, int(h) - 1, 4):\n                        for sx in (-1, 1):\n                            b.box(1.3, .3, 1.8, (sx * w / 4, d / 2 + .05, z), \"luz\" if rng.random() < .6 else \"celeste\")\n                    b.box(1.4, .4, 2.6, (0, d / 2 + .05, 0), \"madera\")\n                    b.box(w * .55, 1.8, .25, (0, d / 2 + .9, 3.2), rng.choice([\"coral\", \"azul\", \"teja\", \"amarillo\", \"rojo\"]))\n                    if h > 10 and rng.random() < .6:\n                        bx = rng.choice([-1, 1]) * w / 4\n                        b.box(2.6, 1.3, .25, (bx, d / 2 + .65, 7.2), \"madera\")\n                        b.box(2.6, .15, .9, (bx, d / 2 + 1.25, 7.45), \"madera\")\n                    b.box(1.0, 1.0, 2.4, (w / 4, -d / 4, h + 1.5), \"blanca\")\n        # farolas de la calle del puente\n        for r in (44, 52, 62, 70):\n            for s in (-1, 1):\n                a = ac + s * .06\n                b.farol(r * math.cos(a), r * math.sin(a), G, \"luz\", \"hierro\")\n    for i, ac in enumerate(CENTROS_SECTOR):\n        b.tag(f\"MOB_Zona{i + 1}_Distrito\", (57 * math.cos(ac), 57 * math.sin(ac), G), 14)\n\n    # --- laguna viva: barcos, chorros de agua y noria ---\n    for _ in range(9):\n        ang = rng.uniform(0, 2 * PI)\n        if any(ang_diff(ang, c) < .25 for c in CENTROS_SECTOR):\n            continue\n        r = rng.uniform(21, 33)\n        x, y = r * math.cos(ang), r * math.sin(ang)\n        if rng.random() < .35:\n            b.barco(16, 5.5, 3, (x, y, 2.0), \"casco\", \"vela\", rz=ang + PI / 2, mastiles=1)\n        else:\n            b.casco(6.5, 2.4, .9, (x, y, .85), rng.choice([\"madera_c\", \"azul\", \"coral\"]), rz=ang + PI / 2)\n    for k in range(6):\n        ang = k * PI / 3\n        with b.en(30 * math.cos(ang), 30 * math.sin(ang), 0):\n            b.cyl(.9, 0, 11, (0, 0, .8), \"cascada\", n=6)\n            b.anillo(1.6, 2.3, .8, .25, \"cascada\", 12)\n    an = CENTROS_SECTOR[1] + .55\n    with b.en(37.5 * math.cos(an), 37.5 * math.sin(an), G, an):\n        b.cyl(6.5, 6.5, 1.2, (0, .6, 5), \"madera\", n=16, rx=PI / 2)\n        b.cyl(1.2, 1.2, 3.2, (0, 1.6, 5), \"metal\", n=8, rx=PI / 2)\n        for i in range(4):\n            b.box(.5, .6, 13, (0, 0, 5), \"madera_c\", ry=i * PI / 4, c=True)\n        for i in range(16):\n            t = 2 * PI * i / 16\n            b.box(1.2, 2.4, 1.2, (6.5 * math.cos(t), 0, 5 + 6.5 * math.sin(t)), \"madera_c\", c=True)\n        for sy in (-2.2, 2.2):\n            b.box(.8, .8, 9, (0, sy, -1), \"madera\")\n\n    # --- Puerta de la Justicia: arco gigante con cortina de agua + aro luminoso ---\n    with b.en(0, 0, G, CENTROS_SECTOR[0] - PI / 2):\n        for sx in (-1, 1):\n            b.box(3.5, 3.5, 18, (sx * 8.5, 13, 0), \"blanca\")\n            b.box(4.2, 4.2, 1, (sx * 8.5, 13, 18), \"azul\")\n            b.box(4.2, 4.2, 1, (sx * 8.5, 13, 0), \"azul\")\n        b.box(21, 3.5, 3.5, (0, 13, 18.8), \"blanca\")\n        b.box(3.4, 3.8, 3.2, (0, 13, 22.3), \"runa\")\n        b.box(13.5, .6, 17, (0, 13, 0), \"cascada\")\n    b.anillo(7.6, 8.5, G + 15, .5, \"runa\", 36)\n\n    # --- faros guardianes en cada bahia + canones en el muelle + banderines ---\n    for ab in BAHIAS:\n        for s in (-1, 1):\n            ang = ab + s * (MEDIO + .035)\n            with b.en(71.5 * math.cos(ang), 71.5 * math.sin(ang), G, ang - PI / 2):\n                b.cyl(3, 2.5, 24, (0, 0, 0), \"blanca\", n=8)\n                b.cyl(3.2, 3.2, 1.2, (0, 0, 12), \"azul\", n=8)\n                b.cyl(2.2, 2.2, 3, (0, 0, 24), \"luz\", n=8)\n                b.cyl(3.2, 0, 4, (0, 0, 27), \"azul\", n=8)\n    for deg in range(0, 360, 12):\n        ang = math.radians(deg)\n        if any(ang_diff(ang, ab) < MEDIO + .14 for ab in BAHIAS):\n            continue\n        with b.en(73 * math.cos(ang), 73 * math.sin(ang), G + .7, ang - PI / 2):\n            b.box(2.4, 2.8, 1.0, (0, 0, 0), \"madera\")\n            b.cyl(.6, .5, 3.6, (0, .4, 1.1), \"hierro\", n=8, rx=-(PI / 2 - .25))\n    for ac in CENTROS_SECTOR:\n        p1 = (57 * math.cos(ac - .35), 57 * math.sin(ac - .35))\n        p2 = (57 * math.cos(ac + .35), 57 * math.sin(ac + .35))\n        for k in range(1, 14):\n            t = k / 14\n            b.box(1.3, .12, 1.6, (p1[0] + (p2[0] - p1[0]) * t, p1[1] + (p2[1] - p1[1]) * t,\n                                  G + 23 - 5 * (1 - (2 * t - 1) ** 2)),\n                  [\"rojo\", \"amarillo\", \"azul\"][k % 3], c=True, rz=ac + PI / 2)\n\n    # --- TREN MARITIMO: rail elevado en anillo sobre pilares, con locomotora y vagones ---\n    RT, NS = 96.0, 144\n    seg = 2 * RT * math.sin(PI / NS) * 1.03\n    for i in range(NS):\n        am = 2 * PI * (i + .5) / NS\n        c, s = math.cos(am), math.sin(am)\n        b.box(seg, 4.6, .7, (RT * c, RT * s, 15), \"metal\", rz=am - PI / 2)\n        for off in (-1.4, 1.4):\n            b.box(seg, .3, .3, ((RT + off) * c, (RT + off) * s, 15.7), \"hierro\", rz=am - PI / 2)\n        if i % 4 == 0 and not any(ang_diff(am, ab) < MEDIO + .12 for ab in BAHIAS):\n            b.cyl(1.3, 1.6, 17, (RT * c, RT * s, -4), \"blanca\", n=8)\n            b.box(5.5, 5.5, 1.5, (RT * c, RT * s, 12.5), \"azul\", rz=am - PI / 2)\n    t0 = math.radians(200)\n    for k in range(6):\n        am = t0 - k * .1\n        with b.en(RT * math.cos(am), RT * math.sin(am), 15.7, am):\n            if k == 0:\n                b.box(3.8, 8, 3.8, (0, 0, 0), \"azul\")\n                b.cyl(1.7, 1.7, 7, (0, -3.5, 1.9), \"dorado\", n=10, rx=-PI / 2)\n                b.cyl(.5, .7, 2.2, (0, 2.8, 3.8), \"hierro\", n=6)\n                b.box(3.9, 3.0, .4, (0, 2.5, 3.8), \"teja\")\n            else:\n                b.box(3.6, 9, 3.2, (0, 0, 0), \"azul\" if k % 2 else \"blanca\")\n                b.gable(3.6, 9.4, 1.2, (0, 0, 3.2), \"teja\")\n                for yy in (-3, 0, 3):\n                    for sx in (-1, 1):\n                        b.box(.3, 1.6, 1.2, (sx * 1.85, yy, 1.5), \"luz\")\n\n    # --- flota anclada fuera + islotes con faro ---\n    for _ in range(9):\n        ang = rng.uniform(0, 2 * PI)\n        r = rng.uniform(108, 150)\n        b.barco(30, 9, 6, (r * math.cos(ang), r * math.sin(ang), 3.2), \"casco\", \"vela\",\n                rz=rng.uniform(0, 2 * PI), mastiles=rng.choice([2, 3]))\n    for deg in (70, 190, 310):\n        ang = math.radians(deg)\n        with b.en(128 * math.cos(ang), 128 * math.sin(ang), 0):\n            b.blob(10, -6, 9, \"roca\", 12)\n            b.cyl(2.4, 1.9, 18, (0, 0, 3), \"blanca\", n=8)\n            b.cyl(2.5, 2.5, 1.2, (0, 0, 12), \"azul\", n=8)\n            b.cyl(1.8, 1.8, 2.6, (0, 0, 21), \"luz\", n=8)\n            b.cyl(2.6, 0, 3.5, (0, 0, 23.6), \"azul\", n=8)\n\n    # --- bahias: A barco terminado, B en construccion, C flotilla ---\n    for i, ab in enumerate(BAHIAS):\n        with b.en(0, 0, 0, ab - PI / 2):\n            for sx in (-1, 1):\n                b.box(2.5, 36, .6, (sx * 11.8, 58, G - .6), \"madera\")\n                for k in range(8):\n                    b.cyl(.5, .5, 5, (sx * 11.8, 42 + k * 4.5, -3), \"madera\", n=6)\n            if i == 0:\n                b.barco(40, 12, 7, (0, 62, 3.2), \"casco\", \"vela\", mastiles=3)\n                b.tag(\"SPAWN_Barco\", (0, 78, G), 4)\n            elif i == 1:\n                b.casco(34, 10, 6, (0, 62, 3.0), \"casco\")\n                for y in range(48, 77, 4):\n                    for sx in (-1, 1):\n                        b.box(.5, .5, 9, (sx * 5.2, y, 3.0), \"madera_c\")\n                    b.box(10.4, .5, .5, (0, y, 12), \"madera_c\")\n            else:\n                for k, (x, y) in enumerate(((-4, 52), (3, 62), (-3, 72))):\n                    b.casco(10, 3.6, 1.4, (x, y, .9), rng.choice([\"madera_c\", \"azul\"]), rz=rng.uniform(-.2, .2))\n                    b.cyl(.3, .3, 6, (x, y, .9), \"madera\", n=5)\n        for s in (-1, 1):\n            xl, yl = 12.5 * s, 74\n            c, sn = math.cos(ab - PI / 2), math.sin(ab - PI / 2)\n            grua(b, xl * c - yl * sn, xl * sn + yl * c, ab - PI / 2 + (PI if s > 0 else 0) + PI / 2 * 0)\n\n    # --- secreto: compuerta en el muelle exterior del distrito C ---\n    sa = CENTROS_SECTOR[2] + .9\n    sx_, sy_ = 73 * math.cos(sa), 73 * math.sin(sa)\n    with b.en(sx_, sy_, 0):\n        b.anillo(1.8, 2.6, G + .7, .15, \"runa\", 20)\n    b.tag(\"SECRET_Compuerta\", (sx_, sy_, G + .7), 3)\n    return b\n\n\n\n# --------------------------------------------------------------------------\n# SISTEMA DE DETALLE V49: agrupa geometria por material para mantener Blender ligero\n# --------------------------------------------------------------------------\nclass _DetailBatch:\n    def __init__(self, base):\n        self.base = base\n        self.groups = {}\n\n    def _push(self, material, verts, faces):\n        group = self.groups.setdefault(material, [[], []])\n        offset = len(group[0])\n        group[0].extend(verts)\n        group[1].extend([tuple(offset + i for i in face) for face in faces])\n\n    def box(self, sx, sy, sz, loc, material, rz=0.0, rx=0.0, ry=0.0, center=False):\n        z0 = -sz / 2 if center else 0.0\n        verts = []\n        for z in (z0, z0 + sz):\n            for x, y in ((-sx/2, -sy/2), (sx/2, -sy/2), (sx/2, sy/2), (-sx/2, sy/2)):\n                verts.append((x, y, z))\n        faces = [(0,1,2,3), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)]\n        self._push(material, self.base._xf(verts, loc, rz, rx, ry), faces)\n\n    def cyl(self, radius_bottom, radius_top, height, loc, material, sides=10, rz=0.0, rx=0.0, ry=0.0):\n        n = max(3, int(sides))\n        verts = [(radius_bottom * math.cos(2*PI*i/n), radius_bottom * math.sin(2*PI*i/n), 0.0) for i in range(n)]\n        faces = [tuple(range(n))]\n        if radius_top > 0:\n            verts += [(radius_top * math.cos(2*PI*i/n), radius_top * math.sin(2*PI*i/n), height) for i in range(n)]\n            faces.append(tuple(range(n, 2*n)))\n            faces += [(i, (i+1)%n, n+(i+1)%n, n+i) for i in range(n)]\n        else:\n            verts.append((0.0, 0.0, height))\n            faces += [(i, (i+1)%n, n) for i in range(n)]\n        self._push(material, self.base._xf(verts, loc, rz, rx, ry), faces)\n\n    def beam(self, p0, p1, thickness, material):\n        dx, dy, dz = p1[0]-p0[0], p1[1]-p0[1], p1[2]-p0[2]\n        length = math.sqrt(dx*dx + dy*dy + dz*dz)\n        if length < 1e-5:\n            return\n        axis = (dx/length, dy/length, dz/length)\n        ref = (0.0, 0.0, 1.0) if abs(axis[2]) < 0.92 else (0.0, 1.0, 0.0)\n        ux = axis[1]*ref[2] - axis[2]*ref[1]\n        uy = axis[2]*ref[0] - axis[0]*ref[2]\n        uz = axis[0]*ref[1] - axis[1]*ref[0]\n        ul = math.sqrt(ux*ux + uy*uy + uz*uz)\n        u = (ux/ul, uy/ul, uz/ul)\n        v = (axis[1]*u[2]-axis[2]*u[1], axis[2]*u[0]-axis[0]*u[2], axis[0]*u[1]-axis[1]*u[0])\n        h = thickness * 0.5\n        verts = []\n        for p in (p0, p1):\n            for su, sv in ((-1,-1), (1,-1), (1,1), (-1,1)):\n                verts.append((p[0]+h*(su*u[0]+sv*v[0]), p[1]+h*(su*u[1]+sv*v[1]), p[2]+h*(su*u[2]+sv*v[2])))\n        faces = [(0,3,2,1), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)]\n        self._push(material, self.base._xf(verts, (0,0,0), 0, 0, 0), faces)\n\n    def surface(self, verts, faces, material):\n        world = self.base._xf(verts, (0,0,0), 0, 0, 0)\n        self._push(material, world, faces)\n\n    def annulus(self, inner, outer, z, height, material, sides=48, loc=(0.0,0.0)):\n        n = max(8, int(sides))\n        verts = []\n        for radius, level in ((outer,z), (outer,z+height), (inner,z), (inner,z+height)):\n            verts += [(loc[0]+radius*math.cos(2*PI*i/n), loc[1]+radius*math.sin(2*PI*i/n), level) for i in range(n)]\n        faces = []\n        for i in range(n):\n            j = (i+1)%n\n            faces += [(n+i,n+j,3*n+j,3*n+i), (i,j,2*n+j,2*n+i),\n                      (i,j,n+j,n+i), (2*n+i,2*n+j,3*n+j,3*n+i)]\n        self._push(material, self.base._xf(verts, (0,0,0), 0, 0, 0), faces)\n\n    def commit(self, label):\n        made = []\n        for material, (verts, faces) in self.groups.items():\n            if not faces:\n                continue\n            name = f\"{self.base.nombre}_V49_{label}_{material}\"\n            mesh = bpy.data.meshes.new(name)\n            mesh.from_pydata(verts, [], faces)\n            mesh.update()\n            if bmesh:\n                bm = bmesh.new()\n                bm.from_mesh(mesh)\n                bmesh.ops.recalc_face_normals(bm, faces=bm.faces)\n                bm.to_mesh(mesh)\n                bm.free()\n            obj = bpy.data.objects.new(name, mesh)\n            obj.data.materials.append(self.base.mat(material))\n            self.base.coll.objects.link(obj)\n            made.append(obj)\n        return made\n\n\ndef _rot2(x, y, angle):\n    c, s = math.cos(angle), math.sin(angle)\n    return (x*c-y*s, x*s+y*c)\n\n\n# --------------------------------------------------------------------------\n# ASTILLEROS BRAVA V49: ciudad portuaria monumental y astillero legible\n# --------------------------------------------------------------------------\nPAL.update({\n    \"bronce\": (\"#b97945\", 0.25, 1), \"turquesa\": (\"#32c6c3\", 0.7, 1),\n    \"vidriera\": (\"#8de4ff\", 1.8, 1), \"marfil\": (\"#fff0cf\", 0.2, 1),\n    \"azul_noche\": (\"#20395f\", 0.1, 1), \"tela_roja\": (\"#c84c45\", 0.15, 1),\n})\n\n\ndef mejorar_astilleros_brava_v49(b):\n    d = _DetailBatch(b)\n\n    # La torre central gana contrafuertes, balcones anulares, ventanales y corona.\n    d.annulus(6.1, 7.5, G+0.2, 0.65, \"bronce\", 48)\n    d.annulus(6.2, 7.8, G+12.0, 0.35, \"marfil\", 48)\n    d.annulus(6.2, 7.8, G+22.0, 0.35, \"marfil\", 48)\n    d.annulus(5.5, 7.8, G+30.0, 0.55, \"bronce\", 48)\n    for k in range(12):\n        a = 2*PI*k/12\n        ca, sa = math.cos(a), math.sin(a)\n        d.beam((5.5*ca,5.5*sa,G+1), (9.0*ca,9.0*sa,G+13), 1.15, \"marfil\")\n        d.beam((5.5*ca,5.5*sa,G+13), (8.0*ca,8.0*sa,G+24), 0.75, \"bronce\")\n        d.cyl(0.42,0.42,3.8,(7.65*ca,7.65*sa,G+30.4),\"turquesa\",8)\n    for z in (7,15,23):\n        for k in range(12):\n            a = 2*PI*k/12\n            x,y = 5.48*math.cos(a),5.48*math.sin(a)\n            d.box(0.95,0.35,2.4,(x,y,G+z),\"vidriera\",rz=a)\n    for k in range(8):\n        a = 2*PI*k/8\n        d.beam((6.8*math.cos(a),6.8*math.sin(a),G+31),\n               (4.8*math.cos(a),4.8*math.sin(a),G+39),0.55,\"marfil\")\n\n    # Tres plazas de distrito: fuentes, pavimento radial, columnas y faroles.\n    for district, ac in enumerate(CENTROS_SECTOR):\n        px,py = 49.0*math.cos(ac),49.0*math.sin(ac)\n        d.annulus(5.8,7.0,G+0.08,0.22,\"bronce\",40,loc=(px,py))\n        # Reubicar la corona de la plaza alrededor de su centro mediante piezas locales.\n        for k in range(12):\n            a = 2*PI*k/12\n            x,y = px+6.3*math.cos(a),py+6.3*math.sin(a)\n            d.cyl(0.42,0.32,4.0,(x,y,G),\"marfil\",8)\n            d.cyl(0.55,0.55,0.32,(x,y,G+3.8),\"bronce\",8)\n        d.cyl(2.2,1.8,1.0,(px,py,G),\"turquesa\",12)\n        d.cyl(1.15,0.25,2.7,(px,py,G+1),\"vidriera\",10)\n        d.annulus(2.6,3.0,G+0.2,0.16,\"marfil\",32,loc=(px,py))\n        for k in range(8):\n            a=2*PI*k/8\n            x,y=px+4.3*math.cos(a),py+4.3*math.sin(a)\n            d.box(1.6,0.34,0.22,(x,y,G+0.12),\"marfil\",rz=a)\n        # Obelisco de gremio en la parte trasera de cada plaza.\n        ox,oy=53.0*math.cos(ac),53.0*math.sin(ac)\n        d.box(2.2,2.2,7.0,(ox,oy,G),\"blanca\",rz=ac)\n        d.cyl(1.65,1.1,2.2,(ox,oy,G+7),\"azul\",8)\n        d.cyl(0.55,0.0,2.4,(ox,oy,G+9.2),\"dorado\",8)\n        for side in (-1,1):\n            fx,fy=_rot2(side*8.2,0,ac)\n            d.cyl(0.45,0.32,4.8,(px+fx,py+fy,G),\"hierro\",8)\n            d.box(1.4,1.4,1.7,(px+fx,py+fy,G+4.8),\"luz\")\n            d.cyl(0.9,0.0,0.8,(px+fx,py+fy,G+6.5),\"bronce\",6)\n\n    # Paseo costero: balaustrada, mojones y luminarias que dibujan la silueta.\n    for deg in range(0,360,5):\n        a=math.radians(deg)\n        if any(ang_diff(a,ab)<MEDIO+0.10 for ab in BAHIAS):\n            continue\n        x,y=75.8*math.cos(a),75.8*math.sin(a)\n        d.cyl(0.32,0.24,2.2,(x,y,G),\"bronce\",6)\n        d.cyl(0.52,0.52,0.28,(x,y,G+2.2),\"marfil\",8)\n        if deg%15==0:\n            d.cyl(0.48,0.34,4.6,(x,y,G),\"hierro\",8)\n            d.box(1.2,1.2,1.5,(x,y,G+4.6),\"luz\")\n    for deg in range(0,360,3):\n        a=math.radians(deg)\n        if any(ang_diff(a,ab)<MEDIO+0.08 for ab in BAHIAS):\n            continue\n        x,y=77.2*math.cos(a),77.2*math.sin(a)\n        d.box(0.55,0.55,1.1,(x,y,G+0.2),\"marfil\",rz=a)\n\n    # Vigas y arcos visibles bajo el anillo: la ciudad deja de parecer una losa plana.\n    for deg in range(0,360,12):\n        a=math.radians(deg)\n        if any(ang_diff(a,ab)<MEDIO+0.12 for ab in BAHIAS):\n            continue\n        ca,sa=math.cos(a),math.sin(a)\n        d.beam((39*ca,39*sa,-5),(48*ca,48*sa,-12),1.25,\"roca\")\n        d.beam((48*ca,48*sa,-12),(61*ca,61*sa,-12),1.0,\"roca\")\n        d.beam((61*ca,61*sa,-12),(74*ca,74*sa,-5),1.25,\"roca\")\n        d.cyl(0.8,0.8,5.5,(74*ca,74*sa,-9),\"roca\",6)\n\n    # Cada puente recibe montantes repetidos, arcos y guirnaldas de luz.\n    for ac in CENTROS_SECTOR:\n        for r in (16,21,26,31,36):\n            for side in (-1,1):\n                x,y=_rot2(side*3.35,r,ac-PI/2)\n                d.cyl(0.25,0.25,2.2,(x,y,G+0.8),\"bronce\",6)\n        for r in (18,27,36):\n            x1,y1=_rot2(-3.3,r-25.5,ac-PI/2)\n            x2,y2=_rot2(3.3,r-25.5,ac-PI/2)\n            cx,cy=_rot2(0,r-25.5,ac-PI/2)\n            d.beam((x1,y1,G+2.5),(cx,cy,G+5.0),0.35,\"marfil\")\n            d.beam((0,(r-25.5),G+5.0),(x2,y2,G+2.5),0.35,\"marfil\")\n\n    # Astillero B: costillas de casco de gran escala, quilla, baos y andamios.\n    bay_angle=BAHIAS[1]-PI/2\n    def bay_point(x,y,z):\n        xx,yy=_rot2(x,y,bay_angle)\n        return (xx,yy,z)\n    d.beam(bay_point(0,43,2.8),bay_point(0,80,2.8),1.6,\"casco\")\n    for y in range(47,78,4):\n        left=bay_point(-5.1,y,3.1); right=bay_point(5.1,y,3.1)\n        crown=bay_point(0,y,10.8)\n        d.beam(left,crown,0.72,\"madera_c\")\n        d.beam(crown,right,0.72,\"madera_c\")\n        d.beam(left,right,0.55,\"bronce\")\n        for side in (-1,1):\n            foot=bay_point(side*6.4,y,3.0)\n            top=bay_point(side*6.4,y,12.0)\n            d.beam(foot,top,0.52,\"madera\")\n            d.beam(top,bay_point(0,y,12.0),0.28,\"madera_c\")\n    for side in (-1,1):\n        for y in range(48,80,4):\n            p0=bay_point(side*7.2,y,3)\n            p1=bay_point(side*7.2,y,15)\n            d.beam(p0,p1,0.42,\"madera\")\n        for y in (50,62,74):\n            d.beam(bay_point(side*7.2,y,15),bay_point(side*7.2,y+5,15),0.32,\"bronce\")\n\n    # Barco terminado A: alcazar de popa, ojos de buey, pasamanos, vergas y baupres.\n    a=BAHIAS[0]-PI/2\n    def ship_point(x,y,z):\n        xx,yy=_rot2(x,y,a)\n        return (xx,yy,z)\n    d.box(9.0,7.0,3.0,ship_point(0,49,10.4),\"madera_c\",rz=a)\n    d.box(7.6,5.2,2.1,ship_point(0,49,13.4),\"crema\",rz=a)\n    for side in (-1,1):\n        for y in range(45,80,4):\n            d.cyl(0.18,0.18,1.15,ship_point(side*5.2,y,3.1),\"bronce\",6)\n            d.beam(ship_point(side*5.2,y,4.2),ship_point(side*5.2,y+3.5,4.2),0.22,\"marfil\")\n        for y in (48,62,75):\n            d.cyl(0.42,0.32,0.55,ship_point(side*5.0,y,3.5),\"vidriera\",10,ry=PI/2)\n    for y, mast_z in ((51,22),(63,25),(75,21)):\n        d.beam(ship_point(0,y,4),ship_point(0,y,mast_z),0.42,\"madera\")\n        d.beam(ship_point(-7,y,mast_z*0.68),ship_point(7,y,mast_z*0.68),0.35,\"madera_c\")\n        d.beam(ship_point(-6,y, mast_z*0.70),ship_point(0,y,mast_z*0.70+1.6),0.18,\"marfil\")\n        d.beam(ship_point(0,y,mast_z*0.70+1.6),ship_point(6,y,mast_z*0.70),0.18,\"marfil\")\n    d.beam(ship_point(-1.0,77,5),ship_point(0,87,7),0.75,\"bronce\")\n    d.beam(ship_point(1.0,77,5),ship_point(0,87,7),0.75,\"bronce\")\n    d.cyl(0.5,0.0,2.0,ship_point(0,86,7),\"dorado\",6)\n\n    # Grúas de pórtico: travesaño, riostras, carro y cable de izado.\n    for ab in BAHIAS:\n        angle=ab-PI/2\n        for side in (-1,1):\n            x,y=_rot2(side*13.0,61.0,angle)\n            d.beam((x,y,G),(x,y,G+22),0.9,\"metal\")\n        p1=_rot2(-13.0,61.0,angle); p2=_rot2(13.0,61.0,angle)\n        d.beam((p1[0],p1[1],G+22),(p2[0],p2[1],G+22),0.85,\"metal\")\n        mid=_rot2(0,61.0,angle)\n        d.box(3.5,3.2,1.0,(mid[0],mid[1],G+22.0),\"bronce\",rz=angle)\n        d.beam((mid[0],mid[1],G+21.5),(mid[0],mid[1],G+9.0),0.28,\"hierro\")\n        d.cyl(0.8,0.8,0.9,(mid[0],mid[1],G+8.0),\"dorado\",8)\n\n    # Estación elevada del tren marítimo: andén, marquesina, relojes y señal.\n    station_angle=math.radians(250)\n    sx,sy=96*math.cos(station_angle),96*math.sin(station_angle)\n    d.box(15,9,1.0,(sx,sy,14.4),\"azul_noche\",rz=station_angle+PI/2)\n    for side in (-1,1):\n        for offset in (-4,0,4):\n            xx,yy=_rot2(side*5.2,offset,station_angle+PI/2)\n            d.cyl(0.35,0.35,6.8,(sx+xx,sy+yy,15),\"marfil\",6)\n    d.box(17,11,0.8,(sx,sy,22),\"marfil\",rz=station_angle+PI/2)\n    d.box(13,8,0.55,(sx,sy,22.55),\"teja\",rz=station_angle+PI/2)\n    d.cyl(1.5,1.5,0.45,(sx,sy,23.2),\"dorado\",12)\n    d.cyl(1.0,0.0,2.0,(sx,sy,23.5),\"turquesa\",8)\n\n    # Banderas, placas de gremio y señales sobre las entradas de cada bahía.\n    for idx,ab in enumerate(BAHIAS):\n        x,y=_rot2(0,38,ab-PI/2)\n        d.box(0.35,0.35,13,(x,y,G),\"bronce\")\n        d.surface([(x,y, G+12),(x+(-5 if idx%2 else 5),y,G+10),\n                   (x,y,G+7),(x+(-3 if idx%2 else 3),y,G+9)],\n                  [(0,1,2),(0,2,3)],\"tela_roja\" if idx==0 else \"turquesa\")\n        d.annulus(2.2,2.8,G+0.1,0.18,\"bronce\",24,loc=(x,y))\n    d.commit(\"PORTUARIO\")\n    return b\n\n\n\nif __name__ == \"__main__\":\n    _base = isla_astilleros_brava()\n    mejorar_astilleros_brava_v49(_base)\n    print(\"Astilleros Brava v49 creada con mejoras visuales.\")\n"
V46_THRILLER_SOURCE = "# -*- coding: utf-8 -*-\n\"\"\"\nisla_bosque_espectral_v48.py - Blender 5.x (1 unidad = 1 stud)\n\nUNA SOLA ISLA, autocontenida. Concepto nuevo: la isla ES un barco fantasma gigante\n(silueta alargada, popa con puerta y muelle mirando al hub, proa en punta).\nSin arboles. Colores claros para que se vea bien sobre el gris de Blender.\n\nUso: Run Script. Cambia CENTRO para moverla; si CENTRO != HUB, el muelle mira al hub.\nMarcadores (Empties): BOSS_Arena, MOB_Zona*, SECRET_Cripta, SPAWN_Barco, NPC_Misiones.\n\"\"\"\nimport math\nimport random\nfrom contextlib import contextmanager\n\nimport bpy\n\ntry:\n    import bmesh\nexcept ImportError:  # fuera de Blender\n    bmesh = None\n\n# --------------------------------------------------------------------------\n# CONFIGURACION\n# --------------------------------------------------------------------------\nRADIO = 70.0\nPI = math.pi\n\n\n# --------------------------------------------------------------------------\n# NUCLEO: constructor de mallas low-poly (flat shading, sin operadores bpy.ops)\n# --------------------------------------------------------------------------\ndef _lin(c):\n    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4\n\n\ndef _hex(h):\n    h = h.lstrip(\"#\")\n    return tuple(_lin(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4))\n\n\ndef ang_diff(a, b):\n    return abs((a - b + PI) % (2 * PI) - PI)\n\n\nclass Constructor:\n    def __init__(self, nombre, centro, yaw, paleta, seed):\n        self.nombre = nombre\n        self.pal = paleta\n        self.rng = random.Random(seed)\n        self.n = 0\n        self.cache = {}\n        viejo = bpy.data.collections.get(nombre)\n        if viejo:\n            for o in list(viejo.objects):\n                bpy.data.objects.remove(o, do_unlink=True)\n            bpy.data.collections.remove(viejo)\n        self.coll = bpy.data.collections.new(nombre)\n        bpy.context.scene.collection.children.link(self.coll)\n        self.S = 1.0\n        self.stack = [(centro[0], centro[1], 0.0, yaw)]\n\n    # ---- materiales ----\n    def mat(self, clave):\n        if clave in self.cache:\n            return self.cache[clave]\n        hexa, emit, alpha = self.pal[clave]\n        r, g, b = _hex(hexa)\n        m = bpy.data.materials.new(f\"{self.nombre}_{clave}\")\n        m.diffuse_color = (r, g, b, alpha)\n        try:\n            m.use_nodes = True\n            bsdf = m.node_tree.nodes.get(\"Principled BSDF\")\n            if bsdf:\n                bsdf.inputs[\"Base Color\"].default_value = (r, g, b, 1)\n                bsdf.inputs[\"Roughness\"].default_value = 0.9\n                if emit:\n                    bsdf.inputs[\"Emission Color\"].default_value = (r, g, b, 1)\n                    bsdf.inputs[\"Emission Strength\"].default_value = emit\n                if alpha < 1:\n                    bsdf.inputs[\"Alpha\"].default_value = alpha\n        except Exception:\n            pass\n        self.cache[clave] = m\n        return m\n\n    # ---- transformaciones ----\n    @contextmanager\n    def en(self, x=0.0, y=0.0, z=0.0, rz=0.0):\n        self.stack.append((x, y, z, rz))\n        try:\n            yield\n        finally:\n            self.stack.pop()\n\n    def _mundo(self, p):\n        x, y, z = p\n        for fx, fy, fz, frz in reversed(self.stack[1:]):\n            c, s = math.cos(frz), math.sin(frz)\n            x, y = x * c - y * s, x * s + y * c\n            x += fx\n            y += fy\n            z += fz\n        k = self.S  # escala global de la isla (el centro no se escala)\n        x, y, z = x * k, y * k, z * k\n        fx, fy, fz, frz = self.stack[0]\n        c, s = math.cos(frz), math.sin(frz)\n        return (x * c - y * s + fx, x * s + y * c + fy, z + fz)\n\n    def _xf(self, verts, loc, rz, rx, ry):\n        cx, sx = math.cos(rx), math.sin(rx)\n        cy, sy = math.cos(ry), math.sin(ry)\n        cz, sz = math.cos(rz), math.sin(rz)\n        out = []\n        for x, y, z in verts:\n            y, z = y * cx - z * sx, y * sx + z * cx\n            x, z = x * cy + z * sy, -x * sy + z * cy\n            x, y = x * cz - y * sz, x * sz + y * cz\n            out.append(self._mundo((x + loc[0], y + loc[1], z + loc[2])))\n        return out\n\n    def _add(self, tipo, verts, caras, mat):\n        self.n += 1\n        nombre = f\"{self.nombre}_{tipo}_{self.n:04d}\"\n        me = bpy.data.meshes.new(nombre)\n        me.from_pydata(verts, [], caras)\n        me.update()\n        if bmesh:\n            bm = bmesh.new()\n            bm.from_mesh(me)\n            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)\n            bm.to_mesh(me)\n            bm.free()\n        ob = bpy.data.objects.new(nombre, me)\n        ob.data.materials.append(self.mat(mat))\n        self.coll.objects.link(ob)\n        return ob\n\n    # ---- primitivas ----\n    def box(self, sx, sy, sz, loc, mat, rz=0.0, rx=0.0, ry=0.0, c=False):\n        z0 = -sz / 2 if c else 0.0\n        v = []\n        for z in (z0, z0 + sz):\n            for x, y in ((-sx / 2, -sy / 2), (sx / 2, -sy / 2), (sx / 2, sy / 2), (-sx / 2, sy / 2)):\n                v.append((x, y, z))\n        f = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]\n        return self._add(\"box\", self._xf(v, loc, rz, rx, ry), f, mat)\n\n    def cyl(self, rb, rt, h, loc, mat, n=12, rz=0.0, rx=0.0, ry=0.0):\n        v = [(rb * math.cos(2 * PI * i / n), rb * math.sin(2 * PI * i / n), 0.0) for i in range(n)]\n        f = [tuple(range(n))]\n        if rt > 0:\n            v += [(rt * math.cos(2 * PI * i / n), rt * math.sin(2 * PI * i / n), h) for i in range(n)]\n            f.append(tuple(range(n, 2 * n)))\n            f += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]\n        else:\n            v.append((0.0, 0.0, h))\n            f += [(i, (i + 1) % n, n) for i in range(n)]\n        return self._add(\"cil\", self._xf(v, loc, rz, rx, ry), f, mat)\n\n    def gable(self, w, d, h, loc, mat, rz=0.0):\n        v = [(-w / 2, -d / 2, 0), (w / 2, -d / 2, 0), (w / 2, d / 2, 0), (-w / 2, d / 2, 0),\n             (0, -d / 2, h), (0, d / 2, h)]\n        f = [(0, 1, 2, 3), (0, 3, 5, 4), (1, 2, 5, 4), (0, 1, 4), (3, 2, 5)]\n        return self._add(\"tejado\", self._xf(v, loc, rz, 0, 0), f, mat)\n\n    def casco(self, L, w, h, loc, mat, rz=0.0, rx=0.0):\n        \"\"\"Casco de barco: cubierta z=0, quilla z=-h, proa hacia +y.\"\"\"\n        top = [(-w / 2, -L / 2), (w / 2, -L / 2), (w / 2, L * 0.15), (0, L / 2), (-w / 2, L * 0.15)]\n        bot = [(-w * .28, -L * .45), (w * .28, -L * .45), (w * .28, L * .1), (0, L * .42), (-w * .28, L * .1)]\n        v = [(x, y, 0.0) for x, y in top] + [(x, y, -h) for x, y in bot]\n        f = [(0, 1, 2, 3, 4), (5, 6, 7, 8, 9)]\n        f += [(i, (i + 1) % 5, 5 + (i + 1) % 5, 5 + i) for i in range(5)]\n        return self._add(\"casco\", self._xf(v, loc, rz, rx, 0), f, mat)\n\n    def forma(self, n, ruido):\n        return [1.0 + ruido * (self.rng.random() * 2 - 1) for _ in range(n)]\n\n    def blob(self, r, z0, h, mat, n=64, forma=None):\n        forma = forma or [1.0] * n\n        v = []\n        for z in (z0, z0 + h):\n            v += [(r * forma[i] * math.cos(2 * PI * i / n), r * forma[i] * math.sin(2 * PI * i / n), z)\n                  for i in range(n)]\n        f = [tuple(range(n)), tuple(range(n, 2 * n))]\n        f += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]\n        return self._add(\"suelo\", v, f, mat)\n\n    def anillo(self, r0, r1, z0, h, mat, n=64):\n        v = []\n        for r, z in ((r1, z0), (r1, z0 + h), (r0, z0), (r0, z0 + h)):\n            v += [(r * math.cos(2 * PI * i / n), r * math.sin(2 * PI * i / n), z) for i in range(n)]\n        f = []\n        for i in range(n):\n            j = (i + 1) % n\n            f += [(n + i, n + j, 3 * n + j, 3 * n + i), (i, j, 2 * n + j, 2 * n + i),\n                  (i, j, n + j, n + i), (2 * n + i, 2 * n + j, 3 * n + j, 3 * n + i)]\n        return self._add(\"anillo\", v, f, mat)\n\n    def tag(self, nombre, loc, radio):\n        o = bpy.data.objects.new(nombre, None)\n        o.empty_display_type = \"SPHERE\"\n        o.empty_display_size = radio * self.S\n        o.location = self._mundo(loc)\n        o[\"radio\"] = radio * self.S\n        self.coll.objects.link(o)\n        return o\n\n    # ---- piezas reutilizables ----\n    def farol(self, x, y, z, luz, poste=\"hierro\"):\n        self.cyl(.3, .25, 5.0, (x, y, z), poste, n=6)\n        self.box(1.1, 1.1, 1.4, (x, y, z + 5.0), luz)\n        self.cyl(.9, 0, .9, (x, y, z + 6.4), poste, n=4, rz=PI / 4)\n\n    def barco(self, L, w, h, loc, casco, vela, rz=0.0, rx=0.0, mastiles=2, rota=False):\n        self.casco(L, w, h, loc, casco, rz=rz, rx=rx)\n        with self.en(loc[0], loc[1], loc[2], rz):\n            for k in range(mastiles):\n                y = (k - (mastiles - 1) / 2) * L * 0.32\n                alto = 20 if not rota else 9 + 5 * k\n                self.cyl(.5, .35, alto, (0, y, 0), \"madera\", n=6)\n                if not rota:\n                    self.box(w * .95, .3, alto * .55, (0, y + .5, alto * .28), vela)\n                    self.box(w * 1.1, .4, .4, (0, y + .5, alto * .83), \"madera\")\n                else:\n                    self.box(w * .7, .2, 7, (0, y + .5, 2.5), vela, rx=.12)\n\n\n\nESCALA = 2.5   # 1.0 = tamano pequeno anterior; 2.5 = isla real (~365 studs de largo)\nCENTRO = (-450.0, 260.0)   # lejos del hub (si pones el hub aqui se mezcla con el)\nHUB = (0.0, 0.0)\nL_POPA, L_PROA, ANCHO = -71.0, 75.0, 90.0\n\n\ndef semiancho(y):\n    t = y / 75.0\n    if t >= 0:\n        return ANCHO / 2 * max(0.0, 1 - t ** 2) ** .6\n    return ANCHO / 2 * max(0.0, 1 - (-t) ** 8) ** .35\n\n\ndef poligono(self, pts, z0, h, mat):\n    n = len(pts)\n    v = [(x, y, z) for z in (z0, z0 + h) for x, y in pts]\n    f = [tuple(range(n)), tuple(range(n, 2 * n))]\n    f += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]\n    return self._add(\"casco\", self._xf(v, (0, 0, 0), 0, 0, 0), f, mat)\n\n\nConstructor.poligono = poligono\n\nPAL = {\n    \"cubierta\": (\"#6a5f86\", 0, 1), \"casco\": (\"#3b3150\", 0, 1), \"casco_b\": (\"#2c2440\", 0, 1),\n    \"piedra\": (\"#9a90b8\", 0, 1), \"adoquin\": (\"#7d7399\", 0, 1), \"mansion\": (\"#5a4b7a\", 0, 1),\n    \"tejado\": (\"#2b2146\", 0, 1), \"madera\": (\"#4a3a32\", 0, 1), \"hierro\": (\"#1d1a26\", 0, 1),\n    \"hueso\": (\"#e4ddf0\", 0, 1), \"vela_rota\": (\"#b9b3cc\", 0, .85),\n    \"vent_p\": (\"#c58bff\", 4, 1), \"vent_v\": (\"#7dffb0\", 4, 1), \"farol\": (\"#8dffc0\", 5, 1),\n    \"runa\": (\"#b86bff\", 6, 1), \"cubierta2\": (\"#7a6e9a\", 0, 1), \"cubierta3\": (\"#8b7fae\", 0, 1),\n    \"cristal\": (\"#c07bff\", 3, 1), \"luna\": (\"#e8f2ff\", 3, 1), \"poza\": (\"#6dffa0\", 2.5, 1), \"niebla\": (\"#e1d8ff\", 0, .25),\n}\n\n\nZ1, Z2 = 4.0, 8.0   # alturas de las dos terrazas\n\n\ndef terraza(b, y0, k, z0, h, mat):\n    ys = [y0 + (L_PROA - y0) * (1 - math.cos(PI * i / 30)) / 2 for i in range(31)]\n    der = [(semiancho(y) * k, y) for y in ys]\n    b.poligono(der + [(-x, y) for x, y in reversed(der)], z0, h, mat)\n\n\ndef escalera(b, x, y_borde, ancho, n, dz, dy, z):\n    for k in range(n):\n        b.box(ancho, dy, dz * (n - k), (x, y_borde - dy * (k + .5), z), \"piedra\")\n\n\ndef calavera(b, x, y, z, s, rz=0.0):\n    \"\"\"Calavera gigante de hueso que mira hacia +y local (rz=PI para mirar a -y).\"\"\"\n    with b.en(x, y, z, rz):\n        b.box(16 * s, 12 * s, 10 * s, (0, 0, 6 * s), \"hueso\")\n        b.box(11 * s, 10 * s, 5 * s, (0, 1.2 * s, 1.5 * s), \"hueso\")\n        for sx in (-1, 1):\n            b.box(3.4 * s, .7 * s, 3.4 * s, (sx * 3.6 * s, 6.0 * s, 7.5 * s), \"runa\")\n            b.cyl(1.6 * s, 0, 9 * s, (sx * 7 * s, 0, 10.5 * s), \"hueso\", n=5, ry=sx * 1.0)\n        b.box(1.4 * s, .7 * s, 2.2 * s, (0, 6.0 * s, 4.2 * s), \"hierro\")\n        for i in range(-2, 3):\n            b.box(1.5 * s, .9 * s, 1.8 * s, (i * 2.2 * s, 6.3 * s, .6 * s), \"hueso\")\n\n\ndef isla_bosque_espectral():\n    if CENTRO == HUB:\n        yaw = 0.0\n    else:\n        yaw = math.atan2(HUB[1] - CENTRO[1], HUB[0] - CENTRO[0]) + PI / 2\n    b = Constructor(\"Bosque_Espectral\", CENTRO, yaw, PAL, seed=_HUB_SEED)\n    b.S = ESCALA\n    rng = b.rng\n    G = 1.5\n\n    # --- casco-isla en tres alturas: cubierta, terraza 1, colina de la mansion ---\n    ys = [L_POPA + (L_PROA - L_POPA) * (1 - math.cos(PI * i / 40)) / 2 for i in range(41)]\n    der = [(semiancho(y), y) for y in ys]\n    contorno = der + [(-x, y) for x, y in reversed(der)]\n    esc = lambda k: [(x * k, y * k) for x, y in contorno]\n    b.poligono(esc(.80), -11, 8, \"casco\")\n    b.poligono(contorno, -3, 3, \"casco_b\")\n    b.poligono(esc(.985), 0, G, \"cubierta\")\n    terraza(b, -20, .90, 1.0, Z1 - 1.0, \"cubierta2\")\n    terraza(b, 14, .75, Z1 - .5, Z2 - Z1 + .5, \"cubierta3\")\n    escalera(b, 0, -20, 16, 4, (Z1 - G) / 4, 1.6, G)\n    escalera(b, 0, 14, 14, 5, (Z2 - Z1) / 5, 1.6, Z1)\n\n    # --- bajo el casco: portillas brillantes y pinchos ---\n    for y in range(-64, 70, 6):\n        hw = semiancho(y)\n        dh = (semiancho(y + 1) - semiancho(y - 1)) / 2\n        for s in (-1, 1):\n            b.box(.3, 2, 1.1, (s * (hw + .1), y, -1.8), \"vent_v\", rz=-s * math.atan(dh))\n    for _ in range(14):\n        y = rng.uniform(-60, 60)\n        s = rng.choice((-1, 1))\n        b.cyl(2.8, 0, rng.uniform(9, 16), (s * semiancho(y) * .78, y, -6), \"casco\", n=5, rx=PI)\n\n    # --- costillas gigantes con garras en los costados ---\n    for y in range(-62, 70, 9):\n        x = semiancho(y) - 1.8\n        for s in (-1, 1):\n            b.box(1.6, 1.6, 10, (s * x, y, G), \"hueso\", ry=-s * .2)\n            b.box(1.2, 1.2, 8, (s * (x - 1.99), y, G + 9.8), \"hueso\", ry=-s * .75)\n            b.box(1.0, 9, 1.0, (s * (x - .3), y + 4.5, G + 1.2), \"hueso\")\n\n    # --- popa: puerta de huesos con calavera, torres y muelle ---\n    for sx in (-1, 1):\n        b.box(4, 4, 16, (sx * 9, -66, G), \"piedra\")\n        for z in (4, 9, 14):\n            b.box(4.7, 4.7, .6, (sx * 9, -66, G + z), \"hueso\")\n        b.cyl(4, 3.6, 12, (sx * 18, -66, G), \"mansion\", n=10)\n        b.cyl(5, 0, 8, (sx * 18, -66, G + 12), \"tejado\", n=10)\n    b.box(22, 4, 3.5, (0, -66, G + 16), \"piedra\")\n    calavera(b, 0, -66, G + 19.5, .9, PI)\n    b.box(10, 26, .6, (0, -84, G - .6), \"madera\")\n    for k in range(6):\n        for sx in (-1, 1):\n            b.cyl(.5, .5, 4, (sx * 4.6, -72 - k * 4.5, G - 3.5), \"madera\", n=6)\n    for sx in (-1, 1):\n        b.casco(7, 2.6, 1, (sx * 12, -90, .6), \"casco\", rz=sx * .15)\n    b.tag(\"SPAWN_Barco\", (0, -98, G), 4)\n\n    # --- caminos, arcos de costillas y faroles ---\n    b.box(6, 48, .2, (0, -46, G), \"adoquin\")\n    b.box(6, 32, .2, (0, -4, Z1), \"adoquin\")\n    b.box(6, 14, .2, (0, 8, Z2), \"adoquin\")\n    for y, z in ((-62, G), (-57, G), (-16, Z1), (-8, Z1), (0, Z1), (8, Z1)):\n        for s in (-1, 1):\n            b.box(1.3, 1.3, 9, (s * 8, y, z), \"hueso\")\n        b.box(17, 1.3, 1.3, (0, y, z + 9), \"hueso\")\n        for x in (-6, -3, 0, 3, 6):\n            b.cyl(.6, 0, 2, (x, y, z + 10.3), \"hueso\", n=4)\n    for k in range(5):\n        y = -62 + k * 9\n        if -52 < y < -24:\n            continue\n        b.farol(-4.6, y, G, \"farol\")\n        b.farol(4.6, y, G, \"farol\")\n    for y in (-12, -4, 4, 12):\n        b.farol(-4.6, y, Z1, \"farol\")\n        b.farol(4.6, y, Z1, \"farol\")\n\n    # --- arena del jefe ---\n    ay = -38\n    b.blob(13, G, .25, \"piedra\", 32)\n    b.anillo(11, 12.2, G + .25, .15, \"runa\", 32)\n    b.anillo(5, 5.6, G + .25, .15, \"runa\", 32)\n    for k in range(8):\n        a = 2 * PI * k / 8\n        px, py = 14.5 * math.cos(a), ay + 14.5 * math.sin(a)\n        b.cyl(1.1, 1.0, 7, (px, py, G), \"piedra\", n=8)\n        b.cyl(.9, .9, .9, (px, py, G + 7), \"runa\", n=8)\n        b.cyl(.8, 0, 3, (px, py, G + 7.9), \"cristal\", n=5)\n    b.tag(\"BOSS_Arena\", (0, ay, G), 13)\n    b.tag(\"NPC_Misiones\", (7, -58, G), 2)\n\n    # --- mastiles rotos con velas desgarradas ---\n    for mx, my, alto, z in ((-12, -58, 26, G), (12, -58, 22, G), (-9, 44, 30, Z2), (9, 52, 24, Z2)):\n        b.cyl(1.1, .7, alto, (mx, my, z), \"madera\", n=8)\n        b.box(10, .5, .5, (mx, my, z + alto * .8), \"madera\")\n        b.box(9, .3, alto * .45, (mx, my + .8, z + alto * .3), \"vela_rota\", rx=.1)\n\n    # --- mansion sobre la colina ---\n    with b.en(0, 26, Z2):\n        b.box(30, 22, 14, (0, 0, 0), \"mansion\")\n        b.gable(25, 33, 9, (0, 0, 14), \"tejado\", rz=PI / 2)\n        for x in range(-10, 11, 5):\n            b.cyl(.5, 0, 2.6, (x, 0, 22.6), \"hierro\", n=4)\n        for sx in (-1, 1):\n            b.box(14, 16, 10, (sx * 22, 0, 0), \"mansion\")\n            b.gable(16, 18, 6, (sx * 22, 0, 10), \"tejado\")\n            for sy in (-1, 1):\n                tx, ty = sx * 15, sy * 11\n                b.cyl(3.6, 3.4, 28, (tx, ty, 0), \"mansion\", n=10)\n                b.cyl(4.8, 0, 11, (tx, ty, 28), \"tejado\", n=10)\n                b.cyl(.3, .3, 3.5, (tx, ty, 38), \"hierro\", n=5)\n                for z in (8, 15, 22):\n                    b.box(.7, .4, 2, (tx, ty - 3.45 * 1.0, z), \"vent_p\" if z % 2 else \"vent_v\")\n            for k in range(2):\n                b.box(1.6, .4, 2.8, (sx * 22 + (k * 2 - 1) * 3, -8.2, 4), \"vent_p\" if k else \"vent_v\")\n        b.box(8, 8, 16, (0, -3, 14), \"mansion\")\n        b.cyl(7, 0, 15, (0, -3, 30), \"tejado\", n=4, rz=PI / 4)\n        b.cyl(.4, .3, 6, (0, -3, 45), \"hierro\", n=5)\n        b.cyl(2.8, 2.8, .5, (0, -7, 24), \"runa\", n=16, rx=PI / 2)\n        for ix, x in enumerate(range(-12, 13, 6)):\n            for iz, z in enumerate((4, 9)):\n                if iz == 0 and x == 0:\n                    continue\n                b.box(1.6, .4, 2.8, (x, -11.2, z), \"vent_p\" if (ix + iz) % 2 else \"vent_v\")\n        b.box(4, .5, 6, (0, -11.2, 0), \"vent_p\")\n        for i in range(3):\n            b.box(10, 2, 1.5 - .5 * i, (0, -12 - 2 * i, 0), \"piedra\")\n    b.tag(\"MOB_Zona3_Colina\", (0, 40, Z2), 14)\n\n    # --- cementerios laterales en la terraza 1 ---\n    for side in (-1, 1):\n        xa, xb = sorted((side * 20, side * 40))\n        y0, y1 = -16, 8\n        for x in range(xa, xb + 1, 4):\n            for y in (y0, y1):\n                b.box(.4, .4, 3, (x, y, Z1), \"hierro\")\n        for y in range(y0, y1 + 1, 4):\n            for x in (xa, xb):\n                if x == side * 20 and -4 < y < 4:\n                    continue\n                b.box(.4, .4, 3, (x, y, Z1), \"hierro\")\n        for rr in range(4):\n            for cc in range(3):\n                x = side * (24 + cc * 6) + rng.uniform(-.6, .6)\n                y = -12 + rr * 5.5 + rng.uniform(-.8, .8)\n                yl = rng.uniform(-.25, .25)\n                if rng.random() < .25:\n                    b.box(.5, .5, 3, (x, y, Z1), \"piedra\", rz=yl)\n                    b.box(2, .5, .5, (x, y, Z1 + 1.8), \"piedra\", rz=yl)\n                else:\n                    b.box(1.6, .5, 2.2, (x, y, Z1), \"piedra\", rz=yl)\n                    b.gable(1.6, .5, .7, (x, y, Z1 + 2.2), \"piedra\", rz=yl)\n                    if rng.random() < .3:\n                        b.box(.9, .15, .15, (x, y - .3, Z1 + 1.4), \"runa\", rz=yl)\n        for k in range(3):\n            cx, cy = side * rng.uniform(33, 38), rng.uniform(-10, 4)\n            for j in range(3):\n                b.cyl(1.0, 0, rng.uniform(4, 8), (cx + rng.uniform(-1.3, 1.3), cy + rng.uniform(-1.3, 1.3), Z1),\n                      \"cristal\", n=5, ry=rng.uniform(-.3, .3))\n        b.tag(\"MOB_Zona%d_Cementerio\" % (1 if side < 0 else 2), (side * 30, -4, Z1), 12)\n\n    # --- proa: ruinas, calavera colosal con la cripta secreta en la boca ---\n    for y in range(32, 62, 6):\n        for s in (-1, 1):\n            x = s * (semiancho(y) * .75 - 3.5)\n            if rng.random() < .35:\n                b.cyl(1.4, 1.2, rng.uniform(2, 3.5), (x, y, Z2), \"piedra\", n=8)\n                for _ in range(3):\n                    b.box(rng.uniform(.8, 1.8), rng.uniform(.8, 1.8), rng.uniform(.6, 1.4),\n                          (x + rng.uniform(-2.5, 2.5), y + rng.uniform(-2.5, 2.5), Z2), \"piedra\", rz=rng.uniform(0, PI))\n            else:\n                b.cyl(1.4, 1.2, 9, (x, y, Z2), \"piedra\", n=8)\n                b.box(3.6, 3.6, .8, (x, y, Z2 + 9), \"piedra\")\n    calavera(b, 0, 64, Z2, 1.1)\n    b.box(4, .5, 6, (0, 70.8, Z2), \"runa\")\n    b.anillo(2.5, 3.2, Z2, .15, \"runa\", 24)\n    b.tag(\"SECRET_Cripta\", (0, 73, Z2), 3)\n\n    # --- cristales en la borda, luces fantasma, pozas, niebla y luna ---\n    for _ in range(14):\n        y = rng.uniform(-55, 60)\n        s = rng.choice((-1, 1))\n        x = s * (semiancho(y) - 6.5)\n        for j in range(3):\n            b.cyl(1.0, 0, rng.uniform(4, 9), (x + rng.uniform(-1.5, 1.5), y + rng.uniform(-1.5, 1.5), G),\n                  \"cristal\", n=5, ry=rng.uniform(-.3, .3))\n    for _ in range(36):\n        y = rng.uniform(-50, 66)\n        x = rng.uniform(-.75, .75) * semiancho(y)\n        b.box(.8, .8, .8, (x, y, G + rng.uniform(3, 11)), \"vent_v\" if rng.random() < .6 else \"vent_p\", c=True,\n              rz=rng.uniform(0, PI))\n    for px, py, pr in ((-28, -48, 5), (30, -46, 4), (-33, 38, 5), (33, 36, 4.5)):\n        with b.en(px, py, 0):\n            b.blob(pr, G, .1, \"poza\", 20)\n    for fx, fy, fr, fz in ((-26, -8, 14, Z1), (28, -4, 14, Z1), (0, -56, 12, G)):\n        with b.en(fx, fy, 0):\n            b.blob(fr, fz + 1.8, .15, \"niebla\", 20)\n    # --- naufragios incrustados en el casco ---\n    for y, s in ((-30, 1), (10, -1), (45, 1)):\n        b.barco(26, 8, 5, (s * (semiancho(y) - 2), y, 4.5), \"casco\", \"vela_rota\", rz=s * .35, rx=.22,\n                mastiles=2, rota=True)\n\n    # --- agujas de hueso en la borda ---\n    for y in (-42, -4, 33, 56):\n        for s in (-1, 1):\n            b.cyl(3, 0, 32, (s * (semiancho(y) + .5), y, G - 1), \"hueso\", n=5, ry=-s * .18)\n            b.cyl(.9, 0, 4, (s * (semiancho(y) - 4), y, G), \"cristal\", n=5)\n\n    # V50: eliminadas las mini-islas flotantes del perímetro.\n\n    b.cyl(20, 20, 1.5, (0, 96, 48), \"luna\", n=24, rx=PI / 2)\n    b.cyl(27, 27, .5, (0, 97, 48), \"niebla\", n=24, rx=PI / 2)\n    return b\n\n\n\n# --------------------------------------------------------------------------\n# SISTEMA DE DETALLE V50: agrupa geometria por material para mantener Blender ligero\n# --------------------------------------------------------------------------\nclass _DetailBatch:\n    def __init__(self, base):\n        self.base = base\n        self.groups = {}\n\n    def _push(self, material, verts, faces):\n        group = self.groups.setdefault(material, [[], []])\n        offset = len(group[0])\n        group[0].extend(verts)\n        group[1].extend([tuple(offset + i for i in face) for face in faces])\n\n    def box(self, sx, sy, sz, loc, material, rz=0.0, rx=0.0, ry=0.0, center=False):\n        z0 = -sz / 2 if center else 0.0\n        verts = []\n        for z in (z0, z0 + sz):\n            for x, y in ((-sx/2, -sy/2), (sx/2, -sy/2), (sx/2, sy/2), (-sx/2, sy/2)):\n                verts.append((x, y, z))\n        faces = [(0,1,2,3), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)]\n        self._push(material, self.base._xf(verts, loc, rz, rx, ry), faces)\n\n    def cyl(self, radius_bottom, radius_top, height, loc, material, sides=10, rz=0.0, rx=0.0, ry=0.0):\n        n = max(3, int(sides))\n        verts = [(radius_bottom * math.cos(2*PI*i/n), radius_bottom * math.sin(2*PI*i/n), 0.0) for i in range(n)]\n        faces = [tuple(range(n))]\n        if radius_top > 0:\n            verts += [(radius_top * math.cos(2*PI*i/n), radius_top * math.sin(2*PI*i/n), height) for i in range(n)]\n            faces.append(tuple(range(n, 2*n)))\n            faces += [(i, (i+1)%n, n+(i+1)%n, n+i) for i in range(n)]\n        else:\n            verts.append((0.0, 0.0, height))\n            faces += [(i, (i+1)%n, n) for i in range(n)]\n        self._push(material, self.base._xf(verts, loc, rz, rx, ry), faces)\n\n    def beam(self, p0, p1, thickness, material):\n        dx, dy, dz = p1[0]-p0[0], p1[1]-p0[1], p1[2]-p0[2]\n        length = math.sqrt(dx*dx + dy*dy + dz*dz)\n        if length < 1e-5:\n            return\n        axis = (dx/length, dy/length, dz/length)\n        ref = (0.0, 0.0, 1.0) if abs(axis[2]) < 0.92 else (0.0, 1.0, 0.0)\n        ux = axis[1]*ref[2] - axis[2]*ref[1]\n        uy = axis[2]*ref[0] - axis[0]*ref[2]\n        uz = axis[0]*ref[1] - axis[1]*ref[0]\n        ul = math.sqrt(ux*ux + uy*uy + uz*uz)\n        u = (ux/ul, uy/ul, uz/ul)\n        v = (axis[1]*u[2]-axis[2]*u[1], axis[2]*u[0]-axis[0]*u[2], axis[0]*u[1]-axis[1]*u[0])\n        h = thickness * 0.5\n        verts = []\n        for p in (p0, p1):\n            for su, sv in ((-1,-1), (1,-1), (1,1), (-1,1)):\n                verts.append((p[0]+h*(su*u[0]+sv*v[0]), p[1]+h*(su*u[1]+sv*v[1]), p[2]+h*(su*u[2]+sv*v[2])))\n        faces = [(0,3,2,1), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)]\n        self._push(material, self.base._xf(verts, (0,0,0), 0, 0, 0), faces)\n\n    def surface(self, verts, faces, material):\n        world = self.base._xf(verts, (0,0,0), 0, 0, 0)\n        self._push(material, world, faces)\n\n    def annulus(self, inner, outer, z, height, material, sides=48, loc=(0.0,0.0)):\n        n = max(8, int(sides))\n        verts = []\n        for radius, level in ((outer,z), (outer,z+height), (inner,z), (inner,z+height)):\n            verts += [(loc[0]+radius*math.cos(2*PI*i/n), loc[1]+radius*math.sin(2*PI*i/n), level) for i in range(n)]\n        faces = []\n        for i in range(n):\n            j = (i+1)%n\n            faces += [(n+i,n+j,3*n+j,3*n+i), (i,j,2*n+j,2*n+i),\n                      (i,j,n+j,n+i), (2*n+i,2*n+j,3*n+j,3*n+i)]\n        self._push(material, self.base._xf(verts, (0,0,0), 0, 0, 0), faces)\n\n    def commit(self, label):\n        made = []\n        for material, (verts, faces) in self.groups.items():\n            if not faces:\n                continue\n            name = f\"{self.base.nombre}_V49_{label}_{material}\"\n            mesh = bpy.data.meshes.new(name)\n            mesh.from_pydata(verts, [], faces)\n            mesh.update()\n            if bmesh:\n                bm = bmesh.new()\n                bm.from_mesh(mesh)\n                bmesh.ops.recalc_face_normals(bm, faces=bm.faces)\n                bm.to_mesh(mesh)\n                bm.free()\n            obj = bpy.data.objects.new(name, mesh)\n            obj.data.materials.append(self.base.mat(material))\n            self.base.coll.objects.link(obj)\n            made.append(obj)\n        return made\n\n\ndef _rot2(x, y, angle):\n    c, s = math.cos(angle), math.sin(angle)\n    return (x*c-y*s, x*s+y*c)\n\n\n# --------------------------------------------------------------------------\n# BOSQUE ESPECTRAL V49: barco fantasma completo, mansión gótica y cripta viva\n# --------------------------------------------------------------------------\nPAL.update({\n    \"plata\": (\"#c9d4e8\", 0.25, 1), \"amatista\": (\"#9f63e8\", 1.8, 1),\n    \"fantasma\": (\"#d5faff\", 1.2, 0.66), \"menta\": (\"#8dffd4\", 1.4, 1),\n    \"madera_clara\": (\"#8a789e\", 0.1, 1), \"obsidiana\": (\"#25213a\", 0.1, 1),\n    \"oro_viejo\": (\"#b79a62\", 0.35, 1),\n})\n\n\ndef mejorar_bosque_espectral_v50(b):\n    # La altura base G está definida localmente en isla_bosque_espectral();\n    # se vuelve a declarar aquí porque esta mejora se ejecuta después de esa función.\n    G = 1.5\n    d = _DetailBatch(b)\n\n    # Velas fantasmales grandes, rasgadas y trianguladas: ahora la silueta se lee a distancia.\n    sails = [\n        (-49, -10, 23, 18, 14), (-4, -5, 31, 23, 18),\n        (43, 7, 27, 21, 17), (56, 9, 22, 16, 13)\n    ]\n    for index,(my,mast_x,height,width,base_z) in enumerate(sails):\n        mast_y=my\n        d.beam((mast_x,mast_y,G),(mast_x,mast_y,G+base_z+height+2),0.72,\"madera_clara\")\n        d.beam((mast_x-width*0.62,mast_y,G+base_z+height*0.2),\n               (mast_x+width*0.62,mast_y,G+base_z+height*0.2),0.42,\"plata\")\n        # Paño irregular con borde dentado, compuesto por triangulos para dar volumen visual.\n        verts=[\n            (mast_x-width*0.58,mast_y+0.10,G+base_z+height*0.18),\n            (mast_x-width*0.46,mast_y+0.10,G+base_z+height*0.78),\n            (mast_x-1.0,mast_y+0.10,G+base_z+height),\n            (mast_x+width*0.38,mast_y+0.10,G+base_z+height*0.83),\n            (mast_x+width*0.58,mast_y+0.10,G+base_z+height*0.18),\n            (mast_x+width*0.31,mast_y+0.10,G+base_z+height*0.27),\n            (mast_x+width*0.08,mast_y+0.10,G+base_z+height*0.13),\n            (mast_x-width*0.18,mast_y+0.10,G+base_z+height*0.25),\n            (mast_x-width*0.36,mast_y+0.10,G+base_z+height*0.10)\n        ]\n        faces=[(0,1,2),(0,2,7),(7,2,3),(7,3,6),(6,3,4),(6,4,5),(0,7,8)]\n        d.surface(verts,faces,\"fantasma\")\n        d.beam(verts[1],verts[2],0.16,\"menta\")\n        d.beam(verts[2],verts[3],0.16,\"menta\")\n        d.beam(verts[3],verts[4],0.16,\"menta\")\n        d.beam(verts[4],verts[5],0.13,\"fantasma\")\n\n    # Jarcia entre mastiles y borda, con crucetas y banderolas.\n    mast_points=[(-12,-58,G+24),(12,-58,G+20),(-9,44,Z2+29),(9,52,Z2+23)]\n    for i,p in enumerate(mast_points):\n        d.beam(p,(-semiancho(p[1])+3,p[1]-7,G+1.5),0.18,\"plata\")\n        d.beam(p,(semiancho(p[1])-3,p[1]-7,G+1.5),0.18,\"plata\")\n        d.beam((p[0]-7,p[1],p[2]*0.72),(p[0]+7,p[1],p[2]*0.72),0.35,\"madera_clara\")\n        d.beam((p[0],p[1],p[2]),(p[0]+(1 if i%2 else -1)*5,p[1]+5,p[2]+4),0.15,\"fantasma\")\n        fx,fy=p[0],p[1]\n        d.box(0.3,0.3,5,(fx,fy,p[2]+1),\"plata\")\n        d.surface([(fx,fy,p[2]+4),(fx+4,fy,p[2]+3),(fx,fy,p[2]+1)],\n                  [(0,1,2)],\"amatista\")\n\n    # Planchas longitudinales, refuerzos de quilla y costillas bajo el casco.\n    d.beam((0,-70,-7),(0,72,-7),2.2,\"obsidiana\")\n    for y in range(-60,67,8):\n        half=semiancho(y)*0.82\n        d.beam((-half,y,-6),(0,y,-12),0.82,\"madera_clara\")\n        d.beam((0,y,-12),(half,y,-6),0.82,\"madera_clara\")\n        d.beam((-half,y,-5),(half,y,-5),0.42,\"plata\")\n    for side in (-1,1):\n        for y in range(-58,61,6):\n            half=semiancho(y)\n            x=side*(half-1.2)\n            d.box(0.3,1.6,0.7,(x,y,-0.4),\"plata\")\n            d.cyl(0.42,0.42,0.35,(side*(half-1.15),y,-1.2),\"menta\",10,ry=PI/2)\n            # Barandilla superior de la borda.\n            d.cyl(0.16,0.16,1.9,(side*(half-1.5),y,G),\"oro_viejo\",6)\n        for y in range(-54,58,8):\n            x=side*(semiancho(y)-1.5)\n            d.beam((x,y,G+2.0),(side*(semiancho(y+8)-1.5),y+8,G+2.0),0.24,\"plata\")\n\n    # Costados blindados con franjas, escudos, ojos de buey y remaches.\n    for side in (-1,1):\n        for y in range(-60,61,4):\n            hw=semiancho(y)\n            x=side*(hw*0.91)\n            d.box(0.45,2.0,1.1,(x,y,-2.8),\"obsidiana\",rz=-side*0.08)\n            if y%8==0:\n                d.cyl(0.35,0.35,0.25,(side*(hw*0.92),y,-2.2),\"amatista\",8,ry=PI/2)\n        for y in (-48,-24,0,24,48):\n            hw=semiancho(y)\n            d.surface([(side*(hw-2),y-3,-1),(side*(hw-2),y+3,-1),\n                       (side*(hw-5),y,-6)],[(0,1,2)],\"madera_clara\")\n\n    # Cubiertas de tablones, lineas de laton y señales luminosas en el eje central.\n    for y in range(-54,58,4):\n        half=max(2.0,semiancho(y)*0.68)\n        d.beam((-half,y,G+0.10),(half,y,G+0.10),0.16,\"madera_clara\")\n    for y in (-48,-30,-12,6,24,42):\n        d.annulus(1.1,1.35,G+0.18,0.11,\"amatista\",24,loc=(0,y))\n        for side in (-1,1):\n            x,y2=_rot2(side*3.8,y,0)\n            d.cyl(0.32,0.22,2.8,(x,y2,G+0.2),\"menta\",8)\n\n    # Portal de popa y timon naval: transforma la entrada en una puerta reconocible.\n    d.beam((-14,-67,G+1),(0,-67,G+23),1.2,\"hueso\")\n    d.beam((14,-67,G+1),(0,-67,G+23),1.2,\"hueso\")\n    d.beam((-14,-67,G+1),(14,-67,G+1),1.0,\"plata\")\n    d.annulus(5.0,6.0,G+20.0,0.5,\"amatista\",32,loc=(0,-67))\n    d.cyl(1.6,1.2,2.0,(0,-74,G+1),\"oro_viejo\",12)\n    d.annulus(3.1,3.7,G+2.0,0.2,\"plata\",24,loc=(0,-54))\n    # Timon decorativo sobre el alcazar de popa.\n    d.cyl(0.45,0.45,2.0,(0,-54,G+8),\"oro_viejo\",10,rx=PI/2)\n    for k in range(8):\n        a=2*PI*k/8\n        d.beam((0,-54,G+9),(2.8*math.cos(a),-54,G+9+2.8*math.sin(a)),0.24,\"madera_clara\")\n        d.cyl(0.22,0.22,0.45,(2.8*math.cos(a),-54,G+9+2.8*math.sin(a)),\"oro_viejo\",6)\n\n    # Mansión: basamento, molduras, ventanas profundas, balcones y pináculos.\n    mansion_y=26\n    d.box(34,1.0,1.2,(0,15,G+Z2+0.2),\"plata\")\n    d.box(34,1.0,1.2,(0,37,G+Z2+0.2),\"plata\")\n    for side in (-1,1):\n        d.beam((side*16,15,G+Z2),(side*16,37,G+Z2),0.7,\"plata\")\n        for y in (18,24,30,36):\n            d.box(0.6,0.7,13,(side*15.2,y,Z2+G),\"oro_viejo\")\n        # balcon corrido en alas laterales\n        d.beam((side*12,13,G+Z2+8),(side*32,13,G+Z2+8),0.42,\"plata\")\n        for x in range(14,32,3):\n            d.cyl(0.16,0.16,1.6,(side*x,13,G+Z2+8),\"oro_viejo\",6)\n        d.beam((side*12,13,G+Z2+9.6),(side*32,13,G+Z2+9.6),0.28,\"plata\")\n        for x in (side*22,side*28):\n            d.cyl(0.45,0.25,3.5,(x,26,Z2+G+16),\"amatista\",8)\n            d.cyl(0.8,0.0,2.2,(x,26,Z2+G+19.5),\"hueso\",8)\n    # Rejas de ventanas y marcos luminosos en la fachada frontal.\n    for x in (-12,-6,6,12):\n        for z in (4,9):\n            d.box(2.5,0.5,3.8,(x,14.7,Z2+z),\"obsidiana\")\n            d.box(1.7,0.22,2.8,(x,14.35,Z2+z+0.4),\"vent_p\" if z==4 else \"vent_v\")\n            d.beam((x-1.3,14.1,Z2+z),(x+1.3,14.1,Z2+z),0.22,\"plata\")\n            d.beam((x,14.1,Z2+z-1.8),(x,14.1,Z2+z+1.8),0.18,\"plata\")\n    # Escalinata principal y arco de entrada.\n    for i in range(7):\n        d.box(12+i*1.1,2.0,0.55,(0,10-i*1.8,G+Z2+i*0.52),\"piedra\")\n    d.beam((-7,13,G+Z2),( -7,13,G+Z2+12),0.9,\"hueso\")\n    d.beam((7,13,G+Z2),(7,13,G+Z2+12),0.9,\"hueso\")\n    d.beam((-7,13,G+Z2+12),(7,13,G+Z2+12),0.9,\"hueso\")\n    d.annulus(2.0,2.7,G+Z2+9.6,0.2,\"amatista\",24,loc=(0,13))\n\n    # Cripta de proa: arco de hueso, colmillos y puerta rúnica dentro de la calavera.\n    d.beam((-11,67,Z2+1),(0,74,Z2+15),1.3,\"hueso\")\n    d.beam((11,67,Z2+1),(0,74,Z2+15),1.3,\"hueso\")\n    d.beam((-11,67,Z2+1),(11,67,Z2+1),1.1,\"plata\")\n    d.annulus(3.8,4.5,Z2+1,0.45,\"amatista\",32,loc=(0,72))\n    for x in (-4,-2,0,2,4):\n        length=5.0 if x==0 else 3.5\n        d.cyl(0.8,0.0,length,(x,70.6,Z2+1),\"hueso\",5,ry=(0.12 if x>0 else -0.12))\n    d.box(6.5,0.55,8,(0,72.0,Z2+1),\"obsidiana\")\n    d.box(4.5,0.25,5.7,(0,71.6,Z2+2),\"amatista\")\n    for side in (-1,1):\n        d.cyl(1.0,0.0,7.0,(side*7.5,66,Z2+2),\"hueso\",6,ry=-side*0.45)\n        d.cyl(0.55,0.0,4.5,(side*3.1,73,Z2+1),\"menta\",6)\n\n    # Cementerios: mausoleos, obeliscos y faroles verdosos.\n    for side in (-1,1):\n        for row in range(3):\n            for col in range(2):\n                x=side*(25+col*8)\n                y=-10+row*7\n                d.box(3.6,3.2,2.0,(x,y,Z1),\"madera_clara\")\n                d.box(4.2,3.8,0.6,(x,y,Z1+2.0),\"plata\")\n                d.cyl(1.25,0.0,2.3,(x,y,Z1+2.6),\"piedra\",6)\n                d.annulus(0.8,1.05,Z1+4.5,0.15,\"amatista\",16,loc=(x,y))\n        for y in (-14,4):\n            d.cyl(0.55,0.35,5.5,(side*39,y,Z1),\"plata\",8)\n            d.cyl(1.0,0.0,2.0,(side*39,y,Z1+5.5),\"amatista\",6)\n            d.box(1.2,1.2,1.6,(side*39,y,Z1+10),\"menta\")\n\n    # V50: no se generan islotes ni estructuras suspendidas alrededor del barco.\n    # Estelas de luz y boyas fantasma alrededor de la isla.\n    for k in range(24):\n        a=2*PI*k/24\n        r=91+(k%3)*3\n        x,y=r*math.cos(a),r*math.sin(a)\n        d.cyl(0.55,0.32,2.6,(x,y,1.2),\"amatista\",7)\n        d.cyl(0.3,0.3,1.4,(x,y,3.8),\"menta\",7)\n    d.commit(\"ESPECTRAL\")\n    # Ajuste compatible con Blender 4.2+/5.x para transparencias de velas.\n    ghost_material=b.mat(\"fantasma\")\n    if hasattr(ghost_material,\"surface_render_method\"):\n        try:\n            ghost_material.surface_render_method=\"DITHERED\"\n        except Exception:\n            pass\n    return b\n\n\n\nif __name__ == \"__main__\":\n    _base = isla_bosque_espectral()\n    mejorar_bosque_espectral_v50(_base)\n    print(\"Bosque Espectral v50 creada sin mini-islas flotantes.\")\n"
_V46_EMBEDDED_MODULES = {}


def v46_embed_map(kind, seed, label, source, builder_name, improve_name):
    ns = _V46_EMBEDDED_MODULES.get(kind)
    if ns is None:
        ns = {"__name__": f"_hub_isla_v46_{kind}"}
        exec(compile(source, f"<{kind}_embedded>", "exec"), ns, ns)
        _V46_EMBEDDED_MODULES[kind] = ns

    # Escala 5.0: Brava alcanza unos 420 studs de radio; el barco-fantasma
    # conserva su silueta larga y queda dentro de la envolvente del anillo.
    ns["CENTRO"] = (0.000001, 0.0)
    ns["HUB"] = (0.0, 0.0)
    ns["ESCALA"] = 5.0
    ns["_HUB_SEED"] = int(seed)

    base = ns[builder_name]()
    ns[improve_name](base)

    source_collection = base.coll
    root = group(f"Isla_{label}", (0.0,0.0,0.0))
    transferred = 0
    for obj in list(source_collection.objects):
        source_collection.objects.unlink(obj)
        _target[0].objects.link(obj)
        transferred += 1
    bpy.data.collections.remove(source_collection)
    print(f"[v46] {label}: mapa independiente integrado ({transferred} objetos transferidos)")
    return root


def v46_enies_lobby_island(seed):
    return v46_embed_map(
        "enies", seed, "Enies_Lobby", V46_ENIES_SOURCE,
        "isla_astilleros_brava", "mejorar_astilleros_brava_v49"
    )


def v46_thriller_park_island(seed):
    return v46_embed_map(
        "thriller", seed, "Triller_Park", V46_THRILLER_SOURCE,
        "isla_bosque_espectral", "mejorar_bosque_espectral_v50"
    )


# ==========================================================================
# Arabasta, Enies Lobby, Thriller Park y Marineford permanecen como en v46.
# ==========================================================================

def v47_sky_spire(root, name, x, y, height, base_z=0.0, stone=V45_CLOUD,
                  trim=V45_SKY_GOLD, accent=V45_SKY_BLUE, seed=0):
    """Hito celeste escalonado con contrafuertes, balcon anular y aguja."""
    cyl(f"{name}_Basamento", 13, 5, (x,y,base_z+2.5), V45_CLOUD_SHADE, root, verts=12)
    cyl(f"{name}_Tambor", 9.2, height*0.52, (x,y,base_z+5+height*0.26),
        stone, root, verts=12)
    for z in (base_z+7, base_z+height*0.34, base_z+height*0.55):
        torus(f"{name}_Aro{int(z)}", 10.1, 0.9, (x,y,z), trim, root, ns=24, nm=6)
    for k in range(8):
        a=2*math.pi*k/8
        px,py=x+math.cos(a)*9.1,y+math.sin(a)*9.1
        box(f"{name}_Contrafuerte{k}",(2.2,3.0,height*0.36),
            (px,py,base_z+height*0.30),V45_CLOUD_SHADE,root,rot=(0,0,a),bevel=0.0)
        ball(f"{name}_Luz{k}",1.25,
             (x+math.cos(a)*11.5,y+math.sin(a)*11.5,base_z+height*0.58),
             accent,root,glow=0.85)
    cyl(f"{name}_Cornisa",13.5,2.4,(x,y,base_z+height*0.56),trim,root,verts=16)
    cone(f"{name}_Aguja",8.5,0,height*0.48,
         (x,y,base_z+height*0.56+height*0.24),accent,root,verts=8)
    ball(f"{name}_Orbe",2.5,(x,y,base_z+height*1.08),trim,root,glow=1.1)
    return (x,y,base_z+height*1.08)


def v47_sky_arch(root, name, x, y, width, height, yaw=0.0,
                 stone=V45_CLOUD, trim=V45_SKY_GOLD, crest=V45_SKY_BLUE):
    """Arco ceremonial de nubes, con pilares dobles, capiteles y remate solar."""
    g=sgroup(root,name,(x,y,0),yaw)
    for side in (-1,1):
        xx=side*width*0.5
        box(f"{name}_Pie{side}",(15,18,4),(xx,0,2),trim,g,bevel=0.0)
        cyl(f"{name}_Pilar{side}",5.3,height-11,(xx,0,(height-11)*0.5+4),
            stone,g,verts=12)
        torus(f"{name}_Collar{side}",6.0,1.0,(xx,0,height-8),trim,g,ns=20,nm=6)
        cyl(f"{name}_Capitel{side}",8.2,3.0,(xx,0,height-5),stone,g,verts=12)
        cone(f"{name}_Pinaculo{side}",4.0,0,8,(xx,0,height+1),crest,g,verts=6)
    box(f"{name}_Dintel",(width+8,8,7),(0,0,height),stone,g,bevel=0.0)
    box(f"{name}_Friso",(width+11,9,1.6),(0,0,height-3.6),trim,g,bevel=0.0)
    torus(f"{name}_SelloAro",5.5,1.0,(0,-0.5,height+5),trim,g,ns=28,nm=7)
    star(f"{name}_Sello",4.2,1.0,(0,-1.0,height+5.4),crest,g)
    return g


# ---- Fuente de Skypiea V24 (embebida, sin efectos globales) ----
V48_SKYPIEA_SOURCE = r'''# -*- coding: utf-8 -*-
"""
SKYPIEA V24 - Isla del Cielo inspirada en Skypiea (One Piece)
Blender 4.x / 5.x | 1 unidad = 1 stud

Novedades V24 (sobre V23):
- Cada isla tiene funcion de juego: zonas con nivel, NPCs con mision, tiendas,
  guardados, teleports, spawns de mobs, nodos de recurso, jefes y rutas.
- Exporta skypiea_v24_zonas.json (zonas, puntos y eventos de trueno) para Roblox.
- Tormenta: preaviso, rayo ramificado con halo, impacto en el punto de caida,
  destello en cielo/nubes/isla y trueno retardado (sincronizado en el JSON).
- Mar de nubes menos blanco quemado (menos emision y sol mas suave).

Novedades V24 (sobre V24):
- Eliminados: arcoiris de fondo e islotes flotantes decorativos.
- Paleta mas saturada y viva, subsurface en nubes/hojas/hierba, vista Standard.
- Tormenta: rayos ramificados con halo, destello que ilumina cielo, nubes e isla.
- Viewport en modo Material Preview (ver colores reales sin pulsar Z).

Novedades V24 (sobre V21):
- Puerta del Cielo detras de Ruinas (mismo eje), no al costado.
- Selva sin agua: claro central con altar y faroles, marcado como zona de caza.
- Upper Yard: el estanque es un lago, sin arroyo ni cascada; las casas se
  sustituyen por estaciones de utilidad (toldo + POI) en cada avenida.
- Campana: faro en lo alto del campanario (POI).
- Tormenta: rayos animados (objetos con keyframes de visibilidad) y destello
  de luz sincronizado. Timeline de 240 frames a 24 fps.

Novedades respecto a V20:
- Mar de nubes suave y blanco (sin relieve arrugado) con cumulos, torres de nube al horizonte.
- Zocalos de nube finos y en capas bajo cada isla (ya no cubren la isla).
- Hitos iconicos:
    * Gran Judia (Giant Jack): enredadera retorcida que atraviesa el mar y sube al cielo.
    * Corriente Ascendente (Knock Up Stream): columna espiral de agua y nube.
    * Isla Puerta del Cielo: Heaven's Gate con alas, arco y escalinata, unida a Ruinas.
    * Campana de oro de Shandora sobre el zigurat, con muralla en ruinas.
    * Conchas-Dial (conchas espirales) como estatuas y remates.
    * Casas-cupula, setas-casa y molinos de viento.
    * Cascadas que caen desde el borde de las islas hasta el mar de nubes.
    * Playa de arena con palmeras (Angel Beach) en el Upper Yard.
    * Raices del Arbol Sagrado, tormenta en cumulonimbos con rayos.
- Islotes flotantes decorativos alrededor del mapa.
- Vista del viewport limpia (sin cavity ni sombras que ensucian las nubes).

Uso: Blender > Scripting > Open > skypiea_v24.py > Run Script.
Solo borra la coleccion "Skypiea_V24" anterior.
Consejo: para ver colores brillantes pulsa Z > Material Preview en el viewport.
"""

import bpy
import bmesh
import random
from math import sin, cos, sqrt, pi, radians, atan2, exp, hypot
from mathutils import Vector, Matrix

SEED = int(_HUB_SEED)
random.seed(SEED)
TAU = 2.0 * pi
VERSION = "V24"
ROOT_NAME = "Skypiea_V24"
DIST = 560.0          # distancia del centro a cada isla exterior
SEA_Z = -44.0         # base de los pilares (dentro del mar de nubes)

VINE_XY = (-470.0, 470.0)     # Gran Judia
KNOCK_XY = (-650.0, -390.0)   # Corriente Ascendente

# -----------------------------------------------------------------------------
# LIMPIEZA CONTROLADA
# -----------------------------------------------------------------------------
def _remove_tree(col):
    for child in list(col.children):
        _remove_tree(child)
    for ob in list(col.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.collections.remove(col)


root = bpy.data.collections.new(ROOT_NAME)
bpy.context.scene.collection.children.link(root)


def sub_col(name):
    c = bpy.data.collections.new(name)
    root.children.link(c)
    return c


COL = {
    "nubes":      sub_col("01_Mar_de_Nubes"),
    "upper":      sub_col("02_Upper_Yard"),
    "Ruinas":     sub_col("03_Isla_Ruinas"),
    "Selva":      sub_col("04_Isla_Selva"),
    "Campana":    sub_col("05_Isla_Campana"),
    "Tormenta":   sub_col("06_Isla_Tormenta"),
    "Puerta":     sub_col("07_Isla_Puerta_del_Cielo"),
    "puentes":    sub_col("08_Puentes"),
    "hitos":      sub_col("09_Hitos_y_Islotes"),
    "cielo":      sub_col("10_Cielo_y_Arcoiris"),
    "marcadores": sub_col("11_Marcadores_Roblox"),
}

# -----------------------------------------------------------------------------
# MATERIALES
# -----------------------------------------------------------------------------
def make_mat(name, rgb, rough=0.8, metal=0.0, emit=0.0):
    m = bpy.data.materials.get("V24_" + name) or bpy.data.materials.new("V24_" + name)
    m.use_nodes = True
    m.diffuse_color = (rgb[0], rgb[1], rgb[2], 1.0)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
    try:
        bsdf.inputs["Subsurface Weight"].default_value = (
            0.25 if name.startswith(("puff", "leaf", "grass", "vine")) else 0.0)
    except KeyError:
        pass
        if emit > 0.0:
            bsdf.inputs["Emission Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
            bsdf.inputs["Emission Strength"].default_value = emit
    return m


_MATS = [
    ("sea",         (0.86, 0.96, 1.00), 0.90, 0.0, 0.0),
    ("sea_shade",   (0.36, 0.68, 1.00), 0.90, 0.0, 0.0),
    ("puff",        (1.00, 1.00, 1.00), 0.90, 0.0, 0.02),
    ("puff_shade",  (0.62, 0.82, 1.00), 0.90, 0.0, 0.04),
    ("storm",       (0.38, 0.40, 0.68), 0.90, 0.0, 0.0),
    ("storm_dark",  (0.18, 0.18, 0.42), 0.90, 0.0, 0.0),
    ("grass",       (0.34, 0.92, 0.30), 0.85, 0.0, 0.0),
    ("grass_light", (0.66, 1.00, 0.38), 0.85, 0.0, 0.0),
    ("grass_dark",  (0.14, 0.72, 0.30), 0.85, 0.0, 0.0),
    ("grass_storm", (0.20, 0.46, 0.44), 0.85, 0.0, 0.0),
    ("moss",        (0.24, 0.72, 0.24), 0.90, 0.0, 0.0),
    ("sand",        (1.00, 0.78, 0.40), 0.85, 0.0, 0.0),
    ("sand_light",  (1.00, 0.92, 0.58), 0.85, 0.0, 0.0),
    ("path",        (1.00, 0.84, 0.58), 0.70, 0.0, 0.0),
    ("plaza",       (1.00, 0.98, 0.93), 0.55, 0.0, 0.0),
    ("water",       (0.20, 0.82, 1.00), 0.15, 0.0, 0.60),
    ("rock",        (0.96, 0.72, 0.50), 0.85, 0.0, 0.0),
    ("rock_shade",  (0.86, 0.58, 0.50), 0.85, 0.0, 0.0),
    ("rock_dark",   (0.62, 0.50, 0.62), 0.85, 0.0, 0.0),
    ("stone_dark",  (0.36, 0.34, 0.52), 0.80, 0.0, 0.0),
    ("marble",      (1.00, 0.99, 0.96), 0.40, 0.0, 0.0),
    ("gold",        (1.00, 0.72, 0.10), 0.22, 1.0, 0.0),
    ("wood",        (0.50, 0.25, 0.12), 0.85, 0.0, 0.0),
    ("wood_light",  (0.92, 0.56, 0.26), 0.80, 0.0, 0.0),
    ("leaf",        (0.15, 0.82, 0.26), 0.75, 0.0, 0.0),
    ("leaf_light",  (0.62, 1.00, 0.30), 0.75, 0.0, 0.0),
    ("leaf_dark",   (0.05, 0.52, 0.30), 0.75, 0.0, 0.0),
    ("vine",        (0.20, 0.86, 0.26), 0.75, 0.0, 0.0),
    ("vine_dark",   (0.08, 0.52, 0.22), 0.80, 0.0, 0.0),
    ("plaster",     (1.00, 0.96, 0.88), 0.65, 0.0, 0.0),
    ("roof_red",    (1.00, 0.26, 0.30), 0.55, 0.0, 0.0),
    ("roof_teal",   (0.08, 0.82, 0.72), 0.55, 0.0, 0.0),
    ("roof_blue",   (0.20, 0.50, 1.00), 0.55, 0.0, 0.0),
    ("dome_blue",   (0.22, 0.62, 1.00), 0.45, 0.0, 0.0),
    ("dome_pink",   (1.00, 0.50, 0.82), 0.45, 0.0, 0.0),
    ("dome_gold",   (1.00, 0.82, 0.20), 0.30, 1.0, 0.0),
    ("shell_pink",  (1.00, 0.60, 0.80), 0.40, 0.0, 0.0),
    ("shell_cream", (1.00, 0.92, 0.72), 0.45, 0.0, 0.0),
    ("glow",        (0.50, 1.00, 1.00), 0.30, 0.0, 3.00),
    ("door",        (0.45, 0.22, 0.10), 0.75, 0.0, 0.0),
    ("window",      (0.40, 0.86, 1.00), 0.20, 0.0, 0.50),
    ("lamp",        (1.00, 0.86, 0.40), 0.30, 0.0, 4.00),
    ("cloth_red",   (1.00, 0.20, 0.30), 0.85, 0.0, 0.0),
    ("cloth_blue",  (0.20, 0.50, 1.00), 0.85, 0.0, 0.0),
    ("cloth_cream", (1.00, 0.92, 0.60), 0.85, 0.0, 0.0),
    ("lightning",   (1.00, 0.97, 0.62), 0.30, 0.0, 12.0),
    ("halo",        (0.60, 0.86, 1.00), 0.30, 0.0, 5.00),
]
MAT = {k: make_mat(k, c, r, m, e) for k, c, r, m, e in _MATS}

SMOOTH = {"sea", "sea_shade", "puff", "puff_shade", "storm", "storm_dark",
          "leaf", "leaf_light", "leaf_dark", "water", "lamp", "vine", "vine_dark",
          "dome_blue", "dome_pink", "dome_gold", "shell_pink", "shell_cream", "glow"}

# -----------------------------------------------------------------------------
# PRIMITIVAS
# -----------------------------------------------------------------------------
BM = {}


def bm_for(key, col):
    k = (key, col.name)
    if k not in BM:
        BM[k] = (bmesh.new(), col)
    return BM[k][0]


def finalize(bm, name, col, materials, smooth=True):
    """smooth: True/False, o un entero N = suavizar solo las caras con material < N."""
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new("V24_" + name)
    bm.to_mesh(me)
    bm.free()
    for m in materials:
        me.materials.append(m)
    if smooth is True:
        limit = len(materials)
    elif smooth is False:
        limit = 0
    else:
        limit = smooth
    for p in me.polygons:
        p.use_smooth = p.material_index < limit
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob


def blob(key, col, c, r, sx=1.0, sy=1.0, sz=0.7, sub=2, jit=0.05):
    bm = bm_for(key, col)
    M = Matrix.Translation(Vector(c)) @ Matrix.Diagonal((sx * r, sy * r, sz * r, 1.0))
    res = bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0, matrix=M)
    if jit > 0.0:
        for v in res["verts"]:
            v.co += Vector((random.uniform(-1, 1), random.uniform(-1, 1),
                            random.uniform(-1, 1))) * (r * jit)


def cyl(key, col, c, r1, r2, h, seg=10, rz=0.0, ry=0.0):
    bm = bm_for(key, col)
    M = Matrix.Translation(Vector(c)) @ Matrix.Rotation(rz, 4, "Z")
    if ry:
        M = M @ Matrix.Rotation(ry, 4, "Y")
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg,
                          radius1=r1, radius2=r2, depth=h, matrix=M)


def box(key, col, c, sx, sy, sz, rz=0.0):
    bm = bm_for(key, col)
    M = (Matrix.Translation(Vector(c)) @ Matrix.Rotation(rz, 4, "Z")
         @ Matrix.Diagonal((sx, sy, sz, 1.0)))
    bmesh.ops.create_cube(bm, size=1.0, matrix=M)


def xbox(key, col, c, sx, sy, sz, R3):
    """Caja con rotacion completa (matriz 3x3)."""
    bm = bm_for(key, col)
    M = Matrix.Translation(Vector(c)) @ R3.to_4x4() @ Matrix.Diagonal((sx, sy, sz, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=M)


def tube(key, col, pts, radius, sides=6):
    bm = bm_for(key, col)
    n = len(pts)
    rings = []
    for i in range(n):
        p = Vector(pts[i])
        a = Vector(pts[max(i - 1, 0)])
        b = Vector(pts[min(i + 1, n - 1)])
        T = (b - a).normalized()
        ref = Vector((0, 0, 1)) if abs(T.z) < 0.9 else Vector((1, 0, 0))
        side = T.cross(ref).normalized()
        up = side.cross(T).normalized()
        ring = []
        for k in range(sides):
            ang = TAU * k / sides
            ring.append(bm.verts.new(p + side * (cos(ang) * radius) + up * (sin(ang) * radius)))
        rings.append(ring)
    for i in range(n - 1):
        for k in range(sides):
            k1 = (k + 1) % sides
            bm.faces.new((rings[i][k], rings[i][k1], rings[i + 1][k1], rings[i + 1][k]))


def tube_var(key, col, pts, radii, sides=6, caps=True):
    """Tubo de radio variable con marco transportado (sin giros bruscos) y tapas."""
    bm = bm_for(key, col)
    n = len(pts)
    rings = []
    side = None
    for i in range(n):
        p = Vector(pts[i])
        a = Vector(pts[max(i - 1, 0)])
        b = Vector(pts[min(i + 1, n - 1)])
        T = b - a
        if T.length < 1e-6:
            T = Vector((0.0, 0.0, 1.0))
        T = T.normalized()
        if side is None:
            ref = Vector((0, 0, 1)) if abs(T.z) < 0.9 else Vector((1, 0, 0))
            side = T.cross(ref)
        else:
            side = side - T * side.dot(T)
        if side.length < 1e-6:
            side = T.cross(Vector((0, 0, 1)) if abs(T.z) < 0.9 else Vector((1, 0, 0)))
        side = side.normalized()
        up = side.cross(T).normalized()
        r = radii[i]
        ring = []
        for k in range(sides):
            ang = TAU * k / sides
            ring.append(bm.verts.new(p + side * (cos(ang) * r) + up * (sin(ang) * r)))
        rings.append(ring)
    for i in range(n - 1):
        for k in range(sides):
            k1 = (k + 1) % sides
            bm.faces.new((rings[i][k], rings[i][k1], rings[i + 1][k1], rings[i + 1][k]))
    if caps:
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[-1])


def lathe(key, col, c, profile, seg=16, s=1.0):
    """Superficie de revolucion: profile = [(radio, altura), ...] de abajo hacia arriba."""
    bm = bm_for(key, col)
    rings = []
    for (r, zz) in profile:
        if r <= 1e-6:
            rings.append(bm.verts.new((c[0], c[1], c[2] + zz * s)))
        else:
            rings.append([bm.verts.new((c[0] + r * s * cos(TAU * k / seg),
                                        c[1] + r * s * sin(TAU * k / seg),
                                        c[2] + zz * s)) for k in range(seg)])
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(seg):
            k1 = (k + 1) % seg
            if isinstance(a, list) and isinstance(b, list):
                bm.faces.new((a[k], a[k1], b[k1], b[k]))
            elif isinstance(a, list):
                bm.faces.new((a[k], a[k1], b))
            elif isinstance(b, list):
                bm.faces.new((a, b[k1], b[k]))
    if isinstance(rings[0], list):
        bm.faces.new(rings[0][::-1])
    if isinstance(rings[-1], list):
        bm.faces.new(rings[-1])


def gable_roof(key, col, c, w, d, hr, rz, over=1.6):
    """Tejado a dos aguas: la cumbrera corre a lo largo del eje local X."""
    bm = bm_for(key, col)
    W, D = w / 2 + over, d / 2 + over
    loc = [(-W, -D, 0), (W, -D, 0), (W, D, 0), (-W, D, 0), (-W, 0, hr), (W, 0, hr)]
    rot = Matrix.Rotation(rz, 4, "Z")
    vs = [bm.verts.new(Vector(c) + (rot @ Vector(p))) for p in loc]
    bm.faces.new((vs[0], vs[1], vs[5], vs[4]))
    bm.faces.new((vs[2], vs[3], vs[4], vs[5]))
    bm.faces.new((vs[1], vs[2], vs[5]))
    bm.faces.new((vs[3], vs[0], vs[4]))
    bm.faces.new((vs[0], vs[3], vs[2], vs[1]))


def seg_dist(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    wx, wy = px - ax, py - ay
    L2 = vx * vx + vy * vy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, (wx * vx + wy * vy) / L2))
    return hypot(px - (ax + t * vx), py - (ay + t * vy))


def ang_dist(a, b):
    d = (a - b) % TAU
    return min(d, TAU - d)


# -----------------------------------------------------------------------------
# DISEÑO DE LA RED: posiciones, alturas y puertas de puente
# -----------------------------------------------------------------------------
SPEC = {"UpperYard": dict(cx=0.0, cy=0.0, z=170.0, R=260.0)}
for _n, _ang, _z, _R in [("Ruinas", 0.0, 135.0, 150.0), ("Selva", 90.0, 70.0, 140.0),
                         ("Campana", 180.0, 100.0, 145.0), ("Tormenta", 270.0, 40.0, 125.0)]:
    SPEC[_n] = dict(cx=DIST * cos(radians(_ang)), cy=DIST * sin(radians(_ang)), z=_z, R=_R)
SPEC["Puerta"] = dict(cx=DIST + 330.0, cy=0.0, z=96.0, R=80.0)  # V24: detras de Ruinas

RING = ["Ruinas", "Selva", "Campana", "Tormenta"]
BRIDGES = ([("UpperYard", n) for n in RING]
           + [(RING[i], RING[(i + 1) % 4]) for i in range(4)]
           + [("Ruinas", "Puerta")])

LAND = {n: [] for n in SPEC}
for _a, _b in BRIDGES:
    A, B = SPEC[_a], SPEC[_b]
    dx, dy = B["cx"] - A["cx"], B["cy"] - A["cy"]
    L = hypot(dx, dy)
    ux, uy = dx / L, dy / L
    LAND[_a].append(dict(x=A["cx"] + ux * A["R"] * 0.88, y=A["cy"] + uy * A["R"] * 0.88,
                         ux=ux, uy=uy, other=_b))
    LAND[_b].append(dict(x=B["cx"] - ux * B["R"] * 0.88, y=B["cy"] - uy * B["R"] * 0.88,
                         ux=-ux, uy=-uy, other=_a))

# -----------------------------------------------------------------------------
# TERRENO CON MATERIALES PINTADOS
# Ranuras: 0 base, 1 variante, 2 borde, 3 camino, 4 plaza, 5 agua, 6 musgo, 7 extra
# -----------------------------------------------------------------------------
def make_paint(S, roads=(), plazas=(), waters=(), streams=(), ring_roads=(), fringe=1, beach=None):
    cx, cy = S["cx"], S["cy"]

    def paint(x, y, t):
        for (px, py, r) in plazas:
            if (x - px) ** 2 + (y - py) ** 2 < r * r:
                return 4
        for (px, py, r) in waters:
            if (x - px) ** 2 + (y - py) ** 2 < r * r:
                return 5
        for (ax, ay, bx, by, w) in streams:
            if seg_dist(x, y, ax, ay, bx, by) < w * 0.5:
                return 5
        d = hypot(x - cx, y - cy)
        for (rr, w) in ring_roads:
            if abs(d - rr) < w * 0.5:
                return 3
        for (ax, ay, bx, by, w) in roads:
            if seg_dist(x, y, ax, ay, bx, by) < w * 0.5:
                return 3
        if beach and t > beach[2]:
            if ang_dist(atan2(y - cy, x - cx) % TAU, radians(beach[0])) < radians(beach[1]):
                return beach[3]
        if t > 0.955:
            return fringe
        n = sin(x * 0.031 + 1.1) * cos(y * 0.027) + 0.6 * sin(x * 0.07 + y * 0.05)
        if n > 0.55:
            return 1
        if n < -1.0:
            return 6
        return 0
    return paint


ISLAND = {}


def make_island(name, col, dome, rings, seg, hang, slot_keys, paint):
    S = SPEC[name]
    cx, cy, z, R = S["cx"], S["cy"], S["z"], S["R"]
    ph = [random.uniform(0.0, TAU) for _ in range(5)]

    def shape(a):
        return (1.0 + 0.05 * sin(3 * a + ph[0]) + 0.035 * sin(5 * a + ph[1])
                + 0.02 * sin(9 * a + ph[2]))

    def top(x, y):
        d = min(hypot(x - cx, y - cy) / R, 1.0)
        return (z + R * dome * (1.0 - d * d)
                + R * 0.006 * sin(x * 0.05 + ph[3]) * cos(y * 0.043 + ph[4]))

    nb = len(slot_keys)
    bm = bmesh.new()
    center = bm.verts.new((cx, cy, top(cx, cy)))
    rows, xy = [], []
    for i in range(1, rings + 1):
        t = i / rings
        row, rxy = [], []
        for j in range(seg):
            a = TAU * j / seg
            rr = R * t * shape(a)
            x, y = cx + rr * cos(a), cy + rr * sin(a)
            row.append(bm.verts.new((x, y, top(x, y))))
            rxy.append((x, y))
        rows.append(row)
        xy.append(rxy)

    def add_top(vs, pts):
        mx = sum(p[0] for p in pts) / len(pts)
        my = sum(p[1] for p in pts) / len(pts)
        f = bm.faces.new(vs)
        f.material_index = paint(mx, my, min(hypot(mx - cx, my - cy) / R, 1.0))

    for j in range(seg):
        j1 = (j + 1) % seg
        add_top((center, rows[0][j], rows[0][j1]), [(cx, cy), xy[0][j], xy[0][j1]])
    for i in range(1, rings):
        for j in range(seg):
            j1 = (j + 1) % seg
            add_top((rows[i - 1][j], rows[i][j], rows[i][j1], rows[i - 1][j1]),
                    [xy[i - 1][j], xy[i][j], xy[i][j1], xy[i - 1][j1]])

    rim = rows[-1]

    def ring_at(f, dz, jit):
        out = []
        for j, v in enumerate(rim):
            a = TAU * j / seg
            k = f * (1.0 + 0.07 * sin(7 * a + ph[0]) + 0.05 * sin(13 * a + ph[1])) \
                * (1.0 + random.uniform(-jit, jit))
            out.append(bm.verts.new((cx + (v.co.x - cx) * k, cy + (v.co.y - cy) * k, z + dz)))
        return out

    wall = ring_at(0.985, -R * 0.10, 0.01)
    mid = ring_at(0.80, -R * 0.30 * hang, 0.04)
    low = ring_at(0.42, -R * 0.64 * hang, 0.06)
    tip = bm.verts.new((cx, cy, z - R * 1.02 * hang))
    for j in range(seg):
        j1 = (j + 1) % seg
        bm.faces.new((rim[j], rim[j1], wall[j1], wall[j])).material_index = nb
        bm.faces.new((wall[j], wall[j1], mid[j1], mid[j])).material_index = nb + 1
        bm.faces.new((mid[j], mid[j1], low[j1], low[j])).material_index = nb + 1
        bm.faces.new((low[j], low[j1], tip)).material_index = nb + 2

    mats = [MAT[k] for k in slot_keys] + [MAT["rock"], MAT["rock_shade"], MAT["rock_dark"]]
    finalize(bm, name, col, mats, smooth=nb)
    ISLAND[name] = dict(cx=cx, cy=cy, z=z, R=R, top=top, rim=lambda a: R * shape(a))


def pedestal(name):
    """Zocalo de nubes en capas, fino y bajo el borde, para que la isla siga visible."""
    I = ISLAND[name]
    R = I["R"]
    layers = [(0.98, -0.13, 0.15, 0.62), (1.06, -0.26, 0.18, 0.62),
              (0.80, -0.46, 0.23, 0.66), (0.45, -0.72, 0.29, 0.70)]
    for f, zoff, rf, szf in layers:
        r = R * rf
        n = max(8, int(TAU * R * f / (r * 1.25)))
        off = random.uniform(0.0, TAU)
        for k in range(n):
            a = off + TAU * k / n + random.uniform(-0.04, 0.04)
            rr = f * I["rim"](a)
            blob("puff", COL["nubes"],
                 (I["cx"] + rr * cos(a), I["cy"] + rr * sin(a),
                  I["z"] + R * zoff + random.uniform(-0.03, 0.03) * R),
                 r * random.uniform(0.85, 1.15), sx=1.1, sy=1.1, sz=szf, sub=2, jit=0.05)


def cloud_mass(x, y, z, spread, n=5):
    for _ in range(n):
        a = random.uniform(0.0, TAU)
        d = sqrt(random.uniform(0.0, 1.0)) * spread
        r = spread * random.uniform(0.35, 0.55)
        blob("puff", COL["nubes"], (x + d * cos(a), y + d * sin(a), z + r * random.uniform(0.0, 0.4)),
             r, sz=0.75, sub=2, jit=0.05)


def waterfall(col, name, ang, w=5.0):
    """Cascada que sale del borde de la isla y cae hasta el mar de nubes."""
    I = ISLAND[name]
    cx, cy = I["cx"], I["cy"]
    ux, uy = cos(ang), sin(ang)
    rim = I["rim"](ang)

    def pt(r, zz):
        return Vector((cx + ux * r, cy + uy * r, zz))

    r0 = rim - 4.0
    z0 = I["top"](cx + ux * r0, cy + uy * r0) + 0.4
    zend = SEA_Z + 14.0
    pts = [pt(r0 - 10.0, z0), pt(r0, z0), pt(rim + 6.0, z0 - 3.0), pt(rim + 11.0, z0 - 20.0),
           pt(rim + 13.0, z0 - 70.0), pt(rim + 14.0, z0 - 0.5 * (z0 - zend)),
           pt(rim + 15.0, zend)]
    tube("water", col, pts, w, sides=6)
    cloud_mass(cx + ux * (rim + 15.0), cy + uy * (rim + 15.0), zend + 8.0, 34.0, n=5)


# -----------------------------------------------------------------------------
# ELEMENTOS DE ARQUITECTURA Y VEGETACION
# -----------------------------------------------------------------------------
def palm(col, x, y, z, s=1.0, a=0.0):
    pts, rad = [], []
    for i in range(9):
        t = i / 8.0
        pts.append(Vector((x + cos(a) * 7 * s * t * t, y + sin(a) * 7 * s * t * t, z + 22 * s * t)))
        rad.append((1.7 - 0.7 * t) * s)
    tube_var("wood", col, pts, rad, sides=6)
    top = pts[-1]
    for k in range(7):
        b = TAU * k / 7 + a
        fp, fr = [], []
        for i in range(7):
            t = i / 6.0
            fp.append(top + Vector((cos(b) * 13 * s * t, sin(b) * 13 * s * t,
                                    4 * s * sin(pi * t * 0.8) - 6 * s * t * t)))
            fr.append((1.5 * (1.0 - t) + 0.25) * s)
        tube_var("leaf_light", col, fp, fr, sides=4)
    blob("wood", col, top + Vector((0, 0, -1.0)), 1.5 * s, sub=1, jit=0.0)


def tree(col, x, y, z, s=1.0, kind="round"):
    if kind == "palm":
        palm(col, x, y, z, s, random.uniform(0.0, TAU))
        return
    if kind == "dead":
        cyl("wood", col, (x, y, z + 7 * s), 1.6 * s, 0.8 * s, 14 * s, seg=7)
        cyl("wood", col, (x + 3 * s, y, z + 13 * s), 0.8 * s, 0.3 * s, 8 * s, seg=6, ry=0.8)
        return
    if kind == "pine":
        cyl("wood", col, (x, y, z + 4 * s), 1.2 * s, 1.0 * s, 8 * s, seg=7)
        for k, (r, h) in enumerate([(9, 12), (7, 11), (5, 10)]):
            cyl("leaf_dark", col, (x, y, z + (11 + 7 * k) * s), r * s, 0.4 * s, h * s, seg=9)
        return
    h = (24 if kind == "tall" else 16) * s
    cyl("wood", col, (x, y, z + h / 2), 2.0 * s, 1.3 * s, h, seg=8)
    blob("leaf", col, (x, y, z + h + 5 * s), 10 * s, sz=0.78, sub=1, jit=0.07)
    blob("leaf_light", col, (x + 2.5 * s, y - 2 * s, z + h + 10 * s), 7 * s, sz=0.85, sub=1, jit=0.07)
    blob("leaf", col, (x - 4.5 * s, y + 2.5 * s, z + h + 2 * s), 6.5 * s, sz=0.8, sub=1, jit=0.07)


def lamp(col, x, y, z, h=12.0):
    cyl("gold", col, (x, y, z + h / 2), 0.8, 0.8, h, seg=6)
    blob("lamp", col, (x, y, z + h + 1.5), 2.0, sz=1.0, sub=1, jit=0.0)


def shell(key, col, x, y, z, s=1.0, rz=0.0, turns=2.0):
    """Concha espiral (Dial) hecha con un tubo de radio creciente."""
    rot = Matrix.Rotation(rz, 3, "Z")
    pts, rad = [], []
    n = 44
    for i in range(n):
        t = i / (n - 1.0)
        a = TAU * turns * t
        rr = (1.5 + 9.0 * t) * s
        p = Vector((rr * cos(a), rr * sin(a), (1.0 + 7.0 * t) * s))
        pts.append(Vector((x, y, z)) + rot @ p)
        rad.append((0.7 + 5.2 * t) * s)
    tube_var(key, col, pts, rad, sides=8)


def house(col, x, y, z, w, d, h, rz, wall, roof):
    """Casa con zocalo, puerta, dos ventanas y tejado a dos aguas. Frente hacia local -Y."""
    rot = Matrix.Rotation(rz, 4, "Z")
    base = Vector((x, y, z))
    box("marble", col, base + Vector((0, 0, 0.7)), w + 1.6, d + 1.6, 1.4, rz=rz)
    box(wall, col, base + Vector((0, 0, 1.4 + h / 2)), w, d, h, rz=rz)
    gable_roof(roof, col, base + Vector((0, 0, 1.4 + h)), w, d, h * 0.55, rz)
    fy = -(d / 2 + 0.2)
    box("door", col, base + (rot @ Vector((0, fy, 1.4 + 4.0))), 4.4, 0.8, 8.0, rz=rz)
    for sx in (-w * 0.3, w * 0.3):
        box("window", col, base + (rot @ Vector((sx, fy, 1.4 + h * 0.62))), 3.6, 0.8, 3.6, rz=rz)


def dome_house(col, x, y, z, r, h, rz, wall, dome):
    """Casa redonda con cupula, estilo nube. Frente hacia local -Y."""
    rot = Matrix.Rotation(rz, 4, "Z")
    base = Vector((x, y, z))
    cyl("marble", col, base + Vector((0, 0, 0.7)), r + 1.3, r + 1.3, 1.4, seg=14)
    cyl(wall, col, base + Vector((0, 0, 1.4 + h / 2)), r, r, h, seg=14)
    top = base + Vector((0, 0, 1.4 + h))
    lathe(dome, col, top, [(r + 1.8, 0.0), (r + 2.0, 1.0), (r * 1.0, r * 0.30), (r * 0.82, r * 0.58),
                           (r * 0.55, r * 0.85), (r * 0.25, r * 1.05), (0.0, r * 1.15)], seg=14)
    cyl("gold", col, top + Vector((0, 0, r * 1.15 + 1.5)), 0.5, 0.2, 3.0, seg=6)
    blob("gold", col, top + Vector((0, 0, r * 1.15 + 3.3)), 1.0, sub=1, jit=0.0)
    box("door", col, base + (rot @ Vector((0, -(r + 0.2), 1.4 + 3.8))), 4.0, 0.8, 7.6, rz=rz)
    for th in (-0.75, 0.75):
        p = rot @ Vector(((r + 0.2) * sin(th), -(r + 0.2) * cos(th), 1.4 + h * 0.62))
        box("window", col, base + p, 3.2, 0.8, 3.2, rz=rz + th)


def mushroom(col, x, y, z, s=1.0, cap="cloth_red", rz=0.0):
    """Casa-seta con puerta y lunares."""
    rot = Matrix.Rotation(rz, 4, "Z")
    base = Vector((x, y, z))
    cyl("plaster", col, base + Vector((0, 0, 5 * s)), 3.4 * s, 2.8 * s, 10 * s, seg=10)
    lathe(cap, col, base + Vector((0, 0, 9 * s)),
          [(11 * s, 0.0), (12 * s, 1.0 * s), (10.5 * s, 4 * s), (7.5 * s, 7 * s),
           (3.5 * s, 9.2 * s), (0.0, 10 * s)], seg=14)
    for k in range(6):
        a = TAU * k / 6 + 0.4
        blob("cloth_cream", col, base + Vector((6.5 * s * cos(a), 6.5 * s * sin(a), 16.6 * s)),
             1.4 * s, sz=0.5, sub=1, jit=0.0)
    box("door", col, base + (rot @ Vector((0, -3.5 * s, 3.2 * s))), 2.6 * s, 0.8, 5.6 * s, rz=rz)
    blob("window", col, base + (rot @ Vector((2.2 * s, -3.3 * s, 7.4 * s))), 0.9 * s, sub=1, jit=0.0)


def windmill(col, x, y, z, s=1.0, rz=0.0):
    rot3 = Matrix.Rotation(rz, 3, "Z")
    cyl("marble", col, (x, y, z + 1.2 * s), 8.6 * s, 8.6 * s, 2.4 * s, seg=10)
    cyl("plaster", col, (x, y, z + 12 * s), 7.5 * s, 5.0 * s, 22 * s, seg=10)
    lathe("roof_blue", col, (x, y, z + 23 * s),
          [(7.2 * s, 0.0), (7.8 * s, 0.8 * s), (4.5 * s, 6 * s), (1.8 * s, 9.5 * s), (0.0, 11 * s)], seg=10)
    hub = Vector((x, y, z + 19 * s)) + rot3 @ Vector((0, -6.2 * s, 0))
    blob("gold", col, hub, 1.7 * s, sub=1, jit=0.0)
    box("door", col, Vector((x, y, z + 3.6 * s)) + (rot3 @ Vector((0, -7.4 * s, 0))), 3.4 * s, 0.8, 7 * s, rz=rz)
    for k in range(4):
        phi = radians(35.0 + 90.0 * k)
        d = Vector((cos(phi), 0.0, sin(phi)))
        n = Vector((-sin(phi), 0.0, cos(phi)))
        R3 = rot3 @ Matrix.Rotation(-phi, 3, "Y")
        xbox("wood_light", col, hub + rot3 @ (d * 12 * s), 24 * s, 0.8 * s, 1.6 * s, R3)
        xbox("cloth_cream", col, hub + rot3 @ (d * 14 * s + n * 2.4 * s), 16 * s, 0.4 * s, 3.4 * s, R3)


def bell_tower(col, x, y, z, s=1.0):
    cyl("marble", col, (x, y, z + 1.5 * s), 24 * s, 24 * s, 3 * s, seg=16)
    cyl("marble", col, (x, y, z + 19 * s), 12 * s, 10 * s, 32 * s, seg=12)
    cyl("gold", col, (x, y, z + 36 * s), 13 * s, 13 * s, 2 * s, seg=12)
    top = z + 37 * s
    for k in range(6):
        a = TAU * k / 6
        cyl("marble", col, (x + 9 * s * cos(a), y + 9 * s * sin(a), top + 9 * s),
            1.6 * s, 1.6 * s, 18 * s, seg=8)
    cyl("marble", col, (x, y, top + 19 * s), 12 * s, 12 * s, 2 * s, seg=12)
    cyl("gold", col, (x, y, top + 8 * s), 5 * s, 2.5 * s, 7 * s, seg=10)
    cyl("gold", col, (x, y, top + 29 * s), 13 * s, 0.8 * s, 18 * s, seg=12)
    blob("gold", col, (x, y, top + 39 * s), 2 * s, sub=1, jit=0.0)


def golden_bell(col, x, y, z, s=1.0):
    """Campana de oro de Shandora colgada de un marco de marmol."""
    for sg in (-1, 1):
        box("marble", col, (x + sg * 15.0 * s, y, z + 14.0 * s), 4.0 * s, 5.0 * s, 28.0 * s)
        box("gold", col, (x + sg * 15.0 * s, y, z + 28.6 * s), 5.0 * s, 6.0 * s, 1.4 * s)
    box("gold", col, (x, y, z + 29.5 * s), 36.0 * s, 3.4 * s, 2.6 * s)
    cyl("gold", col, (x, y, z + 26.8 * s), 1.0 * s, 1.0 * s, 4.0 * s, seg=6)
    lathe("gold", col, (x, y, z + 2.0 * s),
          [(9.8, 0.0), (9.0, 1.2), (8.2, 3.0), (7.2, 8.0), (6.0, 14.0), (4.4, 19.0),
           (2.6, 22.5), (1.2, 24.0), (0.0, 24.6)], seg=16, s=s)
    blob("gold", col, (x, y, z + 1.0 * s), 2.2 * s, sub=1, jit=0.0)


def gate(col, x, y, z, ux, uy):
    """Arco de entrada que enmarca el inicio de un puente (dirección u = hacia afuera)."""
    rz = atan2(uy, ux)
    nx, ny = -uy, ux
    for s in (-1, 1):
        px, py = x + nx * s * 11.0, y + ny * s * 11.0
        box("marble", col, (px, py, z + 11.0), 4.0, 4.0, 22.0, rz=rz)
        box("gold", col, (px, py, z + 22.6), 5.0, 5.0, 1.6, rz=rz)
    box("marble", col, (x, y, z + 24.0), 4.5, 28.0, 3.0, rz=rz)
    box("gold", col, (x, y, z + 26.0), 5.0, 28.6, 1.0, rz=rz)
    blob("gold", col, (x, y, z + 29.0), 3.0, sub=1, jit=0.0)


def heaven_gate(col, x, y, z, s=1.0, rz=0.0):
    """Puerta del Cielo: arco de marmol, alas de plumas y escalinata. Frente hacia local -Y."""
    rot3 = Matrix.Rotation(rz, 3, "Z")
    base = Vector((x, y, z))

    def P(lx, ly, lz):
        return base + rot3 @ Vector((lx * s, ly * s, lz * s))

    xbox("marble", col, P(0, 0, -2.0), 70 * s, 24 * s, 4.0 * s, rot3)
    xbox("gold", col, P(0, 0, 0.3), 71 * s, 25 * s, 0.7 * s, rot3)
    for k in range(1, 5):
        xbox("marble", col, P(0, -12 - 6 * k, -1.8 * k - 3.0), (66 - 3 * k) * s, 6.0 * s, 6.0 * s, rot3)
    for sg in (-1, 1):
        xbox("marble", col, P(sg * 26, 0, 1.5), 11 * s, 11 * s, 3.0 * s, rot3)
        xbox("marble", col, P(sg * 26, 0, 27), 7 * s, 7 * s, 54 * s, rot3)
        xbox("gold", col, P(sg * 26, 0, 55), 9 * s, 9 * s, 2.4 * s, rot3)
        xbox("gold", col, P(sg * 26, 0, 13), 8.2 * s, 8.2 * s, 1.4 * s, rot3)
        for yy in (-12, 12):
            lamp_p = P(sg * 36, yy * 0.9, 0)
            lamp(col, lamp_p.x, lamp_p.y, lamp_p.z, h=12.0 * s)
    arc = [P(26 * cos(pi - pi * i / 24.0), 0, 56 + 26 * sin(pi - pi * i / 24.0)) for i in range(25)]
    tube_var("marble", col, arc, [3.6 * s] * 25, sides=8)
    arc2 = [P(21.6 * cos(pi - pi * i / 24.0), 0, 56 + 21.6 * sin(pi - pi * i / 24.0)) for i in range(25)]
    tube_var("gold", col, arc2, [1.1 * s] * 25, sides=6)
    cp = P(0, 0, 86)
    blob("gold", col, cp, 5.0 * s, sub=1, jit=0.0)
    blob("glow", col, cp + Vector((0, 0, 7.0 * s)), 2.6 * s, sub=1, jit=0.0)
    # alas: abanico de plumas a cada lado del arco
    for sg in (-1, 1):
        pivot = (sg * 31.0, 0.0, 50.0)
        for i in range(8):
            th = radians(6.0 + i * 11.0)
            ln = 36.0 - 2.4 * i
            d = Vector((sg * cos(th), 0.0, sin(th)))
            phi = -th if sg > 0 else pi + th
            R3 = rot3 @ Matrix.Rotation(phi, 3, "Y")
            c = P(pivot[0] + d.x * ln / 2, pivot[1], pivot[2] + d.z * ln / 2 + i * 0.5)
            xbox("plaza" if i % 2 == 0 else "marble", col, c, ln * s, 0.9 * s, 4.6 * s, R3)


def colonnade(col, cx, cy, ztop, r, count, h, skip=()):
    present = []
    for k in range(count):
        a = TAU * k / count
        if any(ang_dist(a, radians(s)) < radians(10.0) for s in skip):
            present.append(None)
            continue
        x, y = cx + r * cos(a), cy + r * sin(a)
        zb = ztop(x, y)
        cyl("marble", col, (x, y, zb + h / 2), 2.6, 2.6, h, seg=10)
        cyl("gold", col, (x, y, zb + h + 0.8), 3.6, 2.4, 1.6, seg=10)
        present.append((x, y, zb))
    for k in range(count):
        p, q = present[k], present[(k + 1) % count]
        if p and q:
            mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
            ln = hypot(q[0] - p[0], q[1] - p[1])
            box("marble", col, (mx, my, (p[2] + q[2]) / 2 + h + 2.4), ln, 2.6, 2.4,
                rz=atan2(q[1] - p[1], q[0] - p[0]))


def storm_cloud(col, x, y, z, s):
    """Cumulonimbo: base oscura ancha, cuerpo gris azulado y cima clara."""
    for _ in range(4):
        a, d = random.uniform(0.0, TAU), random.uniform(0.0, 0.8) * s
        blob("storm_dark", col, (x + d * cos(a), y + d * sin(a), z - 0.15 * s),
             s * random.uniform(0.45, 0.6), sz=0.45, sub=2, jit=0.06)
    for _ in range(5):
        a, d = random.uniform(0.0, TAU), random.uniform(0.0, 0.6) * s
        blob("storm", col, (x + d * cos(a), y + d * sin(a), z + 0.15 * s),
             s * random.uniform(0.35, 0.5), sz=0.6, sub=2, jit=0.06)
    for _ in range(3):
        a, d = random.uniform(0.0, TAU), random.uniform(0.0, 0.35) * s
        blob("puff_shade", col, (x + d * cos(a), y + d * sin(a), z + 0.45 * s),
             s * random.uniform(0.28, 0.4), sz=0.7, sub=2, jit=0.06)


def bolt(col, p_start, p_end, spread=7.0, n=12):
    pts = []
    for i in range(n):
        t = i / (n - 1)
        q = p_start + (p_end - p_start) * t
        if 0 < i < n - 1:
            q = q + Vector((random.uniform(-spread, spread), random.uniform(-spread, spread), 0.0))
        pts.append(q)
    tube("lightning", col, pts, 1.8, sides=4)


# -----------------------------------------------------------------------------
# UPPER YARD
# -----------------------------------------------------------------------------
POI_EXTRA = []  # V24: marcadores de utilidad extra
S_UP = SPEC["UpperYard"]
AVE = [0.0, 90.0, 180.0, 270.0]
DISTRICT_R = 185.0
DISTRICTS = {"Campanario": 45.0, "Estanque": 135.0, "Mercado": 225.0, "Escenario": 315.0}
dist_xy = {k: (DISTRICT_R * cos(radians(a)), DISTRICT_R * sin(radians(a)))
           for k, a in DISTRICTS.items()}
BEACH_A = 22.0          # Angel Beach
FALL_A = radians(135.0)  # cascada del estanque

est = dist_xy["Estanque"]

roads_up = [(S_UP["cx"], S_UP["cy"], L["x"] + L["ux"] * 20, L["y"] + L["uy"] * 20, 20.0)
            for L in LAND["UpperYard"]]
plazas_up = [(0.0, 0.0, 76.0)] + [(L["x"], L["y"], 20.0) for L in LAND["UpperYard"]]
plazas_up += [(dist_xy["Campanario"][0], dist_xy["Campanario"][1], 34.0),
              (dist_xy["Mercado"][0], dist_xy["Mercado"][1], 46.0),
              (dist_xy["Escenario"][0], dist_xy["Escenario"][1], 44.0)]
# V24: estanque convertido en lago (sin arroyo ni cascada)
waters_up = [(est[0], est[1], 40.0)]

make_island("UpperYard", COL["upper"], 0.05, 44, 160, 1.0,
            ["grass", "grass_light", "grass_light", "path", "plaza", "water", "moss", "sand_light"],
            make_paint(S_UP, roads_up, plazas_up, waters_up, [], [(140.0, 12.0)],
                       fringe=1, beach=(BEACH_A, 20.0, 0.90, 7)))
UP = ISLAND["UpperYard"]
UT = UP["top"]
C_UP = COL["upper"]
zc = UT(0.0, 0.0)

# Plaza escalonada y Arbol Sagrado con raices y copa en capas.
for r, zz in [(72.0, 1.5), (64.0, 4.5), (56.0, 7.5)]:
    cyl("marble", C_UP, (0, 0, zc + zz), r, r, 3.0, seg=40)
base = zc + 9.0
cyl("wood", C_UP, (0, 0, base + 8.0), 24.0, 15.0, 16.0, seg=14)
cyl("wood", C_UP, (0, 0, base + 71.0), 15.0, 10.0, 110.0, seg=14)
for k in range(6):
    a = TAU * k / 6 + 0.3
    pts, rad = [], []
    for i in range(9):
        t = i / 8.0
        rr = 12.0 + 44.0 * t
        pts.append(Vector((rr * cos(a), rr * sin(a), base + 16.0 * (1.0 - t) ** 2 + 1.0)))
        rad.append(8.0 * (1.0 - t) + 2.4)
    tube_var("wood", C_UP, pts, rad, sides=7)
for zt, rr, szz, key in [(100.0, 74.0, 0.30, "leaf"), (122.0, 58.0, 0.32, "leaf_light"),
                         (144.0, 40.0, 0.36, "leaf")]:
    blob(key, C_UP, (0, 0, base + zt), rr, sz=szz, sub=2, jit=0.05)
    for k in range(7):
        a = TAU * k / 7 + zt
        blob("leaf", C_UP, (rr * 0.72 * cos(a), rr * 0.72 * sin(a), base + zt - 4.0),
             rr * 0.36, sz=0.55, sub=2, jit=0.06)
for k in range(6):
    a = TAU * k / 6 + 0.3
    blob("gold", C_UP, (46 * cos(a), 46 * sin(a), base + 88.0), 3.2, sub=1, jit=0.0)

# Conchas-Dial como estatuas en la plaza.
for k in range(4):
    a = radians(45.0 + 90.0 * k)
    x, y = 67.0 * cos(a), 67.0 * sin(a)
    cyl("marble", C_UP, (x, y, zc + 5.0), 6.5, 6.0, 4.0, seg=10)
    cyl("gold", C_UP, (x, y, zc + 7.2), 7.0, 7.0, 0.6, seg=10)
    shell("shell_pink" if k % 2 == 0 else "shell_cream", C_UP, x, y, zc + 7.5, 1.0, a)

# Colonnada alrededor de la plaza, abierta hacia las avenidas.
colonnade(C_UP, 0.0, 0.0, UT, 88.0, 24, 22.0, skip=AVE)

# Avenidas: casas alineadas (alternando gable y cupula) y farolas.
roof_by_ave = ["roof_red", "roof_teal", "roof_blue", "roof_red"]
dome_by_ave = ["dome_pink", "dome_blue", "dome_gold", "dome_pink"]
for k, ad in enumerate(AVE):
    a = radians(ad)
    dx, dy = cos(a), sin(a)
    nx, ny = -dy, dx
    for side in (-1, 1):
        for i, r in enumerate((108.0, 164.0, 192.0, 220.0)):
            x, y = dx * r + nx * side * 30.0, dy * r + ny * side * 30.0
            rz = a if side > 0 else a + pi
            # V24: sin casas; cada punto es una estacion de utilidad (plataforma + toldo + POI)
            zz_ = UT(x, y)
            cyl("marble", C_UP, (x, y, zz_ + 0.6), 8.0, 8.0, 1.2, seg=12)
            cyl(["cloth_red", "cloth_blue", "cloth_cream"][(i + k) % 3], C_UP,
                (x, y, zz_ + 9.0), 9.0, 0.8, 6.0, seg=4, rz=rz + pi / 4)
            POI_EXTRA.append(("POI_V24_UpperYard_Estacion_%d_%d_%d" % (k, side + 1, i), x, y, zz_ + 5.0))
        for r in (100.0, 144.0, 188.0, 232.0):
            x, y = dx * r + nx * side * 13.0, dy * r + ny * side * 13.0
            lamp(C_UP, x, y, UT(x, y))

# Puertas de puente.
for L in LAND["UpperYard"]:
    gx, gy = S_UP["cx"] + L["ux"] * S_UP["R"] * 0.92, S_UP["cy"] + L["uy"] * S_UP["R"] * 0.92
    gate(C_UP, gx, gy, UT(gx, gy), L["ux"], L["uy"])

# Muralla baja con huecos en puertas, playa y cascada.
WALL_SKIP = [(s, 9.0) for s in AVE] + [(BEACH_A, 22.0), (135.0, 8.0)]
N_WALL = 72
for k in range(N_WALL):
    a = TAU * k / N_WALL
    if any(ang_dist(a, radians(s)) < radians(w) for s, w in WALL_SKIP):
        continue
    x, y = 246.0 * cos(a), 246.0 * sin(a)
    zb = UT(x, y)
    box("marble", C_UP, (x, y, zb + 2.8), 22.0, 2.4, 5.6, rz=a + pi / 2)
    if k % 2 == 0:
        cyl("marble", C_UP, (x, y, zb + 5.5), 1.8, 1.8, 11.0, seg=8)
        cyl("gold", C_UP, (x, y, zb + 11.4), 2.4, 1.6, 1.2, seg=8)

# Angel Beach: palmeras sobre la arena.
for k in range(6):
    a = radians(BEACH_A + (k - 2.5) * 7.0)
    r = 238.0 + (6.0 if k % 2 else 0.0)
    x, y = r * cos(a), r * sin(a)
    tree(C_UP, x, y, UT(x, y), s=1.05, kind="palm")

# Distrito 1: campanario.
bx, by = dist_xy["Campanario"]
bell_tower(C_UP, bx, by, UT(bx, by) + 0.3, 1.0)

# Distrito 2: estanque con arboleda y cascada hacia el mar.
px, py = est
for k in range(9):
    a = TAU * k / 9 + 0.2
    x, y = px + 48.0 * cos(a), py + 48.0 * sin(a)
    if ang_dist(atan2(y - py, x - px) % TAU, FALL_A) < radians(35.0) and hypot(x, y) > hypot(px, py):
        continue
    tree(C_UP, x, y, UT(x, y), s=1.15, kind="round")

# Distrito 3: mercado con fuente y puestos con toldos de colores.
mx, my = dist_xy["Mercado"]
zm = UT(mx, my) + 0.3
cyl("marble", C_UP, (mx, my, zm + 1.5), 11.0, 11.0, 3.0, seg=16)
cyl("water", C_UP, (mx, my, zm + 3.2), 9.0, 9.0, 0.6, seg=16)
cyl("marble", C_UP, (mx, my, zm + 8.0), 2.0, 1.4, 10.0, seg=8)
shell("shell_cream", C_UP, mx, my, zm + 12.5, 0.45, 0.6)
cloths = ["cloth_red", "cloth_blue", "cloth_cream"]
for k in range(6):
    a = TAU * k / 6 + 0.5
    x, y = mx + 31.0 * cos(a), my + 31.0 * sin(a)
    zz = UT(x, y)
    box("wood", C_UP, (x, y, zz + 2.0), 10.0, 6.0, 4.0, rz=a + pi / 2)
    cyl(cloths[k % 3], C_UP, (x, y, zz + 9.0), 8.5, 0.8, 7.0, seg=4, rz=a + pi / 2 + pi / 4)

# Distrito 4: escenario circular con pergola dorada.
sx_, sy_ = dist_xy["Escenario"]
zs = UT(sx_, sy_) + 0.3
for r, zz in [(36.0, 1.25), (30.0, 3.75), (24.0, 6.25)]:
    cyl("marble", C_UP, (sx_, sy_, zs + zz), r, r, 2.5, seg=28)
ring_top = []
for k in range(6):
    a = TAU * k / 6
    x, y = sx_ + 33.0 * cos(a), sy_ + 33.0 * sin(a)
    cyl("gold", C_UP, (x, y, UT(x, y) + 13.0), 1.6, 1.6, 26.0, seg=8)
    ring_top.append(Vector((x, y, UT(x, y) + 26.5)))
tube("gold", C_UP, ring_top + [ring_top[0]], 1.2, sides=5)

# Alameda de arboles sobre la calle circular.
for k in range(60):
    a = TAU * k / 60
    if min(ang_dist(a, radians(s)) for s in AVE) < radians(20.0):
        continue
    x, y = 152.0 * cos(a), 152.0 * sin(a)
    if any(hypot(x - dx_, y - dy_) < 46.0 for dx_, dy_ in dist_xy.values()):
        continue
    tree(C_UP, x, y, UT(x, y), s=1.0, kind="round")

pedestal("UpperYard")

# -----------------------------------------------------------------------------
# ISLAS EXTERIORES
# -----------------------------------------------------------------------------
def island_paint(name, extra_plazas=(), waters=(), streams=(), fringe=1, road_w=14.0):
    S = SPEC[name]
    roads = [(L["x"], L["y"], S["cx"], S["cy"], road_w) for L in LAND[name]]
    plazas = list(extra_plazas) + [(L["x"], L["y"], 18.0) for L in LAND[name]]
    return make_paint(S, roads, plazas, waters, streams, (), fringe)


def island_gates(name):
    S = SPEC[name]
    I = ISLAND[name]
    for L in LAND[name]:
        gx, gy = S["cx"] + L["ux"] * S["R"] * 0.92, S["cy"] + L["uy"] * S["R"] * 0.92
        gate(COL[name], gx, gy, I["top"](gx, gy), L["ux"], L["uy"])


# --- RUINAS: zigurat con la Campana de Oro, muralla en ruinas y columnas ------
S = SPEC["Ruinas"]
make_island("Ruinas", COL["Ruinas"], 0.06, 28, 112, 0.75,
            ["sand", "sand_light", "grass", "path", "plaza", "water", "moss"],
            island_paint("Ruinas", extra_plazas=[(S["cx"], S["cy"], 52.0)], fringe=2))
I = ISLAND["Ruinas"]
T = I["top"]
C = COL["Ruinas"]
zc_r = T(S["cx"], S["cy"])
tiers = [74.0, 60.0, 46.0, 32.0]
for k, sz_ in enumerate(tiers):
    box("marble" if k % 2 == 0 else "sand_light", C, (S["cx"], S["cy"], zc_r + 4.5 + 9.0 * k), sz_, sz_, 9.0)
    box("gold", C, (S["cx"], S["cy"], zc_r + 9.0 * (k + 1) + 0.3), sz_ + 0.6, sz_ + 0.6, 0.6)
    box("path", C, (S["cx"] - sz_ / 2 - 3.0, S["cy"], zc_r + 4.5 * (k + 1)), 6.0, 16.0, 9.0 * (k + 1) * 0.5)
zt = zc_r + 36.0
box("plaza", C, (S["cx"], S["cy"], zt + 1.0), 30.0, 30.0, 2.0)
golden_bell(C, S["cx"], S["cy"], zt + 2.0, 1.0)
# avenida de columnas desde la puerta principal hacia el zigurat
main = next(L for L in LAND["Ruinas"] if L["other"] == "UpperYard")
ddx, ddy = S["cx"] - main["x"], S["cy"] - main["y"]
dl = hypot(ddx, ddy)
ddx, ddy = ddx / dl, ddy / dl
nnx, nny = -ddy, ddx
heights = {-1: [28, 28, 14, 28], 1: [28, 9, 28, 28]}
for side in (-1, 1):
    placed = []
    for i, s_ in enumerate((30.0, 52.0, 74.0, 96.0)):
        x, y = main["x"] + ddx * s_ + nnx * side * 17.0, main["y"] + ddy * s_ + nny * side * 17.0
        h = heights[side][i]
        cyl("marble", C, (x, y, T(x, y) + h / 2), 2.8, 2.8, h, seg=10)
        cyl("gold", C, (x, y, T(x, y) + h + 0.8), 3.8, 2.6, 1.6, seg=10)
        placed.append((x, y, T(x, y), h))
    for p, q in zip(placed, placed[1:]):
        if p[3] == 28 and q[3] == 28:
            box("marble", C, ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, p[2] + 30.4),
                hypot(q[0] - p[0], q[1] - p[1]), 2.8, 2.4, rz=atan2(q[1] - p[1], q[0] - p[0]))
# muralla en ruinas alrededor de Shandora
road_segs_r = [(L["x"], L["y"], S["cx"], S["cy"]) for L in LAND["Ruinas"]]
for k in range(40):
    a = TAU * k / 40 + 0.05
    x, y = S["cx"] + 118.0 * cos(a), S["cy"] + 118.0 * sin(a)
    if any(seg_dist(x, y, *sg) < 24.0 for sg in road_segs_r) or random.random() < 0.25:
        continue
    h = random.choice([4.0, 7.0, 10.0, 14.0])
    box("sand_light" if k % 2 else "marble", C, (x, y, T(x, y) + h / 2), 20.0, 3.2, h, rz=a + pi / 2)
    if h < 8.0 and random.random() < 0.5:
        blob("leaf", C, (x, y, T(x, y) + h + 1.5), 3.5, sz=0.6, sub=1, jit=0.1)
# columnas caidas
for (fx, fy, ang) in [(S["cx"] + 70.0, S["cy"] + 52.0, 0.5), (S["cx"] + 60.0, S["cy"] - 58.0, -0.7)]:
    for k in range(3):
        x, y = fx + cos(ang) * k * 9.0, fy + sin(ang) * k * 9.0
        cyl("marble", C, (x, y, T(x, y) + 2.8), 2.8, 2.8, 8.0, seg=10, rz=ang, ry=pi / 2)
# rincones cubiertos de vegetacion
for (gx0, gy0) in [(S["cx"] + 95.0, S["cy"] + 40.0), (S["cx"] + 90.0, S["cy"] - 45.0)]:
    for k in range(6):
        a = TAU * k / 6
        x, y = gx0 + 16.0 * cos(a), gy0 + 16.0 * sin(a)
        tree(C, x, y, T(x, y), s=1.0, kind="round")
island_gates("Ruinas")
pedestal("Ruinas")

# --- SELVA: arbol-casa, estanque, arroyo, setas-casa y bosque en anillos ------
S = SPEC["Selva"]
pond = (S["cx"] + 40.0, S["cy"] + 30.0, 24.0)
make_island("Selva", COL["Selva"], 0.07, 28, 112, 0.75,
            ["grass_dark", "grass", "moss", "path", "wood_light", "water", "moss"],
            island_paint("Selva", extra_plazas=[(S["cx"], S["cy"], 26.0), (pond[0], pond[1], 22.0)],
                         fringe=1, road_w=12.0))
I = ISLAND["Selva"]
T = I["top"]
C = COL["Selva"]
zc_s = T(S["cx"], S["cy"])
cyl("wood", C, (S["cx"], S["cy"], zc_s + 3.0), 16.0, 12.0, 6.0, seg=12)
cyl("wood", C, (S["cx"], S["cy"], zc_s + 40.0), 12.0, 8.0, 74.0, seg=12)
zp = zc_s + 32.0
cyl("wood_light", C, (S["cx"], S["cy"], zp), 22.0, 22.0, 2.5, seg=16)
house(C, S["cx"] + 6.0, S["cy"] - 4.0, zp + 1.0, 16.0, 12.0, 9.0, 0.4, "plaster", "roof_teal")
for k in range(4):
    a = TAU * k / 4 + 0.8
    cyl("wood", C, (S["cx"] + 24.0 * cos(a), S["cy"] + 24.0 * sin(a), zp - 16.0), 1.2, 1.2, 32.0, seg=6)
for zt_, rr, szz, key in [(zc_s + 62.0, 56.0, 0.32, "leaf"), (zc_s + 80.0, 40.0, 0.34, "leaf_light")]:
    blob(key, C, (S["cx"], S["cy"], zt_), rr, sz=szz, sub=2, jit=0.05)
    for k in range(6):
        a = TAU * k / 6 + zt_
        blob("leaf", C, (S["cx"] + rr * 0.7 * cos(a), S["cy"] + rr * 0.7 * sin(a), zt_ - 3.0),
             rr * 0.34, sz=0.55, sub=2, jit=0.06)
for k in range(9):
    a = 0.8 + k * 0.28
    cyl("wood_light", C, (S["cx"] + 18.0 * cos(a), S["cy"] + 18.0 * sin(a), zc_s + 3.0 + k * 3.4), 4.0, 4.0, 1.6, seg=6)
# setas-casa alrededor del arbol
for k, (ad, cap) in enumerate([(110.0, "cloth_red"), (140.0, "dome_blue"), (170.0, "dome_pink"), (200.0, "cloth_red")]):
    a = radians(ad)
    x, y = S["cx"] + 48.0 * cos(a), S["cy"] + 48.0 * sin(a)
    mushroom(C, x, y, T(x, y), s=0.9, cap=cap, rz=a - pi / 2)
# V24: claro central con altar y faroles (zona de caza)
cyl("marble", C, (pond[0], pond[1], T(pond[0], pond[1]) + 1.2), 8.0, 8.0, 2.4, seg=12)
for k in range(4):
    a = TAU * k / 4
    lamp(C, pond[0] + 16.0 * cos(a), pond[1] + 16.0 * sin(a), T(pond[0], pond[1]), h=10.0)
POI_EXTRA.append(("POI_V24_Selva_ZonaCaza", pond[0], pond[1], T(pond[0], pond[1]) + 5.0))
# bosque en anillos
road_segs = [(L["x"], L["y"], S["cx"], S["cy"]) for L in LAND["Selva"]]
for rr, step in [(70.0, 21.0), (92.0, 21.0), (114.0, 21.0), (130.0, 22.0)]:
    n = int(TAU * rr / step)
    off = random.uniform(0.0, TAU)
    for k in range(n):
        a = off + TAU * k / n + random.uniform(-0.04, 0.04)
        r2 = rr + random.uniform(-4.0, 4.0)
        x, y = S["cx"] + r2 * cos(a), S["cy"] + r2 * sin(a)
        if any(seg_dist(x, y, *sg) < 16.0 for sg in road_segs):
            continue
        if hypot(x - pond[0], y - pond[1]) < 34.0 or hypot(x - S["cx"], y - S["cy"]) < 36.0:
            continue
        tree(C, x, y, T(x, y), s=random.uniform(1.1, 1.5), kind="tall")
island_gates("Selva")
pedestal("Selva")

# --- CAMPANA: gran campanario, aldea de cupulas, molinos ----------------------
S = SPEC["Campana"]
make_island("Campana", COL["Campana"], 0.07, 28, 112, 0.75,
            ["grass", "grass_light", "grass_light", "path", "plaza", "water", "moss"],
            island_paint("Campana", extra_plazas=[(S["cx"], S["cy"], 44.0)], fringe=1))
I = ISLAND["Campana"]
T = I["top"]
C = COL["Campana"]
bell_tower(C, S["cx"], S["cy"], T(S["cx"], S["cy"]) + 0.3, 1.5)
# V24: faro en lo alto del campanario (guia visual hacia la Tormenta)
_bz = T(S["cx"], S["cy"]) + 0.3 + 118.0
blob("glow", C, (S["cx"], S["cy"], _bz), 4.0, sub=1, jit=0.0)
POI_EXTRA.append(("POI_V24_Campana_Faro", S["cx"], S["cy"], _bz + 6.0))
for k, ad in enumerate((100.0, 140.0, 180.0, 220.0, 260.0)):
    a = radians(ad)
    x, y = S["cx"] + 92.0 * cos(a), S["cy"] + 92.0 * sin(a)
    if k % 2 == 0:
        house(C, x, y, T(x, y) - 0.4, 22.0, 16.0, 13.0, a - pi / 2, "plaster", "roof_blue")
    else:
        dome_house(C, x, y, T(x, y) - 0.4, 11.0, 10.5, a - pi / 2, "plaster", "dome_gold")
for ad in (150.0, 210.0):
    a = radians(ad)
    x, y = S["cx"] + 66.0 * cos(a), S["cy"] + 66.0 * sin(a)
    windmill(C, x, y, T(x, y), 1.0, a - pi / 2)
for k in range(8):
    a = radians(110.0 + 20.0 * k)
    x, y = S["cx"] + 122.0 * cos(a), S["cy"] + 122.0 * sin(a)
    tree(C, x, y, T(x, y), s=1.0, kind="round")
for k in range(6):
    a = TAU * k / 6 + 0.3
    x, y = S["cx"] + 36.0 * cos(a), S["cy"] + 36.0 * sin(a)
    lamp(C, x, y, T(x, y) + 0.3, h=10.0)
island_gates("Campana")
pedestal("Campana")

# -----------------------------------------------------------------------------
# TORMENTA ANIMADA (V24): rayos ramificados con halo y destellos en cielo y luz
# -----------------------------------------------------------------------------
FLASH_W = 2.5e6  # potencia del destello de la luz (W); ajustar segun la escena


def _key(sock, val, frame):
    sock.default_value = val
    sock.keyframe_insert("default_value", frame=frame)


def _key_visible(ob, f, span):
    ob.hide_viewport = True
    ob.hide_render = True
    ob.keyframe_insert("hide_viewport", frame=1)
    ob.keyframe_insert("hide_render", frame=1)
    ob.hide_viewport = False
    ob.hide_render = False
    ob.keyframe_insert("hide_viewport", frame=f)
    ob.keyframe_insert("hide_render", frame=f)
    ob.hide_viewport = True
    ob.hide_render = True
    ob.keyframe_insert("hide_viewport", frame=f + span)
    ob.keyframe_insert("hide_render", frame=f + span)


def _tube_paths(name, col, paths, radius, mat, sides=4):
    """Varios tubos (rayo principal + ramas) en un solo objeto con su material."""
    bm = bmesh.new()
    for pts in paths:
        rings = []
        for i in range(len(pts)):
            p = pts[i]
            a = pts[max(i - 1, 0)]
            b = pts[min(i + 1, len(pts) - 1)]
            tdir = b - a
            if tdir.length < 1e-6:
                tdir = Vector((0.0, 0.0, 1.0))
            tdir = tdir.normalized()
            ref = Vector((0, 0, 1)) if abs(tdir.z) < 0.9 else Vector((1, 0, 0))
            side = tdir.cross(ref).normalized()
            up = side.cross(tdir).normalized()
            rings.append([bm.verts.new(p + side * (cos(TAU * k / sides) * radius)
                                       + up * (sin(TAU * k / sides) * radius))
                          for k in range(sides)])
        for i in range(len(rings) - 1):
            for k in range(sides):
                k1 = (k + 1) % sides
                bm.faces.new((rings[i][k], rings[i][k1], rings[i + 1][k1], rings[i + 1][k]))
    return finalize(bm, name, col, [mat], smooth=False)


def _zigzag(start, end, n, jit):
    pts = []
    for i in range(n):
        t = i / (n - 1.0)
        q = start + (end - start) * t
        if 0 < i < n - 1:
            q = q + Vector((random.uniform(-jit, jit), random.uniform(-jit, jit), 0.0))
        pts.append(q)
    return pts


def _bolt_paths(start, end):
    main = _zigzag(start, end, 16, 9.0)
    paths = [main]
    for _ in range(2):
        i = random.randint(4, len(main) - 6)
        base = main[i]
        ang = random.uniform(0.0, TAU)
        tip = base + Vector((cos(ang) * 45.0, sin(ang) * 45.0, -random.uniform(25.0, 45.0)))
        paths.append(_zigzag(base, tip, 6, 5.0))
    return paths


THUNDER_EVENTS = []  # eventos de trueno exportados al JSON


def _sphere_obj(name, col, c, r, mat):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r, matrix=Matrix.Translation(Vector(c)))
    return finalize(bm, name, col, [mat], smooth=True)


def thunder_show(col, cx, cy, z_storm, rods, top, frames=240, strikes=9):
    """Tormenta V24: preaviso (la nube se enciende), rayo ramificado con halo,
    impacto en el punto de caida, destello en cielo/nubes/isla y trueno retardado.
    Cada evento queda en THUNDER_EVENTS para sincronizar sonido y logica en Roblox."""
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, frames
    scene.frame_current = 1
    scene.render.fps = 24

    l_bsdf = MAT["lightning"].node_tree.nodes["Principled BSDF"]
    s_bsdf = MAT["storm"].node_tree.nodes["Principled BSDF"]
    world = scene.world
    bg = world.node_tree.nodes.get("Background") if world else None
    base_bg = bg.inputs["Strength"].default_value if bg else 0.0

    flash_data = bpy.data.lights.new("V24_Thunder_Flash", "POINT")
    flash_data.color = (0.75, 0.86, 1.0)
    flash_data.shadow_soft_size = 40.0
    flash_data.energy = 0.0
    flash_ob = bpy.data.objects.new("V24_Thunder_Flash", flash_data)
    flash_ob.location = (cx, cy, z_storm + 120.0)
    col.objects.link(flash_ob)

    flash_data.keyframe_insert("energy", frame=1)
    _key(l_bsdf.inputs["Emission Strength"], 0.0, 1)
    _key(s_bsdf.inputs["Emission Strength"], 0.0, 1)
    if bg:
        _key(bg.inputs["Strength"], base_bg, 1)

    for k, f in enumerate(sorted(random.sample(range(24, frames - 24), strikes))):
        if k < len(rods):
            end = Vector(rods[k])
        else:
            a = radians(random.uniform(0.0, 360.0))
            ex, ey = cx + 110.0 * cos(a), cy + 110.0 * sin(a)
            end = Vector((ex, ey, top(ex, ey) + 1.0))
        a0 = radians(random.uniform(0.0, 360.0))
        start = Vector((cx + 180.0 * cos(a0), cy + 180.0 * sin(a0), z_storm + 100.0))
        paths = _bolt_paths(start, end)
        span = random.randint(3, 5)

        core = _tube_paths("V24_Rayo_%02d" % k, col, paths, 1.6, MAT["lightning"])
        halo = _tube_paths("V24_Halo_%02d" % k, col, paths, 4.2, MAT["halo"])
        impact = _sphere_obj("V24_Impacto_%02d" % k, col, end + Vector((0.0, 0.0, 2.0)), 9.0, MAT["halo"])
        _key_visible(core, f, span)
        _key_visible(halo, f, span)
        _key_visible(impact, f, span + 3)

        # (frame relativo, luz, emision de nube) : preaviso, golpe, rebote, cola y trueno retardado
        curve = (
            (-8, 0.00, 0.00), (-4, 0.08, 0.18), (-1, 0.20, 0.35),
            (0, 1.00, 1.00), (1, 0.30, 0.55), (2, 0.85, 0.60),
            (span - 1, 0.40, 0.25), (span + 1, 0.00, 0.05),
            (span + 5, 0.22, 0.12), (span + 7, 0.00, 0.00),
        )
        for df, lf, ls in curve:
            fr = f + df
            flash_data.energy = FLASH_W * lf
            flash_data.keyframe_insert("energy", frame=fr)
            _key(l_bsdf.inputs["Emission Strength"], 14.0 * lf, fr)
            _key(s_bsdf.inputs["Emission Strength"], 0.6 * ls, fr)
            if bg:
                _key(bg.inputs["Strength"], base_bg + 1.1 * lf, fr)

        THUNDER_EVENTS.append(dict(
            frame=f, time_s=round(f / 24.0, 3), span_frames=span,
            objetivo=("pararrayos_%d" % k) if k < len(rods) else "suelo",
            impacto=[round(end.x, 1), round(end.y, 1), round(end.z, 1)],
            trueno_retardado_frames=span + 5))


# --- TORMENTA: arena de jefe, pararrayos, cumulonimbos -----------------------
S = SPEC["Tormenta"]
make_island("Tormenta", COL["Tormenta"], 0.05, 28, 112, 0.75,
            ["grass_storm", "grass_dark", "rock_shade", "path", "stone_dark", "water", "moss"],
            island_paint("Tormenta", extra_plazas=[(S["cx"], S["cy"], 52.0)], fringe=2))
I = ISLAND["Tormenta"]
T = I["top"]
C = COL["Tormenta"]
za = T(S["cx"], S["cy"])
cyl("stone_dark", C, (S["cx"], S["cy"], za + 2.5), 50.0, 50.0, 5.0, seg=32)
cyl("gold", C, (S["cx"], S["cy"], za + 5.3), 13.0, 13.0, 0.6, seg=24)
cyl("stone_dark", C, (S["cx"], S["cy"], za + 5.8), 9.0, 9.0, 0.8, seg=24)
for k, h in enumerate([34, 34, 18, 34, 34, 10, 34, 26]):
    a = TAU * k / 8
    x, y = S["cx"] + 44.0 * cos(a), S["cy"] + 44.0 * sin(a)
    cyl("stone_dark", C, (x, y, za + 5.0 + h / 2), 3.0, 2.6, h, seg=8)
rods = []
for k in range(4):
    a = TAU * k / 4 + pi / 4
    x, y = S["cx"] + 74.0 * cos(a), S["cy"] + 74.0 * sin(a)
    zz = T(x, y)
    cyl("stone_dark", C, (x, y, zz + 35.0), 1.6, 0.8, 70.0, seg=6)
    cyl("gold", C, (x, y, zz + 71.0), 0.9, 0.2, 6.0, seg=6)
    rods.append(Vector((x, y, zz + 74.0)))
for ang, hh in [(250.0, 80.0), (265.0, 55.0), (280.0, 90.0), (295.0, 62.0)]:
    a = radians(ang)
    x, y = S["cx"] + 100.0 * cos(a), S["cy"] + 100.0 * sin(a)
    cyl("rock_dark", C, (x, y, T(x, y) + hh / 2 - 2.0), 15.0, 1.0, hh, seg=7)
for ang in (200.0, 340.0, 20.0, 160.0, 300.0, 240.0):
    a = radians(ang)
    x, y = S["cx"] + 108.0 * cos(a), S["cy"] + 108.0 * sin(a)
    tree(C, x, y, T(x, y), s=1.1, kind="dead")
# tormenta en anillo (el centro queda abierto)
for rr, zoff, n, sz in [(175.0, 105.0, 8, 85.0), (235.0, 140.0, 10, 105.0)]:
    off = random.uniform(0.0, TAU)
    for k in range(n):
        a = off + TAU * k / n + random.uniform(-0.1, 0.1)
        storm_cloud(C, S["cx"] + rr * cos(a), S["cy"] + rr * sin(a),
                    S["z"] + zoff + random.uniform(-10.0, 14.0), sz * random.uniform(0.85, 1.15))
# V24: rayos animados (objetos propios con keyframes + destello de luz)
thunder_show(C, S["cx"], S["cy"], S["z"], rods, ISLAND["Tormenta"]["top"], frames=240, strikes=9)
island_gates("Tormenta")
pedestal("Tormenta")

# --- PUERTA DEL CIELO: Heaven's Gate ----------------------------------------
S = SPEC["Puerta"]
make_island("Puerta", COL["Puerta"], 0.08, 20, 80, 0.8,
            ["grass_light", "grass", "sand_light", "path", "plaza", "water", "moss"],
            island_paint("Puerta", extra_plazas=[(S["cx"], S["cy"], 34.0)], fringe=2, road_w=12.0))
I = ISLAND["Puerta"]
T = I["top"]
C = COL["Puerta"]
gz = T(S["cx"], S["cy"] - 8.0) + 3.0
heaven_gate(C, S["cx"], S["cy"] - 8.0, gz, s=0.85, rz=pi)
for k in range(6):
    a = radians(200.0 + 28.0 * k)
    x, y = S["cx"] + 62.0 * cos(a), S["cy"] + 62.0 * sin(a)
    if y > S["cy"] - 20.0:
        continue
    tree(C, x, y, T(x, y), s=0.9, kind="palm")
island_gates("Puerta")
pedestal("Puerta")

# -----------------------------------------------------------------------------
# PUENTES: tablero con grosor, barandillas, farolas y pilares desde el mar
# -----------------------------------------------------------------------------
PIERS = []


def bez(p0, p1, p2, n=48):
    return [(1 - i / (n - 1)) ** 2 * p0 + 2 * (1 - i / (n - 1)) * (i / (n - 1)) * p1
            + (i / (n - 1)) ** 2 * p2 for i in range(n)]


def frames(path):
    out = []
    n = len(path)
    for i, p in enumerate(path):
        t = path[min(i + 1, n - 1)] - path[max(i - 1, 0)]
        side = Vector((-t.y, t.x, 0.0)).normalized()
        out.append((p, side))
    return out


def deck(key, col, fr, width, thick):
    bm = bm_for(key, col)
    top_l, top_r, bot_l, bot_r = [], [], [], []
    for p, side in fr:
        top_l.append(bm.verts.new(p + side * (width / 2)))
        top_r.append(bm.verts.new(p - side * (width / 2)))
        bot_l.append(bm.verts.new(p + side * (width / 2) - Vector((0, 0, thick))))
        bot_r.append(bm.verts.new(p - side * (width / 2) - Vector((0, 0, thick))))
    for i in range(len(fr) - 1):
        bm.faces.new((top_l[i], top_r[i], top_r[i + 1], top_l[i + 1]))
        bm.faces.new((bot_l[i], bot_l[i + 1], bot_r[i + 1], bot_r[i]))
        bm.faces.new((top_l[i], top_l[i + 1], bot_l[i + 1], bot_l[i]))
        bm.faces.new((top_r[i], bot_r[i], bot_r[i + 1], top_r[i + 1]))
    bm.faces.new((top_l[0], bot_l[0], bot_r[0], top_r[0]))
    bm.faces.new((top_l[-1], top_r[-1], bot_r[-1], bot_l[-1]))


def pier(x, y, z_deck):
    h = z_deck - 3.0 - SEA_Z
    col = COL["puentes"]
    cyl("marble", col, (x, y, SEA_Z + h / 2), 26.0, 11.0, h, seg=10)
    for f in (0.35, 0.62, 0.88):
        r = 26.0 + (11.0 - 26.0) * f
        cyl("gold", col, (x, y, SEA_Z + h * f), r + 1.0, r + 1.0, 2.4, seg=10)
    cyl("marble", col, (x, y, z_deck - 5.0), 17.0, 17.0, 4.0, seg=10)
    PIERS.append((x, y))


def bridge(a_name, b_name):
    la = next(l for l in LAND[a_name] if l["other"] == b_name)
    lb = next(l for l in LAND[b_name] if l["other"] == a_name)
    A, B = ISLAND[a_name], ISLAND[b_name]
    p0 = Vector((la["x"], la["y"], A["top"](la["x"], la["y"]) + 0.8))
    p2 = Vector((lb["x"], lb["y"], B["top"](lb["x"], lb["y"]) + 0.8))
    Lb = (p2 - p0).length
    p1 = (p0 + p2) * 0.5 + Vector((0.0, 0.0, 0.05 * Lb + 10.0))
    fr = frames(bez(p0, p1, p2, 48))
    col = COL["puentes"]
    deck("marble", col, fr, 15.0, 2.8)
    for sgn in (-1, 1):
        rail = [p + side * (7.2 * sgn) + Vector((0, 0, 5.2)) for p, side in fr]
        tube("gold", col, rail, 0.7, sides=4)
        for i in range(0, len(fr), 4):
            p, side = fr[i]
            q = p + side * (7.2 * sgn)
            cyl("gold", col, (q.x, q.y, q.z + 2.6), 0.8, 0.8, 5.2, seg=6)
    idxs = (16, 32) if Lb > 400.0 else (24,)
    for i in idxs:
        p, side = fr[i]
        pier(p.x, p.y, p.z)
        for sgn in (-1, 1):
            q = p + side * (7.0 * sgn)
            lamp(col, q.x, q.y, q.z, h=11.0)


for a_name, b_name in BRIDGES:
    bridge(a_name, b_name)

# -----------------------------------------------------------------------------
# HITOS DEL MUNDO: Gran Judia, Corriente Ascendente, islotes flotantes
# -----------------------------------------------------------------------------
def giant_vine(x, y, z0, z1):
    """Gran Judia: tallo retorcido de tres hebras que sube hasta una copa entre nubes."""
    col = COL["hitos"]
    N = 140
    axis = []
    for i in range(N):
        t = i / (N - 1.0)
        axis.append(Vector((x + 34.0 * sin(t * 2.6 + 0.4), y + 34.0 * cos(t * 2.1),
                            z0 + (z1 - z0) * t)))
    tube_var("vine_dark", col, axis, [16.0 * (1.0 - 0.35 * i / (N - 1.0)) for i in range(N)], sides=10)
    for ph in (0.0, TAU / 3.0, 2.0 * TAU / 3.0):
        pts, rads = [], []
        for i in range(N):
            t = i / (N - 1.0)
            a = ph + TAU * 7.0 * t
            rho = 17.0 * (1.0 - 0.35 * t)
            pts.append(axis[i] + Vector((rho * cos(a), rho * sin(a), 0.0)))
            rads.append(9.5 * (1.0 - 0.4 * t) * (1.0 + 0.15 * sin(t * 60.0)))
        tube_var("vine", col, pts, rads, sides=8)
        for i in range(12, N, 10):
            t = i / (N - 1.0)
            a = ph + TAU * 7.0 * t
            out = Vector((cos(a), sin(a), 0.0))
            sw = random.choice([(1.0, 0.55), (0.55, 1.0)])
            blob("leaf" if i % 20 else "leaf_light", col, pts[i] + out * 15.0 + Vector((0, 0, -3.0)),
                 15.0 * (1.0 - 0.3 * t), sx=sw[0], sy=sw[1], sz=0.12, sub=1, jit=0.06)
    top = axis[-1]
    for k in range(8):
        a = TAU * k / 8
        blob("leaf", col, top + Vector((38.0 * cos(a), 38.0 * sin(a), -6.0)), 30.0,
             sz=0.16, sub=1, jit=0.06)
    blob("leaf_light", col, top + Vector((0, 0, 6.0)), 34.0, sz=0.35, sub=2, jit=0.05)
    for k in range(7):
        a = TAU * k / 7
        blob("puff", COL["nubes"], top + Vector((70.0 * cos(a), 70.0 * sin(a), -22.0)),
             42.0, sz=0.6, sub=2, jit=0.05)
    cloud_mass(x, y, z0 + 14.0, 70.0, n=7)


def knock_up(x, y, z0, z1):
    """Corriente Ascendente: chorro de agua con espiral de nubes."""
    col = COL["hitos"]
    axis = [Vector((x + 6.0 * sin(i * 0.3), y + 6.0 * cos(i * 0.27), z0 + (z1 - z0) * i / 29.0))
            for i in range(30)]
    tube_var("water", col, axis, [10.0 - 4.0 * i / 29.0 for i in range(30)], sides=8)
    for i in range(80):
        t = i / 79.0
        a = TAU * 3.5 * t
        rho = 46.0 * (1.0 - 0.6 * t) + 14.0
        blob("puff", COL["nubes"], (x + rho * cos(a), y + rho * sin(a), z0 + (z1 - z0) * t),
             16.0 + 12.0 * sin(t * pi), sz=0.8, sub=2, jit=0.06)
    cloud_mass(x, y, z1, 62.0, n=7)
    cloud_mass(x, y, z0 + 8.0, 80.0, n=6)


def mini_islet(x, y, z, r):
    col = COL["hitos"]
    cyl("grass", col, (x, y, z - 1.2), r, r * 0.93, 2.4, seg=14)
    h = r * 1.1
    cyl("rock", col, (x, y, z - 2.4 - h / 2), r * 0.12, r * 0.92, h, seg=12)
    off = random.uniform(0.0, TAU)
    for k in range(7):
        a = off + TAU * k / 7
        blob("puff", COL["nubes"], (x + r * 0.75 * cos(a), y + r * 0.75 * sin(a), z - 2.4 - r * 0.2),
             r * 0.38, sz=0.65, sub=1, jit=0.06)
    blob("puff", COL["nubes"], (x, y, z - 2.4 - r * 0.55), r * 0.55, sz=0.7, sub=1, jit=0.06)
    kind = random.choice(["tree", "tree", "pine", "ruin", "dome", "mushroom"])
    if kind == "tree" or (kind in ("dome", "mushroom") and r < 28.0):
        tree(col, x, y, z, s=random.uniform(0.7, 1.0), kind="round")
    elif kind == "pine":
        for k in range(3):
            a = TAU * k / 3
            tree(col, x + r * 0.4 * cos(a), y + r * 0.4 * sin(a), z, s=0.8, kind="pine")
    elif kind == "ruin":
        for k in range(3):
            a = TAU * k / 3 + 0.4
            hh = random.choice([10.0, 16.0, 22.0])
            cyl("marble", col, (x + r * 0.45 * cos(a), y + r * 0.45 * sin(a), z + hh / 2), 2.0, 2.0, hh, seg=8)
    elif kind == "dome":
        dome_house(col, x, y, z, 8.0, 7.0, random.uniform(0.0, TAU), "plaster", "dome_pink")
    else:
        mushroom(col, x, y, z, s=0.9, cap="cloth_red", rz=random.uniform(0.0, TAU))


giant_vine(VINE_XY[0], VINE_XY[1], SEA_Z - 5.0, 620.0)
knock_up(KNOCK_XY[0], KNOCK_XY[1], SEA_Z + 4.0, 250.0)

FIXED = [(VINE_XY[0], VINE_XY[1], 170.0), (KNOCK_XY[0], KNOCK_XY[1], 150.0)]
placed_islets = 0  # V24: islotes flotantes eliminados

# -----------------------------------------------------------------------------
# MAR DE NUBES: suave, blanco, con valles azulados y cumulos
# -----------------------------------------------------------------------------
_P = [[random.uniform(0.0, TAU) for _ in range(3)] for _ in range(3)]


def billow(x, y, p):
    return 0.5 + 0.5 * (0.65 * sin(x + p[0]) * cos(y * 0.9 + p[1]) + 0.35 * sin(0.7 * x + 0.8 * y + p[2]))


mounds = [(SPEC[n]["cx"], SPEC[n]["cy"], 30.0, SPEC[n]["R"] * 1.15) for n in SPEC]
mounds += [(px_, py_, 26.0, 75.0) for (px_, py_) in PIERS]
for k in range(14):
    a = TAU * k / 14 + 0.2
    mounds.append((1450.0 * cos(a), 1450.0 * sin(a), random.uniform(70.0, 110.0),
                   random.uniform(230.0, 300.0)))


# Sin nubes sueltas en el mar: solo islas, nubes de las islas y raices gigantes.

# -----------------------------------------------------------------------------
# ARCOIRIS AL FONDO
# -----------------------------------------------------------------------------
# (arcoiris eliminado en V24)

# -----------------------------------------------------------------------------
# CONTENIDO JUGABLE (V24): zonas, NPCs, tiendas, mobs, jefes y teleports
# Cada punto es un Empty con propiedades; se exporta skypiea_v24_zonas.json
# -----------------------------------------------------------------------------
CONTENT = []


def point(kind, name, x, y, z, **props):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_type = "SPHERE"
    ob.empty_display_size = 3.0
    ob.location = (x, y, z)
    ob["kind"] = kind
    for k, v in props.items():
        ob[k] = v
    COL["marcadores"].objects.link(ob)
    CONTENT.append(dict(kind=kind, name=name, pos=[round(x, 1), round(y, 1), round(z, 1)], **props))


def at(name, ang_deg, r, lift=0.0):
    I = ISLAND[name]
    a = radians(ang_deg)
    x, y = I["cx"] + r * cos(a), I["cy"] + r * sin(a)
    return x, y, I["top"](x, y) + lift


def _ring(col, cx, cy, z, r, mat, h=0.6, seg=28):
    pts = [Vector((cx + r * cos(TAU * k / seg), cy + r * sin(TAU * k / seg), z + h))
           for k in range(seg + 1)]
    tube(mat, col, pts, 0.7, sides=5)


def pad(col, x, y, z, r=6.0):
    cyl("glow", col, (x, y, z + 0.4), r, r, 0.8, seg=24)
    _ring(col, x, y, z + 0.8, r + 1.6, "gold")


# --- Teleports: un pad en cada puente de cada isla (red completa) ----------
for _isl in LAND:
    for _L in LAND[_isl]:
        _x, _y = _L["x"], _L["y"]
        _z = ISLAND[_isl]["top"](_x, _y)
        pad(COL[_isl] if _isl in COL else COL["puentes"], _x, _y, _z)
        point("teleport", "TP_%s_a_%s" % (_isl, _L["other"]), _x, _y, _z + 3,
              destino=_L["other"], origen=_isl)

# --- UPPER YARD: hub seguro -------------------------------------------------
_UT = ISLAND["UpperYard"]["top"]
point("spawn", "SPAWN_Upper_Yard", *at("UpperYard", 270, 100, 2), zona="Upper Yard", seguro=True)
point("npc", "NPC_Guia_del_Cielo", *at("UpperYard", 45, 60, 2),
      mision="Bienvenidos_a_Skypiea", nivel_req=1, recompensa_dials=500)
point("shop", "TIENDA_Mercado", *at("UpperYard", 225, 185, 3),
      venta="Pociones_de_Viento;Dials_de_Cielo;Armas_Basicas", moneda="Dial")
point("npc", "NPC_Sacerdote_de_Jaya", *at("UpperYard", 120, 185, 2),
      servicio="curacion_y_resurreccion")
point("npc", "NPC_Pescador_Angel", *at("UpperYard", 22, 226, 2),
      mision="Perlas_de_Angel_Beach", nivel_req=5)
point("npc", "NPC_Banquero_Dial", *at("UpperYard", 135, 120, 2), servicio="banco_de_Dials")
point("savepoint", "SAVE_Upper_Yard", *at("UpperYard", 90, 40, 2))
point("zone", "ZONA_Upper_Yard", 0.0, 0.0, _UT(0.0, 0.0) + 30, nombre="Upper Yard",
      nivel="1-20", seguro=True, pvp=False)

# --- SELVA: caza y recoleccion ----------------------------------------------
_S = ISLAND["Selva"]
point("npc", "NPC_Guardabosques", _S["cx"] + 6, _S["cy"] - 4, _S["top"](_S["cx"], _S["cy"]) + 36,
      mision="Semillas_de_la_Selva", nivel_req=10, recompensa_xp=800)
for _ang in (20, 95, 170, 245, 320):
    _x, _y, _z = at("Selva", _ang, 95)
    ring_hostile = _ring(COL["Selva"], _x, _y, _z + 0.3, 7.0, "cloth_red")
    point("mob_spawn", "SPAWN_Bestia_Selva_%d" % _ang, _x, _y, _z,
          mob="Bestia_de_la_Selva", nivel=12, cantidad=4, respawn_s=30)
for _ang in (40, 80, 120, 160, 200, 240, 280, 320):
    _x, _y, _z = at("Selva", _ang, 62)
    blob("glow", COL["Selva"], (_x, _y, _z + 3.0), 2.2, sub=1, jit=0.0)
    point("resource", "NODO_Fruta_de_Jaya_%d" % _ang, _x, _y, _z + 3.0,
          recurso="Fruta_de_Jaya", respawn_s=60)
point("zone", "ZONA_Selva", _S["cx"], _S["cy"], _S["top"](_S["cx"], _S["cy"]) + 30,
      nombre="Selva", nivel="10-30", seguro=False, pvp=False)

# --- CAMPANA: torre del faro (desafio) ---------------------------------------
_C = ISLAND["Campana"]
point("npc", "NPC_Campanero", *at("Campana", 270, 44, 2),
      mision="Toque_de_Campana", nivel_req=30)
point("dungeon", "TORRE_del_Faro", _C["cx"], _C["cy"], _C["top"](_C["cx"], _C["cy"]) + 120,
      pisos=10, nivel="30-50", recompensa="Dials_y_Cofre_del_Faro")
point("savepoint", "SAVE_Posada_Campana", *at("Campana", 100, 92, 2))
for _ang in (150, 210):
    _x, _y, _z = at("Campana", _ang, 66)
    point("resource", "NODO_Harina_de_Nube_%d" % _ang, _x, _y, _z + 20.0,
          recurso="Harina_de_Nube", respawn_s=90)
for _ang in (60, 180, 300):
    _x, _y, _z = at("Campana", _ang, 135)
    _ring(COL["Campana"], _x, _y, _z + 0.3, 7.0, "cloth_red")
    point("mob_spawn", "SPAWN_Vigilante_Campana_%d" % _ang, _x, _y, _z,
          mob="Vigilante_de_Campana", nivel=35, cantidad=3, respawn_s=40)
point("zone", "ZONA_Campana", _C["cx"], _C["cy"], _C["top"](_C["cx"], _C["cy"]) + 30,
      nombre="Campana", nivel="30-50", seguro=False, pvp=False)

# --- RUINAS: mazmorra y jefe Shandora ----------------------------------------
_R = ISLAND["Ruinas"]
point("npc", "NPC_Arqueologo", *at("Ruinas", 180, 130, 2),
      mision="Historia_de_Shandora", nivel_req=40)
_rz = _R["top"](_R["cx"], _R["cy"])
_ring(COL["Ruinas"], _R["cx"], _R["cy"], _rz + 1.0, 46.0, "gold")
point("boss", "BOSS_Guerrero_Shandiano", _R["cx"], _R["cy"], _rz + 44.0,
      nivel=45, drop="Fragmento_de_Campana_de_Oro", respawn_s=900)
for _ang in (60, 150, 240, 330):
    _x, _y, _z = at("Ruinas", _ang, 100)
    _ring(COL["Ruinas"], _x, _y, _z + 0.3, 7.0, "cloth_red")
    point("mob_spawn", "SPAWN_Soldado_Shandiano_%d" % _ang, _x, _y, _z,
          mob="Soldado_Shandiano", nivel=42, cantidad=4, respawn_s=40)
point("zone", "ZONA_Ruinas", _R["cx"], _R["cy"], _rz + 30,
      nombre="Ruinas Shandora", nivel="40-60", seguro=False, pvp=False)

# --- TORMENTA: evento de tormenta y jefe ---------------------------------------
_T = ISLAND["Tormenta"]
_tz = _T["top"](_T["cx"], _T["cy"])
_ring(COL["Tormenta"], _T["cx"], _T["cy"], _tz + 1.0, 50.0, "gold")
point("boss", "BOSS_Tormenta_Viviente", _T["cx"], _T["cy"], _tz + 8.0,
      nivel=80, evento="EVENTO_Tormenta", drop="Llave_del_Trueno", respawn_s=1800)
for _k, _r in enumerate(rods):
    point("rod", "PARARRAYOS_%d" % _k, _r.x, _r.y, _r.z,
          efecto="drena_escudo_del_boss", danio_al_tocar=True)
for _ang in (0, 90, 180, 270):
    _x, _y, _z = at("Tormenta", _ang, 180)
    point("mob_spawn", "SPAWN_Cumulonimbo_%d" % _ang, _x, _y, _z + 20.0,
          mob="Cumulonimbo_Menor", nivel=75, cantidad=3, respawn_s=45)
point("event", "EVENTO_Tormenta", _T["cx"], _T["cy"], _T["z"] + 120.0,
      intervalo_s=180, rayos=9, duracion_s=10, sincronizado_con="eventos_trueno en el JSON")
point("zone", "ZONA_Tormenta", _T["cx"], _T["cy"], _tz + 30,
      nombre="Tormenta", nivel="70+", seguro=False, pvp=False)

# --- PUERTA DEL CIELO: endgame ---------------------------------------------------
_P = ISLAND["Puerta"]
_pz = _P["top"](_P["cx"], _P["cy"])
point("gate", "PUERTA_del_Cielo", _P["cx"], _P["cy"] - 8.0, _P["top"](_P["cx"], _P["cy"] - 8.0) + 4,
      requiere="Llave_del_Trueno", abre_al_derrotar="BOSS_Tormenta_Viviente")
_ring(COL["Puerta"], _P["cx"], _P["cy"], _pz + 1.0, 40.0, "gold")
point("boss", "BOSS_Guardian_de_la_Puerta", _P["cx"], _P["cy"], _pz + 6.0,
      nivel=95, drop="Ala_de_Jaya", respawn_s=3600)
for _ang in (200, 260, 320):
    _x, _y, _z = at("Puerta", _ang, 62)
    point("mob_spawn", "SPAWN_Guardia_Celeste_%d" % _ang, _x, _y, _z,
          mob="Guardia_Celeste", nivel=90, cantidad=3, respawn_s=45)
point("zone", "ZONA_Puerta", _P["cx"], _P["cy"], _pz + 30,
      nombre="Puerta del Cielo", nivel="90+", seguro=False, pvp=False)

# --- GRAN JUDIA: ruta de escalada ---------------------------------------------
_x0, _y0 = VINE_XY
_z0, _z1 = SEA_Z - 5.0, 620.0
def _judia(t):
    return (_x0 + 34.0 * sin(t * 2.6 + 0.4), _y0 + 34.0 * cos(t * 2.1), _z0 + (_z1 - _z0) * t)
for _i, _t in enumerate((0.2, 0.4, 0.6, 0.8)):
    _x, _y, _z = _judia(_t)
    point("checkpoint", "CHECK_Judia_%d" % (_i + 1), _x, _y, _z, orden=_i + 1)
_x, _y, _z = _judia(1.0)
point("chest", "COFRE_Cima_de_la_Judia", _x, _y, _z + 8.0, recompensa="Fruta_Rara", nivel_req=50)
point("route", "RUTA_Gran_Judia", _x0, _y0, _z0, nombre="Gran Judia", nivel="50-80",
      mision="Escalar_la_Gran_Judia")

# --- CORRIENTE ASCENDENTE: lanzador -------------------------------------------
pad(COL["hitos"], KNOCK_XY[0], KNOCK_XY[1], SEA_Z + 6.0, r=10.0)
point("launcher", "LANZADOR_Corriente", KNOCK_XY[0], KNOCK_XY[1], SEA_Z + 8.0,
      destino="Puerta_del_Cielo", nivel_req=40)


# -----------------------------------------------------------------------------
# FINALIZAR GEOMETRIA AGRUPADA
# -----------------------------------------------------------------------------
for (key, colname), (bm, col) in list(BM.items()):
    if len(bm.faces) == 0 and len(bm.verts) == 0:
        bm.free()
        continue
    finalize(bm, key + "_" + colname[:2], col, [MAT[key]], smooth=(key in SMOOTH))
BM.clear()

# -----------------------------------------------------------------------------
# MARCADORES ROBLOX
# -----------------------------------------------------------------------------
def poi(name, x, y, z):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_type = "SPHERE"
    ob.empty_display_size = 4.0
    ob.location = (x, y, z)
    COL["marcadores"].objects.link(ob)


POI_LIST = [("POI_V24_UpperYard_Spawn", 0.0, -100.0, UT(0.0, -100.0) + 5.0),
            ("POI_V24_UpperYard_ArbolSagrado", 0.0, 0.0, zc + 150.0),
            ("POI_V24_UpperYard_Campanario", dist_xy["Campanario"][0], dist_xy["Campanario"][1],
             UT(*dist_xy["Campanario"]) + 5.0),
            ("POI_V24_UpperYard_Mercado", dist_xy["Mercado"][0], dist_xy["Mercado"][1],
             UT(*dist_xy["Mercado"]) + 5.0),
            ("POI_V24_UpperYard_Escenario", dist_xy["Escenario"][0], dist_xy["Escenario"][1],
             UT(*dist_xy["Escenario"]) + 5.0),
            ("POI_V24_UpperYard_Estanque", est[0], est[1], UT(*est) + 5.0),
            ("POI_V24_UpperYard_AngelBeach", 238.0 * cos(radians(BEACH_A)), 238.0 * sin(radians(BEACH_A)),
             UT(238.0 * cos(radians(BEACH_A)), 238.0 * sin(radians(BEACH_A))) + 5.0),
            ("POI_V24_GranJudia_Base", VINE_XY[0], VINE_XY[1], SEA_Z + 20.0),
            ("POI_V24_CorrienteAscendente", KNOCK_XY[0], KNOCK_XY[1], SEA_Z + 20.0)]
for name in RING + ["Puerta"]:
    S = SPEC[name]
    POI_LIST.append(("POI_V24_%s_Centro" % name, S["cx"], S["cy"],
                     ISLAND[name]["top"](S["cx"], S["cy"]) + 8.0))
POI_LIST += POI_EXTRA
for name, x, y, z in POI_LIST:
    poi(name, x, y, z)
COL["marcadores"].hide_viewport = True

root["PROJECT"] = "Skypiea / Altonube"
root["VERSION"] = VERSION
root["V24_LAYOUT"] = ("Upper Yard con playa, cascada y 4 distritos; 4 islas + Isla Puerta del Cielo; "
                      "Gran Judia, Corriente Ascendente, Campana de Oro, islotes flotantes")
root["UNITS"] = "1 Blender unit = 1 stud"

print("=" * 72)
print("SKYPIEA V24 GENERADO en " + ROOT_NAME)
print("Islas: UpperYard, " + ", ".join(RING) + ", Puerta")
print("Puentes: %d | pilares: %d | islotes: %d" % (len(BRIDGES), len(PIERS), placed_islets))
print("POI: " + ", ".join(p[0] for p in POI_LIST))
print("=" * 72)


'''


# ---- Fuente de Sabaody v14 (embebida, sin efectos globales) ----
V48_SABAODY_SOURCE = r'''"""SABAODY v4 — Arrecife Lunar (Blender 5.x, 1 unidad = 1 stud).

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

if False:
    main()
'''


# ==========================================================================
# HUB ISLA V48 - integracion de Skypiea V24 y Sabaody v14
# ==========================================================================

# Escalas aplicadas al mapa completo al integrarlo en el anillo (tamano de
# referencia: radio ~420 studs de las islas de mision). Son estimaciones y
# deben ajustarse tras medir la isla en Blender.
V48_SKY_SCALE = 0.60
V48_SABA_SCALE = 1.00


def _v48_take_over(colls_before, label, scale):
    """Mueve lo creado durante la construccion a la coleccion del hub y lo escala."""
    bpy.context.view_layer.update()
    created = [c for c in bpy.data.collections if c not in colls_before]
    root = group(f"Isla_{label}", (0.0, 0.0, 0.0))
    moved = []
    for col in created:
        for obj in list(col.objects):
            col.objects.unlink(obj)
            _target[0].objects.link(obj)
            moved.append(obj)
    for col in created:
        bpy.data.collections.remove(col)
    if scale != 1.0:
        # Solo los objetos raiz: los hijos heredan la escala de su padre.
        S = Matrix.Diagonal((scale, scale, scale, 1.0))
        dentro = set(moved)
        for obj in moved:
            if obj.parent is None or obj.parent not in dentro:
                obj.matrix_world = S @ obj.matrix_world
    print(f"[v48] {label}: {len(moved)} objetos integrados (escala {scale})")
    return root


def _v48_build_sabaody(ns, seed):
    """Equivalente a main() de Sabaody, sin reiniciar la escena ni exportar."""
    w = ns["World"](int(seed))
    w.root = bpy.data.collections.new("Sabaody_v48_obras")
    w.groves = []
    w.nextno = 2
    ns["build_terrain"](w)
    ns["build_roads"](w)
    ns["build_puerto"](w)
    ns["build_mercado"](w)
    ns["build_gran_manglar"](w)
    ns["build_parque"](w)
    ns["build_subastas"](w)
    ns["build_marina"](w)
    ns["build_coliseo"](w)
    ns["build_gruta"](w)
    ns["build_manglares"](w)
    ns["build_distrito_raices"](w)
    ns["build_costa"](w)
    ns["build_flora"](w)
    ns["build_domo"](w)
    ns["build_burbujas"](w)
    ns["build_detalle"](w)
    ns["build_senderos"](w)
    ns["build_cascadas"](w)
    topz = w.gz(*ns["TOWER"]) + 3.0 + ns["RETO_STEPS"] * 3.2 + 10
    ns["build_gameplay"](w, topz)
    ns["build_escondites"](w)
    w.flush()


def v48_skypiea_island(seed):
    before = set(bpy.data.collections)
    ns = {"__name__": "_v48_skypiea", "_HUB_SEED": int(seed)}
    exec(compile(V48_SKYPIEA_SOURCE, "<skypiea_v24_embebido>", "exec"), ns, ns)
    return _v48_take_over(before, "Skypiea", V48_SKY_SCALE)


def v48_sabaody_island(seed):
    before = set(bpy.data.collections)
    ns = {"__name__": "_v48_sabaody"}
    exec(compile(V48_SABAODY_SOURCE, "<sabaody_v14_embebido>", "exec"), ns, ns)
    _v48_build_sabaody(ns, seed)
    return _v48_take_over(before, "Sabaody", V48_SABA_SCALE)




# ==========================================================================
# HUB ISLA V49 - Arabasta mejorada (Arenal Carmesi)
# Capa nueva sobre v45_alabasta_island: mismos nombres de Empties y zonas.
# Anade dunas, minaretes, banderas, palmeras en calles y formaciones rocosas.
# ==========================================================================

V49_DUNE_TONES = [(224, 184, 116), (245, 220, 166), (214, 170, 112), (200, 150, 96)]


def v49_dune_field(root, seed):
    """Dunas irregulares fuera de la ciudad, el oasis y el cañon."""
    rng = random.Random(seed + 4907)
    placed = 0
    tries = 0
    while placed < 48 and tries < 4000:
        tries += 1
        a = rng.uniform(0.0, 2.0 * math.pi)
        d = rng.uniform(190.0, 330.0)
        x, y = d * math.cos(a), d * math.sin(a)
        if -30.0 < x < 330.0 and -175.0 < y < 175.0:
            continue
        if math.hypot(x + 103.0, y - 226.0) < 115.0:
            continue
        if x < -170.0 and -200.0 < y < 200.0:
            continue
        if math.hypot(x - 286.0, y + 170.0) < 80.0 or math.hypot(x - 305.0, y - 214.0) < 80.0:
            continue
        r = rng.uniform(34.0, 72.0)
        ico(f"V49_Duna{placed:02d}", r, (x, y, r * 0.10), rng.choice(V49_DUNE_TONES), root,
            scale=(rng.uniform(1.4, 2.2), rng.uniform(0.8, 1.2), rng.uniform(0.18, 0.30)),
            sub=1, smooth=True, rough=0.95)
        placed += 1
    return placed


def v49_minaret(root, name, x, y, h=48.0):
    """Minarete de arenisca con anillos doradas, balcon y remate azul."""
    cyl(f"{name}_Fuste", 3.4, h, (x, y, h / 2), V45_IVORY, root, verts=14)
    for k, z in enumerate((h * 0.35, h * 0.62, h * 0.85)):
        torus(f"{name}_Anillo{k}", 4.2, 0.7, (x, y, z), V45_BRASS, root, ns=18, nm=4)
    cyl(f"{name}_Balcon", 5.2, 1.6, (x, y, h + 0.6), V45_SAND_PALE, root, verts=16)
    ball(f"{name}_Cupula", 4.6, (x, y, h + 4.0), V45_AZURE, root, scale=(1, 1, 1.3), rough=0.35)
    cone(f"{name}_Punta", 0.8, 0.0, 9.0, (x, y, h + 10.5), V45_BRASS, root, verts=8, glow=0.4)


def v49_flag(root, name, x, y, z, pole_h=14.0):
    """Asta con bandera de tela: azul y rojo de Alubarna."""
    cyl(f"{name}_Asta", 0.35, pole_h, (x, y, z + pole_h / 2), V45_BRASS, root, verts=6)
    box(f"{name}_Tela", (7.0, 0.25, 4.0), (x + 3.6, y, z + pole_h - 2.0), V45_RED, root, bevel=0.0)
    box(f"{name}_Franja", (7.0, 0.27, 1.4), (x + 3.6, y, z + pole_h - 0.4), V45_AZURE, root, bevel=0.0)


def v49_arabasta_extras(root, seed):
    v49_dune_field(root, seed)
    # Minaretes en las esquinas de la muralla y banderas en las torres del palacio.
    for i, (mx, my) in enumerate(((60.0, -122.0), (268.0, -120.0), (272.0, 130.0), (52.0, 138.0))):
        v49_minaret(root, f"V49_Minarete{i}", mx, my)
    for i, (sx, sy) in enumerate(((-1, -1), (-1, 1), (1, -1), (1, 1))):
        tx, ty = 177.0 + sx * 55.0, 44.0 + sy * 33.0
        v49_flag(root, f"V49_BanderaTorre{i}", tx, ty, 74.0)
    v49_flag(root, "V49_BanderaCentral", 177.0, 44.0, 112.0, pole_h=16.0)
    # Palmeras en las calles de acceso y a la orilla del cañon.
    rng = random.Random(seed + 4908)
    for (px, py) in ((-300.0, 62.0), (-300.0, -62.0), (-230.0, 66.0), (-230.0, -66.0),
                     (-160.0, 60.0), (-160.0, -60.0), (206.0, -150.0), (286.0, -170.0)):
        palm2(root, px, py, rng)
    # Formaciones rocosas en el borde del desierto.
    for i, (rx, ry) in enumerate(((-250.0, -230.0), (-180.0, 240.0), (120.0, 255.0),
                                  (330.0, 60.0), (-330.0, 190.0))):
        v13_rock_spire(root, f"V49_Penasco{i}", rx, ry, 18.0, 46.0, V45_SAND_DARK,
                       V45_SAND_PALE, seed=i + 3)
    return root


def v49_arabasta_island(seed):
    """Arabasta V49: base de v45 con dunas, minaretes, banderas y roca."""
    root = v45_alabasta_island(seed)
    v49_arabasta_extras(root, seed)
    print("[v49] Arabasta: dunas, minaretes y banderas anadidas")
    return root


MISSIONS = (
    _v17_mission_spec(0,"Isla_Arabasta","Arabasta",v49_arabasta_island,
                     (218,172,105),(229,205,158),(92,63,43)),
    _v17_mission_spec(1,"Isla_Skypiea","Skypiea",v48_skypiea_island,
                     (145,160,174),(210,218,224),(75,82,94)),
    _v17_mission_spec(2,"Isla_Enies_Lobby","Enies_Lobby",v46_enies_lobby_island,
                     (145,160,174),(210,218,224),(75,82,94)),
    _v17_mission_spec(3,"Isla_Triller_Park","Triller_Park",v46_thriller_park_island,
                     (145,160,174),(210,218,224),(75,82,94)),
    _v17_mission_spec(4,"Isla_Sabaody","Sabaody",v48_sabaody_island,
                     (145,160,174),(210,218,224),(75,82,94)),
    _v17_mission_spec(5,"Isla_Marine_Ford","Marine_Ford",v44_wrap("Marine_Ford",v45_marineford_island),
                     (79,111,157),(224,230,238),(74,83,101)),
)

VERSION = "v49"


if __name__ == "__main__":
    main()

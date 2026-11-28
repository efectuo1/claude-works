"""
Hub de entrada v2: la isla central completa para claude-works (Blender 5.x).
Archivo: hub_isla_v2.py. Si en la consola no ves "[hub_isla] versión v2", estás ejecutando un texto viejo.

Cómo usarlo
  1. En Blender, pestaña Scripting -> Open -> elige este archivo -> Run Script.
  2. Borra la escena, crea la isla y deja la vista en "Material Preview" para ver los colores.
  3. Exporta FBX a OUT_DIR: hub_completo.fbx y un FBX por zona (isla, plaza, modalidades,
     tienda, ruleta, tableros, naturaleza). Se importan en Roblox Studio (File > Import 3D).

Convenciones
  - 1 unidad de Blender = 1 stud de Roblox. Z es la altura (el FBX sale con Y de altura).
  - El centro de la plaza es el origen. Oeste = modalidades, este = tienda,
    norte (+Y) = ruleta, sur (-Y) = tableros, igual que MapLayout.luau.
  - Solo la colección "Hub" se exporta. "Vista" (mar, sol, cámara) es solo para mirar.
  - Todo se construye con datos de malla (bmesh), sin depender de la vista ni de operadores.
"""

import math
import os
import random

import bmesh
import bpy
from mathutils import Vector

VERSION = "v2"
OUT_DIR = os.path.expanduser("~/claude-works-blender-out")
SEED = 7
DENSITY = 1.0  # 0.5 = la mitad de árboles, flores y rocas si Studio va lento

ISLAND_R = 100.0
PLAZA_R = 22.0
PATCH_DIST = 66.0
PATCH_R = 26.0
DIRS = {"oeste": (-1, 0), "este": (1, 0), "norte": (0, 1), "sur": (0, -1)}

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

FOUNTAIN_TIERS = [10.0, 7.8, 5.8, 4.0, 2.4]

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
        mat.use_nodes = True  # en versiones nuevas ya viene activado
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
    mat.diffuse_color = lin(rgb)  # para la vista sólida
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
                pass  # cara repetida
    return build


def box(name, size, loc, rgb, parent=None, rot=(0.0, 0.0, 0.0), **kw):
    sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
    verts = [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz),
             (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return solid(name, _pydata(verts, faces), loc, rgb, parent, rot, **kw)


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
    """Triángulo del hastial (la pared bajo el tejado), con grosor en X."""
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
    box(f"{name}_Cuerpo", sz(6, 6, 4.6), at(0, 0, 3.1), WOOD, root, rough=0.85)
    for x in (-3, 3):
        for y in (-3, 3):
            box(f"{name}_Poste", sz(0.6, 0.6, 4.7), at(x, y, 3.1), WOOD_DARK, root, rough=0.85)
    for side in (-1, 1):
        for z in (2.2, 3.4, 4.6):
            box(f"{name}_Tablon", sz(5.9, 0.15, 0.16), at(0, side * 3.02, z), PLANK, root, rough=0.85)
            box(f"{name}_TablonLado", sz(0.15, 5.9, 0.16), at(side * 3.02, 0, z), PLANK, root, rough=0.85)
    # Puerta con marco, pomo, escalones y farol
    box(f"{name}_Marco", sz(2.3, 0.3, 3.7), at(0, -3.05, 2.65), WOOD_DARK, root)
    box(f"{name}_Puerta", sz(1.7, 0.3, 3.3), at(0, -3.15, 2.45), DOOR, root)
    ball(f"{name}_Pomo", 0.14 * s, at(0.55, -3.35, 2.4), GOLD, root, glow=0.6)
    box(f"{name}_Escalon1", sz(3.2, 1.5, 0.4), at(0, -3.9, 0.2), STONE, root, rough=0.95)
    box(f"{name}_Escalon2", sz(2.6, 1.0, 0.8), at(0, -4.1, 0.4), STONE, root, rough=0.95)
    ball(f"{name}_Farol", 0.38 * s, at(1.75, -3.35, 3.6), LAMP_GLOW, root, glow=4.0)
    # Ventanas con marco y maceta
    for x in (-2.0, 2.0):
        box(f"{name}_MarcoV", sz(1.9, 0.2, 1.9), at(x, -3.05, 3.7), WOOD_DARK, root)
        box(f"{name}_Ventana", sz(1.5, 0.2, 1.5), at(x, -3.15, 3.7), WINDOW, root, glow=2.0)
        box(f"{name}_Maceta", sz(1.7, 0.5, 0.45), at(x, -3.45, 2.7), WOOD_DARK, root)
        for k in (-0.5, 0.0, 0.5):
            ball(f"{name}_Flor", 0.2 * s, at(x + k, -3.45, 3.05), RAINBOW[int((x + k + 5) * 3) % len(RAINBOW)], root, glow=0.8)
    for side in (-1, 1):
        box(f"{name}_VentanaLado", sz(0.2, 1.5, 1.5), at(side * 3.1, 0, 3.7), WINDOW, root, glow=2.0)
    # Cartel sobre la puerta
    box(f"{name}_Cartel", sz(3.6, 0.3, 0.9), at(0, -3.4, 5.05), accent, root, glow=accent_glow)
    # Tejado a dos aguas con alero, cumbrera y hastiales
    pitch = math.radians(42)
    half = 3.35
    rise = half * math.tan(pitch)
    length = half / math.cos(pitch)
    for side, tag in ((-1, "A"), (1, "B")):
        box(f"{name}_Tejado{tag}", sz(7.8, length, 0.55), at(0, side * half / 2, 5.4 + rise / 2 + 0.15), ROOF, root, rot=(-side * pitch, 0.0, 0.0))
        box(f"{name}_Alero{tag}", sz(7.9, 0.4, 0.45), at(0, side * (half + 0.15), 5.35), ROOF_DARK, root)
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


# ---------- Zonas ----------
def island():
    root = group("Isla", (0, 0, 0))
    cyl("Cesped", ISLAND_R, 3.0, (0, 0, -1.5), GRASS, root, verts=72, rough=0.9)
    cyl("Terraza1", ISLAND_R + 9, 4.0, (0, 0, -5.0), GRASS_2, root, verts=72, rough=0.9)
    cyl("Terraza2", ISLAND_R + 18, 4.0, (0, 0, -9.0), GRASS_3, root, verts=72, rough=0.9)
    cyl("Roca", ISLAND_R + 24, 5.0, (0, 0, -13.5), CLIFF, root, verts=72, rough=0.95)
    cone("RocaBase", 30.0, ISLAND_R + 24, 55.0, (0, 0, -43.5), CLIFF_DARK, root, verts=72, rough=0.95)
    rng = random.Random(SEED + 1)
    for index in range(46):
        angle = index * 2 * math.pi / 46 + rng.uniform(-0.06, 0.06)
        radius = ISLAND_R + rng.uniform(18, 26)
        size = rng.uniform(4.0, 9.0)
        ico(f"RocaBorde{index:02d}", size, (math.cos(angle) * radius, math.sin(angle) * radius, rng.uniform(-14, -6)),
            CLIFF if index % 2 else CLIFF_DARK, root, scale=(1.0, 1.0, rng.uniform(0.7, 1.2)), rough=0.95)
    for index in range(16):
        angle = index * 2 * math.pi / 16 + rng.uniform(-0.1, 0.1)
        radius = ISLAND_R + rng.uniform(-3, 8)
        crystals(f"CristalesBorde{index:02d}", (math.cos(angle) * radius, math.sin(angle) * radius, -2.0), rng, count=rng.randint(3, 5))
    return root


def plaza():
    root = group("PlazaCentral", (0, 0, 0))
    cyl("Suelo", PLAZA_R, 0.5, (0, 0, 0.25), SAND_LIGHT, root, verts=48, rough=0.95)
    rng = random.Random(SEED + 2)
    for index in range(30):
        angle = index * 2 * math.pi / 30
        ico(f"PiedraPlaza{index:02d}", 1.5, (math.cos(angle) * (PLAZA_R - 0.4), math.sin(angle) * (PLAZA_R - 0.4), 0.5),
            STONE_RING[index % 3], root, scale=(1.0, 1.0, 0.55), rough=0.9)
    for index in range(12):
        angle = index * 2 * math.pi / 12
        box(f"Baldosa{index:02d}", (2.4, 2.4, 0.2), (math.cos(angle) * 17, math.sin(angle) * 17, 0.55), RAINBOW[index % len(RAINBOW)],
            root, rot=(0.0, 0.0, angle), glow=2.2, rough=0.3)
    # Fuente de cinco pisos con chorro, gema y luciérnagas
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
    return root


def patches():
    """Cuatro círculos de arena con anillo de piedras, caminos y arcos de entrada."""
    root = group("CirculosArena", (0, 0, 0))
    rng = random.Random(SEED + 3)
    for tag, (dx, dy) in DIRS.items():
        cx, cy = dx * PATCH_DIST, dy * PATCH_DIST
        cyl(f"Arena_{tag}", PATCH_R, 0.4, (cx, cy, 0.2), SAND, root, verts=48, rough=0.95)
        for index in range(26):
            angle = index * 2 * math.pi / 26 + rng.uniform(-0.04, 0.04)
            ico(f"PiedraArena_{tag}{index:02d}", rng.uniform(1.2, 1.9), (cx + math.cos(angle) * (PATCH_R - 0.4), cy + math.sin(angle) * (PATCH_R - 0.4), 0.45),
                STONE_RING[index % 3], root, scale=(1.0, 1.0, 0.6), rough=0.9)
        # Camino de losas desde la plaza
        start, end = PLAZA_R + 1.5, PATCH_DIST - PATCH_R - 1.0
        steps = int((end - start) / 3.6)
        for index in range(steps + 1):
            d = start + index * 3.6
            for lateral in (-2.4, 0.0, 2.4):
                px = dx * d + (-dy) * lateral
                py = dy * d + dx * lateral
                cyl(f"Losa_{tag}{index}_{int(lateral)}", 1.6, 0.3, (px, py, 0.2), STONE_DARK if (index + int(lateral)) % 2 else STONE, root, verts=8, rough=0.95)
        for side in (-1, 1):
            d = (start + end) / 2 + 2
            lamp(f"FarolaCamino_{tag}{side}", (dx * d + (-dy) * side * 6, dy * d + dx * side * 6, 0.2))
    return root


def modes_zone():
    """Oeste: tres casas de modalidad con su pad de entrada delante."""
    root = group("ZonaModalidades", (0, 0, 0))
    cx = -PATCH_DIST
    specs = (("Oleadas", 13, GREEN_PAD), ("Jefes", 0, RED_PAD), ("Proximamente", -13, GREY_PAD))
    for tag, y, rgb in specs:
        cabin(f"Casa_{tag}", (cx - 8, y, 0.4), yaw=math.pi / 2, s=1.6, accent=rgb, accent_glow=1.5 if tag != "Proximamente" else 0.0)
        pad(f"Pad_{tag}", (cx + 2.5, y, 0.4), rgb)
    arch("Arco_Modalidades", (cx + 24, 0, 0), math.pi / 2, GREEN_PAD)
    crate("Cajas_Modalidades1", (cx - 6, 21, 0.4), 2.4, 0.4)
    crate("Cajas_Modalidades2", (cx - 6, -21, 0.4), 2.0, -0.3)
    barrel("Barril_Modalidades1", (cx - 6, 24, 0.4))
    barrel("Barril_Modalidades2", (cx - 6, -24, 0.4))
    return root


def shop_zone():
    """Este: casa de la tienda y puestos de mercado."""
    root = group("ZonaTienda", (0, 0, 0))
    cx = PATCH_DIST
    cabin("Casa_Tienda", (cx + 10, 0, 0.4), yaw=-math.pi / 2, s=2.2, accent=GOLD, accent_glow=1.5)
    stall("Puesto1", (cx - 6, 14, 0.4), -math.pi / 2)
    stall("Puesto2", (cx - 6, -14, 0.4), -math.pi / 2)
    arch("Arco_Tienda", (cx - 24, 0, 0), math.pi / 2, GOLD)
    for index, (x, y) in enumerate(((cx + 4, 16), (cx + 4, -16), (cx + 8, 20))):
        crate(f"Cajas_Tienda{index}", (x, y, 0.4), 2.2, index * 0.6)
    barrel("Barril_Tienda1", (cx + 8, -20, 0.4))
    barrel("Barril_Tienda2", (cx + 10, -22, 0.4))
    return root


def wheel_zone():
    """Norte: gran ruleta con sus gajos de colores, aro dorado y puntero."""
    root = group("ZonaRuleta", (0, 0, 0))
    cy = PATCH_DIST
    cyl("PlataformaRuleta", 13.0, 1.2, (0, cy, 0.9), STONE_DARK, root, verts=40, rough=0.95)
    cyl("PlataformaRuletaTop", 11.0, 0.4, (0, cy, 1.7), STONE, root, verts=40, rough=0.95)
    axle_z = 17.0
    for sx in (-1, 1):
        for sy in (-1, 1):
            lean = math.radians(28.5)
            # Cada pata se inclina hacia el eje de la rueda.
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
    cyl("PlataformaTableros", 20.0, 0.6, (0, cy, 0.7), STONE_DARK, root, verts=40, rough=0.95)
    for index, x in enumerate((-16, 0, 16)):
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
    """Fila de estrellas y gemas flotantes de colores, como en la referencia."""
    root = group("GemasFlotantes", (0, 0, 0))
    for index in range(9):
        d = 27 + index * 5.0
        x, y = d / math.sqrt(2), -d / math.sqrt(2)
        z = 4.2 + math.sin(index) * 0.9
        rgb = RAINBOW[index % len(RAINBOW)]
        if index % 2 == 0:
            star(f"Estrella{index}", 2.6, 0.9, (x, y, z), rgb, root, rot=(math.pi / 2, 0.0, index * 0.4), glow=1.6, rough=0.3)
        else:
            ico(f"Gema{index}", 1.9, (x, y, z), rgb, root, scale=(0.8, 0.8, 1.4), glow=1.8, rough=0.2)
        cyl(f"Pedestal{index}", 0.9, 0.5, (x, y, 0.25), STONE_DARK, root, verts=10)
    return root


# ---------- Naturaleza ----------
def free_spot(x, y, margin):
    r = math.hypot(x, y)
    if r < PLAZA_R + 6 + margin or r > ISLAND_R - 6 - margin:
        return False
    for dx, dy in DIRS.values():
        if math.hypot(x - dx * PATCH_DIST, y - dy * PATCH_DIST) < PATCH_R + 4 + margin:
            return False
    if r < PATCH_DIST and (abs(x) < 7 + margin or abs(y) < 7 + margin):
        return False
    if x > 20 and abs(x + y) / math.sqrt(2) < 6 + margin:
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
    sc = rng.uniform(0.85, 1.35)
    root = group(f"Arbol{index:02d}", loc, rng.uniform(0, 6.28))
    cone("Tronco", 0.95 * sc, 0.6 * sc, 4.4 * sc, (0, 0, 2.2 * sc), TRUNK, root, verts=8, rough=0.9)
    leaves = LEAVES[rng.randrange(len(LEAVES))]
    ico("Copa", 3.6 * sc, (0, 0, 6.6 * sc), leaves, root, scale=(1.0, 1.0, 0.9), sub=2, smooth=True, rough=0.9)
    ico("CopaLado", 2.5 * sc, (2.0 * sc, 0.8 * sc, 5.4 * sc), leaves, root, sub=1, rough=0.9)
    ico("CopaAlta", 2.3 * sc, (-0.6 * sc, -0.8 * sc, 9.2 * sc), leaves, root, sub=1, rough=0.9)


def pine_tree(index, loc, rng):
    sc = rng.uniform(0.9, 1.4)
    root = group(f"Pino{index:02d}", loc, rng.uniform(0, 6.28))
    cone("Tronco", 0.8 * sc, 0.6 * sc, 3.0 * sc, (0, 0, 1.5 * sc), TRUNK, root, verts=8, rough=0.9)
    color = PINES[rng.randrange(len(PINES))]
    for level, (radius, height) in enumerate(((4.4, 4.6), (3.4, 4.2), (2.3, 3.8))):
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


def nature():
    rng = random.Random(SEED + 4)
    root = group("Naturaleza", (0, 0, 0))
    for index, (x, y) in enumerate(scatter(int(46 * DENSITY), 3, rng)):
        (round_tree if index % 5 < 3 else pine_tree)(index, (x, y, 0), rng)
    for index, (x, y) in enumerate(scatter(int(26 * DENSITY), 1, rng)):
        bush(index, (x, y, 0), rng)
    for index, (x, y) in enumerate(scatter(int(26 * DENSITY), 1, rng)):
        rock(index, (x, y), rng)
    for index, (x, y) in enumerate(scatter(int(28 * DENSITY), 0, rng)):
        flower_patch(index, (x, y, 0.1), rng)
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
    cyl("Mar", 900.0, 1.0, (0, 0, -48), (70, 200, 255), None, verts=64, rough=0.1, glow=0.15)
    light = bpy.data.lights.new("Sol", "SUN")
    light.energy = 4.0
    sun = bpy.data.objects.new("Sol", light)
    sun.rotation_euler = (math.radians(50), 0.0, math.radians(35))
    vista.objects.link(sun)
    cam_data = bpy.data.cameras.new("Camara")
    cam = bpy.data.objects.new("Camara", cam_data)
    cam.location = (150, -190, 130)
    cam.rotation_euler = (Vector((0, 0, 0)) - Vector(cam.location)).to_track_quat("-Z", "Y").to_euler()
    vista.objects.link(cam)
    scene = bpy.context.scene
    scene.camera = cam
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
    """Deja la vista 3D en Material Preview, mirando la isla desde arriba."""
    try:
        for window in bpy.context.window_manager.windows:
            for area in window.screen.areas:
                if area.type != "VIEW_3D":
                    continue
                for space in area.spaces:
                    if space.type != "VIEW_3D":
                        continue
                    space.shading.type = "MATERIAL"
                    space.clip_end = 4000.0
                    region = space.region_3d
                    region.view_location = (0, 0, 0)
                    region.view_distance = 330.0
                    # La vista mira hacia el centro desde el sureste y desde arriba.
                    region.view_rotation = Vector((-1.0, 1.3, -0.9)).to_track_quat("-Z", "Y")
    except Exception as error:
        print(f"[hub_isla] no pude ajustar la vista: {error}")


def triangles(coll):
    total = 0
    for obj in coll.all_objects:
        if obj.type == "MESH":
            total += sum(len(poly.vertices) - 2 for poly in obj.data.polygons)
    return total


def export(name, coll):
    objects = list(coll.all_objects)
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
        print(f"[hub_isla] {name}.fbx  ({len(objects)} objetos, {triangles(coll)} triángulos)")
    except Exception as error:
        print(f"[hub_isla] falló la exportación de {name}: {error}")


def build():
    clear_scene()
    try:
        bpy.context.scene.name = f"Hub {VERSION}"  # se ve arriba a la derecha en Blender
    except Exception:
        pass
    scene_root = bpy.context.scene.collection
    hub = collection("Hub", scene_root)
    vista = collection("Vista", scene_root)
    zones = {name: collection(name, hub) for name in ("Isla", "Plaza", "Modalidades", "Tienda", "Ruleta", "Tableros", "Naturaleza")}

    into(zones["Isla"])
    island()
    into(zones["Plaza"])
    plaza()
    patches()
    gem_trail()
    into(zones["Modalidades"])
    modes_zone()
    into(zones["Tienda"])
    shop_zone()
    into(zones["Ruleta"])
    wheel_zone()
    into(zones["Tableros"])
    boards_zone()
    into(zones["Naturaleza"])
    nature()
    build_vista(vista)
    return hub, zones


def main():
    print(f"[hub_isla] versión {VERSION}")
    hub, zones = build()
    os.makedirs(OUT_DIR, exist_ok=True)
    preview_view()
    print(f"[hub_isla] total: {triangles(hub)} triángulos")
    export("hub_completo", hub)
    for name, coll in zones.items():
        export(name.lower(), coll)
    print(f"[hub_isla] listo. Archivos en {OUT_DIR}")


if __name__ == "__main__":
    main()

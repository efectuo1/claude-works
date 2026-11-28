"""
Hub de entrada: modelos 3D de la plaza inicial para claude-works (Blender 5.3).

Cómo usarlo
  1. En Blender, pestaña Scripting -> Open -> elige este archivo.
  2. Pulsa Run Script. Borra la escena actual y crea la colección "Hub".
  3. Exporta hub.fbx a OUT_DIR. Ese archivo se importa en Roblox Studio (File > Import 3D).

Convenciones
  - 1 unidad de Blender = 1 stud de Roblox.
  - Las medidas base son las de src/ServerScriptService/World/HubBuilder.luau antes de escalar.
    Las escalas grandes (casas de modalidad x1.6, landmarks x4-5) se aplican en Roblox, no aquí.
  - Blender usa Z como altura. El FBX se exporta con Y como altura.
  - Cada conjunto es un grupo vacío (Empty) con su origen en el suelo.
"""

import math
import os
import random

import bpy

OUT_DIR = os.path.expanduser("~/claude-works-blender-out")
OUT_FILE = os.path.join(OUT_DIR, "hub.fbx")
COLLECTION_NAME = "Hub"
RANDOM_SEED = 7  # la misma decoración en cada ejecución

# Paleta: los mismos colores que HubBuilder.luau (0-255). Blender la quiere en lineal.
WOOD = (240, 210, 160)
PLANK = (190, 150, 100)
ROOF = (225, 55, 55)
DOOR = (120, 70, 40)
WINDOW = (255, 240, 180)
FOUNTAIN_BLUE = (60, 130, 235)
FOUNTAIN_DARK = (35, 90, 200)
WATER = (120, 220, 255)
MARBLE = (230, 230, 240)
STONE_RING = [(200, 200, 215), (255, 190, 120), (170, 220, 255)]
TRUNK = (150, 90, 50)
LEAVES = [(90, 230, 90), (60, 200, 120), (150, 240, 80)]
GRASS = (70, 160, 70)
FLOWERS = [(255, 80, 160), (255, 210, 60), (80, 230, 255), (180, 110, 255), (255, 120, 40)]

FOUNTAIN_TIERS = [10.0, 7.8, 5.8, 4.0, 2.4]  # radios de cada piso, de abajo a arriba

_materials = {}


def srgb_to_linear(rgb):
    return tuple((v / 255.0) ** 2.2 for v in rgb) + (1.0,)


def material(rgb, rough=0.6, glow=0.0):
    """Material cacheado. Con glow > 0 es emisivo (ventanas, agua, flores)."""
    key = (rgb, rough, glow)
    if key not in _materials:
        mat = bpy.data.materials.new(name=f"Hub_{len(_materials):02d}")
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = srgb_to_linear(rgb)
        bsdf.inputs["Roughness"].default_value = rough
        if glow > 0.0:
            bsdf.inputs["Emission Color"].default_value = srgb_to_linear(rgb)
            bsdf.inputs["Emission Strength"].default_value = glow
        _materials[key] = mat
    return _materials[key]


def _attach(obj, collection, mat, parent):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    collection.objects.link(obj)
    for other in obj.users_collection:
        if other is not collection:
            other.objects.unlink(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def group(collection, name, location, yaw=0.0):
    """Grupo vacío: las piezas que cuelgan de él se mueven y giran juntas."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name
    root.rotation_euler = (0.0, 0.0, yaw)
    for other in root.users_collection:
        other.objects.unlink(root)
    collection.objects.link(root)
    return root


def box(collection, name, size, loc, rgb, parent=None, rot=(0.0, 0.0, 0.0), rough=0.6, glow=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.dimensions = size
    return _attach(obj, collection, material(rgb, rough, glow), parent)


def cylinder(collection, name, radius, depth, loc, rgb, parent=None, rot=(0.0, 0.0, 0.0), verts=32, rough=0.6, glow=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    return _attach(obj, collection, material(rgb, rough, glow), parent)


def ball(collection, name, radius, loc, rgb, parent=None, rough=0.8, glow=0.0):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=loc, segments=16, ring_count=8)
    obj = bpy.context.active_object
    obj.name = name
    return _attach(obj, collection, material(rgb, rough, glow), parent)


# ---------- Piezas ----------
# Cabaña de tejado a dos aguas. Frente en -Y (la puerta). `s` la agranda.
# Medidas: cuerpo 6 x 6 x 5, tejado a 7.2 de altura, igual que HubBuilder.cabin.
def cabin(collection, name, loc, yaw, s=1.0):
    root = group(collection, name, loc, yaw)
    box(collection, f"{name}_Cuerpo", (6 * s, 6 * s, 5 * s), (0, 0, 2.5 * s), WOOD, root, rough=0.8)
    box(collection, f"{name}_Puerta", (1.6 * s, 0.3 * s, 3 * s), (0, -3.05 * s, 1.5 * s), DOOR, root, rough=0.8)
    for x in (-2 * s, 2 * s):
        box(collection, f"{name}_Ventana", (1.4 * s, 0.2 * s, 1.4 * s), (x, -3.05 * s, 3 * s), WINDOW, root, glow=2.0)
    for side in (-1, 1):
        for z in (1.4, 2.8, 4.2):
            box(collection, f"{name}_Tablon", (6.1 * s, 0.2 * s, 0.18 * s), (0, side * 3.06 * s, z * s), PLANK, root, rough=0.8)
    # Dos faldones de 42 grados que se juntan en la cumbre (el de -Y sube hacia +Y, y al revés).
    box(collection, f"{name}_TejadoA", (6.6 * s, 4.6 * s, 0.6 * s), (0, -2.2 * s, 7.2 * s), ROOF, root,
        rot=(math.radians(42), 0.0, 0.0))
    box(collection, f"{name}_TejadoB", (6.6 * s, 4.6 * s, 0.6 * s), (0, 2.2 * s, 7.2 * s), ROOF, root,
        rot=(math.radians(-42), 0.0, 0.0))
    return root


def fountain(collection, loc):
    root = group(collection, "Fuente", loc)
    for index, radius in enumerate(FOUNTAIN_TIERS, start=1):
        base = 0.4 + (index - 1) * 1.8
        rgb = FOUNTAIN_BLUE if index % 2 == 1 else FOUNTAIN_DARK
        cylinder(collection, f"FuentePiso{index}", radius, 1.0, (0, 0, base + 0.5), rgb, root, rough=0.3)
        cylinder(collection, f"FuenteAgua{index}", radius - 1.2, 0.25, (0, 0, base + 1.05), WATER, root,
                 rough=0.1, glow=1.5)
    top = 0.4 + (len(FOUNTAIN_TIERS) - 1) * 1.8 + 1.2
    box(collection, "FuentePilar", (1.2, 1.2, top - 1.2), (0, 0, (top + 1.2) / 2), FOUNTAIN_DARK, root, rough=0.3)
    ball(collection, "FuenteChorro", 0.9, (0, 0, top + 1.4), WATER, root, rough=0.1, glow=2.0)
    return root


def stone_ring(collection, radius, count, rng):
    root = group(collection, "AnilloPiedras", (0, 0, 0))
    for index in range(count):
        angle = index * 2 * math.pi / count + rng.uniform(-0.05, 0.05)
        loc = (math.cos(angle) * radius, math.sin(angle) * radius, 0.25)
        rgb = STONE_RING[index % len(STONE_RING)]
        cylinder(collection, f"Piedra{index:02d}", rng.uniform(1.0, 1.6), 0.5, loc, rgb, root, verts=8, rough=0.9)
    return root


def tree(collection, loc, rng, index):
    root = group(collection, f"Arbol{index:02d}", loc)
    cylinder(collection, "Tronco", 0.6, 4.0, (0, 0, 2.0), TRUNK, root, rough=0.8)
    leaves = LEAVES[rng.randrange(len(LEAVES))]
    ball(collection, "Copa", 3.0, (0, 0, 6.0), leaves, root, rough=0.9)
    ball(collection, "CopaAlta", 2.0, (0, 0, 9.0), leaves, root, rough=0.9)
    return root


def flower_bed(collection, loc, index):
    root = group(collection, f"Macizo{index:02d}", loc)
    cylinder(collection, "Base", 2.6, 0.5, (0, 0, 0.25), GRASS, root, rough=0.9)
    for k in range(7):
        angle = k * 2 * math.pi / 7
        spot = (math.cos(angle) * 2.2, math.sin(angle) * 2.2, 0.9)
        ball(collection, f"Flor{k}", 0.55, spot, FLOWERS[(index + k) % len(FLOWERS)], root, rough=0.4, glow=1.0)
    return root


# ---------- Montaje ----------
def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)


def build_hub():
    clear_scene()
    rng = random.Random(RANDOM_SEED)
    collection = bpy.data.collections.new(COLLECTION_NAME)
    bpy.context.scene.collection.children.link(collection)

    # Centro: fuente con anillo de piedras alrededor.
    fountain(collection, (0, 0, 0))
    stone_ring(collection, 14.0, 20, rng)

    # Fila de cabañas al fondo (+Y). La puerta mira a -Y, o sea hacia la plaza, sin girar.
    for index, x in enumerate((-30, -10, 10, 30)):
        cabin(collection, f"Cabana{index + 1}", (x, 42, 0), yaw=0.0)

    # Macizos de flores entre la fuente y las cabañas.
    for index, (x, y) in enumerate(((-22, 20), (22, 20), (-22, -20), (22, -20))):
        flower_bed(collection, (x, y, 0), index)

    # Árboles en el borde del círculo de la plaza.
    for index in range(8):
        angle = index * 2 * math.pi / 8 + rng.uniform(-0.2, 0.2)
        radius = rng.uniform(52, 60)
        tree(collection, (math.cos(angle) * radius, math.sin(angle) * radius, 0), rng, index)

    return collection


def export_fbx(collection, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in collection.all_objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = collection.all_objects[0]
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
    print(f"[hub_models] exportado: {path}")


if __name__ == "__main__":
    hub = build_hub()
    export_fbx(hub, OUT_FILE)

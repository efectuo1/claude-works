"""
Iconos de la tienda v1 para Blender 5.x.

Genera seis iconos 3D estilizados (moneda, gema, trebol, corona, pocion y cofre) y renderiza
cada uno como PNG cuadrado de 512 x 512 con fondo transparente, listo para subir a Roblox.

Uso: Blender > Scripting > Open > ui_iconos_tienda_v1.py > Run Script.
Salida: ~/claude-works-blender-out/iconos/<nombre>.png
Al terminar, los seis iconos quedan colocados en fila en la escena (Numpad 0 para ver la camara).

Despues de subir cada PNG como Decal en Roblox, pega su ID en
src/ReplicatedStorage/Shared/Definitions/UiAssets.luau (claves: pase_oro, pase_gemas,
pase_suerte, pase_pack, pocion_xp, cofre). Mientras no haya ID, la interfaz dibuja su
version vectorial de respaldo, asi que nada se rompe.
"""

import math
import os

import bpy
from mathutils import Vector

OUT_DIR = os.path.join(os.path.expanduser("~/claude-works-blender-out"), "iconos")
SIZE = 512
SEGMENTS = 32


# ---------------------------------------------------------------- utilidades de escena
def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.curves):
        for item in list(block):
            block.remove(item)


def material(name, color, metallic=0.0, roughness=0.35, emission=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission > 0.0 and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission
    return mat


def finish(obj, mat, bevel=0.0, smooth=True):
    obj.data.materials.append(mat)
    if bevel > 0.0:
        mod = obj.modifiers.new("Bisel", "BEVEL")
        mod.width = bevel
        mod.segments = 3
    if smooth:
        for poly in obj.data.polygons:
            poly.use_smooth = True
    return obj


def cylinder(name, radius, depth, loc, mat, rot=(0, 0, 0), bevel=0.0, verts=SEGMENTS):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    return finish(obj, mat, bevel)


def sphere(name, radius, loc, mat, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=SEGMENTS, ring_count=SEGMENTS // 2, radius=radius, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    return finish(obj, mat)


def box(name, size, loc, mat, rot=(0, 0, 0), bevel=0.02):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    return finish(obj, mat, bevel, smooth=False)


def cone(name, r1, r2, depth, loc, mat, rot=(0, 0, 0), verts=4, bevel=0.0):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    return finish(obj, mat, bevel, smooth=False)


# ---------------------------------------------------------------- los seis iconos
# Todos miran al eje -Y (la camara) y caben en un cubo de 2 x 2 x 2 centrado en el origen.
def build_coin():
    gold = material("Oro", (1.0, 0.72, 0.05), metallic=0.8, roughness=0.25)
    deep = material("OroOscuro", (0.85, 0.45, 0.0), metallic=0.8, roughness=0.3)
    rot = (math.pi / 2, 0, 0)
    cylinder("Moneda", 0.92, 0.22, (0, 0, 0), gold, rot, bevel=0.05)
    cylinder("Interior", 0.66, 0.26, (0, 0, 0), deep, rot, bevel=0.03)
    box("Marca", (0.16, 0.30, 0.74), (0, -0.01, 0), gold, bevel=0.04)


def build_gem():
    green = material("Gema", (0.15, 1.0, 0.25), metallic=0.1, roughness=0.12, emission=0.6)
    light = material("GemaClara", (0.75, 1.0, 0.8), roughness=0.1, emission=0.9)
    cone("Corona", 0.95, 0.55, 0.70, (0, 0, 0.35), green, rot=(0, 0, math.pi / 4), verts=8)
    cone("Punta", 0.95, 0.0, 1.10, (0, 0, -0.55), green, rot=(math.pi, 0, math.pi / 4), verts=8)
    box("Brillo", (0.10, 0.10, 0.45), (-0.45, -0.52, 0.45), light, rot=(0, 0, math.radians(20)))


def build_clover():
    leaf = material("Hoja", (0.35, 1.0, 0.05), roughness=0.4)
    vein = material("Nervio", (0.05, 0.65, 0.10), roughness=0.5)
    for index, (x, z) in enumerate(((-0.42, 0.42), (0.42, 0.42), (-0.42, -0.05), (0.42, -0.05))):
        sphere(f"Hoja{index}", 0.46, (x, 0, z), leaf, scale=(1.0, 0.35, 1.0))
    sphere("Centro", 0.20, (0, -0.12, 0.20), vein, scale=(1.0, 0.5, 1.0))
    cylinder("Tallo", 0.07, 0.95, (0.22, 0, -0.78), vein, rot=(0, math.radians(-22), 0), bevel=0.02, verts=12)


def build_crown():
    gold = material("OroCorona", (1.0, 0.72, 0.05), metallic=0.85, roughness=0.22)
    ruby = material("Rubi", (1.0, 0.05, 0.25), roughness=0.1, emission=0.7)
    cylinder("Aro", 0.95, 0.55, (0, 0, -0.55), gold, bevel=0.05)
    for index, x in enumerate((-0.62, 0.0, 0.62)):
        height = 1.15 if x == 0.0 else 0.9
        cone(f"Pico{index}", 0.30, 0.10, height, (x, 0, -0.1 + height / 2 - 0.1), gold, verts=6, bevel=0.02)
        sphere(f"Joya{index}", 0.14, (x, -0.02, -0.1 + height - 0.05), ruby)
    sphere("Gema", 0.18, (0, -0.88, -0.55), ruby)


def build_potion():
    glass = material("Cristal", (0.80, 0.95, 1.0), roughness=0.05)
    liquid = material("Liquido", (0.80, 0.10, 1.0), roughness=0.15, emission=0.8)
    cork = material("Corcho", (0.75, 0.45, 0.20), roughness=0.7)
    sphere("Frasco", 0.78, (0, 0, -0.35), glass, scale=(1.0, 0.75, 1.0))
    sphere("Liquido", 0.68, (0, -0.02, -0.40), liquid, scale=(1.0, 0.70, 0.9))
    cylinder("Cuello", 0.24, 0.65, (0, 0, 0.55), glass, bevel=0.02, verts=20)
    cylinder("Corcho", 0.28, 0.28, (0, 0, 0.98), cork, bevel=0.03, verts=20)
    box("Brillo", (0.10, 0.08, 0.50), (-0.42, -0.60, -0.15), material("Brillo", (1, 1, 1), emission=1.0))


def build_chest():
    wood = material("Madera", (0.50, 0.22, 0.06), roughness=0.6)
    gold = material("OroCofre", (1.0, 0.72, 0.05), metallic=0.85, roughness=0.25)
    box("Base", (1.7, 1.0, 0.95), (0, 0, -0.45), wood)
    cylinder("Tapa", 0.5, 1.7, (0, 0, 0.10), wood, rot=(0, math.pi / 2, 0), bevel=0.02)
    for index, x in enumerate((-0.70, 0.70)):
        box(f"Banda{index}", (0.16, 1.06, 1.45), (x, 0, -0.18), gold)
    box("Cerradura", (0.34, 0.10, 0.42), (0, -0.54, -0.05), gold)


ICONS = {
    "pase_oro": build_coin,
    "pase_gemas": build_gem,
    "pase_suerte": build_clover,
    "pase_pack": build_crown,
    "pocion_xp": build_potion,
    "cofre": build_chest,
}


# ---------------------------------------------------------------- render
def setup_render():
    scene = bpy.context.scene
    for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue
    scene.render.resolution_x = SIZE
    scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    try:
        scene.view_settings.view_transform = "Standard"
    except TypeError:
        pass

    cam_data = bpy.data.cameras.new("Camara")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 2.6
    cam = bpy.data.objects.new("Camara", cam_data)
    scene.collection.objects.link(cam)
    cam.location = (0, -6, 0)
    cam.rotation_euler = (math.pi / 2, 0, 0)
    scene.camera = cam

    for name, loc, energy in (("Principal", (-3, -4, 4), 900), ("Relleno", (4, -3, 1), 350), ("Borde", (0, 3, 3), 300)):
        data = bpy.data.lights.new(name, "AREA")
        data.energy = energy
        data.size = 4.0
        light = bpy.data.objects.new(name, data)
        scene.collection.objects.link(light)
        light.location = loc
        direction = Vector((0, 0, 0)) - Vector(loc)
        light.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    world = bpy.data.worlds.new("Mundo")
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (0.8, 0.8, 0.9, 1.0)
    background.inputs["Strength"].default_value = 0.6
    scene.world = world
    return scene, cam


def keep_scene_basics(keep):
    for obj in list(bpy.data.objects):
        if obj not in keep:
            bpy.data.objects.remove(obj, do_unlink=True)


def build_with_offset(build, offset_x):
    """Construye un icono y lo desplaza en X; devuelve los objetos nuevos."""
    before = set(bpy.data.objects)
    build()
    created = [obj for obj in bpy.data.objects if obj not in before]
    for obj in created:
        obj.location.x += offset_x
    return created


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    clear_scene()
    scene, cam = setup_render()
    basics = [o for o in bpy.data.objects]
    # 1) Un PNG por icono, con la camara fija frente al origen.
    for name, build in ICONS.items():
        keep_scene_basics(basics)
        build()
        scene.render.filepath = os.path.join(OUT_DIR, f"{name}.png")
        bpy.ops.render.render(write_still=True)
        print(f"[ui_iconos_tienda_v1] {name} -> {scene.render.filepath}")
    # 2) Al terminar, los seis iconos quedan visibles en fila para revisarlos en el viewport.
    keep_scene_basics(basics)
    spacing = 3.0
    count = len(ICONS)
    for index, build in enumerate(ICONS.values()):
        build_with_offset(build, (index - (count - 1) / 2) * spacing)
    cam.location.x = 0
    cam_data = cam.data
    cam_data.ortho_scale = spacing * count + 1.0
    print(f"[ui_iconos_tienda_v1] listo: {count} iconos en {OUT_DIR}. Cambia el viewport a vista de camara (Numpad 0).")


main()

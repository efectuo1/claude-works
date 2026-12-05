# -*- coding: utf-8 -*-
"""
THRILLER BARK — V14 / CASTLE GEOMETRY FIX + GRAND GOTHIC KEEP
Blender 4.2+ / 5.x | 1 Blender unit = 1 Roblox stud

Revisión de V12 con corrección de la convención de cajas y reconstrucción del conjunto central:
  - Elimina completamente el océano y el plano azul de fondo.
  - Sustituye el foso de agua por un canal seco profundo de piedra oscura.
  - 16 cadenas colosales con eslabones ovalados entrelazados y anclajes monumentales.
  - Convención global corregida: Geo.box(size, center, material), responsable de las vigas/suelos gigantes de V12.
  - Castillo central ampliado, galerías, cubierta fragmentada, salas conectadas y ciudad más rica.
  - Bosque muerto más profundo, más denso y con árboles mayores.
  - Mantiene el anillo defensivo, las cuatro puertas, los barrios y los marcadores.

Este archivo construye un mapa independiente; no depende de V6-V10.
Uso: Blender > Scripting > Open > Run Script.
Antes de ejecutar: CLEAR_SCENE=True borra todos los objetos de la escena activa.
EXPORT_FBX=False por defecto; activa la opción para exportar por colecciones.
"""

import bpy
import math
import os
import random
import time
from math import sin, cos, pi, sqrt

# -----------------------------------------------------------------------------
# CONFIGURACIÓN
# -----------------------------------------------------------------------------
VERSION = "V14_GHOST_SHIP_ISLAND"
SEED = 101
CLEAR_SCENE = True
ADD_CAMERA_LIGHTS = True
EXPORT_FBX = False
EXPORT_SPLIT = True
OUT_DIR = os.path.expanduser("~/ThrillerBark_V14_Export")
DENSITY = 1.0                 # 0.65 ligero | 1.0 normal | 1.25 muy decorado
QUALITY = 1.0                 # calidad de segmentos geométricos
MAX_TRIS_PER_MESH = 14000     # margen conservador para importación por piezas

# Escala global: mapa masivo, no una pequeña isla decorativa
ISLAND_RADIUS = 1600.0
MOAT_INNER = 1625.0
MOAT_OUTER = 2050.0
WALL_RADIUS = 2105.0
WALL_THICKNESS = 100.0

# Activar/desactivar grupos completos para iteración
ENABLE = {
    "terrain": True,
    "moat": True,
    "outer_wall": True,
    "main_gate": True,
    "bridges": True,
    "roads": True,
    "castle": True,
    "castle_interior": True,
    "city": True,
    "forest": True,
    "cemetery": True,
    "harbor": True,
    "masts": True,
    "chains": True,
    "props": True,
    "markers": True,
    "ryuma": True,
    "bones": True,
    "garden": True,
    "hull": True,
    "mist": True,
    "sky": True,
    "bats": True,
    "spirits": True,
    "webs": True,
    "banners": True,
    "atmosphere": True,
    "final_details": True,
}

# Coordenadas
GATE_ANGLE = -pi / 2.0       # entrada principal hacia -Y
CITY_CENTER_Z = 0.0

# Paleta RGB sRGB (0-255)
COLORS = {
    "moat": (38, 35, 44),
    "grass": (34, 57, 39),
    "grass2": (43, 69, 47),
    "grass_dark": (22, 39, 31),
    "green": (42, 76, 48),
    "moss": (76, 94, 60),
    "earth": (61, 48, 47),
    "cliff": (74, 68, 79),
    "rock_light": (126, 118, 130),
    "stone": (96, 91, 109),
    "stone_light": (137, 130, 148),
    "stone_dark": (31, 30, 36),
    "stone_blue": (60, 78, 92),
    "roof": (22, 24, 32),
    "roof_purple": (34, 36, 48),
    "roof_light": (54, 57, 72),
    "wood": (91, 62, 47),
    "wood_light": (132, 93, 66),
    "wood_dark": (48, 39, 39),
    "iron": (39, 42, 54),
    "gold": (201, 158, 82),
    "bone": (218, 210, 190),
    "bone_dark": (128, 120, 115),
    "glass": (255, 207, 135),
    "glass_blue": (145, 224, 235),
    "ghost": (129, 240, 218),
    "violet": (120, 230, 190),
    "sail_cream": (182, 170, 151),
    "sail_dark": (31, 27, 45),
    "red": (116, 46, 59),
    "pumpkin": (205, 103, 39),
    "deadwood": (54, 46, 51),
    "tomb": (103, 100, 116),
    # V14
    "fog": (150, 140, 178),
    "fog_purple": (46, 49, 62),
    "moon": (235, 235, 255),
    "cloud": (36, 38, 50),
    "ghost_white": (225, 240, 250),
    "flame_green": (80, 255, 150),
    "pink": (232, 120, 185),
    "pink_dark": (150, 60, 120),
    "teddy": (170, 125, 90),
    "web": (225, 225, 235),
    "torii": (160, 40, 40),
    "steel": (190, 200, 215),
    "blossom": (255, 170, 200),
    "banner_red": (130, 30, 50),
    "hollow_dark": (18, 14, 24),
}

# -----------------------------------------------------------------------------
# UTILIDADES
# -----------------------------------------------------------------------------
def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def lerp(a, b, t):
    return a + (b - a) * t


def srgb(c):
    return tuple((v / 255.0) for v in c)


def ground_z(x, y):
    """Colina central amplia + hombro boscoso + variación suave del terreno."""
    r = math.hypot(x, y)
    hill = 198.0 * math.exp(-((r / 560.0) ** 2) * 1.02)
    shoulder = 38.0 * math.exp(-(((r - 820.0) / 205.0) ** 2))
    undulation = 2.8 * math.sin(x * 0.018) * math.cos(y * 0.016)
    outer_fade = clamp((ISLAND_RADIUS - r) / 95.0, 0.0, 1.0)
    return max(-1.0, 4.0 + (hill + shoulder + undulation) * outer_fade)


def polar(r, a, z=0.0):
    return (r * math.cos(a), r * math.sin(a), z)


def point_on_ring(radius, angle, z=0.0):
    return (radius * math.cos(angle), radius * math.sin(angle), z)


def angle_delta(a, b):
    return (a - b + pi) % (2 * pi) - pi


def safe_socket(node, name, value):
    try:
        node.inputs[name].default_value = value
    except Exception:
        pass


# -----------------------------------------------------------------------------
# COLECCIONES Y MATERIALES
# -----------------------------------------------------------------------------
MATERIALS = {}
ROOT = None
COLLECTIONS = {}
MARKERS = []
GEOMETRY_STATS = {"meshes": 0, "vertices": 0, "faces": 0, "triangles": 0, "max_triangles_per_mesh": 0}


def get_collection(name):
    if name in COLLECTIONS:
        return COLLECTIONS[name]
    c = bpy.data.collections.new("TB14_" + name)
    ROOT.children.link(c)
    COLLECTIONS[name] = c
    return c


def make_material(name, color, roughness=0.82, metallic=0.0, emission=0.0, alpha=1.0):
    key = (name, tuple(color), round(roughness, 3), round(metallic, 3), round(emission, 3), round(alpha, 3))
    if key in MATERIALS:
        return MATERIALS[key]
    rgba = srgb(color) + (1.0,)
    mat = bpy.data.materials.new("TB14_MAT_" + name)
    mat.diffuse_color = rgba
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF") if mat.node_tree else None
    if bsdf:
        safe_socket(bsdf, "Base Color", rgba)
        safe_socket(bsdf, "Roughness", roughness)
        safe_socket(bsdf, "Metallic", metallic)
        if emission > 0:
            safe_socket(bsdf, "Emission Color", rgba)
            safe_socket(bsdf, "Emission", rgba)
            safe_socket(bsdf, "Emission Strength", emission)
    if alpha < 1.0:
        if bsdf:
            safe_socket(bsdf, "Alpha", alpha)
        mat.diffuse_color = srgb(color) + (alpha,)
        try:
            mat.surface_render_method = "BLENDED"
        except Exception:
            try: mat.blend_method = "BLEND"
            except Exception: pass
        try: mat.use_backface_culling = False
        except Exception: pass
        try: mat.show_transparent_back = False
        except Exception: pass
    MATERIALS[key] = mat
    return mat


def MAT(key, roughness=0.82, metallic=0.0, emission=0.0, alpha=1.0):
    return make_material(key, COLORS[key], roughness, metallic, emission, alpha)


# -----------------------------------------------------------------------------
# BATCH DE GEOMETRÍA: fusiona primitivas por material y limita triángulos.
# -----------------------------------------------------------------------------
class Geo:
    def __init__(self, collection_name):
        self.collection = get_collection(collection_name)
        self.name = collection_name
        self.buckets = {}
        self.object_count = 0

    def _bucket(self, material, smooth=False):
        key = (material.name, bool(smooth))
        if key not in self.buckets:
            self.buckets[key] = [{"v": [], "f": [], "tris": 0}]
        return self.buckets[key][-1]

    def mesh(self, verts, faces, material, smooth=False):
        if not verts or not faces:
            return
        # Divide incluso una sola malla grande en piezas; no basta con comprobar
        # el límite entre llamadas porque el terreno puede superar 14k triángulos.
        chunks = self.buckets.setdefault((material.name, bool(smooth)), [{"v": [], "f": [], "tris": 0}])
        start = 0
        while start < len(faces):
            chunk = chunks[-1]
            available = MAX_TRIS_PER_MESH - chunk["tris"]
            if available <= 0:
                chunk = {"v": [], "f": [], "tris": 0}
                chunks.append(chunk)
                available = MAX_TRIS_PER_MESH
            end = start
            group_tris = 0
            while end < len(faces):
                face_tris = max(0, len(faces[end]) - 2)
                if group_tris + face_tris > available:
                    break
                group_tris += face_tris
                end += 1
            # Si el hueco restante no alcanza para la siguiente cara, abre un
            # bloque nuevo. La V12 podía sumar 1-2 triángulos extra en ese caso.
            if end == start:
                if chunk["tris"] > 0:
                    chunks.append({"v": [], "f": [], "tris": 0})
                    continue
                # Una sola cara mayor que el límite se triangula en abanico.
                face = faces[start]
                if len(face) - 2 > MAX_TRIS_PER_MESH:
                    fan = [(face[0], face[k], face[k+1]) for k in range(1, len(face)-1)]
                    faces = list(faces[:start]) + fan + list(faces[start+1:])
                    continue
                end = start + 1
                group_tris = max(0, len(faces[start]) - 2)
            offset = len(chunk["v"])
            chunk["v"].extend(verts)
            chunk["f"].extend(tuple(i + offset for i in face) for face in faces[start:end])
            chunk["tris"] += group_tris
            start = end
            if start < len(faces) and chunk["tris"] >= MAX_TRIS_PER_MESH:
                chunks.append({"v": [], "f": [], "tris": 0})

    def box(self, size, center, material, yaw=0.0):
        """Caja con API uniforme: box((ancho, fondo, alto), (x, y, z), material)."""
        cx, cy, cz = center
        sx, sy, sz = size
        x, y, z = sx / 2, sy / 2, sz / 2
        local = [(-x,-y,-z),(x,-y,-z),(x,y,-z),(-x,y,-z),
                 (-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)]
        c, s = cos(yaw), sin(yaw)
        verts = [(cx + c*vx - s*vy, cy + s*vx + c*vy, cz + vz) for vx,vy,vz in local]
        faces = [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
        self.mesh(verts, faces, material)

    def cylinder(self, center, radius, depth, material, vertices=16, radius_top=None, smooth=False, phase=0.0):
        cx, cy, cz = center
        n = max(6, int(vertices * QUALITY))
        rt = radius if radius_top is None else radius_top
        v, f = [], []
        for z, r in ((-depth/2, radius), (depth/2, rt)):
            for i in range(n):
                a = 2*pi*i/n + phase
                v.append((cx + r*cos(a), cy + r*sin(a), cz + z))
        for i in range(n):
            j = (i+1) % n
            f.append((i,j,n+j,n+i))
        f.append(tuple(reversed(range(n))))
        f.append(tuple(range(n,2*n)))
        self.mesh(v, f, material, smooth)

    def sphere(self, center, scale, material, segments=12, rings=8, smooth=True):
        cx, cy, cz = center
        sx, sy, sz = scale
        n = max(6, int(segments*QUALITY))
        nr = max(4, int(rings*QUALITY))
        v = [(cx, cy, cz + sz)]
        for j in range(1, nr):
            phi = pi*j/nr
            sp, cp = sin(phi), cos(phi)
            for i in range(n):
                a = 2*pi*i/n
                v.append((cx + sx*sp*cos(a), cy + sy*sp*sin(a), cz + sz*cp))
        v.append((cx, cy, cz - sz))
        bottom = len(v)-1
        f = []
        for i in range(n):
            f.append((0, 1+i, 1+(i+1)%n))
        for j in range(nr-2):
            a0 = 1+j*n
            b0 = a0+n
            for i in range(n):
                k = (i+1)%n
                f.append((a0+i, b0+i, b0+k, a0+k))
        last = 1+(nr-2)*n
        for i in range(n):
            f.append((last+i, bottom, last+(i+1)%n))
        self.mesh(v, f, material, smooth)

    def beam(self, p0, p1, radius, material, vertices=8, radius2=None):
        ax, ay, az = p0
        bx, by, bz = p1
        dx, dy, dz = bx-ax, by-ay, bz-az
        length = math.sqrt(dx*dx+dy*dy+dz*dz)
        if length < 1e-5:
            return
        ux, uy, uz = dx/length, dy/length, dz/length
        ref = (0.0, 0.0, 1.0) if abs(uz) < 0.9 else (0.0, 1.0, 0.0)
        vx = uy*ref[2] - uz*ref[1]
        vy = uz*ref[0] - ux*ref[2]
        vz = ux*ref[1] - uy*ref[0]
        vl = math.sqrt(vx*vx+vy*vy+vz*vz) or 1.0
        vx,vy,vz = vx/vl,vy/vl,vz/vl
        wx = uy*vz-uz*vy
        wy = uz*vx-ux*vz
        wz = ux*vy-uy*vx
        n = max(5, int(vertices*QUALITY))
        r2 = radius if radius2 is None else radius2
        verts=[]; faces=[]
        for center, rad in (((ax,ay,az),radius), ((bx,by,bz),r2)):
            for i in range(n):
                a=2*pi*i/n
                ca,sa=cos(a),sin(a)
                verts.append((center[0]+rad*(vx*ca+wx*sa),
                              center[1]+rad*(vy*ca+wy*sa),
                              center[2]+rad*(vz*ca+wz*sa)))
        for i in range(n):
            j=(i+1)%n
            faces.append((i,j,n+j,n+i))
        faces.append(tuple(reversed(range(n))))
        faces.append(tuple(range(n,2*n)))
        self.mesh(verts, faces, material, True)

    def torus(self, center, major_radius, minor_radius, material, major_segments=28, minor_segments=8, normal=(0,0,1)):
        cx,cy,cz=center
        nx,ny,nz=normal
        ll=math.sqrt(nx*nx+ny*ny+nz*nz) or 1.0
        nx,ny,nz=nx/ll,ny/ll,nz/ll
        ref=(0,0,1) if abs(nz)<0.9 else (0,1,0)
        ux=ny*ref[2]-nz*ref[1]; uy=nz*ref[0]-nx*ref[2]; uz=nx*ref[1]-ny*ref[0]
        ul=math.sqrt(ux*ux+uy*uy+uz*uz) or 1.0
        ux,uy,uz=ux/ul,uy/ul,uz/ul
        vx=ny*uz-nz*uy; vy=nz*ux-nx*uz; vz=nx*uy-ny*ux
        ns=max(8,int(major_segments*QUALITY)); nm=max(4,int(minor_segments*QUALITY))
        verts=[]; faces=[]
        for i in range(ns):
            a=2*pi*i/ns
            ca,sa=cos(a),sin(a)
            radial=(ux*ca+vx*sa,uy*ca+vy*sa,uz*ca+vz*sa)
            for j in range(nm):
                b=2*pi*j/nm
                rr=major_radius+minor_radius*cos(b)
                off=minor_radius*sin(b)
                verts.append((cx+rr*radial[0]+off*nx,
                              cy+rr*radial[1]+off*ny,
                              cz+rr*radial[2]+off*nz))
        for i in range(ns):
            i2=(i+1)%ns
            for j in range(nm):
                j2=(j+1)%nm
                faces.append((i*nm+j,i2*nm+j,i2*nm+j2,i*nm+j2))
        self.mesh(verts,faces,material,True)

    def surface(self, verts, faces, material, smooth=False, double_sided=False):
        if double_sided:
            faces = list(faces) + [tuple(reversed(f)) for f in faces]
        self.mesh(verts, faces, material, smooth)

    def gable(self, center, width, depth, height, material, yaw=0.0):
        """Volumen de tejado a dos aguas, con cumbrera paralela al eje X local."""
        cx,cy,cz=center
        hx=width/2; hy=depth/2
        local=[(-hx,-hy,0),(hx,-hy,0),(hx,hy,0),(-hx,hy,0),(-hx,0,height),(hx,0,height)]
        c,s=cos(yaw),sin(yaw)
        verts=[(cx+c*x-s*y,cy+s*x+c*y,cz+z) for x,y,z in local]
        faces=[(0,1,5,4),(2,3,4,5),(3,0,4),(1,2,5),(0,3,2,1)]
        self.mesh(verts,faces,material)

    def ring_surface(self, r0, r1, z_func, material, segments=240, steps=1):
        verts=[]; faces=[]
        for j in range(steps+1):
            t=j/steps
            r=lerp(r0,r1,t)
            for i in range(segments):
                a=2*pi*i/segments
                x,y=r*cos(a),r*sin(a)
                z=z_func(r,a) if callable(z_func) else z_func
                verts.append((x,y,z))
        for j in range(steps):
            for i in range(segments):
                a=j*segments+i; b=j*segments+(i+1)%segments
                c=(j+1)*segments+(i+1)%segments; d=(j+1)*segments+i
                faces.append((a,d,c,b))
        self.mesh(verts,faces,material,True)

    def flush(self):
        total_tris=0
        for (mat_name,smooth),chunks in self.buckets.items():
            material=next((m for k,m in MATERIALS.items() if m.name==mat_name),None)
            for ci,ch in enumerate(chunks):
                if not ch["f"]:
                    continue
                mesh=bpy.data.meshes.new("TB14_%s_%s_%02d"%(self.name,mat_name,ci))
                mesh.from_pydata(ch["v"],[],ch["f"])
                mesh.validate(verbose=False)
                mesh.update()
                if material:
                    mesh.materials.append(material)
                if smooth:
                    for p in mesh.polygons:
                        p.use_smooth=True
                obj=bpy.data.objects.new("TB14_%s_%s_%02d"%(self.name,mat_name,ci),mesh)
                self.collection.objects.link(obj)
                total_tris+=ch["tris"]
                GEOMETRY_STATS["meshes"] += 1
                GEOMETRY_STATS["vertices"] += len(ch["v"])
                GEOMETRY_STATS["faces"] += len(ch["f"])
                GEOMETRY_STATS["triangles"] += ch["tris"]
                GEOMETRY_STATS["max_triangles_per_mesh"] = max(GEOMETRY_STATS["max_triangles_per_mesh"], ch["tris"])
                self.object_count+=1
        self.buckets={}
        return total_tris


class GeoScale:
    """Adaptador de escala para ampliar una zona sin reescribir cada primitiva."""
    def __init__(self, geo, sx=1.0, sy=1.0, sz=1.0):
        self.geo=geo
        self.sx=float(sx); self.sy=float(sy); self.sz=float(sz)
        self.radial=sqrt(self.sx*self.sy)

    def _p(self,p):
        return (p[0]*self.sx,p[1]*self.sy,p[2]*self.sz)

    def box(self,size,center,material,yaw=0.0):
        scaled_size=(size[0]*self.sx,size[1]*self.sy,size[2]*self.sz)
        return self.geo.box(scaled_size,self._p(center),material,yaw)

    def cylinder(self,center,radius,depth,material,vertices=16,radius_top=None,smooth=False,phase=0.0):
        return self.geo.cylinder(self._p(center),radius*self.radial,depth*self.sz,material,vertices,
                                 None if radius_top is None else radius_top*self.radial,smooth,phase)

    def sphere(self,center,scale,material,segments=12,rings=8,smooth=True):
        return self.geo.sphere(self._p(center),(scale[0]*self.sx,scale[1]*self.sy,scale[2]*self.sz),
                               material,segments,rings,smooth)

    def beam(self,p0,p1,radius,material,vertices=8,radius2=None):
        return self.geo.beam(self._p(p0),self._p(p1),radius*self.radial,material,vertices,
                             None if radius2 is None else radius2*self.radial)

    def torus(self,center,major_radius,minor_radius,material,major_segments=28,minor_segments=8,normal=(0,0,1)):
        n=(normal[0]/self.sx,normal[1]/self.sy,normal[2]/self.sz)
        return self.geo.torus(self._p(center),major_radius*self.radial,minor_radius*self.radial,
                              material,major_segments,minor_segments,n)

    def surface(self,verts,faces,material,smooth=False,double_sided=False):
        return self.geo.surface([self._p(v) for v in verts],faces,material,smooth,double_sided)

    def mesh(self,verts,faces,material,smooth=False):
        return self.geo.mesh([self._p(v) for v in verts],faces,material,smooth)

    def gable(self,center,width,depth,height,material,yaw=0.0):
        return self.geo.gable(self._p(center),width*self.sx,depth*self.sy,height*self.sz,material,yaw)

    def flush(self):
        return self.geo.flush()


class GeoLocalScale(GeoScale):
    """Escala una zona respecto a un pivote mundial sin desplazar su anclaje."""
    def __init__(self, geo, origin, sx=1.0, sy=1.0, sz=1.0):
        super().__init__(geo, sx, sy, sz)
        self.origin=tuple(origin)

    def _p(self,p):
        ox,oy,oz=self.origin
        return (ox+(p[0]-ox)*self.sx, oy+(p[1]-oy)*self.sy, oz+(p[2]-oz)*self.sz)


# -----------------------------------------------------------------------------
# OBJETOS AUXILIARES (texto, marcadores, colecciones)
# -----------------------------------------------------------------------------
def add_text(name, body, location, size, material, rotation=(pi/2,0,0), align="CENTER", extrude=0.15):
    curve=bpy.data.curves.new("TB14_Text_"+name,"FONT")
    curve.body=body
    curve.size=size
    curve.align_x=align
    curve.extrude=extrude
    curve.bevel_depth=0.08
    obj=bpy.data.objects.new("TB14_TXT_"+name,curve)
    get_collection("Signage").objects.link(obj)
    obj.location=location
    obj.rotation_euler=rotation
    obj.data.materials.append(material)
    return obj


def marker(name, kind, x, y, z, **props):
    obj=bpy.data.objects.new("TB14_MARK_"+name,None)
    obj.empty_display_type="SPHERE"
    obj.empty_display_size=8.0
    obj.location=(x,y,z)
    coll=get_collection("Markers")
    coll.objects.link(obj)
    obj["kind"]=kind
    obj["roblox_position"]=[round(x,2),round(z,2),round(-y,2)]
    for k,v in props.items():
        try: obj[k]=v
        except Exception: pass
    MARKERS.append({"name":name,"type":kind,"blender":[round(x,2),round(y,2),round(z,2)],
                    "roblox":[round(x,2),round(z,2),round(-y,2)],**props})


def add_light(name, light_type, location, energy, color, size=10.0, target=(0,0,0)):
    data=bpy.data.lights.new(name,light_type)
    data.energy=energy
    data.color=color
    if light_type=="AREA":
        data.shape="DISK"
        data.size=size
    obj=bpy.data.objects.new(name,data)
    get_collection("Lighting").objects.link(obj)
    obj.location=location
    if light_type in {"AREA","SPOT"}:
        from mathutils import Vector
        direction=Vector(target)-Vector(location)
        obj.rotation_euler=direction.to_track_quat("-Z","Y").to_euler()
    return obj


# -----------------------------------------------------------------------------
# TERRENO, MAR Y FOSO
# -----------------------------------------------------------------------------
def radial_land_mesh(geo, r0, r1, radial_steps, segments, material):
    verts=[]; faces=[]
    if r0 <= 1e-6:
        verts.append((0.0,0.0,ground_z(0,0)))
        first_ring=[]
        for i in range(segments):
            a=2*pi*i/segments
            x,y=r1/radial_steps*cos(a),r1/radial_steps*sin(a)
            first_ring.append(len(verts))
            verts.append((x,y,ground_z(x,y)))
        for i in range(segments):
            faces.append((0,first_ring[i],first_ring[(i+1)%segments]))
        start_ring=1
        for j in range(1,radial_steps):
            r=r1*(j+1)/radial_steps
            prev=start_ring+(j-1)*segments
            curr=len(verts)
            for i in range(segments):
                a=2*pi*i/segments
                x,y=r*cos(a),r*sin(a)
                verts.append((x,y,ground_z(x,y)))
            for i in range(segments):
                a=prev+i; b=prev+(i+1)%segments
                c=curr+(i+1)%segments; d=curr+i
                faces.append((a,d,c,b))
    else:
        for j in range(radial_steps+1):
            r=lerp(r0,r1,j/radial_steps)
            for i in range(segments):
                a=2*pi*i/segments
                x,y=r*cos(a),r*sin(a)
                verts.append((x,y,ground_z(x,y)))
        for j in range(radial_steps):
            for i in range(segments):
                a=j*segments+i; b=j*segments+(i+1)%segments
                c=(j+1)*segments+(i+1)%segments; d=(j+1)*segments+i
                faces.append((a,d,c,b))
    geo.mesh(verts,faces,material,True)


def build_terrain():
    g=Geo("Terrain")
    # Disco de tierra en bandas, para lectura cromática desde gran altura.
    radial_land_mesh(g,0,430,36,288,MAT("grass2"))
    radial_land_mesh(g,430,800,24,288,MAT("grass"))
    radial_land_mesh(g,800,1080,18,288,MAT("grass_dark"))
    radial_land_mesh(g,1080,ISLAND_RADIUS,10,288,MAT("earth"))
    # Acantilado exterior: anillo macizo entre el nivel de cubierta y el fondo.
    n=256; verts=[]; faces=[]
    for rr,zz in ((ISLAND_RADIUS-10,-3),(ISLAND_RADIUS+12,-28),(ISLAND_RADIUS+5,-88)):
        for i in range(n):
            a=2*pi*i/n
            rad=rr+4*sin(7*a)+2*sin(17*a)
            verts.append((rad*cos(a),rad*sin(a),zz))
    for j in range(2):
        for i in range(n):
            a=j*n+i; b=j*n+(i+1)%n; c=(j+1)*n+(i+1)%n; d=(j+1)*n+i
            faces.append((a,d,c,b))
    g.mesh(verts,faces,MAT("cliff"))
    # Estratos rocosos y salientes alrededor del borde.
    for i in range(100):
        a=2*pi*i/100
        r=ISLAND_RADIUS+random.uniform(-7,8)
        x,y=r*cos(a),r*sin(a)
        z=-25+random.uniform(-8,8)
        g.sphere((x,y,z),(random.uniform(16,28),random.uniform(12,21),random.uniform(10,24)),
                 MAT("rock_light" if i%4==0 else "cliff"),8,5)
    g.flush()


def build_moat():
    g=Geo("DryMoat")
    # Foso completamente seco: no hay lámina de agua ni plano azul.
    # El fondo baja respecto a la cubierta y usa basalto agrietado para dar profundidad.
    floor_z=lambda r,a: -27.0 + 1.8*sin(11*a) + 1.0*sin(23*a+0.4)
    g.ring_surface(MOAT_INNER,MOAT_OUTER, floor_z, MAT("stone_dark",0.96), 384, 5)
    # Dos coronas pétreas de contención y una arista rota en el fondo.
    for rr in (MOAT_INNER+5, MOAT_OUTER-5):
        g.torus((0,0,-5),rr,9,MAT("stone_dark"),384,9)
        g.torus((0,0,2),rr-5,3.0,MAT("stone_light",0.78),320,7)
    g.torus((0,0,-27), (MOAT_INNER+MOAT_OUTER)/2, 1.8, MAT("bone_dark"), 320, 6)
    # Juntas radiales de losas y grietas; patrón de pavimento seco, no ondas.
    for i in range(64):
        a=2*pi*i/64
        r0=MOAT_INNER+18
        r1=MOAT_OUTER-18
        p0=point_on_ring(r0,a,-25.5)
        p1=point_on_ring(r1,a+0.012*sin(i*2.7),-25.5)
        g.beam(p0,p1,1.5 if i%4 else 2.5,MAT("bone_dark"),5)
    # Placas partidas, cascotes y pilares derruidos para que el foso tenga lectura propia.
    rng=random.Random(SEED+707)
    for i in range(54):
        a=rng.uniform(0,2*pi)
        r=rng.uniform(MOAT_INNER+26,MOAT_OUTER-24)
        x,y=r*cos(a),r*sin(a)
        z=-25+rng.uniform(-1.5,1.5)
        if i%3==0:
            g.box((rng.uniform(14,32),rng.uniform(22,46),rng.uniform(3,7)),
                  (x,y,z+2),MAT("stone"),yaw=a+rng.uniform(-0.5,0.5))
        elif i%3==1:
            g.sphere((x,y,z+5),(rng.uniform(7,15),rng.uniform(6,12),rng.uniform(5,11)),MAT("cliff"),8,5)
        else:
            g.beam((x-8*cos(a),y-8*sin(a),z),(x+8*cos(a+0.4),y+8*sin(a+0.4),z+rng.uniform(7,16)),
                   rng.uniform(2.0,3.8),MAT("bone_dark"),6)
    # Cuatro escaleras de servicio descienden al canal desde los puentes cardinales.
    for a in (GATE_ANGLE,0,pi/2,pi):
        for side in (-1,1):
            aa=a+side*0.10
            for k in range(8):
                t=k/7
                rr=MOAT_INNER+28 + t*54
                x,y=point_on_ring(rr,aa,0)[:2]
                z=8-t*30
                g.box((18,24,5),(x,y,z),MAT("stone"),yaw=aa+pi/2)
    g.flush()


# -----------------------------------------------------------------------------
# MURALLA EXTERIOR Y BASTIONES
# -----------------------------------------------------------------------------
def add_wall_arc(g, r_inner, r_outer, z0, z1, a0, a1, material, segments=48):
    verts=[]; faces=[]
    for z in (z0,z1):
        for r in (r_inner,r_outer):
            for i in range(segments+1):
                a=lerp(a0,a1,i/segments)
                verts.append((r*cos(a),r*sin(a),z))
    m=segments+1
    # índices: inner-bottom, outer-bottom, inner-top, outer-top
    ib=0; ob=m; it=2*m; ot=3*m
    for i in range(segments):
        faces.append((ib+i,ib+i+1,ob+i+1,ob+i))
        faces.append((it+i,ot+i,ot+i+1,it+i+1))
        faces.append((ib+i,it+i,it+i+1,ib+i+1))
        faces.append((ob+i,ob+i+1,ot+i+1,ot+i))
    faces.extend([(ib,ob,ot,it),(ib+segments,it+segments,ot+segments,ob+segments)])
    g.mesh(verts,faces,material)


def gate_angle_distance(a):
    return min(abs(angle_delta(a, v)) for v in (GATE_ANGLE,0,pi/2,pi,-pi/2))


def build_outer_wall():
    g=Geo("OuterWall")
    rin=WALL_RADIUS-WALL_THICKNESS/2
    rout=WALL_RADIUS+WALL_THICKNESS/2
    # Cuatro huecos reales para puentes/puertas, no una muralla continua atravesando accesos.
    gate_angles=[GATE_ANGLE % (2*pi),0.0,pi/2,pi]
    half_open=[0.120,0.060,0.060,0.060]
    # Trabajar en [0, 2pi) evita que la puerta oeste (pi) deje media abertura
    # cerrada por el corte del intervalo -pi/pi.
    cuts=sorted([(a-h,a+h) for a,h in zip(gate_angles,half_open)],key=lambda p:p[0])
    intervals=[]
    cursor=0.0
    for lo,hi in cuts:
        if lo>cursor:
            intervals.append((cursor,lo))
        cursor=max(cursor,hi)
    if cursor<2*pi:
        intervals.append((cursor,2*pi))
    for lo,hi in intervals:
        add_wall_arc(g,rin,rout,0,128,lo,hi,MAT("stone"),max(8,int((hi-lo)*WALL_RADIUS/15)))
        # Pasarela superior y almenas colocadas sobre el arco.
        midr=WALL_RADIUS
        n=max(3,int((hi-lo)*WALL_RADIUS/33))
        for j in range(n+1):
            a=lerp(lo,hi,j/n)
            x,y=point_on_ring(midr,a,134)[:2]
            g.box((18,18,18),(x,y,134),MAT("stone_light"),yaw=a+pi/2)
        # Friso exterior con banda metálica oscura.
        g.torus((0,0,104),rout+1,1.4,MAT("gold",0.5,0.55),256,5)
    # Torres de defensa cada 12 grados, evitando los cuatro portales.
    tower_count=56
    for i in range(tower_count):
        a=2*pi*i/tower_count
        if gate_angle_distance(a)<0.105:
            continue
        x,y=point_on_ring(WALL_RADIUS,a,0)[:2]
        g.cylinder((x,y,75),25,150,MAT("stone_dark"),18)
        g.cylinder((x,y,154),30,12,MAT("stone_light"),18)
        g.torus((x,y,96),25,2.5,MAT("gold",0.5,0.45),20,6)
        g.cylinder((x,y,173),17,26,MAT("stone"),16,radius_top=2)
        g.sphere((x,y,190),(4,4,5),MAT("violet",0.3,0.1,1.4),8,5)
        # Garitas y almenas compactas.
        for k in range(8):
            aa=2*pi*k/8
            xx=x+22*cos(aa); yy=y+22*sin(aa)
            g.box((9,9,14),(xx,yy,139),MAT("stone_light"),yaw=aa)
        # Ventana de torre hacia el foso.
        fx=x-24*cos(a); fy=y-24*sin(a)
        g.box((8,2,20),(fx,fy,87),MAT("glass",0.35,0,3),yaw=a+pi/2)
    # Contrafuertes de gran escala cada cuarto de vuelta, con remates de calavera.
    for idx,a in enumerate((GATE_ANGLE+pi/4, GATE_ANGLE+3*pi/4, GATE_ANGLE+5*pi/4, GATE_ANGLE+7*pi/4)):
        x,y=point_on_ring(WALL_RADIUS+WALL_THICKNESS*0.10,a,0)[:2]
        g.cylinder((x,y,84),34,168,MAT("stone_dark"),20,radius_top=29)
        g.cylinder((x,y,174),43,14,MAT("stone_light"),20)
        g.torus((x,y,188),28,5,MAT("gold",0.5,0.55),24,7)
        g.sphere((x,y,220),(20,17,26),MAT("bone"),12,8)
        for side in (-1,1):
            g.sphere((x+side*9,y-14,225),(4,3,6),MAT("ghost",0.25,0,2.6),7,5)
    # Cuatro puertas secundarias de piedra, una por cada punto cardinal.
    for idx,a in enumerate((0,pi/2,pi)):
        x,y=point_on_ring(WALL_RADIUS,a,0)[:2]
        # Columnas laterales del arco; la entrada principal sur se construye aparte.
        for side in (-1,1):
            px=x+side*64*(-sin(a)); py=y+side*64*cos(a)
            g.box((30,32,152),(px,py,76),MAT("stone_dark"),yaw=a+pi/2)
            g.cylinder((px,py,158),18,20,MAT("stone_light"),12)
        # arco con dovelas segmentadas
        for j in range(13):
            t=pi*j/12
            local_x=70*cos(t)
            z=120+58*sin(t)
            px=x+local_x*(-sin(a)); py=y+local_x*cos(a)
            g.box((24,32,16),(px,py,z),MAT("stone_light"),yaw=a+pi/2+t-pi/2)
        g.box((22,12,56),(x,y,28),MAT("wood_dark"),yaw=a+pi/2)
        g.sphere((x,y,185),(10,10,12),MAT("ghost",0.3,0,2.5),8,5)
    g.flush()


# -----------------------------------------------------------------------------
# PUERTAS, PUENTE Y EMBLEMA DE CALAVERA
# -----------------------------------------------------------------------------
def build_main_gate():
    g=Geo("MainGate")
    a=GATE_ANGLE
    gx,gy=point_on_ring(WALL_RADIUS,a,0)[:2]
    g=GeoLocalScale(g,(gx,gy,0.0),1.34,1.34,1.42)
    # Dos torres-pilar gigantes, con basamento, fustes y remates.
    for side in (-1,1):
        x=gx+side*118; y=gy
        g.box((60,86,174),(x,y,87),MAT("stone_dark"))
        g.box((70,94,18),(x,y,178),MAT("stone_light"))
        g.cylinder((x,y,214),30,55,MAT("stone"),16,radius_top=20)
        g.cylinder((x,y,258),24,42,MAT("roof_purple"),14,radius_top=0)
        g.sphere((x,y,285),(8,8,10),MAT("violet",0.3,0,2),8,5)
        # Escudo óseo lateral
        g.sphere((x-side*14,y-46,116),(27,7,34),MAT("bone"),10,6)
        g.sphere((x-side*14,y-53,120),(6,3,8),MAT("stone_dark"),8,5)
    # Dintel superior masivo, con almenas y placa del nombre.
    g.box((292,86,35),(gx,gy,195),MAT("stone"))
    g.box((250,10,16),(gx,gy-46,211),MAT("gold",0.52,0.5))
    g.box((230,8,20),(gx,gy-53,245),MAT("stone_dark"))
    g.box((224,8,27),(gx,gy-48,181),MAT("stone_dark"))
    g.box((230,5,3),(gx,gy-53,196),MAT("gold",0.48,0.55))
    # Cráneo frontal: volumen, órbitas, nariz, mandíbula y dientes.
    skull_y=gy-64
    g.sphere((gx,skull_y,296),(102,28,82),MAT("bone"),18,12)
    g.sphere((gx,skull_y-13,241),(79,20,34),MAT("bone"),16,9)
    # Pómulos
    for side in (-1,1):
        g.sphere((gx+side*78,skull_y-15,274),(27,15,28),MAT("bone"),10,6)
        g.sphere((gx+side*43,skull_y-28,305),(27,7,31),MAT("stone_dark"),12,8)
        # cuernos óseos que enmarcan la entrada
        g.beam((gx+side*82,skull_y,332),(gx+side*128,skull_y+5,392),12,MAT("bone"),10)
        g.beam((gx+side*128,skull_y+5,392),(gx+side*151,skull_y+12,424),7,MAT("bone"),8)
    # Nariz triangular simulada con tres piezas oscuras
    g.sphere((gx,skull_y-30,270),(12,5,18),MAT("stone_dark"),8,5)
    # Cuatro incisivos y dientes laterales
    for i in range(10):
        xx=gx+(i-4.5)*15
        g.box((11,13,22),(xx,skull_y-30,231),MAT("bone"),yaw=0)
        g.box((11,12,13),(xx,skull_y-30,252),MAT("stone_light"))
    # Ojos espectrales alrededor de las órbitas (sin tapar el negro central)
    for side in (-1,1):
        g.sphere((gx+side*43,skull_y-35,307),(9,3,11),MAT("ghost",0.25,0,3.8),8,5)
    # Roseta pirata en la frente, como insignia de entrada.
    g.torus((gx,skull_y-33,354),18,4,MAT("gold",0.5,0.5),20,6,normal=(0,1,0))
    g.sphere((gx,skull_y-39,354),(8,3,8),MAT("stone_dark"),8,5)
    # Nombre en el frontal superior
    signmat=MAT("gold",0.35,0.25,0.8)
    add_text("Gate_Title","THRILLER BARK",(gx,gy-74,243),22.8,signmat)
    # Faroles ceremoniales colgando del dintel
    for side in (-1,1):
        lx=gx+side*28
        g.beam((lx,gy-50,195),(lx,gy-50,166),2,MAT("iron"),8)
        g.sphere((lx,gy-50,158),(8,8,11),MAT("glass",0.28,0,4),8,5)
    g.flush()


def build_bridges():
    g=Geo("Bridges")
    # Puente principal ancho y tres secundarios para que la muralla sea accesible.
    for idx,a in enumerate((GATE_ANGLE,0,pi/2,pi)):
        rmid=(MOAT_INNER+MOAT_OUTER)/2
        length=MOAT_OUTER-MOAT_INNER+90
        cx,cy=point_on_ring(rmid,a,0)[:2]
        yaw=a+pi/2
        # Puentes de servicio anchos, aptos para caravanas y encuentros.
        bridge_width=116 if idx==0 else 96
        g.box((bridge_width,length,22),(cx,cy,5),MAT("stone_light"),yaw=yaw)
        g.box((bridge_width-12,length,5),(cx,cy,18),MAT("stone"),yaw=yaw)
        for side in (-1,1):
            # parapetos y postes
            ox=side*(bridge_width/2-8)
            g.box((10,length,24),(cx+ox*cos(yaw),cy+ox*sin(yaw),23),MAT("stone_dark"),yaw=yaw)
            count= max(5,int(length/28))
            for k in range(count+1):
                t=-length/2+length*k/count
                px=cx+t*(-sin(a))+side*(bridge_width/2-14)*cos(a)
                py=cy+t*cos(a)+side*(bridge_width/2-14)*sin(a)
                g.cylinder((px,py,38),5,28,MAT("stone_light"),8)
                g.sphere((px,py,54),(5,5,5),MAT("gold",0.5,0.4),6,4)
        # Arcos de apoyo en mitad del foso
        for t in (-0.32,0.32):
            rr=rmid+t*length
            px,py=point_on_ring(rr,a,0)[:2]
            g.cylinder((px,py,-1),17,18,MAT("stone_dark"),12)
        marker("Bridge_%02d"%idx,"bridge",cx,cy,19,angle=round(a,3),width=bridge_width)
    g.flush()


# -----------------------------------------------------------------------------
# CALLES, PLAZAS Y BARANDILLAS
# -----------------------------------------------------------------------------
def add_arc_road(g, radius, width, material, z=8.0, segments=256):
    g.ring_surface(radius-width/2,radius+width/2,z,material,segments,1)


def build_roads():
    g=Geo("Roads")
    # Paseo circular separa de forma limpia la ciudadela, el bosque y los barrios.
    add_arc_road(g,760,34,MAT("stone_dark"),8,384)
    for rr in (742,778):
        g.torus((0,0,10),rr,2.4,MAT("stone_light"),320,5)
    # Ocho avenidas radiales, con una banda peatonal y bordes de adoquín.
    for i in range(8):
        a=2*pi*i/8+GATE_ANGLE
        r0=690; r1=1550; width=36
        x0,y0=point_on_ring(r0,a,0)[:2]
        x1,y1=point_on_ring(r1,a,0)[:2]
        z0=ground_z(x0,y0)+6; z1=ground_z(x1,y1)+6
        vx=-sin(a)*width/2; vy=cos(a)*width/2
        verts=[(x0+vx,y0+vy,z0),(x0-vx,y0-vy,z0),(x1-vx,y1-vy,z1),(x1+vx,y1+vy,z1)]
        g.surface(verts,[(0,1,2,3)],MAT("stone"))
        for r in range(850,1550,100):
            x,y=point_on_ring(r,a,0)[:2]
            z=ground_z(x,y)
            for side in (-1,1):
                lx=x+side*25*(-sin(a)); ly=y+side*25*cos(a)
                g.cylinder((lx,ly,z+18),2.4,36,MAT("iron"),8)
                g.box((10,10,11),(lx,ly,z+39),MAT("iron"))
                g.sphere((lx,ly,z+48),(5,5,7),MAT("glass",0.3,0,3.3),8,5)
    # Plaza del mercado, fuera del anillo forestal y con un claro propio.
    px,py=point_on_ring(1050,GATE_ANGLE-0.72,0)[:2]
    pz=ground_z(px,py)+6
    g.cylinder((px,py,pz+3),112,7,MAT("stone_dark"),40)
    g.torus((px,py,pz+8),98,3,MAT("gold",0.5,0.35),56,7)
    g.cylinder((px,py,pz+15),28,22,MAT("stone_light"),24,radius_top=16)
    g.sphere((px,py,pz+34),(18,18,22),MAT("ghost",0.25,0,2.7),12,8)
    for i in range(8):
        a=2*pi*i/8
        bx=px+132*cos(a); by=py+132*sin(a)
        g.box((50,14,10),(bx,by,pz+6),MAT("wood"),yaw=a)
    marker("RoseSquare","plaza",px,py,pz+5,feature="Fuente fantasmal")
    # Patio exterior de acceso: espacio vacío para lectura y tránsito.
    qx,qy=point_on_ring(960,GATE_ANGLE+0.10,0)[:2]
    qz=ground_z(qx,qy)+5
    g.cylinder((qx,qy,qz),98,7,MAT("stone"),40)
    g.torus((qx,qy,qz+5),88,2.5,MAT("gold",0.55,0.3),56,6)
    g.flush()

# -----------------------------------------------------------------------------
# CASTILLO CENTRAL Y COLINA
# -----------------------------------------------------------------------------
def add_tower(g,x,y,zbase,radius,height,roof_mat=None,style="spire",clock=False):
    roof_mat=roof_mat or MAT("roof")
    g.cylinder((x,y,zbase+height/2),radius,height,MAT("stone"),18,radius_top=radius*0.92)
    for zf in (0.18,0.52,0.84):
        g.torus((x,y,zbase+height*zf),radius*0.99,2.0,MAT("stone_light"),20,5)
    # Ventanas altas en cuatro caras
    for k in range(4):
        a=k*pi/2
        wx=x+(radius+0.8)*cos(a); wy=y+(radius+0.8)*sin(a)
        g.box((7,3,19),(wx,wy,zbase+height*0.55),MAT("glass",0.3,0,2.3),yaw=a+pi/2)
    g.cylinder((x,y,zbase+height+6),radius+5,12,MAT("stone_light"),18)
    roofbase=zbase+height+12
    if style=="onion":
        g.sphere((x,y,roofbase+radius*0.54),(radius*1.14,radius*1.14,radius*0.74),roof_mat,14,9)
        g.cylinder((x,y,roofbase+radius*1.28),radius*0.38,radius*0.65,roof_mat,14,radius_top=0.4)
        top=roofbase+radius*1.65
    else:
        g.cylinder((x,y,roofbase+height*0.34),radius*1.16,height*0.68,roof_mat,16,radius_top=0.0)
        top=roofbase+height*0.68
    g.beam((x,y,top-3),(x,y,top+24),1.6,MAT("gold",0.45,0.55),6)
    g.sphere((x,y,top+27),(3.8,3.8,4.5),MAT("violet",0.3,0,2.4),8,5)
    if clock:
        # esfera de reloj orientada hacia el sur, con marco y agujas
        fy=y-radius-4
        g.sphere((x,fy,zbase+height*0.68),(radius*0.67,4,radius*0.67),MAT("stone_dark"),14,9)
        g.torus((x,fy-3,zbase+height*0.68),radius*0.64,2.3,MAT("gold",0.4,0.5),32,6,normal=(0,1,0))
        g.beam((x,fy-8,zbase+height*0.68),(x,fy-8,zbase+height*0.68+radius*0.38),1.5,MAT("gold"),6)
        g.beam((x,fy-8,zbase+height*0.68),(x+radius*0.32,fy-8,zbase+height*0.68-2),1.5,MAT("gold"),6)
    return top


def build_castle():
    """Castillo central monumental: gran basamento, nave, alas, ábside y torres."""
    g=GeoScale(Geo("Castle"),1.62,1.62,1.72)
    base=64.0

    # Cinco terrazas concéntricas; cada escalón se reduce de manera progresiva.
    for radius, zc, depth, material in (
        (590, base+17, 34, "stone_dark"),
        (558, base+40, 16, "stone"),
        (528, base+59, 18, "stone_light"),
        (493, base+80, 18, "stone_dark"),
        (462, base+101, 18, "stone"),
        (430, base+123, 22, "stone_light"),
    ):
        g.cylinder((0,0,zc),radius,depth,MAT(material),128)
    for radius,z,minor in ((575,base+36,5),(542,base+50,3),(510,base+70,4.2),
                           (478,base+91,3.8),(444,base+112,4.5)):
        g.torus((0,0,z),radius,minor,MAT("gold",0.48,0.56),144,8)

    # Muro anular de la ciudadela alta con garitas, almenas y cuatro puertas.
    bastion_r=485
    for i in range(32):
        a=2*pi*i/32
        x,y=point_on_ring(bastion_r,a,0)[:2]
        g.cylinder((x,y,base+159),22,78,MAT("stone_dark"),18)
        g.cylinder((x,y,base+201),27,10,MAT("stone_light"),18)
        g.torus((x,y,base+207),19,2.7,MAT("gold",0.48,0.55),20,6)
        for k in range(6):
            aa=2*pi*k/6
            g.box((8,8,13),(x+23*cos(aa),y+23*sin(aa),base+215),MAT("stone_light"),yaw=aa)

    # Escalinata ceremonial ancha: peldaños separados, sin una viga sólida bajo el tramo.
    stair_count=48
    for i in range(stair_count):
        t=i/(stair_count-1)
        y=-900+i*14.5
        z=base+8+i*3.0
        g.box((184,14.7,7.5),(0,y,z),MAT("stone_light"))
        for side in (-1,1):
            g.cylinder((side*101,y,z+8),3.6,17,MAT("stone_dark"),9)
            if i%4==0:
                g.sphere((side*101,y,z+19),(5.5,5.5,6.5),MAT("gold",0.45,0.62),8,5)
    for side in (-1,1):
        # Pasamanos inclinados siguiendo la pendiente real de la escalera.
        g.beam((side*105,-900,base+17),(side*105,-205,base+163),8,MAT("stone_dark"),10,6)
        for i in range(20):
            t=i/19
            yy=lerp(-888,-218,t)
            zz=lerp(base+24,base+153,t)
            g.cylinder((side*105,yy,zz),4.2,15,MAT("stone_light"),9)

    floor=base+150
    wall_z=floor+8
    wall_h=184
    th=22

    # Nave central (500 x 400 unidades locales). Huecos reales de entrada en cada frente.
    # Fachada sur: puerta de 160 unidades y dos grandes paños laterales.
    for x0,x1 in ((-250,-82),(82,250)):
        g.box((x1-x0,th,wall_h),((x0+x1)/2,-200,wall_z+wall_h/2),MAT("stone"))
    g.box((190,th,26),(0,-200,wall_z+wall_h-13),MAT("stone_light"))
    # Fachada norte con arco de conexión al salón del trono.
    for x0,x1 in ((-250,-72),(72,250)):
        g.box((x1-x0,th,wall_h),((x0+x1)/2,200,wall_z+wall_h/2),MAT("stone"))
    g.box((156,th,26),(0,200,wall_z+wall_h-13),MAT("stone_light"))

    # Muros laterales segmentados: puertas a las alas y corredores, nunca taponados.
    for side in (-1,1):
        x=side*250
        for y0,y1 in ((-200,-70),(-5,88),(150,200)):
            if y1>y0:
                g.box((th,y1-y0,wall_h),(x,(y0+y1)/2,wall_z+wall_h/2),MAT("stone"))
        for yy in (-70,-5,88,150):
            g.box((th,65,28),(x,yy,wall_z+wall_h-14),MAT("stone_light"))

    # Alas laterales: biblioteca al oeste y comedor/armas al este.
    for side in (-1,1):
        cx=side*355
        # Frente y trasera de ala; el centro interior queda conectado a la nave.
        g.box((210,th,164),(cx,-170,wall_z+82),MAT("stone"))
        g.box((210,th,164),(cx,170,wall_z+82),MAT("stone"))
        g.box((th,340,164),(side*460,0,wall_z+82),MAT("stone"))
        # Tabiques interiores cortos para separar las salas sin bloquear los accesos.
        g.box((10,92,126),(side*335,-122,wall_z+63),MAT("stone_dark"))
        g.box((10,92,126),(side*335,122,wall_z+63),MAT("stone_dark"))
        # Cornisa y cubierta gótica del ala; al girarla, la cumbrera sigue el eje largo.
        g.box((222,352,14),(cx,0,wall_z+169),MAT("stone_light"))
        g.gable((cx,0,wall_z+177),218,352,126,MAT("roof_purple"),yaw=pi/2)

    # Ábside norte: salón del trono y capilla interior, más alto que las alas.
    g.box((340,th,194),(0,430,wall_z+97),MAT("stone"))
    g.box((th,230,194),(-170,315,wall_z+97),MAT("stone"))
    g.box((th,230,194),(170,315,wall_z+97),MAT("stone"))
    g.box((120,th,194),(-110,200,wall_z+97),MAT("stone"))
    g.box((120,th,194),(110,200,wall_z+97),MAT("stone"))
    g.box((100,th,32),(0,200,wall_z+178),MAT("stone_light"))
    g.gable((0,315,wall_z+202),354,242,150,MAT("roof"))

    # Cubierta principal en cuatro paños. Se deja una lucerna longitudinal central
    # para poder leer el gran salón desde arriba sin una losa que lo tape.
    # Dos faldones que llegan hasta la línea central (antes dejaban una brecha de 66 unidades)
    g.gable((0,-100,wall_z+180),530,200,142,MAT("roof_purple"))
    g.gable((0,100,wall_z+180),530,200,142,MAT("roof_purple"))
    # Valle entre ambos faldones cerrado con la misma sombra del tejado (sin remates dorados)
    g.box((530,26,16),(0,0,wall_z+182),MAT("roof_purple"))
    for side in (-1,1):
        g.beam((side*252,-192,wall_z+176),(side*252,190,wall_z+176),8,MAT("stone_light"),10)
        for yy in (-140,-40,60,160):
            # Contrafuertes exteriores escalonados, sin atravesar el salón.
            g.beam((side*252,yy,wall_z+24),(side*305,yy,wall_z+185),8,MAT("stone_dark"),9,5)

    # Gran torre del reloj posterior, claramente por encima del volumen de la nave.
    clock_base=wall_z+210
    g.box((142,142,174),(0,330,clock_base+87),MAT("stone_dark"))
    g.box((166,166,18),(0,330,clock_base+174),MAT("stone_light"))
    add_tower(g,0,330,clock_base+183,76,410,MAT("roof"),"spire",True)

    # Ocho torres mayores y seis agujas menores, distribuidas según la planta.
    major_towers=(
        (-220,-205,56,278,"onion"),(220,-205,56,278,"onion"),
        (-220,190,50,252,"spire"),(220,190,50,252,"spire"),
        (-460,-132,38,205,"spire"),(460,-132,38,205,"onion"),
        (-460,132,38,205,"onion"),(460,132,38,205,"spire"),
    )
    for x,y,r,h,style in major_towers:
        add_tower(g,x,y,wall_z-8,r,h,MAT("roof_purple"),style)
    # Torretas pequeñas: nacen desde la superficie real del faldón, sin atravesar el techo.
    def roof_surface_z(yy):
        d = min(abs(yy - 100), abs(yy + 100))
        return wall_z + 180 + 142 * max(0.0, 1.0 - d / 100.0)
    for x,y in ((-126,-55),(126,-55),(-126,90),(126,90),(0,205),(0,-205)):
        base = roof_surface_z(y) - 6 if abs(y) < 200 else wall_z + 125
        add_tower(g,x,y,base,24,128,MAT("roof_purple"),"onion")

    # Fachada: rosetón grande, vidrieras altas, pilastras y estatuas de gárgolas.
    g.torus((0,-215,wall_z+105),50,5.8,MAT("gold",0.43,0.62),48,8,normal=(0,1,0))
    g.sphere((0,-218,wall_z+105),(37,5,39),MAT("glass_blue",0.25,0,2.8),18,12)
    for side in (-1,1):
        for xx in (side*112,side*184):
            g.box((38,5,94),(xx,-212,wall_z+96),MAT("glass",0.24,0,2.6))
            g.box((6,9,104),(xx-22,-216,wall_z+96),MAT("gold",0.5,0.5))
            g.box((6,9,104),(xx+22,-216,wall_z+96),MAT("gold",0.5,0.5))
            g.box((48,8,7),(xx,-216,wall_z+48),MAT("stone_light"))
            g.box((48,8,7),(xx,-216,wall_z+144),MAT("stone_light"))
    # Contrafuertes verticales con remates, colocados fuera del volumen interior.
    for side in (-1,1):
        for yy in (-150,-40,70,165):
            g.beam((side*248,yy,wall_z+18),(side*302,yy,wall_z+190),11,MAT("stone_dark"),10,7)
            g.sphere((side*302,yy,wall_z+194),(13,13,16),MAT("stone_light"),9,6)
    # Gárgolas pequeñas a lo largo de cornisas.
    for i in range(20):
        a=2*pi*i/20
        x,y=point_on_ring(290,a,0)[:2]
        z=wall_z+174
        g.sphere((x,y,z),(13,10,17),MAT("stone_dark"),9,6)
        g.beam((x,y,z+4),(x+18*cos(a),y+18*sin(a),z+25),3.2,MAT("stone_light"),7)

    add_text("CastleName_V14","THRILLER BARK",(0,-340,(wall_z+110)*1.72),38,MAT("gold",0.42,0.55,1.0))
    g.flush()
    marker("Castle_Entrance","boss_gate",0,-324,(floor+12)*1.72,boss="Gecko Moria")
    marker("Castle_Keep","castle",0,535,(clock_base+650)*1.72,zone="central_keep")


def build_castle_interior():
    """Interior jugable del castillo: gran nave, alas temáticas, ábside y galerías."""
    g=GeoScale(Geo("CastleInterior"),1.62,1.62,1.72)
    base=64.0
    floor=base+150
    z0=floor+8

    # Suelos independientes con juntas de latón: no hay bloques que crucen las salas.
    g.box((500,400,16),(0,0,floor),MAT("stone_light"))
    g.box((210,340,16),(-355,0,floor),MAT("stone_light"))
    g.box((210,340,16),(355,0,floor),MAT("stone_light"))
    g.box((340,230,16),(0,315,floor),MAT("stone_light"))
    # Umbrales de piedra entre la nave, las alas y el ábside.
    for x in (-250,250):
        g.box((16,84,12),(x,0,floor+9),MAT("stone_dark"))
    g.box((150,14,12),(0,200,floor+9),MAT("stone_dark"))

    # Gran alfombra ceremonial con bordes, medallones y losas radiales.
    g.box((82,340,3),(0,-4,z0+2),MAT("red"))
    for side in (-1,1):
        g.box((5,340,3),(side*39,-4,z0+4),MAT("gold",0.45,0.48))
    for yy in range(-150,171,40):
        g.torus((0,yy,z0+5),14,1.8,MAT("gold",0.48,0.46),24,6)

    # Nave principal: pilares laterales y pedestales, dejando despejado el eje central.
    for x in (-212,212):
        for y in (-142,-48,48,142):
            g.cylinder((x,y,z0+91),12,182,MAT("stone_dark"),18)
            g.cylinder((x,y,z0+12),20,14,MAT("stone_light"),18)
            g.cylinder((x,y,z0+178),18,12,MAT("stone_light"),18)
            g.torus((x,y,z0+38),12,2.0,MAT("gold",0.48,0.45),18,5)

    # Arcos góticos segmentados. Se evita una única viga horizontal que atraviese la nave.
    for x in (-190,-65,65,190):
        pts=[]
        for k in range(9):
            y=-176+k*44.0
            z=z0+150+62*(1.0-(abs(y)/176.0)**1.35)
            pts.append((x,y,z))
        for a,b in zip(pts,pts[1:]):
            g.beam(a,b,7.2,MAT("stone_light"),10,7.2)
        g.sphere(pts[4],(10,10,10),MAT("gold",0.45,0.5),9,6)

    # Escaleras gemelas en los laterales; peldaños separados y barandillas en pendiente.
    upper=floor+132
    for side in (-1,1):
        x=side*160
        for i in range(22):
            y=-151+i*10.4
            h=6+i*5.7
            g.box((58,11,7),(x,y,z0+h/2),MAT("stone_light"))
        g.beam((x+side*35,-157,z0+8),(x+side*35,72,z0+132),5.2,MAT("gold",0.45,0.55),9,4)
        g.beam((x-side*35,-157,z0+8),(x-side*35,72,z0+132),5.2,MAT("stone_dark"),9,4)
        for i in range(12):
            t=i/11
            yy=lerp(-145,67,t)
            zz=z0+16+t*108
            g.cylinder((x+side*35,yy,zz),3,14,MAT("stone_light"),8)

    # Sala del trono, en el ábside norte, con estrado y dosel.
    g.box((178,105,18),(0,340,z0+10),MAT("stone_dark"))
    g.box((145,78,20),(0,340,z0+29),MAT("gold",0.46,0.5))
    g.box((68,38,94),(0,360,z0+85),MAT("wood_dark"))
    g.box((88,10,16),(0,337,z0+53),MAT("red"))
    for side in (-1,1):
        g.box((19,80,28),(side*48,340,z0+45),MAT("gold",0.46,0.5))
        g.sphere((side*48,340,z0+66),(12,12,16),MAT("violet",0.3,0.2,1.5),10,6)
    g.gable((0,360,z0+142),142,82,72,MAT("roof_purple"))

    # Biblioteca oeste: estanterías completas, libros por color y mesas de lectura.
    for y in (-126,-54,18,90,142):
        g.box((14,58,126),(-438,y,z0+63),MAT("wood_dark"))
        for level in range(5):
            zz=z0+15+level*23
            g.box((18,62,4),(-438,y,zz),MAT("wood_light"))
            for k in range(6):
                bx=-438+(k-2.5)*8.0
                bookmat=MAT(("roof_purple","red","gold","wood","stone_blue","green")[(k+level)%6],0.84,0.02)
                g.box((6,8,16),(bx,y-15,zz+10),bookmat)
    for y in (-76,48):
        g.box((82,42,10),(-348,y,z0+14),MAT("wood_dark"))
        for x in (-377,-319):
            g.cylinder((x,y,z0+34),2.5,40,MAT("wood"),8)
    # Escalerilla de biblioteca contra la pared, no sobre las mesas.
    g.beam((-425,-132,z0+20),(-425,144,z0+114),2.8,MAT("gold",0.45,0.5),8,2.0)

    # Comedor este: mesa central, doce sillas y aparador pegado a la pared.
    g.box((88,196,14),(352,0,z0+14),MAT("wood_dark"))
    g.box((92,200,6),(352,0,z0+24),MAT("wood_light"))
    for y in (-78,-39,0,39,78):
        for side in (-1,1):
            x=352+side*57
            g.box((27,27,12),(x,y,z0+12),MAT("wood"))
            g.box((27,6,30),(x,y+side*12,z0+31),MAT("wood_dark"))
    g.box((118,18,72),(352,145,z0+36),MAT("wood_dark"))
    for x in (318,352,386):
        g.sphere((x,133,z0+78),(8,8,8),MAT("gold",0.4,0.55),8,5)

    # Armería sur-este: soportes y perchas decorativas, sin armas funcionales.
    g.box((132,14,92),(350,-120,z0+46),MAT("wood_dark"))
    for x in (302,326,350,374,398):
        g.beam((x,-108,z0+20),(x,-108,z0+74),2.8,MAT("iron",0.55,0.65),7)
        g.sphere((x,-108,z0+83),(4,4,5),MAT("gold",0.45,0.45),7,4)

    # Laboratorio y cocina en el ala posterior: dos superficies de trabajo separadas.
    g.box((132,18,42),(-88,238,z0+21),MAT("stone_dark"))
    g.box((120,20,8),(-88,238,z0+46),MAT("wood_light"))
    g.box((132,18,42),(88,238,z0+21),MAT("stone_dark"))
    g.box((120,20,8),(88,238,z0+46),MAT("wood_light"))
    for x in (-132,-100,-68,68,100,132):
        g.cylinder((x,208,z0+25),12,25,MAT("iron",0.42,0.6),16)
        g.torus((x,208,z0+39),11,2,MAT("gold",0.42,0.55),18,6)
        g.sphere((x,208,z0+48),(4.5,4.5,7),MAT("ghost",0.25,0,2.5),8,5)
    for x in (-128,-48,48,128):
        g.box((14,14,25),(x,273,z0+56),MAT("glass",0.25,0,2.2))

    # Vidrieras altas empotradas en muros laterales y el frente; montantes separados.
    for side in (-1,1):
        for y in (-118,-18,82,154):
            g.box((5,36,92),(side*248,y,z0+100),MAT("glass_blue",0.25,0,2.4))
            g.box((7,4,102),(side*248,y-21,z0+100),MAT("gold",0.45,0.55))
            g.box((7,4,102),(side*248,y+21,z0+100),MAT("gold",0.45,0.55))
    for x in (-170,-90,90,170):
        g.box((42,5,90),(x,-200,z0+100),MAT("glass",0.25,0,2.4))

    # Galería superior en cuatro lados: el hueco central del atrio permanece abierto.
    g.box((58,326,12),(-218,0,upper),MAT("stone_light"))
    g.box((58,326,12),(218,0,upper),MAT("stone_light"))
    g.box((430,48,12),(0,174,upper),MAT("stone_light"))
    g.box((430,48,12),(0,-174,upper),MAT("stone_light"))
    # Barandillas con balaustres verticales; no hay vigas atravesando el vacío central.
    for side in (-1,1):
        inner_x=side*185
        g.box((6,300,18),(inner_x,0,upper+15),MAT("iron"))
        for i in range(21):
            y=-145+i*14.5
            g.cylinder((inner_x,y,upper+29),2.4,27,MAT("stone_light"),8)
    for i in range(25):
        x=-180+i*15
        g.cylinder((x,150,upper+29),2.2,26,MAT("stone_light"),8)
        g.cylinder((x,-150,upper+29),2.2,26,MAT("stone_light"),8)

    # Estancias de lectura y cuadros en las galerías superiores de las alas.
    for side in (-1,1):
        g.box((190,330,12),(side*355,0,upper),MAT("stone_light"))
        for y in (-112,-42,28,98):
            g.box((14,52,94),(side*438,y,upper+53),MAT("wood_dark"))
            for level in range(3):
                g.box((18,56,4),(side*438,y,upper+18+level*29),MAT("wood_light"))
        g.box((74,34,10),(side*340,-18,upper+12),MAT("wood_dark"))

    # Tercer piso reducido dentro del cuerpo del reloj, con cámara superior y escalera lateral.
    third=upper+116
    g.box((210,150,12),(0,318,third),MAT("stone_light"))
    for side in (-1,1):
        g.box((12,150,92),(side*105,318,third+52),MAT("stone"))
    g.box((210,12,92),(0,393,third+52),MAT("stone"))
    g.box((210,12,92),(0,243,third+52),MAT("stone"))
    for i in range(20):
        h=6+i*5.7
        g.box((48,9,7),(0,204+i*8.6,upper+h/2),MAT("stone_light"))

    # Tres lámparas colgantes en el atrio, suspendidas bajo los arcos.
    for x,y in ((0,-28),(-95,62),(95,62)):
        zch=z0+158
        g.beam((x,y,z0+218),(x,y,zch+18),2.8,MAT("iron"),9)
        g.torus((x,y,zch),28,3.8,MAT("gold",0.4,0.58),32,8)
        for k in range(8):
            a=2*pi*k/8
            g.sphere((x+30*cos(a),y+30*sin(a),zch-17),(5.5,5.5,10),MAT("glass",0.22,0,3.8),8,5)
        g.sphere((x,y,zch-22),(10,10,14),MAT("ghost",0.2,0,3.2),10,6)

    g.flush()
    # Marcadores a altura real de cada nivel para que no queden enterrados ni fuera del castillo.
    marker("Castle_GrandHall","interior",0,-30,z0*1.72,room="Grand Hall")
    marker("Castle_ThroneRoom","interior",0,560,z0*1.72,room="Throne Hall",boss="Gecko Moria")
    marker("Castle_Library","interior",-575,20,z0*1.72,room="Library")
    marker("Castle_DiningHall","interior",575,20,z0*1.72,room="Dining Hall")
    marker("Castle_Laboratory","interior",-142,409,z0*1.72,room="Laboratory")
    marker("Castle_UpperGallery","interior",0,280,upper*1.72,room="Upper Gallery")


# -----------------------------------------------------------------------------
# EDIFICIOS GÓTICOS DEL DISTRITO URBANO
# -----------------------------------------------------------------------------
def local_to_world(cx,cy,lx,ly,yaw):
    return (cx+cos(yaw)*lx-sin(yaw)*ly, cy+sin(yaw)*lx+cos(yaw)*ly)


def add_house(g,cx,cy,z,width,depth,height,yaw,variant=0):
    wallmat=MAT("stone" if variant%3 else "stone_light")
    roofmat=MAT(("roof","roof_purple","roof_light")[variant%3])
    # Base con zócalo de piedra y dos niveles.
    g.box((width+8,depth+8,8),(cx,cy,z+4),MAT("stone_dark"),yaw)
    g.box((width,depth,height),(cx,cy,z+8+height/2),wallmat,yaw)
    # Cinturón entre plantas y cornisa
    g.box((width+5,depth+5,5),(cx,cy,z+height*0.54),MAT("stone_light"),yaw)
    # Techo alto con faldones y pequeña cumbrera.
    g.gable((cx,cy,z+height+8),width+14,depth+16,height*0.42,roofmat,yaw)
    # Fachada principal, puertas y ventanas en coordenadas locales (frente = -Y)
    for xx in (-width*0.28,width*0.28):
        wx,wy=local_to_world(cx,cy,xx,-depth/2-2,yaw)
        g.box((width*0.18,4,height*0.24),(wx,wy,z+height*0.72),MAT("glass",0.28,0,2.2),yaw)
        g.box((3,4,height*0.27),(wx,wy-0.2,z+height*0.72),MAT("gold",0.5,0.4),yaw)
        # dintel arqueado sugerido
        g.sphere((wx,wy,z+height*0.85),(width*0.095,3,4),MAT("stone_light"),8,5)
    dx,dy=local_to_world(cx,cy,0,-depth/2-2,yaw)
    g.box((width*0.2,5,height*0.43),(dx,dy,z+height*0.22),MAT("wood_dark"),yaw)
    g.box((width*0.24,6,4),(dx,dy-0.8,z+height*0.45),MAT("gold",0.5,0.5),yaw)
    # Esquinas reforzadas y pilastras
    for sx in (-1,1):
        for sy in (-1,1):
            bx,by=local_to_world(cx,cy,sx*(width/2-3),sy*(depth/2-3),yaw)
            g.box((7,7,height+12),(bx,by,z+height/2+8),MAT("stone_dark"),yaw)
    # Chimenea y aguja en parte trasera
    chx,chy=local_to_world(cx,cy,width*0.27,depth*0.18,yaw)
    g.box((10,12,32),(chx,chy,z+height+27),MAT("stone_dark"),yaw)
    g.cylinder((chx,chy,z+height+45),7,8,MAT("stone_light"),8)
    # Variante de torre pequeña en una esquina
    if variant%4==0:
        tx,ty=local_to_world(cx,cy,width*0.34,depth*0.32,yaw)
        add_tower(g,tx,ty,z+height+8,8,27,MAT("roof_purple"),"spire")


def build_city():
    g=Geo("City")
    rng=random.Random(SEED+22)
    # Tres anillos exteriores al bosque; cada edificio reserva su huella real.
    radial_rings=(1300,1405,1515)
    count=32
    accepted=[]
    global CITY_RESERVED
    CITY_RESERVED=[]
    building_n=0
    cemetery_sector=(0.45,0.88)
    landmark_keepouts=[(900,-720,180),(-1080,-600,180),(-950,1100,190),(1260,-420,180),
                       (1340,-760,155),(-1250,760,155),
                       (1290*cos(GATE_ANGLE-0.72),1290*sin(GATE_ANGLE-0.72),205)]
    mast_keepouts=[(-720,1320,220),(0,1500,285),(720,1320,220)]
    # Ángulos de las ocho avenidas principales.
    for ring_idx,radius in enumerate(radial_rings):
        for i in range(count):
            a=2*pi*i/count + ring_idx*pi/count + 0.035*ring_idx
            norm=a%(2*pi)
            if cemetery_sector[0] < norm < cemetery_sector[1]:
                continue
            # Deja una franja libre alrededor de cada avenida.
            rel=min(abs(angle_delta(a,GATE_ANGLE+k*pi/4)) for k in range(8))
            if rel<0.085:
                continue
            if abs(angle_delta(a,GATE_ANGLE-0.72))<0.16 and ring_idx==0:
                continue
            jitter=rng.uniform(-15,15)
            rr=radius+jitter
            x,y=rr*cos(a),rr*sin(a)
            # Reserva zonas de amarre para los tres mástiles y el cementerio.
            if any(math.hypot(x-mx,y-my)<clearance for mx,my,clearance in mast_keepouts):
                continue
            if math.hypot(x-920,y-740)<310 or math.hypot(x-(-712),y-(-811))<175:
                continue
            if any(math.hypot(x-lx,y-ly)<clear for lx,ly,clear in landmark_keepouts):
                continue
            z=ground_z(x,y)
            w=rng.uniform(48,72)*(1.08 if ring_idx==2 else 1.0)
            d=rng.uniform(42,64)
            h=rng.uniform(58,100)
            yaw=a+pi/2+rng.uniform(-0.15,0.15)
            footprint=math.hypot(w/2,d/2)+18
            if math.hypot(x,y)+footprint > ISLAND_RADIUS-24:
                continue
            # Elimina intersecciones entre edificios, no sólo visualmente: se rechaza la huella solapada.
            if any(math.hypot(x-px,y-py) < footprint+pr+22 for px,py,pr in accepted):
                continue
            if any(math.hypot(x-ex,y-ey) < footprint+er for ex,ey,er in EXTRA_RESERVED):
                continue
            accepted.append((x,y,footprint))
            CITY_RESERVED.append((x,y,footprint))
            add_house(g,x,y,z,w,d,h,yaw,building_n%7)
            building_n+=1
    # Hitos urbanos aislados, reservados fuera de las huellas domésticas.
    landmarks=[(900,-720,124,108,124,0.5),(-1080,-600,122,104,135,-0.6),(-950,1100,126,110,128,1.0),(1260,-420,130,112,128,-0.4)]
    for i,(x,y,w,d,h,yaw) in enumerate(landmarks):
        if math.hypot(x,y)+math.hypot(w/2,d/2)>ISLAND_RADIUS-28:
            continue
        add_house(g,x,y,ground_z(x,y),w,d,h,yaw,(i+2)%7)
        CITY_RESERVED.append((x,y,math.hypot(w/2,d/2)+30))
        for side in (-1,1):
            g.cylinder((x+side*w*0.42,y,ground_z(x,y)+h*1.78+44),9,68,MAT("stone_light"),12,radius_top=0)
    # Mercado circular al suroeste: separado del bosque y con acceso a la avenida.
    mx,my=point_on_ring(1290,GATE_ANGLE-0.72,0)[:2]
    mz=ground_z(mx,my)
    g.cylinder((mx,my,mz+3),105,7,MAT("stone_dark"),40)
    g.torus((mx,my,mz+8),92,3,MAT("gold",0.5,0.35),56,7)
    for i in range(8):
        a=2*pi*i/8
        x=mx+76*cos(a); y=my+76*sin(a)
        g.box((34,24,22),(x,y,mz+13),MAT("wood"),yaw=a)
        g.box((38,28,5),(x,y,mz+27),MAT("red" if i%2 else "roof_purple"),yaw=a)
    marker("OldTown_Market","market",mx,my,mz+5)
    # Faroles en los paseos anulares, nunca en mitad de una parcela edificada.
    for ring in (1085,1245,1415):
        for i in range(48):
            a=2*pi*i/48
            if gate_angle_distance(a)<0.12 or cemetery_sector[0]<a<cemetery_sector[1]:
                continue
            x,y=point_on_ring(ring,a,0)[:2]
            if any(math.hypot(x-ex,y-ey) < er for ex,ey,er in EXTRA_RESERVED):
                continue
            z=ground_z(x,y)
            g.cylinder((x,y,z+18),2.2,36,MAT("iron"),8)
            g.box((9,9,10),(x,y,z+38),MAT("iron"))
            g.sphere((x,y,z+47),(5,5,7),MAT("glass",0.3,0,3.5),8,5)
    marker("OldTown_Center","district",0,0,ground_z(0,0),district="Castle Hill")
    global CITY_BUILDING_COUNT
    CITY_BUILDING_COUNT=building_n+len(landmarks)
    g.flush()

# -----------------------------------------------------------------------------
# BOSQUE CENTRAL, ÁRBOLES MUERTOS Y LINTERNA
# -----------------------------------------------------------------------------
def add_dead_tree(g,x,y,z,scale=1.0,rng=None,leafy=False):
    rng=rng or random
    height=rng.uniform(40,76)*scale
    trunk=MAT("deadwood")
    top=(x+rng.uniform(-5,5)*scale,y+rng.uniform(-5,5)*scale,z+height)
    g.beam((x,y,z),(x+rng.uniform(-4,4)*scale,y+rng.uniform(-4,4)*scale,z+height*0.55),3.7*scale,trunk,7,2.0*scale)
    g.beam((x,y,z+height*0.52),top,2.0*scale,trunk,7,0.7*scale)
    # Raíces abiertas
    for i in range(4):
        a=2*pi*i/4+rng.uniform(-0.3,0.3)
        p1=(x+cos(a)*rng.uniform(8,15)*scale,y+sin(a)*rng.uniform(8,15)*scale,z+1)
        g.beam((x,y,z+5*scale),p1,2.4*scale,MAT("wood_dark"),6,0.8*scale)
    # Ramas largas y bifurcadas
    branch_count=rng.randint(4,7)
    for i in range(branch_count):
        t=rng.uniform(0.42,0.92)
        bx=lerp(x,top[0],t); by=lerp(y,top[1],t); bz=z+height*t
        a=rng.uniform(0,2*pi)
        length=rng.uniform(13,31)*scale
        end=(bx+cos(a)*length,by+sin(a)*length,bz+rng.uniform(8,27)*scale)
        g.beam((bx,by,bz),end,1.9*scale,trunk,6,0.65*scale)
        twig=(end[0]+cos(a+0.8)*length*0.38,end[1]+sin(a+0.8)*length*0.38,end[2]+length*0.42)
        g.beam(end,twig,1.0*scale,trunk,5,0.3*scale)
    if leafy:
        g.sphere((x,y,z+height*0.8),(height*0.25,height*0.22,height*0.22),MAT("grass_dark"),10,6)


def build_forest():
    g=Geo("Forest")
    rng=random.Random(SEED+33)
    placed=[]
    global FOREST_RESERVED
    FOREST_RESERVED=[]
    target=int(90*DENSITY)
    tries=0
    # Anillo boscoso propio: no invade ni la plataforma del castillo ni los barrios.
    while len(placed)<target and tries<target*80:
        tries+=1
        a=rng.uniform(0,2*pi)
        r=rng.uniform(1070,1160)
        x,y=r*cos(a),r*sin(a)
        road_delta=min(abs(angle_delta(a,GATE_ANGLE+i*pi/4)) for i in range(8))
        if road_delta<0.095:
            continue
        if abs(r-985)<28 or abs(r-1190)<28:
            continue
        # Reservas para mercado, cementerio y mástiles.
        if math.hypot(x-920,y-740)<320 or math.hypot(x-(-712),y-(-811))<175:
            continue
        if any(math.hypot(x-mx,y-my)<clear for mx,my,clear in ((-720,1320,245),(0,1500,310),(720,1320,245))):
            continue
        sc=rng.uniform(0.90,1.35)
        footprint=34.0*sc
        if any(math.hypot(x-ex,y-ey) < footprint+er for ex,ey,er in EXTRA_RESERVED):
            continue
        if any(math.hypot(x-px,y-py)<footprint+pr+12 for px,py,pr in placed):
            continue
        placed.append((x,y,footprint))
        FOREST_RESERVED.append((x,y,footprint))
        z=ground_z(x,y)
        add_dead_tree(g,x,y,z,sc,rng,leafy=(len(placed)%8==0))
        if len(placed)%5==0:
            add_trunk_face(g,x,y,z,sc,rng)
        if len(placed)%4==0:
            gx=x+rng.uniform(-10,10); gy=y+rng.uniform(-10,10)
            g.sphere((gx,gy,z+10),(4,4,5),MAT("ghost",0.2,0,2.8),7,4)
    # Rocas y faroles se colocan sólo en el margen exterior del bosque, nunca encima de los troncos.
    for i in range(70):
        a=2*pi*i/70
        r=1005+rng.uniform(-9,9)
        x,y=r*cos(a),r*sin(a); z=ground_z(x,y)
        if i%2==0:
            g.sphere((x,y,z+4),(rng.uniform(6,12),rng.uniform(5,10),rng.uniform(3,8)),MAT("cliff"),8,5)
        if i%5==0:
            g.cylinder((x,y,z+13),1.8,26,MAT("iron"),7)
            g.sphere((x,y,z+28),(4,4,5),MAT("glass",0.3,0,3.2),7,5)
    marker("Haunted_Forest","forest",0,1040,ground_z(0,1040))
    global FOREST_TREE_COUNT
    FOREST_TREE_COUNT=len(placed)
    g.flush()

# -----------------------------------------------------------------------------
# CEMENTERIO, CAPILLA Y MAUSOLEO
# -----------------------------------------------------------------------------
def build_cemetery():
    g=Geo("Cemetery")
    cx,cy=920,740
    z=ground_z(cx,cy)
    # Recinto fortificado de escala de barrio, con patios y senderos claros.
    g.box((330,16,30),(cx,cy-160,z+15),MAT("stone_dark"))
    g.box((330,16,30),(cx,cy+160,z+15),MAT("stone_dark"))
    g.box((16,336,30),(cx-165,cy,z+15),MAT("stone_dark"))
    g.box((16,336,30),(cx+165,cy,z+15),MAT("stone_dark"))
    for side in (-1,1):
        for i in range(17):
            yy=cy-150+i*18.5
            g.cylinder((cx+side*163,yy,z+34),2.5,34,MAT("iron"),7)
    # Sendero central de acceso; lápidas colocadas en filas con pasillos de 18 studs.
    g.box((50,282,5),(cx,cy,z+4),MAT("stone"))
    rng=random.Random(SEED+44)
    for row in range(7):
        for col in range(8):
            x=cx-138+col*39+rng.uniform(-3,3)
            y=cy-135+row*39+rng.uniform(-3,3)
            if abs(x-cx)<42:
                continue
            zz=ground_z(x,y)
            h=rng.uniform(20,36)
            g.box((18,9,h),(x,y,zz+h/2),MAT("tomb"),yaw=rng.uniform(-0.12,0.12))
            g.beam((x,y-6,zz+h*0.32),(x,y-6,zz+h*0.94),2.1,MAT("bone"),6)
            g.beam((x-6,y-6,zz+h*0.68),(x+6,y-6,zz+h*0.68),1.9,MAT("bone"),6)
            g.sphere((x,y-8,zz+h+1),(3,2,3),MAT("ghost",0.3,0,1.8),6,4)
    # Capilla de la Parca al fondo norte del recinto.
    chapel_x,chapel_y=cx,cy+250
    cz=ground_z(chapel_x,chapel_y)
    g.box((122,94,78),(chapel_x,chapel_y,cz+39),MAT("stone"))
    g.gable((chapel_x,chapel_y,cz+78),138,104,55,MAT("roof"))
    g.box((26,5,44),(chapel_x,chapel_y-50,cz+34),MAT("glass",0.25,0,3))
    add_tower(g,chapel_x-55,chapel_y+28,cz+78,15,58,MAT("roof_purple"),"spire")
    add_tower(g,chapel_x+55,chapel_y+28,cz+78,15,58,MAT("roof_purple"),"spire")
    # Mausoleo real con atrio exterior.
    mx,my=1030,740; mz=ground_z(mx,my)
    g.box((104,84,58),(mx,my,mz+29),MAT("stone_dark"))
    g.gable((mx,my,mz+58),124,98,48,MAT("roof_purple"))
    add_tower(g,mx,my,mz+106,20,56,MAT("roof"),"onion")
    g.box((30,5,40),(mx,my-44,mz+22),MAT("wood_dark"))
    g.torus((cx,cy,z+1),190,2.8,MAT("stone_light"),112,6)
    marker("Cemetery_Main","cemetery",cx,cy,z)
    marker("Graveyard_Chapel","chapel",chapel_x,chapel_y,cz)
    marker("Mausoleum_East","mausoleum",mx,my,mz)
    g.flush()

# -----------------------------------------------------------------------------
# MUELLES INTERIORES Y BARCOS PEQUEÑOS
# -----------------------------------------------------------------------------
def build_harbor():
    g=Geo("Harbor")
    # Muelles secos de carga en el borde interior; preparados para barcos futuros sin agua.
    for idx,a in enumerate((GATE_ANGLE+0.70,GATE_ANGLE-0.70,GATE_ANGLE+pi+0.70,GATE_ANGLE+pi-0.70)):
        rmid=1540
        x,y=point_on_ring(rmid,a,0)[:2]
        yaw=a+pi/2
        z=ground_z(x,y)+2
        g.box((92,230,16),(x,y,z),MAT("wood_dark"),yaw)
        for j in range(16):
            rr=-108+j*14.4
            px=x+rr*(-sin(a)); py=y+rr*cos(a)
            g.box((90,3,3),(px,py,z+10),MAT("wood_light"),yaw)
        for side in (-1,1):
            for j in range(6):
                rr=-96+j*38
                px=x+rr*(-sin(a))+side*39*cos(a)
                py=y+rr*cos(a)+side*39*sin(a)
                g.cylinder((px,py,z-2),6,28,MAT("wood_dark"),8)
                g.torus((px,py,z+13),6,1.5,MAT("iron",0.5,0.5),12,4)
        # Grúa de astillero y pescante alto.
        g.beam((x,y,z+12),(x+42*cos(a),y+42*sin(a),z+108),5,MAT("wood_dark"),8)
        g.beam((x,y,z+12),(x-42*cos(a),y-42*sin(a),z+108),4,MAT("wood"),8)
        g.beam((x+42*cos(a),y+42*sin(a),z+108),(x-42*cos(a),y-42*sin(a),z+108),3,MAT("wood_light"),8)
        g.torus((x,y,z+110),10,2.2,MAT("iron"),16,5)
        marker("Inner_Dock_%02d"%idx,"dock",x,y,z+10)
    g.flush()

# -----------------------------------------------------------------------------
# MÁSTILES Y VELAS PIRATAS SOBRE LA CIUDADELA
# -----------------------------------------------------------------------------
def cloth_panel(g,cx,cy,zbase,width,height,material,bulge=10.0):
    cols=12; rows=10; verts=[]; faces=[]
    for j in range(rows+1):
        v=j/rows
        for i in range(cols+1):
            u=i/cols
            xx=(u-0.5)*width
            zz=zbase+v*height
            yy=cy-bulge*sin(pi*u)*sin(pi*v)
            verts.append((cx+xx,yy,zz))
    for j in range(rows):
        for i in range(cols):
            a=j*(cols+1)+i
            faces.append((a,a+1,a+cols+2,a+cols+1))
    g.surface(verts,faces,material,double_sided=True)


def build_masts():
    g=Geo("Masts")
    mast_specs=[(-720,1320,860,320,230,"side_left"),(0,1500,1040,460,300,"main"),(720,1320,860,320,230,"side_right")]
    rng=random.Random(SEED+55)
    for idx,(x,y,height,yard_width,sail_height,label) in enumerate(mast_specs):
        z=ground_z(x,y)+12
        g.cylinder((x,y,z+height/2),18 if label=="main" else 13,height,MAT("wood_dark"),16,radius_top=8 if label=="main" else 5)
        # Anillos metálicos y plataforma de vigía
        for frac in (0.18,0.48,0.76,0.94):
            rr=18 if label=="main" else 13
            g.torus((x,y,z+height*frac),rr+1.5,2.1,MAT("iron",0.55,0.65),16,5)
        g.cylinder((x,y,z+height*0.68),34,8,MAT("wood"),12)
        # Yards
        yard_z=z+height*0.75
        g.beam((x-yard_width/2,y,yard_z),(x+yard_width/2,y,yard_z),5,MAT("wood"),10)
        g.beam((x-yard_width*0.38,y,z+height*0.50),(x+yard_width*0.38,y,z+height*0.50),3.5,MAT("wood"),8)
        # Velas superiores, con panza de tela
        panel_mat=MAT("sail_dark" if label=="main" else "sail_cream",0.92)
        cloth_panel(g,x,y-5,yard_z-sail_height*0.95,yard_width,sail_height,panel_mat,18 if label=="main" else 11)
        # Refuerzos verticales y horizontales de la vela
        for side in (-1,1):
            g.beam((x+side*yard_width/2,y,z+height*0.28),(x+side*yard_width/2,y,z+height*0.98),2.0,MAT("wood_dark"),6)
        g.beam((x-yard_width/2,y-2,yard_z-sail_height*0.95),(x+yard_width/2,y-2,yard_z-sail_height*0.95),2.2,MAT("wood_dark"),6)
        # Velas inferiores auxiliares
        cloth_panel(g,x,y-4,z+height*0.38,yard_width*0.66,sail_height*0.58,MAT("sail_cream"),10)
        # obenques tensados al suelo
        for side in (-1,1):
            g.beam((x,y,z+height*0.93),(x+side*yard_width*0.95,y-42,z+10),1.7,MAT("iron",0.6,0.65),6)
            g.beam((x,y,z+height*0.68),(x+side*yard_width*0.78,y+44,z+8),1.2,MAT("wood_light"),6)
        g.sphere((x,y,z+height+10),(9,9,12),MAT("gold",0.45,0.5),8,5)
        # Banderín
        pennant=[(x,y-3,z+height-5),(x+56,y-3,z+height-29),(x,y-3,z+height-57)]
        g.surface(pennant,[(0,1,2)],MAT("red"),double_sided=True)
        marker("Mast_%s"%label,"mast",x,y,z+height)
    # Emblema óseo en la vela central: cráneo y alas, situado sobre la tela real.
    main_base=ground_z(0,1500)+12
    main_sail_bottom=main_base+1040*0.75-300*0.95
    cx,cy=0,1500-5-18-10
    emblem_z=main_sail_bottom+245*0.56
    g.sphere((cx,cy,emblem_z),(29,5,25),MAT("bone"),12,8)
    g.box((34,6,10),(cx,cy-4,emblem_z-22),MAT("bone"))
    for side in (-1,1):
        g.beam((cx+side*20,cy-5,emblem_z+2),(cx+side*82,cy-5,emblem_z+28),7,MAT("bone"),8)
        g.beam((cx+side*82,cy-5,emblem_z+28),(cx+side*103,cy-5,emblem_z-4),4,MAT("bone"),7)
        g.sphere((cx+side*10,cy-8,emblem_z+5),(4,3,5),MAT("stone_dark"),7,5)
    # Rótulos laterales colocados delante de sus velas (orientados hacia la entrada).
    side_base=ground_z(720,1320)+12
    side_text_z=side_base+860*0.75-230*0.95+230*0.56
    add_text("SailLeft","THRILLER",(-720,1293,side_text_z),22,MAT("stone_dark"),rotation=(pi/2,0,0))
    add_text("SailRight","BARK",(720,1293,side_text_z),27,MAT("stone_dark"),rotation=(pi/2,0,0))
    g.flush()


# -----------------------------------------------------------------------------
# CADENAS GIGANTES DEL CENTRO A LA MURALLA
# -----------------------------------------------------------------------------
def _vadd(a,b): return (a[0]+b[0],a[1]+b[1],a[2]+b[2])
def _vsub(a,b): return (a[0]-b[0],a[1]-b[1],a[2]-b[2])
def _vmul(a,k): return (a[0]*k,a[1]*k,a[2]*k)
def _vdot(a,b): return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
def _vcross(a,b): return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def _vnorm(a):
    d=sqrt(_vdot(a,a)) or 1.0
    return (a[0]/d,a[1]/d,a[2]/d)


def chain_link(g,center,tangent,side,half_length,half_width,tube_radius,material,loop_segments=20,tube_segments=8):
    """Eslabón ovalado tubular 3D. Cada eslabón alterna el plano para entrelazarse."""
    t=_vnorm(tangent)
    # Elimina cualquier componente de side paralela al eje de la cadena.
    side=_vsub(side,_vmul(t,_vdot(side,t)))
    side=_vnorm(side)
    normal=_vnorm(_vcross(t,side))
    verts=[]; faces=[]
    for i in range(loop_segments):
        theta=2*pi*i/loop_segments
        ct,st=cos(theta),sin(theta)
        p=_vadd(center,_vadd(_vmul(t,half_length*ct),_vmul(side,half_width*st)))
        deriv=_vadd(_vmul(t,-half_length*st),_vmul(side,half_width*ct))
        along=_vnorm(deriv)
        radial=_vnorm(_vcross(along,normal))
        for j in range(tube_segments):
            phi=2*pi*j/tube_segments
            offset=_vadd(_vmul(radial,tube_radius*cos(phi)),_vmul(normal,tube_radius*sin(phi)))
            verts.append(_vadd(p,offset))
    for i in range(loop_segments):
        ni=(i+1)%loop_segments
        for j in range(tube_segments):
            nj=(j+1)%tube_segments
            faces.append((i*tube_segments+j,ni*tube_segments+j,ni*tube_segments+nj,i*tube_segments+nj))
    g.mesh(verts,faces,material,True)


def build_chains():
    g=Geo("Chains")
    chain_count=16
    inner_r=ISLAND_RADIUS-9.0
    outer_r=WALL_RADIUS-WALL_THICKNESS/2+6.0
    iron=MAT("iron",0.42,0.88)
    gold=MAT("gold",0.38,0.72)
    stone=MAT("stone_dark",0.78)
    for i in range(chain_count):
        # Las cadenas se sitúan entre puertas y puentes, como grandes tensores del navío-isla.
        a=2*pi*i/chain_count+GATE_ANGLE+pi/chain_count
        def path(t):
            r=lerp(inner_r,outer_r,t)
            z=lerp(164.0,151.0,t)-42.0*sin(pi*t)
            return (r*cos(a),r*sin(a),z)
        approx_len=outer_r-inner_r+12
        pitch=34.0 if i%4 else 39.0
        links=max(7,int(approx_len/pitch)+1)
        tangential=(-sin(a),cos(a),0.0)
        # Dos mordazas monumentales por cadena, atornilladas a isla y muralla.
        for end_idx,t in enumerate((0.0,1.0)):
            px,py,pz=path(t)
            radial=(cos(a),sin(a),0.0)
            yaw=a+pi/2
            base_z=pz-22
            g.box((86,72,44),(px,py,base_z),stone,yaw=yaw)
            g.cylinder((px,py,pz-2),34,22,iron,24)
            g.torus((px,py,pz+10),27,7.8,gold,32,9,normal=radial)
            g.torus((px,py,pz+10),17,5.4,iron,28,8,normal=radial)
            for k in (-1,1):
                ox=k*25*(-sin(a)); oy=k*25*cos(a)
                g.cylinder((px+ox,py+oy,base_z+25),5,16,gold,10)
                g.sphere((px+ox,py+oy,base_z+35),(5,5,5),iron,8,5)
        # El eslabón es grande (hasta ~70 studs de largo) y macizo, no una línea fina.
        major=34.0 if i%4 else 38.0
        minor=17.0 if i%4 else 20.0
        radius=7.2 if i%4 else 9.0
        for j in range(links):
            t=(j+0.5)/links
            center=path(t)
            ta=max(0.0,t-0.002); tb=min(1.0,t+0.002)
            tangent=_vnorm(_vsub(path(tb),path(ta)))
            # Gira 82 grados el plano de los eslabones alternos: encaje de cadena real.
            twist=0.0 if j%2==0 else math.radians(82.0)
            base_side=tangential
            normal0=_vnorm(_vcross(tangent,base_side))
            side=_vadd(_vmul(base_side,cos(twist)),_vmul(normal0,sin(twist)))
            if j%2:
                center=_vadd(center,_vmul(normal0,2.2))
            material=gold if (j%5==0 and i%4==0) else iron
            chain_link(g,center,tangent,side,major,minor,radius,material,22,9)
        # Placa de identificación y pequeño pináculo de anclaje en cada tramo.
        mid=path(0.5)
        g.sphere((mid[0],mid[1],mid[2]+14),(10,10,7),gold,8,5)
    # Cuatro cadenas secundarias descendentes refuerzan la lectura de fortaleza suspendida.
    for i in range(4):
        a=GATE_ANGLE+i*pi/2+pi/4
        p0=point_on_ring(880,a,102)
        p1=point_on_ring(1008,a,48)
        g.beam(p0,p1,11,iron,12,8)
        for j in range(1,9):
            t=j/9
            c=(lerp(p0[0],p1[0],t),lerp(p0[1],p1[1],t),lerp(p0[2],p1[2],t))
            g.torus(c,15,4.2,iron,16,6,normal=(cos(a),sin(a),-0.25))
    marker("Colossal_Chain_Ring","landmark",0,0,100,chains=chain_count,description="Anillo de cadenas monumentales")
    g.flush()


# -----------------------------------------------------------------------------
# PROPS, ESTATUAS, CALABAZAS, PUNTOS DE LUZ Y DETALLE DE CALLE
# -----------------------------------------------------------------------------
def build_props():
    g=Geo("Props")
    rng=random.Random(SEED+66)
    # El anillo de transición queda despejado: no se colocan estatuas encima de la plataforma
    # ni dentro del área de raíces del bosque.
    # Calabazas y piedras pequeñas distribuidas fuera de los caminos.
    reservations=[]
    reservations.extend(globals().get("CITY_RESERVED",[]))
    reservations.extend(globals().get("FOREST_RESERVED",[]))
    reservations.extend(EXTRA_RESERVED)
    for i in range(int(70*DENSITY)):
        a=rng.uniform(0,2*pi); r=rng.uniform(1165,1550)
        x,y=r*cos(a),r*sin(a)
        # mantener libres las avenidas radiales, cementerio y huellas ya ocupadas
        if min(abs(angle_delta(a,GATE_ANGLE+k*pi/4)) for k in range(8))<0.10:
            continue
        if math.hypot(x-920,y-740)<310 or math.hypot(x-(-712),y-(-811))<175:
            continue
        if any(math.hypot(x-px,y-py)<pr+24 for px,py,pr in reservations):
            continue
        z=ground_z(x,y)
        if i%4==0:
            rad=rng.uniform(6,12)
            g.sphere((x,y,z+rad),(rad,rad*0.9,rad*0.8),MAT("pumpkin"),10,6)
            g.cylinder((x,y,z+rad*1.75),1.2,5,MAT("grass_dark"),6)
        else:
            g.sphere((x,y,z+3),(rng.uniform(4,10),rng.uniform(4,9),rng.uniform(2,5)),MAT("cliff"),8,5)
    # Cofre oculto en un claro de la periferia, fuera de huellas urbanas.
    tx,ty=1340,-760
    tz=ground_z(tx,ty)
    g.box((34,25,18),(tx,ty,tz+9),MAT("wood_dark"))
    g.box((36,27,5),(tx,ty,tz+20),MAT("gold",0.48,0.65))
    g.box((5,4,13),(tx,ty-14,tz+11),MAT("iron",0.45,0.7))
    g.sphere((tx,ty-17,tz+12),(3,2,3),MAT("gold",0.35,0.7),7,4)
    marker("Hidden_Treasure","treasure",tx,ty,tz+3,loot="rare")
    # Cámara de tesoro abovedada junto a los acantilados del noroeste.
    vx,vy=-1250,760
    vz=ground_z(vx,vy)
    g.box((68,54,34),(vx,vy,vz+17),MAT("stone_dark"))
    g.gable((vx,vy,vz+34),82,66,34,MAT("roof_purple"))
    g.box((25,5,27),(vx,vy-29,vz+14),MAT("wood_dark"))
    g.torus((vx,vy-33,vz+16),8,2.4,MAT("gold",0.4,0.6),16,5,normal=(0,1,0))
    g.sphere((vx,vy-35,vz+16),(3,2,3),MAT("gold",0.35,0.75),7,4)
    marker("Treasure_Vault","treasure_vault",vx,vy,vz+2,loot="vault")
    # Monolitos y estatuas de acceso, cuatro orientaciones.
    for i in range(4):
        a=GATE_ANGLE+i*pi/2
        x,y=point_on_ring(1540,a,0)[:2]
        z=ground_z(x,y)
        g.box((24,24,78),(x,y,z+39),MAT("stone_dark"),yaw=a)
        g.sphere((x,y,z+85),(17,17,18),MAT("bone"),10,7)
        g.sphere((x,y-12,z+87),(4,2,5),MAT("ghost",0.25,0,2),7,4)
    marker("Central_City","district",0,0,ground_z(0,0),district="Castle Hill")
    g.flush()


# -----------------------------------------------------------------------------
# PUNTOS DE APARICIÓN / JUGABILIDAD
# -----------------------------------------------------------------------------
def build_markers():
    marker("Spawn_Main_Gate","spawn",0,-MOAT_INNER-18,18,team="pirates")
    marker("Spawn_Castle","spawn",0,-275,(64+150+20)*1.45,team="boss")
    marker("Checkpoint_OldTown","checkpoint",-1030,-180,ground_z(-1030,-180)+5)
    marker("Checkpoint_Cemetery","checkpoint",920,740,ground_z(920,740)+5)
    marker("Checkpoint_Harbor","checkpoint",0,-1400,ground_z(0,-1400)+5)
    marker("Boss_Arena","boss_arena",0,0,(64+150+30)*1.45,radius=230)
    marker("Treasure_Vault","treasure_vault",-1250,760,ground_z(-1250,760)+4)



# -----------------------------------------------------------------------------
# CÁMARA, ILUMINACIÓN Y AJUSTES DE ESCENA
# -----------------------------------------------------------------------------
def build_camera_lights():
    scene=bpy.context.scene
    scene.world.color=(0.018,0.018,0.022)
    try:
        scene.render.engine="BLENDER_EEVEE_NEXT"
    except Exception:
        try: scene.render.engine="BLENDER_EEVEE"
        except Exception: pass
    # Iluminación amplia para leer el mapa, sin niebla volumétrica.
    add_light("TB14_Key_Area","AREA",(0,-2420,2850),118000,(0.72,0.78,1.0),1200,(0,0,80))
    add_light("TB14_Fill_Area","AREA",(2050,1600,2050),62000,(0.62,0.58,1.0),1000,(0,0,100))
    add_light("TB14_Sun","SUN",(-1150,-1600,2500),2.1,(0.75,0.78,1.0),1,(0,0,0))
    # Luces de acento en reloj y puerta
    add_light("TB14_Gate_Glow","AREA",(0,-2290,560),12500,(0.46,0.95,0.83),180,(0,-1280,270))
    add_light("TB14_Clock_Glow","AREA",(0,280,980),8500,(1.0,0.72,0.36),100,(0,60,340))
    # Cámara aérea oblicua suficientemente alejada para abarcar la isla completa.
    cam_data=bpy.data.cameras.new("TB14_Camera")
    cam=bpy.data.objects.new("TB14_Camera",cam_data)
    get_collection("Lighting").objects.link(cam)
    cam.location=(0,-5300,3500)
    cam_data.lens=48
    cam_data.clip_end=12000
    from mathutils import Vector
    direction=Vector((0,0,180))-Vector(cam.location)
    cam.rotation_euler=direction.to_track_quat("-Z","Y").to_euler()
    scene.camera=cam
    scene.render.resolution_x=1920
    scene.render.resolution_y=1440
    scene.render.resolution_percentage=100
    try:
        scene.view_settings.view_transform="Standard"
        scene.view_settings.look="Medium High Contrast"
        scene.view_settings.exposure=0.0
        scene.view_settings.gamma=1.0
    except Exception: pass
    # Viewport inicial
    try:
        for window in bpy.context.window_manager.windows:
            for area in window.screen.areas:
                if area.type=="VIEW_3D":
                    space=area.spaces.active
                    space.clip_end=12000
                    space.shading.type="MATERIAL"
                    space.region_3d.view_distance=5100
                    space.region_3d.view_location=(0,0,170)
                    space.region_3d.view_rotation=cam.rotation_euler.to_quaternion()
                    space.region_3d.view_perspective="PERSP"
    except Exception: pass


# -----------------------------------------------------------------------------
# EXPORTACIÓN FBX + MANIFEST + LUAU
# -----------------------------------------------------------------------------
def lua_value(v):
    if isinstance(v,bool): return "true" if v else "false"
    if isinstance(v,(int,float)): return str(round(v,3))
    if isinstance(v,str): return '"'+v.replace('\\','\\\\').replace('"','\\"')+'"'
    if isinstance(v,(tuple,list)): return "{"+", ".join(lua_value(x) for x in v)+"}"
    return "nil"


def export_all(stats):
    os.makedirs(OUT_DIR,exist_ok=True)
    manifest={"name":"Thriller Bark","version":VERSION,"unit":"1 Blender unit = 1 Roblox stud",
              "dimensions":{"island_diameter":ISLAND_RADIUS*2,"outer_wall_diameter":(WALL_RADIUS+WALL_THICKNESS/2)*2,
                             "dry_moat_width":MOAT_OUTER-MOAT_INNER},"stats":stats,"markers":MARKERS}
    with open(os.path.join(OUT_DIR,"ThrillerBark_V14_manifest.json"),"w",encoding="utf-8") as f:
        import json; json.dump(manifest,f,indent=2,ensure_ascii=False)
    with open(os.path.join(OUT_DIR,"ThrillerBark_V14_Data.lua"),"w",encoding="utf-8") as f:
        f.write('-- Marcadores de Thriller Bark V14. Blender [x,y,z] -> Roblox [x,z,-y]\nreturn {\n')
        for m in MARKERS:
            f.write('  { name = %s, kind = %s, position = Vector3.new(%s, %s, %s) },\n' %
                    (lua_value(m["name"]),lua_value(m["type"]),round(m["roblox"][0],2),round(m["roblox"][1],2),round(m["roblox"][2],2)))
        f.write('}\n')
    try:
        if EXPORT_SPLIT:
            export_sets=[(cname,list(coll.objects),"ThrillerBark_V14_%s.fbx"%cname)
                         for cname,coll in COLLECTIONS.items()]
        else:
            all_objects=[obj for coll in COLLECTIONS.values() for obj in coll.objects]
            export_sets=[("FullMap",all_objects,"ThrillerBark_V14_FULL.fbx")]
        for cname,objs,filename in export_sets:
            if not objs:
                continue
            bpy.ops.object.select_all(action="DESELECT")
            for obj in objs:
                obj.select_set(True)
            bpy.context.view_layer.objects.active=objs[0]
            path=os.path.join(OUT_DIR,filename)
            bpy.ops.export_scene.fbx(filepath=path,use_selection=True,object_types={"MESH","EMPTY"},
                                     axis_forward="-Z",axis_up="Y",apply_unit_scale=True,add_leaf_bones=False)
        print("[TB14] Exportación FBX completada:",OUT_DIR)
    except Exception as exc:
        print("[TB14] No se pudo exportar FBX:",exc)


# -----------------------------------------------------------------------------
# LIMPIEZA Y EJECUCIÓN
# -----------------------------------------------------------------------------
# =============================================================================
# V14 - MÓDULOS NUEVOS: casco de barco fantasma, niebla, cielo, murciélagos,
# espíritus, esqueleto gigante, tumba de Ryuma, jardín de Perona, banderas,
# telarañas, casas góticas mejoradas y reparto libre de huecos.
# =============================================================================
EXTRA_RESERVED = []


def _fixed_keepouts():
    ko = [(920, 740, 330), (-712, -811, 175), (1340, -760, 160), (-1250, 760, 160),
          (900, -720, 190), (-1080, -600, 190), (-950, 1100, 200), (1260, -420, 190)]
    for a in (GATE_ANGLE + 0.70, GATE_ANGLE - 0.70, GATE_ANGLE + pi + 0.70, GATE_ANGLE + pi - 0.70):
        x, y = point_on_ring(1540, a, 0)[:2]
        ko.append((x, y, 140))
    for mx, my, c in ((-720, 1320, 245), (0, 1500, 310), (720, 1320, 245)):
        ko.append((mx, my, c))
    px, py = point_on_ring(1050, GATE_ANGLE - 0.72, 0)[:2]
    ko.append((px, py, 240))
    qx, qy = point_on_ring(960, GATE_ANGLE + 0.10, 0)[:2]
    ko.append((qx, qy, 140))
    mx, my = point_on_ring(1290, GATE_ANGLE - 0.72, 0)[:2]
    ko.append((mx, my, 150))
    return ko


def find_free(cx, cy, clear):
    """Busca en espiral un hueco libre de casas, árboles, avenidas y otros hitos."""
    blocked = list(globals().get("CITY_RESERVED", [])) + list(globals().get("FOREST_RESERVED", [])) + EXTRA_RESERVED
    fixed = _fixed_keepouts()

    def ok(x, y):
        r = math.hypot(x, y)
        if r < 1040 + clear or r > ISLAND_RADIUS - 60 - clear:
            return False
        a = math.atan2(y, x)
        for k in range(8):
            if abs(angle_delta(a, GATE_ANGLE + k * pi / 4)) * r < 30 + clear:
                return False
        for ox, oy, oc in fixed:
            if math.hypot(x - ox, y - oy) < oc + clear:
                return False
        for ox, oy, oc in blocked:
            if math.hypot(x - ox, y - oy) < oc + clear:
                return False
        return True

    for step in range(0, 70):
        rad = step * 30.0
        n = max(1, int(2 * pi * rad / 50))
        for k in range(n):
            ang = 2 * pi * k / n
            x = cx + rad * cos(ang)
            y = cy + rad * sin(ang)
            if ok(x, y):
                return (x, y)
    return None


# -----------------------------------------------------------------------------
# CASAS GÓTICAS MEJORADAS
# -----------------------------------------------------------------------------
def add_house_v14(g, cx, cy, z, width, depth, height, yaw, variant=0):
    wall = MAT(("stone", "stone_light", "stone_blue")[variant % 3])
    roof = MAT(("roof", "roof_purple", "roof_light")[variant % 3])
    dark = MAT("stone_dark")
    timber = MAT("wood_dark", 0.9)
    glow = MAT("glass", 0.28, 0, 3.0)
    gold = MAT("gold", 0.5, 0.45)

    def lw(lx, ly):
        return local_to_world(cx, cy, lx, ly, yaw)

    fh = height * 0.5
    ow = width + 10
    od = depth + 8
    top1 = z + 10 + fh
    g.box((width + 10, depth + 10, 10), (cx, cy, z + 5), dark, yaw)
    g.box((width, depth, fh), (cx, cy, z + 10 + fh / 2), wall, yaw)
    g.box((ow, od, fh), (cx, cy, top1 + fh / 2), wall, yaw)
    g.box((ow + 4, od + 4, 4), (cx, cy, top1 + 1), timber, yaw)
    g.box((ow + 3, od + 3, 4), (cx, cy, top1 + fh), timber, yaw)
    # Entramado vertical en frente y fondo
    for k in range(6):
        xx = -ow / 2 + ow * k / 5
        for fy in (-od / 2 - 1.2, od / 2 + 1.2):
            px, py = lw(xx, fy)
            g.box((3, 3, fh), (px, py, top1 + fh / 2), timber, yaw)
    # Tejado alto con hastial cruzado hacia la fachada
    g.gable((cx, cy, top1 + fh), ow + 12, od + 12, height * 0.78, roof, yaw)
    fx, fy2 = lw(0, -od * 0.02)
    g.gable((fx, fy2, top1 + fh - 2), od * 1.2, ow * 0.46, height * 0.5, roof, yaw + pi / 2)
    # Ventanas iluminadas
    zl = z + 10 + fh * 0.55
    zu = top1 + fh * 0.55
    for xx in (-width * 0.3, width * 0.3):
        wx, wy = lw(xx, -depth / 2 - 1.5)
        g.box((width * 0.16, 3, fh * 0.42), (wx, wy, zl), glow, yaw)
        g.box((width * 0.2, 3.6, 3), (wx, wy - 0.3, zl - fh * 0.25), dark, yaw)
    for xx in (-ow * 0.3, 0.0, ow * 0.3):
        wx, wy = lw(xx, -od / 2 - 2.5)
        g.box((ow * 0.13, 3, fh * 0.42), (wx, wy, zu), glow, yaw)
        g.box((2, 3.4, fh * 0.46), (wx, wy - 0.2, zu), gold, yaw)
    # Puerta con arco, escalones y farol
    dx, dy = lw(0, -depth / 2 - 2)
    g.box((width * 0.2, 5, fh * 0.82), (dx, dy, z + 10 + fh * 0.41), timber, yaw)
    g.sphere((dx, dy, z + 10 + fh * 0.82), (width * 0.1, 3, width * 0.07), dark, 8, 5)
    sx0, sy0 = lw(0, -depth / 2 - 9)
    g.box((width * 0.3, 10, 4), (sx0, sy0, z + 12), dark, yaw)
    lx, ly = lw(width * 0.2, -depth / 2 - 4)
    g.sphere((lx, ly, z + 10 + fh * 0.62), (3.5, 3.5, 5), glow, 6, 4)
    # Cartel colgante
    if variant % 2 == 0:
        b0x, b0y = lw(-ow / 2, -od / 2 + 2)
        b1x, b1y = lw(-ow / 2 - 14, -od / 2 + 2)
        g.beam((b0x, b0y, zu + 10), (b1x, b1y, zu + 10), 1.2, MAT("iron"), 5)
        g.box((1.5, 12, 9), (b1x, b1y, zu + 4), timber, yaw)
    # Chimenea
    chx, chy = lw(ow * 0.3, od * 0.1)
    g.box((10, 10, height * 0.9), (chx, chy, top1 + fh + height * 0.5), dark, yaw)
    g.cylinder((chx, chy, top1 + fh + height * 0.97), 6.5, 5, MAT("stone_light"), 8)
    # Cráneo en el hastial
    kx, ky = lw(0, -od * 0.6)
    g.sphere((kx, ky, top1 + fh + height * 0.30), (5, 2.5, 5), MAT("bone"), 8, 5)
    if variant % 3 == 0:
        tx, ty = lw(ow * 0.5, -od * 0.45)
        add_tower(g, tx, ty, z + 10, 9, height * 1.15, roof, "spire")
    if variant % 2 == 1:
        px, py = lw(width * 0.4, -depth / 2 - 10)
        g.sphere((px, py, z + 14), (6, 6, 5), MAT("pumpkin"), 8, 5)


def add_trunk_face(g, x, y, z, sc, rng):
    r = math.hypot(x, y) or 1.0
    dx, dy = -x / r, -y / r
    px, py = -dy, dx
    zz = z + 24 * sc
    eye = MAT("ghost", 0.25, 0, 3.4)
    for side in (-1, 1):
        g.sphere((x + dx * 3.6 * sc + px * side * 1.9 * sc, y + dy * 3.6 * sc + py * side * 1.9 * sc, zz + 2 * sc),
                 (1.5 * sc, 1.5 * sc, 1.9 * sc), eye, 6, 4)
    g.sphere((x + dx * 3.7 * sc, y + dy * 3.7 * sc, zz - 3 * sc), (2.0 * sc, 2.0 * sc, 3.0 * sc),
             MAT("hollow_dark"), 6, 4)


# -----------------------------------------------------------------------------
# CASCO DE BARCO FANTASMA, CAÑONES Y ANCLAS
# -----------------------------------------------------------------------------
def hull_radius(z, a):
    R = ISLAND_RADIUS
    if z > -28.0:
        r = (R - 10) + 22.0 * ((-3.0 - z) / 25.0)
    else:
        r = (R + 12) - 7.0 * ((-28.0 - z) / 60.0)
    return r + 4 * sin(7 * a) + 2 * sin(17 * a)


def giant_anchor(g, x, y, zc, a, s, mat, mat2):
    t = (-sin(a), cos(a))
    rad = (cos(a), sin(a), 0.0)

    def P(u, v):
        return (x + t[0] * u * s, y + t[1] * u * s, zc + v * s)

    g.beam(P(0, 62), P(0, -62), 4.4 * s, mat, 10)
    g.torus(P(0, 71), 9.0 * s, 2.6 * s, mat2, 28, 8, normal=rad)
    g.beam(P(-32, 42), P(32, 42), 3.4 * s, mat, 8)
    for sd in (-1, 1):
        g.sphere(P(sd * 34, 42), (4.6 * s, 4.6 * s, 4.6 * s), mat2, 8, 5)
    pts = []
    for k in range(11):
        ang = pi + 0.22 + (pi - 0.44) * k / 10
        pts.append(P(40 * cos(ang), -24 + 40 * sin(ang)))
    for p0, p1 in zip(pts, pts[1:]):
        g.beam(p0, p1, 3.8 * s, mat, 8)
    for p in (pts[0], pts[-1]):
        g.sphere(p, (7 * s, 6 * s, 7 * s), mat2, 8, 5)
    g.sphere(P(0, -64), (6 * s, 6 * s, 6 * s), mat2, 8, 5)


def build_hull():
    g = Geo("Hull")
    wood = MAT("wood_dark", 0.9)
    wood2 = MAT("wood", 0.86)
    trim = MAT("gold", 0.45, 0.6)
    port = MAT("glass", 0.3, 0, 3.4)
    iron = MAT("iron", 0.5, 0.75)
    barn = MAT("bone_dark", 0.95)
    rng = random.Random(SEED + 1400)
    # Cuadernas del casco
    for i in range(96):
        a = 2 * pi * i / 96
        pts = []
        for z in (-4.0, -16.0, -28.0):
            r = hull_radius(z, a) + 3.0
            pts.append((r * cos(a), r * sin(a), z))
        for p0, p1 in zip(pts, pts[1:]):
            g.beam(p0, p1, 3.4, wood2, 5)
    # Fajas de tablazón y moldura dorada
    seg = 180
    for z, mat, rad in ((-5.0, trim, 1.8), (-11.0, wood, 2.6), (-18.0, wood, 2.6), (-25.0, trim, 1.4)):
        for k in range(seg):
            a0 = 2 * pi * k / seg
            a1 = 2 * pi * (k + 1) / seg
            r0 = hull_radius(z, a0) + 4.5
            r1 = hull_radius(z, a1) + 4.5
            g.beam((r0 * cos(a0), r0 * sin(a0), z), (r1 * cos(a1), r1 * sin(a1), z), rad, mat, 5)
    # Portillas encendidas
    for i in range(96):
        a = 2 * pi * (i + 0.5) / 96
        r = hull_radius(-15.0, a) + 4.8
        g.box((10, 3, 7), (r * cos(a), r * sin(a), -15.0), port, a + pi / 2)
    # Percebes y concreciones en la quilla
    for i in range(150):
        a = rng.uniform(0, 2 * pi)
        z = rng.uniform(-26, -5)
        r = hull_radius(z, a) + 4
        g.sphere((r * cos(a), r * sin(a), z), (rng.uniform(2.5, 5.0), rng.uniform(2.5, 5.0), rng.uniform(2.0, 4.0)), barn, 6, 4)
    # Andanada de cañones en la muralla exterior
    rout = WALL_RADIUS + WALL_THICKNESS / 2
    for i in range(56):
        a = 2 * pi * (i + 0.5) / 56
        if gate_angle_distance(a) < 0.14:
            continue
        ca, sa = cos(a), sin(a)
        z = 92.0
        g.box((26, 10, 24), ((rout + 1) * ca, (rout + 1) * sa, z), MAT("stone_dark"), a + pi / 2)
        g.beam(((rout - 6) * ca, (rout - 6) * sa, z), ((rout + 36) * ca, (rout + 36) * sa, z), 6.2, iron, 8, 7.4)
        g.torus(((rout + 36) * ca, (rout + 36) * sa, z), 7.4, 1.8, trim, 14, 5, normal=(ca, sa, 0))
        g.sphere(((rout + 12) * ca, (rout + 12) * sa, z - 15), (6, 6, 6), iron, 6, 4)
    # Cuatro anclas colosales colgadas de la muralla (proa y popa)
    for a in (GATE_ANGLE + 0.42, GATE_ANGLE - 0.42, pi / 2 + 0.42, pi / 2 - 0.42):
        x, y = point_on_ring(rout + 18, a, 0)[:2]
        s = 1.35
        zc = 122.0 - 71.0 * s
        giant_anchor(g, x, y, zc, a, s, iron, trim)
        wx, wy = point_on_ring(rout - 6, a, 0)[:2]
        g.beam((x, y, zc + 80 * s), (wx, wy, 136), 2.6, iron, 6)
    g.flush()


# -----------------------------------------------------------------------------
# NIEBLA BAJA, LUNA Y NUBES DE TORMENTA
# -----------------------------------------------------------------------------
def build_mist():
    g = Geo("Mist")
    rng = random.Random(SEED + 1500)
    fog = MAT("fog", 1.0, 0, 0, 0.14)
    fogp = MAT("fog_purple", 1.0, 0, 0, 0.18)

    def patch(x, y, z, sx, sy, sz, m):
        g.sphere((x, y, z), (sx, sy, sz), m, 9, 5)

    for i in range(90):
        a = rng.uniform(0, 2 * pi)
        r = rng.uniform(MOAT_INNER + 30, MOAT_OUTER - 30)
        patch(r * cos(a), r * sin(a), -16 + rng.uniform(-2, 6), rng.uniform(70, 170), rng.uniform(50, 120),
              rng.uniform(7, 16), fogp if i % 3 == 0 else fog)
    for i in range(80):
        a = rng.uniform(0, 2 * pi)
        r = rng.uniform(1000, 1520)
        x, y = r * cos(a), r * sin(a)
        patch(x, y, ground_z(x, y) + rng.uniform(4, 14), rng.uniform(60, 140), rng.uniform(50, 110),
              rng.uniform(6, 14), fog)
    for i in range(18):
        a = rng.uniform(0, 2 * pi)
        r = rng.uniform(20, 250)
        x, y = 920 + r * cos(a), 740 + r * sin(a)
        patch(x, y, ground_z(x, y) + rng.uniform(5, 14), rng.uniform(50, 110), rng.uniform(40, 90),
              rng.uniform(6, 12), fogp)
    for i in range(24):
        a = rng.uniform(0, 2 * pi)
        r = rng.uniform(900, 1000)
        patch(r * cos(a), r * sin(a), ground_z(r * cos(a), r * sin(a)) + rng.uniform(8, 20),
              rng.uniform(80, 150), rng.uniform(60, 110), rng.uniform(8, 16), fog)
    for i in range(26):
        a = rng.uniform(0, 2 * pi)
        r = WALL_RADIUS + rng.uniform(-30, 120)
        patch(r * cos(a), r * sin(a), rng.uniform(30, 120), rng.uniform(110, 220), rng.uniform(80, 150),
              rng.uniform(14, 28), fogp if i % 2 else fog)
    g.flush()


def build_sky():
    g = Geo("Sky")
    moon = MAT("moon", 0.6, 0, 3.2)
    halo = MAT("moon", 1.0, 0, 1.2, 0.22)
    mx, my, mz = 1100.0, 5400.0, 2300.0
    g.sphere((mx, my, mz), (300, 300, 300), moon, 24, 16)
    g.sphere((mx, my, mz), (430, 430, 430), halo, 20, 12)
    for dx, dz, r in ((-90, 60, 46), (70, -40, 34), (-30, -110, 26), (120, 90, 22), (-140, -30, 18)):
        g.sphere((mx + dx, my - 280, mz + dz), (r, r * 0.3, r), MAT("bone_dark", 0.9), 10, 6)
    rng = random.Random(SEED + 1600)
    cloud = MAT("cloud", 1.0, 0, 0, 0.55)
    for i in range(30):
        a = rng.uniform(0.15, pi - 0.15)
        r = rng.uniform(4200, 5200)
        g.sphere((r * cos(a), r * sin(a), rng.uniform(1000, 2700)),
                 (rng.uniform(300, 640), rng.uniform(140, 260), rng.uniform(50, 120)), cloud, 10, 6)
    g.flush()


# -----------------------------------------------------------------------------
# MURCIÉLAGOS Y ESPÍRITUS NEGATIVOS
# -----------------------------------------------------------------------------
def _bat(g, x, y, z, s, yaw, flap, mat):
    c, sn = cos(yaw), sin(yaw)

    def lw(lx, ly, lz):
        return (x + c * lx - sn * ly, y + sn * lx + c * ly, z + lz)

    g.sphere((x, y, z), (2.2 * s, 3.4 * s, 2.1 * s), mat, 6, 4)
    g.sphere(lw(0, -3.8 * s, 1.2 * s), (1.6 * s, 1.6 * s, 1.4 * s), mat, 6, 4)
    for side in (-1, 1):
        g.beam(lw(side * 1.0 * s, -4.6 * s, 2.4 * s), lw(side * 1.4 * s, -5.0 * s, 5 * s), 0.55 * s, mat, 4, 0.2 * s)
        v = [lw(side * 1.8 * s, -1.5 * s, 0.6 * s), lw(side * 17 * s, -3.5 * s, flap * 7 * s),
             lw(side * 10 * s, 3.8 * s, flap * 3 * s), lw(side * 1.8 * s, 3.5 * s, 0)]
        g.surface(v, [(0, 1, 2, 3)], mat, double_sided=True)


def build_bats():
    g = Geo("Bats")
    rng = random.Random(SEED + 1650)
    mat = MAT("hollow_dark", 0.9)

    def swarm(count, cx, cy, rmin, rmax, zmin, zmax, smin, smax):
        for i in range(count):
            a = rng.uniform(0, 2 * pi)
            r = rng.uniform(rmin, rmax)
            x, y = cx + r * cos(a), cy + r * sin(a)
            _bat(g, x, y, rng.uniform(zmin, zmax), rng.uniform(smin, smax), a + pi / 2 + rng.uniform(-0.5, 0.5),
                 rng.uniform(-1.0, 1.0), mat)

    swarm(70, 0, 535, 160, 420, 1500, 2350, 3.0, 5.2)
    swarm(50, 0, 0, 500, 1100, 1200, 1700, 3.0, 5.0)
    swarm(40, 0, 0, 1000, 1500, 220, 520, 2.6, 4.2)
    g.flush()


def _hollow(g, x, y, z, s, yaw, variant):
    c, sn = cos(yaw), sin(yaw)

    def lw(lx, ly, lz):
        return (x + c * lx - sn * ly, y + sn * lx + c * ly, z + lz)

    body = MAT("ghost_white", 0.4, 0, 1.6, 0.62) if variant % 2 == 0 else MAT("ghost", 0.4, 0, 1.8, 0.58)
    dark = MAT("hollow_dark", 0.8)
    g.sphere(lw(0, 0, 34 * s), (10 * s, 10 * s, 11 * s), body, 10, 6)
    g.cylinder(lw(0, 0, 17 * s), 3.5 * s, 28 * s, body, 10, radius_top=9 * s)
    g.beam(lw(0, 2 * s, 5 * s), lw(4 * s, 6 * s, -4 * s), 3.0 * s, body, 6, 2.0 * s)
    g.beam(lw(4 * s, 6 * s, -4 * s), lw(1 * s, 12 * s, -12 * s), 2.0 * s, body, 6, 0.8 * s)
    for side in (-1, 1):
        g.beam(lw(side * 8 * s, -1 * s, 26 * s), lw(side * 20 * s, -8 * s, 34 * s), 1.8 * s, body, 6, 1.1 * s)
        g.sphere(lw(side * 3.8 * s, -9.3 * s, 36 * s), (2.2 * s, 1.0 * s, 3.2 * s), dark, 6, 4)
    g.sphere(lw(0, -10 * s, 29 * s), (3 * s, 1.0 * s, 4 * s), dark, 6, 4)


def build_spirits():
    g = Geo("Spirits")
    rng = random.Random(SEED + 1800)
    orb = MAT("ghost", 0.2, 0, 3.0)
    orb2 = MAT("flame_green", 0.2, 0, 3.0)
    n = 0

    def spawn(count, cx, cy, rmin, rmax, zmin, zmax, smin, smax):
        nonlocal n
        for i in range(count):
            a = rng.uniform(0, 2 * pi)
            r = rng.uniform(rmin, rmax)
            x, y = cx + r * cos(a), cy + r * sin(a)
            z = ground_z(x, y) + rng.uniform(zmin, zmax)
            _hollow(g, x, y, z, rng.uniform(smin, smax), rng.uniform(0, 2 * pi), n)
            n += 1

    spawn(18, 920, 740, 20, 250, 14, 40, 1.2, 1.9)
    spawn(24, 0, 0, 1010, 1180, 14, 60, 1.2, 2.0)
    spawn(16, 0, 0, 1290, 1500, 40, 120, 1.4, 2.4)
    spawn(12, 0, 0, 1000, 1500, 160, 420, 2.0, 3.4)
    for i in range(10):
        a = rng.uniform(0, 2 * pi)
        r = rng.uniform(1700, 2000)
        _hollow(g, r * cos(a), r * sin(a), -20 + rng.uniform(10, 60), rng.uniform(1.6, 2.6), rng.uniform(0, 2 * pi), n)
        n += 1

    def wisps(count, cx, cy, rmin, rmax, zmin, zmax, onground=True):
        for i in range(count):
            a = rng.uniform(0, 2 * pi)
            r = rng.uniform(rmin, rmax)
            x, y = cx + r * cos(a), cy + r * sin(a)
            z = (ground_z(x, y) if onground else 0.0) + rng.uniform(zmin, zmax)
            rr = rng.uniform(2.6, 5.0)
            g.sphere((x, y, z), (rr, rr, rr * 1.2), orb if rng.random() < 0.5 else orb2, 6, 4)

    wisps(100, 0, 0, 1000, 1250, 6, 70)
    wisps(50, 920, 740, 10, 260, 6, 50)
    wisps(40, 0, 0, 1290, 1520, 10, 90)
    wisps(50, 0, 0, 1000, 1500, 100, 420)
    g.flush()
    return n


# -----------------------------------------------------------------------------
# ESQUELETO GIGANTE, TUMBA DE RYUMA, JARDÍN DE PERONA
# -----------------------------------------------------------------------------
def build_bones():
    spot = find_free(1190, 640, 160)
    if not spot:
        print("[TB14] bones: sin hueco libre")
        return None
    g = Geo("Bones")
    sx, sy = spot
    zg = ground_z(sx, sy)
    EXTRA_RESERVED.append((sx, sy, 170))
    bone = MAT("bone", 0.7)
    dark = MAT("stone_dark", 0.9)
    n = 9
    for i in range(n):
        t = (i + 1) / (n + 1)
        k = sin(pi * t)
        w = 26 + 58 * k
        h = 34 + 66 * k
        y0 = sy - 120 + i * 30
        pts = []
        for j in range(13):
            ph = pi * j / 12
            pts.append((sx + w * cos(ph), y0 + 3 * sin(2 * ph), zg + h * (sin(ph) ** 0.8)))
        for j in range(12):
            g.beam(pts[j], pts[j + 1], 3.2 * (0.6 + 0.4 * sin(pi * (j + 0.5) / 12)), bone, 6)
        g.sphere((sx, y0, zg + 6), (7, 7, 7), bone, 8, 5)
    g.beam((sx, sy - 120, zg + 6), (sx, sy + 120, zg + 6), 5, bone, 8)
    # Cráneo cornudo con la mandíbula abierta
    ky = sy - 172
    g.sphere((sx, ky, zg + 38), (40, 36, 34), bone, 16, 10)
    for side in (-1, 1):
        g.sphere((sx + side * 15, ky - 30, zg + 44), (9, 6, 10), dark, 8, 5)
        g.beam((sx + side * 30, ky, zg + 60), (sx + side * 58, ky + 4, zg + 104), 7, bone, 8, 2)
    g.sphere((sx, ky - 32, zg + 32), (4, 4, 7), dark, 6, 4)
    g.box((58, 34, 12), (sx, ky - 10, zg + 8), bone)
    for i in range(9):
        g.box((5, 5, 9), (sx - 24 + i * 6, ky - 28, zg + 16), bone)
    # Huesos largos dispersos
    rng = random.Random(SEED + 1900)
    for i in range(8):
        a = rng.uniform(0, 2 * pi)
        r = rng.uniform(70, 150)
        x, y = sx + r * cos(a), sy + r * sin(a)
        zz = ground_z(x, y) + 3
        d = rng.uniform(0, pi)
        dx, dy = 22 * cos(d), 22 * sin(d)
        g.beam((x - dx, y - dy, zz), (x + dx, y + dy, zz + 2), 2.6, bone, 6)
        for sd in (-1, 1):
            g.sphere((x + sd * dx, y + sd * dy, zz + 1), (4, 4, 4), bone, 6, 4)
    marker("Giant_Skeleton", "landmark", sx, sy, zg + 40)
    g.flush()
    return (round(sx), round(sy))


def build_ryuma():
    spot = find_free(1076, 1002, 95)
    if not spot:
        print("[TB14] ryuma: sin hueco libre")
        return None
    x, y = spot
    z = ground_z(x, y)
    EXTRA_RESERVED.append((x, y, 95))
    g = Geo("Shrine")
    red = MAT("torii", 0.7)
    g.cylinder((x, y, z + 3), 60, 6, MAT("stone_dark"), 28)
    g.cylinder((x, y, z + 8), 44, 6, MAT("stone"), 24)
    ty = y - 46
    for side in (-1, 1):
        g.box((9, 9, 84), (x + side * 34, ty, z + 8 + 42), red)
        g.box((12, 12, 4), (x + side * 34, ty, z + 10), MAT("stone_dark"))
    g.box((104, 12, 9), (x, ty, z + 8 + 88), red)
    g.box((100, 9, 6), (x, ty, z + 8 + 82), MAT("hollow_dark"))
    g.box((76, 6, 6), (x, ty, z + 8 + 62), red)
    # Lápida y katana clavada
    g.box((18, 7, 36), (x, y + 6, z + 8 + 18), MAT("tomb"))
    g.box((22, 9, 5), (x, y + 6, z + 8 + 38), MAT("stone_light"))
    g.beam((x + 14, y + 6, z + 8), (x + 14, y + 6, z + 8 + 54), 1.3, MAT("steel", 0.25, 0.9), 6)
    g.torus((x + 14, y + 6, z + 8 + 56), 4.5, 0.9, MAT("gold", 0.4, 0.6), 14, 5)
    g.beam((x + 14, y + 6, z + 8 + 56), (x + 14, y + 6, z + 8 + 80), 1.4, MAT("wood_dark"), 6)
    g.sphere((x + 14, y + 6, z + 8 + 82), (2, 2, 2), MAT("gold", 0.4, 0.6), 6, 4)
    flame = MAT("flame_green", 0.2, 0, 3.2)
    for k in range(6):
        a = 2 * pi * k / 6
        g.sphere((x + 20 * cos(a), y + 6 + 20 * sin(a), z + 8 + 8 + (k % 3) * 6), (2.6, 2.6, 4.0), flame, 6, 4)
    # Linternas de piedra
    for side in (-1, 1):
        lx = x + side * 30
        ly = y - 12
        g.cylinder((lx, ly, z + 14), 4.5, 12, MAT("stone"), 8)
        g.cylinder((lx, ly, z + 30), 2.6, 22, MAT("stone_light"), 8)
        g.box((10, 10, 10), (lx, ly, z + 46), MAT("glass", 0.3, 0, 3.0))
        g.gable((lx, ly, z + 51), 16, 16, 8, MAT("stone_dark"))
    # Cerezo en flor, al fondo
    cx, cy = x + 42, y + 36
    g.beam((cx, cy, z + 8), (cx + 4, cy + 2, z + 50), 3.8, MAT("deadwood"), 7, 2.2)
    g.beam((cx + 4, cy + 2, z + 40), (cx + 26, cy + 8, z + 64), 2.2, MAT("deadwood"), 6, 1.0)
    g.beam((cx + 4, cy + 2, z + 44), (cx - 22, cy - 6, z + 66), 2.2, MAT("deadwood"), 6, 1.0)
    bl = MAT("blossom", 0.9)
    for dx, dy, dz, r in ((4, 2, 70, 20), (28, 8, 70, 15), (-22, -6, 72, 15), (12, -8, 84, 13), (-6, 12, 58, 12)):
        g.sphere((cx + dx, cy + dy, z + dz), (r, r, r * 0.8), bl, 8, 5)
    marker("Ryuma_Tomb", "shrine", x, y, z + 8, note="Tumba de Ryuma con Shusui")
    g.flush()
    return (round(x), round(y))


def _teddy(g, x, y, z, s, yaw, mat):
    c, sn = cos(yaw), sin(yaw)

    def lw(lx, ly, lz):
        return (x + c * lx - sn * ly, y + sn * lx + c * ly, z + lz)

    dark = MAT("hollow_dark", 0.8)
    pink = MAT("pink", 0.7)
    g.sphere(lw(0, 0, 13 * s), (11 * s, 10 * s, 13 * s), mat, 10, 6)
    g.sphere(lw(0, -1 * s, 31 * s), (9 * s, 9 * s, 8.5 * s), mat, 10, 6)
    for side in (-1, 1):
        g.sphere(lw(side * 6.5 * s, 0, 38.5 * s), (3.2 * s, 2.5 * s, 3.2 * s), mat, 6, 4)
        g.sphere(lw(side * 10 * s, -2 * s, 16 * s), (3.6 * s, 3.8 * s, 7.5 * s), mat, 7, 4)
        g.sphere(lw(side * 6 * s, -6 * s, 4 * s), (5 * s, 6.5 * s, 4.5 * s), mat, 7, 4)
        g.sphere(lw(side * 3.2 * s, -8.3 * s, 32.5 * s), (1.4 * s, 1.0 * s, 1.6 * s), dark, 6, 4)
        g.sphere(lw(side * 3.5 * s, -9.3 * s, 24 * s), (3.2 * s, 1.5 * s, 2.2 * s), pink, 6, 4)
    g.sphere(lw(0, -8.4 * s, 29 * s), (4.3 * s, 3.2 * s, 3.2 * s), MAT("wood_light"), 7, 4)
    g.sphere(lw(0, -11 * s, 29.8 * s), (1.4 * s, 1.0 * s, 1.0 * s), dark, 6, 4)


def build_perona_garden():
    spot = find_free(-640, -1200, 115)
    if not spot:
        print("[TB14] garden: sin hueco libre")
        return None
    x, y = spot
    z = ground_z(x, y)
    EXTRA_RESERVED.append((x, y, 115))
    g = Geo("PeronaGarden")
    pink = MAT("pink", 0.7)
    pinkd = MAT("pink_dark", 0.7)
    white = MAT("ghost_white", 0.7)
    gold = MAT("gold", 0.4, 0.55)
    g.cylinder((x, y, z + 3), 104, 6, MAT("grass2"), 40)
    g.torus((x, y, z + 7), 100, 3.5, MAT("stone_light"), 56, 6)
    g.cylinder((x, y, z + 9), 52, 6, white, 24)
    for k in range(8):
        a = 2 * pi * k / 8
        px, py = x + 46 * cos(a), y + 46 * sin(a)
        g.cylinder((px, py, z + 46), 3.6, 76, pink if k % 2 else white, 10)
        g.sphere((px, py, z + 86), (4.6, 4.6, 4.6), pinkd, 8, 5)
    g.torus((x, y, z + 84), 46, 3.2, pinkd, 36, 6)
    g.cylinder((x, y, z + 104), 52, 26, pink, 24, radius_top=6)
    g.sphere((x, y, z + 124), (5, 5, 8), gold, 8, 5)
    g.cylinder((x, y, z + 22), 14, 3, white, 18)
    g.cylinder((x, y, z + 15), 3, 16, pinkd, 8)
    teddy = MAT("teddy", 0.9)
    for k in range(5):
        a = 2 * pi * k / 5 + 0.3
        _teddy(g, x + 78 * cos(a), y + 78 * sin(a), z + 6, 1.6, a - pi / 2, teddy)
    rng = random.Random(SEED + 2000)
    for i in range(10):
        a = rng.uniform(0, 2 * pi)
        r = rng.uniform(60, 96)
        px, py = x + r * cos(a), y + r * sin(a)
        g.beam((px, py, z + 6), (px, py, z + 30), 1.2, MAT("wood_light"), 5)
        g.sphere((px, py, z + 34), (6, 2.5, 6), pink if i % 2 else white, 8, 5)
    marker("Perona_Garden", "garden", x, y, z + 6)
    g.flush()
    return (round(x), round(y))


# -----------------------------------------------------------------------------
# TELARAÑAS Y BANDERAS
# -----------------------------------------------------------------------------
def _web(g, c, t, r, mat):
    pts = []
    for k in range(10):
        ang = 2 * pi * k / 10
        pts.append((c[0] + t[0] * r * cos(ang), c[1] + t[1] * r * cos(ang), c[2] + r * sin(ang)))
    for p in pts:
        g.beam(c, p, 0.35, mat, 5)
    for rr in (0.35, 0.65, 0.95):
        for k in range(10):
            p0, p1 = pts[k], pts[(k + 1) % 10]
            q0 = (c[0] + (p0[0] - c[0]) * rr, c[1] + (p0[1] - c[1]) * rr, c[2] + (p0[2] - c[2]) * rr)
            q1 = (c[0] + (p1[0] - c[0]) * rr, c[1] + (p1[1] - c[1]) * rr, c[2] + (p1[2] - c[2]) * rr)
            g.beam(q0, q1, 0.3, mat, 5)


def build_webs():
    g = Geo("Webs")
    rng = random.Random(SEED + 2100)
    mat = MAT("web", 1.0)
    trees = list(globals().get("FOREST_RESERVED", []))
    rng.shuffle(trees)
    for x, y, fp in trees[:20]:
        a = math.atan2(y, x) + rng.uniform(-0.5, 0.5)
        t = (-sin(a), cos(a))
        c = (x + 14 * cos(a), y + 14 * sin(a), ground_z(x, y) + rng.uniform(26, 44))
        _web(g, c, t, rng.uniform(20, 34), mat)
    g.flush()


def hanging_banner(g, top, width, height, axis, mat, rng, emblem_mat=None):
    cols, rows = 3, 7
    ax, ay = axis
    nx, ny = -ay, ax
    ph = rng.uniform(0, 6.28)
    verts = []
    faces = []
    for j in range(rows + 1):
        v = j / rows
        wf = 1.0 - max(0.0, (v - 0.72) / 0.28) * 0.9
        for i in range(cols + 1):
            u = (i / cols - 0.5) * width * wf
            sway = 2.6 * v * sin(v * 4.0 + ph)
            verts.append((top[0] + ax * u + nx * sway, top[1] + ay * u + ny * sway, top[2] - v * height))
    for j in range(rows):
        for i in range(cols):
            a = j * (cols + 1) + i
            faces.append((a, a + 1, a + cols + 2, a + cols + 1))
    g.surface(verts, faces, mat, double_sided=True)
    if emblem_mat is not None:
        ex, ey, ez = top[0], top[1], top[2] - height * 0.34
        w = width * 0.15
        sc = (w, 1.5, w) if abs(ax) > abs(ay) else (1.5, w, w)
        g.sphere((ex, ey, ez), sc, emblem_mat, 8, 5)
        for sd in (-1, 1):
            ox, oy = ax * sd * w * 0.4, ay * sd * w * 0.4
            sc2 = (w * 0.28, 1.7, w * 0.3) if abs(ax) > abs(ay) else (1.7, w * 0.28, w * 0.3)
            g.sphere((ex + ox, ey + oy, ez + 1), sc2, MAT("hollow_dark"), 6, 4)


def pennant(g, x, y, z, length, h, mat, rng, dirn=(1.0, 0.0)):
    dx, dy = dirn
    nx, ny = -dy, dx
    segs = 5
    ph = rng.uniform(0, 6.28)
    verts = []
    faces = []
    for k in range(segs + 1):
        u = k / segs * 0.9
        w = sin(u * 6.0 + ph) * length * 0.07
        px = x + dx * length * u + nx * w
        py = y + dy * length * u + ny * w
        verts.append((px, py, z + h * 0.5 * u))
        verts.append((px, py, z + h * (1 - 0.5 * u)))
    for k in range(segs):
        faces.append((2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1))
    tip = len(verts)
    verts.append((x + dx * length, y + dy * length, z + h * 0.5))
    faces.append((2 * segs, tip, 2 * segs + 1))
    g.surface(verts, faces, mat, double_sided=True)


def build_banners():
    g = Geo("Banners")
    rng = random.Random(SEED + 1700)
    red = MAT("banner_red", 0.9)
    purple = MAT("roof_purple", 0.9)
    iron = MAT("iron", 0.5, 0.7)
    bone = MAT("bone")
    n = 0
    # Puentes: dos hileras de estandartes con calavera
    for idx, a in enumerate((GATE_ANGLE, 0, pi / 2, pi)):
        t = (-sin(a), cos(a))
        bw = 116 if idx == 0 else 96
        for k in range(6):
            rr = MOAT_INNER + 20 + 72 * k
            bx, by = rr * cos(a), rr * sin(a)
            for side in (-1, 1):
                lat = side * (bw / 2 - 14)
                px, py = bx + t[0] * lat, by + t[1] * lat
                g.beam((px, py, 34), (px, py, 152), 2.6, iron, 6)
                ex, ey = px - t[0] * side * 34, py - t[1] * side * 34
                g.beam((px, py, 146), (ex, ey, 146), 1.8, iron, 5)
                top = (px - t[0] * side * 17, py - t[1] * side * 17, 144)
                hanging_banner(g, top, 30, 72, t, red if n % 2 == 0 else purple, rng, bone)
                n += 1
    # Gran escalinata del castillo
    for i in range(0, 48, 6):
        yw = (-900 + i * 14.5) * 1.62
        zw = (64 + 8 + i * 3.0) * 1.72
        for side in (-1, 1):
            xw = side * 101 * 1.62
            g.beam((xw, yw, zw), (xw, yw, zw + 120), 2.8, iron, 6)
            g.beam((xw, yw, zw + 114), (xw - side * 30, yw, zw + 114), 1.8, iron, 5)
            hanging_banner(g, (xw - side * 15, yw, zw + 112), 26, 80, (1.0, 0.0),
                           purple if (i // 6) % 2 else red, rng, bone)
    # Gallardetes en las agujas de las torres mayores
    wall_z = 64.0 + 150.0 + 8.0
    towers = ((-220, -205, 56, 278, "onion"), (220, -205, 56, 278, "onion"),
              (-220, 190, 50, 252, "spire"), (220, 190, 50, 252, "spire"),
              (-460, -132, 38, 205, "spire"), (460, -132, 38, 205, "onion"),
              (-460, 132, 38, 205, "onion"), (460, 132, 38, 205, "spire"))
    for x, y, r, h, style in towers:
        top = (wall_z - 8) + h + 12 + (r * 1.65 if style == "onion" else h * 0.68)
        X, Y = x * 1.62, y * 1.62
        Z = (top + 30) * 1.72
        g.beam((X, Y, Z), (X, Y, Z + 70), 2.4, iron, 6)
        pennant(g, X, Y, Z + 28, 70, 38, red if (x > 0) else purple, rng, (1.0, 0.0))
    g.flush()
    return n


# -----------------------------------------------------------------------------
# DETALLES FINALES: velas en tumbas, hiedra en la muralla, faroles en puentes
# -----------------------------------------------------------------------------
def build_final_details():
    rng = random.Random(SEED + 2300)
    g = Geo("FinalDetails")
    candle = MAT("bone", 0.6)
    flame = MAT("flame_green", 0.2, 0, 3.4)
    moss = MAT("moss", 0.95)
    lantern = MAT("glass", 0.3, 0, 3.6)
    iron = MAT("iron", 0.5, 0.7)

    # Velas verdes sobre las tumbas del cementerio
    cx, cy = 920, 740
    for i in range(16):
        a = 2 * pi * i / 16
        r = 150 + rng.uniform(-10, 10)
        x, y = cx + r * cos(a) * 0.9, cy + r * sin(a) * 0.45
        z = ground_z(x, y)
        g.cylinder((x, y, z + 7), 1.6, 14, candle, 6)
        g.sphere((x, y, z + 17), (2.2, 2.2, 3.4), flame, 6, 4)

    # Hiedra colgando de la muralla exterior
    rout = WALL_RADIUS + WALL_THICKNESS / 2 + 1.5
    for i in range(70):
        a = rng.uniform(0, 2 * pi)
        if gate_angle_distance(a) < 0.16:
            continue
        ca, sa = cos(a), sin(a)
        top = 128 - rng.uniform(0, 18)
        length = rng.uniform(18, 52)
        for k in range(3):
            off = k * 2.5
            g.beam(((rout) * ca + (off - 2.5) * (-sa), (rout) * sa + (off - 2.5) * ca, top - k * 8),
                   ((rout + 1) * ca, (rout + 1) * sa, top - length),
                   1.6, moss, 5)

    # Faroles de cristal sobre los cuatro puentes
    for a in (GATE_ANGLE, 0, pi / 2, pi):
        for side in (-1, 1):
            rr = (MOAT_INNER + MOAT_OUTER) / 2 + side * 70
            x, y = point_on_ring(rr, a, 0)[:2]
            g.cylinder((x, y, 46), 2.4, 52, iron, 8)
            g.sphere((x, y, 78), (7, 7, 9), lantern, 8, 5)

    g.flush()


# -----------------------------------------------------------------------------
# ATMÓSFERA: mundo, luces de ambiente
# -----------------------------------------------------------------------------
def build_atmosphere():
    scene = bpy.context.scene
    world = scene.world
    if world is None:
        world = bpy.data.worlds.new("TB14_World")
        scene.world = world
    world.use_nodes = True
    try:
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs[0].default_value = (0.035, 0.025, 0.085, 1.0)
            bg.inputs[1].default_value = 0.9
    except Exception:
        pass
    add_light("TB14_Cemetery_Glow", "POINT", (920, 740, 130), 60000, (0.45, 1.0, 0.8))
    add_light("TB14_Ryuma_Glow", "POINT", (1076, 1002, 120), 40000, (0.5, 1.0, 0.7))
    add_light("TB14_Castle_Glow", "POINT", (0, -420, 520), 300000, (0.5, 0.95, 0.92))
    add_light("TB14_Stern_Moon", "AREA", (1100, 4200, 2000), 90000, (0.9, 0.88, 1.0), 900, (0, 0, 200))
    return True




# Sustituye las casas de V13 por la versión gótica de V14 (la ciudad llama a add_house).
add_house = add_house_v14


def clear_scene():
    # Elimina también objetos que no pertenezcan a la colección/vista activa.
    for obj in list(bpy.data.objects):
        try:
            bpy.data.objects.remove(obj, do_unlink=True)
        except Exception:
            pass
    # Desvincula las colecciones antiguas del Scene Collection para que una segunda
    # ejecución no acumule mapas V14 encima de versiones anteriores.
    for coll in list(bpy.data.collections):
        try:
            bpy.data.collections.remove(coll, do_unlink=True)
        except TypeError:
            try: bpy.data.collections.remove(coll)
            except Exception: pass
        except Exception:
            pass
    for datablocks in (bpy.data.meshes,bpy.data.curves,bpy.data.cameras,bpy.data.lights,bpy.data.materials):
        for datablock in list(datablocks):
            if getattr(datablock,"users",0)==0:
                try: datablocks.remove(datablock)
                except Exception: pass


def run_step(key,fn,stats,errors):
    if not ENABLE.get(key,True):
        print("[TB14] %-14s omitido"%key)
        return None
    start=time.time()
    try:
        result=fn()
        stats[key]={"seconds":round(time.time()-start,2),"result":result}
        print("[TB14] %-14s OK  %.1fs"%(key,time.time()-start))
        return result
    except Exception as exc:
        import traceback
        traceback.print_exc()
        errors.append({"zone":key,"error":str(exc)})
        print("[TB14] %-14s ERROR: %s"%(key,exc))
        return None


def main():
    start=time.time()
    random.seed(SEED)
    if CLEAR_SCENE:
        clear_scene()
    global ROOT
    for k in GEOMETRY_STATS:
        GEOMETRY_STATS[k] = 0
    ROOT=bpy.data.collections.new("THRILLER_BARK_V14_GRAND_CASTLE")
    bpy.context.scene.collection.children.link(ROOT)
    stats={}; errors=[]
    # No se genera océano: V14 deja el mapa completamente seco para modelado y edición.
    run_step("terrain",build_terrain,stats,errors)
    run_step("moat",build_moat,stats,errors)
    run_step("outer_wall",build_outer_wall,stats,errors)
    run_step("bridges",build_bridges,stats,errors)
    run_step("main_gate",build_main_gate,stats,errors)
    run_step("roads",build_roads,stats,errors)
    run_step("castle",build_castle,stats,errors)
    run_step("castle_interior",build_castle_interior,stats,errors)
    run_step("ryuma",build_ryuma,stats,errors)
    run_step("bones",build_bones,stats,errors)
    run_step("garden",build_perona_garden,stats,errors)
    run_step("city",build_city,stats,errors)
    run_step("forest",build_forest,stats,errors)
    run_step("cemetery",build_cemetery,stats,errors)
    run_step("harbor",build_harbor,stats,errors)
    run_step("masts",build_masts,stats,errors)
    run_step("chains",build_chains,stats,errors)
    run_step("props",build_props,stats,errors)
    run_step("hull",build_hull,stats,errors)
    run_step("webs",build_webs,stats,errors)
    run_step("banners",build_banners,stats,errors)
    run_step("bats",build_bats,stats,errors)
    run_step("spirits",build_spirits,stats,errors)
    run_step("mist",build_mist,stats,errors)
    run_step("sky",build_sky,stats,errors)
    run_step("final_details",build_final_details,stats,errors)
    run_step("atmosphere",build_atmosphere,stats,errors)
    if ENABLE.get("markers",True):
        run_step("markers",build_markers,stats,errors)
    if ADD_CAMERA_LIGHTS:
        run_step("camera_lights",build_camera_lights,stats,errors)
    stats["total_seconds"]=round(time.time()-start,2)
    stats["marker_count"]=len(MARKERS)
    stats["geometry"]=dict(GEOMETRY_STATS)
    stats["object_count"]=sum(len(c.objects) for c in COLLECTIONS.values())
    stats["collection_count"]=len(COLLECTIONS)
    stats["errors"]=errors
    stats["extra_reserved"]=len(EXTRA_RESERVED)
    stats["placement"]={"city_buildings":globals().get("CITY_BUILDING_COUNT",0),
                         "forest_trees":globals().get("FOREST_TREE_COUNT",0)}
    print("\n[TB14] BUILD SUMMARY")
    print("  collections:",stats["collection_count"])
    print("  objects:",stats["object_count"])
    print("  markers:",stats["marker_count"])
    print("  city buildings:",stats["placement"]["city_buildings"])
    print("  forest trees:",stats["placement"]["forest_trees"])
    print("  triangles:",stats["geometry"]["triangles"])
    print("  max triangles / mesh:",stats["geometry"]["max_triangles_per_mesh"])
    print("  time:",stats["total_seconds"],"s")
    print("  errors:",errors)
    if EXPORT_FBX:
        export_all(stats)
    return stats


if __name__=="__main__":
    main()

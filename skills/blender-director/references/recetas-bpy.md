# Recetas bpy (Blender 4.2–5.x)

Copia lo que necesites al principio de cada `build/NN_fase.py`. Todo está escrito para que el script sea **idempotente**: volver a ejecutarlo rehace los objetos en lugar de duplicarlos.

Si algo falla por nombre de socket o propiedad, **no adivines**: imprime lo que hay (`[s.name for s in nodo.inputs]`, `dir(obj)`) o búscalo en el manual con el MCP oficial.

## 0. Cambios de API que rompen scripts

| Versión | Cambio |
|---|---|
| 4.0 | Principled BSDF v2: `Emission Color`, `Specular IOR Level`, `Subsurface Weight`, `Coat Weight`, `Sheen Weight`, `Transmission Weight`. AgX sustituye a Filmic. Interfaz de grupos de nodos: `node_group.interface.new_socket(...)` |
| 4.1 | Desaparece `mesh.use_auto_smooth`: usar `mesh.shade_smooth()` + `mesh.set_sharp_from_angle(angle=…)` o el modificador *Smooth by Angle* |
| 4.2 | EEVEE Next: motor `BLENDER_EEVEE_NEXT` (4.2–4.4) |
| 5.0 | El motor vuelve a llamarse `BLENDER_EEVEE`. Revisa nombres de nodos de cielo y compositor si fallan |

Los colores de `default_value` y de las luces van en **lineal**, no en sRGB: convierte los hex (§3).

## 1. Utilidades base

```python
import bpy, bmesh, math, random
from mathutils import Vector, Matrix

ESC = bpy.context.scene

def limpiar_escena():
    """Escena vacía para la fase 1: quita el cubo, la luz y la cámara de inicio y los
    datos huérfanos. Úsala solo al empezar un proyecto nuevo, nunca sobre uno existente."""
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for coleccion_datos in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras):
        for d in list(coleccion_datos):
            if d.users == 0:
                coleccion_datos.remove(d)

def coleccion(nombre, padre=None):
    col = bpy.data.collections.get(nombre)
    if col is None:
        col = bpy.data.collections.new(nombre)
        (padre or ESC.collection).children.link(col)
    return col

def borrar_objeto(nombre):
    ob = bpy.data.objects.get(nombre)
    if ob is None:
        return
    datos = ob.data
    bpy.data.objects.remove(ob, do_unlink=True)
    if isinstance(datos, bpy.types.Mesh) and datos.users == 0:
        bpy.data.meshes.remove(datos)

def objeto_malla(nombre, bm, col, pos=(0, 0, 0), rot_grados=(0, 0, 0)):
    """Crea (o rehace) un objeto desde un bmesh. Escala 1 siempre."""
    borrar_objeto(nombre)
    me = bpy.data.meshes.new(nombre)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(nombre, me)
    col.objects.link(ob)
    ob.location = pos
    ob.rotation_euler = [math.radians(a) for a in rot_grados]
    return ob

def caja(nombre, ancho, fondo, alto, col, pos=(0, 0, 0), rot_grados=(0, 0, 0)):
    """Caja con medidas reales (m) y origen en el centro de la base."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(ancho, fondo, alto), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0, 0, alto / 2), verts=bm.verts)
    return objeto_malla(nombre, bm, col, pos, rot_grados)

def cilindro(nombre, radio, alto, col, lados=48, pos=(0, 0, 0), rot_grados=(0, 0, 0), radio_arriba=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=lados,
                          radius1=radio, radius2=radio if radio_arriba is None else radio_arriba,
                          depth=alto)
    bmesh.ops.translate(bm, vec=(0, 0, alto / 2), verts=bm.verts)
    return objeto_malla(nombre, bm, col, pos, rot_grados)

def esfera(nombre, radio, col, pos=(0, 0, 0), segmentos=48):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segmentos, v_segments=segmentos // 2, radius=radio)
    return objeto_malla(nombre, bm, col, pos)

def mirar_a(ob, objetivo):
    """Orienta cámaras y luces (miran por -Z) hacia un punto."""
    d = Vector(objetivo) - ob.location
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()

def variar(ob, rot_z_grados=3, escala_pct=5, semilla=None):
    """Rompe la perfección: un poco de giro y de escala (se aplica a la malla)."""
    rnd = random.Random(semilla if semilla is not None else ob.name)
    ob.rotation_euler.z += math.radians(rnd.uniform(-rot_z_grados, rot_z_grados))
    f = 1 + rnd.uniform(-escala_pct, escala_pct) / 100
    ob.data.transform(Matrix.Scale(f, 4))
```

Origen en la base y escala 1 desde el principio: así el bisel es uniforme y apoyar objetos es `pos=(x, y, altura_del_apoyo)`.

## 2. Modificadores y sombreado

```python
def suavizar(ob, angulo=30):
    me = ob.data
    if hasattr(me, "shade_smooth"):
        me.shade_smooth()
    else:
        for p in me.polygons:
            p.use_smooth = True
    if hasattr(me, "set_sharp_from_angle"):          # 4.1+
        me.set_sharp_from_angle(angle=math.radians(angulo))
    else:                                            # ≤ 4.0
        me.use_auto_smooth = True
        me.auto_smooth_angle = math.radians(angulo)

def biselar(ob, ancho=0.003, segmentos=3, angulo=30):
    m = ob.modifiers.get("Bisel") or ob.modifiers.new("Bisel", 'BEVEL')
    m.width = ancho
    m.segments = segmentos
    m.limit_method = 'ANGLE'
    m.angle_limit = math.radians(angulo)
    m.harden_normals = True
    suavizar(ob, angulo)
    return m

def modificador(ob, nombre, tipo, **props):
    """modificador(ob, "Repetir", 'ARRAY', count=5, relative_offset_displace=(1.1, 0, 0))"""
    m = ob.modifiers.get(nombre) or ob.modifiers.new(nombre, tipo)
    for k, v in props.items():
        setattr(m, k, v)
    return m

# Ejemplos:
# modificador(ob, "Espejo", 'MIRROR', use_axis=(True, False, False))
# modificador(ob, "Grosor", 'SOLIDIFY', thickness=0.02, offset=-1)
# modificador(ob, "Subdiv", 'SUBSURF', levels=2, render_levels=3)
# b = modificador(ob, "Hueco", 'BOOLEAN', operation='DIFFERENCE', solver='EXACT'); b.object = cortador
#     (cortador.hide_render = True; cortador.display_type = 'WIRE')
```

Orden habitual: Mirror → Array → Boolean → Bevel → Subdivision → Weighted Normal. Booleans con *Exact* sobre mallas densas pueden tardar: guarda versión antes.

## 3. Materiales

```python
def hex_lineal(h):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

def material(nombre, color="#CCCCCC", rugosidad=0.5, metal=0.0, **entradas):
    """material("Madera_Roble", "#8A5A35", 0.55); entradas extra por nombre de socket:
    material("Cristal", "#FFFFFF", 0.02, **{"Transmission Weight": 1.0, "IOR": 1.5})"""
    mat = bpy.data.materials.get(nombre) or bpy.data.materials.new(nombre)
    try:
        mat.use_nodes = True       # en 5.x ya es siempre True
    except Exception:
        pass
    bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    col = hex_lineal(color) if isinstance(color, str) else color
    bsdf.inputs["Base Color"].default_value = (*col, 1.0)
    bsdf.inputs["Roughness"].default_value = rugosidad
    bsdf.inputs["Metallic"].default_value = metal
    # los mismos valores en la vista del material: los usan el modo sólido y el visor
    mat.diffuse_color = (*col, 1.0); mat.roughness = rugosidad; mat.metallic = metal
    for k, v in entradas.items():
        bsdf.inputs[k].default_value = v
    return mat

def asignar(ob, *mats):
    ob.data.materials.clear()
    for m in mats:
        ob.data.materials.append(m)

def variar_rugosidad(mat, base, amplitud=0.1, escala=20.0):
    """Rugosidad con ruido: el arreglo más barato contra el «plástico de IA»."""
    nt, n, l = mat.node_tree, mat.node_tree.nodes, mat.node_tree.links
    bsdf = next(x for x in n if x.type == 'BSDF_PRINCIPLED')
    ruido = n.get("DIR_Ruido") or n.new("ShaderNodeTexNoise"); ruido.name = "DIR_Ruido"
    ruido.inputs["Scale"].default_value = escala
    rango = n.get("DIR_Rango") or n.new("ShaderNodeMapRange"); rango.name = "DIR_Rango"
    rango.inputs[3].default_value = max(0.0, base - amplitud)   # To Min (float)
    rango.inputs[4].default_value = min(1.0, base + amplitud)   # To Max (float)
    l.new(ruido.outputs["Fac"], rango.inputs[0])
    l.new(rango.outputs[0], bsdf.inputs["Roughness"])

def material_pbr(nombre, carpeta, color, rugosidad, normal, escala=1.0):
    """Texturas PBR (p. ej. Poly Haven): rutas de archivo dentro de `carpeta`."""
    import os
    mat = material(nombre)
    nt, n, l = mat.node_tree, mat.node_tree.nodes, mat.node_tree.links
    bsdf = next(x for x in n if x.type == 'BSDF_PRINCIPLED')
    coord = n.new("ShaderNodeTexCoord"); mapa = n.new("ShaderNodeMapping")
    mapa.inputs["Scale"].default_value = (escala, escala, escala)
    l.new(coord.outputs["UV"], mapa.inputs["Vector"])
    def tex(archivo, no_color):
        t = n.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(carpeta, archivo), check_existing=True)
        if no_color:
            t.image.colorspace_settings.name = "Non-Color"
        l.new(mapa.outputs["Vector"], t.inputs["Vector"])
        return t
    l.new(tex(color, False).outputs["Color"], bsdf.inputs["Base Color"])
    l.new(tex(rugosidad, True).outputs["Color"], bsdf.inputs["Roughness"])
    nm = n.new("ShaderNodeNormalMap")
    l.new(tex(normal, True).outputs["Color"], nm.inputs["Color"])
    l.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat
```

Sin UV buenas, las texturas de imagen se estiran: usa `coord.outputs["Object"]` o proyección *Box* (`t.projection = 'BOX'; t.projection_blend = 0.2`) para objetos simples, o `bpy.ops.uv.smart_project()` con el objeto en modo edición.

## 4. Mundo: HDRI o cielo

```python
def hdri(ruta, fuerza=1.0, rotacion_z_grados=0.0):
    w = ESC.world or bpy.data.worlds.new("Mundo")
    ESC.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    nt = w.node_tree; n = nt.nodes; l = nt.links
    n.clear()
    coord = n.new("ShaderNodeTexCoord")
    mapa = n.new("ShaderNodeMapping")
    mapa.inputs["Rotation"].default_value[2] = math.radians(rotacion_z_grados)
    env = n.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(ruta, check_existing=True)
    fondo = n.new("ShaderNodeBackground"); fondo.inputs["Strength"].default_value = fuerza
    salida = n.new("ShaderNodeOutputWorld")
    l.new(coord.outputs["Generated"], mapa.inputs["Vector"])
    l.new(mapa.outputs["Vector"], env.inputs["Vector"])
    l.new(env.outputs["Color"], fondo.inputs["Color"])
    l.new(fondo.outputs["Background"], salida.inputs["Surface"])

def color_mundo(hex_color="#20242C", fuerza=0.3):
    w = ESC.world or bpy.data.worlds.new("Mundo"); ESC.world = w
    try:
        w.use_nodes = True         # un mundo nuevo en 4.x no tiene árbol de nodos
    except Exception:
        pass
    n, l = w.node_tree.nodes, w.node_tree.links
    fondo = next((x for x in n if x.type == 'BACKGROUND'), None) or n.new("ShaderNodeBackground")
    salida = next((x for x in n if x.type == 'OUTPUT_WORLD'), None) or n.new("ShaderNodeOutputWorld")
    if not salida.inputs["Surface"].is_linked:
        l.new(fondo.outputs["Background"], salida.inputs["Surface"])
    fondo.inputs["Color"].default_value = (*hex_lineal(hex_color), 1)
    fondo.inputs["Strength"].default_value = fuerza
```

Cielo procedural: nodo `ShaderNodeTexSky`; mira `sky.bl_rna.properties['sky_type'].enum_items.keys()` para ver los tipos de tu versión antes de fijarlo.

## 5. Luces

```python
def kelvin(k):
    """Kelvin → RGB lineal aproximado (1000–40000 K)."""
    t = k / 100.0
    r = 255 if t <= 66 else 329.698727446 * ((t - 60) ** -0.1332047592)
    g = (99.4708025861 * math.log(t) - 161.1195681661) if t <= 66 else 288.1221695283 * ((t - 60) ** -0.0755148492)
    b = 255 if t >= 66 else (0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    srgb = [min(max(c, 0), 255) / 255 for c in (r, g, b)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in srgb)

def luz(nombre, tipo='AREA', potencia=200, temp_k=5500, pos=(2, -2, 3), mirar=(0, 0, 0.5), tamano=1.0, col=None):
    """tipo: AREA | SUN | SPOT | POINT. Para SUN, `potencia` es la intensidad (3–5 exterior)."""
    borrar_objeto(nombre)
    datos = bpy.data.lights.get(nombre) or bpy.data.lights.new(nombre, tipo)
    datos.type = tipo
    datos.energy = potencia
    if hasattr(datos, "use_temperature"):   # versiones con temperatura nativa: sin teñir dos veces
        datos.use_temperature = True; datos.temperature = temp_k; datos.color = (1, 1, 1)
    else:
        datos.color = kelvin(temp_k)
    if tipo == 'AREA':
        datos.shape = 'RECTANGLE'; datos.size = tamano; datos.size_y = tamano * 0.6
    elif tipo == 'SUN':
        datos.angle = math.radians(1.0)
    elif tipo in ('POINT', 'SPOT'):
        datos.shadow_soft_size = tamano * 0.1
    ob = bpy.data.objects.new(nombre, datos)
    (col or coleccion("Luces")).objects.link(ob)
    ob.location = pos
    mirar_a(ob, mirar)
    return ob

def tres_puntos(objetivo=(0, 0, 0.5), distancia=3.0, potencia=300, calida=4500, fria=7000):
    x, y, z = objetivo
    luz("Luz_Principal", 'AREA', potencia, calida, (x - distancia * 0.7, y - distancia * 0.7, z + distancia * 0.8), objetivo, 1.5)
    luz("Luz_Relleno", 'AREA', potencia / 3, fria, (x + distancia * 0.8, y - distancia * 0.5, z + distancia * 0.3), objetivo, 2.0)
    luz("Luz_Contra", 'AREA', potencia * 0.8, fria, (x + distancia * 0.2, y + distancia, z + distancia * 0.9), objetivo, 0.6)
```

## 6. Cámara

```python
def camara(nombre="Camara_Principal", pos=(4, -4, 2), mirar=(0, 0, 0.6), focal=50,
           f_stop=None, foco=None, shift_y=0.0, ortografica=False, escala_orto=6.0):
    datos = bpy.data.cameras.get(nombre) or bpy.data.cameras.new(nombre)
    ob = bpy.data.objects.get(nombre)
    if ob is None:
        ob = bpy.data.objects.new(nombre, datos)
        coleccion("Camaras").objects.link(ob)
    datos.lens = focal
    datos.shift_y = shift_y
    datos.type = 'ORTHO' if ortografica else 'PERSP'
    datos.ortho_scale = escala_orto
    datos.clip_start, datos.clip_end = 0.01, 500
    datos.dof.use_dof = f_stop is not None
    if f_stop is not None:
        datos.dof.aperture_fstop = f_stop
        if foco is not None:
            datos.dof.focus_object = foco
    ob.location = pos
    mirar_a(ob, mirar)
    ESC.camera = ob
    return ob

def formato(ancho=1920, alto=1080):
    ESC.render.resolution_x, ESC.render.resolution_y = ancho, alto
    ESC.render.resolution_percentage = 100
```

Verticales rectas (interiores, arquitectura): `pos` y `mirar` a la misma altura y sube o baja el encuadre con `shift_y`.

## 7. Render y color

```python
def motor(tipo='eevee', muestras=None):
    r = ESC.render
    if tipo == 'cycles':
        r.engine = 'CYCLES'
        ESC.cycles.samples = muestras or 64
        ESC.cycles.use_denoising = True
        try:   # GPU: Metal (Mac), OptiX/CUDA (NVIDIA), HIP (AMD), oneAPI (Intel)
            prefs = bpy.context.preferences.addons['cycles'].preferences
            for tipo in ('METAL', 'OPTIX', 'CUDA', 'HIP', 'ONEAPI'):
                try:
                    prefs.compute_device_type = tipo
                except TypeError:
                    continue
                prefs.get_devices()
                if any(d.type == tipo for d in prefs.devices):
                    for d in prefs.devices:
                        d.use = d.type == tipo
                    ESC.cycles.device = 'GPU'
                    break
        except Exception:
            pass
    else:
        for nombre in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
            try:
                r.engine = nombre
                break
            except TypeError:
                continue
        if muestras:
            ESC.eevee.taa_render_samples = muestras
        if hasattr(ESC.eevee, "use_raytracing"):
            ESC.eevee.use_raytracing = True

def color(aspecto="Base", exposicion=0.0):
    v = ESC.view_settings
    v.view_transform = 'AgX'
    for nombre in (f"AgX - {aspecto}", aspecto, "None"):
        try:
            v.look = nombre
            break
        except TypeError:
            continue
    v.exposure = exposicion

def renderizar(ruta_png):
    ESC.render.image_settings.file_format = 'PNG'
    ESC.render.filepath = ruta_png
    bpy.ops.render.render(write_still=True)
```

## 8. Apoyar objetos (sin flotar)

```python
def apoyar(ob, margen=0.0):
    """Baja el objeto hasta lo que tenga debajo (o hasta z=0)."""
    deps = bpy.context.evaluated_depsgraph_get()
    esquinas = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    minz = min(v.z for v in esquinas)
    cx = sum(v.x for v in esquinas) / 8; cy = sum(v.y for v in esquinas) / 8
    origen = Vector((cx, cy, minz - 0.0001))
    ok, loc, *_ = ESC.ray_cast(deps, origen, Vector((0, 0, -1)), distance=1000)
    suelo = loc.z if ok else 0.0
    ob.location.z -= (minz - suelo) - margen
```

Para objetos con varias patas, mejor colocar por cálculo (altura del apoyo conocida por el plan) que por ray cast.

## 9. Versiones

```python
import os, re

def guardar_version(carpeta):
    os.makedirs(carpeta, exist_ok=True)
    nums = [int(m.group(1)) for f in os.listdir(carpeta) if (m := re.match(r"escena_v(\d+)\.blend$", f))]
    ruta = os.path.join(carpeta, f"escena_v{(max(nums) + 1 if nums else 1):02d}.blend")
    bpy.ops.wm.save_as_mainfile(filepath=ruta, copy=True)
    print("VERSION_GUARDADA", ruta)
    return ruta
```

`copy=True` deja abierto el archivo de trabajo y guarda una copia. Sin interfaz, termina cada `build/*.py` con `guardar_version(...)`.

## 10. Importar assets y normalizarlos

```python
def importar(ruta):
    antes = set(bpy.data.objects)
    ext = ruta.lower().rsplit('.', 1)[-1]
    if ext in ('glb', 'gltf'):
        bpy.ops.import_scene.gltf(filepath=ruta)
    elif ext == 'fbx':
        bpy.ops.import_scene.fbx(filepath=ruta)
    elif ext == 'obj':
        bpy.ops.wm.obj_import(filepath=ruta)
    return [o for o in bpy.data.objects if o not in antes]

def normalizar(objs, nombre, alto_real, col, pos=(0, 0, 0)):
    """Agrupa lo importado bajo un vacío, lo escala a su altura real y lo apoya en pos."""
    raiz = bpy.data.objects.new(nombre, None)
    col.objects.link(raiz)
    for o in objs:
        if o.parent is None:
            o.parent = raiz
        for c in o.users_collection:
            c.objects.unlink(o)
        col.objects.link(o)
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in objs if o.type == 'MESH' for c in o.bound_box]
    alto = max(p.z for p in pts) - min(p.z for p in pts)
    raiz.scale = [alto_real / alto] * 3
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in objs if o.type == 'MESH' for c in o.bound_box]
    cx = sum(p.x for p in pts) / len(pts); cy = sum(p.y for p in pts) / len(pts)
    raiz.location += Vector(pos) - Vector((cx, cy, min(p.z for p in pts)))
    return raiz
```

Lo importado suele traer materiales mal conectados o con nombres raros: revísalos y renómbralos según la convención.

Assets modelados por subagentes (`references/subagentes.md`), cada uno en `assets/<nombre>.blend` con su colección `Asset_<Nombre>`:

```python
def traer_asset(ruta_blend, coleccion, destino, colocar=None):
    """Copia la colección `coleccion` de otro .blend dentro de `destino` (idempotente: borra la copia
    anterior). colocar = {"Silla_1": ((x, y, z), rot_z_grados), …} mueve los objetos raíz."""
    vieja = bpy.data.collections.get(coleccion)
    if vieja is not None:
        for ob in list(vieja.all_objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.collections.remove(vieja)
    with bpy.data.libraries.load(ruta_blend, link=False) as (origen, nuevo):
        nuevo.collections = [c for c in origen.collections if c == coleccion]
    col = next((c for c in nuevo.collections if c is not None), None)
    if col is None:
        raise RuntimeError(f"{ruta_blend} no tiene la colección {coleccion}")
    destino.children.link(col)
    for nombre, (pos, rot) in (colocar or {}).items():
        ob = bpy.data.objects[nombre]
        ob.location = pos
        ob.rotation_euler[2] = math.radians(rot)
    return col
```
Si un nombre ya existía en la escena, Blender añade `.001` a lo que llega: borra antes la copia vieja (lo hace la función) y no modeles en la escena principal lo que ya modela un subagente.

## 11. Dispersión con Geometry Nodes

```python
def dispersar(superficie, instancia, densidad=20.0, semilla=0, escala=(0.8, 1.2)):
    """Instancias de `instancia` repartidas sobre `superficie` con escala aleatoria."""
    nombre = f"Dispersar_{instancia.name}"
    ng = bpy.data.node_groups.get(nombre)
    if ng:
        bpy.data.node_groups.remove(ng)
    ng = bpy.data.node_groups.new(nombre, 'GeometryNodeTree')
    ng.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    n, l = ng.nodes, ng.links
    ent = n.new('NodeGroupInput'); sal = n.new('NodeGroupOutput')
    dist = n.new('GeometryNodeDistributePointsOnFaces')
    dist.inputs['Density'].default_value = densidad
    dist.inputs['Seed'].default_value = semilla
    info = n.new('GeometryNodeObjectInfo')
    info.inputs['Object'].default_value = instancia
    info.transform_space = 'RELATIVE'
    azar = n.new('FunctionNodeRandomValue'); azar.data_type = 'FLOAT'
    entradas_float = [s for s in azar.inputs if s.type == 'VALUE' and s.enabled]
    entradas_float[0].default_value, entradas_float[1].default_value = escala
    salida_float = next(s for s in azar.outputs if s.type == 'VALUE' and s.enabled)
    inst = n.new('GeometryNodeInstanceOnPoints')
    unir = n.new('GeometryNodeJoinGeometry')
    l.new(ent.outputs[0], dist.inputs['Mesh'])
    l.new(dist.outputs['Points'], inst.inputs['Points'])
    l.new(dist.outputs['Rotation'], inst.inputs['Rotation'])
    l.new(info.outputs['Geometry'], inst.inputs['Instance'])
    l.new(salida_float, inst.inputs['Scale'])
    l.new(ent.outputs[0], unir.inputs[0])
    l.new(inst.outputs[0], unir.inputs[0])
    l.new(unir.outputs[0], sal.inputs[0])
    mod = superficie.modifiers.get("Dispersar") or superficie.modifiers.new("Dispersar", 'NODES')
    mod.node_group = ng
    instancia.hide_render = True   # el original no sale en el render; apártalo (p. ej. z = -10)
    return mod
```

Si un índice o nombre de socket no existe en tu versión, imprime `[(s.name, s.type, s.enabled) for s in nodo.inputs]` y ajusta.

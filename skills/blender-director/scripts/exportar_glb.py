"""Exporta la escena para el visor de blender-director (Blender 4.2–5.x).

Escribe en <salida> (por defecto <carpeta del .blend>/visor):
    escena.glb           la escena entera (modificadores aplicados, con cámara)
    objetos/<nombre>.glb cada objeto raíz por separado (con sus hijos)
    escena.json          luces, cámara y materiales en unidades y ejes de Blender
    historial/<fase>.glb copia de escena.glb si se pasa «fase»

Las luces no van dentro del .glb: el visor las crea desde escena.json para que
las de área y los vatios de Blender se puedan ajustar y volver a Blender.

Uso con MCP (ruta absoluta):
    exec(open(r"/ruta/a/blender-director/scripts/exportar_glb.py", encoding="utf-8").read(),
         {"__name__": "__main__", "DIRECTOR_ARGS": {"salida": "/ruta/proyecto/visor", "fase": "02_modelado"}})

Sin interfaz:
    blender -b escena.blend -P exportar_glb.py -- --salida /ruta/proyecto/visor --fase 02_modelado

Opciones: salida, fase, por_objeto (1/0, por defecto 1), max_objetos (200).
Imprime el resultado entre DIRECTOR_EXPORTAR_INICIO / DIRECTOR_EXPORTAR_FIN.
"""
import datetime
import json
import os
import re
import shutil
import sys

import bpy
from mathutils import Vector


def opciones():
    o = {"salida": None, "fase": None, "por_objeto": 1, "max_objetos": 200}
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    i = 0
    while i < len(argv):
        if argv[i].startswith("--") and i + 1 < len(argv):
            o[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            i += 1
    o.update(globals().get("DIRECTOR_ARGS", {}) or {})
    if not o["salida"]:
        base = os.path.dirname(bpy.data.filepath) if bpy.data.filepath else bpy.app.tempdir
        o["salida"] = os.path.join(base, "visor")
    o["salida"] = os.path.expanduser(o["salida"])
    o["por_objeto"] = str(o["por_objeto"]).lower() not in ("0", "false", "no")
    o["max_objetos"] = int(o["max_objetos"])
    return o


def r(x, n=4):
    return round(float(x), n)


def vec(v, n=4):
    return [r(c, n) for c in v]


def lineal_a_hex(c):
    def a_srgb(x):
        x = max(0.0, min(1.0, float(x)))
        return x * 12.92 if x <= 0.0031308 else 1.055 * (x ** (1 / 2.4)) - 0.055
    return "#" + "".join(f"{round(a_srgb(x) * 255):02x}" for x in list(c)[:3])


def nombre_archivo(nombre):
    limpio = re.sub(r"[^\w\-.]+", "_", nombre, flags=re.UNICODE).strip("._")
    return limpio or "objeto"


def exportar(ruta, seleccion):
    """Llama al exportador glTF solo con las opciones que existan en esta versión."""
    deseadas = {
        "filepath": ruta, "export_format": "GLB", "use_selection": seleccion, "use_visible": True,
        "use_renderable": True,      # fuera cortadores booleanos y originales ocultos al render
        "export_gn_mesh": True,      # instancias de Geometry Nodes (dispersión)
        "export_apply": True, "export_cameras": True, "export_lights": False, "export_extras": True,
        "export_yup": True, "export_materials": "EXPORT", "export_animations": False,
    }
    disponibles = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
    args = {k: v for k, v in deseadas.items() if k in disponibles}
    bpy.ops.export_scene.gltf(**args)


def rango_dir(sock):
    """Si el socket viene de un nodo DIR_Rango (variar_rugosidad de las recetas), su centro."""
    if sock is None or not sock.is_linked:
        return None
    n = sock.links[0].from_node
    if n.type == 'MAP_RANGE' and n.name.startswith("DIR_Rango"):
        return (n.inputs[3].default_value + n.inputs[4].default_value) / 2
    return None


def principled(mat):
    if not mat or not mat.node_tree:
        return None
    return next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)


def entrada(nodo, *nombres):
    for n in nombres:
        if n in nodo.inputs:
            return nodo.inputs[n]
    return None


class MaterialesPlanos:
    """El exportador glTF solo entiende Principled con valores o texturas de imagen. Si el color, la rugosidad
    o el metal vienen de nodos procedurales, el material llega blanco al visor. Mientras dura la exportación,
    esas entradas se desconectan y toman el color, la rugosidad y el metal de vista del material (los de la
    paleta); al salir se restaura todo."""

    ENTRADAS = (("Base Color", "diffuse_color"), ("Roughness", "roughness"), ("Metallic", "metallic"))
    DE_FABRICA = {"Base Color": (0.8, 0.8, 0.8), "Roughness": 0.5, "Metallic": 0.0}

    @classmethod
    def valor_plano(cls, m, sock, nombre, attr):
        """Valor que representa la entrada: centro de DIR_Rango, si no el valor del socket (el que fijó
        material() de las recetas) y, si ese sigue de fábrica, el de vista del material."""
        c = rango_dir(sock)
        if c is not None:
            return c
        v = tuple(sock.default_value) if hasattr(sock.default_value, "__len__") else sock.default_value
        fab = cls.DE_FABRICA[nombre]
        de_fabrica = all(abs(a - b) < 1e-4 for a, b in zip(v[:3], fab)) if isinstance(v, tuple) else abs(v - fab) < 1e-4
        if de_fabrica:
            vista = getattr(m, attr)
            return tuple(vista) if hasattr(vista, "__len__") else vista
        return v

    def __init__(self, objetos):
        self.mats = {sl.material for ob in objetos for sl in ob.material_slots if sl.material}
        self.guardado = []
        self.cambiados = set()

    @staticmethod
    def _de_imagen(link):
        n = link.from_node
        while n.type == 'REROUTE' and n.inputs[0].is_linked:
            n = n.inputs[0].links[0].from_node
        return n.type == 'TEX_IMAGE'

    def __enter__(self):
        for m in self.mats:
            p = principled(m)
            if p is None:
                continue
            nt = m.node_tree
            for nombre, attr in self.ENTRADAS:
                sock = entrada(p, nombre)
                if sock is None or not sock.is_linked or self._de_imagen(sock.links[0]):
                    continue
                desde = sock.links[0].from_socket
                previo = tuple(sock.default_value) if hasattr(sock.default_value, "__len__") else sock.default_value
                v = self.valor_plano(m, sock, nombre, attr)
                nt.links.remove(sock.links[0])
                if isinstance(v, tuple) and isinstance(previo, tuple) and len(v) != len(previo):
                    v = (tuple(v) + (1.0,))[:len(previo)]
                sock.default_value = v
                self.guardado.append((nt, sock, desde, previo))
                self.cambiados.add(m.name)
        return self

    def __exit__(self, *exc):
        for nt, sock, desde, previo in reversed(self.guardado):
            sock.default_value = previo
            nt.links.new(desde, sock)
        return False


def datos_materiales(objetos):
    salida = {}
    for ob in objetos:
        for sl in ob.material_slots:
            m = sl.material
            if not m or m.name in salida:
                continue
            p = principled(m)
            if p is None:
                salida[m.name] = {"principled": False}
                continue
            base = entrada(p, "Base Color")
            rug = entrada(p, "Roughness")
            met = entrada(p, "Metallic")
            emis = entrada(p, "Emission Color", "Emission")
            fuerza = entrada(p, "Emission Strength")
            salida[m.name] = {
                "principled": True,
                "color": lineal_a_hex(MaterialesPlanos.valor_plano(m, base, "Base Color", "diffuse_color")
                                      if base.is_linked and not MaterialesPlanos._de_imagen(base.links[0]) else base.default_value),
                "color_con_textura": base.is_linked,
                "rugosidad": r(MaterialesPlanos.valor_plano(m, rug, "Roughness", "roughness") if rug.is_linked else rug.default_value, 3),
                "rugosidad_con_nodos": rug.is_linked and rango_dir(rug) is None,
                "rugosidad_con_rango": rango_dir(rug) is not None,
                "metal": r(MaterialesPlanos.valor_plano(m, met, "Metallic", "metallic") if met.is_linked else met.default_value, 3),
                "emision": lineal_a_hex(emis.default_value) if emis else "#000000",
                "emision_fuerza": r(fuerza.default_value, 3) if fuerza else 0.0,
            }
    return salida


def datos_luz(ob):
    d = ob.data
    mw = ob.matrix_world
    q = mw.to_quaternion()
    luz = {
        "nombre": ob.name, "tipo": d.type, "energia": r(d.energy, 3), "color": lineal_a_hex(d.color),
        "posicion": vec(mw.translation), "direccion": vec(q @ Vector((0, 0, -1))),
    }
    if getattr(d, "use_temperature", False):
        luz["kelvin"] = r(d.temperature, 0)
    if d.type == 'AREA':
        luz.update({"forma": d.shape, "tamano": r(d.size), "tamano_y": r(d.size_y)})
    elif d.type == 'SPOT':
        luz.update({"angulo": r(d.spot_size), "difuminado": r(d.spot_blend)})
    elif d.type == 'SUN':
        luz.update({"angulo_disco": r(d.angle)})
    return luz


def datos_camara(escena, centro):
    cam = escena.camera
    if cam is None or cam.type != 'CAMERA':
        return None
    d = cam.data
    mw = cam.matrix_world
    q = mw.to_quaternion()
    pos = mw.translation.copy()
    direccion = q @ Vector((0, 0, -1))
    if d.dof.use_dof and d.dof.focus_object:
        dist = (d.dof.focus_object.matrix_world.translation - pos).dot(direccion)
    elif d.dof.use_dof and d.dof.focus_distance > 0:
        dist = d.dof.focus_distance
    else:
        dist = (centro - pos).dot(direccion)
    dist = max(0.5, dist)
    rend = escena.render
    aspecto = (rend.resolution_x * rend.pixel_aspect_x) / max(1, rend.resolution_y * rend.pixel_aspect_y)
    return {
        "nombre": cam.name, "posicion": vec(pos), "direccion": vec(direccion), "arriba": vec(q @ Vector((0, 1, 0))),
        "mirar_a": vec(pos + direccion * dist), "focal_mm": r(d.lens, 2), "sensor_mm": r(d.sensor_width, 2),
        "sensor_fit": d.sensor_fit, "aspecto": r(aspecto, 4), "tipo": d.type, "escala_orto": r(d.ortho_scale, 3),
        "shift": [r(d.shift_x, 4), r(d.shift_y, 4)],
        "resolucion": [rend.resolution_x, rend.resolution_y],
        "dof": {"activo": bool(d.dof.use_dof), "f": r(d.dof.aperture_fstop, 2),
                "foco": d.dof.focus_object.name if d.dof.focus_object else None},
    }


def main():
    o = opciones()
    escena = bpy.context.scene
    vl = bpy.context.view_layer
    os.makedirs(o["salida"], exist_ok=True)

    seleccion_previa = [ob for ob in vl.objects if ob.select_get()]
    activo_previo = vl.objects.active
    avisos = []

    visibles = [ob for ob in vl.objects if ob.visible_get() and not ob.hide_render]
    mallas = [ob for ob in visibles if ob.type == 'MESH']
    pts = [ob.matrix_world @ Vector(c) for ob in mallas for c in ob.bound_box]
    if pts:
        mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    else:
        mn = mx = Vector((0, 0, 0))
    centro = (mn + mx) / 2

    info = {
        "version": 1,
        "blender": bpy.app.version_string,
        "archivo": bpy.data.filepath or None,
        "exportado": datetime.datetime.now().isoformat(timespec="seconds"),
        "fase": o["fase"],
        "ejes": "Blender: metros, Z arriba",
        "glb": "escena.glb",
        "limites": {"min": vec(mn), "max": vec(mx)},
        "objetos": sorted(ob.name for ob in visibles if ob.type == 'MESH'),
        "luces": [datos_luz(ob) for ob in visibles if ob.type == 'LIGHT'],
        "camara": datos_camara(escena, centro),
        "materiales": datos_materiales(mallas),
    }
    ruta_info = os.path.join(o["salida"], "escena.json")
    ruta_escena = os.path.join(o["salida"], "escena.glb")
    escritos = {"escena": ruta_escena, "objetos": [], "historial": None}
    planos = MaterialesPlanos(mallas)
    try:
        planos.__enter__()
        exportar(ruta_escena, False)
        with open(ruta_info, "w", encoding="utf-8") as f:   # antes que objetos/: el visor recarga con todo al día
            json.dump(info, f, ensure_ascii=False, indent=1)

        if o["fase"]:
            hist = os.path.join(o["salida"], "historial")
            os.makedirs(hist, exist_ok=True)
            destino = os.path.join(hist, nombre_archivo(str(o["fase"])) + ".glb")
            shutil.copyfile(ruta_escena, destino)
            escritos["historial"] = destino

        if o["por_objeto"]:
            carpeta = os.path.join(o["salida"], "objetos")
            os.makedirs(carpeta, exist_ok=True)
            raices = [ob for ob in visibles if ob.parent is None and ob.type not in ('LIGHT', 'CAMERA')
                      and (ob.type == 'MESH' or any(c.type == 'MESH' for c in ob.children_recursive))]
            if len(raices) > o["max_objetos"]:
                avisos.append(f"{len(raices)} objetos raíz: solo se exportan los {o['max_objetos']} primeros")
                raices = raices[:o["max_objetos"]]
            usados = set()
            for ob in raices:
                for x in vl.objects:
                    x.select_set(False)
                for x in [ob, *ob.children_recursive]:
                    if x.name in vl.objects:
                        x.select_set(True)
                vl.objects.active = ob
                base = nombre_archivo(ob.name)
                nombre, n = base, 2
                while nombre.lower() in usados:
                    nombre, n = f"{base}_{n}", n + 1
                usados.add(nombre.lower())
                ruta = os.path.join(carpeta, nombre + ".glb")
                exportar(ruta, True)
                escritos["objetos"].append(ruta)
            # quitar exportaciones viejas de objetos que ya no existen
            for f in os.listdir(carpeta):
                if f.lower().endswith(".glb") and os.path.splitext(f)[0].lower() not in usados:
                    os.remove(os.path.join(carpeta, f))
    finally:
        planos.__exit__(None, None, None)
        for x in vl.objects:
            x.select_set(x in seleccion_previa)
        vl.objects.active = activo_previo
    if planos.cambiados:
        avisos.append(f"{len(planos.cambiados)} materiales procedurales exportados al visor con su color de vista "
                      "(sin el detalle de los nodos): para verlos fieles, hornea texturas")


    resultado = {
        "carpeta": o["salida"], "escena_glb": escritos["escena"], "escena_json": ruta_info,
        "objetos_glb": len(escritos["objetos"]), "historial": escritos["historial"],
        "luces": len(info["luces"]), "camara": bool(info["camara"]), "materiales": len(info["materiales"]),
        "avisos": avisos,
    }
    print("DIRECTOR_EXPORTAR_INICIO")
    print(json.dumps(resultado, ensure_ascii=False, indent=1))
    print("DIRECTOR_EXPORTAR_FIN")
    return resultado


if __name__ == "__main__":
    main()

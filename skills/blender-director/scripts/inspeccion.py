"""Inspección de escena para blender-director (Blender 4.2–5.x).

Mide lo que el ojo pasa por alto: objetos que flotan o se atraviesan, escala sin
aplicar, materiales y nombres por defecto, polígonos, cámara, luz y color.

Uso con MCP (ruta absoluta):
    exec(open("/ruta/a/blender-director/scripts/inspeccion.py").read(),
         {"__name__": "__main__", "DIRECTOR_ARGS": {"salida": "/ruta/renders/revision"}})

Sin interfaz:
    blender -b escena.blend -P inspeccion.py -- --salida /ruta/renders/revision

Opciones: salida (carpeta donde escribir inspeccion.json), hueco (m, por defecto 0.005).
Imprime el JSON entre las líneas DIRECTOR_INSPECCION_INICIO / DIRECTOR_INSPECCION_FIN.

Para que un objeto no cuente como «flota» (cuadros, lámparas colgadas, pájaros…),
ponle la propiedad personalizada director_flota = True o empieza su nombre por «Colgado_».
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

NOMBRES_POR_DEFECTO = {
    "Cube", "Sphere", "Cylinder", "Cone", "Plane", "Torus", "Icosphere", "Suzanne",
    "Circle", "Grid", "Mesh", "Empty", "Light", "Camera", "Point", "Sun", "Spot", "Area",
    "Text", "BezierCurve", "NurbsPath",
}
PALABRAS_SUELO = ("suelo", "floor", "ground", "terreno", "cyclorama", "ciclorama", "fondo_curvo")
MAX_OBJETOS_DETALLE = 80


def opciones():
    o = {"salida": None, "hueco": 0.005}
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    i = 0
    while i < len(argv):
        if argv[i].startswith("--") and i + 1 < len(argv):
            o[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            i += 1
    o.update(globals().get("DIRECTOR_ARGS", {}) or {})
    o["hueco"] = float(o["hueco"])
    return o


def es_suelo(ob):
    n = ob.name.lower()
    return any(p in n for p in PALABRAS_SUELO) or bool(ob.get("director_suelo", False))


def puede_flotar(ob):
    return bool(ob.get("director_flota", False)) or ob.name.lower().startswith("colgado_")


def caja_mundo(ob):
    pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def r(x, n=3):
    return round(float(x), n)


def hueco_debajo(escena, deps, ob, mn, mx):
    """Distancia del punto más bajo del objeto a lo primero que tiene debajo.
    None si no hay nada debajo. Lanza rayos desde 5 puntos de la base."""
    cx, cy = (mn.x + mx.x) / 2, (mn.y + mx.y) / 2
    dx, dy = (mx.x - mn.x) * 0.3, (mx.y - mn.y) * 0.3
    puntos = [(cx, cy), (cx - dx, cy - dy), (cx + dx, cy - dy), (cx - dx, cy + dy), (cx + dx, cy + dy)]
    mejor = None
    abajo = Vector((0, 0, -1))
    for x, y in puntos:
        origen = Vector((x, y, mn.z + 0.002))
        for _ in range(32):
            ok, loc, _n, _i, golpe, _m = escena.ray_cast(deps, origen, abajo, distance=10000.0)
            if not ok:
                break
            if golpe is not None and golpe.name == ob.name:
                origen = loc + abajo * 1e-4
                continue
            d = mn.z - loc.z
            mejor = d if mejor is None else min(mejor, d)
            break
    return mejor


def bvh_mundo(ob, deps):
    ev = ob.evaluated_get(deps)
    try:
        me = ev.to_mesh()
    except RuntimeError:
        return None
    if me is None or len(me.polygons) == 0:
        ev.to_mesh_clear()
        return None
    mw = ob.matrix_world
    verts = [mw @ v.co for v in me.vertices]
    polys = [tuple(p.vertices) for p in me.polygons]
    ev.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys)


def solape_cajas(a, b):
    (amn, amx), (bmn, bmx) = a, b
    return [min(amx[i], bmx[i]) - max(amn[i], bmn[i]) for i in range(3)]


def inspeccionar(o):
    escena = bpy.context.scene
    deps = bpy.context.evaluated_depsgraph_get()
    hueco = o["hueco"]
    mallas = [ob for ob in escena.objects if ob.type == 'MESH' and ob.visible_get() and not ob.hide_render]

    errores, avisos, info = [], [], []
    objetos = []
    cajas = {}
    poligonos = {}

    for ob in mallas:
        mn, mx = caja_mundo(ob)
        cajas[ob.name] = (mn, mx)
        ev = ob.evaluated_get(deps)
        n_pol = len(ev.data.polygons) if ev.data else 0
        poligonos[ob.name] = n_pol
        dims = ob.dimensions
        objetos.append({
            "nombre": ob.name,
            "coleccion": ob.users_collection[0].name if ob.users_collection else None,
            "medidas_m": [r(dims.x), r(dims.y), r(dims.z)],
            "base_z": r(mn.z),
            "poligonos": n_pol,
            "materiales": [s.material.name if s.material else None for s in ob.material_slots],
            "modificadores": [m.type for m in ob.modifiers],
        })

        base = ob.name.split(".")[0]
        if base in NOMBRES_POR_DEFECTO:
            avisos.append({"tipo": "nombre_por_defecto", "objeto": ob.name})

        s = ob.scale
        if any(c < 0 for c in s):
            errores.append({"tipo": "escala_negativa", "objeto": ob.name, "escala": [r(c) for c in s],
                            "arreglo": "aplicar escala y recalcular normales"})
        elif any(abs(c - 1) > 1e-4 for c in s):
            avisos.append({"tipo": "escala_sin_aplicar", "objeto": ob.name, "escala": [r(c) for c in s],
                           "arreglo": "aplicar escala (afecta a bisel, solidify y texturas)"})

        if not ob.material_slots or all(sl.material is None for sl in ob.material_slots):
            avisos.append({"tipo": "sin_material", "objeto": ob.name})
        else:
            for sl in ob.material_slots:
                m = sl.material
                if m is None:
                    continue
                if m.name.split(".")[0] == "Material":
                    avisos.append({"tipo": "material_por_defecto", "objeto": ob.name, "material": m.name})

        tiene_bisel = any(m.type in ('BEVEL', 'SUBSURF') for m in ob.modifiers)
        if not es_suelo(ob) and not tiene_bisel and 0 < n_pol <= 2000:
            info.append({"tipo": "sin_bisel_ni_subdivision", "objeto": ob.name,
                         "nota": "aristas vivas: bien si es low-poly a propósito"})

        me = ob.data
        if n_pol > 64 and me.polygons and not any(p.use_smooth for p in me.polygons):
            info.append({"tipo": "sombreado_plano", "objeto": ob.name})

        if not es_suelo(ob) and not puede_flotar(ob):
            if abs(mn.z) <= hueco:
                pass
            elif mn.z < -hueco:
                info.append({"tipo": "por_debajo_de_z0", "objeto": ob.name, "base_z": r(mn.z)})
            else:
                h = hueco_debajo(escena, deps, ob, mn, mx)
                if h is None:
                    errores.append({"tipo": "flota_sin_nada_debajo", "objeto": ob.name, "base_z": r(mn.z)})
                elif h > hueco:
                    errores.append({"tipo": "flota", "objeto": ob.name, "hueco_m": r(h, 4),
                                    "arreglo": f"bajar {r(h, 4)} m"})
                elif h < -0.01:
                    avisos.append({"tipo": "hundido", "objeto": ob.name, "profundidad_m": r(-h, 4)})

    # Objetos que se atraviesan: solo pares cuyas cajas se solapan de verdad
    # (más que «tocarse») en los tres ejes, para no marcar lo que está apoyado.
    candidatos = [ob for ob in mallas if not es_suelo(ob)]
    arboles = {}
    pares = []
    for i, a in enumerate(candidatos):
        for b in candidatos[i + 1:]:
            if a.parent == b or b.parent == a:
                continue
            sol = solape_cajas(cajas[a.name], cajas[b.name])
            if min(sol) <= 2 * hueco:
                continue
            for ob in (a, b):
                if ob.name not in arboles:
                    arboles[ob.name] = bvh_mundo(ob, deps)
            ta, tb = arboles[a.name], arboles[b.name]
            if ta is None or tb is None:
                continue
            cruces = ta.overlap(tb)
            if cruces:
                pares.append({"tipo": "se_atraviesan", "objetos": [a.name, b.name], "caras_que_cruzan": len(cruces),
                              "nota": "puede ser a propósito (patas encajadas, piezas unidas)"})
    avisos.extend(pares[:40])

    # Escena
    cam = escena.camera
    luces = [ob for ob in escena.objects if ob.type == 'LIGHT' and not ob.hide_render]
    mundo = escena.world
    hdri = False
    if mundo and mundo.node_tree:
        hdri = any(n.type in ('TEX_ENVIRONMENT', 'TEX_SKY') for n in mundo.node_tree.nodes)
    vista = escena.view_settings.view_transform
    rend = escena.render
    datos_escena = {
        "blender": bpy.app.version_string,
        "archivo": bpy.data.filepath or None,
        "motor": rend.engine,
        "resolucion": [rend.resolution_x, rend.resolution_y, rend.resolution_percentage],
        "transformacion_vista": vista,
        "aspecto": escena.view_settings.look,
        "exposicion": r(escena.view_settings.exposure, 2),
        "unidades": escena.unit_settings.system,
        "escala_unidades": r(escena.unit_settings.scale_length),
        "camara": None,
        "luces": [{"nombre": l.name, "tipo": l.data.type, "energia": r(l.data.energy, 2),
                   "color": [r(c, 3) for c in l.data.color]} for l in luces],
        "mundo_con_hdri_o_cielo": hdri,
        "objetos_malla": len(mallas),
        "poligonos_totales": sum(poligonos.values()),
        "mas_pesados": sorted(({"objeto": k, "poligonos": v} for k, v in poligonos.items()),
                              key=lambda x: -x["poligonos"])[:5],
    }
    if cam:
        dc = cam.data
        datos_escena["camara"] = {
            "nombre": cam.name, "posicion": [r(c) for c in cam.matrix_world.translation],
            "focal_mm": r(dc.lens, 1), "tipo": dc.type,
            "dof": bool(dc.dof.use_dof), "f": r(dc.dof.aperture_fstop, 1) if dc.dof.use_dof else None,
            "foco": dc.dof.focus_object.name if dc.dof.use_dof and dc.dof.focus_object else None,
        }
    else:
        errores.append({"tipo": "sin_camara"})
    if not luces and not hdri:
        errores.append({"tipo": "sin_luz", "nota": "ni luces ni HDRI/cielo"})
    if vista == "Standard":
        avisos.append({"tipo": "vista_standard", "arreglo": "usar AgX (o Filmic en < 4.0)"})
    if escena.unit_settings.system != 'METRIC' or abs(escena.unit_settings.scale_length - 1) > 1e-6:
        avisos.append({"tipo": "unidades", "nota": "se espera métrico con escala 1"})

    return {
        "resumen": {"errores": len(errores), "avisos": len(avisos), "info": len(info)},
        "errores": errores,
        "avisos": avisos,
        "info": info,
        "escena": datos_escena,
        "objetos": sorted(objetos, key=lambda x: x["nombre"])[:MAX_OBJETOS_DETALLE],
        "objetos_omitidos": max(0, len(objetos) - MAX_OBJETOS_DETALLE),
    }


def main():
    o = opciones()
    resultado = inspeccionar(o)
    texto = json.dumps(resultado, ensure_ascii=False, indent=1)
    if o.get("salida"):
        carpeta = os.path.expanduser(o["salida"])
        os.makedirs(carpeta, exist_ok=True)
        ruta = os.path.join(carpeta, "inspeccion.json")
        with open(ruta, "w", encoding="utf-8") as f:
            f.write(texto)
        resultado["_archivo"] = ruta
    print("DIRECTOR_INSPECCION_INICIO")
    print(texto)
    print("DIRECTOR_INSPECCION_FIN")
    return resultado


if __name__ == "__main__":
    main()

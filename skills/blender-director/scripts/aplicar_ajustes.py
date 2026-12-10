"""Aplica en Blender lo que el usuario tocó en el visor (blender-director).

Lee <proyecto>/ajustes.json, que escribe el visor:
    {
      "materiales": {"Madera_Roble": {"color": "#8a5a35", "rugosidad": 0.55, "metal": 0,
                                       "emision": "#000000", "emision_fuerza": 0}},
      "luces":      {"Luz_Principal": {"energia": 300, "color": "#ffd9a8", "kelvin": 4500,
                                        "posicion": [x, y, z]}},
      "camara":     {"objeto": "Camara_Principal", "posicion": [x, y, z],
                     "mirar_a": [x, y, z], "focal_mm": 50}
    }
Colores en hex sRGB; posiciones en metros con Z arriba (ejes de Blender).
Solo se cambia lo que aparece en el archivo.

Después lo archiva en <proyecto>/visor/ajustes_aplicados/ para que no se aplique dos
veces (el visor lo detecta y se recarga). Lo mueve antes de leerlo: lo que el visor
escriba mientras tanto queda en un ajustes.json nuevo para la próxima vez.

Con interfaz no guarda el .blend (guarda versión después). Sin interfaz (blender -b)
los cambios se perderían al salir, así que guarda el .blend abierto (opción guardar).

Uso con MCP (ruta absoluta):
    exec(open(r"/ruta/a/blender-director/scripts/aplicar_ajustes.py", encoding="utf-8").read(),
         {"__name__": "__main__", "DIRECTOR_ARGS": {"ajustes": "/ruta/proyecto/ajustes.json"}})

Sin interfaz:
    blender -b escena.blend -P aplicar_ajustes.py -- --ajustes /ruta/proyecto/ajustes.json

Opciones: ajustes (ruta), archivar (1/0, por defecto 1), simular (1/0: solo informa),
guardar (1/0; por defecto 1 sin interfaz y 0 con ella).
Imprime el informe entre DIRECTOR_AJUSTES_INICIO / DIRECTOR_AJUSTES_FIN.
"""
import datetime
import json
import os
import shutil
import sys

import bpy
from mathutils import Matrix, Vector


def opciones():
    o = {"ajustes": None, "archivar": 1, "simular": 0, "guardar": None}
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    i = 0
    while i < len(argv):
        if argv[i].startswith("--") and i + 1 < len(argv):
            o[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            i += 1
    o.update(globals().get("DIRECTOR_ARGS", {}) or {})
    if not o["ajustes"]:
        base = os.path.dirname(bpy.data.filepath) if bpy.data.filepath else os.getcwd()
        o["ajustes"] = os.path.join(base, "ajustes.json")
    o["ajustes"] = os.path.expanduser(o["ajustes"])
    if o["guardar"] is None:
        o["guardar"] = 1 if bpy.app.background else 0
    for k in ("archivar", "simular", "guardar"):
        o[k] = str(o[k]).lower() not in ("0", "false", "no")
    return o


def hex_lineal(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def principled(mat):
    if not mat or not mat.node_tree:
        return None
    return next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)


def entrada(nodo, *nombres):
    for n in nombres:
        if n in nodo.inputs:
            return nodo.inputs[n]
    return None


def poner_valor(sock, valor, etiqueta, hechos, omitidos, simular):
    """Pone un valor en un socket. Si está conectado a un rango de variación
    (nodo DIR_Rango de las recetas), desplaza el rango en vez de saltárselo."""
    if sock is None:
        omitidos.append(f"{etiqueta}: el nodo no tiene esa entrada")
        return
    if sock.is_linked:
        origen = sock.links[0].from_node
        if origen.type == 'MAP_RANGE' and origen.name.startswith("DIR_Rango") and isinstance(valor, (int, float)):
            lo, hi = origen.inputs[3].default_value, origen.inputs[4].default_value
            mitad = (hi - lo) / 2
            if not simular:
                origen.inputs[3].default_value = max(0.0, valor - mitad)
                origen.inputs[4].default_value = min(1.0, valor + mitad)
            hechos.append(f"{etiqueta} = {valor} (centro del rango de variación)")
        else:
            omitidos.append(f"{etiqueta}: va conectado a nodos ({origen.bl_idname}); no se toca")
        return
    if not simular:
        sock.default_value = valor
    hechos.append(f"{etiqueta} = {valor if not isinstance(valor, tuple) else 'color'}")


def aplicar_materiales(ajustes, simular, hechos, omitidos):
    for nombre, a in (ajustes.get("materiales") or {}).items():
        mat = bpy.data.materials.get(nombre)
        if mat is None:
            omitidos.append(f"material «{nombre}»: no existe")
            continue
        p = principled(mat)
        if p is None:
            omitidos.append(f"material «{nombre}»: sin Principled BSDF")
            continue
        if "color" in a:
            poner_valor(entrada(p, "Base Color"), (*hex_lineal(a["color"]), 1.0), f"{nombre}.color", hechos, omitidos, simular)
        if "rugosidad" in a:
            poner_valor(entrada(p, "Roughness"), float(a["rugosidad"]), f"{nombre}.rugosidad", hechos, omitidos, simular)
        if "metal" in a:
            poner_valor(entrada(p, "Metallic"), float(a["metal"]), f"{nombre}.metal", hechos, omitidos, simular)
        if "emision" in a:
            poner_valor(entrada(p, "Emission Color", "Emission"), (*hex_lineal(a["emision"]), 1.0), f"{nombre}.emision", hechos, omitidos, simular)
        if "emision_fuerza" in a:
            poner_valor(entrada(p, "Emission Strength"), float(a["emision_fuerza"]), f"{nombre}.emision_fuerza", hechos, omitidos, simular)


def mover_a(ob, pos_mundo, simular):
    if simular:
        return
    mw = ob.matrix_world.copy()
    mw.translation = Vector(pos_mundo)
    ob.matrix_world = mw


def aplicar_luces(ajustes, simular, hechos, omitidos):
    for nombre, a in (ajustes.get("luces") or {}).items():
        ob = bpy.data.objects.get(nombre)
        if ob is None or ob.type != 'LIGHT':
            omitidos.append(f"luz «{nombre}»: no existe")
            continue
        d = ob.data
        if "energia" in a:
            if not simular:
                d.energy = float(a["energia"])
            hechos.append(f"{nombre}.energia = {a['energia']}")
        usa_temp = hasattr(d, "use_temperature")
        if "kelvin" in a and usa_temp:
            if not simular:
                d.use_temperature = True
                d.temperature = float(a["kelvin"])
                d.color = (1.0, 1.0, 1.0)
            hechos.append(f"{nombre}.temperatura = {a['kelvin']} K")
        elif "color" in a:
            if not simular:
                if usa_temp:
                    d.use_temperature = False
                d.color = hex_lineal(a["color"])
            hechos.append(f"{nombre}.color = {a['color']}")
        if "posicion" in a:
            mover_a(ob, a["posicion"], simular)
            hechos.append(f"{nombre}.posicion = {a['posicion']}")


def aplicar_camara(ajustes, simular, hechos, omitidos):
    a = ajustes.get("camara")
    if not a:
        return
    escena = bpy.context.scene
    ob = bpy.data.objects.get(a.get("objeto") or "") or escena.camera
    if ob is None or ob.type != 'CAMERA':
        omitidos.append("cámara: no existe")
        return
    if "focal_mm" in a:
        if not simular:
            ob.data.lens = float(a["focal_mm"])
        hechos.append(f"{ob.name}.focal = {a['focal_mm']} mm")
    pos = Vector(a["posicion"]) if "posicion" in a else ob.matrix_world.translation.copy()
    if "mirar_a" in a:
        rot = (Vector(a["mirar_a"]) - pos).to_track_quat('-Z', 'Y')
        if not simular:
            escala = ob.matrix_world.to_scale()
            ob.matrix_world = Matrix.LocRotScale(pos, rot, escala)
        hechos.append(f"{ob.name} mira a {a['mirar_a']}")
    if "posicion" in a:
        if "mirar_a" not in a:
            mover_a(ob, a["posicion"], simular)
        hechos.append(f"{ob.name}.posicion = {a['posicion']}")


def main():
    o = opciones()
    informe = {"ajustes": o["ajustes"], "aplicados": [], "omitidos": [], "archivado": None, "simulado": o["simular"]}
    if not os.path.exists(o["ajustes"]):
        informe["nota"] = "no hay ajustes.json: nada que aplicar"
    else:
        leer = o["ajustes"]
        if o["archivar"] and not o["simular"]:
            # mover primero y leer la copia: un guardado del visor a mitad no se pierde sin aplicar
            carpeta = os.path.join(os.path.dirname(o["ajustes"]), "visor", "ajustes_aplicados")
            os.makedirs(carpeta, exist_ok=True)
            destino = os.path.join(carpeta, "ajustes_" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".json")
            shutil.move(o["ajustes"], destino)
            informe["archivado"] = leer = destino
        with open(leer, encoding="utf-8") as f:
            ajustes = json.load(f)
        aplicar_materiales(ajustes, o["simular"], informe["aplicados"], informe["omitidos"])
        aplicar_luces(ajustes, o["simular"], informe["aplicados"], informe["omitidos"])
        aplicar_camara(ajustes, o["simular"], informe["aplicados"], informe["omitidos"])
        if o["guardar"] and not o["simular"] and informe["aplicados"]:
            if bpy.data.filepath:
                bpy.ops.wm.save_mainfile()
                informe["guardado"] = bpy.data.filepath
            else:
                informe["omitidos"].append("no se guardó: el .blend no tiene ruta")
    print("DIRECTOR_AJUSTES_INICIO")
    print(json.dumps(informe, ensure_ascii=False, indent=1))
    print("DIRECTOR_AJUSTES_FIN")
    return informe


if __name__ == "__main__":
    main()

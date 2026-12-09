"""Render de revisión para blender-director (Blender 4.2–5.x).

Renderiza la escena desde la cámara principal y tres cámaras auxiliares que se
encuadran solas (frente, ¾ y cenital), y las junta en una hoja 2×2:

    ┌──────────────┬──────────────┐
    │  principal   │    frente    │
    ├──────────────┼──────────────┤
    │      ¾       │   cenital    │
    └──────────────┴──────────────┘

Deja la escena como estaba (cámara, motor, resolución, ruta de salida) y borra
las cámaras auxiliares al acabar.

Uso con MCP (ruta absoluta):
    exec(open("/ruta/a/blender-director/scripts/render_vistas.py").read(),
         {"__name__": "__main__", "DIRECTOR_ARGS": {"salida": "/ruta/renders/revision", "motor": "eevee"}})

Sin interfaz:
    blender -b escena.blend -P render_vistas.py -- --salida /ruta/renders/revision --motor cycles

Opciones:
    salida   carpeta de salida (por defecto renders/revision junto al .blend)
    ancho    ancho de cada vista en px (800; alto = 9/16)
    motor    eevee | cycles | actual  (eevee)
    muestras muestras de render (eevee 16, cycles 32)
    vistas   lista separada por comas: principal,frente,tres_cuartos,cenital
    limpiar  1/0: borrar las cámaras auxiliares al acabar (1)

Imprime el resultado entre DIRECTOR_VISTAS_INICIO / DIRECTOR_VISTAS_FIN.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

PALABRAS_SUELO = ("suelo", "floor", "ground", "terreno", "cyclorama", "ciclorama", "fondo_curvo")
ORDEN = ("principal", "frente", "tres_cuartos", "cenital")
COLECCION = "_Director"
SEPARACION = 6


def opciones():
    o = {"salida": None, "ancho": 800, "motor": "eevee", "muestras": None,
         "vistas": ",".join(ORDEN), "limpiar": 1}
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    i = 0
    while i < len(argv):
        if argv[i].startswith("--") and i + 1 < len(argv):
            o[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            i += 1
    o.update(globals().get("DIRECTOR_ARGS", {}) or {})
    o["ancho"] = int(o["ancho"])
    o["limpiar"] = str(o["limpiar"]).lower() not in ("0", "false", "no")
    if isinstance(o["vistas"], str):
        o["vistas"] = [v.strip() for v in o["vistas"].split(",") if v.strip()]
    if not o["salida"]:
        base = os.path.dirname(bpy.data.filepath) if bpy.data.filepath else bpy.app.tempdir
        o["salida"] = os.path.join(base, "renders", "revision")
    o["salida"] = os.path.expanduser(o["salida"])
    return o


def es_suelo(ob):
    n = ob.name.lower()
    return any(p in n for p in PALABRAS_SUELO) or bool(ob.get("director_suelo", False))


def limites(escena):
    mallas = [ob for ob in escena.objects
              if ob.type == 'MESH' and ob.visible_get() and not ob.hide_render and not es_suelo(ob)]
    if not mallas:
        mallas = [ob for ob in escena.objects if ob.type == 'MESH' and ob.visible_get()]
    if not mallas:
        return None
    pts = [ob.matrix_world @ Vector(c) for ob in mallas for c in ob.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def poner_motor(escena, motor, muestras):
    if motor == "actual":
        return
    if motor == "cycles":
        escena.render.engine = 'CYCLES'
        escena.cycles.samples = int(muestras or 32)
        escena.cycles.use_denoising = True
        try:   # GPU: Metal (Mac), OptiX/CUDA (NVIDIA), HIP (AMD), oneAPI (Intel); si no, CPU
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
                    escena.cycles.device = 'GPU'
                    break
        except Exception:
            pass
        return
    for nombre in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
        try:
            escena.render.engine = nombre
            break
        except TypeError:
            continue
    try:
        escena.eevee.taa_render_samples = int(muestras or 16)
    except Exception:
        pass


def camara_auxiliar(escena, col, nombre, pos, objetivo=None, cenital=False):
    datos = bpy.data.cameras.get(nombre) or bpy.data.cameras.new(nombre)
    datos.lens = 50
    datos.sensor_fit = 'AUTO'
    datos.sensor_width = 36
    datos.clip_start = 0.01
    datos.clip_end = 10000
    datos.dof.use_dof = False
    ob = bpy.data.objects.get(nombre)
    if ob is None:
        ob = bpy.data.objects.new(nombre, datos)
        col.objects.link(ob)
    ob.location = pos
    if cenital:
        ob.rotation_euler = (0.0, 0.0, 0.0)
    else:
        ob.rotation_euler = (Vector(objetivo) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    return ob


def hoja(rutas, ancho, alto, destino):
    import numpy as np
    W, H, g = ancho, alto, SEPARACION
    lienzo = np.full((2 * H + g, 2 * W + g, 4), 0.12, dtype=np.float32)
    lienzo[..., 3] = 1.0
    # filas en orden de Blender: la 0 es la de abajo
    sitios = {"principal": (H + g, 0), "frente": (H + g, W + g), "tres_cuartos": (0, 0), "cenital": (0, W + g)}
    cargadas = []
    for vista, (fila, colu) in sitios.items():
        ruta = rutas.get(vista)
        if not ruta or not os.path.exists(ruta):
            continue
        img = bpy.data.images.load(ruta, check_existing=False)
        cargadas.append(img)
        w, h = img.size
        if (w, h) != (W, H):
            continue
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        lienzo[fila:fila + H, colu:colu + W, :] = px.reshape(h, w, 4)
    salida = bpy.data.images.new("DIR_hoja", 2 * W + g, 2 * H + g, alpha=False)
    salida.pixels.foreach_set(lienzo.ravel())
    salida.filepath_raw = destino
    salida.file_format = 'PNG'
    salida.save()
    for img in cargadas + [salida]:
        bpy.data.images.remove(img)
    return destino


def main():
    o = opciones()
    escena = bpy.context.scene
    r = escena.render
    os.makedirs(o["salida"], exist_ok=True)

    caja = limites(escena)
    if caja is None:
        print("DIRECTOR_VISTAS_INICIO")
        print(json.dumps({"error": "no hay mallas visibles en la escena"}, ensure_ascii=False))
        print("DIRECTOR_VISTAS_FIN")
        return

    guardado = {
        "camara": escena.camera, "motor": r.engine, "x": r.resolution_x, "y": r.resolution_y,
        "pct": r.resolution_percentage, "ruta": r.filepath, "formato": r.image_settings.file_format,
    }
    try:
        guardado["eevee_muestras"] = escena.eevee.taa_render_samples
    except Exception:
        pass
    try:
        guardado["cycles_muestras"] = escena.cycles.samples
    except Exception:
        pass

    mn, mx = caja
    centro = (mn + mx) / 2
    radio = max((mx - mn).length / 2, 0.05)
    ancho = o["ancho"]
    alto = int(round(ancho * 9 / 16))
    fov_v = 2 * math.atan((36 * alto / ancho) / 2 / 50)
    distancia = radio / math.sin(fov_v / 2) * 1.08

    col = bpy.data.collections.get(COLECCION)
    if col is None:
        col = bpy.data.collections.new(COLECCION)
        escena.collection.children.link(col)

    camaras = {}
    principal = escena.camera
    if "principal" in o["vistas"] and principal is not None and not principal.name.startswith("DIR_"):
        camaras["principal"] = principal

    def dir_(x, y, z):
        v = Vector((x, y, z))
        v.normalize()
        return v

    if "frente" in o["vistas"]:
        camaras["frente"] = camara_auxiliar(escena, col, "DIR_Frente",
                                            centro + dir_(0, -1, 0.18) * distancia, centro)
    if "tres_cuartos" in o["vistas"]:
        camaras["tres_cuartos"] = camara_auxiliar(escena, col, "DIR_TresCuartos",
                                                  centro + dir_(0.75, -1, 0.65) * distancia, centro)
    if "cenital" in o["vistas"]:
        camaras["cenital"] = camara_auxiliar(escena, col, "DIR_Cenital",
                                             centro + Vector((0, 0, distancia)), cenital=True)

    rutas = {}
    try:
        poner_motor(escena, o["motor"], o["muestras"])
        r.resolution_x, r.resolution_y, r.resolution_percentage = ancho, alto, 100
        r.image_settings.file_format = 'PNG'
        for vista in ORDEN:
            cam = camaras.get(vista)
            if cam is None:
                continue
            escena.camera = cam
            ruta = os.path.join(o["salida"], f"{vista}.png")
            r.filepath = ruta
            bpy.ops.render.render(write_still=True)
            rutas[vista] = ruta
        ruta_hoja = hoja(rutas, ancho, alto, os.path.join(o["salida"], "hoja.png"))
    finally:
        escena.camera = guardado["camara"]
        r.engine = guardado["motor"]
        r.resolution_x, r.resolution_y, r.resolution_percentage = guardado["x"], guardado["y"], guardado["pct"]
        r.filepath = guardado["ruta"]
        r.image_settings.file_format = guardado["formato"]
        if "eevee_muestras" in guardado:
            try:
                escena.eevee.taa_render_samples = guardado["eevee_muestras"]
            except Exception:
                pass
        if "cycles_muestras" in guardado:
            try:
                escena.cycles.samples = guardado["cycles_muestras"]
            except Exception:
                pass
        if o["limpiar"]:
            for nombre in ("DIR_Frente", "DIR_TresCuartos", "DIR_Cenital"):
                ob = bpy.data.objects.get(nombre)
                if ob:
                    bpy.data.objects.remove(ob, do_unlink=True)
                cam = bpy.data.cameras.get(nombre)
                if cam and cam.users == 0:
                    bpy.data.cameras.remove(cam)
            c = bpy.data.collections.get(COLECCION)
            if c and len(c.all_objects) == 0:
                bpy.data.collections.remove(c)

    resultado = {
        "hoja": ruta_hoja,
        "vistas": rutas,
        "sin_camara_principal": "principal" in o["vistas"] and "principal" not in camaras,
        "motor": o["motor"],
        "tamano_vista": [ancho, alto],
        "encuadre": {"centro": [round(c, 3) for c in centro], "radio_m": round(radio, 3)},
    }
    print("DIRECTOR_VISTAS_INICIO")
    print(json.dumps(resultado, ensure_ascii=False, indent=1))
    print("DIRECTOR_VISTAS_FIN")
    return resultado


if __name__ == "__main__":
    main()

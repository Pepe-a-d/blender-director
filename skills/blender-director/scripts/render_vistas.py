"""Render de revisión para blender-director (Blender 4.2–5.x).

Renderiza la escena desde la cámara principal y tres cámaras auxiliares que se
encuadran solas (frente, ¾ y cenital), y las junta en una hoja 2×2:

    ┌──────────────┬──────────────┐
    │  principal   │    frente    │
    ├──────────────┼──────────────┤
    │      ¾       │   cenital    │
    └──────────────┴──────────────┘

La vista principal se renderiza con el formato de la cámara de la escena (4:5, 1:1…)
y se centra en su celda. En las auxiliares se ocultan el techo y los muros que tapan
(por nombre: Techo_, Pared_, Muro_, Wall_…), como en una maqueta. Mide la exposición
del render principal (blancos quemados, negros aplastados).

Modo final (final=1): solo la cámara principal, a la resolución y con el motor de la
escena, en renders/final/<nombre>.png. Es el render que se entrega.

Deja la escena como estaba (cámara, motor, resolución, ruta de salida, material de
anulación, preferencias de Cycles) y borra las cámaras auxiliares al acabar.

Uso con MCP (ruta absoluta):
    exec(open(r"/ruta/a/blender-director/scripts/render_vistas.py", encoding="utf-8").read(),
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
    clay     1/0: todo con un material gris mate, para juzgar formas (fase 2) (0)
    cortar   1/0: ocultar techo y muros que tapan en las vistas auxiliares (1)
    final    1/0: render final (ver arriba) (0)
    nombre   nombre del archivo en modo final (final)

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
    o = {"salida": None, "ancho": 800, "motor": None, "muestras": None,
         "vistas": ",".join(ORDEN), "limpiar": 1, "clay": 0, "cortar": 1, "final": 0, "nombre": "final"}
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
    for k in ("limpiar", "clay", "cortar", "final"):
        o[k] = str(o[k]).lower() not in ("0", "false", "no")
    if isinstance(o["vistas"], str):
        o["vistas"] = [v.strip() for v in o["vistas"].split(",") if v.strip()]
    if o["final"]:
        o["vistas"] = ["principal"]
    o["motor"] = o["motor"] or ("actual" if o["final"] else "eevee")
    if not o["salida"]:
        base = os.path.dirname(bpy.data.filepath) if bpy.data.filepath else bpy.app.tempdir
        if os.path.basename(base) == "versiones":   # los .blend viven en <proyecto>/versiones
            base = os.path.dirname(base)
        o["salida"] = os.path.join(base, "renders", "final" if o["final"] else "revision")
    o["salida"] = os.path.expanduser(o["salida"])
    return o


ARQ_TAPA = ("techo", "ceiling", "pared", "muro", "wall", "exterior")


def es_tapa(ob):
    n = ob.name.lower()
    return any(n.startswith(p) for p in ARQ_TAPA) or bool(ob.get("director_tapa", False))


def es_suelo(ob):
    n = ob.name.lower()
    return any(p in n for p in PALABRAS_SUELO) or bool(ob.get("director_suelo", False))


def limites(escena):
    mallas = [ob for ob in escena.objects
              if ob.type == 'MESH' and ob.visible_get() and not ob.hide_render and not es_suelo(ob) and not es_tapa(ob)]
    if not mallas:
        mallas = [ob for ob in escena.objects if ob.type == 'MESH' and ob.visible_get()]
    if not mallas:
        return None
    pts = [ob.matrix_world @ Vector(c) for ob in mallas for c in ob.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def preferencias_cycles():
    try:
        return bpy.context.preferences.addons['cycles'].preferences
    except Exception:
        return None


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


def exposicion(ruta):
    """Reparto de luces y sombras del render (valores ya con la gestión de color, 0–1)."""
    import numpy as np
    img = bpy.data.images.load(ruta, check_existing=False)
    try:
        w, h = img.size
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(-1, 4)
        y = 0.2126 * px[:, 0] + 0.7152 * px[:, 1] + 0.0722 * px[:, 2]
        datos = {"quemados_pct": round(float((px[:, :3].max(axis=1) >= 0.99).mean() * 100), 2),
                 "negros_pct": round(float((y <= 0.02).mean() * 100), 2),
                 "media": round(float(y.mean()), 3),
                 "p5": round(float(np.percentile(y, 5)), 3), "p95": round(float(np.percentile(y, 95)), 3)}
    finally:
        bpy.data.images.remove(img)
    notas = []
    if datos["quemados_pct"] > 2:
        notas.append("más del 2 % quemado: baja la exposición o la luz principal")
    if datos["negros_pct"] > 8:
        notas.append("más del 8 % casi negro: sube el relleno o el mundo")
    if datos["p95"] - datos["p5"] < 0.35:
        notas.append("poco contraste: la imagen se ve plana")
    datos["notas"] = notas
    return datos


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
        if w > W or h > H:
            continue
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        f0, c0 = fila + (H - h) // 2, colu + (W - w) // 2   # centrada (la principal puede no ser 16:9)
        lienzo[f0:f0 + h, c0:c0 + w, :] = px.reshape(h, w, 4)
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
        "anulacion": bpy.context.view_layer.material_override,
    }
    prefs = preferencias_cycles()
    if prefs is not None:
        guardado["cycles_dispositivo"] = prefs.compute_device_type
        guardado["cycles_usar"] = {d.id: d.use for d in prefs.devices} if hasattr(prefs, "devices") else {}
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
    # la principal, con el formato de la escena encajado en la celda
    aspecto = (guardado["x"] * r.pixel_aspect_x) / max(1, guardado["y"] * r.pixel_aspect_y)
    if aspecto >= ancho / alto:
        tam_principal = (ancho, max(1, int(round(ancho / aspecto))))
    else:
        tam_principal = (max(1, int(round(alto * aspecto))), alto)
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
    ruta_hoja = None
    ocultos = []
    try:
        poner_motor(escena, o["motor"], o["muestras"])
        r.image_settings.file_format = 'PNG'
        if o["clay"]:
            clay = bpy.data.materials.get("DIR_Clay") or bpy.data.materials.new("DIR_Clay")
            clay.diffuse_color = (0.6, 0.6, 0.6, 1.0)
            try:
                clay.use_nodes = True
                p = next(n for n in clay.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
                p.inputs["Base Color"].default_value = (0.6, 0.6, 0.6, 1.0)
                p.inputs["Roughness"].default_value = 0.65
            except Exception:
                pass
            bpy.context.view_layer.material_override = clay
        tapas = [ob for ob in escena.objects if ob.type == 'MESH' and es_tapa(ob) and not ob.hide_render] if o["cortar"] else []
        for vista in ORDEN:
            cam = camaras.get(vista)
            if cam is None:
                continue
            if o["final"]:
                r.resolution_x, r.resolution_y, r.resolution_percentage = guardado["x"], guardado["y"], guardado["pct"]
            elif vista == "principal":
                r.resolution_x, r.resolution_y, r.resolution_percentage = *tam_principal, 100
            else:
                r.resolution_x, r.resolution_y, r.resolution_percentage = ancho, alto, 100
            # maqueta: en las auxiliares, fuera el techo y los muros entre la cámara y el centro
            for ob in ocultos:
                ob.hide_render = False
            ocultos = []
            if vista != "principal":
                hacia = cam.matrix_world.translation - centro
                for ob in tapas:
                    c = sum((ob.matrix_world @ Vector(v) for v in ob.bound_box), Vector()) / 8
                    techo = ob.name.lower().startswith(("techo", "ceiling"))
                    lado = Vector((c.x - centro.x, c.y - centro.y, 0)).dot(Vector((hacia.x, hacia.y, 0)).normalized()) > radio * 0.25
                    if techo or lado or ob.name.lower().startswith("exterior"):
                        ob.hide_render = True
                        ocultos.append(ob)
            escena.camera = cam
            ruta = os.path.join(o["salida"], (o["nombre"] if o["final"] else vista) + ".png")
            r.filepath = ruta
            bpy.ops.render.render(write_still=True)
            rutas[vista] = ruta
        if not o["final"]:
            ruta_hoja = hoja(rutas, ancho, alto, os.path.join(o["salida"], "hoja.png"))
    finally:
        for ob in ocultos:
            ob.hide_render = False
        bpy.context.view_layer.material_override = guardado["anulacion"]
        if prefs is not None and "cycles_dispositivo" in guardado:
            try:
                prefs.compute_device_type = guardado["cycles_dispositivo"]
                for d in getattr(prefs, "devices", []):
                    if d.id in guardado["cycles_usar"]:
                        d.use = guardado["cycles_usar"][d.id]
            except Exception:
                pass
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
        "final": o["final"],
        "clay": o["clay"],
        "tamano_vista": [ancho, alto],
        "tamano_principal": [guardado["x"], guardado["y"]] if o["final"] else list(tam_principal),
        "exposicion_principal": exposicion(rutas["principal"]) if rutas.get("principal") else None,
        "encuadre": {"centro": [round(c, 3) for c in centro], "radio_m": round(radio, 3)},
    }
    if o["final"] and not rutas:
        resultado["error"] = "modo final sin cámara principal en la escena"
    try:   # para el crítico, junto a la hoja
        with open(os.path.join(o["salida"], "vistas.json"), "w", encoding="utf-8") as f:
            json.dump(resultado, f, ensure_ascii=False, indent=1)
    except OSError:
        pass
    print("DIRECTOR_VISTAS_INICIO")
    print(json.dumps(resultado, ensure_ascii=False, indent=1))
    print("DIRECTOR_VISTAS_FIN")
    return resultado


if __name__ == "__main__":
    main()

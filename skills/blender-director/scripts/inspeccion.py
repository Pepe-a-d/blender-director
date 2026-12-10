"""Inspección de escena para blender-director (Blender 4.2–5.x).

Mide lo que el ojo pasa por alto: objetos que flotan, se hunden o se atraviesan, escala
sin aplicar, materiales y nombres por defecto, albedo y saturación imposibles, texturas
que faltan o sin UV, proporción entre luces, polígonos, cámara, color, el encuadre
(cuánto ocupa el protagonista, si cae en un tercio, qué queda cortado por el borde) y,
si hay plan.json, si las medidas reales coinciden con las del plan.

Uso con MCP (ruta absoluta):
    exec(open(r"/ruta/a/blender-director/scripts/inspeccion.py", encoding="utf-8").read(),
         {"__name__": "__main__", "DIRECTOR_ARGS": {"salida": "/ruta/renders/revision"}})

Sin interfaz:
    blender -b escena.blend -P inspeccion.py -- --salida /ruta/renders/revision

Opciones: salida (carpeta donde escribir inspeccion.json), hueco (m, por defecto 0.005),
plan (ruta a plan.json; si no se da, se busca junto al .blend, en la carpeta de encima
y dos carpetas por encima de «salida»).

plan.json (lo escribe Claude en la fase 2 del skill, junto a PLAN.md):
    {"protagonista": "Taza", "tolerancia": 0.1,
     "objetos": {"Mesa": {"medidas_m": [1.4, 0.8, 0.75]},
                 "Silla": {"medidas_m": [0.46, 0.5, null], "girable": true, "tolerancia": 0.15}}}
medidas_m en metros (X, Y, Z de Blender; null = no comprobar ese eje); girable compara
ancho y fondo sin importar la orientación. Las medidas de un objeto incluyen sus hijos.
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
    o = {"salida": None, "hueco": 0.005, "plan": None}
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
    """Distancia de la base del objeto a la superficie que tiene debajo: positiva si flota,
    negativa si está hundido en ella. None si no hay nada debajo.
    Lanza 5 rayos desde ENCIMA del objeto hacia abajo (si salieran de la base, un objeto
    hundido los haría nacer dentro del apoyo y se leería como «flota»), saltándose el propio
    objeto y lo que queda en su mitad de arriba (una pantalla de lámpara, un estante)."""
    cx, cy = (mn.x + mx.x) / 2, (mn.y + mx.y) / 2
    dx, dy = (mx.x - mn.x) * 0.3, (mx.y - mn.y) * 0.3
    puntos = [(cx, cy), (cx - dx, cy - dy), (cx + dx, cy - dy), (cx - dx, cy + dy), (cx + dx, cy + dy)]
    techo_apoyo = mn.z + max(0.02, (mx.z - mn.z) * 0.5)
    mejor = None
    abajo = Vector((0, 0, -1))
    for x, y in puntos:
        origen = Vector((x, y, mx.z + 0.01))
        for _ in range(64):
            ok, loc, _n, _i, golpe, _m = escena.ray_cast(deps, origen, abajo, distance=10000.0)
            if not ok:
                break
            if (golpe is not None and golpe.name == ob.name) or loc.z > techo_apoyo:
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


# ───────────── materiales, texturas y luz ─────────────
def luminancia(c):
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def a_srgb(x):
    x = max(0.0, min(1.0, float(x)))
    return x * 12.92 if x <= 0.0031308 else 1.055 * (x ** (1 / 2.4)) - 0.055


def saturacion(c):
    s = [a_srgb(x) for x in c[:3]]
    mx, mn = max(s), min(s)
    return 0.0 if mx <= 1e-6 else (mx - mn) / mx


def entrada(nodo, *nombres):
    for n in nombres:
        if n in nodo.inputs:
            return nodo.inputs[n]
    return None


def materiales_y_texturas(mallas, errores, avisos, info):
    """Albedo y saturación fuera de lo físico, texturas que faltan e imágenes sin UV."""
    vistos = set()
    for ob in mallas:
        sin_uv = ob.data is not None and hasattr(ob.data, "uv_layers") and len(ob.data.uv_layers) == 0
        for sl in ob.material_slots:
            m = sl.material
            if not m or not m.node_tree:
                continue
            nodos = m.node_tree.nodes
            imagenes = [n for n in nodos if n.type == 'TEX_IMAGE']
            if sin_uv and any(not n.inputs["Vector"].is_linked for n in imagenes):
                errores.append({"tipo": "textura_sin_uv", "objeto": ob.name, "material": m.name,
                                "arreglo": "desplegar UV (Smart UV Project) o usar coordenadas Generated/Object"})
            if m.name in vistos:
                continue
            vistos.add(m.name)
            for n in imagenes:
                img = n.image
                if img is None:
                    errores.append({"tipo": "textura_sin_imagen", "material": m.name, "nodo": n.name})
                elif img.source == 'FILE' and not img.packed_file:
                    ruta = bpy.path.abspath(img.filepath)
                    if not os.path.exists(ruta):
                        errores.append({"tipo": "textura_no_encontrada", "material": m.name, "imagen": img.name,
                                        "ruta": img.filepath})
            p = next((n for n in nodos if n.type == 'BSDF_PRINCIPLED'), None)
            if p is None:
                continue
            base, metal = entrada(p, "Base Color"), entrada(p, "Metallic")
            if base is None or base.is_linked:
                continue
            c = list(base.default_value)[:3]
            es_metal = metal is not None and not metal.is_linked and metal.default_value > 0.5
            lum = luminancia(c)
            if not es_metal and lum < 0.03:
                avisos.append({"tipo": "albedo_muy_oscuro", "material": m.name, "albedo": r(lum),
                               "nota": "nada real baja de 0,03 (carbón): sube el color a ≥ 0,03 lineal"})
            elif not es_metal and lum > 0.85:
                avisos.append({"tipo": "albedo_muy_claro", "material": m.name, "albedo": r(lum),
                               "nota": "nada real pasa de 0,85 (nieve): el blanco de pintura ronda 0,75–0,8"})
            sat = saturacion(c)
            if sat > 0.8:
                info.append({"tipo": "muy_saturado", "material": m.name, "saturacion": r(sat, 2),
                             "nota": "≤ 80 % salvo acentos a propósito"})


def fuerza_mundo(mundo):
    if not mundo or not mundo.node_tree:
        return None
    fondo = next((n for n in mundo.node_tree.nodes if n.type == 'BACKGROUND'), None)
    s = entrada(fondo, "Strength") if fondo else None
    return r(s.default_value, 3) if s is not None and not s.is_linked else None


def centro_de(cajas, obs):
    if not obs:
        return Vector((0, 0, 0))
    mn = Vector((min(cajas[o.name][0].x for o in obs), min(cajas[o.name][0].y for o in obs), min(cajas[o.name][0].z for o in obs)))
    mx = Vector((max(cajas[o.name][1].x for o in obs), max(cajas[o.name][1].y for o in obs), max(cajas[o.name][1].z for o in obs)))
    return (mn + mx) / 2


def proporcion_luces(luces, centro, avisos, info):
    """Iluminación que cada luz (no sol) da al centro de la escena, aproximada como energía/distancia².
    La guía pide principal:relleno entre 2:1 y 4:1."""
    medidas = []
    for l in luces:
        if l.data.type == 'SUN':
            continue
        d2 = max(0.25, (l.matrix_world.translation - centro).length_squared)
        medidas.append((l.data.energy / d2, l.name))
    medidas.sort(reverse=True)
    if len(medidas) < 2 or medidas[1][0] <= 0:
        return {"luces": [n for _, n in medidas]}
    ratio = medidas[0][0] / medidas[1][0]
    datos = {"principal": medidas[0][1], "relleno": medidas[1][1], "ratio": r(ratio, 2)}
    if ratio < 1.5:
        avisos.append({"tipo": "luz_plana", "ratio_principal_relleno": r(ratio, 2),
                       "nota": "principal y relleno casi iguales: baja el relleno a 1/2–1/4"})
    elif ratio > 8:
        info.append({"tipo": "relleno_muy_debil", "ratio_principal_relleno": r(ratio, 2),
                     "nota": "más de 8:1 da sombras casi negras; bien si buscas drama"})
    return datos


# ───────────── encuadre ─────────────
ARQUITECTURA = ("techo", "ceiling", "pared", "muro", "wall", "suelo", "floor", "ground", "terreno", "cyclorama",
                "ciclorama", "fondo_curvo", "ventana", "window", "puerta", "door", "rodapie", "skirting")
TERCIOS = [(x, y) for x in (1 / 3, 2 / 3) for y in (1 / 3, 2 / 3)]


def raiz_de(ob):
    while ob.parent is not None:
        ob = ob.parent
    return ob


def es_arquitectura(ob):
    n = raiz_de(ob).name.lower()
    return es_suelo(ob) or any(n.startswith(p) for p in ARQUITECTURA)


def rect_en_cuadro(escena, cam, mn, mx):
    """Rectángulo (x0, y0, x1, y1) de una caja en coordenadas del cuadro (0–1, y hacia arriba)
    y si hay esquinas detrás de la cámara. None si está entera detrás."""
    from bpy_extras.object_utils import world_to_camera_view
    pts = [world_to_camera_view(escena, cam, Vector((x, y, z)))
           for x in (mn.x, mx.x) for y in (mn.y, mx.y) for z in (mn.z, mx.z)]
    delante = [p for p in pts if p.z > 0]
    if not delante:
        return None, True
    return (min(p.x for p in delante), min(p.y for p in delante),
            max(p.x for p in delante), max(p.y for p in delante)), len(delante) < 8


def encuadre(escena, cam, mallas, cajas, plan, errores, avisos, info):
    """Qué ocupa el cuadro: protagonista (el de plan.json o el objeto raíz más grande en pantalla
    que no sea arquitectura), su tamaño, su distancia al tercio más cercano, márgenes y cortes."""
    grupos = {}
    for ob in mallas:
        grupos.setdefault(raiz_de(ob).name, []).append(ob)
    rects = {}
    for nombre, obs in grupos.items():
        mn = Vector((min(cajas[o.name][0].x for o in obs), min(cajas[o.name][0].y for o in obs), min(cajas[o.name][0].z for o in obs)))
        mx = Vector((max(cajas[o.name][1].x for o in obs), max(cajas[o.name][1].y for o in obs), max(cajas[o.name][1].z for o in obs)))
        rect, detras = rect_en_cuadro(escena, cam, mn, mx)
        if rect is None:
            continue
        x0, y0, x1, y1 = rect
        dentro = (max(0.0, min(1.0, x1)) - max(0.0, min(1.0, x0))) * (max(0.0, min(1.0, y1)) - max(0.0, min(1.0, y0)))
        if dentro <= 0:
            continue
        cortado = detras or x0 < -0.01 or y0 < -0.01 or x1 > 1.01 or y1 > 1.01
        rects[nombre] = {"rect": rect, "ocupa": dentro, "cortado": cortado,
                         "arquitectura": all(es_arquitectura(o) for o in obs)}
    candidatos = {n: v for n, v in rects.items() if not v["arquitectura"]}
    prota = (plan or {}).get("protagonista")
    if prota and prota not in rects:
        avisos.append({"tipo": "protagonista_fuera_de_cuadro", "objeto": prota,
                       "nota": "el protagonista de plan.json no se ve desde la cámara"})
        prota = None
    if not prota and candidatos:
        prota = max(candidatos, key=lambda n: candidatos[n]["ocupa"])
    resultado = {"protagonista": prota, "origen_protagonista": "plan.json" if (plan or {}).get("protagonista") == prota else "mayor en pantalla",
                 "objetos_en_cuadro": len(rects),
                 "cortados_por_el_borde": sorted(n for n, v in candidatos.items() if v["cortado"] and v["ocupa"] < 0.6)[:15]}
    if prota:
        v = rects[prota]
        x0, y0, x1, y1 = v["rect"]
        cx, cy = (max(0, x0) + min(1, x1)) / 2, (max(0, y0) + min(1, y1)) / 2
        tercio = min(math.dist((cx, cy), t) for t in TERCIOS)
        resultado.update({
            "ocupa_pct": r(v["ocupa"] * 100, 1),
            "centro_en_cuadro": [r(cx, 3), r(cy, 3)],
            "distancia_al_tercio": r(tercio, 3),
            "margenes": {"izq": r(x0, 3), "der": r(1 - x1, 3), "abajo": r(y0, 3), "arriba": r(1 - y1, 3)},
        })
        if v["cortado"]:
            avisos.append({"tipo": "protagonista_cortado", "objeto": prota, "nota": "el borde del cuadro lo corta"})
        if v["ocupa"] < 0.05:
            avisos.append({"tipo": "protagonista_pequeno", "objeto": prota, "ocupa_pct": r(v["ocupa"] * 100, 1),
                           "nota": "ocupa menos del 5 % del cuadro: acerca la cámara o sube la focal"})
        elif v["ocupa"] > 0.8:
            info.append({"tipo": "protagonista_llena_el_cuadro", "objeto": prota, "ocupa_pct": r(v["ocupa"] * 100, 1)})
        if abs(cx - 0.5) < 0.05 and abs(cy - 0.5) < 0.05:
            info.append({"tipo": "protagonista_centrado", "objeto": prota,
                         "nota": "bien si buscas simetría; si no, llévalo a un tercio"})
        elif tercio > 0.12:
            info.append({"tipo": "protagonista_lejos_de_los_tercios", "objeto": prota, "distancia": r(tercio, 3)})
        if min(x0, 1 - x1, y0, 1 - y1) < 0.02 and not v["cortado"]:
            info.append({"tipo": "protagonista_pegado_al_borde", "objeto": prota})
    return resultado


# ───────────── plan.json ─────────────
def buscar_plan(o):
    candidatos = []
    if o.get("plan"):
        candidatos.append(os.path.expanduser(o["plan"]))
    if bpy.data.filepath:
        d = os.path.dirname(bpy.data.filepath)
        candidatos += [os.path.join(d, "plan.json"), os.path.join(os.path.dirname(d), "plan.json")]
    if o.get("salida"):
        candidatos.append(os.path.join(os.path.expanduser(o["salida"]), os.pardir, os.pardir, "plan.json"))
    for c in candidatos:
        if os.path.isfile(c):
            with open(c, encoding="utf-8") as f:
                return json.load(f), os.path.normpath(c)
    return None, None


def medidas_de(nombre):
    ob = bpy.data.objects.get(nombre)
    if ob is None:
        return None
    obs = [x for x in [ob, *ob.children_recursive] if x.type == 'MESH' and not x.hide_render]
    if not obs:
        return None
    cajas = [caja_mundo(x) for x in obs]
    mn = Vector((min(c[0].x for c in cajas), min(c[0].y for c in cajas), min(c[0].z for c in cajas)))
    mx = Vector((max(c[1].x for c in cajas), max(c[1].y for c in cajas), max(c[1].z for c in cajas)))
    return list(mx - mn)


def comparar_plan(plan, ruta, errores, avisos):
    tol_global = float(plan.get("tolerancia", 0.1))
    revisados = 0
    for nombre, esp in (plan.get("objetos") or {}).items():
        quiere = esp.get("medidas_m")
        if not quiere:
            continue
        real = medidas_de(nombre)
        if real is None:
            avisos.append({"tipo": "falta_en_escena", "objeto": nombre, "nota": "está en plan.json pero no en la escena"})
            continue
        revisados += 1
        tol = float(esp.get("tolerancia", tol_global))
        pares = list(zip("XYZ", quiere, real))
        if esp.get("girable") and quiere[0] is not None and quiere[1] is not None:
            q = sorted(quiere[:2]); rr = sorted(real[:2])
            pares = [("ancho", q[0], rr[0]), ("largo", q[1], rr[1]), ("Z", quiere[2], real[2])]
        for eje, q, rr in pares:
            if q is None or q <= 0:
                continue
            desvio = (rr - q) / q
            if abs(desvio) > tol:
                errores.append({"tipo": "medida_fuera_de_plan", "objeto": nombre, "eje": eje, "plan_m": r(q),
                                "real_m": r(rr), "desvio_pct": r(desvio * 100, 1),
                                "arreglo": f"escalar {eje} ×{r(q / rr if rr else 0, 3)} o rehacer con la medida del plan"})
    return {"archivo": ruta, "objetos_comprobados": revisados}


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
        sm = ob.matrix_world.to_scale()
        if ob.matrix_world.determinant() < 0:
            errores.append({"tipo": "escala_negativa", "objeto": ob.name, "escala": [r(c) for c in s],
                            "arreglo": "aplicar escala y recalcular normales"})
        elif any(abs(c - 1) > 1e-4 for c in s):
            avisos.append({"tipo": "escala_sin_aplicar", "objeto": ob.name, "escala": [r(c) for c in s],
                           "arreglo": "aplicar escala (afecta a bisel, solidify y texturas)"})
        elif any(abs(c - 1) > 1e-3 for c in sm):
            info.append({"tipo": "escala_heredada", "objeto": ob.name, "escala_mundo": [r(c) for c in sm],
                         "nota": "la pone un padre escalado (p. ej. un asset normalizado); "
                                 "el bisel y el solidify se escalan con él"})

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
                elif h < -hueco:
                    avisos.append({"tipo": "hundido", "objeto": ob.name, "profundidad_m": r(-h, 4),
                                   "arreglo": f"subir {r(-h, 4)} m"})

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

    materiales_y_texturas(mallas, errores, avisos, info)
    centro_escena = centro_de(cajas, [ob for ob in mallas if not es_suelo(ob)])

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
        "mundo_fuerza": fuerza_mundo(mundo),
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
        datos_escena["encuadre"] = encuadre(escena, cam, mallas, cajas, o.get("_plan"), errores, avisos, info)
    else:
        errores.append({"tipo": "sin_camara"})
    datos_escena["luz_relativa"] = proporcion_luces(luces, centro_escena, avisos, info)
    if o.get("_plan"):
        datos_escena["plan"] = comparar_plan(o["_plan"], o["_ruta_plan"], errores, avisos)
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
    o["_plan"], o["_ruta_plan"] = buscar_plan(o)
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

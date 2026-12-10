#!/usr/bin/env python3
"""Crea un proyecto de prueba para el visor sin necesitar Blender.

Escribe a mano (Python puro) los .glb y el escena.json con la misma forma que
genera exportar_glb.py: una mesa con taza, una silla, una lámpara y un suelo,
luces de área y de punto, y una cámara; y una biblioteca/ con 20 assets en
cuatro subcarpetas para probar la galería.

    python3 crear_proyecto_prueba.py /ruta/proyecto_prueba
"""
import json
import math
import os
import struct
import sys


# ───────────── geometría (coordenadas de Blender: Z arriba, metros) ─────────────
def caja(w, d, h, pos=(0, 0, 0)):
    x0, y0, z0 = pos[0] - w / 2, pos[1] - d / 2, pos[2]
    x1, y1, z1 = x0 + w, y0 + d, z0 + h
    caras = [  # (normal, 4 vértices en sentido antihorario visto desde fuera)
        ((0, 0, 1), [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]),
        ((0, 0, -1), [(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)]),
        ((0, -1, 0), [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)]),
        ((0, 1, 0), [(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)]),
        ((1, 0, 0), [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)]),
        ((-1, 0, 0), [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)]),
    ]
    v, n, i = [], [], []
    for normal, quad in caras:
        b = len(v)
        v += quad
        n += [normal] * 4
        i += [b, b + 1, b + 2, b, b + 2, b + 3]
    return v, n, i


def cilindro(radio, alto, pos=(0, 0, 0), lados=32, radio_arriba=None):
    ra = radio if radio_arriba is None else radio_arriba
    cx, cy, z0 = pos
    v, n, i = [], [], []
    pendiente = (radio - ra) / alto
    for k in range(lados + 1):
        a = 2 * math.pi * k / lados
        c, s = math.cos(a), math.sin(a)
        largo = math.sqrt(1 + pendiente ** 2)
        nn = (c / largo, s / largo, pendiente / largo)
        v += [(cx + c * radio, cy + s * radio, z0), (cx + c * ra, cy + s * ra, z0 + alto)]
        n += [nn, nn]
    for k in range(lados):
        a, b = 2 * k, 2 * k + 2
        i += [a, b, a + 1, a + 1, b, b + 1]
    for arriba in (False, True):
        z = z0 + alto if arriba else z0
        rr = ra if arriba else radio
        normal = (0, 0, 1) if arriba else (0, 0, -1)
        centro = len(v)
        v.append((cx, cy, z)); n.append(normal)
        for k in range(lados + 1):
            a = 2 * math.pi * k / lados
            v.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr, z)); n.append(normal)
        for k in range(lados):
            p, q = centro + 1 + k, centro + 2 + k
            i += [centro, p, q] if arriba else [centro, q, p]
    return v, n, i


def b2g(p):  # Blender (Z arriba) → glTF (Y arriba)
    return (p[0], p[2], -p[1])


# ───────────── escritor glb mínimo ─────────────
class GLB:
    def __init__(self):
        self.bin = bytearray()
        self.g = {"asset": {"version": "2.0", "generator": "blender-director prueba"}, "scene": 0,
                  "scenes": [{"nodes": []}], "nodes": [], "meshes": [], "materials": [],
                  "accessors": [], "bufferViews": [], "buffers": [], "extensionsUsed": []}
        self.mats = {}

    def _vista(self, datos, objetivo):
        while len(self.bin) % 4:
            self.bin.append(0)
        off = len(self.bin)
        self.bin += datos
        self.g["bufferViews"].append({"buffer": 0, "byteOffset": off, "byteLength": len(datos), "target": objetivo})
        return len(self.g["bufferViews"]) - 1

    def _acc(self, vista, tipo_comp, cuenta, tipo, mn=None, mx=None):
        a = {"bufferView": vista, "componentType": tipo_comp, "count": cuenta, "type": tipo}
        if mn is not None:
            a["min"], a["max"] = mn, mx
        self.g["accessors"].append(a)
        return len(self.g["accessors"]) - 1

    def material(self, nombre, color, rug, metal=0.0, emision=None, fuerza=1.0):
        if nombre in self.mats:
            return self.mats[nombre]
        lin = [((c / 255) / 12.92 if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4) for c in bytes.fromhex(color[1:])]
        m = {"name": nombre, "pbrMetallicRoughness": {"baseColorFactor": lin + [1.0], "metallicFactor": metal, "roughnessFactor": rug}}
        if emision:
            m["emissiveFactor"] = [((c / 255) / 12.92 if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4) for c in bytes.fromhex(emision[1:])]
            m["extensions"] = {"KHR_materials_emissive_strength": {"emissiveStrength": fuerza}}
            if "KHR_materials_emissive_strength" not in self.g["extensionsUsed"]:
                self.g["extensionsUsed"].append("KHR_materials_emissive_strength")
        self.g["materials"].append(m)
        self.mats[nombre] = len(self.g["materials"]) - 1
        return self.mats[nombre]

    def malla(self, nombre, geo, mat):
        v, n, i = geo
        vg = [b2g(p) for p in v]
        ng = [b2g(p) for p in n]
        pv = self._vista(b"".join(struct.pack("<3f", *p) for p in vg), 34962)
        nv = self._vista(b"".join(struct.pack("<3f", *p) for p in ng), 34962)
        iv = self._vista(b"".join(struct.pack("<I", k) for k in i), 34963)
        mn = [min(p[k] for p in vg) for k in range(3)]
        mx = [max(p[k] for p in vg) for k in range(3)]
        prim = {"attributes": {"POSITION": self._acc(pv, 5126, len(vg), "VEC3", mn, mx),
                               "NORMAL": self._acc(nv, 5126, len(ng), "VEC3")},
                "indices": self._acc(iv, 5125, len(i), "SCALAR"), "material": mat}
        self.g["meshes"].append({"name": nombre, "primitives": [prim]})
        return len(self.g["meshes"]) - 1

    def nodo(self, nodo, padre=None):
        self.g["nodes"].append(nodo)
        idx = len(self.g["nodes"]) - 1
        if padre is None:
            self.g["scenes"][0]["nodes"].append(idx)
        else:
            self.g["nodes"][padre].setdefault("children", []).append(idx)
        return idx

    def camara(self, nombre, pos_b, mira_b, focal_mm, aspecto):
        sensor_v = 36 / aspecto
        yfov = 2 * math.atan(sensor_v / 2 / focal_mm)
        self.g.setdefault("cameras", []).append({"type": "perspective", "name": nombre,
            "perspective": {"yfov": yfov, "aspectRatio": aspecto, "znear": 0.05, "zfar": 200}})
        p, t = b2g(pos_b), b2g(mira_b)
        z = [p[k] - t[k] for k in range(3)]
        lz = math.sqrt(sum(c * c for c in z)); z = [c / lz for c in z]
        up = (0, 1, 0)
        x = [up[1] * z[2] - up[2] * z[1], up[2] * z[0] - up[0] * z[2], up[0] * z[1] - up[1] * z[0]]
        lx = math.sqrt(sum(c * c for c in x)); x = [c / lx for c in x]
        y = [z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]]
        m00, m01, m02 = x[0], y[0], z[0]
        m10, m11, m12 = x[1], y[1], z[1]
        m20, m21, m22 = x[2], y[2], z[2]
        tr = m00 + m11 + m22
        if tr > 0:
            s = 0.5 / math.sqrt(tr + 1); q = [(m21 - m12) * s, (m02 - m20) * s, (m10 - m01) * s, 0.25 / s]
        elif m00 > m11 and m00 > m22:
            s = 2 * math.sqrt(1 + m00 - m11 - m22); q = [0.25 * s, (m01 + m10) / s, (m02 + m20) / s, (m21 - m12) / s]
        elif m11 > m22:
            s = 2 * math.sqrt(1 + m11 - m00 - m22); q = [(m01 + m10) / s, 0.25 * s, (m12 + m21) / s, (m02 - m20) / s]
        else:
            s = 2 * math.sqrt(1 + m22 - m00 - m11); q = [(m02 + m20) / s, (m12 + m21) / s, 0.25 * s, (m10 - m01) / s]
        self.nodo({"name": nombre, "camera": len(self.g["cameras"]) - 1, "translation": list(p), "rotation": q})

    def guardar(self, ruta):
        while len(self.bin) % 4:
            self.bin.append(0)
        self.g["buffers"] = [{"byteLength": len(self.bin)}]
        if not self.g["extensionsUsed"]:
            del self.g["extensionsUsed"]
        j = json.dumps(self.g, separators=(",", ":")).encode()
        j += b" " * ((4 - len(j) % 4) % 4)
        total = 12 + 8 + len(j) + 8 + len(self.bin)
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "wb") as f:
            f.write(struct.pack("<III", 0x46546C67, 2, total))
            f.write(struct.pack("<II", len(j), 0x4E4F534A)); f.write(j)
            f.write(struct.pack("<II", len(self.bin), 0x004E4942)); f.write(self.bin)


# ───────────── la escena ─────────────
MATS = {
    "Madera_Roble": ("#8a5a35", 0.55, 0.0, None),
    "Ceramica_Blanca": ("#e9e4dc", 0.12, 0.0, None),
    "Plastico_Rojo": ("#b8322a", 0.4, 0.0, None),
    "Metal_Negro": ("#2a2a2c", 0.35, 1.0, None),
    "Bombilla": ("#fff2d6", 0.3, 0.0, "#ffd9a0"),
    "Suelo_Hormigon": ("#8d8a85", 0.9, 0.0, None),
}

OBJETOS = {  # nombre: [(subnombre, geometría, material)]
    "Suelo": [("Suelo", caja(4, 4, 0.02, (0, 0, -0.02)), "Suelo_Hormigon")],
    "Mesa": [("Mesa_Tablero", caja(1.4, 0.8, 0.04, (0, 0, 0.71)), "Madera_Roble")]
            + [(f"Mesa_Pata_{k + 1}", caja(0.05, 0.05, 0.71, (sx * 0.62, sy * 0.33, 0)), "Madera_Roble")
               for k, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)])],
    "Taza": [("Taza", cilindro(0.04, 0.095, (0.25, -0.1, 0.75), radio_arriba=0.045), "Ceramica_Blanca")],
    "Silla": [("Silla_Asiento", caja(0.44, 0.44, 0.04, (0, -0.75, 0.42)), "Plastico_Rojo"),
              ("Silla_Respaldo", caja(0.44, 0.03, 0.42, (0, -0.95, 0.46)), "Plastico_Rojo")]
             + [(f"Silla_Pata_{k + 1}", cilindro(0.012, 0.42, (sx * 0.19, -0.75 + sy * 0.19, 0), lados=12), "Metal_Negro")
                for k, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)])],
    "Lampara": [("Lampara_Base", cilindro(0.07, 0.02, (-0.45, 0.15, 0.75)), "Metal_Negro"),
                ("Lampara_Brazo", cilindro(0.008, 0.38, (-0.45, 0.15, 0.77), lados=10), "Metal_Negro"),
                ("Lampara_Pantalla", cilindro(0.11, 0.12, (-0.45, 0.15, 1.08), radio_arriba=0.05), "Metal_Negro"),
                ("Lampara_Bombilla", cilindro(0.03, 0.06, (-0.45, 0.15, 1.02)), "Bombilla")],
}


# ───────────── biblioteca de assets (para probar la galería con muchos archivos) ─────────────
MATS.update({
    "Madera_Nogal": ("#5b3a24", 0.5, 0.0, None), "Madera_Clara": ("#c9a27a", 0.6, 0.0, None),
    "Tela_Verde": ("#4f7a5a", 0.95, 0.0, None), "Tela_Azul": ("#3d5a8a", 0.9, 0.0, None),
    "Tela_Mostaza": ("#c99a2e", 0.9, 0.0, None), "Laton": ("#c8a25a", 0.25, 1.0, None),
    "Cromo": ("#d9dde2", 0.08, 1.0, None), "Vidrio_Ambar": ("#c77a2a", 0.05, 0.0, None),
    "Ceramica_Azul": ("#2f5d8c", 0.15, 0.0, None), "Ceramica_Terracota": ("#b5653d", 0.5, 0.0, None),
    "Hoja": ("#3f7a3a", 0.6, 0.0, None), "Neon_Rosa": ("#ff4fa0", 0.4, 0.0, "#ff4fa0"),
})


def _mesa(w, d, alto, mat, pata=0.05):
    return ([("Tablero", caja(w, d, 0.04, (0, 0, alto - 0.04)), mat)]
            + [(f"Pata_{k + 1}", caja(pata, pata, alto - 0.04, (sx * (w / 2 - pata), sy * (d / 2 - pata), 0)), mat)
               for k, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)])])


def _silla(tela, metal="Metal_Negro", respaldo=0.42):
    return ([("Asiento", caja(0.46, 0.46, 0.06, (0, 0, 0.42)), tela),
             ("Respaldo", caja(0.46, 0.05, respaldo, (0, -0.21, 0.48)), tela)]
            + [(f"Pata_{k + 1}", cilindro(0.013, 0.42, (sx * 0.2, sy * 0.2, 0), lados=12), metal)
               for k, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)])])


def _sofa(tela, plazas):
    w = 0.85 * plazas + 0.3
    return [("Base", caja(w, 0.9, 0.42, (0, 0, 0.08)), tela),
            ("Respaldo", caja(w, 0.2, 0.45, (0, -0.35, 0.5)), tela),
            ("Brazo_I", caja(0.15, 0.9, 0.25, (-w / 2 + 0.075, 0, 0.5)), tela),
            ("Brazo_D", caja(0.15, 0.9, 0.25, (w / 2 - 0.075, 0, 0.5)), tela),
            ("Patas", caja(w - 0.1, 0.8, 0.08, (0, 0, 0)), "Madera_Nogal")]


def _estanteria(baldas, mat):
    p = [("Lateral_I", caja(0.03, 0.32, 1.8, (-0.4, 0, 0)), mat), ("Lateral_D", caja(0.03, 0.32, 1.8, (0.4, 0, 0)), mat)]
    return p + [(f"Balda_{k + 1}", caja(0.8, 0.32, 0.025, (0, 0, k * 1.77 / (baldas - 1))), mat) for k in range(baldas)]


def _lampara(pantalla, alto, base="Laton"):
    return [("Base", cilindro(0.12, 0.025, (0, 0, 0)), base),
            ("Barra", cilindro(0.01, alto, (0, 0, 0.025), lados=10), base),
            ("Pantalla", cilindro(0.2, 0.25, (0, 0, alto - 0.1), radio_arriba=0.12), pantalla),
            ("Bombilla", cilindro(0.04, 0.07, (0, 0, alto - 0.08)), "Bombilla")]


BIBLIOTECA = {  # carpeta/nombre: partes
    "muebles/mesa_comedor": _mesa(1.8, 0.9, 0.75, "Madera_Roble"),
    "muebles/mesa_centro": _mesa(1.0, 0.6, 0.42, "Madera_Nogal", 0.06),
    "muebles/mesa_auxiliar": _mesa(0.45, 0.45, 0.55, "Madera_Clara", 0.035),
    "muebles/escritorio": _mesa(1.4, 0.7, 0.75, "Madera_Clara"),
    "muebles/silla_verde": _silla("Tela_Verde"),
    "muebles/silla_azul": _silla("Tela_Azul", "Cromo"),
    "muebles/taburete": [("Asiento", cilindro(0.18, 0.05, (0, 0, 0.7)), "Madera_Roble")]
                        + [(f"Pata_{k}", cilindro(0.015, 0.7, (0.12 * math.cos(k * 2.09), 0.12 * math.sin(k * 2.09), 0), lados=10), "Metal_Negro") for k in range(3)],
    "muebles/sofa_dos_plazas": _sofa("Tela_Mostaza", 2),
    "muebles/sofa_tres_plazas": _sofa("Tela_Azul", 3),
    "muebles/estanteria_baja": _estanteria(3, "Madera_Nogal"),
    "muebles/estanteria_alta": _estanteria(6, "Madera_Clara"),
    "vajilla/taza": [("Taza", cilindro(0.04, 0.095, radio_arriba=0.045), "Ceramica_Blanca")],
    "vajilla/vaso": [("Vaso", cilindro(0.035, 0.12, radio_arriba=0.04), "Vidrio_Ambar")],
    "vajilla/jarron_azul": [("Cuerpo", cilindro(0.09, 0.22, radio_arriba=0.05), "Ceramica_Azul"),
                            ("Cuello", cilindro(0.05, 0.08, (0, 0, 0.22), radio_arriba=0.07), "Ceramica_Azul")],
    "vajilla/maceta": [("Maceta", cilindro(0.12, 0.2, radio_arriba=0.16), "Ceramica_Terracota"),
                       ("Planta", cilindro(0.16, 0.35, (0, 0, 0.2), radio_arriba=0.02, lados=7), "Hoja")],
    "vajilla/plato": [("Plato", cilindro(0.13, 0.02, radio_arriba=0.14), "Ceramica_Blanca")],
    "iluminacion/lampara_pie": _lampara("Tela_Mostaza", 1.6),
    "iluminacion/lampara_mesa": _lampara("Ceramica_Blanca", 0.5, "Metal_Negro"),
    "iluminacion/flexo": [("Base", cilindro(0.08, 0.02, (0, 0, 0)), "Cromo"),
                          ("Brazo", caja(0.02, 0.02, 0.45, (0, 0, 0.02)), "Cromo"),
                          ("Cabeza", cilindro(0.07, 0.1, (0, 0.05, 0.42), radio_arriba=0.03), "Cromo")],
    "iluminacion/neon": [("Tubo", caja(0.8, 0.04, 0.04, (0, 0, 0.3)), "Neon_Rosa"),
                         ("Soporte", caja(0.85, 0.02, 0.2, (0, -0.04, 0.22)), "Metal_Negro")],
}


def escribir_partes(ruta, nombre, partes):
    g = GLB()
    raiz = g.nodo({"name": nombre})
    for sub, geo, mat in partes:
        mi = g.material(mat, *MATS[mat][:3], MATS[mat][3])
        g.nodo({"name": f"{nombre}_{sub}", "mesh": g.malla(f"{nombre}_{sub}", geo, mi)}, raiz)
    g.guardar(ruta)


def escribir(ruta, nombres, con_camara, gris=False):
    g = GLB()
    for nombre in nombres:
        partes = OBJETOS[nombre]
        if len(partes) == 1:
            sub, geo, mat = partes[0]
            mi = g.material(*(("Blockout", "#9a9a9a", 0.6) if gris else (mat, *MATS[mat][:3], MATS[mat][3])))
            g.nodo({"name": nombre, "mesh": g.malla(sub, geo, mi)})
        else:
            raiz = g.nodo({"name": nombre})
            for sub, geo, mat in partes:
                mi = g.material(*(("Blockout", "#9a9a9a", 0.6) if gris else (mat, *MATS[mat][:3], MATS[mat][3])))
                g.nodo({"name": sub, "mesh": g.malla(sub, geo, mi)}, raiz)
    if con_camara:
        g.camara("Camara_Principal", (2.2, -2.6, 1.55), (0, 0, 0.6), 40, 16 / 9)
    g.guardar(ruta)


def main():
    proyecto = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "proyecto_prueba")
    visor = os.path.join(proyecto, "visor")
    todos = list(OBJETOS)
    escribir(os.path.join(visor, "escena.glb"), todos, True)
    for n in todos:
        escribir(os.path.join(visor, "objetos", n + ".glb"), [n], False)
    escribir(os.path.join(visor, "historial", "01_blockout.glb"), todos, True, gris=True)
    escribir(os.path.join(visor, "historial", "02_modelado.glb"), todos, True)
    info = {
        "version": 1, "blender": "(prueba sin Blender)", "archivo": None, "exportado": "prueba", "fase": "02_modelado",
        "ejes": "Blender: metros, Z arriba", "glb": "escena.glb",
        "limites": {"min": [-2, -2, -0.02], "max": [2, 2, 1.2]},
        "objetos": [s for n in todos for s, _, _ in OBJETOS[n]],
        "luces": [
            {"nombre": "Luz_Principal", "tipo": "AREA", "energia": 250, "color": "#ffd7a8", "kelvin": 4500,
             "posicion": [-1.6, -1.4, 2.2], "direccion": [0.5, 0.44, -0.75], "forma": "RECTANGLE", "tamano": 1.2, "tamano_y": 0.8},
            {"nombre": "Luz_Relleno", "tipo": "AREA", "energia": 80, "color": "#cfe0ff",
             "posicion": [2.0, -1.0, 1.2], "direccion": [-0.85, 0.42, -0.32], "forma": "SQUARE", "tamano": 1.5, "tamano_y": 1.5},
            {"nombre": "Luz_Bombilla", "tipo": "POINT", "energia": 15, "color": "#ffcf8a",
             "posicion": [-0.45, 0.15, 0.97], "direccion": [0, 0, -1]},
        ],
        "camara": {"nombre": "Camara_Principal", "posicion": [2.2, -2.6, 1.55], "direccion": [-0.6, 0.71, -0.26],
                   "arriba": [0, 0, 1], "mirar_a": [0, 0, 0.6], "focal_mm": 40, "sensor_mm": 36, "sensor_fit": "AUTO",
                   "aspecto": 1.7778, "tipo": "PERSP", "escala_orto": 6, "resolucion": [1920, 1080],
                   "dof": {"activo": False, "f": 2.8, "foco": None}},
        "materiales": {k: {"principled": True, "color": v[0], "color_con_textura": False, "rugosidad": v[1],
                           "rugosidad_con_nodos": False, "metal": v[2], "emision": v[3] or "#000000",
                           "emision_fuerza": 1.0 if v[3] else 0.0} for k, v in MATS.items()},
    }
    for clave, partes in BIBLIOTECA.items():
        escribir_partes(os.path.join(proyecto, "biblioteca", clave + ".glb"), clave.split("/")[-1], partes)
    with open(os.path.join(visor, "escena.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    print("Proyecto de prueba en", proyecto)


if __name__ == "__main__":
    main()

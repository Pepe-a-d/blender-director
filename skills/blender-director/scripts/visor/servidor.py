#!/usr/bin/env python3
"""Visor 3D local de blender-director.

Sirve el visor (index.html + app.js + Three.js local) y los archivos de un
proyecto de Blender: los .glb que exporta `exportar_glb.py`, su `escena.json`
(luces y cámara) y `ajustes.json` (lo que el usuario toca en el visor).

    python3 servidor.py /ruta/al/proyecto [--puerto 8765] [--abrir]

Solo escucha en 127.0.0.1. Sin dependencias: biblioteca estándar de Python 3.8+.

Seguridad: solo atiende peticiones cuyo Host sea 127.0.0.1/localhost con su puerto
(protege del «DNS rebinding»), rechaza escrituras que vengan de otra web (Origin) o que
no sean application/json, y del proyecto solo sirve modelos, JSON e imágenes.

API:
    GET  /api/estado        lista de .glb y escena.json del proyecto (con fecha de cambio)
    GET  /api/ajustes       contenido de <proyecto>/ajustes.json ({} si no existe)
    POST /api/ajustes       guarda <proyecto>/ajustes.json (objeto JSON)
    GET  /proyecto/<ruta>   un archivo del proyecto
"""
import argparse
import json
import mimetypes
import os
import socket
import sys
import tempfile
import threading
import webbrowser
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

AQUI = os.path.dirname(os.path.abspath(__file__))
OMITIR = {".git", "node_modules", "vendor", "__pycache__", "ajustes_aplicados", ".venv"}
MAX_ARCHIVOS = 3000
MAX_AJUSTES = 2 * 1024 * 1024
TIPOS = {
    ".glb": "model/gltf-binary",
    ".gltf": "model/gltf+json",
    ".json": "application/json; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".html": "text/html; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".hdr": "application/octet-stream",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
}
# Del proyecto solo se sirve lo que el visor necesita (no .blend, .py, refs privadas…)
SERVIBLES_PROYECTO = {".glb", ".gltf", ".bin", ".json", ".png", ".jpg", ".jpeg", ".webp", ".hdr", ".exr", ".ktx2"}
HOSTS_LOCALES = {"127.0.0.1", "localhost", "[::1]"}


def listar(proyecto):
    modelos, escenas = [], []
    for raiz, carpetas, archivos in os.walk(proyecto):
        carpetas[:] = sorted(c for c in carpetas if c not in OMITIR and not c.startswith("."))
        for nombre in sorted(archivos):
            ext = os.path.splitext(nombre)[1].lower()
            if ext not in (".glb", ".gltf") and nombre != "escena.json":
                continue
            ruta = os.path.join(raiz, nombre)
            rel = os.path.relpath(ruta, proyecto).replace(os.sep, "/")
            try:
                st = os.stat(ruta)
            except OSError:
                continue
            item = {"ruta": rel, "carpeta": os.path.dirname(rel), "nombre": nombre,
                    "tam": st.st_size, "cambio": st.st_mtime}
            (escenas if nombre == "escena.json" else modelos).append(item)
            if len(modelos) >= MAX_ARCHIVOS:
                return modelos, escenas
    return modelos, escenas


class Manejador(SimpleHTTPRequestHandler):
    proyecto = "."
    bloqueo = threading.Lock()

    def log_message(self, formato, *args):  # silencio salvo errores
        if args and str(args[1]).startswith(("4", "5")):
            sys.stderr.write("[visor] " + formato % args + "\n")

    def _cabeceras(self, codigo, tipo, largo):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(largo))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def _json(self, datos, codigo=HTTPStatus.OK):
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self._cabeceras(codigo, "application/json; charset=utf-8", len(cuerpo))
        self.wfile.write(cuerpo)

    def _host_local(self):
        """Host debe ser este servidor: una web ajena que apunte su dominio a 127.0.0.1
        (DNS rebinding) llega con su propio nombre en Host y se rechaza."""
        host = (self.headers.get("Host") or "").strip().lower()
        nombre, _, puerto = host.rpartition(":") if not host.endswith("]") else (host, "", "")
        if not nombre:
            nombre, puerto = host, ""
        return nombre in HOSTS_LOCALES and (not puerto or puerto == str(self.server.server_address[1]))

    def _origen_local(self):
        origen = self.headers.get("Origin")
        if not origen or origen == "null":
            return origen is None
        u = urlparse(origen)
        return (u.hostname or "") in {"127.0.0.1", "localhost", "::1"} and u.port == self.server.server_address[1]

    def _archivo(self, base, rel, solo=None):
        if not rel or "\\" in rel or ":" in rel or rel.startswith(("/", "\\")):
            # sin rutas absolutas, de unidad (C:) ni UNC (\\servidor): en Windows realpath
            # podría llegar a contactar con otra máquina antes de la comprobación
            return self._json({"error": "ruta no válida"}, HTTPStatus.FORBIDDEN)
        if solo is not None and os.path.splitext(rel)[1].lower() not in solo:
            return self._json({"error": "tipo de archivo no servido"}, HTTPStatus.FORBIDDEN)
        base = os.path.realpath(base)
        ruta = os.path.realpath(os.path.join(base, rel))
        if ruta != base and not ruta.startswith(base + os.sep):
            return self._json({"error": "fuera de la carpeta"}, HTTPStatus.FORBIDDEN)
        if not os.path.isfile(ruta):
            return self._json({"error": "no existe", "ruta": rel}, HTTPStatus.NOT_FOUND)
        ext = os.path.splitext(ruta)[1].lower()
        tipo = TIPOS.get(ext) or mimetypes.guess_type(ruta)[0] or "application/octet-stream"
        with open(ruta, "rb") as f:
            datos = f.read()
        self._cabeceras(HTTPStatus.OK, tipo, len(datos))
        self.wfile.write(datos)

    def do_GET(self):
        if not self._host_local():
            return self._json({"error": "host no permitido"}, HTTPStatus.FORBIDDEN)
        ruta = unquote(urlparse(self.path).path)
        if ruta == "/api/estado":
            modelos, escenas = listar(self.proyecto)
            ajustes = os.path.join(self.proyecto, "ajustes.json")
            return self._json({
                "proyecto": self.proyecto,
                "nombre": os.path.basename(os.path.normpath(self.proyecto)),
                "modelos": modelos,
                "escenas": escenas,
                "ajustes_cambio": os.path.getmtime(ajustes) if os.path.exists(ajustes) else None,
            })
        if ruta == "/api/ajustes":
            p = os.path.join(self.proyecto, "ajustes.json")
            if not os.path.exists(p):
                return self._json({})
            try:
                with open(p, encoding="utf-8") as f:
                    return self._json(json.load(f))
            except (OSError, ValueError) as e:
                return self._json({"error": f"ajustes.json ilegible: {e}"}, HTTPStatus.INTERNAL_SERVER_ERROR)
        if ruta.startswith("/proyecto/"):
            return self._archivo(self.proyecto, ruta[len("/proyecto/"):], SERVIBLES_PROYECTO)
        if ruta in ("/", ""):
            ruta = "/index.html"
        return self._archivo(AQUI, ruta[1:])

    def do_POST(self):
        if not self._host_local():
            return self._json({"error": "host no permitido"}, HTTPStatus.FORBIDDEN)
        if not self._origen_local():
            return self._json({"error": "origen no permitido"}, HTTPStatus.FORBIDDEN)
        if (self.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json":
            return self._json({"error": "se espera application/json"}, HTTPStatus.UNSUPPORTED_MEDIA_TYPE)
        ruta = urlparse(self.path).path
        if ruta != "/api/ajustes":
            return self._json({"error": "no encontrado"}, HTTPStatus.NOT_FOUND)
        largo = int(self.headers.get("Content-Length") or 0)
        if largo <= 0 or largo > MAX_AJUSTES:
            return self._json({"error": "tamaño no válido"}, HTTPStatus.BAD_REQUEST)
        try:
            datos = json.loads(self.rfile.read(largo).decode("utf-8"))
        except ValueError:
            return self._json({"error": "JSON no válido"}, HTTPStatus.BAD_REQUEST)
        if not isinstance(datos, dict):
            return self._json({"error": "se espera un objeto"}, HTTPStatus.BAD_REQUEST)
        destino = os.path.join(self.proyecto, "ajustes.json")
        with self.bloqueo:
            fd, tmp = tempfile.mkstemp(prefix=".ajustes-", suffix=".json", dir=self.proyecto)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(datos, f, ensure_ascii=False, indent=1)
            os.replace(tmp, destino)
        return self._json({"ok": True, "archivo": destino, "cambio": os.path.getmtime(destino)})


def puerto_libre(preferido):
    for p in range(preferido, preferido + 30):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", p))
                return p
            except OSError:
                continue
    raise SystemExit("No hay puertos libres cerca de %d" % preferido)


def main():
    ap = argparse.ArgumentParser(description="Visor 3D local de blender-director")
    ap.add_argument("proyecto", nargs="?", default=".", help="carpeta del proyecto de Blender")
    ap.add_argument("--puerto", type=int, default=8765)
    ap.add_argument("--abrir", action="store_true", help="abrir el navegador al arrancar")
    a = ap.parse_args()
    proyecto = os.path.realpath(os.path.expanduser(a.proyecto))
    if not os.path.isdir(proyecto):
        raise SystemExit(f"No existe la carpeta: {proyecto}")
    Manejador.proyecto = proyecto
    puerto = puerto_libre(a.puerto)
    servidor = ThreadingHTTPServer(("127.0.0.1", puerto), Manejador)
    url = f"http://127.0.0.1:{puerto}/"
    print(f"VISOR_URL {url}", flush=True)
    print(f"Proyecto: {proyecto}", flush=True)
    if a.abrir:
        webbrowser.open(url)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

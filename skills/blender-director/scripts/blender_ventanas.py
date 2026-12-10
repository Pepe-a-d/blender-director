#!/usr/bin/env python3
"""Ventanas de Blender en paralelo, una por subagente, cada una con su puerto MCP.

Se ejecuta con el Python del sistema (no dentro de Blender). Solo biblioteca estándar.
Funciona en macOS y Windows (y Linux).

    python3 blender_ventanas.py abrir --puertos 9877,9878 --blends A.blend,B.blend [--mcp auto]
    python3 blender_ventanas.py ejecutar --puerto 9877 --archivo build/assets/silla.py [--args '{"k": 1}']
    python3 blender_ventanas.py ejecutar --puerto 9877 --codigo "import bpy; print(len(bpy.data.objects))"
    python3 blender_ventanas.py estado [--puertos 9876-9890]
    python3 blender_ventanas.py cerrar --puertos 9877,9878 [--guardar 1]

abrir     lanza Blender con interfaz por cada puerto (con su .blend; si no existe, se crea
          vacío) y espera a que el puente MCP escuche. Opciones: --blender RUTA (si no, se
          busca: variable BLENDER, /Applications/Blender.app, Program Files, PATH),
          --espera SEGUNDOS (90). Devuelve JSON con pid y puerto de cada ventana.
ejecutar  manda código a la ventana de ese puerto por el mismo socket que usa el MCP, sin
          necesitar un servidor MCP registrado: es lo que usan los subagentes. --archivo
          hace exec() del .py (rutas absolutas o relativas a la carpeta actual) con
          DIRECTOR_ARGS = --args. Imprime la salida de Blender; sale con código 1 si falla.
estado    qué puertos escuchan y con qué add-on.
cerrar    guarda el .blend (por defecto) y cierra esas ventanas.

--mcp: auto (detecta), ahujasid (MCP for Blender) u oficial (Blender Lab). El protocolo
del socket es distinto en cada uno: auto prueba primero el de ahujasid.
"""
import argparse
import glob
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
ARRANQUE = os.path.join(AQUI, "mcp_puerto_blender.py")
PUERTO_PRINCIPAL = 9876


# ───────────── localizar Blender ─────────────
def buscar_blender(dada=None):
    candidatos = [dada, os.environ.get("BLENDER")]
    sistema = platform.system()
    if sistema == "Darwin":
        candidatos += ["/Applications/Blender.app/Contents/MacOS/Blender",
                       os.path.expanduser("~/Applications/Blender.app/Contents/MacOS/Blender")]
        try:
            apps = subprocess.run(["mdfind", "kMDItemCFBundleIdentifier == org.blenderfoundation.blender"],
                                  capture_output=True, text=True, timeout=10).stdout.split("\n")
            candidatos += [os.path.join(a, "Contents/MacOS/Blender") for a in apps if a.strip()]
        except Exception:
            pass
    elif sistema == "Windows":
        for base in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", "")):
            if base:
                candidatos += sorted(glob.glob(os.path.join(base, "Blender Foundation", "Blender *", "blender.exe")),
                                     reverse=True)
        candidatos += sorted(glob.glob(os.path.expandvars(r"%LOCALAPPDATA%\Programs\Blender Foundation\Blender *\blender.exe")),
                             reverse=True)
    candidatos.append(shutil.which("blender"))
    for c in candidatos:
        if c and os.path.isfile(c):
            return c
    raise SystemExit("No encuentro Blender: pásalo con --blender RUTA o la variable BLENDER")


# ───────────── sockets ─────────────
def escuchando(puerto, host="127.0.0.1"):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex((host, puerto)) == 0


def _recibir(sock, hasta_nulo, tope):
    buf = bytearray()
    fin = time.time() + tope
    while time.time() < fin:
        try:
            trozo = sock.recv(65536)
        except socket.timeout:
            break
        if not trozo:
            break
        buf.extend(trozo)
        if hasta_nulo and b"\0" in buf:
            return bytes(buf.partition(b"\0")[0])
        if not hasta_nulo:
            try:
                json.loads(buf.decode("utf-8"))
                return bytes(buf)
            except (ValueError, UnicodeDecodeError):
                continue
    return bytes(buf)


def hablar(puerto, tipo, codigo, tope=600.0):
    """Manda código y devuelve {"ok", "salida", "error", "tipo"}."""
    with socket.create_connection(("127.0.0.1", puerto), timeout=10) as s:
        s.settimeout(tope)
        if tipo == "oficial":
            s.sendall((json.dumps({"type": "execute", "code": codigo, "strict_json": False}) + "\0").encode("utf-8"))
            r = json.loads(_recibir(s, True, tope).decode("utf-8") or "{}")
            ok = r.get("status") == "ok"
            salida = "".join(str(r.get(k) or "") for k in ("stdout", "result") if r.get(k))
            return {"ok": ok, "salida": salida, "error": None if ok else (r.get("message") or r.get("stderr")), "tipo": tipo}
        s.sendall(json.dumps({"type": "execute_code", "params": {"code": codigo}}).encode("utf-8"))
        r = json.loads(_recibir(s, False, tope).decode("utf-8") or "{}")
        ok = r.get("status") == "success"
        res = r.get("result")
        salida = res.get("result", "") if isinstance(res, dict) else (res or "")
        return {"ok": ok, "salida": str(salida), "error": None if ok else r.get("message"), "tipo": tipo}


def detectar(puerto):
    """ahujasid responde a {"type": "ping"}; el oficial espera un nulo y no contesta."""
    try:
        with socket.create_connection(("127.0.0.1", puerto), timeout=3) as s:
            s.settimeout(3)
            s.sendall(json.dumps({"type": "ping", "params": {}}).encode("utf-8"))
            r = json.loads(_recibir(s, False, 3).decode("utf-8") or "{}")
            if r.get("status") in ("success", "error"):
                return "ahujasid"
    except (OSError, ValueError):
        pass
    try:
        r = hablar(puerto, "oficial", "pass", tope=10)
        if r["ok"] or r["error"]:
            return "oficial"
    except (OSError, ValueError):
        pass
    return None


def tipo_de(puerto, pedido):
    if pedido in ("ahujasid", "oficial"):
        return pedido
    t = detectar(puerto)
    if t is None:
        raise SystemExit(f"Nada responde en el puerto {puerto} como puente de Blender MCP")
    return t


def lista_puertos(texto):
    puertos = []
    for trozo in str(texto).split(","):
        trozo = trozo.strip()
        if "-" in trozo:
            a, b = trozo.split("-", 1)
            puertos += list(range(int(a), int(b) + 1))
        elif trozo:
            puertos.append(int(trozo))
    return puertos


# ───────────── órdenes ─────────────
def abrir(a):
    puertos = lista_puertos(a.puertos)
    blends = [b.strip() for b in (a.blends or "").split(",")] if a.blends else []
    if blends and len(blends) != len(puertos):
        raise SystemExit("--blends necesita un .blend por puerto")
    ocupados = [p for p in puertos if escuchando(p) or p == PUERTO_PRINCIPAL]
    if ocupados:
        raise SystemExit(f"Puertos ocupados o reservados para la ventana principal: {ocupados}")
    blender = buscar_blender(a.blender)
    ventanas = []
    for i, p in enumerate(puertos):
        blend = os.path.abspath(blends[i]) if blends else ""
        env = dict(os.environ, DIRECTOR_MCP_PUERTO=str(p), DIRECTOR_MCP_TIPO=a.mcp, DIRECTOR_BLEND=blend)
        orden = [blender]
        if blend and os.path.exists(blend):
            orden.append(blend)
        orden += ["--python", ARRANQUE]
        extra = {}
        if platform.system() == "Windows":
            extra["creationflags"] = 0x00000008 | 0x00000200   # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        else:
            extra["start_new_session"] = True
        registro = open(os.path.join(os.path.dirname(blend) if blend else tempfile.gettempdir(), f".blender_{p}.log"), "w", encoding="utf-8")
        proc = subprocess.Popen(orden, env=env, stdout=registro, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **extra)
        ventanas.append({"puerto": p, "pid": proc.pid, "blend": blend or None, "registro": registro.name})
    fin = time.time() + a.espera
    while time.time() < fin and not all(escuchando(v["puerto"]) for v in ventanas):
        time.sleep(1)
    for v in ventanas:
        v["listo"] = escuchando(v["puerto"])
        v["mcp"] = detectar(v["puerto"]) if v["listo"] else None
    print(json.dumps({"blender": blender, "ventanas": ventanas}, ensure_ascii=False, indent=1))
    return 0 if all(v["listo"] for v in ventanas) else 1


def ejecutar(a):
    tipo = tipo_de(a.puerto, a.mcp)
    if a.archivo:
        ruta = os.path.abspath(a.archivo).replace("\\", "/")
        args = json.loads(a.args) if a.args else {}
        codigo = (f'exec(open(r"{ruta}", encoding="utf-8").read(), '
                  f'{{"__name__": "__main__", "DIRECTOR_ARGS": {json.dumps(args, ensure_ascii=False)}}})')
    else:
        codigo = a.codigo
    r = hablar(a.puerto, tipo, codigo, tope=a.tope)
    if r["salida"]:
        print(r["salida"].rstrip("\n"))
    if not r["ok"]:
        print(f"ERROR en Blender (puerto {a.puerto}): {r['error']}", file=sys.stderr)
        return 1
    return 0


def estado(a):
    filas = [{"puerto": p, "mcp": detectar(p)} for p in lista_puertos(a.puertos) if escuchando(p)]
    print(json.dumps(filas, ensure_ascii=False, indent=1))
    return 0


def cerrar(a):
    salida = []
    guardar = "bpy.ops.wm.save_mainfile() if bpy.data.filepath else None\n" if a.guardar else ""
    codigo = ("import bpy\n" + guardar +
              "bpy.app.timers.register(lambda: bpy.ops.wm.quit_blender(), first_interval=0.5)\n"
              "print('cerrando')")
    for p in lista_puertos(a.puertos):
        if p == PUERTO_PRINCIPAL:
            salida.append({"puerto": p, "cerrado": False, "nota": "es la ventana principal: no se cierra"})
            continue
        if not escuchando(p):
            salida.append({"puerto": p, "cerrado": True, "nota": "ya no escuchaba"})
            continue
        try:
            r = hablar(p, tipo_de(p, a.mcp), codigo, tope=60)
            salida.append({"puerto": p, "cerrado": r["ok"], "error": r["error"]})
        except OSError as e:
            salida.append({"puerto": p, "cerrado": False, "error": str(e)})
    print(json.dumps(salida, ensure_ascii=False, indent=1))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Ventanas de Blender con su propio puerto MCP")
    sub = ap.add_subparsers(dest="orden", required=True)
    p = sub.add_parser("abrir")
    p.add_argument("--puertos", required=True, help="9877,9878 o 9877-9880")
    p.add_argument("--blends", help="un .blend por puerto, separados por comas")
    p.add_argument("--mcp", default="auto", choices=("auto", "ahujasid", "oficial"))
    p.add_argument("--blender")
    p.add_argument("--espera", type=float, default=90)
    p = sub.add_parser("ejecutar")
    p.add_argument("--puerto", type=int, required=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--archivo")
    g.add_argument("--codigo")
    p.add_argument("--args", help="JSON con DIRECTOR_ARGS para --archivo")
    p.add_argument("--mcp", default="auto", choices=("auto", "ahujasid", "oficial"))
    p.add_argument("--tope", type=float, default=600, help="segundos máximos de espera")
    p = sub.add_parser("estado")
    p.add_argument("--puertos", default="9876-9890")
    p = sub.add_parser("cerrar")
    p.add_argument("--puertos", required=True)
    p.add_argument("--guardar", type=int, default=1)
    p.add_argument("--mcp", default="auto", choices=("auto", "ahujasid", "oficial"))
    a = ap.parse_args(argv)
    return {"abrir": abrir, "ejecutar": ejecutar, "estado": estado, "cerrar": cerrar}[a.orden](a)


if __name__ == "__main__":
    sys.exit(main())

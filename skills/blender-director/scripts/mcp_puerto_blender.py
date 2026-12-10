"""Arranca el puente MCP de ESTA ventana de Blender en un puerto propio (Blender 4.2–5.x).

No se ejecuta a mano: lo carga `blender_ventanas.py abrir` con
    blender [archivo.blend] --python mcp_puerto_blender.py
y le pasa por variables de entorno:
    DIRECTOR_MCP_PUERTO   puerto de esta ventana (p. ej. 9877)
    DIRECTOR_MCP_TIPO     auto | ahujasid | oficial
    DIRECTOR_BLEND        .blend de trabajo: si no existe, se crea vacío ahí

Sirve para los dos add-ons:
  - MCP for Blender (ahujasid): el puerto es la propiedad de escena `blendermcp_port`
    y los operadores son blendermcp.start_server / stop_server.
  - Oficial de Blender Lab (extensión «MCP», Blender 5.1+): el puerto es la preferencia
    `port` del add-on y los operadores son blmcp.server_start / server_stop. Como las
    preferencias son de todas las ventanas (y Blender puede guardarlas al salir), se
    cambia el puerto, se arranca y se deja la preferencia como estaba.

Si la ventana principal ya ocupa el puerto por defecto (9876), el arranque automático
del add-on falla o se salta en esta ventana; después este script lo arranca en el suyo.
Escribe el resultado en la consola de Blender con la marca DIRECTOR_MCP_PUERTO.
"""
import os
import socket

import bpy

PUERTO = int(os.environ.get("DIRECTOR_MCP_PUERTO", "0") or 0)
TIPO = (os.environ.get("DIRECTOR_MCP_TIPO") or "auto").lower()
BLEND = os.environ.get("DIRECTOR_BLEND") or ""
INTENTOS = {"n": 0}


def escuchando(puerto):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.2)
        return s.connect_ex(("127.0.0.1", puerto)) == 0


def tipo_instalado():
    if TIPO in ("ahujasid", "oficial"):
        return TIPO
    if hasattr(bpy.types.Scene, "blendermcp_port"):
        return "ahujasid"
    if hasattr(bpy.ops, "blmcp") and hasattr(bpy.ops.blmcp, "server_start"):
        return "oficial"
    return None


def arrancar_ahujasid():
    escena = bpy.context.scene
    escena.blendermcp_port = PUERTO
    if hasattr(escena, "blendermcp_auto_start_server"):
        escena.blendermcp_auto_start_server = True
    srv = getattr(bpy.types, "blendermcp_server", None)
    if srv is not None and getattr(srv, "running", False) and getattr(srv, "port", None) != PUERTO:
        try:
            bpy.ops.blendermcp.stop_server()
        except Exception:
            srv.stop()
    srv = getattr(bpy.types, "blendermcp_server", None)
    if srv is not None and getattr(srv, "running", False) and getattr(srv, "port", None) == PUERTO:
        return
    try:
        bpy.ops.blendermcp.start_server()
    except Exception:
        srv = getattr(bpy.types, "blendermcp_server", None)
        if srv is not None:
            srv.port = PUERTO
            srv.start()


def arrancar_oficial():
    prefs_app = bpy.context.preferences
    clave = next((k for k in prefs_app.addons.keys() if k == "mcp" or k.endswith(".mcp")), None)
    if clave is None:
        raise RuntimeError("no encuentro el add-on oficial «MCP» activado")
    prefs = prefs_app.addons[clave].preferences
    original = prefs.port
    try:
        prefs.port = PUERTO
        try:
            bpy.ops.blmcp.server_stop()   # el arranque automático pudo cogerlo en otro puerto
        except Exception:
            pass
        bpy.ops.blmcp.server_start()
    finally:
        prefs.port = original              # que no se guarde el puerto de esta ventana para todas


def crear_blend_si_falta():
    if not BLEND or os.path.exists(BLEND) or bpy.data.filepath:
        return
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    os.makedirs(os.path.dirname(BLEND) or ".", exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)


def intento():
    INTENTOS["n"] += 1
    if escuchando(PUERTO):
        print(f"DIRECTOR_MCP_PUERTO ok {PUERTO}", flush=True)
        try:
            crear_blend_si_falta()
        except Exception as e:  # que un fallo al guardar no tumbe el puente
            print(f"DIRECTOR_MCP_PUERTO aviso no se pudo crear {BLEND}: {e}", flush=True)
        return None
    tipo = tipo_instalado()
    try:
        if tipo == "ahujasid":
            arrancar_ahujasid()
        elif tipo == "oficial":
            arrancar_oficial()
        elif INTENTOS["n"] > 10:
            print("DIRECTOR_MCP_PUERTO error no hay add-on de MCP activado (ahujasid ni oficial)", flush=True)
            return None
    except Exception as e:
        print(f"DIRECTOR_MCP_PUERTO reintento {INTENTOS['n']}: {e}", flush=True)
    if INTENTOS["n"] >= 30:
        print(f"DIRECTOR_MCP_PUERTO error no arrancó en {PUERTO}", flush=True)
        return None
    return 1.0


if PUERTO and not bpy.app.background:
    # después del arranque automático del add-on (por defecto, 0,5–1 s)
    bpy.app.timers.register(intento, first_interval=2.5, persistent=True)

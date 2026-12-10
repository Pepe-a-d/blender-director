# Construir con subagentes (una ventana de Blender por subagente)

En la fase 2 (modelado), si el plan tiene **unos 4 o más objetos independientes**, el modelado se reparte: cada subagente modela un asset en su propio `.blend`, en su propia ventana de Blender y con su propio puerto MCP, y la sesión principal los junta en la escena. Con menos objetos, o si comparten geometría (una pared con su ventana, un mueble encastrado), lo hace una sola sesión como siempre.

Gana tiempo (los assets se modelan a la vez) y calidad (cada subagente mira solo su objeto, con su propio bucle de revisión). Cuesta memoria: cada ventana de Blender gasta 0,5–1,5 GB. **Máximo 4 ventanas a la vez**; con más assets, agrupa varios por subagente (p. ej. «las 4 sillas» o «toda la vajilla»).

## 1. Puertos

| Ventana | Puerto |
|---|---|
| Principal (la del usuario, la del MCP de la sesión) | 9876, no se toca |
| Subagentes | 9877, 9878, 9879, 9880 |

`blender_ventanas.py estado` dice qué puertos escuchan ya y con qué add-on.

Cómo elige su puerto cada add-on (lo hace `scripts/mcp_puerto_blender.py` al abrir la ventana):

| Add-on | Puerto en Blender | Puerto en el servidor MCP |
|---|---|---|
| MCP for Blender (ahujasid) | propiedad de escena `blendermcp_port` (panel lateral «BlenderMCP») | `--port N` o variable `BLENDER_PORT` |
| Oficial de Blender Lab (extensión «MCP», Blender 5.1+) | preferencia `port` del add-on (común a todas las ventanas: el script la cambia, arranca y la devuelve a su valor) | variable `BLENDER_MCP_PORT` |

## 2. Abrir las ventanas (sesión principal)

```bash
python3 <skill>/scripts/blender_ventanas.py abrir --puertos 9877,9878,9879 \
  --blends "<proyecto>/assets/sillas.blend,<proyecto>/assets/mesa.blend,<proyecto>/assets/lampara.blend"
```
En Windows: `py <skill>\scripts\blender_ventanas.py abrir ...` (o `python`).

Abre una ventana de Blender por puerto con su `.blend` (si no existe, lo crea vacío), arranca el puente MCP en ese puerto y espera a que escuche (90 s como máximo). Devuelve JSON con `puerto`, `pid`, `listo` y `mcp` de cada ventana. Si alguna sale `listo: false`, lee su `registro` (la consola de esa ventana, busca `DIRECTOR_MCP_PUERTO`): lo habitual es que el add-on no esté activado o que el puerto esté ocupado.

Blender se busca solo (variable `BLENDER`, `/Applications/Blender.app`, `C:\Program Files\Blender Foundation\Blender *`, `PATH`); si no lo encuentra, pásalo con `--blender RUTA`.

## 3. Cómo habla cada subagente con su ventana

**Por defecto, con `blender_ventanas.py ejecutar`:** manda el código por el mismo socket que el MCP, a su puerto, y funciona ya en esta sesión sin registrar nada:
```bash
python3 <skill>/scripts/blender_ventanas.py ejecutar --puerto 9877 --archivo "<proyecto>/build/assets/sillas.py"
python3 <skill>/scripts/blender_ventanas.py ejecutar --puerto 9877 --archivo "<skill>/scripts/inspeccion.py" \
  --args '{"salida": "<proyecto>/renders/assets/sillas", "plan": "<proyecto>/plan.json"}'
```
Imprime lo que el script imprima (los JSON entre marcas `DIRECTOR_…`) y sale con código 1 si Blender da error. Con `--codigo "..."` manda una línea suelta.

**Herramientas MCP propias por puerto (opcional, para las próximas sesiones):** las herramientas MCP de la sesión hablan siempre con el 9876. Si el usuario quiere que cada subagente tenga herramientas MCP de verdad (capturas del visor, Poly Haven…), registra un servidor por puerto con el mismo comando que ya usa para el principal (míralo con `claude mcp get <nombre>`):
```bash
# MCP for Blender (ahujasid): el mismo comando + --port
claude mcp add blender-9877 -- <comando del principal> --port 9877
# Oficial de Blender Lab: el mismo comando con BLENDER_MCP_PORT
claude mcp add blender-9877 -e BLENDER_MCP_PORT=9877 -- <comando del principal>
```
Los servidores nuevos solo aparecen al empezar otra sesión, así que en la sesión en curso usa `ejecutar`. Pide permiso antes de registrar servidores: cambian la configuración del usuario.

**Sin MCP (Blender sin interfaz):** no hacen falta ventanas ni puertos. Cada subagente ejecuta sus scripts con `"$BLENDER" -b "<proyecto>/assets/<nombre>.blend" -P ...` y todos corren en paralelo igual.

## 4. Lanzar los subagentes

Todos en **un solo mensaje** con varias llamadas a `Agent` (general-purpose, en segundo plano), uno por ventana, con el encargo de abajo rellenado. Mientras trabajan, la sesión principal no toca esos `.blend` ni esos puertos.

### Encargo para cada subagente

```text
Modela en Blender el asset «<Nombre>» del proyecto <proyecto>. Trabajas solo en tu ventana de Blender, puerto <puerto>, que ya tiene abierto <proyecto>/assets/<nombre>.blend.

Lee antes: <proyecto>/ARTE.md (estilo y paleta), <proyecto>/plan.json (tus medidas), <skill>/references/calidad.md y <skill>/references/recetas-bpy.md.
Objetos que te tocan, con sus medidas en metros (X, Y, Z): <Objeto>: [x, y, z]; <Objeto>: [x, y, z].

Cómo:
1. Escribe <proyecto>/build/assets/<nombre>.py, idempotente (si lo ejecutas dos veces no duplica nada). Cada objeto de la lista es un objeto raíz con ese nombre exacto (los hijos cuelgan de él), en la colección «Asset_<Nombre>», con la base apoyada en Z = 0 y centrado en X = Y = 0. Materiales con material() de las recetas, con los colores de ARTE.md. Termina guardando el .blend (bpy.ops.wm.save_mainfile()).
2. Ejecútalo con: python3 <skill>/scripts/blender_ventanas.py ejecutar --puerto <puerto> --archivo <proyecto>/build/assets/<nombre>.py
3. Revisión, hasta 3 vueltas, con el mismo comando y --archivo <skill>/scripts/inspeccion.py --args '{"salida": "<proyecto>/renders/assets/<nombre>", "plan": "<proyecto>/plan.json"}' y después <skill>/scripts/render_vistas.py con '{"salida": "<proyecto>/renders/assets/<nombre>", "clay": 1, "vistas": "frente,tres_cuartos,cenital"}'. Abre hoja.png con Read. Corrige en el build/ y repite. Los avisos de falta_en_escena de objetos que no son tuyos no cuentan.
4. No toques otros puertos, otros .blend ni la escena principal. No cierres tu ventana.

Devuelve solo este JSON:
{"asset": "<nombre>", "blend": "<ruta>", "build": "<ruta>", "objetos": ["…"], "medidas_reales_m": {"<Objeto>": [x, y, z]}, "vueltas": n, "hoja": "<ruta a hoja.png>", "pendiente": ["lo que no quedó bien"]}
```

## 5. Juntar (sesión principal)

1. Cuando vuelvan todos, revisa cada `hoja.png` y cada `pendiente`. Lo que falle, pídeselo al mismo subagente (`SendMessage`), no a uno nuevo.
2. Cierra las ventanas: `blender_ventanas.py cerrar --puertos 9877,9878,9879` (guarda antes de cerrar). Nunca cierres el 9876.
3. En `build/02_modelado.py` de la escena principal, trae cada asset con `traer_asset()` (`references/recetas-bpy.md` §10) y colócalo según PLAN.md. Así el modelado sigue siendo código: `build/assets/*.py` rehace los `.blend` y `02_modelado.py` los junta.
4. Sigue el bucle de revisión normal de la fase 2 sobre la escena completa (ahora sí cuentan los apoyos, los cruces y el encuadre) y el crítico.

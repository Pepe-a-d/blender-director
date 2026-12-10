---
name: blender-director
description: Dirige a Claude como artista 3D en Blender para lograr escenas de calidad y no «primitivas pegadas»: ficha de arte (ARTE.md), plan con medidas reales (plan.json), fases (blockout → modelado → materiales → luz y cámara → render), modelado en paralelo con subagentes (una ventana de Blender y un puerto MCP cada uno) y en cada una inspección por código (flotar, escala, encuadre, albedo, luz), render desde varias cámaras y corrección, con crítico independiente y versiones. Trae un visor 3D local en el navegador para ver el proyecto (galería con miniaturas, todo junto u objeto a objeto) y ajustar materiales, luces y cámara; los ajustes vuelven a Blender. Con Blender MCP (oficial o ahujasid) o Blender sin interfaz. Úsalo siempre que el usuario quiera crear, modelar, iluminar, texturizar o renderizar en Blender, una escena 3D, producto, arquitectura, diorama u objeto, o use Blender MCP o bpy, aunque no nombre el skill. También para revisar o arreglar una escena que ya existe.
---

# Blender director

Claude modelando a ciegas en Blender da escenas mediocres: objetos flotando, escalas raras, materiales por defecto, luz plana. Este skill lo convierte en un proceso de estudio: **dirección de arte escrita → plan con medidas → fases cortas → mirar y medir → corregir**.

Tres ideas mandan sobre todo lo demás:
1. **Nunca dar una fase por buena sin verla.** Render desde varias cámaras + inspección por código, siempre las dos.
2. **El código es la fuente de verdad.** Cada fase vive en un `build/NN_fase.py` dentro del proyecto. El MCP solo lo ejecuta y deja ver la escena en vivo. Así todo se puede rehacer desde cero si algo se rompe.
3. **Cada cosa en su sitio.** Por código: arquitectura, muebles, producto, mecánico, repeticiones, procedural. Orgánico (personajes, animales, ropa, plantas detalladas): se trae de una librería o generador y Claude lo coloca, ilumina y renderiza.

Al usuario le gusta decidir rápido con opciones y luego dejar trabajar: pregunta con `AskUserQuestion` (la recomendada primera, con «(Recomendado)»), aprueba una vez y sigue sin parar.

**Elige el modo antes de nada:**
- **Proyecto nuevo** (una escena, un producto, un interior): todo el proceso de abajo.
- **Modo rápido** (un cambio pequeño: «pon esto en metal», «sube la luz», «añade una silla», un objeto suelto sin pretensiones): sin ARTE.md ni plan ni preguntas. Haz el cambio, una vuelta de `inspeccion.py` + `render_vistas.py`, enseña la hoja y para. Si la escena tiene proyecto, guarda versión y exporta al visor.
- **Escena existente** (el usuario abre un `.blend` suyo y quiere mejorarlo o arreglarlo): primero **auditoría**, sin tocar nada: guarda una copia en `versiones/escena_v00.blend`, pasa `inspeccion.py`, `render_vistas.py` y el crítico (`references/critico.md`) y enséñale una lista corta de problemas por orden de impacto. Con lo que ya hay, deduce y escribe ARTE.md (estilo, paleta, luz) y PLAN.md (solo las fases que faltan) y pregunta qué arreglar. Nunca uses `limpiar_escena()` aquí.

## 0. Entorno (al empezar)

`<skill>` es la carpeta base de este skill: la ruta que aparece al cargarlo («Base directory for this skill»). Úsala siempre absoluta en los comandos y en `open()`.

1. **¿Cómo se habla con Blender?** Busca con `ToolSearch` (consulta `blender`):
   - **Blender MCP de ahujasid / mcp-for-blender:** `execute_blender_code`, `get_scene_info`, `get_viewport_screenshot`, y según lo activado en el panel del add-on: Poly Haven, Sketchfab, Hyper3D Rodin, Hunyuan3D. El mejor para crear.
   - **Blender MCP oficial (Blender Lab):** ejecución de Python e inspección, más búsqueda en el manual de Blender. Úsala ante cualquier duda de API antes de adivinar.
   - **Sin MCP:** Blender sin interfaz desde la terminal (ver «Ejecutar» abajo). Busca el binario:
     - macOS: `/Applications/Blender.app/Contents/MacOS/Blender` o `mdfind "kMDItemCFBundleIdentifier == org.blenderfoundation.blender"`.
     - Windows: `C:\Program Files\Blender Foundation\Blender <versión>\blender.exe` (o `where blender`).
     - Linux: `which blender`.
   - Si no hay nada, dilo y para: no instales Blender ni descargues nada sin permiso.
   - Solo **un** cliente MCP conectado a Blender a la vez (si el usuario tiene Claude Desktop y Claude Code conectados, chocan).
2. **Versión de Blender:** `bpy.app.version_string`. Las recetas son para 4.2–5.x; los cambios de API están en `references/recetas-bpy.md` §0.
3. **Disco:** mira el espacio libre (`df -h ~` en macOS/Linux, `Get-PSDrive C` en PowerShell). Renders, HDRI y texturas 4K llenan gigas: si va justo, usa HDRI y texturas a 1–2K salvo que pida otra cosa, y ofrece borrar las versiones intermedias al acabar.
4. **Carpeta del proyecto:** una por escena, con esta forma:
   ```
   proyecto/
     ARTE.md            ficha de arte (el «sistema de diseño»)
     PLAN.md            objetos, medidas, fases
     refs/              imágenes de referencia
     build/             01_blockout.py, 02_modelado.py, …; build/assets/<nombre>.py si hay subagentes
     assets/            <nombre>.blend de cada asset modelado por un subagente
     versiones/         escena_v01.blend, v02…
     renders/revision/  renders de cada vuelta (se sobrescriben)
     renders/final/     render que se entrega (render_vistas.py con final=1)
     plan.json          protagonista y medidas que comprueba inspeccion.py
     visor/             lo que ve el visor: escena.glb, escena.json, objetos/, historial/
     ajustes.json       lo que el usuario tocó en el visor (lo escribe el visor; lo consume aplicar_ajustes.py)
     CREDITOS.md        licencias de assets descargados
   ```
5. **Visor 3D:** arráncalo en cuanto exista la carpeta del proyecto, en segundo plano (`run_in_background`), y dale la URL al usuario. Detalles en «El visor» más abajo.

## 1. Ficha de arte (ARTE.md) y referencias

Pregunta en una ronda de `AskUserQuestion` (máx. 4 preguntas) lo que no esté claro:
- **Qué es y para qué:** objeto suelto, escena, producto, arquitectura… y dónde se verá (web, póster, juego…).
- **Estilo:** fotorrealista, estilizado/low-poly, clay render, ilustración 3D (toon)…
- **Ambiente y luz:** estudio limpio, interior cálido de tarde, exterior nublado, noche con neones…
- **Encuadre y formato:** 16:9, 4:5, cuadrado; plano general o detalle.

Con las respuestas, rellena `references/arte-plantilla.md` y guárdalo como `ARTE.md`.

**Referencias:** una imagen de referencia vale más que un párrafo. Si el usuario no trae ninguna, ofrécele generarlas con una skill o herramienta de imágenes que tenga (p. ej. `gemini-imagenes`), o pídele que deje algunas en `refs/`. Mira las referencias y escribe en ARTE.md qué se toma de cada una (paleta de esta, luz de aquella).

## 2. Plan (una sola aprobación)

Escribe `PLAN.md`:
- **Lista de objetos** con medidas reales en metros (usa la tabla de `references/calidad.md` §2), colección, cómo se hace (primitivas + modificadores, Geometry Nodes, asset descargado, generado) y material.
- **Composición:** dónde va la cámara, focal, qué es el protagonista y qué lo rodea.
- **Luz:** HDRI + luces, con temperatura y dirección.
- **Fases** (abajo) y hasta cuál seguir sin parar (por defecto, todas).

Junto a PLAN.md escribe **`plan.json`** con lo medible, para que `inspeccion.py` lo compruebe en cada vuelta:
```json
{"protagonista": "Taza", "tolerancia": 0.1,
 "objetos": {"Mesa": {"medidas_m": [1.4, 0.8, 0.75]},
             "Silla": {"medidas_m": [0.46, 0.5, 0.9], "girable": true}}}
```
Medidas en metros (X, Y, Z de Blender; `null` para no comprobar un eje), con los hijos incluidos; `girable` compara ancho y fondo sin importar el giro. Los nombres son los objetos raíz que creará el `build/`.

**Aprobación sobre el blockout, no sobre papel:** resume el plan en 5–8 líneas, construye la fase 1 (solo cajas a escala, minutos) y enseña la hoja de vistas (la cenital hace de planta). Pregunta una vez: «¿Apruebas plan y blockout?». Si el usuario prefiere verlo antes de construir y tienes `show_widget`, dibuja ahí una planta en SVG; si no, describe la planta en texto.

## 3. Fases

| Fase | Qué se hace | Termina cuando |
|---|---|---|
| 1. Blockout | Solo primitivas a escala real, nombres y colecciones definitivos, cámara provisional | Proporciones y composición correctas desde las 3 vistas |
| 2. Modelado | Formas finales con modificadores (Bevel, Subdivision, Solidify, Array, Mirror, Boolean) y Geometry Nodes; assets externos colocados | Silueta convincente y sin fallos de inspección |
| 3. Materiales | Principled BSDF con valores físicos, texturas PBR o procedurales, variación | Nada con material por defecto; se lee qué es cada cosa |
| 4. Luz y cámara | HDRI, luz principal/relleno/contraluz, cámara final con DOF, gestión de color | El render se ve como la referencia de ambiente |
| 5. Render final | Muestras, resolución final, denoise; `render_vistas.py` con `final: 1` → `renders/final/final.png` a la resolución y con el motor de la escena | Pasa el crítico y el usuario lo ve |

Para **cada fase**:
0. **Ajustes del visor:** si existe `<proyecto>/ajustes.json`, aplícalo antes de nada (ver «El visor»).
1. Escribe `build/NN_fase.py`. Ha de poder ejecutarse sobre el `.blend` de la fase anterior y ser **idempotente** (si un objeto ya existe, lo reutiliza o lo rehace; nunca duplica). Usa las recetas de `references/recetas-bpy.md`.
2. Ejecútalo (ver «Ejecutar»).
3. **Bucle de revisión** (hasta 3 vueltas):
   - `scripts/inspeccion.py` con `salida` = `<proyecto>/renders/revision` (siempre: ahí deja `inspeccion.json` para el crítico) → objetos que flotan, se hunden o se atraviesan, escala sin aplicar, materiales y nombres por defecto, albedo y saturación fuera de lo físico, texturas que faltan o sin UV, proporción principal:relleno, polígonos, color, medidas fuera de `plan.json` y **encuadre** (`escena.encuadre`: protagonista, % del cuadro que ocupa, distancia al tercio más cercano, márgenes y qué corta el borde).
   - `scripts/render_vistas.py` → `renders/revision/hoja.png` con 4 vistas (cámara principal con su formato real, frente, ¾ y cenital; en las auxiliares quita techo y muros que tapan) y `exposicion_principal` (% quemado, % negro, contraste). Ábrela con Read. En la fase 2 añade `clay: 1` para juzgar formas sin materiales.
   - Compara con PLAN.md, ARTE.md y `refs/`. Escribe una lista corta de fallos, corrige en el `build/NN_fase.py` y repite.
   - En las fases 1–3 basta Eevee a 800 px por vista. En la 4 y la 5, Cycles con pocas muestras, porque la luz de Eevee engaña.
4. **Crítico independiente** al cerrar las fases 2, 4 y 5: lanza un subagente (`Agent`, general-purpose) con el texto de `references/critico.md`. No le cuentes cómo lo hiciste: solo rutas a ARTE.md, PLAN.md, refs, la hoja y el JSON. Corrige lo que devuelva con prioridad alta.
5. **Guarda versión:** `versiones/escena_vNN.blend` (receta en `references/recetas-bpy.md` §9). Deshacer por MCP no es fiable; las versiones sí.
6. **Exporta al visor:** `scripts/exportar_glb.py` con `fase` = `NN_nombre` (p. ej. `02_modelado`). El visor se recarga solo y la fase queda en `visor/historial/`.
7. Apunta en PLAN.md «(hecha)» y qué cambió.

**Modelado con subagentes (fase 2):** si plan.json tiene unos 4 o más objetos independientes, reparte el modelado: un subagente por asset (o grupo de assets), cada uno con su propia ventana de Blender y su propio puerto MCP (9877–9880; el 9876 es la ventana principal), modelando en `assets/<nombre>.blend` con su propio bucle de revisión. Luego la sesión principal los trae a la escena con `traer_asset()` y revisa el conjunto. Abre las ventanas con `scripts/blender_ventanas.py abrir`; los subagentes mandan su código con `blender_ventanas.py ejecutar --puerto N`. Sigue `references/subagentes.md` (puertos de cada MCP, encargo para cada subagente y cómo juntar). Con menos objetos, o si comparten geometría, una sola sesión. Sin MCP, igual pero con `blender -b` en paralelo y sin ventanas.

**Para solo si:** una decisión cambia la escena y el plan no la cubre (pregunta con opciones), llegas a la fase acordada o el usuario escribe. Los detalles (un valor de rugosidad, la posición exacta de una luz) los decides tú siguiendo `references/calidad.md`.

## El visor

Una página local (Three.js) que lee la carpeta del proyecto. Es para **el usuario**: revisa y ajusta a mano. Tus comprobaciones siguen siendo `inspeccion.py` y `render_vistas.py`, que miden y renderizan con Blender de verdad.

**Arrancar** (una vez por sesión, en segundo plano):
```bash
python3 <skill>/scripts/visor/servidor.py "<proyecto>" --abrir
```
En Windows, `python` o `py` en vez de `python3`.
Imprime `VISOR_URL http://127.0.0.1:8765/` (o el siguiente puerto libre; con `#galeria=<carpeta>` abre directamente la galería) y, con `--abrir`, lo abre en el navegador por defecto. Solo escucha en 127.0.0.1 y no necesita instalar nada.
- **Necesita WebGL.** El navegador integrado de la app de Claude no lo tiene: dibuja los paneles pero no el 3D. Dile al usuario que lo abra en Chrome, Edge, Safari o Firefox.
- Si ya hay un visor corriendo (otra sesión), pide `<url>/api/estado` y mira `proyecto`: si es esta carpeta, reutiliza la URL; si es otra, arranca uno nuevo (cogerá el siguiente puerto).
- Solo atiende a `127.0.0.1`/`localhost` (rechaza otros nombres de host y escrituras desde otras webs) y del proyecto solo sirve modelos, JSON e imágenes.

**Qué hace el usuario allí:**
- **Galería** (pestaña o `V`): cuadrícula de tarjetas con una miniatura de cada `.glb`, su carpeta, tamaño y fecha. Buscador (`/`), orden por nombre, recientes o tamaño, filtro por subcarpeta y grupos por subcarpeta. Clic en una tarjeta → ese modelo en 3D; «Ver juntos en 3D» → los filtrados en rejilla (botón *Igualar* para verlos al mismo tamaño o a escala real). Las miniaturas se hacen en segundo plano, solo las que están a la vista, y se guardan en caché del navegador hasta que el `.glb` cambie.
- **Archivos:** árbol de carpetas con miniaturas, plegable y con filtro. Clic en una carpeta → la galería de esa carpeta; en un archivo → ese modelo con las luces y la cámara de `escena.json`.
- **Objetos:** árbol de objetos de Blender con miniatura. Clic selecciona (y abre su material); doble clic o `H` aísla; el ojo oculta solo en el visor; `Esc` vuelve a todo.
- **Ver:** girar (arrastrar), zoom (rueda), mover (Mayús o botón derecho), `F` encuadra, `C` mira por la cámara de la escena con el marco del render, `P` planta, `M` maqueta (quita techo y muros que tapan en interiores), malla, rejilla, sombras, ayudantes de luz, fondo, exposición y ambiente (estos últimos solo del visor).
- **Luz horneada:** si exportas `escena_horneada.glb` con materiales `Horneado_*`, el visor la abre primero y la muestra tal cual el render de Cycles.
- **Ajustar:** materiales (color, rugosidad, metal, emisión), luces (energía en W, color o kelvin, posición) y cámara (focal, posición, a dónde mira, o «Usar vista actual»). Cada cambio se guarda solo en `<proyecto>/ajustes.json`. La luz del visor es aproximada: el render de Blender manda.

**Exportar** (al cerrar cada fase y cuando el usuario quiera ver algo):
```python
exec(open(r"<skill>/scripts/exportar_glb.py", encoding="utf-8").read(),
     {"__name__": "__main__", "DIRECTOR_ARGS": {"salida": "/ruta/proyecto/visor", "fase": "02_modelado"}})
```
Escribe `visor/escena.glb` (modificadores aplicados, sin lo oculto al render, con las instancias de Geometry Nodes), `visor/objetos/<objeto>.glb` (cada objeto raíz, para verlos uno a uno), `visor/escena.json` (luces, cámara y materiales en unidades y ejes de Blender) y, con `fase`, `visor/historial/<fase>.glb`.

**Aplicar lo que tocó el usuario** (al empezar cada fase, cuando diga «aplica los ajustes» o antes del render final):
1. `scripts/aplicar_ajustes.py` con `ajustes` = `<proyecto>/ajustes.json`. Cambia materiales Principled, luces (energía, color o temperatura, posición) y cámara (posición, a dónde mira, focal) y archiva el archivo en `visor/ajustes_aplicados/` (lo mueve antes de leerlo: lo que el usuario toque mientras tanto queda para la próxima). Con `simular: 1` solo informa. Sin interfaz guarda el `.blend` al acabar; con MCP, guarda versión tú.
2. **Lleva cada valor aplicado a su `build/NN_fase.py`** (la llamada a `material()`, `luz()` o `camara()`). El código es la fuente de verdad: si no, el próximo `build` deshace el ajuste.
3. Lee el informe: lo que quedó en `omitidos` (color con textura, rugosidad conectada a otros nodos, nombres que ya no existen) díselo al usuario en una línea.
4. Guarda versión y vuelve a exportar: el visor se recarga con los valores nuevos.

**Probar el visor sin Blender:** `python3 <skill>/scripts/visor/prueba/crear_proyecto_prueba.py <carpeta>` crea un proyecto con mesa, silla, taza, lámpara, luces y cámara, y una `biblioteca/` de 20 assets en subcarpetas para probar la galería.

## Ejecutar

- **Con MCP:** manda una sola línea a la herramienta de ejecutar código:
  ```python
  exec(open(r"/ruta/absoluta/build/02_modelado.py", encoding="utf-8").read(), {"__name__": "__main__"})
  ```
  Los scripts del skill están en `<skill>/scripts/`; en `open()` pon la ruta absoluta (expande `~`) con barras `/` también en Windows, y siempre `encoding="utf-8"` (los scripts llevan tildes y en Windows fallan sin él). Las opciones van en el diccionario:
  ```python
  exec(open(r"<skill>/scripts/render_vistas.py", encoding="utf-8").read(),
       {"__name__": "__main__", "DIRECTOR_ARGS": {"salida": "/ruta/proyecto/renders/revision", "motor": "eevee"}})
  ```
  Ambos imprimen su resultado entre marcas (`DIRECTOR_…_INICIO` / `_FIN`) y `inspeccion.py` además lo guarda en `inspeccion.json` dentro de `salida`.
  Si los scripts del skill fallan en tu versión de Blender, arréglalos donde se mantienen: si existe `~/blender-director` (el repositorio), ahí; si el skill vino instalado como plugin (su ruta está dentro de una caché de plugins), no lo edites, porque se pierde al actualizar: arregla una copia en el proyecto para seguir y dile al usuario qué falla para llevarlo al repositorio.
  Scripts largos en un archivo, no pegados en el mensaje: se ven, se versionan y no se cortan.
- **Sin interfaz (Bash):**
  ```bash
  "$BLENDER" -b --factory-startup -P build/01_blockout.py      # fase 1: escena de fábrica; empieza con limpiar_escena()
  "$BLENDER" -b versiones/escena_v01.blend -P build/02_modelado.py
  "$BLENDER" -b versiones/escena_v02.blend -P <skill>/scripts/render_vistas.py -- --salida renders/revision
  ```
  En Windows (PowerShell): `& "C:\Program Files\Blender Foundation\Blender 4.2\blender.exe" -b ... -P ...`.
  Recuerda que sin interfaz los cambios no se guardan solos: el `build/` de cada fase termina guardando su versión. `--factory-startup` evita que los add-ons y la escena de inicio del usuario se cuelen en la fase 1.
- **Python que puede colgar Blender** (bucles enormes, Booleans sobre mallas densas, subdivisión alta): guarda versión antes.

## Assets externos

- **Si el MCP los ofrece:** Poly Haven (HDRI, texturas, modelos; CC0), Sketchfab (mira la licencia de cada modelo), Hyper3D/Hunyuan3D (generados). Úsalos para lo orgánico o lo muy detallado.
- **Tras importar:** escala a medida real, origen en la base, `location.z` apoyado, nombre y colección según la convención, materiales revisados.
- **Licencias:** apunta cada asset en `CREDITOS.md` (nombre, autor, licencia, URL). CC-BY obliga a citar.
- **Seguridad:** no abras `.blend` descargados con auto-run de scripts activado; trata el código de skills, add-ons y assets de terceros como código ajeno y léelo antes.

## Al acabar

- Enseña el render final (y la hoja de vistas si ayuda), con un resumen por fase y lo que no se pudo comprobar.
- Recuerda la URL del visor: ahí puede repasar cada fase en `visor/historial/` y seguir ajustando.
- Pregunta una sola cosa: si quiere ajustes, otra toma de cámara o animación.
- Ofrece borrar `renders/revision/` y versiones intermedias si va justo de disco.

## Referencias

| Archivo | Cuándo |
|---|---|
| `references/arte-plantilla.md` | Al escribir ARTE.md |
| `references/calidad.md` | Al planificar y en cada revisión: lo que delata un 3D hecho por IA, medidas reales, materiales, luz, cámara, composición |
| `references/recetas-bpy.md` | Antes de escribir cada `build/*.py`: cambios de API por versión y recetas probadas |
| `references/critico.md` | Al lanzar el subagente crítico |
| `references/subagentes.md` | Fase 2 con 4 o más objetos independientes: ventanas, puertos y encargo de cada subagente |
| `scripts/inspeccion.py` | En cada vuelta de revisión (siempre con `salida`; lee `plan.json`) |
| `scripts/render_vistas.py` | En cada vuelta de revisión (`clay: 1` en la fase 2) y para el render final (`final: 1`) |
| `scripts/exportar_glb.py` | Al cerrar cada fase: exporta al visor |
| `scripts/aplicar_ajustes.py` | Al empezar cada fase si existe `ajustes.json` |
| `scripts/blender_ventanas.py` | Modelado con subagentes: abre ventanas con su puerto (`abrir`), les manda código (`ejecutar`), `estado`, `cerrar` |
| `scripts/mcp_puerto_blender.py` | Lo carga `blender_ventanas.py` dentro de cada ventana para arrancar el puente MCP en su puerto; no se usa a mano |
| `scripts/visor/servidor.py` | Al empezar: sirve el visor (`index.html`, `app.js`, Three.js r160 en `vendor/`) |
| `scripts/visor/prueba/crear_proyecto_prueba.py` | Para probar el visor sin Blender |

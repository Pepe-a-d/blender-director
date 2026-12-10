# blender-director

Skill para Claude Code que dirige a Claude como artista 3D en Blender, para que las escenas no salgan como «primitivas pegadas».

- **Ficha de arte** (`ARTE.md`) con paleta, materiales, luz y cámara en valores concretos, más imágenes de referencia.
- **Plan** con medidas reales (`plan.json`, que se comprueba en cada vuelta) y un blockout que apruebas una vez.
- **Modelado en paralelo:** con 4 o más objetos, un subagente por asset, cada uno con su ventana de Blender y su puerto MCP (sirve con MCP for Blender y con el oficial de Blender Lab), y la sesión principal los junta.
- **Modo rápido** para cambios pequeños y **auditoría** para escenas que ya existen.
- **Cinco fases** (blockout → modelado → materiales → luz y cámara → render). Cada una es un script `build/NN_fase.py`, así que la escena se puede rehacer desde cero.
- **Revisión en cada fase:** `inspeccion.py` mide objetos que flotan o se atraviesan, escala sin aplicar, materiales por defecto…; `render_vistas.py` renderiza 4 vistas en una hoja; un subagente crítico da nota y correcciones.
- **Visor 3D local** en el navegador: galería de miniaturas con buscador y filtros, el proyecto todo junto u objeto por objeto, giras y haces zoom, y ajustas materiales, luces y cámara. Los cambios se guardan en `ajustes.json` y Claude los aplica en Blender.

Funciona con [Blender MCP](https://github.com/ahujasid/blender-mcp), con el MCP oficial de Blender Lab o con Blender sin interfaz desde la terminal.

## Instalar

### Como plugin (recomendado)

En Claude Code:

```
/plugin marketplace add Pepe-a-d/blender-director
/plugin install blender-director@blender-director
```

Para actualizar más adelante: `/plugin marketplace update blender-director`.

### A mano

Clona el repo y copia (o enlaza) la carpeta de la skill en tus skills de usuario.

**Windows (PowerShell):**

```powershell
git clone https://github.com/Pepe-a-d/blender-director.git $HOME\blender-director
New-Item -ItemType Directory -Force $HOME\.claude\skills | Out-Null
Copy-Item -Recurse $HOME\blender-director\skills\blender-director $HOME\.claude\skills\
```

**macOS / Linux:**

```bash
git clone https://github.com/Pepe-a-d/blender-director.git ~/blender-director
mkdir -p ~/.claude/skills && ln -s ~/blender-director/skills/blender-director ~/.claude/skills/blender-director
```

## Requisitos

- **Blender 4.2 o superior** (probado de sintaxis contra la API de 4.2–5.x).
- Un **Blender MCP** conectado a Claude, o Blender instalado para usarlo sin interfaz.
- **Python 3.8+** para el visor (solo biblioteca estándar; en Windows, `python` o `py`).
- Un navegador con **WebGL** (Chrome, Edge, Firefox o Safari) para ver el 3D.

## Usar

Pídele a Claude algo de Blender, por ejemplo:

> Hazme en Blender una taza de cerámica sobre una mesa de madera con luz de tarde.

La skill se activa sola. Para abrir el visor a mano:

```bash
python skills/blender-director/scripts/visor/servidor.py "<carpeta del proyecto>" --abrir
```

Para probar el visor sin Blender:

```bash
python skills/blender-director/scripts/visor/prueba/crear_proyecto_prueba.py proyecto_prueba
python skills/blender-director/scripts/visor/servidor.py proyecto_prueba --abrir
```

## Estado

- El visor y su servidor están probados en un navegador con WebGL, con un proyecto de prueba.
- Los scripts que corren dentro de Blender (`inspeccion.py`, `render_vistas.py`, `exportar_glb.py`, `aplicar_ajustes.py`) aún **no se han ejecutado en un Blender real**. La skill le pide a Claude que, si fallan en tu versión, los arregle en la propia skill.

## Licencia

MIT. Incluye [three.js](https://threejs.org) r160 (MIT) en `skills/blender-director/scripts/visor/vendor/`.

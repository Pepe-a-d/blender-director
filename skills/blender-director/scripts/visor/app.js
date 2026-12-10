// Visor 3D de blender-director: archivos, carpetas y objetos de un proyecto de
// Blender, con ajustes de materiales, luces y cámara que se guardan en ajustes.json.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { RectAreaLightUniformsLib } from 'three/addons/lights/RectAreaLightUniformsLib.js';
import { RectAreaLightHelper } from 'three/addons/helpers/RectAreaLightHelper.js';

// ───────────────────────── utilidades ─────────────────────────
const $ = (s) => document.querySelector(s);
function h(tag, attrs = {}, ...hijos) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'class') el.className = v;
    else if (k in el && k !== 'list') el[k] = v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  for (const c of hijos.flat()) if (c !== null && c !== undefined && c !== false) el.append(c.nodeType ? c : String(c));
  return el;
}
const red = (x, n = 3) => Math.round(x * 10 ** n) / 10 ** n;
// Blender (Z arriba) ⇄ glTF/three (Y arriba)
const b2t = (v) => new THREE.Vector3(v[0], v[2], -v[1]);
const t2b = (v) => [red(v.x), red(-v.z), red(v.y)];
const rutaURL = (r) => '/proyecto/' + r.split('/').map(encodeURIComponent).join('/');
const ICONOS = {
  cubo: 'M12 2.5 3.5 7.2v9.6l8.5 4.7 8.5-4.7V7.2z M3.5 7.2 12 12l8.5-4.8 M12 12v9.5',
  galeria: 'M4 4h6.5v6.5H4z M13.5 4H20v6.5h-6.5z M4 13.5h6.5V20H4z M13.5 13.5H20V20h-6.5z',
  encuadrar: 'M4 9V4h5 M15 4h5v5 M20 15v5h-5 M9 20H4v-5 M12 9.5v5 M9.5 12h5',
  camara: 'M3 8.5h3.5L8.5 5.5h7l2 3H21v11H3z M8.5 13.5a3.5 3.5 0 1 0 7 0a3.5 3.5 0 1 0-7 0',
  planta: 'M4 4h16v16H4z M4 12.5h7.5V20 M12.5 4v5.5H20',
  maqueta: 'M3 11.5 12 4l9 7.5 M5.5 9.5V20h13V9.5 M10 20v-5.5h4V20',
  malla: 'M12 3 4 7.5v9L12 21l8-4.5v-9z M4 7.5l16 9 M20 7.5l-16 9 M12 3v18',
  rejilla: 'M3 3h18v18H3z M3 9h18 M3 15h18 M9 3v18 M15 3v18',
  sombras: 'M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18z M12 3v18 M12 7.5h7 M12 12h9 M12 16.5h7',
  luces: 'M9 18h6 M10 21h4 M12 3a6 6 0 0 0-3.8 10.6c.6.6.8 1.3.8 2.4h6c0-1.1.2-1.8.8-2.4A6 6 0 0 0 12 3z',
  fondo: 'M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18z M12 3v18 M12 3a9 9 0 0 1 0 18',
  igualar: 'M3 20h18 M4.5 17V10h6v7 M13.5 17v-7h6v7',
  sol: 'M12 8.5a3.5 3.5 0 1 0 0 7a3.5 3.5 0 1 0 0-7z M12 2.5v2 M12 19.5v2 M2.5 12h2 M19.5 12h2 M5.3 5.3l1.4 1.4 M17.3 17.3l1.4 1.4 M5.3 18.7l1.4-1.4 M17.3 6.7l1.4-1.4',
  recargar: 'M20 12a8 8 0 1 1-2.4-5.7 M20 4v5h-5',
  carpeta: 'M3 6.5A1.5 1.5 0 0 1 4.5 5h4.6l2 2.2h8.4A1.5 1.5 0 0 1 21 8.7V18a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 18z',
  chevron: 'M9 5.5 15.5 12 9 18.5',
  ojo: 'M2 12s3.6-6.5 10-6.5S22 12 22 12s-3.6 6.5-10 6.5S2 12 2 12z M9 12a3 3 0 1 0 6 0a3 3 0 1 0-6 0',
  'ojo-no': 'M3 3l18 18 M10.6 5.6A9.6 9.6 0 0 1 12 5.5c6.4 0 10 6.5 10 6.5a16 16 0 0 1-3 3.7 M6.6 6.8C3.8 8.6 2 12 2 12s3.6 6.5 10 6.5a9.5 9.5 0 0 0 4.7-1.2',
  buscar: 'M10.5 17.5a7 7 0 1 0 0-14a7 7 0 1 0 0 14z M20.5 20.5l-5-5',
  capas: 'M12 3 2.5 8 12 13l9.5-5z M2.5 12.5 12 17.5l9.5-5 M2.5 16.5 12 21.5l9.5-5',
  esfera: 'M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18z M3.5 10.5c3 2 14 2 17 0 M8 6.5a4 4 0 0 1 3-1.5',
};
function svg(nombre) {
  const t = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  t.setAttribute('viewBox', '0 0 24 24'); t.setAttribute('class', 'i'); t.setAttribute('aria-hidden', 'true');
  t.innerHTML = `<path d="${ICONOS[nombre] || ''}"/>`;
  return t;
}
const sinExt = (n) => n.replace(/\.(glb|gltf)$/i, '');
const tamTexto = (b) => (b > 1e6 ? (b / 1e6).toFixed(1) + ' MB' : Math.max(1, Math.round(b / 1e3)) + ' kB');
function haceCuanto(seg) {
  const d = Date.now() / 1000 - seg;
  if (d < 60) return 'ahora';
  if (d < 3600) return `hace ${Math.round(d / 60)} min`;
  if (d < 86400) return `hace ${Math.round(d / 3600)} h`;
  if (d < 86400 * 30) return `hace ${Math.round(d / 86400)} d`;
  return new Date(seg * 1000).toLocaleDateString('es-ES', { day: 'numeric', month: 'short' });
}
const hora = () => new Date().toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit', second: '2-digit' });

function kelvinHex(k) {
  const t = k / 100;
  let r = t <= 66 ? 255 : 329.698727446 * Math.pow(t - 60, -0.1332047592);
  let g = t <= 66 ? 99.4708025861 * Math.log(t) - 161.1195681661 : 288.1221695283 * Math.pow(t - 60, -0.0755148492);
  let b = t >= 66 ? 255 : t <= 19 ? 0 : 138.5177312231 * Math.log(t - 10) - 305.0447927307;
  const c = (x) => Math.round(Math.min(255, Math.max(0, x))).toString(16).padStart(2, '0');
  return '#' + c(r) + c(g) + c(b);
}

let avisoT;
function aviso(texto, mal = false, ms = 3500) {
  const el = $('#aviso');
  el.textContent = texto; el.className = mal ? 'mal' : ''; el.style.display = 'block';
  clearTimeout(avisoT); avisoT = setTimeout(() => (el.style.display = 'none'), ms);
}

// ───────────────────────── estado ─────────────────────────
const OPC_DEF = { maqueta: true, malla: false, rejilla: true, sombras: true, ayudantes: true, igualar: true, fondo: 0, exposicion: 1, ambiente: 0.5, orden: 'nombre', plegadas: [] };
const S = {
  estado: null, firmaArchivos: '',
  ajustes: {}, ajustesConocido: null, pendiente: false, guardando: 0, ultimoGuardado: 0, guardarT: null,
  vista: { modo: null, ruta: null }, cargados: new Map(),
  raiz: null, objetos: [], materiales: new Map(), info: null, rutaInfo: null, camaraGltf: null,
  luces: [], centro: new THREE.Vector3(), radio: 1,
  seleccion: null, aislado: null, ocultos: new Set(), matActual: null, luzActiva: null,
  vistaCamara: false, etiquetas: [], cargando: false,
  galeria: { abierta: false, carpeta: '', sub: null, q: '' }, filtroArchivos: '',
  opc: { ...OPC_DEF, ...JSON.parse(localStorage.getItem('director-visor') || '{}') },
};
const guardarOpc = () => localStorage.setItem('director-visor', JSON.stringify(S.opc));
const FONDOS = ['#1d1f23', '#c4c8ce', '#5a5f66'];

// ───────────────────────── three ─────────────────────────
const lienzo = $('#lienzo');
// Sin WebGL (algunos navegadores integrados) los paneles siguen funcionando; solo no se dibuja.
let renderer = null;
try {
  renderer = new THREE.WebGLRenderer({ canvas: lienzo, antialias: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.toneMapping = THREE.AgXToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
} catch (e) {
  renderer = null;
  console.warn('Sin WebGL:', e.message);
}
RectAreaLightUniformsLib.init();

const escena = new THREE.Scene();
if (renderer) {
  const pmrem = new THREE.PMREMGenerator(renderer);
  escena.environment = pmrem.fromScene(new RoomEnvironment(renderer), 0.04).texture;
}

const camara = new THREE.PerspectiveCamera(40, 1, 0.01, 5000);
camara.position.set(4, 3, 6);
const controles = new OrbitControls(camara, lienzo);
controles.enableDamping = true;
controles.dampingFactor = 0.12;
controles.screenSpacePanning = true;
controles.addEventListener('start', () => salirVistaCamara());

const extras = new THREE.Group(); // luces, ayudantes, rejilla: lo que no es del modelo
escena.add(extras);
let rejilla = null;
let cajaSel = null;

function tamano() {
  const r = lienzo.parentElement.getBoundingClientRect();
  renderer?.setSize(r.width, r.height, false);
  camara.aspect = r.width / Math.max(1, r.height);
  if (S.vistaCamara) ponerVistaCamara(false); else camara.updateProjectionMatrix();
}
new ResizeObserver(tamano).observe(lienzo.parentElement);

function bucle() {
  requestAnimationFrame(bucle);
  if (S.galeria.abierta) return; // la galería tapa el lienzo: no gastar GPU
  controles.update();
  if (cajaSel) cajaSel.update();
  aplicarCorte();
  actualizarEtiquetas();
  renderer?.render(escena, camara);
}

function aplicarOpciones() {
  if (renderer) renderer.toneMappingExposure = S.opc.exposicion;
  escena.background = new THREE.Color(FONDOS[S.opc.fondo % FONDOS.length]);
  if (renderer) renderer.shadowMap.enabled = S.opc.sombras;
  for (const l of S.luces) if (l.luz.shadow) l.luz.castShadow = S.opc.sombras && !l.luz.isRectAreaLight;
  if (rejilla) rejilla.visible = S.opc.rejilla;
  for (const l of S.luces) if (l.ayudante) l.ayudante.visible = S.opc.ayudantes && !S.vistaCamara;
  for (const mats of S.materiales.values()) for (const m of mats) {
    m.wireframe = S.opc.malla;
    if ('envMapIntensity' in m) m.envMapIntensity = S.opc.ambiente;
    m.needsUpdate = true;
  }
  const marcar = { '#btn-maqueta': S.opc.maqueta, '#btn-malla': S.opc.malla, '#btn-rejilla': S.opc.rejilla, '#btn-sombras': S.opc.sombras, '#btn-ayudantes': S.opc.ayudantes, '#btn-igualar': S.opc.igualar };
  for (const [sel, on] of Object.entries(marcar)) $(sel).classList.toggle('on', on);
  $('#exposicion').value = S.opc.exposicion;
  $('#ambiente').value = S.opc.ambiente;
  guardarOpc();
}

// ───────────────────────── servidor ─────────────────────────
async function api(ruta, opciones) {
  const r = await fetch(ruta, { cache: 'no-store', ...opciones });
  if (!r.ok) throw new Error(`${ruta}: ${r.status}`);
  return r.json();
}

async function cargarAjustes() {
  try { S.ajustes = await api('/api/ajustes'); } catch { S.ajustes = {}; }
  if (!S.ajustes || typeof S.ajustes !== 'object' || S.ajustes.error) S.ajustes = {};
}

function cambiar(camino, valor) {
  let o = S.ajustes;
  for (const k of camino.slice(0, -1)) o = o[k] ??= {};
  o[camino.at(-1)] = valor;
  S.ajustes.version = 1;
  S.ajustes.origen = S.vista.ruta;
  S.ajustes.actualizado = new Date().toISOString();
  clearTimeout(S.guardarT);
  S.pendiente = true;
  S.guardarT = setTimeout(guardarAjustes, 350);
  ponerGuardado('Sin guardar…');
}

async function guardarAjustes() {
  S.pendiente = false;
  S.guardando++;
  try {
    const r = await api('/api/ajustes', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(S.ajustes),
    });
    S.ajustesConocido = r.cambio;
    S.ultimoGuardado = Date.now();
    ponerGuardado(`Guardado en ajustes.json · ${hora()}`, 'ok');
  } catch (e) {
    ponerGuardado('No se pudo guardar: ' + e.message, 'mal');
  } finally { S.guardando--; }
}

function ponerGuardado(texto, clase = '') {
  const el = $('#guardado'); el.textContent = texto; el.className = clase;
}

function cuentaAjustes() {
  const a = S.ajustes;
  return Object.keys(a.materiales || {}).length + Object.keys(a.luces || {}).length + (a.camara ? 1 : 0);
}

// ───────────────────────── carga ─────────────────────────
const cargador = new GLTFLoader();

function liberar(obj) {
  obj.traverse((o) => {
    if (o.geometry) o.geometry.dispose();
    const mats = o.material ? (Array.isArray(o.material) ? o.material : [o.material]) : [];
    for (const m of mats) {
      for (const v of Object.values(m)) if (v && v.isTexture) v.dispose();
      m.dispose();
    }
  });
}

function limpiar() {
  if (S.raiz) { escena.remove(S.raiz); liberar(S.raiz); }
  for (const l of S.luces) { extras.remove(l.luz); if (l.luz.target) extras.remove(l.luz.target); if (l.ayudante) { extras.remove(l.ayudante); l.ayudante.dispose?.(); } }
  for (const e of S.etiquetas) e.el.remove();
  if (cajaSel) { escena.remove(cajaSel); cajaSel = null; }
  Object.assign(S, { raiz: null, objetos: [], materiales: new Map(), info: null, rutaInfo: null, camaraGltf: null,
    luces: [], etiquetas: [], seleccion: null, aislado: null });
  S.cargados = new Map();
  S.corte = null;
  S.horneado = false;
  $('#btn-maqueta').style.display = 'none';
}

function infoMasCercano(ruta) {
  const escenas = new Map((S.estado?.escenas || []).map((e) => [e.carpeta, e]));
  let carpeta = ruta.includes('/') ? ruta.slice(0, ruta.lastIndexOf('/')) : '';
  for (;;) {
    if (escenas.has(carpeta)) return escenas.get(carpeta);
    if (!carpeta) return null;
    carpeta = carpeta.includes('/') ? carpeta.slice(0, carpeta.lastIndexOf('/')) : '';
  }
}

function prepararModelo(gltf) {
  const raiz = gltf.scene;
  const json = gltf.parser.json;
  raiz.traverse((o) => {
    const asoc = gltf.parser.associations.get(o);
    if (asoc && asoc.nodes !== undefined) o.userData.nombreBlender = json.nodes[asoc.nodes]?.name || o.name;
    if (o.isMesh) {
      o.castShadow = o.receiveShadow = true;
      // Luz horneada en Cycles (materiales «Horneado_*»): la textura ya es la imagen final, con la
      // gestión de color de Blender; se muestra tal cual, sin luces ni tone mapping del visor.
      const horneado = (m) => m && /^Horneado_/.test(m.name || '') && m.emissiveMap;
      if ([].concat(o.material).some(horneado)) {
        const conv = (m) => horneado(m) ? new THREE.MeshBasicMaterial({ name: m.name, map: m.emissiveMap, toneMapped: false }) : m;
        o.material = Array.isArray(o.material) ? o.material.map(conv) : conv(o.material);
        o.castShadow = o.receiveShadow = false;
        S.horneado = true;
      }
      for (const m of Array.isArray(o.material) ? o.material : [o.material]) {
        const n = m.name || '(sin nombre)';
        if (!S.materiales.has(n)) S.materiales.set(n, []);
        if (!S.materiales.get(n).includes(m)) S.materiales.get(n).push(m);
      }
    }
  });
  return raiz;
}

function limitesDe(obj) {
  const caja = new THREE.Box3().setFromObject(obj);
  if (caja.isEmpty()) return { caja, centro: new THREE.Vector3(), radio: 1 };
  const esfera = caja.getBoundingSphere(new THREE.Sphere());
  return { caja, centro: esfera.center, radio: Math.max(esfera.radius, 0.01) };
}

function ponerRejilla(radio) {
  if (rejilla) { extras.remove(rejilla); rejilla.geometry.dispose(); }
  const paso = radio < 0.6 ? 0.1 : radio < 6 ? 1 : radio < 60 ? 5 : 10;
  const tam = Math.max(paso * 10, Math.ceil((radio * 4) / paso) * paso);
  rejilla = new THREE.GridHelper(tam, Math.min(400, Math.round(tam / paso)), 0x666666, 0x3a3d42);
  rejilla.material.transparent = true; rejilla.material.opacity = 0.55;
  rejilla.visible = S.opc.rejilla;
  rejilla.userData.extra = true;
  extras.add(rejilla);
}

async function abrirArchivo(ruta, { conservar = false } = {}) {
  const item = S.estado?.modelos.find((m) => m.ruta === ruta);
  if (!item) return aviso('No existe: ' + ruta, true);
  if (!conservar && S.galeria.abierta) cerrarGaleria({ abrir: false });
  const vistaPrevia = conservar ? guardarVista() : null;
  S.cargando = true;
  let gltf;
  try { gltf = await cargador.loadAsync(rutaURL(ruta) + '?v=' + item.cambio); }
  catch (e) { S.cargando = false; return aviso('No se pudo abrir ' + ruta + ': ' + e.message, true, 6000); }
  limpiar();
  S.vista = { modo: 'archivo', ruta };
  ponerHash();
  S.cargados.set(ruta, item.cambio);
  S.raiz = prepararModelo(gltf);
  escena.add(S.raiz);

  // Info de escena (luces y cámara de Blender)
  const inf = infoMasCercano(ruta);
  if (inf) {
    try {
      S.info = await api(rutaURL(inf.ruta) + '?v=' + inf.cambio);
      S.rutaInfo = inf.ruta;
      S.cargados.set(inf.ruta, inf.cambio);
    } catch { S.info = null; }
  }
  if (S.info) { // las luces vienen de escena.json: fuera las del .glb, si hubiera
    const sobrantes = [];
    S.raiz.traverse((o) => { if (o.isLight) sobrantes.push(o); });
    sobrantes.forEach((o) => o.parent.remove(o));
  }
  if (gltf.cameras?.length) S.camaraGltf = gltf.cameras[0];
  prepararCorte();

  const lim = limitesDe(S.raiz);
  S.centro.copy(lim.centro); S.radio = lim.radio;
  ponerRejilla(S.radio);
  construirLuces();
  aplicarAjustesMateriales();
  listarObjetos();
  aplicarOpciones();
  if (vistaPrevia) restaurarVista(vistaPrevia); else encuadrar(S.raiz);
  pintarPaneles();
  pintarArchivos();
  barraEstado();
  S.cargando = false;
}

async function abrirCarpeta(carpeta, { conservar = false, sub = null, q = '' } = {}) {
  const items = filtrarModelos(carpeta, sub, q).slice(0, 60);
  if (!items.length) return aviso('No hay modelos en ' + (carpeta || 'el proyecto'), true);
  if (!conservar && S.galeria.abierta) cerrarGaleria({ abrir: false });
  const vistaPrevia = conservar ? guardarVista() : null;
  S.cargando = true;
  const resultados = await Promise.allSettled(items.map((m) => cargador.loadAsync(rutaURL(m.ruta) + '?v=' + m.cambio)));
  limpiar();
  S.vista = { modo: 'carpeta', ruta: carpeta, sub, q };
  ponerHash();
  S.raiz = new THREE.Group();
  escena.add(S.raiz);

  const piezas = [];
  resultados.forEach((r, i) => {
    S.cargados.set(items[i].ruta, items[i].cambio);
    if (r.status !== 'fulfilled') return aviso('Falló ' + items[i].nombre, true);
    const modelo = prepararModelo(r.value);
    modelo.traverse((o) => { if (o.isLight) o.visible = false; });
    const caja = new THREE.Box3().setFromObject(modelo);
    const envoltorio = new THREE.Group();
    envoltorio.userData.rutaArchivo = items[i].ruta;
    envoltorio.add(modelo);
    if (!caja.isEmpty()) {
      const c = caja.getCenter(new THREE.Vector3());
      modelo.position.sub(new THREE.Vector3(c.x, caja.min.y, c.z));
    }
    const tam = caja.isEmpty() ? new THREE.Vector3(1, 1, 1) : caja.getSize(new THREE.Vector3());
    if (S.opc.igualar) { // cada pieza cabe en 1 m: para comparar formas, no tamaños
      const f = 1 / Math.max(tam.x, tam.y, tam.z, 1e-4);
      envoltorio.scale.setScalar(f);
      tam.multiplyScalar(f);
    }
    piezas.push({ envoltorio, tam, item: items[i] });
  });
  const celda = Math.max(...piezas.map((p) => Math.max(p.tam.x, p.tam.z)), 0.1) * 1.35;
  const cols = Math.ceil(Math.sqrt(piezas.length));
  piezas.forEach((p, i) => {
    const x = (i % cols) - (cols - 1) / 2, z = Math.floor(i / cols) - (Math.ceil(piezas.length / cols) - 1) / 2;
    p.envoltorio.position.set(x * celda, 0, z * celda);
    S.raiz.add(p.envoltorio);
    const el = h('div', { class: 'etiqueta' }, sinExt(p.item.nombre));
    $('#etiquetas').append(el);
    S.etiquetas.push({ el, ancla: new THREE.Vector3(x * celda, p.tam.y * 1.05, z * celda) });
  });

  const lim = limitesDe(S.raiz);
  S.centro.copy(lim.centro); S.radio = lim.radio;
  ponerRejilla(S.radio);
  construirLuces();
  aplicarAjustesMateriales();
  listarObjetos();
  aplicarOpciones();
  if (vistaPrevia) restaurarVista(vistaPrevia); else encuadrar(S.raiz);
  pintarPaneles();
  pintarArchivos();
  barraEstado();
  S.cargando = false;
}

function recargarVista() {
  if (S.vista.modo === 'archivo') return abrirArchivo(S.vista.ruta, { conservar: true });
  if (S.vista.modo === 'carpeta') return abrirCarpeta(S.vista.ruta, { conservar: true, sub: S.vista.sub, q: S.vista.q });
}

function guardarVista() {
  return {
    pos: camara.position.clone(), obj: controles.target.clone(), fov: camara.fov, vc: S.vistaCamara,
    sel: S.seleccion?.userData.nombreBlender, ais: S.aislado?.userData.nombreBlender,
    mat: S.matActual, luz: S.luzActiva,
  };
}
function restaurarVista(v) {
  camara.position.copy(v.pos); controles.target.copy(v.obj); camara.fov = v.fov; camara.updateProjectionMatrix();
  S.matActual = S.materiales.has(v.mat) ? v.mat : null;
  S.luzActiva = v.luz;
  const buscar = (n) => S.objetos.find((o) => o.nombre === n)?.obj;
  if (v.sel) seleccionar(buscar(v.sel), { silencio: true });
  if (v.ais && buscar(v.ais)) aislar(buscar(v.ais), { encuadre: false });
  if (v.vc) ponerVistaCamara(false);
}

// ───────────────────────── luces ─────────────────────────
// Conversión aproximada de unidades de Blender a three (luces físicas):
//   punto/foco: W → cd = W / (4π²); sol: W/m² → lux (1:1); área: W → nit = W / (π² · área)
function intensidad(d) {
  const e = d.energia ?? 10;
  switch (d.tipo) {
    case 'SUN': return e;
    case 'AREA': return e / (Math.PI ** 2 * Math.max(1e-4, (d.tamano || 1) * (d.tamano_y || d.tamano || 1)));
    default: return e / (4 * Math.PI ** 2);
  }
}

function datosLuz(base) {
  return { ...base, ...(S.ajustes.luces?.[base.nombre] || {}) };
}

function crearLuz(base) {
  const d = datosLuz(base);
  const pos = b2t(d.posicion || [0, 0, 3]);
  const dir = b2t(d.direccion || [0, 0, -1]).normalize();
  const color = new THREE.Color(d.color || '#ffffff');
  let luz, ayudante = null;
  const r = S.radio;
  if (d.tipo === 'SUN') {
    luz = new THREE.DirectionalLight(color, intensidad(d));
    luz.position.copy(S.centro).addScaledVector(dir, -r * 3);
    luz.target.position.copy(S.centro);
    const sc = luz.shadow.camera; sc.left = sc.bottom = -r * 1.5; sc.right = sc.top = r * 1.5; sc.near = 0.01; sc.far = r * 8;
    ayudante = new THREE.ArrowHelper(dir, luz.position, r * 0.6, 0xffcc44, r * 0.12, r * 0.06);
  } else if (d.tipo === 'SPOT') {
    luz = new THREE.SpotLight(color, intensidad(d), 0, (d.angulo || Math.PI / 4) / 2, d.difuminado ?? 0.15, 2);
    luz.position.copy(pos);
    luz.target.position.copy(pos).add(dir);
  } else if (d.tipo === 'AREA') {
    const w = d.tamano || 1, alto = d.forma === 'RECTANGLE' || d.forma === 'ELLIPSE' ? (d.tamano_y || w) : w;
    luz = new THREE.RectAreaLight(color, intensidad({ ...d, tamano: w, tamano_y: alto }), w, alto);
    luz.position.copy(pos);
    luz.lookAt(pos.clone().add(dir));
    ayudante = new RectAreaLightHelper(luz);
    // solo el contorno: el panel relleno es un cuadrado blanco opaco que tapa el modelo.
    // Se oculta, no se quita: RectAreaLightHelper usa children[0] en cada fotograma y sin él se rompe el bucle de dibujo.
    for (const c of ayudante.children) if (c.isMesh) c.visible = false;
  } else {
    luz = new THREE.PointLight(color, intensidad(d), 0, 2);
    luz.position.copy(pos);
  }
  if (!ayudante) {
    ayudante = new THREE.Mesh(new THREE.SphereGeometry(Math.max(0.02, r * 0.025), 12, 8),
      new THREE.MeshBasicMaterial({ color: color, toneMapped: false }));
    ayudante.position.copy(luz.position);
  }
  if (luz.shadow && !luz.isRectAreaLight) {
    luz.castShadow = S.opc.sombras;
    luz.shadow.mapSize.set(1024, 1024);
    luz.shadow.bias = -0.0005; luz.shadow.normalBias = 0.02;
  }
  if (ayudante.isMesh || ayudante.isArrowHelper) extras.add(ayudante);
  else luz.add(ayudante);
  ayudante.visible = S.opc.ayudantes;
  ayudante.traverse?.((o) => (o.userData.extra = true));
  extras.add(luz);
  if (luz.target) extras.add(luz.target);
  return { nombre: base.nombre, base, luz, ayudante };
}

function construirLuces() {
  const lista = S.vista.modo === 'archivo' && S.info?.luces?.length ? S.info.luces : null;
  if (lista) {
    S.luces = lista.map(crearLuz);
  } else { // luces neutras de galería
    const r = S.radio;
    const clave = new THREE.DirectionalLight(0xffffff, 2.2);
    clave.position.copy(S.centro).add(new THREE.Vector3(r * 1.5, r * 2.5, r * 2));
    clave.target.position.copy(S.centro);
    clave.castShadow = S.opc.sombras;
    const sc = clave.shadow.camera; sc.left = sc.bottom = -r * 1.5; sc.right = sc.top = r * 1.5; sc.far = r * 10;
    clave.shadow.mapSize.set(2048, 2048); clave.shadow.bias = -0.0005; clave.shadow.normalBias = 0.02;
    const hemi = new THREE.HemisphereLight(0xffffff, 0x404040, 0.7);
    extras.add(clave, clave.target, hemi);
    S.luces = [{ nombre: null, luz: clave, ayudante: null, porDefecto: true }, { nombre: null, luz: hemi, ayudante: null, porDefecto: true }];
  }
  if (S.horneado) { // la luz ya está en las texturas: sin bolas de ayuda que tapen
    for (const l of S.luces) if (l.ayudante) { extras.remove(l.ayudante); l.ayudante.dispose?.(); l.ayudante = null; }
    aviso('Luz horneada en Cycles: así se ve el render. Los cambios de luz del panel no se ven aquí.', false, 6000);
  }
}

function actualizarLuz(l) {
  const d = datosLuz(l.base);
  l.luz.color.set(d.color || '#ffffff');
  l.luz.intensity = intensidad(d.tipo === 'AREA' ? { ...d, tamano: l.luz.width, tamano_y: l.luz.height } : d);
  if (d.tipo !== 'SUN') {
    const pos = b2t(d.posicion);
    const dir = b2t(l.base.direccion || [0, 0, -1]).normalize();
    l.luz.position.copy(pos);
    if (l.luz.target) l.luz.target.position.copy(pos).add(dir);
    if (l.luz.isRectAreaLight) l.luz.lookAt(pos.clone().add(dir));
    if (l.ayudante?.isMesh && !l.ayudante.isLine) l.ayudante.position.copy(pos);
  }
  if (l.ayudante?.material?.color && l.ayudante.isMesh) l.ayudante.material.color.set(d.color || '#ffffff');
}

// ───────────────────────── materiales ─────────────────────────
function aplicarMaterial(m, a) {
  if (a.color) m.color?.set(a.color);
  if (a.rugosidad !== undefined && 'roughness' in m) m.roughness = a.rugosidad;
  if (a.metal !== undefined && 'metalness' in m) m.metalness = a.metal;
  if (a.emision) m.emissive?.set(a.emision);
  if (a.emision_fuerza !== undefined && 'emissiveIntensity' in m) m.emissiveIntensity = a.emision_fuerza;
}
function aplicarAjustesMateriales() {
  for (const [n, a] of Object.entries(S.ajustes.materiales || {})) for (const m of S.materiales.get(n) || []) aplicarMaterial(m, a);
}

// ───────────────────────── objetos ─────────────────────────
function listarObjetos() {
  S.objetos = [];
  if (!S.raiz) return pintarObjetos();
  const visitar = (o, prof) => {
    let siguiente = prof;
    if (S.vista.modo === 'carpeta' && o.userData.rutaArchivo) {
      S.objetos.push({ obj: o, nombre: sinExt(o.userData.rutaArchivo.split('/').pop()), prof, archivo: o.userData.rutaArchivo });
      o.userData.esObjeto = true;
      return; // en carpeta, una fila por archivo
    }
    if (o !== S.raiz && o.userData.nombreBlender && !o.isLight && !o.isCamera) {
      let tieneMalla = false;
      o.traverse((x) => { if (x.isMesh) tieneMalla = true; });
      if (tieneMalla) {
        o.userData.esObjeto = true;
        S.objetos.push({ obj: o, nombre: o.userData.nombreBlender, prof });
        siguiente = prof + 1;
      }
    }
    for (const c of o.children) visitar(c, siguiente);
  };
  visitar(S.raiz, 0);
  pintarObjetos();
}

function objetoDe(o) {
  while (o && o !== S.raiz) { if (o.userData.esObjeto) return o; o = o.parent; }
  return null;
}

function materialesDe(obj) {
  const nombres = new Set();
  obj?.traverse((o) => { if (o.isMesh) for (const m of [].concat(o.material)) nombres.add(m.name || '(sin nombre)'); });
  return [...nombres];
}

function seleccionar(obj, { silencio = false } = {}) {
  S.seleccion = obj || null;
  if (cajaSel) { escena.remove(cajaSel); cajaSel = null; }
  if (obj) {
    cajaSel = new THREE.BoxHelper(obj, 0xf0a030);
    cajaSel.userData.extra = true;
    escena.add(cajaSel);
    const mats = materialesDe(obj);
    if (mats.length && !mats.includes(S.matActual)) S.matActual = mats[0];
  }
  pintarObjetos();
  if (!silencio) pintarMaterial();
}

function esDe(x, ancestro) { while (x) { if (x === ancestro) return true; x = x.parent; } return false; }

function visibilidad() {
  if (!S.raiz) return;
  S.raiz.traverse((o) => {
    if (!o.isMesh) return;
    const dueno = objetoDe(o);
    const oculto = dueno && [...S.ocultos].some((n) => esDe(o, S.objetos.find((x) => x.nombre === n)?.obj));
    const fueraDeAislado = S.aislado && !esDe(o, S.aislado);
    o.userData.visBase = !oculto && !fueraDeAislado;
    o.visible = o.userData.visBase;
  });
  aplicarCorte();
}

// ───────────────────────── maqueta ─────────────────────────
// En escenas de interior, quita el techo y los muros que quedan entre la cámara y la sala,
// como en una maqueta: se gira alrededor y siempre se ve el interior. Se reconoce por nombres.
const RE_ARQ = /^(techo|ceiling|pared|muro|wall|pilar|column|rodapie|skirting|ventana|window|puerta|door|cortina|curtain|interruptor|enchufe|exterior)/i;
const RE_SUELO = /^(suelo|floor)/i;
function nombreArq(o) {
  while (o && o !== S.raiz) {
    const n = o.userData.nombreBlender || o.name || '';
    if (RE_ARQ.test(n) || RE_SUELO.test(n)) return n;
    o = o.parent;
  }
  return '';
}
function prepararCorte() {
  S.corte = null;
  if (!S.raiz || S.vista.modo !== 'archivo') return;
  S.raiz.updateMatrixWorld(true);
  const suelos = [], arq = new THREE.Box3(), piezas = [];
  S.raiz.traverse((o) => {
    if (!o.isMesh) return;
    const n = nombreArq(o);
    if (!n) return;
    const b = new THREE.Box3().setFromObject(o);
    if (RE_SUELO.test(n)) { suelos.push(b); return; }
    if (/^exterior/i.test(n)) { piezas.push({ o, tipo: 'fuera' }); return; }
    arq.union(b);
    piezas.push({ o, b, n });
  });
  if (!piezas.length || !suelos.length) return;
  // el suelo interior (parqué) y no la losa que entra bajo los muros: el menor de los grandes
  const area = (b) => (b.max.x - b.min.x) * (b.max.z - b.min.z);
  const mayor = Math.max(...suelos.map(area));
  const suelo = suelos.filter((b) => area(b) >= mayor * 0.5).sort((a, b) => area(a) - area(b))[0];
  const alto = arq.isEmpty() ? suelo.max.y + 2.6 : arq.max.y;
  const sala = suelo.clone(); sala.max.y = alto;
  const tam = sala.getSize(new THREE.Vector3());
  const margen = Math.max(0.45, 0.15 * Math.min(tam.x, tam.z));
  for (const p of piezas) {
    if (p.tipo) continue;
    const c = p.b.getCenter(new THREE.Vector3()), s = p.b.getSize(new THREE.Vector3());
    if (/^(techo|ceiling)/i.test(p.n) || (s.y < 0.3 && c.y > alto - 0.3 && s.x > tam.x * 0.5)) { p.tipo = 'techo'; continue; }
    p.lados = [];
    if (c.x - sala.min.x < margen) p.lados.push(['x', -1, sala.min.x]);
    if (sala.max.x - c.x < margen) p.lados.push(['x', 1, sala.max.x]);
    if (c.z - sala.min.z < margen) p.lados.push(['z', -1, sala.min.z]);
    if (sala.max.z - c.z < margen) p.lados.push(['z', 1, sala.max.z]);
    p.tipo = p.lados.length ? 'muro' : 'dentro';
  }
  S.corte = { piezas, sala, alto };
  $('#btn-maqueta').style.display = '';
}
function aplicarCorte() {
  if (!S.corte) return;
  const on = S.opc.maqueta && !S.vistaCamara, cam = camara.position;
  for (const p of S.corte.piezas) {
    let tapa = false;
    if (on) {
      if (p.tipo === 'fuera') tapa = true;
      else if (p.tipo === 'techo') tapa = cam.y > S.corte.alto - 0.05;
      else if (p.tipo === 'muro') tapa = p.lados.some(([eje, sg, v]) => (sg < 0 ? cam[eje] < v : cam[eje] > v));
    }
    p.o.visible = (p.o.userData.visBase ?? true) && !tapa;
  }
}
function vistaPlanta() {
  salirVistaCamara();
  const caja = S.corte && S.opc.maqueta ? S.corte.sala : new THREE.Box3().setFromObject(S.raiz);
  const c = caja.getCenter(new THREE.Vector3()), t = caja.getSize(new THREE.Vector3());
  const medio = Math.max(t.x / camara.aspect, t.z) / 2;
  const dist = medio / Math.tan(THREE.MathUtils.degToRad(camara.fov) / 2) * 1.15 + caja.max.y - c.y;
  controles.target.set(c.x, caja.min.y, c.z);
  camara.position.set(c.x, caja.min.y + dist, c.z + 0.001);
  camara.updateProjectionMatrix();
}

function aislar(obj, { encuadre = true } = {}) {
  S.aislado = obj || null;
  if (obj && S.seleccion !== obj) seleccionar(obj, { silencio: false });
  visibilidad();
  pintarObjetos();
  if (encuadre) encuadrar(obj || S.raiz);
  barraEstado();
}

// ───────────────────────── cámara ─────────────────────────
function encuadrar(obj) {
  salirVistaCamara();
  let { centro, radio } = limitesDe(obj || S.raiz || escena);
  if (S.corte && S.opc.maqueta && (!obj || obj === S.raiz)) {
    const esf = S.corte.sala.getBoundingSphere(new THREE.Sphere());
    centro = esf.center; radio = esf.radius;
  }
  const dist = radio / Math.sin(THREE.MathUtils.degToRad(camara.fov) / 2) * 1.1;
  const dir = camara.position.clone().sub(controles.target);
  if (dir.lengthSq() < 1e-8) dir.set(1, 0.6, 1.4);
  dir.normalize();
  if (!obj || obj === S.raiz) dir.set(0.55, 0.45, 0.7).normalize();
  controles.target.copy(centro);
  camara.position.copy(centro).addScaledVector(dir, dist);
  camara.near = Math.max(0.001, radio / 1000); camara.far = Math.max(100, radio * 200);
  camara.updateProjectionMatrix();
}

function infoCamara() {
  const base = S.info?.camara;
  if (base) return { ...base, ...(S.ajustes.camara || {}) };
  if (S.camaraGltf) { // .glb sin escena.json: usar la cámara del archivo
    const c = S.camaraGltf; c.updateWorldMatrix(true, false);
    const pos = c.getWorldPosition(new THREE.Vector3());
    const dir = c.getWorldDirection(new THREE.Vector3());
    const aspecto = c.aspect || 16 / 9;
    const sensorV = 36 / aspecto;
    return { nombre: c.name || 'Camara', posicion: t2b(pos), mirar_a: t2b(pos.clone().addScaledVector(dir, S.radio * 2)),
      focal_mm: red(sensorV / 2 / Math.tan(THREE.MathUtils.degToRad(c.fov) / 2), 1), sensor_mm: 36, aspecto, soloLectura: true };
  }
  return null;
}

function fovVertical(ci) {
  const aspecto = ci.aspecto || 16 / 9;
  const sensor = ci.sensor_mm || 36;
  const ajuste = ci.sensor_fit || 'AUTO';
  const sensorV = ajuste === 'VERTICAL' || (ajuste === 'AUTO' && aspecto < 1) ? sensor : sensor / aspecto;
  return 2 * Math.atan(sensorV / 2 / (ci.focal_mm || 50));
}

function ponerVistaCamara(mover = true) {
  const ci = infoCamara();
  if (!ci) return aviso('Esta vista no tiene cámara de escena', true);
  S.vistaCamara = true;
  const pos = b2t(ci.posicion);
  const mira = ci.mirar_a ? b2t(ci.mirar_a) : pos.clone().add(b2t(ci.direccion || [0, 1, 0]));
  if (mover) { camara.position.copy(pos); controles.target.copy(mira); }
  // marco del render dentro del lienzo
  const r = lienzo.getBoundingClientRect();
  const aspR = ci.aspecto || 16 / 9, aspL = r.width / r.height;
  let w, alto;
  if (aspL >= aspR) { alto = r.height * 0.92; w = alto * aspR; } else { w = r.width * 0.92; alto = w / aspR; }
  const fovV = fovVertical(ci);
  camara.fov = THREE.MathUtils.radToDeg(2 * Math.atan(Math.tan(fovV / 2) * (r.height / alto)));
  camara.updateProjectionMatrix();
  const marco = $('#marco');
  Object.assign(marco.style, { display: 'block', width: w + 'px', height: alto + 'px',
    left: (r.width - w) / 2 + 'px', top: (r.height - alto) / 2 + 'px' });
  marco.querySelector('span').textContent = `${ci.nombre} · ${red(ci.focal_mm, 1)} mm`;
  $('#btn-camara').classList.add('on');
  for (const l of S.luces) if (l.ayudante) l.ayudante.visible = false;
}

function salirVistaCamara() {
  if (!S.vistaCamara) return;
  S.vistaCamara = false;
  $('#marco').style.display = 'none';
  $('#btn-camara').classList.remove('on');
  camara.fov = 40; camara.updateProjectionMatrix();
  for (const l of S.luces) if (l.ayudante) l.ayudante.visible = S.opc.ayudantes;
}

function vistaActualComoCamara() {
  const ci = infoCamara();
  if (!ci || ci.soloLectura) return aviso('No hay cámara de Blender (falta escena.json)', true);
  const r = lienzo.getBoundingClientRect();
  const aspR = ci.aspecto || 16 / 9, aspL = r.width / r.height;
  const alto = aspL >= aspR ? r.height * 0.92 : (r.width * 0.92) / aspR;
  const fovLienzo = THREE.MathUtils.degToRad(camara.fov);
  const fovV = 2 * Math.atan(Math.tan(fovLienzo / 2) * (S.vistaCamara ? alto / r.height : 1));
  const sensor = ci.sensor_mm || 36;
  const vertical = ci.sensor_fit === 'VERTICAL' || ((ci.sensor_fit || 'AUTO') === 'AUTO' && aspR < 1);
  const sensorV = vertical ? sensor : sensor / aspR;
  const focal = red(sensorV / 2 / Math.tan(fovV / 2), 1);
  cambiar(['camara'], { objeto: ci.nombre, posicion: t2b(camara.position), mirar_a: t2b(controles.target), focal_mm: focal });
  ponerVistaCamara(true);
  pintarCamara();
  aviso('Cámara actualizada desde la vista');
}

// ───────────────────────── paneles ─────────────────────────
function campo(etiqueta, { min, max, paso, valor, cambiado }, alCambiar) {
  const num = h('input', { type: 'number', min, max, step: paso, value: red(valor, 3) });
  const rango = h('input', { type: 'range', min, max, step: paso, value: valor });
  rango.addEventListener('input', () => { num.value = rango.value; alCambiar(parseFloat(rango.value)); });
  num.addEventListener('change', () => { const v = parseFloat(num.value); if (!isNaN(v)) { rango.value = v; alCambiar(v); } });
  return h('div', { class: 'campo' }, h('span', { class: cambiado ? 'cambiado' : '', title: etiqueta }, etiqueta), rango, num);
}
function campoColor(etiqueta, hex, cambiado, alCambiar) {
  const txt = h('span', { class: 'hex' }, hex);
  const inp = h('input', { type: 'color', value: hex });
  inp.addEventListener('input', () => { txt.textContent = inp.value; alCambiar(inp.value); });
  return h('div', { class: 'campo' }, h('span', { class: cambiado ? 'cambiado' : '' }, etiqueta), inp, txt);
}
function campoVector(etiqueta, valor, cambiado, alCambiar) {
  const ins = valor.map((v, i) => h('input', { type: 'number', step: 0.05, value: red(v, 3),
    title: 'XYZ'[i] + ' (m, Blender)',
    onchange: () => alCambiar(ins.map((x) => parseFloat(x.value) || 0)) }));
  return h('div', { class: 'vec' }, h('span', { class: cambiado ? 'cambiado' : '' }, etiqueta), ...ins);
}

function pintarPaneles() { pintarMaterial(); pintarLuces(); pintarCamara(); }

function muestraCSS(m) {
  const hex = m?.color ? '#' + m.color.getHexString() : '#9aa0a8';
  const rug = m?.roughness ?? 0.5, met = m?.metalness ?? 0;
  const brillo = (0.12 + 0.6 * (1 - rug)).toFixed(2);
  const em = m?.emissive && m.emissiveIntensity > 0 && m.emissive.getHex() ? '#' + m.emissive.getHexString() : null;
  return `background:radial-gradient(circle at 32% 28%, rgba(255,255,255,${brillo}), transparent ${met > 0.5 ? 38 : 48}%), `
    + `radial-gradient(circle at 70% 80%, rgba(0,0,0,${met > 0.5 ? 0.55 : 0.35}), transparent 70%), ${hex};`
    + (em ? `box-shadow:0 0 10px ${em};` : '');
}
function refrescarMuestras() {
  for (const el of document.querySelectorAll('.muestra[data-mat]')) el.style.cssText = muestraCSS(S.materiales.get(el.dataset.mat)?.[0]);
}
function pintarMaterial() {
  const p = $('#panel-material'); p.replaceChildren();
  const deSel = new Set(materialesDe(S.seleccion));
  const nombres = [...S.materiales.keys()].sort((a, b) => (deSel.has(b) - deSel.has(a)) || a.localeCompare(b));
  p.append(h('h2', {}, svg('esfera'), 'Material', h('span', { class: 'acciones' },
    S.seleccion ? h('small', {}, S.seleccion.userData.nombreBlender || '') : h('small', {}, nombres.length || ''))));
  if (!nombres.length) return p.append(h('div', { class: 'nota' }, 'Sin materiales.'));
  if (!S.matActual || !S.materiales.has(S.matActual)) S.matActual = [...deSel][0] || nombres[0];
  p.append(h('div', { class: 'chips-mat' }, nombres.map((n) => h('button', {
    class: 'chip' + (n === S.matActual ? ' on' : ''), title: n + (deSel.has(n) ? ' · del objeto seleccionado' : ''),
    onclick: () => { S.matActual = n; pintarMaterial(); } },
  h('span', { class: 'muestra', 'data-mat': n, style: muestraCSS(S.materiales.get(n)[0]) }), n))));
  const mats = S.materiales.get(S.matActual);
  const m = mats[0];
  const a = S.ajustes.materiales?.[S.matActual] || {};
  const infoM = S.info?.materiales?.[S.matActual];
  const usos = new Set();
  S.raiz?.traverse((o) => { if (o.isMesh && [].concat(o.material).some((x) => mats.includes(x))) usos.add(o); });
  p.append(h('div', { class: 'mat-cab' }, h('span', { class: 'muestra grande', 'data-mat': S.matActual, style: muestraCSS(m) }),
    h('div', {}, h('b', { class: Object.keys(a).length ? 'cambiado' : '' }, S.matActual),
      h('small', {}, `${usos.size} malla${usos.size === 1 ? '' : 's'}${m.map ? ' · con textura' : ''}`))));
  const set = (k, v, aplicar) => { cambiar(['materiales', S.matActual, k], v); for (const x of mats) aplicar(x, v); refrescarMuestras(); };
  if (m.color) p.append(campoColor('Color', '#' + m.color.getHexString(), 'color' in a, (v) => set('color', v, (x, c) => x.color.set(c))));
  if (m.map || infoM?.color_con_textura) p.append(h('div', { class: 'nota alerta' }, 'Tiene textura de color: en el visor el color la tiñe; en Blender no se cambiará.'));
  if ('roughness' in m) p.append(campo('Rugosidad', { min: 0, max: 1, paso: 0.01, valor: m.roughness, cambiado: 'rugosidad' in a }, (v) => set('rugosidad', v, (x, y) => (x.roughness = y))));
  if ('metalness' in m) p.append(campo('Metal', { min: 0, max: 1, paso: 0.01, valor: m.metalness, cambiado: 'metal' in a }, (v) => set('metal', v, (x, y) => (x.metalness = y))));
  if (m.emissive) {
    p.append(campoColor('Emisión', '#' + m.emissive.getHexString(), 'emision' in a, (v) => set('emision', v, (x, c) => x.emissive.set(c))));
    p.append(campo('Fuerza emis.', { min: 0, max: 50, paso: 0.1, valor: m.emissiveIntensity ?? 1, cambiado: 'emision_fuerza' in a }, (v) => set('emision_fuerza', v, (x, y) => (x.emissiveIntensity = y))));
  }
  if (Object.keys(a).length) p.append(h('div', { class: 'botones' }, h('button', { class: 'btn peque', onclick: () => {
    delete S.ajustes.materiales[S.matActual]; cambiar(['actualizado'], new Date().toISOString()); recargarVista();
  } }, 'Restablecer este material')));
}

function pintarLuces() {
  const p = $('#panel-luces'); p.replaceChildren();
  p.append(h('h2', {}, svg('luces'), 'Luces', h('span', { class: 'acciones' }, h('small', {}, S.luces.filter((l) => !l.porDefecto).length || ''))));
  const editables = S.luces.filter((l) => !l.porDefecto);
  if (!editables.length) {
    return p.append(h('div', { class: 'nota' }, S.vista.modo === 'carpeta'
      ? 'Vista de carpeta: luz neutra de galería.'
      : 'Sin escena.json: luz neutra del visor. Exporta con exportar_glb.py para ver y ajustar las luces de Blender.'));
  }
  for (const l of editables) {
    const d = datosLuz(l.base);
    const a = S.ajustes.luces?.[l.nombre] || {};
    const abierta = S.luzActiva === l.nombre;
    const tarjeta = h('div', { class: 'tarjeta' + (abierta ? ' activa' : '') });
    const c = d.color || '#ffffff';
    tarjeta.append(h('div', { class: 'cab', onclick: () => { S.luzActiva = abierta ? null : l.nombre; pintarLuces(); } },
      h('span', { class: 'punto-luz', style: `background:${c};box-shadow:0 0 ${4 + Math.min(14, Math.sqrt(d.energia || 0))}px ${c}` }),
      h('span', { class: 'nombre' + (Object.keys(a).length ? ' cambiado' : '') }, l.nombre),
      h('small', {}, `${d.tipo} · ${red(d.energia, 1)} ${d.tipo === 'SUN' ? '' : 'W'}`)));
    if (abierta) {
      const set = (k, v) => { cambiar(['luces', l.nombre, k], v); actualizarLuz(l); if (k === 'color' || k === 'energia') { const pt = tarjeta.querySelector('.punto-luz'), cc = datosLuz(l.base).color || '#fff'; pt.style.background = cc; pt.style.boxShadow = `0 0 10px ${cc}`; } };
      const maxE = d.tipo === 'SUN' ? Math.max(20, (l.base.energia || 1) * 4) : Math.max(1000, (l.base.energia || 100) * 4);
      tarjeta.append(campo('Energía', { min: 0, max: maxE, paso: d.tipo === 'SUN' ? 0.1 : 1, valor: d.energia, cambiado: 'energia' in a }, (v) => set('energia', v)));
      const col = campoColor('Color', d.color || '#ffffff', 'color' in a, (v) => {
        if (S.ajustes.luces?.[l.nombre]) delete S.ajustes.luces[l.nombre].kelvin; // color a mano: manda el color
        set('color', v);
      });
      tarjeta.append(col);
      tarjeta.append(campo('Kelvin', { min: 1500, max: 12000, paso: 50, valor: d.kelvin || 5500, cambiado: 'kelvin' in a }, (v) => {
        const hex = kelvinHex(v);
        cambiar(['luces', l.nombre, 'kelvin'], v);
        set('color', hex);
        col.querySelector('input').value = hex; col.querySelector('.hex').textContent = hex;
      }));
      if (d.tipo !== 'SUN') tarjeta.append(campoVector('Posición', d.posicion, 'posicion' in a, (v) => set('posicion', v)));
      else tarjeta.append(h('div', { class: 'nota' }, 'Sol: la posición no influye; la dirección se cambia en Blender.'));
      if (Object.keys(a).length) tarjeta.append(h('div', { class: 'botones' }, h('button', { class: 'btn peque', onclick: () => {
        delete S.ajustes.luces[l.nombre]; cambiar(['actualizado'], new Date().toISOString()); actualizarLuz(l); pintarLuces();
      } }, 'Restablecer')));
    }
    p.append(tarjeta);
  }
}

function pintarCamara() {
  const p = $('#panel-camara'); p.replaceChildren();
  p.append(h('h2', {}, svg('camara'), 'Cámara'));
  const ci = infoCamara();
  if (!ci) return p.append(h('div', { class: 'nota' }, 'Sin cámara de escena.'));
  const a = S.ajustes.camara || {};
  p.append(h('div', { class: 'nota' }, ci.nombre + (ci.soloLectura ? ' (del .glb, solo ver)' : '')));
  if (!ci.soloLectura) {
    const set = (k, v) => {
      cambiar(['camara', k], v); cambiar(['camara', 'objeto'], ci.nombre);
      // posición y punto de mira van siempre juntos: en Blender la cámara se orienta con los dos
      if (k === 'posicion' && !S.ajustes.camara.mirar_a) cambiar(['camara', 'mirar_a'], ci.mirar_a || [0, 0, 0]);
      if (k === 'mirar_a' && !S.ajustes.camara.posicion) cambiar(['camara', 'posicion'], ci.posicion);
      if (S.vistaCamara) ponerVistaCamara(true);
    };
    p.append(campo('Focal (mm)', { min: 10, max: 200, paso: 0.5, valor: ci.focal_mm || 50, cambiado: 'focal_mm' in a }, (v) => set('focal_mm', v)));
    p.append(campoVector('Posición', ci.posicion, 'posicion' in a, (v) => set('posicion', v)));
    p.append(campoVector('Mira a', ci.mirar_a || [0, 0, 0], 'mirar_a' in a, (v) => set('mirar_a', v)));
  }
  p.append(h('div', { class: 'botones' },
    h('button', { class: 'btn peque', onclick: () => (S.vistaCamara ? salirVistaCamara() : ponerVistaCamara(true)) }, S.vistaCamara ? 'Salir de la cámara' : 'Ver por la cámara'),
    !ci.soloLectura && h('button', { class: 'btn peque', onclick: vistaActualComoCamara }, 'Usar vista actual'),
    Object.keys(a).length ? h('button', { class: 'btn peque', onclick: () => { delete S.ajustes.camara; cambiar(['actualizado'], new Date().toISOString()); pintarCamara(); if (S.vistaCamara) ponerVistaCamara(true); } }, 'Restablecer') : null));
}

function pintarArchivos() {
  const ul = $('#archivos'); ul.replaceChildren();
  const modelos = S.estado?.modelos || [];
  $('#cuenta-archivos').textContent = modelos.length || '';
  $('#tab-cuenta').textContent = modelos.length || '';
  if (!modelos.length) { ul.append(h('li', { class: 'vacio' }, 'Sin .glb todavía')); return; }
  const q = S.filtroArchivos.trim().toLowerCase();
  const vis = q ? modelos.filter((m) => m.ruta.toLowerCase().includes(q)) : modelos;
  if (!vis.length) { ul.append(h('li', { class: 'vacio' }, `Nada coincide con «${S.filtroArchivos}»`)); return; }
  const raiz = { nombre: '', ruta: '', hijos: new Map(), archivos: [] };
  for (const m of vis) {
    let n = raiz;
    if (m.carpeta) for (const parte of m.carpeta.split('/')) {
      const r = n.ruta ? n.ruta + '/' + parte : parte;
      if (!n.hijos.has(parte)) n.hijos.set(parte, { nombre: parte, ruta: r, hijos: new Map(), archivos: [] });
      n = n.hijos.get(parte);
    }
    n.archivos.push(m);
  }
  const total = (n) => n.archivos.length + [...n.hijos.values()].reduce((t, x) => t + total(x), 0);
  const plegadas = new Set(S.opc.plegadas || []);
  const carpetaActiva = S.galeria.abierta ? S.galeria.carpeta : S.vista.modo === 'carpeta' ? S.vista.ruta : null;
  ul.append(h('li', { class: 'carpeta' + (carpetaActiva === '' ? ' activo' : ''), title: 'Todo el proyecto en la galería', onclick: () => abrirGaleria('') },
    h('span', { class: 'plegar' }), svg('galeria'), h('span', { class: 'nombre' }, 'Todo el proyecto'), h('span', { class: 'meta' }, vis.length)));
  const pintar = (n, prof) => {
    if (n !== raiz) {
      const abierta = !!q || !plegadas.has(n.ruta);
      ul.append(h('li', { class: 'carpeta' + (abierta ? ' abierta' : '') + (carpetaActiva === n.ruta ? ' activo' : ''),
        style: `padding-left:${6 + prof * 14}px`, title: n.ruta + '/ · abrir en la galería', onclick: () => abrirGaleria(n.ruta) },
      h('span', { class: 'plegar', title: abierta ? 'Plegar' : 'Desplegar', onclick: (e) => { e.stopPropagation(); plegar(n.ruta); } }, svg('chevron')),
      svg('carpeta'), h('span', { class: 'nombre' }, n.nombre), h('span', { class: 'meta' }, total(n))));
      if (!abierta) return;
    }
    const sig = n === raiz ? 0 : prof + 1;
    for (const x of [...n.hijos.values()].sort((a, b) => a.nombre.localeCompare(b.nombre))) pintar(x, sig);
    for (const m of [...n.archivos].sort((a, b) => a.nombre.localeCompare(b.nombre))) {
      const activo = !S.galeria.abierta && S.vista.modo === 'archivo' && S.vista.ruta === m.ruta;
      ul.append(h('li', { class: activo ? 'activo' : '', title: m.ruta, style: `padding-left:${22 + sig * 14}px`, onclick: () => abrirArchivo(m.ruta) },
        miniEl(claveArchivo(m), () => fotoArchivo(m), 'peque'),
        h('span', { class: 'nombre' }, sinExt(m.nombre)), h('span', { class: 'meta' }, tamTexto(m.tam))));
    }
  };
  pintar(raiz, 0);
}

function plegar(ruta) {
  const s = new Set(S.opc.plegadas || []);
  s.has(ruta) ? s.delete(ruta) : s.add(ruta);
  S.opc.plegadas = [...s]; guardarOpc(); pintarArchivos();
}

function pintarObjetos() {
  const ul = $('#objetos'); ul.replaceChildren();
  if (!S.objetos.length) { ul.append(h('li', { class: 'vacio' }, S.galeria.abierta && !S.vista.modo ? 'Abre un archivo para ver sus objetos.' : '—')); return; }
  const cambio = S.cargados.get(S.vista.ruta);
  for (const o of S.objetos) {
    const oculto = S.ocultos.has(o.nombre);
    const fuera = S.aislado && !esDe(o.obj, S.aislado) && !esDe(S.aislado, o.obj);
    const item = o.archivo && S.estado?.modelos.find((m) => m.ruta === o.archivo);
    const mini = item ? miniEl(claveArchivo(item), () => fotoArchivo(item), 'peque')
      : miniEl(`${S.estado?.proyecto}|o|${S.vista.ruta}|${cambio}|${o.nombre}`, () => fotoObjeto(o.obj), 'peque');
    ul.append(h('li', { class: (S.seleccion === o.obj ? 'activo' : '') + (fuera ? ' atenuado' : ''), title: o.archivo ? 'Doble clic: abrir el archivo' : o.nombre,
      style: `padding-left:${6 + o.prof * 14}px`,
      onclick: () => seleccionar(o.obj),
      ondblclick: () => (o.archivo ? abrirArchivo(o.archivo) : aislar(o.obj)) },
    mini, h('span', { class: 'nombre' }, o.nombre),
    h('span', { class: 'ojo' + (oculto ? ' oculto' : ''), title: 'Mostrar/ocultar (solo en el visor)', onclick: (e) => {
      e.stopPropagation(); oculto ? S.ocultos.delete(o.nombre) : S.ocultos.add(o.nombre); visibilidad(); pintarObjetos();
    } }, svg(oculto ? 'ojo-no' : 'ojo'))));
  }
}

function barraEstado() {
  pintarPestanas();
  if (S.galeria.abierta) {
    const n = filtrarModelos(S.galeria.carpeta, S.galeria.sub, S.galeria.q).length;
    $('#b-archivo').replaceChildren(h('b', {}, 'Galería · ' + (S.galeria.carpeta ? S.galeria.carpeta + '/' : 'todo el proyecto')));
    $('#b-stats').textContent = `${n} archivo${n === 1 ? '' : 's'}${S.galeria.q ? ` con «${S.galeria.q}»` : ''}`;
    $('#b-luces').textContent = '';
  } else {
    let tris = 0, mallas = 0;
    S.raiz?.traverse((o) => { if (o.isMesh && o.visible) { mallas++; const g = o.geometry; tris += (g.index ? g.index.count : g.attributes.position.count) / 3; } });
    $('#b-archivo').replaceChildren(h('b', {}, S.vista.modo === 'carpeta' ? (S.vista.ruta || '(proyecto)') + '/' : S.vista.ruta || '—'));
    $('#b-stats').textContent = `${S.objetos.length} objetos · ${mallas} mallas · ${Math.round(tris).toLocaleString('es-ES')} triángulos`;
    $('#b-luces').textContent = S.info ? `Luces y cámara: ${S.rutaInfo}` : 'Luz del visor';
  }
  const migas = $('#migas-ruta');
  if (S.vista.modo === 'archivo') {
    const i = S.vista.ruta.lastIndexOf('/');
    migas.replaceChildren(i > 0 ? S.vista.ruta.slice(0, i + 1) : '', h('b', {}, sinExt(S.vista.ruta.slice(i + 1))));
  } else if (S.vista.modo === 'carpeta') {
    migas.replaceChildren(h('b', {}, (S.vista.ruta || 'proyecto') + '/'), S.vista.sub != null ? ` ${S.vista.sub || '(aquí)'}` : '', S.vista.q ? ` «${S.vista.q}»` : '');
  } else migas.replaceChildren();
  $('#modo').textContent = S.vista.modo === 'carpeta' ? 'Todo junto en 3D' : S.aislado ? `Aislado: ${S.aislado.userData.nombreBlender}` : S.vistaCamara ? 'Cámara de la escena' : 'Escena';
  if (!$('#guardado').textContent) ponerGuardado(cuentaAjustes() ? `ajustes.json: ${cuentaAjustes()} cambios pendientes de aplicar` : 'Sin ajustes');
}

function actualizarEtiquetas() {
  if (!S.etiquetas.length) return;
  const r = lienzo.getBoundingClientRect();
  const v = new THREE.Vector3();
  for (const e of S.etiquetas) {
    v.copy(e.ancla).project(camara);
    const fuera = v.z > 1 || Math.abs(v.x) > 1.1 || Math.abs(v.y) > 1.1;
    e.el.style.display = fuera ? 'none' : 'block';
    e.el.style.left = ((v.x + 1) / 2) * r.width + 'px';
    e.el.style.top = ((1 - v.y) / 2) * r.height + 'px';
  }
}

// ───────────────────────── interacción ─────────────────────────
const rayo = new THREE.Raycaster();
let abajo = null;
lienzo.addEventListener('pointerdown', (e) => (abajo = { x: e.clientX, y: e.clientY }));
lienzo.addEventListener('pointerup', (e) => {
  if (!abajo || Math.hypot(e.clientX - abajo.x, e.clientY - abajo.y) > 4 || e.button !== 0) return;
  const obj = tocar(e);
  if (S.vista.modo === 'carpeta' && obj?.userData.rutaArchivo) { seleccionar(obj); return; }
  seleccionar(obj);
});
lienzo.addEventListener('dblclick', (e) => {
  const obj = tocar(e);
  if (!obj) return;
  if (S.vista.modo === 'carpeta' && obj.userData.rutaArchivo) return abrirArchivo(obj.userData.rutaArchivo);
  aislar(obj);
});
function tocar(e) {
  if (!S.raiz) return null;
  const r = lienzo.getBoundingClientRect();
  rayo.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1), camara);
  const golpe = rayo.intersectObject(S.raiz, true).find((g) => g.object.visible && g.object.isMesh);
  return golpe ? objetoDe(golpe.object) : null;
}

const alternar = (k) => { S.opc[k] = !S.opc[k]; aplicarOpciones(); };
$('#btn-encuadrar').onclick = () => encuadrar(S.seleccion || S.aislado || S.raiz);
$('#btn-camara').onclick = () => (S.vistaCamara ? salirVistaCamara() : ponerVistaCamara(true));
$('#btn-malla').onclick = () => alternar('malla');
$('#btn-maqueta').onclick = () => alternar('maqueta');
$('#btn-planta').onclick = () => vistaPlanta();
$('#btn-rejilla').onclick = () => alternar('rejilla');
$('#btn-sombras').onclick = () => alternar('sombras');
$('#btn-ayudantes').onclick = () => alternar('ayudantes');
$('#btn-fondo').onclick = () => { S.opc.fondo = (S.opc.fondo + 1) % FONDOS.length; aplicarOpciones(); };
const alternarIgualar = () => { alternar('igualar'); if (S.vista.modo === 'carpeta') abrirCarpeta(S.vista.ruta); };
$('#btn-igualar').onclick = alternarIgualar;
$('#exposicion').oninput = (e) => { S.opc.exposicion = parseFloat(e.target.value); aplicarOpciones(); };
$('#ambiente').oninput = (e) => { S.opc.ambiente = parseFloat(e.target.value); aplicarOpciones(); };
$('#btn-aislar').onclick = () => (S.aislado ? aislar(null) : S.seleccion && aislar(S.seleccion));
$('#btn-todo').onclick = () => { S.ocultos.clear(); aislar(null); };
$('#btn-recargar').onclick = () => sondear(true);
$('#btn-descartar').onclick = async () => {
  if (!cuentaAjustes()) return aviso('No hay ajustes que descartar');
  S.ajustes = {}; await guardarAjustes(); ponerGuardado('Ajustes descartados · ' + hora(), 'ok'); recargarVista();
};

addEventListener('keydown', (e) => {
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  const k = e.key.toLowerCase();
  if (e.target.matches?.('input, select, textarea')) {
    if (k === 'escape' && e.target.id === 'g-buscar') { e.target.value ? (e.target.value = '', buscarGaleria('')) : e.target.blur(); e.preventDefault(); }
    return;
  }
  if (k === 'v') { S.galeria.abierta ? cerrarGaleria() : abrirGaleria(carpetaParaGaleria()); e.preventDefault(); return; }
  if (S.galeria.abierta) {
    if (k === '/') { $('#g-buscar').focus(); e.preventDefault(); }
    else if (k === 'r') { sondear(true); e.preventDefault(); }
    else if (k === 'escape' && S.vista.modo) { cerrarGaleria(); e.preventDefault(); }
    return;
  }
  if (k === 'f') encuadrar(S.seleccion || S.aislado || S.raiz);
  else if (k === 'c') S.vistaCamara ? salirVistaCamara() : ponerVistaCamara(true);
  else if (k === 'h') S.aislado ? aislar(null) : S.seleccion && aislar(S.seleccion);
  else if (k === 'w') alternar('malla');
  else if (k === 'm') alternar('maqueta');
  else if (k === 'p') vistaPlanta();
  else if (k === 'g') alternar('rejilla');
  else if (k === 's') alternar('sombras');
  else if (k === 'l') alternar('ayudantes');
  else if (k === 'b') { S.opc.fondo = (S.opc.fondo + 1) % FONDOS.length; aplicarOpciones(); }
  else if (k === 'r') sondear(true);
  else if (k === 'e') alternarIgualar();
  else if (k === 'escape') { if (S.aislado) aislar(null); else seleccionar(null); salirVistaCamara(); }
  else return;
  e.preventDefault();
});

// ───────────────────────── sondeo de cambios ─────────────────────────
async function sondear(forzar = false) {
  let est;
  try { est = await api('/api/estado'); }
  catch { ponerGuardado('Sin conexión con el servidor del visor', 'mal'); return; }
  const primera = !S.estado;
  S.estado = est;
  const firma = est.modelos.map((m) => m.ruta + m.cambio).join('|') + est.escenas.map((m) => m.ruta + m.cambio).join('|');
  if (firma !== S.firmaArchivos) { S.firmaArchivos = firma; pintarArchivos(); pintarGaleria(); }
  if (primera) {
    $('#proyecto').textContent = est.nombre;
    $('#ruta-proyecto').textContent = est.proyecto;
    S.ajustesConocido = est.ajustes_cambio;
    return;
  }
  if (S.cargando) return;
  // ¿Cambió ajustes.json desde fuera (p. ej. Claude lo aplicó y lo archivó)?
  const recienGuardado = S.pendiente || S.guardando > 0 || Date.now() - S.ultimoGuardado < 2500;
  let recargar = forzar;
  if (est.ajustes_cambio !== S.ajustesConocido && !recienGuardado) {
    S.ajustesConocido = est.ajustes_cambio;
    await cargarAjustes();
    ponerGuardado(est.ajustes_cambio ? 'ajustes.json cambió fuera del visor · ' + hora() : 'ajustes.json aplicado y archivado · ' + hora(), 'ok');
    recargar = true;
  }
  // ¿Cambió algún archivo de la vista actual?
  const todos = new Map([...est.modelos, ...est.escenas].map((m) => [m.ruta, m.cambio]));
  for (const [ruta, cambio] of S.cargados) if (todos.get(ruta) !== cambio) { recargar = true; break; }
  if (S.vista.modo === 'carpeta') {
    const ahora = Math.min(60, filtrarModelos(S.vista.ruta, S.vista.sub, S.vista.q).length);
    const antes = [...S.cargados.keys()].length;
    if (ahora !== antes) recargar = true;
  }
  if (S.vista.modo === 'archivo' && !todos.has(S.vista.ruta)) { aviso('El archivo abierto ya no existe', true); return; }
  if (S.vista.modo === 'archivo' && S.rutaInfo === null && infoMasCercano(S.vista.ruta)) recargar = true;
  if (recargar && S.vista.modo) { await recargarVista(); if (!forzar) aviso('Recargado: hubo cambios en el proyecto'); }
}

function vacio(mostrar) {
  const el = $('#vacio');
  el.style.display = mostrar ? 'flex' : 'none';
  if (mostrar) el.innerHTML = `<div><p>Todavía no hay modelos .glb en este proyecto.</p>
    <p>Exporta desde Blender con <code>exportar_glb.py</code>: aparecerán aquí solos.</p></div>`;
}

async function abrirPreferido() {
  const modelos = S.estado?.modelos || [];
  if (!modelos.length) return;
  const preferido = modelos.find((m) => m.nombre === 'escena_horneada.glb' && /(^|\/)visor$/.test(m.carpeta))
    || modelos.find((m) => m.nombre === 'escena.glb' && /(^|\/)visor$/.test(m.carpeta))
    || modelos.find((m) => m.nombre === 'escena.glb') || modelos[0];
  await abrirArchivo(preferido.ruta);
}

async function seguirHash() { // abre lo que diga el # (al cargar, con atrás/adelante o un enlace)
  const hash = new URLSearchParams(location.hash.slice(1));
  const modelos = S.estado?.modelos || [];
  vacio(!modelos.length);
  const sub = hash.has('sub') ? hash.get('sub') : null, q = hash.get('q') || '';
  if (hash.get('galeria') !== null) abrirGaleria(hash.get('galeria'), { sub, q });
  else if (hash.get('carpeta') !== null && filtrarModelos(hash.get('carpeta'), sub, q).length) await abrirCarpeta(hash.get('carpeta'), { sub, q });
  else if (hash.get('archivo') && modelos.some((m) => m.ruta === hash.get('archivo'))) await abrirArchivo(hash.get('archivo'));
  else await abrirPreferido();
}

async function inicio() {
  for (const el of document.querySelectorAll('[data-i]')) el.prepend(svg(el.dataset.i));
  $('#g-orden').value = S.opc.orden;
  if (!renderer) aviso('Este navegador no tiene WebGL: no puede dibujar el 3D, pero los paneles funcionan. Ábrelo en Safari o Chrome.', true, 600000);
  aplicarOpciones();
  tamano();
  bucle();
  await sondear();
  await cargarAjustes();
  await seguirHash();
  addEventListener('hashchange', seguirHash);
  setInterval(async () => {
    const habia = (S.estado?.modelos || []).length;
    await sondear();
    const hay = (S.estado?.modelos || []).length;
    vacio(!hay);
    if (!habia && hay && !S.vista.modo) abrirArchivo(S.estado.modelos[0].ruta);
  }, 1500);
}

// ───────────────────────── miniaturas ─────────────────────────
// Se dibujan de una en una y solo las que están a la vista
// (IntersectionObserver). Se guardan en IndexedDB con la fecha del .glb en la clave: no se
// rehacen mientras el archivo no cambie, ni al recargar la página.
const MINI_W = 320, MINI_H = 240;
const Mini = { r: null, escena: null, cam: null, urls: new Map(), esperando: new Map(), cola: [], trabajando: false, db: null, obs: null };
const cargadorMini = new GLTFLoader();
const claveArchivo = (m) => `${S.estado?.proyecto}|f|${m.ruta}|${m.cambio}`;

// Se usa el renderer principal (un solo contexto WebGL: sin recompilar shaders ni duplicar memoria
// de GPU): se dibuja en una esquina del lienzo, se copia a un canvas 2D y se redibuja la escena
// en la misma tarea, antes de que el navegador presente el fotograma.
function rendererMini() {
  if (Mini.r !== null) return Mini.r;
  if (!renderer) return (Mini.r = false);
  const esc = new THREE.Scene();
  const fondo = document.createElement('canvas'); fondo.width = 256; fondo.height = 192;
  const g = fondo.getContext('2d'), grad = g.createRadialGradient(128, 70, 10, 128, 96, 170);
  grad.addColorStop(0, '#363c47'); grad.addColorStop(1, '#14171c');
  g.fillStyle = grad; g.fillRect(0, 0, 256, 192);
  esc.background = new THREE.CanvasTexture(fondo); esc.background.colorSpace = THREE.SRGBColorSpace;
  esc.environment = escena.environment;
  const sol = new THREE.DirectionalLight(0xffffff, 1.8); sol.position.set(3, 6, 4); esc.add(sol);
  esc.add(new THREE.HemisphereLight(0xffffff, 0x2a2a2a, 0.6));
  const salida = document.createElement('canvas'); salida.width = MINI_W; salida.height = MINI_H;
  Object.assign(Mini, { r: renderer, escena: esc, salida, cam: new THREE.PerspectiveCamera(28, MINI_W / MINI_H, 0.001, 1000) });
  return Mini.r;
}

function fotoMini(obj) {
  const r = rendererMini();
  if (!r) return Promise.reject(new Error('sin WebGL'));
  Mini.escena.add(obj); obj.updateMatrixWorld(true);
  const caja = new THREE.Box3().setFromObject(obj);
  if (caja.isEmpty()) { Mini.escena.remove(obj); return Promise.reject(new Error('vacío')); }
  const esf = caja.getBoundingSphere(new THREE.Sphere());
  const fov = THREE.MathUtils.degToRad(Mini.cam.fov);
  const fovMin = Math.min(fov, 2 * Math.atan(Math.tan(fov / 2) * Mini.cam.aspect));
  const dist = Math.max(esf.radius, 1e-4) / Math.sin(fovMin / 2) * 0.98;
  Mini.cam.position.copy(esf.center).addScaledVector(new THREE.Vector3(1, 0.72, 1.3).normalize(), dist);
  Mini.cam.near = dist / 100; Mini.cam.far = dist * 10;
  Mini.cam.lookAt(esf.center); Mini.cam.updateProjectionMatrix();
  // zona del lienzo donde cabe la miniatura (en píxeles CSS; el lienzo puede ser pequeño)
  const lc = r.getSize(new THREE.Vector2()), pr = r.getPixelRatio();
  const f = Math.min(1, lc.x / MINI_W, lc.y / MINI_H);
  const w = Math.max(1, Math.floor(MINI_W * f)), alto = Math.max(1, Math.floor(MINI_H * f));
  const expo = r.toneMappingExposure, sombras = r.shadowMap.enabled;
  r.toneMappingExposure = 1.15; r.shadowMap.enabled = false;
  r.setScissorTest(true); r.setScissor(0, 0, w, alto); r.setViewport(0, 0, w, alto);
  r.render(Mini.escena, Mini.cam);
  const cv = r.domElement;
  Mini.salida.getContext('2d').drawImage(cv, 0, cv.height - alto * pr, w * pr, alto * pr, 0, 0, MINI_W, MINI_H);
  r.setScissorTest(false); r.setViewport(0, 0, lc.x, lc.y);
  r.toneMappingExposure = expo; r.shadowMap.enabled = sombras;
  Mini.escena.remove(obj);
  if (!S.galeria.abierta) r.render(escena, camara); // borra la esquina antes de que se vea
  return new Promise((ok, mal) => Mini.salida.toBlob((b) => (b ? ok(b) : mal(new Error('toBlob'))), 'image/webp', 0.88));
}

async function fotoArchivo(m) {
  const gltf = await cargadorMini.loadAsync(rutaURL(m.ruta) + '?v=' + m.cambio);
  const raiz = gltf.scene;
  raiz.traverse((o) => {
    if (o.isLight || o.isCamera) o.visible = false;
    if (o.isMesh) {
      const conv = (x) => (x && /^Horneado_/.test(x.name || '') && x.emissiveMap ? new THREE.MeshBasicMaterial({ map: x.emissiveMap, toneMapped: false }) : x);
      o.material = Array.isArray(o.material) ? o.material.map(conv) : conv(o.material);
    }
  });
  try { return await fotoMini(raiz); } finally { liberar(raiz); }
}

function fotoObjeto(obj) { // comparte geometría y materiales con la escena: no se libera nada
  obj.updateWorldMatrix(true, true);
  const copia = obj.clone(true);
  obj.matrixWorld.decompose(copia.position, copia.quaternion, copia.scale);
  copia.traverse((o) => { o.visible = !(o.isLight || o.isCamera); });
  return fotoMini(copia);
}

function baseDatos() {
  return (Mini.db ??= new Promise((ok) => {
    try {
      const q = indexedDB.open('director-visor-mini2', 1);
      q.onupgradeneeded = () => q.result.createObjectStore('mini');
      q.onsuccess = () => ok(q.result); q.onerror = () => ok(null);
    } catch { ok(null); }
  }));
}
async function leerMini(k) {
  const d = await baseDatos(); if (!d) return null;
  return new Promise((ok) => { try { const q = d.transaction('mini').objectStore('mini').get(k); q.onsuccess = () => ok(q.result || null); q.onerror = () => ok(null); } catch { ok(null); } });
}
async function guardarMini(k, v) { const d = await baseDatos(); try { d?.transaction('mini', 'readwrite').objectStore('mini').put(v, k); } catch { /* sin caché */ } }

function miniEl(clave, productor, clase = '') {
  const div = h('div', { class: 'mini ' + clase }, h('img', { alt: '', draggable: false }));
  const url = Mini.urls.get(clave);
  if (url) ponerMini(div, url);
  else if (Mini.r === false) falloMini(div);
  else {
    div._mini = { clave, productor };
    (Mini.obs ??= new IntersectionObserver((es) => {
      for (const e of es) if (e.isIntersecting) { Mini.obs.unobserve(e.target); encolarMini(e.target); }
    }, { rootMargin: '250px' })).observe(div);
  }
  return div;
}
function ponerMini(div, url) {
  const img = div.querySelector('img');
  if (!img) return;
  img.onload = () => { img.classList.add('lista-img'); div.classList.add('hecha'); };
  img.src = url;
}
function falloMini(div) { div.classList.add('fallo'); div.replaceChildren(svg('cubo')); }
function encolarMini(div) {
  const { clave } = div._mini;
  if (Mini.urls.has(clave)) return ponerMini(div, Mini.urls.get(clave));
  if (Mini.esperando.has(clave)) return Mini.esperando.get(clave).push(div);
  Mini.esperando.set(clave, [div]);
  Mini.cola.push(div._mini);
  trabajarMini();
}
async function trabajarMini() {
  if (Mini.trabajando) return;
  Mini.trabajando = true;
  while (Mini.cola.length) {
    const t = Mini.cola.shift();
    if (!(Mini.esperando.get(t.clave) || []).some((d) => d.isConnected)) { Mini.esperando.delete(t.clave); continue; }
    let url = null;
    try {
      let blob = await leerMini(t.clave);
      if (!blob) { blob = await t.productor(); guardarMini(t.clave, blob); }
      url = URL.createObjectURL(blob);
      Mini.urls.set(t.clave, url);
    } catch (e) { if (e.message !== 'vacío') console.warn('Miniatura:', t.clave, e.message); }
    for (const d of Mini.esperando.get(t.clave) || []) url ? ponerMini(d, url) : falloMini(d);
    Mini.esperando.delete(t.clave);
    await new Promise((r) => setTimeout(r, 0)); // deja respirar a la interfaz entre una y otra
  }
  Mini.trabajando = false;
}

// ───────────────────────── galería ─────────────────────────
const enCarpeta = (m, c) => c === '' || m.carpeta === c || m.carpeta.startsWith(c + '/');
const subDe = (m, c) => (m.carpeta === c ? '' : (c ? m.carpeta.slice(c.length + 1) : m.carpeta).split('/')[0]);
function filtrarModelos(c, sub = null, q = '') {
  const t = (q || '').trim().toLowerCase();
  return (S.estado?.modelos || []).filter((m) => enCarpeta(m, c) && (sub == null || subDe(m, c) === sub)
    && (!t || m.ruta.toLowerCase().includes(t)));
}

function ponerHash() {
  const p = new URLSearchParams();
  const conFiltro = (o) => { if (o.sub != null) p.set('sub', o.sub); if (o.q) p.set('q', o.q); };
  if (S.galeria.abierta) { p.set('galeria', S.galeria.carpeta); conFiltro(S.galeria); }
  else if (S.vista.modo === 'archivo') p.set('archivo', S.vista.ruta);
  else if (S.vista.modo === 'carpeta') { p.set('carpeta', S.vista.ruta); conFiltro(S.vista); }
  history.replaceState(null, '', '#' + p.toString());
}

function carpetaParaGaleria() {
  const ruta = S.vista.modo === 'archivo' ? S.vista.ruta : null;
  if (ruta && enCarpeta({ carpeta: ruta.includes('/') ? ruta.slice(0, ruta.lastIndexOf('/')) : '' }, S.galeria.carpeta)) return S.galeria.carpeta;
  if (ruta) return ruta.includes('/') ? ruta.slice(0, ruta.lastIndexOf('/')) : '';
  if (S.vista.modo === 'carpeta') return S.vista.ruta;
  return S.galeria.carpeta;
}

function abrirGaleria(carpeta = S.galeria.carpeta, { sub = null, q } = {}) {
  if (carpeta !== S.galeria.carpeta && q === undefined) S.galeria.q = '';
  S.galeria.abierta = true;
  S.galeria.carpeta = carpeta ?? '';
  S.galeria.sub = sub;
  if (q !== undefined) S.galeria.q = q;
  $('#g-buscar').value = S.galeria.q;
  $('#galeria').classList.add('abierta');
  ponerHash(); pintarGaleria(); pintarArchivos(); pintarObjetos(); barraEstado();
}

function cerrarGaleria({ abrir = true } = {}) {
  S.galeria.abierta = false;
  $('#galeria').classList.remove('abierta');
  ponerHash(); pintarArchivos(); barraEstado();
  if (abrir && !S.vista.modo) abrirPreferido();
  lienzo.focus();
}

function pintarPestanas() {
  $('#tab-galeria').classList.toggle('on', S.galeria.abierta);
  $('#tab-visor').classList.toggle('on', !S.galeria.abierta);
}

let buscarT;
function buscarGaleria(texto) {
  S.galeria.q = texto;
  clearTimeout(buscarT);
  buscarT = setTimeout(() => { ponerHash(); pintarGaleria(); barraEstado(); }, 90);
}

function pintarGaleria() {
  if (!S.galeria.abierta) return;
  const c = S.galeria.carpeta;
  const todos = filtrarModelos(c);
  // migas
  const migas = $('#g-migas'); migas.replaceChildren();
  const partes = c ? c.split('/') : [];
  migas.append(h('button', { class: partes.length ? '' : 'actual', onclick: () => abrirGaleria('') }, S.estado?.nombre || 'proyecto'));
  partes.forEach((parte, i) => migas.append(h('span', { class: 'sep' }, '/'),
    h('button', { class: i === partes.length - 1 ? 'actual' : '', onclick: () => abrirGaleria(partes.slice(0, i + 1).join('/')) }, parte)));
  const lista = filtrarModelos(c, S.galeria.sub, S.galeria.q);
  migas.append(h('span', { class: 'g-cuenta' }, lista.length === todos.length ? `${todos.length} archivos` : `${lista.length} de ${todos.length}`));
  // subcarpetas
  const subs = new Map();
  for (const m of todos) { const s = subDe(m, c); subs.set(s, (subs.get(s) || 0) + 1); }
  const fil = $('#g-filtros'); fil.replaceChildren();
  if (subs.size > 1 || !subs.has('')) {
    const chip = (texto, n, on, accion) => h('button', { class: 'chip' + (on ? ' on' : ''), onclick: accion }, texto, h('small', {}, n));
    fil.append(chip('Todo', todos.length, S.galeria.sub === null, () => abrirGaleria(c, { sub: null, q: S.galeria.q })));
    for (const [s, n] of [...subs].sort((a, b) => (a[0] === '') - (b[0] === '') || a[0].localeCompare(b[0])))
      fil.append(chip(s ? h('span', {}, s + '/') : '(en esta carpeta)', n, S.galeria.sub === s, () => abrirGaleria(c, { sub: s, q: S.galeria.q })));
  }
  fil.style.display = fil.childElementCount ? '' : 'none';
  // tarjetas
  const orden = S.opc.orden;
  const ord = orden === 'reciente' ? (a, b) => b.cambio - a.cambio : orden === 'tam' ? (a, b) => b.tam - a.tam
    : (a, b) => a.ruta.localeCompare(b.ruta, 'es', { numeric: true });
  lista.sort(ord);
  const cuerpo = $('#g-cuerpo'); cuerpo.replaceChildren();
  if (!lista.length) {
    cuerpo.append(h('div', { class: 'g-nada' }, todos.length ? `Nada coincide con «${S.galeria.q}» aquí.` : 'Esta carpeta no tiene modelos .glb.'));
    return;
  }
  const rejilla = (items) => h('div', { class: 'g-rejilla' }, items.map((m) => carta(m, c)));
  const grupos = new Map();
  for (const m of lista) { const s = subDe(m, c); if (!grupos.has(s)) grupos.set(s, []); grupos.get(s).push(m); }
  if (orden === 'nombre' && grupos.size > 1) {
    for (const [s, items] of [...grupos].sort((a, b) => (a[0] === '') - (b[0] === '') || a[0].localeCompare(b[0]))) {
      const destino = s ? (c ? c + '/' + s : s) : c;
      cuerpo.append(h('div', { class: 'g-grupo' },
        h('h3', {}, svg('carpeta'), s ? h('button', { class: 'btn peque fantasma', title: 'Entrar en ' + destino, onclick: () => abrirGaleria(destino) }, s + '/') : 'En esta carpeta',
          h('small', {}, items.length)),
        rejilla(items)));
    }
  } else cuerpo.append(rejilla(lista));
}

function carta(m, c) {
  const rel = m.carpeta === c ? '' : (c ? m.carpeta.slice(c.length + 1) : m.carpeta);
  const insignias = [];
  if (/^escena(_horneada)?\.glb$/i.test(m.nombre)) insignias.push(h('span', { class: 'insignia escena' }, 'escena'));
  if (/(^|\/)historial$/.test(m.carpeta)) insignias.push(h('span', { class: 'insignia fase' }, 'fase'));
  const activa = !S.galeria.abierta ? false : S.vista.modo === 'archivo' && S.vista.ruta === m.ruta;
  return h('button', { class: 'carta' + (activa ? ' activa' : ''), title: m.ruta, onclick: () => abrirArchivo(m.ruta) },
    h('div', { style: 'position:relative' }, miniEl(claveArchivo(m), () => fotoArchivo(m)), h('div', { class: 'insignias' }, insignias)),
    h('div', { class: 'pie' }, h('b', {}, sinExt(m.nombre)),
      h('span', {}, [rel && rel + '/', tamTexto(m.tam), haceCuanto(m.cambio)].filter(Boolean).join(' · '))));
}

$('#tab-visor').onclick = () => cerrarGaleria();
$('#tab-galeria').onclick = () => abrirGaleria(carpetaParaGaleria());
$('#btn-volver').onclick = () => abrirGaleria(carpetaParaGaleria());
$('#g-buscar').oninput = (e) => buscarGaleria(e.target.value);
$('#g-orden').onchange = (e) => { S.opc.orden = e.target.value; guardarOpc(); pintarGaleria(); };
$('#g-3d').onclick = () => abrirCarpeta(S.galeria.carpeta, { sub: S.galeria.sub, q: S.galeria.q });
$('#filtro-archivos').oninput = (e) => { S.filtroArchivos = e.target.value; pintarArchivos(); };
$('#proyecto').onclick = () => abrirGaleria('');

window.__visor = { S, escena, camara, controles, Mini }; // para depurar
inicio();

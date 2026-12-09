# Calidad: qué separa un render bueno de un «3D de IA»

Léelo al planificar y vuelve a §1 y §7 en cada revisión. Los valores son puntos de partida; ARTE.md manda.

## 1. Lo que delata un 3D hecho por IA (y cómo evitarlo)

| Delata | Arreglo |
|---|---|
| Objetos flotando o atravesándose | Origen en la base, apoyar con ray cast o `z = altura_apoyo`; `inspeccion.py` lo detecta |
| Aristas perfectamente vivas | Bevel 2–5 mm (muebles), 0,5–1 mm (objetos de mano), 3 segmentos, límite por ángulo 30°, *Harden Normals* |
| Materiales uniformes | Variar la rugosidad con ruido (±0,1), un poco de color (±3 %), suciedad en huecos (AO/pointiness) |
| Gris por defecto o colores saturados al 100 % | Todo con material propio; saturación ≤ 80 % salvo acentos |
| Negro o blanco puros | Albedo entre 0,03 (carbón) y 0,85 (nieve); el blanco «de pintura» ronda 0,75–0,8 |
| Luz plana o un único sol con sombras negras | HDRI + principal + relleno (ratio 2:1–4:1) + contraluz; sombras con color |
| Todo alineado a la rejilla y repetido idéntico | Rotaciones ±1–5°, escalas ±3–8 %, nunca dos copias iguales en plano |
| Escena vacía sobre fondo infinito | Tres términos (primero, medio, fondo); contexto aunque sea desenfocado |
| Cámara a la altura de los ojos, centrada, 50 mm, sin intención | Elegir focal y altura por la intención (§5); protagonista en un tercio |
| Escala imposible (tazas gigantes, puertas bajas) | Medidas de §2; la cámara de 50 mm a 1,6 m las delata |
| Sin sombras de contacto | Cycles o Eevee con sombras/AO; superficie de apoyo siempre |
| *Standard* como transformación de vista | AgX (Blender 4.0+), aspecto según ARTE.md |
| Normales invertidas o sombreado plano en curvas | `shade_smooth` + *Smooth by Angle*; escala aplicada; sin escalas negativas |

## 2. Medidas reales (metros)

**Arquitectura:** techo 2,5–2,8 · puerta 0,8–0,9 × 2,03–2,1 · alféizar 0,9–1,0 · escalón 0,17–0,18 de alto × 0,28 de huella · barandilla 0,9–1,0 · interruptor 1,05–1,2 · enchufe 0,3 · grosor muro interior 0,1–0,15, exterior 0,25–0,35.

**Muebles:** mesa de comedor 0,74–0,76 alto · escritorio 0,72–0,75 · silla: asiento 0,43–0,46, respaldo 0,8–0,9 · sofá: asiento 0,40–0,45, fondo 0,85–1,0, alto 0,75–0,85 · cama 1,35/1,5 × 1,9–2,0, alto colchón 0,5–0,6 · encimera 0,9 alto × 0,6 fondo · muebles altos de cocina desde 1,45 · estantería 0,3 fondo, baldas cada 0,3–0,35 · mesa baja 0,4–0,45.

**Objetos:** taza Ø0,08 × 0,095 · plato Ø0,27 · copa 0,2 · botella 0,3 × Ø0,075 · lata 0,122 × Ø0,066 · libro 0,15 × 0,23 × 0,03 · A4 0,21 × 0,297 · portátil 0,30 × 0,21 × 0,015 · móvil 0,072 × 0,147 × 0,008 · lámpara de mesa 0,4–0,6 · maceta mediana Ø0,25.

**Personas y vehículos:** persona 1,70 (ojos 1,6) · coche 4,5 × 1,8 × 1,45 · moto 2,1 de largo, asiento 0,8, manillar 1,0–1,1 · bici 1,75 de largo · árbol 5–15.

## 3. Materiales (Principled BSDF)

Color base en sRGB del selector; los valores de metal van en lineal.

| Material | Rugosidad | Otros |
|---|---|---|
| Metal pulido | 0,05–0,2 | Metal 1. Base: aluminio (0,91, 0,92, 0,92), hierro (0,56, 0,57, 0,58), cobre (0,95, 0,64, 0,54), oro (1,0, 0,71, 0,29) |
| Metal cepillado | 0,3–0,45 | Anisotropía 0,5–0,8 |
| Plástico brillante / mate | 0,25–0,4 / 0,55–0,7 | Metal 0 |
| Cerámica esmaltada | 0,05–0,15 | Coat 0,3–1 si muy brillante |
| Madera barnizada / cruda | 0,25–0,4 / 0,6–0,8 | Textura de veta, nunca color liso |
| Hormigón, yeso | 0,8–0,95 | Ruido en normal (fuerza 0,1–0,3) |
| Tela | 0,85–1,0 | Sheen 0,3–1 |
| Cristal | 0–0,05 | Transmisión 1, IOR 1,45–1,52; grosor real (no planos) |
| Agua | 0 | IOR 1,33 |
| Piel, cera, jabón | 0,4–0,6 | Subsurface 0,05–0,3, radio en metros a escala |
| Pantalla encendida | 0,1 | Emisión 2–10 con la imagen |

Variación casi siempre: *Noise Texture* (escala 5–50) → *Map Range* → rugosidad ±0,1. Para suciedad en huecos: *Ambient Occlusion* o *Geometry › Pointiness* (solo Cycles) mezclando un color más oscuro.

## 4. Luz

**Temperaturas:** vela 1900 K · bombilla cálida 2700 K · halógena 3000–3200 K · luz de día 5500–6500 K · nublado 6500–7500 K · sombra 8000 K+. Mezclar cálido y frío (principal cálida, relleno o ambiente frío) da profundidad.

**Recetas:**
- **Estudio de producto:** fondo curvo (*cyclorama*), luz de área grande (1–2 m) arriba a 45° como principal, otra más débil enfrente al otro lado (relleno 1:3), una estrecha detrás para el borde. HDRI de estudio flojo (0,2–0,5) para reflejos.
- **Interior de día:** cielo/HDRI exterior + sol por la ventana (ángulo 0,5–2°, intensidad 3–5) + *portal* de luz de área en la ventana (Cycles). Rebotes altos.
- **Interior de noche:** lámparas reales como fuentes (bombillas de 2700 K con potencia 20–60 W en Blender), HDRI casi apagado, algo de luz azul fría por la ventana.
- **Exterior:** cielo procedural *Nishita*/*Sky* o HDRI exterior; sol a 15–35° sobre el horizonte para sombras largas («hora dorada»); a mediodía queda plano.
- **Toon/estilizado:** una principal dura, ambiente plano de color, sin HDRI fotográfico.

**Comprobar siempre:** dirección de sombra coherente con la principal, que nada quede negro (relleno), que el protagonista sea la zona de más contraste.

## 5. Cámara y composición

| Intención | Focal | Notas |
|---|---|---|
| Producto, objeto | 50–100 mm | Altura ligeramente por encima, 10–25° hacia abajo |
| Detalle/macro | 85–135 mm | DOF marcado (f/1.8–f/2.8) |
| Interior | 18–28 mm | Cámara a 1,2–1,5 m, sin inclinar: corrige con *Shift Y* para verticales rectas |
| Arquitectura exterior | 24–35 mm | Verticales rectas (inclinación 0 + Shift) |
| Escena, diorama | 35–50 mm | O isométrica: ortográfica, rotación (54,74°, 0, 45°) |
| Personaje heroico | 35 mm desde abajo | |

- **Tercios:** protagonista en una intersección; horizonte en un tercio, nunca en el centro.
- **Profundidad:** algo en primer término (desenfocado), protagonista, fondo.
- **Líneas guía** hacia el protagonista; evita tangencias (bordes que se tocan justo).
- **Aire:** 10–20 % de margen; el protagonista no toca los bordes.
- **DOF:** enfoca al protagonista (`dof.focus_object`); f/2.8–f/8 según ARTE.md.

## 6. Gestión de color y render

- Vista **AgX** (Blender 4.0+), aspecto según ARTE.md (*Punchy* para más contraste). *Filmic* en versiones anteriores. Nunca *Standard* para fotorrealismo.
- Exposición: ajusta las luces, no la exposición, salvo ±0,5 EV final.
- **Revisión:** Eevee a 800 px por vista (fases 1–3), Cycles 32–64 muestras con denoise (fases 4–5).
- **Final:** Cycles 256–1024 muestras con denoise (OpenImageDenoise), *Filter Glossy* 0,5–1 contra luciérnagas, *Light Paths* limitados (clamp indirecto 5–10).

## 7. Comprobación al cerrar cada fase

- [ ] `inspeccion.py` sin errores (o cada aviso justificado en PLAN.md)
- [ ] Las 4 vistas miradas: escala creíble junto a una persona/puerta/mesa de referencia
- [ ] Nada flotando ni atravesado sin querer
- [ ] Silueta del protagonista legible en miniatura (reduce la hoja mentalmente a 200 px)
- [ ] Paleta y luz como en ARTE.md; comparado con `refs/`
- [ ] Ninguno de los fallos de §1
- [ ] Versión guardada

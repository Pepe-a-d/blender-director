# Plantilla de ARTE.md

Copia esto a `ARTE.md` en la carpeta del proyecto y rellénalo con lo que decidió el usuario. Cada línea ha de ser **comprobable** mirando un render: nada de «bonito» o «moderno» sin traducirlo a valores.

```markdown
# Dirección de arte — <nombre de la escena>

## Qué es
- Pieza: <objeto / escena / producto / interior / exterior / diorama>
- Uso: <web hero 16:9, póster 4:5, miniatura cuadrada, fondo de juego…>
- Protagonista: <qué tiene que mirar primero quien lo vea>
- Sensación: <3 adjetivos, p. ej. «cálido, tranquilo, artesanal»>

## Estilo
- Tipo: <fotorrealista / estilizado low-poly / clay / toon>
- Nivel de detalle: <bajo, medio, alto> — qué se detalla y qué no
- Bordes: bisel de <2–5 mm> en todo lo duro (o «aristas vivas» si es low-poly a propósito)
- Imperfección: <ninguna / leve (rugosidad variable) / desgaste visible>

## Paleta
| Uso | Color | Hex |
|---|---|---|
| Dominante (60 %) | | |
| Secundario (30 %) | | |
| Acento (10 %) | | |
| Neutros | | |
Nada fuera de la paleta salvo materiales naturales (madera, metal, piedra) en su color real.

## Materiales
- <material>: base <hex>, rugosidad <0.0–1.0>, metal <0/1>, textura <PBR Poly Haven X / procedural / ninguna>
- Prohibido: material por defecto, negro o blanco puros (usar ≥ 0.02 y ≤ 0.9 de valor), metal con rugosidad 0 salvo espejos

## Luz
- Ambiente: <HDRI «nombre» a <intensidad>, rotación <grados>> o <cielo procedural>
- Principal: <tipo> <temperatura K> desde <dirección/altura>, tamaño <m>
- Relleno: <ratio principal:relleno, p. ej. 3:1>
- Contraluz/borde: <sí/no, color>
- Hora/ambiente: <estudio / tarde dorada / nublado / noche>

## Cámara
- Formato: <16:9 · 1920×1080 / 4:5 · 1080×1350 …>
- Focal: <mm> · altura <m> · inclinación <grados>
- Profundidad de campo: <no / suave f/4 / marcada f/1.8> enfocando a <objeto>
- Composición: <regla de tercios, protagonista en tercio izquierdo, horizonte en tercio inferior…>

## Render
- Motor final: <Cycles / Eevee> · muestras <n> · denoise sí
- Color: AgX, aspecto <Base / Punchy / High Contrast…>, exposición <EV>

## Convenciones
- Unidades: métrico, 1 unidad = 1 m, escala aplicada siempre
- Nombres: `Tipo_Nombre_NN` (p. ej. `Silla_Comedor_01`), colecciones por grupo (Arquitectura, Muebles, Atrezo, Luces, Cámaras)
- Origen de cada objeto en su base

## Referencias (refs/)
- `refs/<archivo>` → se toma: <paleta / luz / forma / composición>

## Prohibido
- Objetos flotando o atravesándose sin querer
- Nombres por defecto (Cube.001)
- Escenas vacías: todo plano tiene primer término, término medio y fondo
- <lo que el usuario haya rechazado>
```

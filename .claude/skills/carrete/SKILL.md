---
name: carrete
description: Diseña un carrete (bobbin) con ranura helicoidal en C a partir de una descripción (núcleo o interior, cable, vueltas, devanados, pestañas, nervios…) y genera el STL, la vista previa, la macro de CATIA y/o el script de Fusion, o lo construye directamente en Fusion o CATIA. Úsala cuando el usuario pida un carrete, soporte o bobina nuevos para un núcleo, o cambiar uno existente en ejemplos/ o salidas/.
---

# Generar un carrete a partir de una descripción

El flujo es: descripción → JSON de parámetros → comprobar con `--resumen` → corregir hasta que
no haya errores → salidas. Python (`carrete/`) es la referencia. CATIA y Fusion construyen la
misma pieza con los mismos parámetros.

## 1. Datos imprescindibles

- Dimensiones del **núcleo** (la pieza en la que encaja el carrete) o del **interior libre**.
- **Diámetro del cable**, con su aislamiento.
- **Vueltas** de cada devanado.

Si falta alguno, pregúntalo. Todo lo demás tiene valor por defecto: dilo en la respuesta para
que el usuario lo corrija.

## 2. Escribir el JSON

Guárdalo en `salidas/<nombre>/<nombre>.json`. Basta con poner las claves que cambian:
`Carrete.from_dict` rellena el resto con los valores por defecto, y lo mismo hace cada devanado.
Usa `ejemplos/dos_devanados.json` como modelo completo.

| Clave | Def. | Significado y pistas |
|---|---|---|
| `forma` | "rectangular" | `"rectangular"`, `"redondo"` (núcleo redondo o elíptico) o `"poligonal"` (núcleo escalonado o hexagonal…) |
| `ancho_int`, `fondo_int` | 79.2, 46.5 | Rectangular: interior libre en X e Y (mm). Ver "Desde el núcleo" más abajo |
| `diam_int`, `diam_int_y` | 50, 0 | Redondo: diámetro interior; `diam_int_y` > 0 lo hace elíptico |
| `lados`, `entrecaras_int` | 6, 50 | Poligonal regular: lados y distancia interior entre caras (la cara 1 mira a +X) |
| `vertices` | "" | Poligonal irregular: `"x1 y1; x2 y2; ..."` interior de esquinas vivas, convexo; manda sobre `lados` |
| `pared` | 1.0 | Grosor de pared (1–1,5 para FDM) |
| `radio_ext` | 4.0 | Radio de acuerdo exterior (rectangular y poligonal). El interior tiene radio `radio_ext − pared` (vivo si ≤ 0) |
| `altura` | 90 | Altura total (dato o calculada, según `cota_calculada`) |
| `diam_cable` | 4.6 | Diámetro del cable (global; cada devanado puede tener el suyo) |
| `holgura` | 0.2 | Holgura radial cable-ranura |
| `fondo_c` | 0.5 | Material bajo la ranura |
| `angulo_c` | 180 | Ángulo que abraza la C. 180 es un semicírculo; con 200–220 el cable encaja a presión ("clip") |
| `land_min` | 0.6 | Pared mínima entre ranuras contiguas |
| `cota_calculada` | "paso" | Qué se deduce: `"paso"` (rellena la altura), `"altura"` (lo más compacto), `"margen_sup"` o `"margenes"` (centrado). Salvo con "paso", el paso es dato |
| `extremos` | "helicoidal" | `"helicoidal"` o `"plano"` (escalón al principio y al final de la ranura) |
| `margen_inf`, `margen_sup` | 7, 7 | Altura libre en los extremos (medida desde la pestaña, si la hay) |
| `sep_devanados` | 8 | Hueco entre devanados |
| `brida_ancho`, `brida_espesor`, `brida_holgura`, `brida_dist` | 4.6, 1.1, 0.2, 1.0 | Ranuras para bridas junto a la entrada y la salida del cable |
| `pestana_inf`, `pestana_sup`, `pestana_entre` | false | Pestañas horizontales |
| `pestana_vuelo`, `pestana_espesor` | 4.0, 1.0 | Cuánto sobresalen y su espesor |
| `nervios` | 0 | Nervios interiores por cara (1–2) que tocan el núcleo para que el carrete no baile; en los redondos, en total (4–8) |
| `nervio_ancho`, `nervio_holgura`, `nervio_chaflan` | 2.0, 0.1, 0.5 | Holgura negativa = apriete |
| `nucleo_ancho`, `nucleo_fondo` | 0, 0 | Núcleo real (X, Y) para los nervios. 0 = el mayor que cabe. Redondo: `nucleo_ancho` = diámetro del núcleo (con 0 no hay hueco para nervios); poligonal: entre caras de un núcleo de la misma forma |
| `res_angulo`, `res_circulo` | 5, 40 | Resolución, solo del STL de Python |
| `devanados` | [{vueltas: 11}] | Lista de abajo arriba; las claves de cada devanado van en la tabla siguiente |

Claves de cada devanado:

| Clave | Def. | Significado |
|---|---|---|
| `vueltas` | 10 | Vueltas pedidas. El devanado termina en el extremo de una cara, así que las reales se aproximan a estas |
| `sentido` | "D" | "D" (antihorario al subir, visto desde +Z) o "I" |
| `cara_inicio` | "-Y" | Cara por la que entra el cable: "+X", "+Y", "-X" o "-Y"; en los poligonales "1", "2"… (o +X… = la cara más próxima) |
| `cara_fin` | "auto" | Cara de salida. "auto" toma la de vueltas más próximas (en los redondos, las vueltas exactas); para que salga por el mismo lado, igual a `cara_inicio` |
| `diam_cable` | null | Si es null usa el global |
| `paso` | null | Si es null y la cota no es "paso", vale 2·rg + max(land_min, 1) |
| `sep_siguiente` | null | Si es null usa `sep_devanados` |
| `bridas_inicio`, `bridas_fin` | true | Ranuras de brida en la entrada y la salida |
| `nombre` | "" | Etiqueta libre |

**Desde el núcleo.** Si el usuario da el núcleo W × D (esquinas vivas) en lugar del interior:
1. `r_int = max(radio_ext − pared, 0)` y `k = r_int·(1 − 1/√2)`.
2. `ancho_int = W + 2k + 2g` y `fondo_int = D + 2k + 2g`, con g ≈ 0,2–0,3 mm de holgura de
   montaje.
3. Pon `nervios: 1` (o 2 en caras largas), y `nucleo_ancho = W`, `nucleo_fondo = D`. Así los
   nervios llenan el hueco que dejan los radios y el carrete queda fijo.

**Interpretaciones habituales**:
- "Primario y secundario" son dos devanados.
- "Altura 90 y que lo llene" → `cota_calculada: "paso"`.
- "Lo más bajo posible" → `"altura"`.
- "Centrado con paso 5" → `"margenes"` y `paso: 5`.
- "Que no se mueva" → nervios.
- "Clip" o "a presión" → `angulo_c` 200–210.

## 3. Comprobar y corregir

```
python -m carrete salidas/<n>/<n>.json --resumen --png salidas/<n>/<n>.png --idioma es
```

Lee el resumen y mira la imagen con Read. Az 35° muestra las caras −X y −Y; az 215°, las +X y
+Y; la planta tiene +X a la derecha.

El resumen da la envolvente exterior, la altura y los márgenes resueltos, la altura de los
nervios y, por devanado: vueltas reales/pedidas, cara de salida, paso, pared entre ranuras,
boca de la C, z y longitud del cable. Corrige mientras haya `ERROR` y considera cada `Aviso`:

| Mensaje | Arreglo típico |
|---|---|
| No cabe… pared mínima entre ranuras / Los devanados no caben / se salen | Menos vueltas, más altura, márgenes o separaciones menores, o cambiar `cota_calculada` a "altura" |
| Paso … demasiado pequeño | `paso ≥ 2·(d/2 + holgura) + land_min` |
| El núcleo … no cabe en el interior | Más interior, o menos `radio_ext` |
| Los nervios no caben | Menos nervios o más estrechos |
| Ranuras de brida tocan la ranura contigua | Más paso o bridas más finas |
| Solo cabe una ranura de brida | Más margen en ese extremo |
| Un nervio tapa el paso de una brida | Cambiar `nervios` (1 ↔ 2), `brida_dist` o `cara_inicio` |
| La brida no pasa por dentro | Hueco pared-núcleo < espesor de brida: aceptable si la brida va por fuera |

## 4. Salidas (solo las que pida el usuario)

```
python -m carrete salidas/<n>/<n>.json -o salidas/<n>/<n>.stl                  # STL para imprimir
python -m carrete salidas/<n>/<n>.json --catia salidas/<n>/<n>.catvbs          # macro de CATIA
python -m carrete salidas/<n>/<n>.json --fusion salidas/<n>/<n>.py             # carpeta salidas/<n>/<n>/ con .py y .manifest
```

El STL se verifica al guardarlo: debe decir que es una variedad cerrada.

**Construir directamente en el CAD**, solo si lo pide:
- Fusion: `python pruebas/cad.py fusion salidas/<n>/<n>.json`. Usa el servidor MCP local de
  Fusion, que tiene que estar abierto, y crea un diseño nuevo "Sin título".
- CATIA: `python pruebas/cad.py catia salidas/<n>/<n>.json --nombre <Pieza>`. Usa cscript,
  CATIA tiene que estar abierto, y crea una pieza nueva.
- En ambos casos: **no guardar** y no tocar otros documentos del usuario. Tardan de segundos a
  minutos, según las vueltas.
- Para comprobar que el CAD coincide con Python: `python pruebas/validar_cad.py catia|fusion <json>`.

## 5. Informe al usuario

Incluye:
- Las dimensiones que importan: envolvente exterior, altura, paso, vueltas reales y caras de
  entrada y salida de cada devanado, longitud de cable y alto de los nervios.
- Los valores por defecto que asumiste.
- Los avisos que quedan.
- Las rutas de los archivos. Envía la vista previa PNG.

# Arquitectura

## Coordenadas y contorno

- Z es el eje del núcleo y el carrete va de z = 0 a z = altura. X es el "ancho" y Y el "fondo".
- Cara exterior de la pared: rectángulo redondeado de semiejes `a = ancho_int/2 + pared`,
  `b = fondo_int/2 + pared` y radio `R = radio_ext`. La cara interior es su desplazamiento
  `-pared`, con radio `r_int = max(R - pared, 0)`.
- `s` es la longitud de arco sobre el contorno exterior, en sentido antihorario visto desde +Z,
  con s = 0 en (a, 0), es decir, en el centro de la cara +X. Caras: `CARAS = ("+X", "+Y", "-X", "-Y")`.
- La normal exterior N y la tangente T = (-Ny, Nx) se obtienen de `Contorno.evaluar(s)`.
  `tramo_cara(cara)` da el intervalo [sa, sb] de la parte plana de esa cara.
- Perfil de la ranura en un plano normal a la pared, con coordenadas (u, ζ):
  - u es la distancia hacia fuera desde la cara exterior.
  - ζ = z − z_guía.
  - Ranura de radio `rg = d/2 + holgura` con centro en `uc = fondo_c + rg`.
  - El relleno llega hasta `F = uc + rg·sin((angulo_c − 180)/2)`.
- Guía: es el eje del cable, a la distancia `uc` de la pared. Tiene pendiente constante a lo
  largo de sí misma: z es lineal en su propia longitud de arco, con rectas en las caras y arcos
  de hélice en las esquinas. Así es G1, que Fusion exige para los barridos. Fuera de [0, sN] la
  guía sigue recta por la tangente.

## Módulos (`carrete/`)

| Módulo | Contenido |
|---|---|
| `modelo.py` | `Devanado` y `Carrete` (dataclasses, `to_dict`/`from_dict`/`cargar`/`guardar`), `Contorno`, `calcular(c) -> Disposicion`, `nucleo_usado`, `resumen` |
| `malla.py` | `construir(c, dp)` → `manifold3d.Manifold`; `barrido`, `prisma_anular`, `nervio_2d`, `cunas_chaflan`, `caja_orientada`; `malla_numpy`, `verificar_stl`, `guardar_stl`, `seccion_vertical`/`horizontal` |
| `vista.py` | `render(V, T, az, el)` con el algoritmo del pintor (PIL) y el triedro X/Y/Z (`dibujar_ejes`), y `vista_previa(pieza, ruta)` (3 vistas, para `--png`) |
| `idioma.py` | `t(plantilla_es, **kw)`: traduce al idioma activo (es/en) con el diccionario `EN` y aplica `format`. `poner_idioma(cod, guardar)`; el idioma se recuerda en `~/.carrete.json`. En `malla.py` se importa como `tr` porque `t` es variable de bucle |
| `gui.py` | `App` (tkinter + matplotlib). `_mostrar_calculados` pinta en azul y bloquea las cotas deducidas; `_exactos` guarda el valor exacto mientras no se edite el texto; `exportar_cad` abre la ventana CATIA/Fusion |
| `exportar.py` | `SECCIONES` (tabla clave Python ↔ nombre CATIA ↔ comentario), `bloque_catia`, `macro_catia`, `guardar_macro_catia`, `bloque_fusion`, `script_fusion`, `guardar_script_fusion` |
| `__main__.py` | CLI: `--resumen`, `-o`, `--png`, `--catia`, `--fusion` |

Flujo: JSON → `Carrete` → `calcular()` → `Disposicion`, que se construye con `malla.construir`
(Python), `CATMain` (CATIA) o `Constructor.construir` (Fusion). `Disposicion.ok` es False si hay
`errores`; los `avisos` no impiden construir.

`Disposicion` contiene:
- `cont`, `r_int`, `eps`, `nucleo_max`;
- `devs`, una lista de `DevCalc` con: n, p, s0, sN, dirn, z0, z1, env_inf, env_sup, rg, uc, F,
  land, abertura, cara_ini, cara_fin y long_cable;
- `ventanas` = [(s, z, idx, 'ini'|'fin')], con `w_vent` y `h_vent`;
- `pestanas` = [(za, zb)] y `vuelo`;
- `altura`, `margen_inf`, `margen_sup`;
- `nervios` = [(cara, nx, ny, t, h, ch)], `nervio_ancho` y `nucleo`.

## Correspondencia entre implementaciones

- Nombres de parámetros: `exportar.SECCIONES` es la fuente. Fusion usa las claves de Python en
  su dict `PARAMETROS`; CATIA usa los nombres en mayúsculas. Estos difieren:
  - `pestana_espesor` → `PESTANA_ESP`
  - `sep_devanados` → `SEP_DEV`
- Devanados en CATIA: `Dev i, vueltas, sentido, cara_ini, cara_fin, diam, paso, sep, bridas_ini, bridas_fin`.
  Un 0 significa "por defecto o global".
- `calcular` existe en las tres implementaciones y debe dar números idénticos:

| | Python | CATIA | Fusion |
|---|---|---|---|
| Lógica | `modelo.calcular` | `Function Calcular()` | `calcular(d)` |
| Resultados | `DevCalc`, `Disposicion` | globales `W_P, W_S0, W_SN, W_Z0, W_EI, W_ES…` (devanados), `V_S, V_Z` (ventanas), `P_ZA, P_ZB` (pestañas), `NV_NX, NV_NY, NV_T, NV_H, NV_CH` (nervios) | dict `lay` con `devs` (p, s0, sN, z0, z1, ei, es, F, uc, rg), `ventanas`, `pestanas`, `nervios`, `altura`, `margen_inf`, `margen_sup`, `nucleo` |
| Núcleo de los nervios | `nucleo_usado` | `NucleoUsado` | `nucleo_usado` |

  Además, en CATIA `ALTURA`, `MARGEN_INF` y `MARGEN_SUP` se sobrescriben con lo calculado.
- La función `resumen` también está en Fusion.
- Las plantillas son los propios `catia/Carrete.catvbs` y `fusion/Carrete/Carrete.py`. Su
  bloque de parámetros se genera con `exportar` desde `Carrete()`, y `pruebas/test_plantillas.py`
  lo comprueba.

## Geometría (resumen de `calcular`)

- **Cadena de cotas**: `H = e_inf + m_inf + Σ(n+1)·p + Σsep + m_sup + e_sup`. Cada devanado
  ocupa n+1 pasos y e_* es el espesor de la pestaña si la hay. `cota_calculada` elige qué se
  deduce:
  - `"paso"`: un mismo land rellena la altura; error si land < land_min.
  - `"altura"`: H.
  - `"margen_sup"`: el margen superior.
  - `"margenes"`: los dos márgenes, iguales (centrado).
  
  En los tres últimos casos el paso es dato y vale `dv.paso` o, si no se da,
  `2·rg + max(land_min, 1)`. En archivos antiguos `modo_paso` "auto" equivale a "paso" y
  "manual" a "margen_sup".
- **Devanado**:
  - Empieza en el extremo de `cara_inicio` según el sentido (D = antihorario al subir).
  - Termina en el extremo de `cara_fin`. Con `"auto"` se elige la cara cuyo número de vueltas
    queda más cerca del pedido.
  - `n = sN/L` (vueltas reales), `env_inf = z`, `z0 = env_inf + p/2`, `z1 = z0 + n·p`,
    `env_sup = z1 + p/2`.
- **Banda**: prisma anular (u de −eps a F, z de env_inf a env_sup). Se le restan el tubo de la
  ranura y, con `extremos="helicoidal"`, las cuñas inferior y superior (barridos de media vuelta).
- **Ranuras de brida (ventanas)**:
  - Hay dos por cada extremo de devanado, una por encima y otra por debajo del cable.
  - Están a `brida_dist` del extremo de la cara.
  - Su borde interior queda a `off = min(0.4·d, p − rg − h_vent − 0.3)` del eje del cable. Si
    off < 0 hay aviso y off = 0.01.
  - Son pasantes y simétricas respecto al plano medio de la pared, con Fm + 1 mm más allá de
    cada cara.
- **Pestañas**: offset del rectángulo exterior (vuelo). Puede haber una inferior, una superior
  y una centrada en cada hueco entre devanados.
- **Nervios interiores**:
  - Núcleo: `nucleo_usado` toma el dado, o el máximo que cabe con esquinas vivas si es 0.
    Cabe si `(max(0, W/2−(A−r)))² + (max(0, D/2−(B−r)))² ≤ r²`.
  - Alto `h = hueco − nervio_holgura`, con hueco = A − W/2 (caras ±X) o B − D/2 (caras ±Y).
    Si h < 0.05 no se ponen en ese eje (aviso).
  - Centros `t = Lf·((k+0.5)/n − 0.5)` sobre la tangente, con Lf = 2(B − r_int) en ±X y
    2(A − r_int) en ±Y. Error si n·ancho > Lf.
  - Chaflán `ch = min(nervio_chaflan, 0.8·h, 0.45·H)`, y 0 si < 0.01.
  - El nervio entra 0.5·pared en la pared.
  - Avisos: si el hueco < espesor de brida, o si un nervio tapa el paso de una brida
    (`|tv − t| < (w_vent + ancho)/2`).

## Construcción en cada programa

- **Python** (`malla.construir`):
  1. La sección de la pared (CrossSection, anillo ∪ rectángulos de los nervios) se extruye.
  2. Se unen las bandas (prisma − cuñas − tubo) y las pestañas.
  3. Se restan las cuñas de los chaflanes de los nervios y las cajas de las ranuras de brida.
- **CATIA** (`CATMain`):
  - Cada devanado va en su propio Body: Pad anular − Slot de la ranura − 4 Slots de cuña. Luego
    se suma (Add) al PartBody.
  - Pestañas: Pads.
  - Nervios: `PerfilPoli` (líneas 3D GSD + Join) y Pad simétrico de semiancho `NERVIO_ANCHO/2`.
  - Ranuras de brida: Pockets simétricos de profundidad `Fm + 0.5·PARED + 1`.
  - Si `EXPORTAR_STL` <> "", exporta STL al final.
- **Fusion** (`Constructor.construir`):
  - Mismas operaciones con extrusiones y barridos (`barrido_corte`), y la guía como NURBS.
  - Nervios: `plano_vertical` + `poligono` + extrusión Join con `setSymmetricExtent(w/2, False)`.
  - Ranuras: extrusión simétrica `Fm + 0.5·pared + 1`.
  - Con `MOSTRAR_MENSAJE = True` muestra al final un cuadro con el resumen.

# Arquitectura

## Coordenadas y contorno

- Z es el eje del núcleo y el carrete va de z = 0 a z = altura. X es el "ancho" y Y el "fondo".
- `forma`: `"rectangular"`, `"redondo"` o `"poligonal"`. `geometria(c)` da los arcos de la cara
  exterior: lista `[(cx, cy, r, phi0, beta)]` (la normal gira de phi0 a phi0 + beta; r = 0 es un
  vértice vivo), las etiquetas de las caras, si es redondo y el polígono interior Q.
  - rectangular y poligonal: Q = polígono interior de esquinas vivas (rectángulo
    `ancho_int x fondo_int`, regular de `lados` y `entrecaras_int` con la cara 1 centrada en +X, o
    `vertices`). `arcos_poligono(Q, pared, R)`: un arco de radio R por vértice, con el centro en Q
    desplazado `pared − R`; empieza por el vértice 2, así el arco k va tras la cara k + 1.
  - redondo: `arcos_redondo(dx, dy, pared)`: círculo = 4 arcos; elipse = 6 arcos tangentes por
    cuadrante (radios de curvatura en el centro de cada tramo, corregidos por mínimos cuadrados
    para cerrar en (a, 0) y (0, b)); radios exteriores = interiores + pared, mismos centros.
- `Contorno(arcos, caras, res, redondo)`: arcos unidos por rectas tangentes. La recta que
  precede al arco k es la cara `caras[k]`; s = 0 en el punto medio de la cara 0 (en +X). Caras:
  `+X, +Y, -X, -Y` (rectangular), `"1".."n"` (poligonal; `resolver_cara` acepta también +X… = la
  cara de normal más próxima, con desempate por la primera) y, en los redondos, los puntos de
  normal 0, 90, 180 y 270° (tramos de longitud nula; `cara_fin="auto"` da las vueltas exactas).
- La cara interior es el contorno desplazado −pared (`arcos_desplazados`; un radio ≤ 0 pasa a
  vértice vivo). `Disposicion.cont_int` la guarda. `r_int = max(R − pared, 0)` (redondo: el menor
  radio interior).
- La normal exterior N y la tangente T = (-Ny, Nx) se obtienen de `Contorno.evaluar(s)`.
  `tramo_cara(cara)` da el intervalo [sa, sb] de la parte plana de esa cara.
- `giro_acum(s)` = ángulo girado por la normal desde s = 0 (Σ longitud/radio en los arcos): la
  guía usa λ = σ + u·(giro), válido con un radio distinto en cada arco.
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
| `modelo.py` | `Devanado` y `Carrete` (dataclasses, `to_dict`/`from_dict`/`cargar`/`guardar`), `geometria`, `Contorno`, `resolver_cara`, `calcular(c) -> Disposicion`, `Nucleo` (núcleo y nervios por forma), `nucleo_usado` (rectangular), `resumen`, `nombre_medidas` |
| `malla.py` | `construir(c, dp)` → `manifold3d.Manifold`; `barrido`, `prisma_anular`, `nervio_2d`, `cunas_chaflan`, `caja_orientada`; `malla_numpy`, `verificar_stl`, `guardar_stl`, `seccion_vertical`/`horizontal` |
| `vista.py` | `render(V, T, az, el)` con el algoritmo del pintor (PIL) y el triedro X/Y/Z (`dibujar_ejes`), y `vista_previa(pieza, ruta)` (3 vistas, para `--png`) |
| `idioma.py` | `t(plantilla_es, **kw)`: traduce al idioma activo (es/en) con el diccionario `EN` y aplica `format`. `poner_idioma(cod, guardar)`; el idioma se recuerda en `~/.carrete.json`. En `malla.py` se importa como `tr` porque `t` es variable de bucle |
| `gui.py` | `App` (tkinter + matplotlib). Pestañas de forma (`FORMAS_UI`, `_formas`, `_avanzado`, `_cambio_forma`: etiquetas `ETIQ_FORMA` y caras de la tabla según la forma). `_mostrar_calculados` pinta en azul y bloquea las cotas deducidas; `_exactos` guarda el valor exacto mientras no se edite el texto; `exportar_cad` abre la ventana CATIA/Fusion |
| `exportar.py` | `SECCIONES` (tabla clave Python ↔ nombre CATIA ↔ comentario), `bloque_catia`, `macro_catia`, `guardar_macro_catia`, `bloque_fusion`, `script_fusion`, `guardar_script_fusion` |
| `__main__.py` | CLI: `--resumen`, `-o`, `--png`, `--catia`, `--fusion` |

Flujo: JSON → `Carrete` → `calcular()` → `Disposicion`, que se construye con `malla.construir`
(Python), `CATMain` (CATIA) o `Constructor.construir` (Fusion). `Disposicion.ok` es False si hay
`errores`; los `avisos` no impiden construir.

`Disposicion` contiene:
- `cont`, `cont_int`, `forma`, `r_int`, `eps`, `nucleo_max`;
- `devs`, una lista de `DevCalc` con: n, p, s0, sN, dirn, z0, z1, env_inf, env_sup, rg, uc, F,
  land, abertura, cara_ini, cara_fin y long_cable;
- `ventanas` = [(s, z, idx, 'ini'|'fin')], con `w_vent` y `h_vent`;
- `pestanas` = [(za, zb)] y `vuelo`;
- `altura`, `margen_inf`, `margen_sup`;
- `nervios` = [(cara, px, py, nx, ny, h, ch)] ((px, py) = centro de la base en la cara interior,
  (nx, ny) = normal exterior), `nervio_ancho` y `nucleo`.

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
| Resultados | `DevCalc`, `Disposicion` | globales `W_P, W_S0, W_SN, W_Z0, W_EI, W_ES…` (devanados), `V_S, V_Z` (ventanas), `P_ZA, P_ZB` (pestañas), `NV_PX, NV_PY, NV_NX, NV_NY, NV_H, NV_CH` (nervios) | dict `lay` con `devs` (p, s0, sN, z0, z1, ei, es, F, uc, rg), `ventanas`, `pestanas`, `nervios`, `altura`, `margen_inf`, `margen_sup`, `nucleo` |
| Contorno | `geometria`, `Contorno`, `arcos_desplazados` | `Geometria`, `InitContorno` (arrays `AR_*` de arcos y `PK_*` de piezas con `PK_R` por arco), `EvalInterior` (redondos) | `geometria`, `Contorno`, `arcos_desplazados` |
| Núcleo de los nervios | `Nucleo`, `nucleo_usado` | `CalcNervios`, `NucleoUsado` | `Nucleo`, `nucleo_usado` |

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
- **Pestañas**: offset del contorno exterior (vuelo). Puede haber una inferior, una superior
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
    (distancia entre la ranura y el pie exterior del nervio < (w_vent + ancho)/2, en la misma
    cara; en los redondos en cualquiera).
  - Poligonal: núcleo = Q reducido δ (misma forma); `nucleo_ancho` = su medida entre caras, con
    D_ins = 2·(menor distancia del eje a una cara) y δ = (D_ins − nucleo_ancho)/2. Cabe si
    δ ≥ δ_min = max r_int·(1 − cos(β/2)) (β = giro en cada vértice); 0 = el mayor (δ = δ_min).
    n nervios por cara en el tramo recto (cara menos r_int·tan(β/2) en cada extremo), alto δ − holgura.
  - Redondo: núcleo circular de diámetro `nucleo_ancho` (0 = min(diámetros), sin hueco). `nervios`
    = total, en s = k·L_int/n sobre la cara interior; alto = distancia por la normal hasta el
    círculo − holgura. Error si n·ancho > min(L_int, π·D_núcleo).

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

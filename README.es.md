# Carretes con ranura helicoidal en C

[English](README.md) | **Español**

Generación paramétrica de carretes para devanados de inductores y transformadores, con una o
varias ranuras helicoidales en forma de C para encajar el cable, ranuras para bridas junto a la
entrada y la salida de cada devanado, pestañas horizontales y nervios interiores opcionales.
El carrete puede ser **rectangular**, **redondo** (circular o, como opción avanzada, elíptico) o
**poligonal** (regular o, como opción avanzada, cualquier polígono convexo dado por sus
vértices). La misma geometría está implementada de tres formas:

| Carpeta | Qué es | Salida |
|---|---|---|
| `carrete/`, `Carrete.pyw` | Programa Python con interfaz gráfica (y línea de comandos) | STL estanco, listo para imprimir; parámetros para CATIA y Fusion |
| `catia/Carrete.catvbs` | Macro de CATIA V5 (probada en V5R21) | CATPart con árbol de operaciones |
| `fusion/Carrete/` | Script de Autodesk Fusion | Diseño paramétrico con historial |
| `ejemplos/*.json` | Parámetros de ejemplo (los lee el programa Python y el script de Fusion) | |

Las tres comparten parámetros y convenios y se comprueban unas contra otras:
* la lógica (vueltas reales, pasos, cadena de alturas, ranuras de brida, pestañas, nervios) da
  exactamente lo mismo en cientos de casos aleatorios;
* con 1 y 2 devanados, sentidos D e I, extremos helicoidales y planos, pestañas y nervios, el
  volumen exacto de CATIA y de Fusion coincide con el de la malla Python en menos de un 0,02 %;
  los vértices del STL de CATIA quedan a menos de 0,003 mm de la malla Python y los de Fusion a
  menos de 0,06 mm (en los dos sentidos; lo que queda es el facetado de los STL). Los carretes
  redondos, elípticos, hexagonales y poligonales irregulares se han comprobado igual en CATIA
  (< 0,015 mm, < 0,02 %).

---

## 1. Programa Python (STL directo)

### Instalación
Python 3.10 o posterior y:

```powershell
pip install numpy manifold3d pillow matplotlib
```
(Para las pruebas de `pruebas/` hacen falta además `scipy` y, para CATIA, `pywin32`.)

### Uso
* Doble clic en `Carrete.pyw`, o `python -m carrete [parametros.json]`.
* Edita los parámetros a la izquierda; **Actualizar vista** (o marca *Actualizar al editar*).
* **Forma**: las pestañas de arriba de *Núcleo y pared* eligen la forma. *Rectangular*: ancho y
  fondo interiores. *Redondo*: diámetro interior; marca *Elíptico (avanzado)* para dar otro
  diámetro en Y. *Poligonal*: número de lados y medida interior entre caras (la cara 1 mira a
  +X); marca *Polígono irregular (avanzado)* para escribir en su lugar los vértices interiores
  (se rellena con el polígono regular actual para que lo edites). Las caras que ofrece la tabla
  de devanados siguen a la forma.
  La pestaña *Vista 3D* se gira arrastrando, y el triedro de la esquina (X rojo, Y verde, Z azul)
  gira con la pieza; *Secciones* muestra cortes x = 0, y = 0 y la planta
  con el inicio (verde) y el final (rojo) de cada devanado.
* **Cotas calculadas**: la altura total es la suma de pestaña inferior + margen inferior +
  devanados + separaciones + margen superior + pestaña superior, así que una de ellas se deduce
  de las demás. En *Cota que se calcula* eliges cuál: el paso (rellena la altura), la altura
  total, el margen superior o los dos márgenes (devanados centrados). Esa cota se rellena sola,
  en azul y sin poder editarse; con el paso calculado, la columna *Paso* de los devanados muestra
  el paso de cada uno. Al cambiar de cota calculada la pieza no cambia: el valor que se veía pasa
  a ser dato. La columna *Reales* da las vueltas reales y la cara de salida de cada devanado, y
  bajo los nervios se muestra el núcleo usado y el alto de los nervios.
* **Exportar STL…** guarda el STL y, al lado, un `.json` con los parámetros. El resumen indica
  si el STL es estanco y variedad (se comprueba tal como queda en float32).
* **CATIA / Fusion…** muestra los parámetros actuales listos para la macro de CATIA (la
  `Sub Parametros()` completa) y para el script de Fusion (el diccionario `PARAMETROS`): se
  pueden copiar o guardar como macro / script completos, listos para ejecutar.
* **Guardar / Cargar parámetros…** para trabajar con `.json` (los antiguos con `angulo_inicio` o
  `modo_paso` se siguen pudiendo cargar).
* El desplegable **🌐 Idioma** de la barra cambia la interfaz y los mensajes entre español e
  inglés sin perder los parámetros. La elección se recuerda en `~/.carrete.json`; la primera vez
  se usa el idioma del sistema. En la línea de órdenes, `--idioma es|en` (o `--lang`).
* Sin interfaz (se pueden combinar):

  ```powershell
  python -m carrete parametros.json -o carrete.stl
  ```
  ```powershell
  python -m carrete parametros.json --catia Carrete_X.catvbs --fusion Carrete_X.py
  ```
  ```powershell
  python -m carrete parametros.json --resumen --png vista.png
  ```
  `--png` guarda una vista previa (dos isométricas opuestas y la planta). Las opciones tienen
  también nombre en inglés: `--output` (= `-o`), `--summary` (= `--resumen`), `--lang`.
  `--fusion Nombre.py` crea la carpeta `Nombre/` con `Nombre.py` y `Nombre.manifest` (Fusion
  exige que el script esté en una carpeta con su mismo nombre).

### Parámetros (mm y grados)
| Parámetro | Significado |
|---|---|
| `forma` | Forma: `rectangular`, `redondo` o `poligonal`. |
| `ancho_int`, `fondo_int` | Rectangular: hueco interior libre (X, Y). Las esquinas interiores tienen radio `radio_ext − pared` (o vivas si es ≤ 0); el resumen da el núcleo máximo de esquinas vivas que cabe. |
| `diam_int`, `diam_int_y` | Redondo: diámetro interior (en X) y, si `diam_int_y` > 0, diámetro interior en Y (elíptico; 0 = circular). La elipse se aproxima con 24 arcos tangentes (error muy por debajo de la centésima en proporciones normales). |
| `lados`, `entrecaras_int` | Polígono regular: número de lados y distancia interior entre caras opuestas (diámetro inscrito). La cara 1 mira a +X y las demás se numeran en sentido antihorario. |
| `vertices` | Polígono irregular (si no está vacío manda sobre `lados` y `entrecaras_int`): `"x1 y1; x2 y2; …"`, las esquinas vivas de la cara interior, convexo. La cara 1 va del vértice 1 al 2. |
| `pared` | Grosor de la pared que abraza el núcleo. |
| `radio_ext` | Radio de acuerdo de la cara exterior de la pared (por donde dobla el cable); rectangular y poligonal. |
| `altura` | Altura total del carrete (pestañas incluidas). |
| `diam_cable` | Diámetro del cable (se puede cambiar por devanado). |
| `holgura` | Holgura radial cable-ranura: radio de ranura = d/2 + holgura. |
| `fondo_c` | Material entre el fondo de la ranura y la pared. |
| `angulo_c` | Ángulo que abraza la C: 180° = media caña; > 180° = el cable entra a presión (clip). Se indica la abertura resultante. |
| `land_min` | Pared mínima entre ranuras contiguas. |
| `cota_calculada` | Qué cota de la altura se deduce de las demás: `paso` (el paso se calcula para llenar la altura, con el mismo hueco entre ranuras en todos los devanados), `altura` (altura total), `margen_sup` (margen superior) o `margenes` (los dos márgenes, iguales). En las tres últimas el paso de cada devanado es dato. |
| `extremos` | `helicoidal`: la banda empieza y acaba siguiendo la hélice (no hay material bajo la primera vuelta ni sobre la última) y el cable entra y sale libre por encima/debajo de la rampa. `plano`: banda con caras horizontales; la ranura se prolonga recta por la tangente hasta salir de la banda por la esquina. |
| `margen_inf`, `margen_sup` | Pared libre en los extremos del carrete (medida desde la pestaña, si la hay). |
| `sep_devanados` | Separación entre devanados (se puede cambiar por devanado). |
| `brida_ancho`, `brida_espesor`, `brida_holgura` | Bridas: cada ranura mide (ancho + 2·holgura) en horizontal × (espesor + 2·holgura) en vertical. Por defecto 5 × 1,5 mm, como en los carretes originales. |
| `brida_dist` | Distancia desde el extremo de la cara (donde el cable entra en la ranura o sale de ella) hasta la ranura de brida. |
| `pestana_inf`, `pestana_sup`, `pestana_entre` | Pestañas horizontales abajo, arriba y en el centro de cada hueco entre devanados. |
| `pestana_vuelo`, `pestana_espesor` | Cuánto sobresale la pestaña de la cara exterior de la pared (es un desplazamiento del contorno de la pared: radio `radio_ext + vuelo`) y su espesor. |
| `nervios` | Nervios interiores por cara (0 = ninguno), repartidos a lo largo de cada cara plana interior; en los redondos, el número total de nervios, repartidos por igual alrededor del interior empezando en +X. Llegan hasta el núcleo y lo fijan: el hueco interior es mayor que el núcleo por los radios de acuerdo y sin nervios el carrete baila. |
| `nervio_ancho` | Ancho de cada nervio. |
| `nucleo_ancho`, `nucleo_fondo` | Rectangular: núcleo en X e Y. 0 = el mayor que cabe con esquinas vivas (si das solo uno, el otro es el mayor que cabe con él). Si el núcleo no cabe por las esquinas, error. Poligonal: `nucleo_ancho` es la medida entre caras de un núcleo de la misma forma que el interior (0 = el mayor que cabe con esquinas vivas). Redondo: `nucleo_ancho` es el diámetro de un núcleo redondo (0 = el diámetro interior, que no deja sitio a los nervios). `nucleo_fondo` solo se usa en el rectangular. |
| `nervio_holgura` | Holgura entre nervio y núcleo por cada lado (negativa = apriete). Alto del nervio = (interior − núcleo)/2 − holgura. |
| `nervio_chaflan` | Chaflán de entrada a 45° arriba y abajo de la punta del nervio (como mucho 0,8 × alto). |
| `res_angulo`, `res_circulo` | Resolución de la malla (solo programa Python). |

Por devanado (de abajo arriba):
* `vueltas` (número real), `sentido` (D = dextrógiro, antihorario visto desde arriba al subir;
  I = levógiro).
* `cara_inicio` (`+X`, `+Y`, `-X`, `-Y`; en los poligonales `1`, `2`…, y también se admiten
  `+X`… con el significado de la cara cuya normal está más próxima a esa dirección; en los
  redondos las "caras" son los puntos cuya normal mira a +X, +Y, -X o -Y): cara por la que entra el cable. El devanado empieza
  en el **extremo** de esa cara, justo donde acaba la esquina: el cable llega recto, tangente a
  la cara, y no hay que doblarlo para meterlo en la ranura.
* `cara_fin` (`auto`, `+X`, `+Y`, `-X`, `-Y`): cara por la que sale. El devanado termina en el
  extremo de esa cara (justo antes de la esquina) y el cable sale recto por la tangente. De
  todos los finales posibles en esa cara se toma el que deja el número de vueltas más próximo
  al pedido; con `auto` se prueban las cuatro caras. El resumen da las vueltas reales y la cara
  de salida. Ejemplo: 10 vueltas entrando por `-Y` con `auto` dan 9,98 vueltas que salen por el
  final de la cara anterior (la misma esquina por la que entró, una altura más arriba); con
  10,5 vueltas sale por el lado opuesto. En los redondos `auto` da exactamente las vueltas
  pedidas y el resumen da la dirección de la salida (por ejemplo `90°`).
* Opcionales: `diam_cable`, `paso` (dato salvo con `cota_calculada = paso`; vacío = 2·r +
  máx(`land_min`, 1)), `sep_siguiente`, `bridas_inicio`, `bridas_fin`.

---

## 2. Macro de CATIA V5 (`catia/Carrete.catvbs`)

1. *Herramientas > Macro > Macros…* > *Bibliotecas de macros…*: tipo *Directorios*, añade la
   carpeta `catia` (o la carpeta donde guardes una macro exportada desde el programa Python).
2. Selecciona `Carrete.catvbs` > *Editar* y cambia los valores de `Sub Parametros()` (mismos
   nombres que arriba, en mayúsculas; `PESTANA_ESP` es el espesor de las pestañas y `SEP_DEV`
   la separación entre devanados). Lo más cómodo es generarla con el botón **CATIA / Fusion…**
   del programa Python y pegarla, o guardar directamente la macro completa. Un `Dev` por
   devanado y `NDEV` = nº de devanados:
   `Dev indice, vueltas, sentido, cara de entrada, cara de salida, diam. cable, paso, sep. al siguiente, bridas inicio, bridas fin`,
   por ejemplo `Dev 0, 11, "D", "-Y", "auto", 0, 0, -1, True, True`.
3. *Ejecutar*. Crea una pieza nueva; al terminar muestra un resumen (altura y márgenes, vueltas
   reales, caras de entrada y salida, paso, pared entre ranuras, nervios, avisos). Opcional:
   `EXPORTAR_STL = "C:\ruta\carrete.stl"`.

El archivo está guardado en ANSI (Windows-1252), que es lo que espera el editor de macros de
CATIA; si lo editas fuera, mantén esa codificación (las macros exportadas desde Python ya la
llevan).

Árbol que genera:
* `PartBody`: `Pared` (Pad), `Add.n` de cada devanado, `Pestana1…n` (Pads), `Nervio1…n` (Pads
  simétricos de un perfil vertical con los chaflanes) y `Brida1…n` (Pockets simétricos que
  atraviesan banda y pared).
* `DevanadoN` (Body): `BandaN` (Pad del prisma anular), `RanuraN` (Slot circular con dirección
  de arrastre Z) y `CunaInf/Sup` (Slots rectangulares que dan los extremos helicoidales).
* `Construccion` (set geométrico, oculto): eje Z, ejes de las esquinas, la guía de cada
  devanado (rectas + arcos de hélice unidos con Join, con los tramos rectos de entrada y salida)
  y los perfiles.

Cambios respecto al método manual: la guía no sale de intersecar una hélice cilíndrica con la
cara de la pared, sino que se construye directamente (rectas en las caras y hélices exactas en
las esquinas), con pendiente constante y paso exacto por vuelta, sin ajustar nada a ojo; y el
relleno entre vueltas no necesita *Thick Surface*: la banda es un prisma macizo al que se le quita
la ranura.

---

## 3. Script de Autodesk Fusion (`fusion/Carrete/`)

1. *Utilidades > Complementos > Scripts y complementos* > **+** > *Script desde mi equipo* >
   selecciona la carpeta `fusion/Carrete` (o la carpeta de un script exportado desde Python).
2. Edita `PARAMETROS` al principio de `Carrete.py` (mismos nombres que el `.json`; se puede
   generar con **CATIA / Fusion…**), o pon en `ARCHIVO_JSON` la ruta de un `.json` guardado con
   el programa Python.
3. *Ejecutar*. Crea un diseño nuevo (no guarda nada) con historial: extrusión de la pared;
   por devanado extrusión de la banda, barrido de corte de la ranura, 4 barridos de corte de
   las cuñas (con raíl para que el perfil no gire) y *Combinar*; extrusión y *Combinar* de cada
   pestaña; extrusión simétrica (unión) de cada nervio; extrusiones de corte simétricas de las
   ranuras de brida.

Fusion exige trayectorias de barrido tangente-continuas, por eso cada barrido usa una única
curva NURBS cúbica C1 que representa la guía (rectas exactas y hélices con error < 0,001 mm).
Los barridos largos son lentos en Fusion: un carrete con muchas vueltas puede tardar minutos
(1 a 2 minutos para dos devanados de 6 y 2,5 vueltas).

---

## 4. Geometría (común a las tres versiones)

* Eje del núcleo = Z (z = 0 abajo), X = ancho, Y = fondo. La cara exterior de la pared es una
  cadena cerrada y convexa de arcos de circunferencia unidos por rectas tangentes: un rectángulo
  o polígono redondeado (un arco por esquina; el polígono exterior es el interior desplazado
  `pared`), un círculo (4 arcos) o una elipse (24 arcos tangentes). La cara interior es ese
  contorno desplazado −`pared` (las esquinas quedan vivas si `radio_ext` ≤ `pared`). `s` es la
  longitud de arco sobre la cara exterior (antihoraria, s = 0 en el centro de la cara 1, en +X).
* **Guía** = eje del cable, a `fondo_c + radio de ranura` de la pared. Su pendiente es
  constante a lo largo de ella misma: rectas en las caras planas y arcos de hélice en las
  esquinas, tangente-continua, y cada vuelta sube exactamente un paso. La longitud de cable por
  vuelta es √(L² + p²), con L el perímetro de la guía.
* **Inicio y fin**: la guía empieza en el extremo de la cara de entrada (en el sentido de
  avance, donde termina la esquina) y acaba en el extremo de la cara de salida (donde empieza
  la esquina). Antes y después sigue recta por la tangente: es el tramo por el que entra y sale
  el cable.
* **Banda** de cada devanado: prisma anular desde la pared hasta la cara exterior de la C, menos
  la ranura (círculo de radio d/2 + holgura barrido manteniéndose vertical) y, con extremos
  helicoidales, menos dos cuñas de media vuelta abajo y dos arriba.
* **Cadena de alturas**: un devanado de N vueltas ocupa (N + 1)·p, y
  altura = pestaña inf. + margen inf. + Σ(N+1)·p + Σ separaciones + margen sup. + pestaña sup.
  Con el paso calculado, el hueco entre ranuras es el mismo en todos los devanados:
  (altura − pestañas − márgenes − separaciones − Σ(N+1)·2·r) / Σ(N+1).
* **Ranuras de brida** (como en los carretes originales): en la cara plana junto al punto por
  donde el cable entra en la ranura (o sale), a `brida_dist` del extremo de la cara, dos ranuras
  horizontales pasantes, una por encima y otra por debajo del cable. Su borde interior queda a
  0,4·d del eje del cable, de modo que la brida entra por una, abraza el cable y vuelve por la
  otra pasando por el interior del carrete, entre la pared y el núcleo; si el paso es justo se
  acercan al cable para dejar al menos 0,3 mm hasta la ranura de la vuelta contigua. Si una de
  las dos se saldría del carrete (o chocaría con una pestaña) se omite y queda una sola: la
  brida rodea entonces el extremo del carrete. Son simétricas respecto al plano medio de la
  pared y salen Fm + 1 mm por cada cara (Fm = espesor de la banda más gruesa), así que también
  cortan lo que haya delante por dentro (un nervio).
* **Pestañas**: prismas anulares de espesor `pestana_espesor` cuyo contorno exterior es el de
  la pared desplazado `pestana_vuelo`.
* **Nervios**: prismas verticales de ancho `nervio_ancho` en las caras planas interiores, de
  arriba abajo, que sobresalen (interior − núcleo)/2 − `nervio_holgura` y se meten media pared
  dentro de la pared para quedar unidos a ella; la punta lleva un chaflán de 45° arriba y abajo
  para que el núcleo entre bien. Con n nervios por cara, sus centros están en
  (k + ½)/n del tramo recto de la cara interior. Si el núcleo ya toca la pared en una dirección
  (hueco < 0,05 mm), esas caras no llevan nervios. En los redondos los nervios se reparten por
  igual a lo largo de la cara interior, cada uno con el alto que necesita para llegar al núcleo
  redondo (distinto en una elipse), y tienen que caber alrededor del núcleo.

## 5. Limitaciones y cosas a decidir
* La brida pasa por dentro, entre la pared y el núcleo: si ese hueco es menor que el espesor de
  la brida, o si un nervio cae delante de una ranura de brida, el programa avisa (las ranuras
  cortan el nervio, pero la brida no pasa).
* Si la cara de entrada o de salida es más corta que `brida_dist` + largo de la ranura, la
  ranura invade la esquina (el programa avisa).
* Si las ranuras de dos devanados caen juntas, se funden en un hueco mayor (el programa avisa).
* El script de Fusion y la macro de CATIA no avisan de todo lo que avisa el programa Python
  (por ejemplo, solapes entre ranuras); conviene revisar primero en la interfaz.
* Las formas redonda y poligonal se han comprobado en CATIA; en Fusion solo sus cálculos
  (idénticos a los de Python), todavía no una construcción dentro de Fusion.
* En un carrete elíptico la guía de CATIA usa una hélice por arco y vuelta (24 por vuelta), así
  que los devanados largos tardan más en construirse.

## 6. Pruebas (`pruebas/`)
Comprueban que las tres versiones dan lo mismo (detalles en `docs/claude/validacion.md`):

* `python pruebas/test_plantillas.py`: los parámetros por defecto de la macro y del script
  coinciden con los del programa.
* `python pruebas/test_logica.py`: los cálculos (pasos, márgenes, ranuras de brida, pestañas,
  nervios) de Fusion y de CATIA dan exactamente lo mismo que Python en cientos de casos
  aleatorios. La parte de CATIA usa `cscript` y no necesita CATIA abierto.
* `python pruebas/test_robustez.py`: cientos de carretes aleatorios dan STL estancos y limpios.
* `python pruebas/test_gui.py`: prueba rápida de la interfaz (incluido el cambio de idioma).
* `python pruebas/validar_cad.py catia|fusion parametros.json`: construye la pieza en CATIA o en
  Fusion (pieza nueva, sin guardar) y mide la diferencia con la de Python.
* `python pruebas/cad.py catia|fusion parametros.json`: solo la construye.

## Licencia
[MIT](LICENSE) © 2026 Luis Ruiz Chamorro

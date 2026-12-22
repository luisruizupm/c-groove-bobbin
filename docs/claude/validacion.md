# Validación

Las tres implementaciones deben coincidir. Tras cualquier cambio de lógica o geometría hay que
ejecutar, de menos a más costoso:

| Prueba | Qué comprueba | Referencia (2026-12-22, con formas redonda y poligonal) |
|---|---|---|
| `python pruebas/test_plantillas.py` | El bloque `Sub Parametros()` de CATIA y el `PARAMETROS` de Fusion coinciden con lo que genera `exportar` desde `Carrete()` | OK / OK. Con `--regenerar` los reescribe |
| `python pruebas/test_logica.py fusion` | `calcular` de Fusion (importado con módulos adsk falsos) frente a Python, en 600 casos aleatorios | 253 válidos (109 rectangulares, 83 redondos, 61 poligonales), 0 diferencias (dif. máx. 2e-13) |
| `python pruebas/test_logica.py catia` | `Calcular` de CATIA ejecutado con cscript frente a Python, en 200 casos. No necesita CATIA abierto | 93 iguales, 107 no válidos en ambas, 0 distintos (~2 min) |
| `python pruebas/test_robustez.py` | Que la malla Python sea variedad cerrada y limpia (`verificar_stl`, en float32) en 675 casos | 290 válidos, 0 fallos, 0 sucias (~75 s) |
| `python pruebas/test_gui.py` | La GUI recorre las cotas calculadas: campos bloqueados y con el valor de `calcular`, la cadena de cotas suma la altura, recorre las pestañas de forma (con sus ajustes avanzados) y se abre la ventana CATIA/Fusion | GUI: OK |
| `python pruebas/validar_cad.py catia <json>` | Construye en CATIA y compara volumen B-rep y STL con la malla fina de Python | `ejemplos/dos_devanados.json` (5 s): vértices CATIA → Python 0,0008 mm, volumen +0,008 %. El sentido Python → CATIA da ~0,17 mm por el facetado del STL que exporta CATIA. Formas nuevas: redondo Ø30 0,0043 mm / +0,018 %, hexágono 0,0007 / +0,009 %, elipse 40 x 26 con extremos planos 0,0015 / +0,008 %, polígono irregular de 5 vértices 0,014 / +0,005 % |
| `python pruebas/validar_cad.py fusion <json>` | Lo mismo en Fusion, por MCP | (160 s) vértices Fusion → Python 0,051 mm, Python → Fusion 0,019 mm, volumen +0,012 % (rectangular; las formas redonda y poligonal aún no se han construido en Fusion, solo se ha probado `Constructor` con adsk simulado) |

Los casos aleatorios salen de `pruebas/casos.py` (`casos(semilla, n)`). Cubren todas las
opciones, y muchos casos son no válidos a propósito: también se comprueba que las tres
implementaciones rechacen los mismos. Para un caso nuevo que falle, reprodúcelo con
`casos(semilla, n)[k]` y guárdalo con `.guardar()`.

## Comparación con el CAD (`pruebas/cad.py`)

- La malla Python de referencia se construye fina (`res_angulo = 1`, `res_circulo = 160`).
- Se comparan **los dos sentidos**: los vértices del CAD contra la malla Python, y los vértices
  de Python contra la malla del CAD. Un solo sentido no detectó una vez un corte incompleto.
  El sentido Python → CAD incluye el facetado del STL del CAD.
- Antes de medir, la malla destino se subdivide con `refine_to_length(1.0)`. La búsqueda de
  candidatos es por centros de triángulo (cKDTree, k = 48), y sin subdividir los triángulos
  largos de las caras planas se escapan: salieron 1,7 mm de error falso.

## Ejecutar en CATIA desde Python

`cad.catia_construir(c, nombre, stl)`:
1. Genera la macro con `exportar.macro_catia`.
2. Quita `Option Explicit`, antepone `Dim CATIA / Set CATIA = GetObject(, "CATIA.Application")`
   y añade la llamada `CATMain` al final.
3. La guarda en cp1252 + CRLF y la ejecuta con `cscript //nologo`.

CATIA tiene que estar abierto. La macro crea una pieza nueva (PartNumber = nombre) sin guardar.
`cad.catia_volumen(nombre)` mide el PartBody con SPAWorkbench (m³ → ×1e9). Para cerrarla,
`cad.catia_cerrar(nombre)`, que solo cierra el documento con ese nombre; nunca cerrar otros.

## Ejecutar en Fusion

- Desde Python: `cad.FusionMCP()` habla con el servidor MCP local de Fusion
  (http://127.0.0.1:27182/mcp, herramienta `fusion_mcp_execute`, `featureType: "script"`).
- Desde Claude: la herramienta MCP `mcp__Autodesk_Fusion__fusion_mcp_execute` hace lo mismo.
- El script es `exportar.script_fusion(c)` con `MOSTRAR_MENSAJE = False`, porque el cuadro
  modal bloquea la llamada. Crea un diseño nuevo "Sin título". **No guardarlo** salvo que el
  usuario lo pida.
- `cad.fusion_exportar_stl(ruta)` informa de las operaciones con error en la línea de tiempo,
  exporta el primer cuerpo y devuelve el volumen exacto (cm³ × 1000).
- Si la sesión de Windows está bloqueada, la API de Fusion no responde.

## Otras comprobaciones útiles

- `python -m carrete p.json --png v.png`: vista previa para mirar la pieza (con Read de la
  imagen). Az 35° muestra las caras −X y −Y; az 215°, las +X y +Y; la planta tiene +X a la
  derecha.
- `malla.seccion_vertical(pieza, "x"|"y", valor)` y `seccion_horizontal(pieza, z)`: polígonos
  de corte para medir perfiles.
- Fusion o CATIA lentos: con `res_angulo` no cambia nada, porque solo afecta al STL de Python.
  El coste está en el número de vueltas (barridos largos).

# Carretes con ranura helicoidal en C

Generador paramétrico de carretes impresos en 3D para bobinar transformadores e inductores:
una pared alrededor del núcleo (rectangular, redonda circular o elíptica, o poligonal regular o
irregular: siempre arcos tangentes unidos por rectas), con una ranura helicoidal
en C que sujeta el cable. Además lleva pestañas, ranuras para bridas y nervios interiores.
El manual para el usuario es README.md (inglés, el que muestra GitHub) y README.es.md (español).

Hay **tres implementaciones que deben dar la misma geometría**:

| | Dónde | Notas |
|---|---|---|
| Python (referencia) | `carrete/` | manifold3d → STL, GUI tkinter, CLI y exportación a CATIA/Fusion |
| CATIA V5 | `catia/Carrete.catvbs` | VBScript, **cp1252 + CRLF** |
| Fusion 360 | `fusion/Carrete/Carrete.py` (+ `.manifest`) | API de Fusion, CRLF, unidades internas en cm |

## Comandos

```
python -m carrete [params.json]                 # GUI (o Carrete.pyw)
python -m carrete p.json --resumen              # cotas calculadas, avisos y errores
python -m carrete p.json -o x.stl --png v.png   # STL y vista previa (3 vistas)
python -m carrete p.json --catia m.catvbs --fusion Nombre.py   # macro / script con esos parámetros
python pruebas/test_plantillas.py   # parámetros por defecto de las plantillas CATIA/Fusion == Carrete()
python pruebas/test_logica.py       # calcular() idéntico en Python, Fusion y CATIA (cscript)
python pruebas/test_robustez.py     # 290 mallas aleatorias cerradas y limpias (~75 s)
python pruebas/test_gui.py          # prueba de humo de la interfaz
python pruebas/validar_cad.py catia|fusion ejemplos/dos_devanados.json   # construye en el CAD y compara
```

Dependencias: numpy, manifold3d, Pillow y matplotlib (GUI). Para las pruebas, además scipy y
pywin32 (CATIA).

## Reglas

- Cualquier cambio de geometría o de `calcular` se hace **en las tres** implementaciones y se
  revalida (ver docs/claude/validacion.md). Python es la referencia.
- Un parámetro nuevo o renombrado se toca en varios sitios:
  - `modelo.Carrete` (y `from_dict` si hay que leer archivos antiguos)
  - `exportar.SECCIONES`
  - en CATIA, `Dim` y `Calcular`
  - en Fusion, `leer_parametros` y `calcular`
  - GUI `CAMPOS` y README

  Después hay que regenerar las plantillas con `python pruebas/test_plantillas.py --regenerar`.
- No modificar documentos del usuario: `Ejemplos_Previos/` y lo que tenga abierto en CATIA
  (Product1, Soporte1…). No guardar documentos de Fusion salvo que lo pida. No cerrar ni matar
  CATIA o Fusion. Las pruebas crean piezas o diseños nuevos sin guardar.
- `catia/Carrete.catvbs` se edita con Python, leyendo y escribiendo en cp1252 con
  `newline=""`. Edit/Write lo guardarían en UTF-8.
- Nunca abrir para escribir un archivo dentro de la misma expresión que lo lee.
- Textos para el usuario del programa Python (GUI, mensajes de `calcular`/`resumen`, CLI): en
  español dentro de `t("...", **kw)` (`carrete/idioma.py`) y su traducción en `idioma.EN`.
  README.md (inglés) y README.es.md (español) se mantienen a la par. La macro de CATIA y el
  script de Fusion siguen solo en español.

## Más detalle

- [docs/claude/arquitectura.md](docs/claude/arquitectura.md): coordenadas, módulos, flujo,
  correspondencia de nombres Python↔CATIA↔Fusion, fórmulas de la geometría.
- [docs/claude/validacion.md](docs/claude/validacion.md): qué prueba cada script, resultados de
  referencia y cómo construir en CATIA (cscript) y Fusion (MCP).
- [docs/claude/trampas.md](docs/claude/trampas.md): errores ya cometidos con CATIA, Fusion,
  manifold3d y las herramientas.
- Skill `.claude/skills/carrete/`: diseñar un carrete a partir de una descripción en lenguaje
  natural y generar el STL, la macro o el script.

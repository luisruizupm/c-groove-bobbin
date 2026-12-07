# Trampas conocidas

## CATIA V5 (VBScript)

- El archivo debe estar en **cp1252 y CRLF**. Edit/Write escriben UTF-8, así que hay que editar
  desde Python con `open(..., encoding="cp1252", newline="")`. Si se insertan líneas, normalizar
  con `b.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")`. Si los saltos quedan mezclados,
  CATIA puede leer mal la macro.
- `exportar._RE_CATIA` busca `End Sub` con la anticipación `(?=[ \t]*\r?$)`, porque en modo
  multilínea `$` no casa antes de `\r`.
- VBScript no distingue mayúsculas: una variable local que se llame como una función o una
  global, aunque cambie la capitalización, la tapa. Hay que usar nombres distintos.
- `SetAbsoluteAxisData` no se respeta en sketches deslizantes. Por eso los perfiles se hacen
  como curvas GSD 3D (`PerfilCirculo`, `PerfilPoli`: líneas + Join).
- Ranura de barrido: `AddNewSlotFromRef(perfil, guía)`. Antes de `Sketches.Add` sobre un plano
  recién creado hay que actualizar ese plano.
- Pad o Pocket simétrico (`IsSymmetric = True`): la longitud dada es **por lado**.
- Ejecutar una macro con cscript fuera de CATIA: quitar `Option Explicit` y anteponer
  `Dim CATIA / Set CATIA = GetObject(, "CATIA.Application")`.
- La macro usa `Calcular` sin tocar CATIA, y eso permite probar la lógica sin abrirlo.

## Fusion 360

- Unidades internas en **cm**. Conviene convertir siempre con `VI(mm)` / `P3`.
- `setSymmetricExtent(d, isFullLength)`: con `True`, d es la longitud **total**. Se usa
  `False` (d por lado).
- Los barridos exigen guías tangente-continuas (G1). De ahí que la guía tenga pendiente
  constante sobre sí misma.
- El cuadro de diálogo final (`MOSTRAR_MENSAJE`) bloquea la ejecución por MCP; hay que ponerlo
  a False.
- Con la sesión de Windows bloqueada, las llamadas a la API se quedan colgadas.
- El archivo es CRLF. `script_fusion` lo lee en modo texto (`\n`), y al escribir con
  `newline="\r\n"` se conserva.
- Fusion importa el script como módulo: el nombre de la carpeta y del `.py` debe ser un
  identificador (`re.sub(r"\W", "_", ...)`), y la carpeta necesita su `.manifest`.

## manifold3d / malla Python

- **Caras coplanarias** entre operandos dan mallas sucias o booleanas frágiles:
  - Los nervios se unen a la pared en la sección 2D (CrossSection), no en 3D.
  - Los chaflanes se restan con cuñas que sobresalen de la pieza, con 0,05 mm de margen
    tangencial.
  - La primera media cuña helicoidal empieza `dsig` antes de s0.
  - El prisma de la banda sobresale 0,01 mm en z.
- Vértices exactamente sobre otra superficie: con `off = 0` el borde de la ranura de brida
  caía sobre el eje de la ranura. Por eso `off = 0.01` en las tres implementaciones.
- Chaflán igual al alto del nervio: el plano del chaflán pasaba por la arista de la pared. Se
  limita con `ch ≤ 0.8·h` y `ch = 0` si < 0,01.
- El polígono de la ranura es **circunscrito** y con nseg impar, para que ningún vértice caiga
  justo en u = F con la C de 180°.
- `verificar_stl` comprueba en float32, como queda en el STL. Una malla que es variedad en
  float64 puede no serlo en float32.

## Herramientas

- **Nunca** `open(p, "w").write(f(p))` cuando f lee p: el archivo se trunca antes de leerlo.
  Primero se genera el texto y después se escribe.
- En heredocs de bash con código Python, un `"\n"` puede acabar como salto de línea real. Para
  esas líneas es mejor usar Edit/Write o escribir el script en un archivo.
- La consola de Windows usa cp1252: `print("≈")` falla al redirigir la salida. El CLI y las
  pruebas hacen `sys.stdout.reconfigure(encoding="utf-8", errors="replace")`.
- La captura de ventanas con ImageGrab falla con la GUI. Funciona `win32gui` + `PrintWindow`.
- La GUI desempaqueta `(var, widget)` de cada campo. Los campos que solo muestran algo
  (p. ej. `"_reales"`) llevan un prefijo `_` y se saltan en `_leer`.

"""Idioma de la interfaz y de los mensajes (español / inglés).

Los textos se escriben en español en el código y se traducen con t():
    t("Devanado {i}: paso {p:.2f}", i=1, p=5.0)
Si el idioma activo es el inglés, se busca la plantilla en EN; si falta, queda en español.

El idioma se elige, por orden: poner_idioma() (GUI o --idioma en la línea de órdenes), el que se
guardó la última vez en ~/.carrete.json, y el idioma del sistema (español si empieza por "es",
inglés en otro caso).
"""
from __future__ import annotations

import json
import locale
import os

IDIOMAS = {"es": "Español", "en": "English"}
_CONFIG = os.path.join(os.path.expanduser("~"), ".carrete.json")


def _idioma_inicial() -> str:
    try:
        with open(_CONFIG, encoding="utf-8") as f:
            cod = json.load(f).get("idioma")
        if cod in IDIOMAS:
            return cod
    except (OSError, ValueError, AttributeError):
        pass
    try:
        loc = (locale.getlocale()[0] or "").lower()
    except ValueError:
        loc = ""
    return "es" if loc.startswith(("es", "spanish")) else "en"


_idioma = _idioma_inicial()


def idioma() -> str:
    return _idioma


def poner_idioma(cod: str, guardar: bool = False) -> None:
    """Cambia el idioma activo ("es" o "en"). Con guardar=True lo recuerda para la próxima vez."""
    global _idioma
    if cod not in IDIOMAS:
        raise ValueError(f"Idioma no soportado: {cod} ({', '.join(IDIOMAS)})")
    _idioma = cod
    if guardar:
        try:
            with open(_CONFIG, encoding="utf-8") as f:
                cfg = json.load(f)
        except (OSError, ValueError):
            cfg = {}
        cfg["idioma"] = cod
        try:
            with open(_CONFIG, "w", encoding="utf-8") as f:
                json.dump(cfg, f)
        except OSError:
            pass


def t(es: str, **kw) -> str:
    """Traduce la plantilla en español al idioma activo y le aplica format(**kw)."""
    s = EN.get(es, es) if _idioma == "en" else es
    return s.format(**kw) if kw else s


EN = {
    # ------------------------------------------------------------------ modelo: errores y avisos
    "El radio de acuerdo debe ser > 0 y <= semieje menor":
        "The fillet radius must be > 0 and <= the smaller half-side",
    "El grosor de pared debe ser > 0.": "The wall thickness must be > 0.",
    "El radio de acuerdo exterior debe ser > 0.": "The outer fillet radius must be > 0.",
    "El radio de acuerdo es mayor que el semieje menor exterior.":
        "The fillet radius is larger than the smaller outer half-side.",
    "El ángulo de la C debe estar entre 90° y 300°.": "The C angle must be between 90° and 300°.",
    "El espesor bajo la ranura no puede ser negativo.": "The thickness under the groove cannot be negative.",
    "No hay devanados.": "There are no windings.",
    "Cota calculada '{cota}' no válida ({lista}).": "Invalid computed dimension '{cota}' ({lista}).",
    "Las pestañas necesitan espesor y vuelo > 0.": "Flanges need thickness and overhang > 0.",
    "Devanado {i}: el número de vueltas debe ser >= 1.": "Winding {i}: the number of turns must be >= 1.",
    "Devanado {i}: cara de inicio '{cara}' no válida ({lista}).": "Winding {i}: invalid start face '{cara}' ({lista}).",
    "Devanado {i}: cara de fin '{cara}' no válida ({lista}).": "Winding {i}: invalid end face '{cara}' ({lista}).",
    "No cabe: con pared mínima entre ranuras de {land:.2f} mm faltan {falta:.1f} mm de altura "
    "(o sobran vueltas / márgenes).":
        "Does not fit: with a minimum wall of {land:.2f} mm between grooves, {falta:.1f} mm of height "
        "are missing (or there are too many turns / too much margin).",
    "Devanado {i}: paso {p:.2f} demasiado pequeño para la ranura (mínimo {m:.2f}).":
        "Winding {i}: pitch {p:.2f} too small for the groove (minimum {m:.2f}).",
    "Los devanados se salen del carrete por {x:.2f} mm (margen superior negativo).":
        "The windings stick out of the bobbin by {x:.2f} mm (negative top margin).",
    "Los devanados no caben: faltan {x:.2f} mm de altura.":
        "The windings do not fit: {x:.2f} mm of height are missing.",
    "Devanado {i}: la C queda sin material (ángulo demasiado pequeño).":
        "Winding {i}: the C has no material left (angle too small).",
    "No cabe la pestaña entre los devanados {a} y {b} (separación < espesor + 0,4 mm).":
        "No room for the flange between windings {a} and {b} (gap < thickness + 0.4 mm).",
    "Devanado {i}: las ranuras de brida tocan la ranura de la vuelta contigua (aumenta el paso o "
    "usa bridas más finas).":
        "Winding {i}: the cable-tie slots touch the groove of the adjacent turn (increase the pitch "
        "or use thinner ties).",
    "inicio": "start",
    "fin": "end",
    "Devanado {i}: la cara {cara} es más corta que la ranura de brida de {nom} (la ranura invade la esquina).":
        "Winding {i}: face {cara} is shorter than the {nom} tie slot (the slot runs into the corner).",
    "Devanado {i}: solo cabe una ranura de brida de {nom} (la brida rodea el extremo del carrete).":
        "Winding {i}: only one {nom} tie slot fits (the tie wraps around the end of the bobbin).",
    "Devanado {i}: una ranura de brida de {nom} chocaría con una pestaña y se omite.":
        "Winding {i}: a {nom} tie slot would hit a flange and is left out.",
    "Las ranuras de brida de {na} del devanado {ia} y de {nb} del devanado {ib} se solapan "
    "(se funden en un hueco mayor).":
        "The {na} tie slots of winding {ia} and the {nb} tie slots of winding {ib} overlap "
        "(they merge into a larger opening).",
    "Una ranura de brida del devanado {i} invade el devanado {j}.":
        "A tie slot of winding {i} runs into winding {j}.",
    "El núcleo {w:.2f} x {d:.2f} mm no cabe en el interior (esquinas interiores de radio {r:.2f} mm).":
        "The {w:.2f} x {d:.2f} mm core does not fit inside (inner corner radius {r:.2f} mm).",
    "El número de nervios por cara no puede ser negativo.": "The number of ribs per face cannot be negative.",
    "El ancho de los nervios debe ser > 0.": "The rib width must be > 0.",
    "Los nervios no caben en las caras ±{eje}: {n} x {a:g} mm > {L:.2f} mm de cara plana.":
        "The ribs do not fit on the ±{eje} faces: {n} x {a:g} mm > {L:.2f} mm of flat face.",
    "El núcleo ya llena el interior en {eje} (hueco {h:.2f} mm): sin nervios en las caras ±{eje}.":
        "The core already fills the inside along {eje} (gap {h:.2f} mm): no ribs on the ±{eje} faces.",
    "La brida no pasa por dentro en la cara {cara}: hueco pared-núcleo {h:.2f} mm < espesor {e:g} mm.":
        "The tie cannot pass inside on face {cara}: wall-core gap {h:.2f} mm < thickness {e:g} mm.",
    "Un nervio de la cara {cara} tapa el paso de una brida del devanado {i}.":
        "A rib on face {cara} blocks the path of a tie of winding {i}.",
    # ------------------------------------------------------------------ modelo: resumen
    "Exterior pared: {a:.2f} x {b:.2f} mm, R={R:.2f}, radio interior {r:.2f}":
        "Wall outside: {a:.2f} x {b:.2f} mm, R={R:.2f}, inner radius {r:.2f}",
    "Núcleo máx. (esquinas vivas): {w:.2f} x {d:.2f} mm": "Max. core (sharp corners): {w:.2f} x {d:.2f} mm",
    "Envolvente exterior: {x:.2f} x {y:.2f} x {z:.2f} mm": "Overall envelope: {x:.2f} x {y:.2f} x {z:.2f} mm",
    "el paso": "the pitch",
    "la altura total": "the total height",
    "el margen superior": "the top margin",
    "los dos márgenes": "both margins",
    "Altura {h:.3f} mm, margen inferior {mi:.3f}, superior {ms:.3f} (se calcula {nom})":
        "Height {h:.3f} mm, bottom margin {mi:.3f}, top {ms:.3f} ({nom} is computed)",
    "{h:.2f} mm en ±{e}": "{h:.2f} mm on ±{e}",
    "Nervios: {n} por cara de {a:g} mm, alto {altos} (núcleo {w:.2f} x {d:.2f}, holgura {g:g})":
        "Ribs: {n} per face, {a:g} mm wide, height {altos} (core {w:.2f} x {d:.2f}, clearance {g:g})",
    "dextro": "right-handed",
    "levo": "left-handed",
    "Dev {i}: {n:.2f} v ({sent}; pedidas {np:g}), entra por {ci} y sale por {cf}, cable {d:.2f}, "
    "paso {p:.3f}, pared entre ranuras {land:.2f}, boca C {ab:.2f}, z {zi:.2f}-{zs:.2f}, "
    "cable ≈ {lc:.3f} m":
        "Wdg {i}: {n:.2f} turns ({sent}; requested {np:g}), enters at {ci} and exits at {cf}, "
        "wire {d:.2f}, pitch {p:.3f}, wall between grooves {land:.2f}, C opening {ab:.2f}, "
        "z {zi:.2f}-{zs:.2f}, wire ≈ {lc:.3f} m",
    "Pestañas (vuelo {v:.2f} mm): ": "Flanges (overhang {v:.2f} mm): ",
    "ERROR: ": "ERROR: ",
    "Aviso: ": "Warning: ",
    # ------------------------------------------------------------------ malla
    "Barrido no válido: {s}": "Invalid sweep: {s}",
    "Fallo en las booleanas: {s}": "Boolean operations failed: {s}",
    "Malla: {n} triángulos, volumen {v:.2f} cm³, género {g}, {t:.2f} s":
        "Mesh: {n} triangles, volume {v:.2f} cm³, genus {g}, {t:.2f} s",
    "STL estanco y variedad (verificado en float32)": "STL is watertight and manifold (checked in float32)",
    "STL con defectos: {a} triángulos degenerados, {b} aristas repetidas, {c} sin pareja":
        "STL with defects: {a} degenerate triangles, {b} duplicated edges, {c} unpaired",
    # ------------------------------------------------------------------ vista
    "caras -X (izq.) y -Y (dcha.)": "faces -X (left) and -Y (right)",
    "caras +X (izq.) y +Y (dcha.)": "faces +X (left) and +Y (right)",
    "planta desde +Z (+X dcha., +Y arriba)": "top view from +Z (+X right, +Y up)",
    # ------------------------------------------------------------------ línea de órdenes
    "Generador de carretes con ranura en C": "C-groove bobbin generator",
    "archivo de parámetros": "parameter file",
    "STL de salida (modo sin interfaz)": "output STL (no GUI)",
    "escribe una macro de CATIA (.catvbs) con estos parámetros": "write a CATIA macro (.catvbs) with these parameters",
    "escribe un script de Fusion (Nombre.py -> carpeta Nombre/ con .py y .manifest)":
        "write a Fusion script (Name.py -> folder Name/ with .py and .manifest)",
    "imagen de vista previa de la pieza (dos isométricas y planta)":
        "preview image of the part (two isometric views and top view)",
    "muestra el resumen y termina": "print the summary and exit",
    "idioma de los mensajes (es, en)": "language of the messages (es, en)",
    "Macro de CATIA: {r}": "CATIA macro: {r}",
    "Script de Fusion en la carpeta: {r}": "Fusion script in folder: {r}",
    "STL guardado: {r} ({n} triángulos)": "STL saved: {r} ({n} triangles)",
    "Vista previa: {r}": "Preview: {r}",
    # ------------------------------------------------------------------ GUI
    "paso (rellena la altura)": "pitch (fills the height)",
    "altura total": "total height",
    "margen superior": "top margin",
    "márgenes (centrado)": "margins (centred)",
    "helicoidal": "helical",
    "plano": "flat",
    "Núcleo y pared": "Core and wall",
    "Ancho interior X (mm)": "Inner width X (mm)",
    "Fondo interior Y (mm)": "Inner depth Y (mm)",
    "Grosor de pared (mm)": "Wall thickness (mm)",
    "Radio acuerdo exterior (mm)": "Outer fillet radius (mm)",
    "Altura total (mm)": "Total height (mm)",
    "Cable y perfil C": "Wire and C profile",
    "Diámetro del cable (mm)": "Wire diameter (mm)",
    "Holgura radial (mm)": "Radial clearance (mm)",
    "Espesor bajo la ranura (mm)": "Thickness under the groove (mm)",
    "Ángulo que abraza la C (°)": "Angle wrapped by the C (°)",
    "Pared mínima entre ranuras (mm)": "Minimum wall between grooves (mm)",
    "Disposición": "Layout",
    "Cota que se calcula": "Computed dimension",
    "Extremos de la banda": "Groove ends",
    "Margen inferior (mm)": "Bottom margin (mm)",
    "Margen superior (mm)": "Top margin (mm)",
    "Separación entre devanados (mm)": "Gap between windings (mm)",
    "Bridas (ranuras junto a la entrada y salida del cable)": "Cable ties (slots next to the wire entry and exit)",
    "Ancho de brida (mm)": "Tie width (mm)",
    "Espesor de brida (mm)": "Tie thickness (mm)",
    "Holgura por lado (mm)": "Clearance per side (mm)",
    "Distancia al extremo de la cara (mm)": "Distance to the end of the face (mm)",
    "Pestañas horizontales": "Horizontal flanges",
    "Pestaña inferior": "Bottom flange",
    "Pestaña superior": "Top flange",
    "Pestañas entre devanados": "Flanges between windings",
    "Vuelo desde la pared (mm)": "Overhang from the wall (mm)",
    "Espesor (mm)": "Thickness (mm)",
    "Nervios interiores (tocan el núcleo y fijan el carrete)": "Inner ribs (touch the core and hold the bobbin)",
    "Nervios por cara (0 = sin nervios)": "Ribs per face (0 = no ribs)",
    "Ancho del nervio (mm)": "Rib width (mm)",
    "Núcleo en X (mm, 0 = el mayor que cabe)": "Core in X (mm, 0 = largest that fits)",
    "Núcleo en Y (mm, 0 = el mayor que cabe)": "Core in Y (mm, 0 = largest that fits)",
    "Holgura nervio-núcleo (mm, < 0 = apriete)": "Rib-core clearance (mm, < 0 = interference)",
    "Chaflán de entrada (mm)": "Lead-in chamfer (mm)",
    "Malla": "Mesh",
    "Grados por segmento en esquinas": "Degrees per segment at corners",
    "Segmentos de la ranura": "Groove segments",
    "Vueltas": "Turns",
    "Sentido": "Hand",
    "Entra": "In",
    "Sale": "Out",
    "Ø cable": "Ø wire",
    "Paso": "Pitch",
    "Sep. sig.": "Gap next",
    "Br. ini": "Tie in",
    "Br. fin": "Tie out",
    "Reales": "Actual",
    "Devanados (de abajo arriba)": "Windings (bottom to top)",
    "+ Añadir": "+ Add",
    "− Quitar último": "− Remove last",
    "Sentido: D = dextrógiro (antihorario visto desde arriba al subir), I = levógiro.\n"
    "Entra: cara por la que entra el cable (empieza en el extremo de esa cara). "
    "Sale: cara por cuyo extremo sale; auto = la que deja las vueltas más próximas a las pedidas. "
    "Reales: vueltas sobre el carrete y cara de salida. "
    "Vacío en Ø/Paso/Sep = valor global o automático. En azul, valores calculados.":
        "Hand: D = right-handed (counter-clockwise seen from above while rising), I = left-handed.\n"
        "In: face where the wire enters (it starts at the end of that face). "
        "Out: face at whose end it leaves; auto = the one giving the turns closest to the requested ones. "
        "Actual: turns on the bobbin and exit face. "
        "Empty Ø/Pitch/Gap = global or automatic value. Computed values in blue.",
    "Actualizar vista": "Update view",
    "Exportar STL…": "Export STL…",
    "Guardar parámetros…": "Save parameters…",
    "Cargar parámetros…": "Load parameters…",
    "Actualizar al editar": "Update while editing",
    "Idioma": "Language",
    "Vista 3D": "3D view",
    "Arrastra para girar": "Drag to rotate",
    "Secciones": "Sections",
    "Valores no válidos: ": "Invalid values: ",
    "Núcleo máximo con esquinas vivas: {w:.2f} x {d:.2f} mm": "Largest core with sharp corners: {w:.2f} x {d:.2f} mm",
    "Hay errores": "There are errors",
    "ERROR al construir: {e}": "ERROR while building: {e}",
    "Fallo al construir": "Build failed",
    "Malla: {n} triángulos, volumen {v:.2f} cm³ (≈ {g:.1f} g en PLA macizo)":
        "Mesh: {n} triangles, volume {v:.2f} cm³ (≈ {g:.1f} g of solid PLA)",
    "Corte x = 0 (plano YZ)": "Section x = 0 (YZ plane)",
    "Corte y = 0 (plano XZ)": "Section y = 0 (XZ plane)",
    "Planta z = {z:.1f}  (verde inicio, rojo fin)": "Top view z = {z:.1f}  (green start, red end)",
    "Guardado {f} ({n} triángulos) + .json": "Saved {f} ({n} triangles) + .json",
    "Guardado: {r}": "Saved: {r}",
    "Parámetros para CATIA y Fusion": "Parameters for CATIA and Fusion",
    "Ojo: con estos parámetros hay errores, CATIA y Fusion no construirán la pieza:\n":
        "Warning: these parameters have errors, CATIA and Fusion will not build the part:\n",
    "Sustituye la Sub Parametros() de catia/Carrete.catvbs por este bloque, o guarda una macro completa "
    "con estos parámetros y ejecútala (Herramientas > Macro > Macros…).":
        "Replace the Sub Parametros() of catia/Carrete.catvbs with this block, or save a complete macro "
        "with these parameters and run it (Tools > Macro > Macros…).",
    "Guardar macro completa…": "Save complete macro…",
    "Sustituye PARAMETROS en fusion/Carrete/Carrete.py por este bloque, o guarda un script completo "
    "(se crea una carpeta con el .py y el .manifest; en Fusion: Utilidades > Scripts y complementos > + "
    "> Script desde mi equipo).":
        "Replace PARAMETROS in fusion/Carrete/Carrete.py with this block, or save a complete script "
        "(a folder with the .py and the .manifest is created; in Fusion: Utilities > Scripts and Add-Ins > + "
        "> Script from my computer).",
    "Guardar script completo…": "Save complete script…",
    "Copiar al portapapeles": "Copy to clipboard",
    "Copiado": "Copied",
    "Macro CATIA": "CATIA macro",
    "Macro guardada: {f}": "Macro saved: {f}",
    "Script de Fusion": "Fusion script",
    "Script guardado en la carpeta {r}": "Script saved in folder {r}",
    "Parámetros": "Parameters",
    # formas: redondo (circular o elíptico) y poligonal (regular o irregular)
    "Rectangular": "Rectangular",
    "Redondo": "Round",
    "Poligonal": "Polygonal",
    "Diámetro interior (mm)": "Inner diameter (mm)",
    "Diámetro interior en X (mm)": "Inner diameter in X (mm)",
    "Diámetro interior en Y (mm)": "Inner diameter in Y (mm)",
    "Elíptico (avanzado)": "Elliptical (advanced)",
    "Número de lados": "Number of sides",
    "Interior entre caras (mm)": "Inner across flats (mm)",
    "Polígono irregular (avanzado)": "Irregular polygon (advanced)",
    "Vértices interiores x y; … (mm)": "Inner vertices x y; … (mm)",
    "Esquinas vivas de la cara interior, polígono convexo; la cara 1 va del vértice 1 al 2.":
        "Sharp corners of the inner face, convex polygon; face 1 runs from vertex 1 to vertex 2.",
    "Nervios en total (0 = sin nervios)": "Total ribs (0 = no ribs)",
    "Diámetro del núcleo (mm, 0 = el mayor que cabe)": "Core diameter (mm, 0 = largest that fits)",
    "Núcleo entre caras (mm, 0 = el mayor que cabe)": "Core across flats (mm, 0 = largest that fits)",
    "Forma '{f}' no válida ({lista}).": "Invalid shape '{f}' ({lista}).",
    "El diámetro interior debe ser > 0.": "The inner diameter must be > 0.",
    "La elipse es demasiado alargada.": "The ellipse is too elongated.",
    "Las dimensiones interiores deben ser > 0.": "The inner dimensions must be > 0.",
    "Vértices del polígono no válidos (formato 'x1 y1; x2 y2; ...').":
        "Invalid polygon vertices (format 'x1 y1; x2 y2; ...').",
    "El polígono necesita al menos 3 vértices.": "The polygon needs at least 3 vertices.",
    "El polígono regular necesita al menos 3 lados y una medida entre caras > 0.":
        "The regular polygon needs at least 3 sides and an across-flats size > 0.",
    "El polígono tiene vértices repetidos.": "The polygon has repeated vertices.",
    "El polígono debe ser convexo.": "The polygon must be convex.",
    "El radio de acuerdo no cabe en las caras del polígono.": "The fillet radius does not fit on the polygon faces.",
    "El núcleo de {w:.2f} mm no cabe en el interior (máximo {m:.2f} mm).":
        "The {w:.2f} mm core does not fit inside (maximum {m:.2f} mm).",
    "El núcleo ya llena el interior (hueco {h:.2f} mm): sin nervios.":
        "The core already fills the inside (gap {h:.2f} mm): no ribs.",
    "Los nervios no caben en la cara {cara}: {n} x {a:g} mm > {L:.2f} mm de cara plana.":
        "The ribs do not fit on face {cara}: {n} x {a:g} mm > {L:.2f} mm of flat face.",
    "Los nervios no caben: {n} x {a:g} mm > {L:.2f} mm de contorno alrededor del núcleo.":
        "The ribs do not fit: {n} x {a:g} mm > {L:.2f} mm of perimeter around the core.",
    "Exterior pared: {a:.2f} x {b:.2f} mm (redondo)": "Wall outside: {a:.2f} x {b:.2f} mm (round)",
    "Exterior pared: {n} lados, envolvente {a:.2f} x {b:.2f} mm, R={R:.2f}, radio interior {r:.2f}":
        "Wall outside: {n} sides, envelope {a:.2f} x {b:.2f} mm, R={R:.2f}, inner radius {r:.2f}",
    "Núcleo máx. (esquinas vivas): {w:.2f} mm entre caras": "Max. core (sharp corners): {w:.2f} mm across flats",
    "Núcleo máx.: diámetro {w:.2f} mm": "Max. core: diameter {w:.2f} mm",
    "Núcleo máximo con esquinas vivas: {w:.2f} mm entre caras": "Largest core with sharp corners: {w:.2f} mm across flats",
    "Núcleo máximo: diámetro {w:.2f} mm": "Largest core: diameter {w:.2f} mm",
    "Nervios: {n} por cara de {a:g} mm, alto {altos} mm (núcleo {w:.2f} mm entre caras, holgura {g:g})":
        "Ribs: {n} per face, {a:g} mm wide, height {altos} mm (core {w:.2f} mm across flats, clearance {g:g})",
    "Nervios: {n} de {a:g} mm, alto {altos} mm (núcleo de diámetro {w:.2f}, holgura {g:g})":
        "Ribs: {n}, {a:g} mm wide, height {altos} mm (core diameter {w:.2f}, clearance {g:g})",
}

"""Exporta los parámetros de un Carrete a la macro de CATIA y al script de Fusion.

- bloque_catia(c): la Sub Parametros() de catia/Carrete.catvbs (para pegarla en la macro).
- bloque_fusion(c): el diccionario PARAMETROS de fusion/Carrete/Carrete.py.
- macro_catia(c) / script_fusion(c): el archivo completo con esos parámetros ya puestos.
- guardar_macro_catia(c, ruta) / guardar_script_fusion(c, ruta_py): los escriben en disco (la
  macro en cp1252, como espera CATIA; el script de Fusion en su propia carpeta con manifest).

Las plantillas son los propios catia/Carrete.catvbs y fusion/Carrete/Carrete.py: sus bloques de
parámetros por defecto se generan también con estas funciones (Carrete() por defecto), así que
los nombres y el orden de los parámetros no pueden desincronizarse sin que falle la prueba.
"""
from __future__ import annotations

import os
import re

from .modelo import Carrete

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLANTILLA_CATIA = os.path.join(RAIZ, "catia", "Carrete.catvbs")
PLANTILLA_FUSION = os.path.join(RAIZ, "fusion", "Carrete", "Carrete.py")
MANIFEST_FUSION = os.path.join(RAIZ, "fusion", "Carrete", "Carrete.manifest")

# (título de sección, [(clave Python, nombre CATIA, comentario)])
SECCIONES = [
    ("Núcleo / pared (mm)", [
        ("forma", "FORMA", '"rectangular", "redondo" o "poligonal"'),
        ("ancho_int", "ANCHO_INT", "rectangular: dimensión interior libre en X"),
        ("fondo_int", "FONDO_INT", "rectangular: dimensión interior libre en Y"),
        ("diam_int", "DIAM_INT", "redondo: diámetro interior (en X)"),
        ("diam_int_y", "DIAM_INT_Y", "redondo: diámetro interior en Y (0 = circular, otro = elíptico)"),
        ("lados", "LADOS", "poligonal regular: número de lados (la cara 1 mira a +X)"),
        ("entrecaras_int", "ENTRECARAS_INT", "poligonal regular: distancia interior entre caras opuestas"),
        ("vertices", "VERTICES",
         'poligonal irregular: "x1 y1; x2 y2; ..." vértices interiores (convexo), "" = regular'),
        ("pared", "PARED", "grosor de pared"),
        ("radio_ext", "RADIO_EXT", "radio de acuerdo de la cara exterior (rectangular y poligonal)"),
        ("altura", "ALTURA", "altura total"),
    ]),
    ("Cable / perfil C", [
        ("diam_cable", "DIAM_CABLE", ""),
        ("holgura", "HOLGURA", "holgura radial cable-ranura"),
        ("fondo_c", "FONDO_C", "material entre el fondo de la ranura y la pared"),
        ("angulo_c", "ANGULO_C", "ángulo que abraza la C (180 = semicírculo, >180 = clip)"),
        ("land_min", "LAND_MIN", "pared mínima entre ranuras contiguas"),
    ]),
    ("Disposición", [
        ("cota_calculada", "COTA_CALCULADA",
         '"paso" (rellena la altura), "altura", "margen_sup" o "margenes" (centrado)'),
        ("extremos", "EXTREMOS", '"helicoidal" o "plano"'),
        ("margen_inf", "MARGEN_INF", "desde el extremo (o desde la pestaña, si la hay)"),
        ("margen_sup", "MARGEN_SUP", ""),
        ("sep_devanados", "SEP_DEV", "separación entre devanados"),
    ]),
    ("Bridas: ranuras horizontales por encima y por debajo del cable, junto a su entrada/salida", [
        ("brida_ancho", "BRIDA_ANCHO", "ancho de la brida (largo horizontal de la ranura)"),
        ("brida_espesor", "BRIDA_ESPESOR", "espesor de la brida (alto de la ranura)"),
        ("brida_holgura", "BRIDA_HOLGURA", "holgura por lado"),
        ("brida_dist", "BRIDA_DIST", "distancia desde el extremo de la cara (entrada del cable) a la ranura"),
    ]),
    ("Pestañas horizontales (desplazamiento del contorno exterior de la pared)", [
        ("pestana_inf", "PESTANA_INF", ""),
        ("pestana_sup", "PESTANA_SUP", ""),
        ("pestana_entre", "PESTANA_ENTRE", "una pestaña centrada en cada hueco entre devanados"),
        ("pestana_vuelo", "PESTANA_VUELO", "cuánto sobresale de la cara exterior de la pared"),
        ("pestana_espesor", "PESTANA_ESP", "espesor"),
    ]),
    ("Nervios interiores: tocan el núcleo y fijan el carrete", [
        ("nervios", "NERVIOS", "nervios por cara (0 = ninguno); en los redondos, en total"),
        ("nervio_ancho", "NERVIO_ANCHO", ""),
        ("nucleo_ancho", "NUCLEO_ANCHO", "núcleo en X, su diámetro o entre caras (0 = el mayor que cabe)"),
        ("nucleo_fondo", "NUCLEO_FONDO", "núcleo en Y, solo rectangular (0 = el mayor que cabe)"),
        ("nervio_holgura", "NERVIO_HOLGURA", "holgura nervio-núcleo (negativa = apriete)"),
        ("nervio_chaflan", "NERVIO_CHAFLAN", "chaflán de entrada a 45° arriba y abajo"),
    ]),
]


def _num(v) -> str:
    if isinstance(v, bool):
        return "True" if v else "False"
    if isinstance(v, int):
        return str(v)
    s = f"{float(v):.10g}"
    if "e" not in s and "." not in s:
        s += ".0"
    return s


def _vueltas(v) -> str:
    return f"{float(v):.10g}"


def _lit(v) -> str:
    return f'"{v}"' if isinstance(v, str) else _num(v)


def _linea(txt, com, col=28, pref="'"):
    if not com:
        return txt
    return (txt.ljust(col - 1) if len(txt) < col - 1 else txt) + " " + pref + " " + com


def _paso_dev(c: Carrete, dv):
    return None if c.cota_calculada == "paso" else dv.paso


# ------------------------------------------------------------------------------ CATIA
def bloque_catia(c: Carrete, nombre_pieza: str = "Carrete", exportar_stl: str = "") -> str:
    """Sub Parametros() completa para catia/Carrete.catvbs."""
    L = ["Sub Parametros()"]
    for tit, campos in SECCIONES:
        L.append("    ' --- " + tit)
        for k, nom, com in campos:
            L.append(_linea(f"    {nom} = {_lit(getattr(c, k))}", com))
    L.append("    ' --- Salida")
    L.append(_linea(f'    NOMBRE_PIEZA = "{nombre_pieza}"', ""))
    L.append(_linea(f'    EXPORTAR_STL = "{exportar_stl}"',
                    'ruta completa para exportar STL al terminar, "" = no exportar'))
    L += ["",
          "    ' --- Devanados (de abajo arriba)",
          "    '      Dev indice, vueltas, sentido (\"D\" dextro / \"I\" levo),",
          "    '          cara de entrada (\"+X\", \"+Y\", \"-X\", \"-Y\"; en los poligonales \"1\", \"2\"...),",
          "    '          cara de salida (\"auto\" = la que deja las vueltas más próximas a las pedidas),",
          "    '          diam. cable (0 = global), paso (0 = automático; no se usa si COTA_CALCULADA = \"paso\"),",
          "    '          sep. al siguiente (-1 = global), bridas inicio, bridas fin",
          "    '      Para más devanados sube NDEV y añade una línea Dev por devanado, p. ej.:",
          "    '      Dev 1, 3, \"I\", \"+Y\", \"auto\", 0, 0, -1, True, True",
          f"    NDEV = {len(c.devanados)}",
          "    ReDim DV_N(NDEV - 1), DV_SENT(NDEV - 1), DV_CI(NDEV - 1), DV_CF(NDEV - 1), DV_D(NDEV - 1)",
          "    ReDim DV_PASO(NDEV - 1), DV_SEP(NDEV - 1), DV_BRI(NDEV - 1), DV_BRF(NDEV - 1)"]
    for i, dv in enumerate(c.devanados):
        p = _paso_dev(c, dv)
        L.append(f'    Dev {i}, {_vueltas(dv.vueltas)}, "{dv.sentido}", "{dv.cara_inicio}", "{dv.cara_fin}", '
                 f'{_num(dv.diam_cable) if dv.diam_cable else 0}, {_num(p) if p else 0}, '
                 f'{_num(dv.sep_siguiente) if dv.sep_siguiente is not None else -1}, '
                 f'{_num(bool(dv.bridas_inicio))}, {_num(bool(dv.bridas_fin))}')
    L.append("End Sub")
    return "\n".join(L)


_RE_CATIA = re.compile(r"^Sub Parametros\(\)\r?\n.*?^End Sub(?=[ \t]*\r?$)", re.S | re.M)


def leer_plantilla_catia(ruta: str = PLANTILLA_CATIA) -> str:
    """Texto de la macro de CATIA. Se guarda en cp1252, pero si un editor la guardó en UTF-8
    también se lee (las macros que se escriben a partir de ella vuelven a ir en cp1252)."""
    with open(ruta, "rb") as f:
        b = f.read()
    try:
        s = b.decode("utf-8")
    except UnicodeDecodeError:
        s = b.decode("cp1252")
    return s.lstrip("﻿")


def macro_catia(c: Carrete, nombre_pieza: str = "Carrete", exportar_stl: str = "",
                plantilla: str = PLANTILLA_CATIA) -> str:
    src = leer_plantilla_catia(plantilla)
    nl = "\r\n" if "\r\n" in src else "\n"
    nuevo = bloque_catia(c, nombre_pieza, exportar_stl).replace("\n", nl)
    out, n = _RE_CATIA.subn(lambda m: nuevo, src, count=1)
    if n != 1:
        raise ValueError("No se encuentra 'Sub Parametros()' en la plantilla de CATIA.")
    return out


def guardar_macro_catia(c: Carrete, ruta: str, nombre_pieza: str = "Carrete", exportar_stl: str = ""):
    txt = macro_catia(c, nombre_pieza, exportar_stl)
    with open(ruta, "w", encoding="cp1252", errors="replace", newline="") as f:
        f.write(txt)


# ------------------------------------------------------------------------------ Fusion
def bloque_fusion(c: Carrete) -> str:
    """Diccionario PARAMETROS para fusion/Carrete/Carrete.py."""
    L = ["PARAMETROS = dict("]
    for tit, campos in SECCIONES:
        L.append("    # " + tit[0].lower() + tit[1:])
        for k, _, com in campos:
            L.append(_linea(f"    {k}={_lit(getattr(c, k))},", com, pref="#"))
    L += ["    # devanados, de abajo arriba.",
          '    #   cara_inicio: cara por la que entra el cable ("+X", "+Y", "-X", "-Y"; poligonales "1", "2"...)',
          '    #   cara_fin: cara por la que sale, o "auto" (la que deja las vueltas más próximas a las pedidas)',
          '    #   opcionales: diam_cable, paso (no se usa si cota_calculada = "paso"), sep_siguiente,',
          "    #   bridas_inicio, bridas_fin",
          "    devanados=["]
    for dv in c.devanados:
        it = [f"vueltas={_vueltas(dv.vueltas)}", f'sentido="{dv.sentido}"', f'cara_inicio="{dv.cara_inicio}"',
              f'cara_fin="{dv.cara_fin}"']
        if dv.diam_cable:
            it.append(f"diam_cable={_num(dv.diam_cable)}")
        p = _paso_dev(c, dv)
        if p:
            it.append(f"paso={_num(p)}")
        if dv.sep_siguiente is not None:
            it.append(f"sep_siguiente={_num(dv.sep_siguiente)}")
        if not dv.bridas_inicio:
            it.append("bridas_inicio=False")
        if not dv.bridas_fin:
            it.append("bridas_fin=False")
        L.append("        dict(" + ", ".join(it) + "),")
    L += ["    ],", ")"]
    return "\n".join(L)


_RE_FUSION = re.compile(r"^PARAMETROS = dict\(\n.*?^\)\n", re.S | re.M)


def script_fusion(c: Carrete, plantilla: str = PLANTILLA_FUSION) -> str:
    with open(plantilla, "r", encoding="utf-8") as f:
        src = f.read()
    out, n = _RE_FUSION.subn(lambda m: bloque_fusion(c) + "\n", src, count=1)
    if n != 1:
        raise ValueError("No se encuentra 'PARAMETROS = dict(' en la plantilla de Fusion.")
    return out


def guardar_script_fusion(c: Carrete, ruta_py: str) -> str:
    """Fusion exige que el script esté en una carpeta con su mismo nombre y un .manifest:
    ruta_py = .../Nombre.py  ->  crea .../Nombre/Nombre.py y .../Nombre/Nombre.manifest.
    Devuelve la carpeta creada."""
    base, nombre = os.path.split(os.path.splitext(ruta_py)[0])
    nombre = re.sub(r"\W", "_", nombre)          # Fusion lo importa como módulo de Python
    if os.path.basename(base) != nombre:
        base = os.path.join(base, nombre)
    os.makedirs(base, exist_ok=True)
    with open(os.path.join(base, nombre + ".py"), "w", encoding="utf-8") as f:
        f.write(script_fusion(c))
    with open(MANIFEST_FUSION, "r", encoding="utf-8") as f:
        man = f.read()
    with open(os.path.join(base, nombre + ".manifest"), "w", encoding="utf-8") as f:
        f.write(man)
    return base

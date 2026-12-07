"""Uso / Usage:
    python -m carrete                                -> interfaz gráfica / GUI
    python -m carrete parametros.json                -> interfaz gráfica con esos parámetros / GUI with those parameters
    python -m carrete parametros.json -o x.stl       -> genera el STL sin interfaz / STL without GUI
    python -m carrete parametros.json --catia m.catvbs  -> macro de CATIA / CATIA macro
    python -m carrete parametros.json --fusion Nombre.py -> script de Fusion (carpeta Nombre/) / Fusion script
    python -m carrete parametros.json --resumen      -> solo el resumen / summary only
    python -m carrete parametros.json --png v.png    -> vista previa / preview image
    --idioma es|en (--lang)                          -> idioma de los mensajes / language of the messages
    (en inglés / English aliases: --output = -o, --summary = --resumen)
(-o, --catia, --fusion, --png y --resumen se pueden combinar / can be combined.)
"""
import argparse
import os
import sys

from .idioma import IDIOMAS, poner_idioma, t
from .modelo import Carrete, calcular, resumen


def main():
    if hasattr(sys.stdout, "reconfigure"):     # al redirigir la salida en Windows sería cp1252 y fallaría con "≈"
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    # el idioma se fija antes de construir la ayuda de argparse
    for i, arg in enumerate(sys.argv[1:], 1):
        cod = arg.split("=", 1)[1] if arg.startswith(("--idioma=", "--lang=")) else (
            sys.argv[i + 1] if arg in ("--idioma", "--lang") and i + 1 < len(sys.argv) else None)
        if cod in IDIOMAS:
            poner_idioma(cod)
    ap = argparse.ArgumentParser(prog="carrete", description=t("Generador de carretes con ranura en C"))
    ap.add_argument("json", nargs="?", help=t("archivo de parámetros"))
    ap.add_argument("-o", "--salida", "--output", dest="salida", help=t("STL de salida (modo sin interfaz)"))
    ap.add_argument("--catia", help=t("escribe una macro de CATIA (.catvbs) con estos parámetros"))
    ap.add_argument("--fusion", help=t("escribe un script de Fusion (Nombre.py -> carpeta Nombre/ con .py y .manifest)"))
    ap.add_argument("--png", help=t("imagen de vista previa de la pieza (dos isométricas y planta)"))
    ap.add_argument("--resumen", "--summary", dest="resumen", action="store_true", help=t("muestra el resumen y termina"))
    ap.add_argument("--idioma", "--lang", dest="idioma", choices=list(IDIOMAS), help=t("idioma de los mensajes (es, en)"))
    a = ap.parse_args()
    if a.salida or a.catia or a.fusion or a.png or a.resumen:
        c = Carrete.cargar(a.json) if a.json else Carrete()
        dp = calcular(c)
        print(resumen(c, dp))
        if not dp.ok:
            sys.exit(1)
        if a.catia:
            from .exportar import guardar_macro_catia
            guardar_macro_catia(c, a.catia, os.path.splitext(os.path.basename(a.catia))[0])
            print(t("Macro de CATIA: {r}", r=a.catia))
        if a.fusion:
            from .exportar import guardar_script_fusion
            print(t("Script de Fusion en la carpeta: {r}", r=guardar_script_fusion(c, a.fusion)))
        if a.salida or a.png:
            from .malla import construir, guardar_stl, verificar_stl, malla_numpy
            pieza = construir(c, dp)
            if a.salida:
                n = guardar_stl(pieza, a.salida)
                print(t("STL guardado: {r} ({n} triángulos)", r=a.salida, n=n))
                print(verificar_stl(*malla_numpy(pieza))[1])
            if a.png:
                from .vista import vista_previa
                vista_previa(pieza, a.png)
                print(t("Vista previa: {r}", r=a.png))
    else:
        from .gui import main as gui
        gui(a.json)


if __name__ == "__main__":
    main()

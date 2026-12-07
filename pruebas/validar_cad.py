"""Construye un carrete en CATIA o Fusion con la macro/script exportados y lo compara con la malla
de Python (volumen y distancias entre superficies).

    python pruebas/validar_cad.py catia  ejemplos/dos_devanados.json
    python pruebas/validar_cad.py fusion ejemplos/dos_devanados.json

Requiere CATIA abierto (crea una pieza nueva "ValCad", sin guardar, y la deja abierta para mirarla;
--cerrar la cierra al terminar) o Fusion abierto con el servidor MCP en 127.0.0.1:27182 (crea un
diseño nuevo sin guardar). No toca ni guarda ningún otro documento.
Referencias obtenidas: CATIA < 0,003 mm y < 0,01 % de volumen; Fusion < 0,06 mm y < 0,02 %.
"""
import argparse
import os
import sys
import tempfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from carrete.modelo import Carrete, calcular, resumen     # noqa: E402
from pruebas import cad                                    # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cad", choices=["catia", "fusion"])
    ap.add_argument("json")
    ap.add_argument("--nombre", default="ValCad", help="nombre de la pieza de CATIA")
    ap.add_argument("--cerrar", action="store_true", help="cierra la pieza de CATIA al terminar")
    a = ap.parse_args()
    c = Carrete.cargar(a.json)
    dp = calcular(c)
    if not dp.ok:
        print(resumen(c, dp))
        sys.exit(1)
    d = tempfile.mkdtemp(prefix="carrete_val_")
    stl = os.path.join(d, a.cad + ".stl")
    if a.cad == "catia":
        if not cad.catia_construir(c, a.nombre, stl=stl, carpeta=d):
            sys.exit(1)
        vol = cad.catia_volumen(a.nombre)
    else:
        mcp = cad.FusionMCP()
        cad.fusion_construir(c, mcp)
        vol = cad.fusion_exportar_stl(stl, mcp)
    r = cad.comparar(c, stl, etiqueta=a.cad.upper() if a.cad == "catia" else "Fusion")
    print(f"volumen {a.cad}: {vol:.1f} mm3; Python (malla fina): {r['vol_python']:.1f} mm3; "
          f"dif {100 * (vol - r['vol_python']) / r['vol_python']:+.4f} %")
    if a.cad == "catia" and a.cerrar:
        cad.catia_cerrar(a.nombre)


if __name__ == "__main__":
    main()

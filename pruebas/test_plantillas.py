"""Comprueba que los bloques de parámetros de catia/Carrete.catvbs y fusion/Carrete/Carrete.py
son exactamente los que genera carrete.exportar con Carrete() por defecto (mismos nombres,
orden y valores). Si falla tras cambiar un parámetro en modelo.py, regenera las plantillas:
    python pruebas/test_plantillas.py --regenerar
"""
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from carrete import exportar as ex            # noqa: E402
from carrete.modelo import Carrete            # noqa: E402


def main():
    c = Carrete()
    cat = ex.leer_plantilla_catia()
    fus = open(ex.PLANTILLA_FUSION, encoding="utf-8").read()
    ok_c = ex.macro_catia(c) == cat
    ok_f = ex.script_fusion(c) == fus
    print("plantilla CATIA", "OK" if ok_c else "DISTINTA")
    print("plantilla Fusion", "OK" if ok_f else "DISTINTA")
    if "--regenerar" in sys.argv:
        if not ok_c:
            txt = ex.macro_catia(c)                      # leer antes de abrir para escribir
            with open(ex.PLANTILLA_CATIA, "w", encoding="cp1252", newline="") as f:
                f.write(txt)
        if not ok_f:
            txt = ex.script_fusion(c)
            with open(ex.PLANTILLA_FUSION, "w", encoding="utf-8", newline="\r\n") as f:
                f.write(txt)
        print("regeneradas")
    elif not (ok_c and ok_f):
        sys.exit(1)


if __name__ == "__main__":
    main()

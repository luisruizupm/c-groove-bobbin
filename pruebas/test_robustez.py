"""Construye la malla de muchos carretes aleatorios válidos y comprueba que todas son variedades
cerradas y limpias (verificar_stl, en float32 como el STL).

    python pruebas/test_robustez.py [n_por_semilla]      (por defecto 135 x 5 semillas, ~ minutos)
"""
import os
import sys
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from carrete.malla import construir, malla_numpy, verificar_stl     # noqa: E402
from carrete.modelo import calcular                                  # noqa: E402
from pruebas.casos import casos                                      # noqa: E402


def main(n=135, semillas=(11, 12, 13, 14, 15)):
    t = time.time()
    val = fal = sucio = inval = 0
    for seed in semillas:
        for k, c in casos(seed, n).items():
            dp = calcular(c)
            if not dp.ok:
                inval += 1
                continue
            val += 1
            try:
                ok, msg = verificar_stl(*malla_numpy(construir(c, dp, log=lambda *a: None)))
                if not ok:
                    sucio += 1
                    print("SUCIA", seed, k, msg, flush=True)
            except Exception as e:                     # noqa: BLE001
                fal += 1
                print("FALLO", seed, k, repr(e)[:200], flush=True)
    print(f"válidos {val}, fallos {fal}, mallas sucias {sucio}, no válidos {inval}, {time.time() - t:.0f} s")
    return fal == 0 and sucio == 0


if __name__ == "__main__":
    sys.exit(0 if main(int(sys.argv[1]) if len(sys.argv) > 1 else 135) else 1)

"""Paridad de la lógica (calcular) entre Python, Fusion y CATIA en casos aleatorios.

    python pruebas/test_logica.py            # Python vs Fusion y Python vs CATIA
    python pruebas/test_logica.py fusion     # solo Fusion (no necesita Fusion abierto)
    python pruebas/test_logica.py catia      # solo CATIA (cscript; no necesita CATIA abierto)

Fusion: importa fusion/Carrete/Carrete.py con módulos adsk falsos y compara su calcular().
CATIA: añade a la macro exportada una Sub que ejecuta Parametros + Calcular e imprime los
resultados con WScript.Echo; la corre con cscript (Calcular no toca CATIA).
Compara pasos, s0/sN, z, envolventes, F, uc, rg, altura y márgenes, ventanas (ranuras de brida),
pestañas y nervios, y que los casos no válidos lo sean en ambas.
"""
import collections
import importlib.util
import os
import subprocess
import sys
import tempfile
import types

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from carrete import exportar as ex                 # noqa: E402
from carrete.modelo import Carrete, calcular       # noqa: E402
from pruebas.casos import casos                    # noqa: E402


def _r6(t):
    return tuple(round(x, 6) if isinstance(x, float) else x for x in t)


def cargar_fusion():
    for n in ("adsk", "adsk.core", "adsk.fusion"):
        sys.modules.setdefault(n, types.ModuleType(n))
    sys.modules["adsk"].core = sys.modules["adsk.core"]
    sys.modules["adsk"].fusion = sys.modules["adsk.fusion"]
    spec = importlib.util.spec_from_file_location("carrete_fusion", ex.PLANTILLA_FUSION)
    F = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(F)
    return F


def prueba_fusion(semillas=(1, 2, 3, 4), n=150):
    F = cargar_fusion()
    nerr = nok = 0
    maxd = 0.0
    cnt = collections.Counter()
    campos = (("p", "p"), ("s0", "s0"), ("sN", "sN"), ("z0", "z0"), ("z1", "z1"), ("env_inf", "ei"),
              ("env_sup", "es"), ("F", "F"), ("uc", "uc"), ("rg", "rg"))
    for seed in semillas:
        for k, c in casos(seed, n).items():
            dp = calcular(c)
            d = c.to_dict()
            d["devanados"] = [dict(F.DEV_DEFECTO, **x) for x in d["devanados"]]
            lay = F.calcular(d)
            if bool(dp.errores) != bool(lay["errores"]):
                print("errores distintos", seed, k, dp.errores, lay["errores"])
                nerr += 1
                continue
            if dp.errores:
                cnt["no válidos"] += 1
                continue
            for a, b in zip(dp.devs, lay["devs"]):
                for fa, fb in campos:
                    dd = abs(getattr(a, fa) - b[fb])
                    maxd = max(maxd, dd)
                    if dd > 1e-9:
                        print("distinto", seed, k, fa, getattr(a, fa), b[fb])
                        nerr += 1
            for fa in ("altura", "margen_inf", "margen_sup"):
                dd = abs(getattr(dp, fa) - lay[fa])
                maxd = max(maxd, dd)
                if dd > 1e-9:
                    print("distinto", seed, k, fa, getattr(dp, fa), lay[fa])
                    nerr += 1
            for nom in ("ventanas", "pestanas", "nervios"):
                if [_r6(v) for v in getattr(dp, nom)] != [_r6(v) for v in lay[nom]]:
                    print(nom, "distintos", seed, k)
                    nerr += 1
            cnt[c.cota_calculada] += 1
            cnt[c.forma] += 1
            cnt["con nervios"] += bool(dp.nervios)
            nok += 1
    print(f"Fusion-Python: válidos {nok}, diferencias {nerr}, dif. máx {maxd:.2e}; {dict(cnt)}")
    return nerr == 0


_PRUEBA_VBS = r'''
Function Q(x)
    Q = Replace(CStr(x), ",", ".")
End Function
Sub Prueba()
    Dim i, k
    Parametros
    If Not Calcular() Then
        WScript.Echo "ERR"
        Exit Sub
    End If
    WScript.Echo "H " & Q(ALTURA) & " " & Q(MARGEN_INF) & " " & Q(MARGEN_SUP)
    For i = 0 To NDEV - 1
        WScript.Echo "D " & Q(W_P(i)) & " " & Q(W_S0(i)) & " " & Q(W_SN(i)) & " " & Q(W_Z0(i)) & " " & Q(W_EI(i)) & " " & Q(W_ES(i))
    Next
    For k = 0 To NPEST - 1
        WScript.Echo "P " & Q(P_ZA(k)) & " " & Q(P_ZB(k))
    Next
    For k = 0 To NVENT - 1
        WScript.Echo "V " & Q(V_S(k)) & " " & Q(V_Z(k))
    Next
    For k = 0 To N_NERV - 1
        WScript.Echo "N " & Q(NV_PX(k)) & " " & Q(NV_PY(k)) & " " & Q(NV_NX(k)) & " " & Q(NV_NY(k)) & " " & Q(NV_H(k)) & " " & Q(NV_CH(k))
    Next
End Sub
Prueba
'''


def _esperado(dp):
    if dp.errores:
        return ["ERR"]
    L = [("H", dp.altura, dp.margen_inf, dp.margen_sup)]
    L += [("D", d.p, d.s0, d.sN, d.z0, d.env_inf, d.env_sup) for d in dp.devs]
    L += [("P", a, b) for a, b in dp.pestanas]
    L += [("V", s, z) for s, z, i, t in dp.ventanas]
    L += [("N",) + tuple(float(x) for x in nv[1:]) for nv in dp.nervios]
    return L


def _redondear_como_exportacion(c):
    """La macro lleva los números con 10 cifras: Python debe calcular con los mismos."""
    c = Carrete.from_dict({k: (float(ex._num(v)) if isinstance(v, float) else v) for k, v in c.to_dict().items()})
    for dv in c.devanados:
        for a in ("diam_cable", "paso", "sep_siguiente", "vueltas"):
            v = getattr(dv, a)
            if isinstance(v, float):
                setattr(dv, a, float(f"{v:.10g}"))
    return c


def prueba_catia(semillas=(21, 22), n=100):
    d = tempfile.mkdtemp()
    fn = os.path.join(d, "logica.vbs")
    nok = nbad = nerr = 0
    for seed in semillas:
        for k, c in casos(seed, n).items():
            c = _redondear_como_exportacion(c)
            dp = calcular(c)
            with open(fn, "w", encoding="cp1252", errors="replace") as f:
                f.write(ex.macro_catia(c).replace("\r\n", "\n") + _PRUEBA_VBS)
            r = subprocess.run(["cscript", "//nologo", fn], capture_output=True, text=True, encoding="cp1252")
            out = [ln.split() for ln in r.stdout.strip().splitlines()]
            exp = _esperado(dp)
            if r.returncode or r.stderr:
                print("error de VBScript", seed, k, r.stderr[:300])
                nbad += 1
                continue
            if exp == ["ERR"] or out == [["ERR"]]:
                if (exp == ["ERR"]) != (out == [["ERR"]]):
                    print("errores distintos", seed, k, dp.errores, out[:2])
                    nbad += 1
                else:
                    nerr += 1
                continue
            ok = len(out) == len(exp) and all(
                o[0] == e[0] and len(o) == len(e) and all(abs(float(a) - b) < 1e-6 for a, b in zip(o[1:], e[1:]))
                for o, e in zip(out, exp))
            if ok:
                nok += 1
            else:
                nbad += 1
                print("distinto", seed, k, c.cota_calculada, len(out), len(exp))
                for o, e in zip(out, exp):
                    print("   ", o, [round(x, 6) if isinstance(x, float) else x for x in e])
    print(f"CATIA-Python: iguales {nok}, no válidos en ambas {nerr}, distintos {nbad}")
    return nbad == 0


if __name__ == "__main__":
    que = sys.argv[1:] or ["fusion", "catia"]
    ok = True
    if "fusion" in que:
        ok &= prueba_fusion()
    if "catia" in que:
        ok &= prueba_catia()
    sys.exit(0 if ok else 1)

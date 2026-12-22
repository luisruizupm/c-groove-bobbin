"""Prueba de humo de la interfaz: abre la ventana con un ejemplo, recorre las cotas calculadas y
comprueba que los campos deducidos quedan bloqueados (azules) con el valor de calcular(), abre la
ventana de CATIA / Fusion, cambia el idioma a inglés (los parámetros se conservan y las cotas
siguen funcionando) y vuelve al español. Abre una ventana unos segundos. No cambia el idioma
guardado del usuario.

    python pruebas/test_gui.py
"""
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import carrete.gui as G                              # noqa: E402
import carrete.idioma as I                           # noqa: E402
from carrete.modelo import Carrete, calcular         # noqa: E402

fallos = []


def comprobar(app, cota):
    app.vars["cota_calculada"][0].set(G.t(G.COTA_TXT[cota]))
    app.update()
    app.actualizar()
    app.update()
    c = app._leer()
    dp = calcular(c)
    calc = set(G.CAMPO_COTA.get(cota, ()))
    for k in ("altura", "margen_inf", "margen_sup"):
        v, w = app.vars[k]
        estado = str(w.cget("state"))
        if (k in calc) != (estado == "readonly"):
            fallos.append(f"{cota}: {k} estado {estado}")
        if abs(float(v.get().replace(",", ".")) - getattr(dp, k)) > 1e-3:
            fallos.append(f"{cota}: {k} = {v.get()} pero calcular() da {getattr(dp, k):.4f}")
    for i, f in enumerate(app.filas):
        v, w = f["paso"]
        if (cota == "paso") != (str(w.cget("state")) == "readonly"):
            fallos.append(f"{cota}: paso del devanado {i + 1} estado {w.cget('state')}")
        if cota == "paso" and abs(float(v.get().replace(",", ".")) - dp.devs[i].p) > 1e-3:
            fallos.append(f"{cota}: paso {v.get()} pero calcular() da {dp.devs[i].p:.4f}")
    H = dp.altura
    suma = (dp.margen_inf + dp.margen_sup + sum(d.env_sup - d.env_inf for d in dp.devs)
            + sum(b.env_inf - a.env_sup for a, b in zip(dp.devs, dp.devs[1:])))
    pest = sum(zb - za for za, zb in dp.pestanas if za < 1e-9 or zb > H - 1e-9)
    print(f"{cota:10s} altura {H:.3f}  márgenes {dp.margen_inf:.3f}/{dp.margen_sup:.3f}  "
          f"cadena {suma + pest:.3f}  estado: {app.estado.cget('text')}")
    if abs(suma + pest - H) > 1e-6:
        fallos.append(f"{cota}: la cadena de cotas suma {suma + pest:.4f} != altura {H:.4f}")


def formas(app):
    """Recorre las pestañas de forma (y sus ajustes avanzados): la pieza se construye en cada una
    y la tabla de devanados ofrece las caras de esa forma."""
    pruebas = [("redondo", False), ("redondo", True), ("poligonal", False), ("poligonal", True),
               ("rectangular", False)]
    for forma, avanzado in pruebas:
        app.nb_forma.select(G.FORMAS.index(forma))
        app.update()
        if forma in app.avanzado:
            app.avanzado[forma][0].set(avanzado)
            app._avanzado(forma)
            if forma == "redondo" and avanzado:
                app.vars["diam_int_y"][0].set("38")
        app.update()
        app.actualizar()
        app.update()
        c = app._leer()
        dp = calcular(c)
        op = list(app.filas[0]["cara_inicio"][1].cget("values"))
        print(f"forma {forma:11s} avanzado {avanzado!s:5s}: {app.estado.cget('text')}; caras {' '.join(op)}; "
              f"vértices '{c.vertices[:30]}' diam_y {c.diam_int_y:g}")
        if c.forma != forma:
            fallos.append(f"pestaña {forma}: se lee forma {c.forma}")
        if dp.errores or app.estado.cget("text") != "OK":
            fallos.append(f"forma {forma} avanzado {avanzado}: {dp.errores or app.estado.cget('text')}")
        if forma == "poligonal" and op != [str(k + 1) for k in range(len(dp.cont.caras))]:
            fallos.append(f"caras del polígono en la tabla: {op}")
        if forma == "poligonal" and avanzado != bool(c.vertices):
            fallos.append("vértices del polígono irregular")
        if forma == "redondo" and avanzado != (c.diam_int_y > 0):
            fallos.append("diámetro en Y del redondo elíptico")
    for forma in ("redondo", "poligonal"):
        app.avanzado[forma][0].set(False)
        app._avanzado(forma)


def cambiar_idioma(app, cod):
    antes = app._leer().to_dict()
    app.var_idioma.set(I.IDIOMAS[cod])
    app._cambiar_idioma()
    app.update()
    if I.idioma() != cod:
        fallos.append(f"el idioma no cambia a {cod}")
    if app._leer().to_dict() != antes:
        fallos.append(f"al cambiar a {cod} cambian los parámetros")
    print(f"idioma {cod}: {app.title()} | {app.estado.cget('text')}")


def main():
    I.poner_idioma("es")
    G.poner_idioma = lambda cod, guardar=False: I.poner_idioma(cod)    # no tocar ~/.carrete.json
    c = Carrete.cargar(os.path.join(RAIZ, "ejemplos", "dos_devanados.json"))
    app = G.App(c)

    def pasos():
        try:
            comprobar(app, "paso")
            comprobar(app, "altura")                  # hereda los pasos calculados: misma altura
            app.filas[0]["paso"][0].set("6")          # con paso dato, cambia la cota calculada
            for cota in ("altura", "margenes", "margen_sup", "paso"):
                comprobar(app, cota)
            app.exportar_cad()
            app.update()
            tops = [w for w in app.winfo_children() if isinstance(w, G.tk.Toplevel)]
            if not tops:
                fallos.append("no se abre la ventana CATIA / Fusion")
            for w in tops:
                w.destroy()
            formas(app)
            comprobar(app, "paso")
            cambiar_idioma(app, "en")
            for cota in ("margenes", "paso"):
                comprobar(app, cota)
            cambiar_idioma(app, "es")
            comprobar(app, "paso")
        except Exception as e:                 # noqa: BLE001
            fallos.append(repr(e))
        finally:
            app._cerrar()

    app.after(1500, pasos)
    app.mainloop()
    print("GUI:", "OK" if not fallos else "FALLOS\n  " + "\n  ".join(fallos))
    return not fallos


if __name__ == "__main__":
    sys.exit(0 if main() else 1)

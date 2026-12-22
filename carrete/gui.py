"""Interfaz gráfica para generar carretes, exportarlos a STL y pasar los parámetros a CATIA y Fusion.

Las cotas que dependen de otras (la que elige "Cota que se calcula", el paso en modo automático,
las vueltas reales y la cara de salida) se rellenan solas en azul y no se pueden editar.
"""
from __future__ import annotations

import os
import re
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import numpy as np
from PIL import ImageTk
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk

from .modelo import (Carrete, Contorno, Devanado, calcular, resumen, geometria, resolver_cara, texto_nervios,
                     vertices_poligono, nombre_medidas, CARAS, COTAS, FORMAS)
from . import malla as ml
from . import exportar as ex
from .vista import dibujar_ejes, render
from .idioma import IDIOMAS, idioma, poner_idioma, t

# textos del desplegable "Cota que se calcula" <-> valores de Carrete.cota_calculada.
# Todos los textos de la interfaz se escriben en español y se traducen con t() al mostrarlos.
COTA_TXT = {"paso": "paso (rellena la altura)", "altura": "altura total",
            "margen_sup": "margen superior", "margenes": "márgenes (centrado)"}
EXTREMOS = ("helicoidal", "plano")
COLOR_CALC = "#0645ad"   # cotas calculadas

# pestañas de forma (dentro de "Núcleo y pared"): forma -> (título, campos, campo avanzado)
FORMAS_UI = {
    "rectangular": ("Rectangular", [("ancho_int", "Ancho interior X (mm)"),
                                    ("fondo_int", "Fondo interior Y (mm)")], None),
    "redondo": ("Redondo", [("diam_int", "Diámetro interior (mm)")],
                ("diam_int_y", "Elíptico (avanzado)", "Diámetro interior en Y (mm)")),
    "poligonal": ("Poligonal", [("lados", "Número de lados", [str(n) for n in range(3, 13)]),
                                ("entrecaras_int", "Interior entre caras (mm)")],
                  ("vertices", "Polígono irregular (avanzado)", "Vértices interiores x y; … (mm)")),
}
CAMPOS = [
    ("Núcleo y pared", [
        ("pared", "Grosor de pared (mm)"),
        ("radio_ext", "Radio acuerdo exterior (mm)"),
        ("altura", "Altura total (mm)"),
    ]),
    ("Cable y perfil C", [
        ("diam_cable", "Diámetro del cable (mm)"),
        ("holgura", "Holgura radial (mm)"),
        ("fondo_c", "Espesor bajo la ranura (mm)"),
        ("angulo_c", "Ángulo que abraza la C (°)"),
        ("land_min", "Pared mínima entre ranuras (mm)"),
    ]),
    ("Disposición", [
        ("cota_calculada", "Cota que se calcula", [COTA_TXT[k] for k in COTAS]),
        ("extremos", "Extremos de la banda", list(EXTREMOS)),
        ("margen_inf", "Margen inferior (mm)"),
        ("margen_sup", "Margen superior (mm)"),
        ("sep_devanados", "Separación entre devanados (mm)"),
    ]),
    ("Bridas (ranuras junto a la entrada y salida del cable)", [
        ("brida_ancho", "Ancho de brida (mm)"),
        ("brida_espesor", "Espesor de brida (mm)"),
        ("brida_holgura", "Holgura por lado (mm)"),
        ("brida_dist", "Distancia al extremo de la cara (mm)"),
    ]),
    ("Pestañas horizontales", [
        ("pestana_inf", "Pestaña inferior", "bool"),
        ("pestana_sup", "Pestaña superior", "bool"),
        ("pestana_entre", "Pestañas entre devanados", "bool"),
        ("pestana_vuelo", "Vuelo desde la pared (mm)"),
        ("pestana_espesor", "Espesor (mm)"),
    ]),
    ("Nervios interiores (tocan el núcleo y fijan el carrete)", [
        ("nervios", "Nervios por cara (0 = sin nervios)", [str(n) for n in range(13)]),
        ("nervio_ancho", "Ancho del nervio (mm)"),
        ("nucleo_ancho", "Núcleo en X (mm, 0 = el mayor que cabe)"),
        ("nucleo_fondo", "Núcleo en Y (mm, 0 = el mayor que cabe)"),
        ("nervio_holgura", "Holgura nervio-núcleo (mm, < 0 = apriete)"),
        ("nervio_chaflan", "Chaflán de entrada (mm)"),
    ]),
    ("Malla", [
        ("res_angulo", "Grados por segmento en esquinas"),
        ("res_circulo", "Segmentos de la ranura"),
    ]),
]

COLS_DEV = [("vueltas", "Vueltas", 6), ("sentido", "Sentido", 4), ("cara_inicio", "Entra", 4),
            ("cara_fin", "Sale", 5),
            ("diam_cable", "Ø cable", 6), ("paso", "Paso", 6), ("sep_siguiente", "Sep. sig.", 6),
            ("bridas_inicio", "Br. ini", 0), ("bridas_fin", "Br. fin", 0)]
# etiquetas que cambian con la forma: clave -> {forma: etiqueta} (las demás formas usan la rectangular)
ETIQ_FORMA = {
    "nervios": {"redondo": "Nervios en total (0 = sin nervios)"},
    "nucleo_ancho": {"redondo": "Diámetro del núcleo (mm, 0 = el mayor que cabe)",
                     "poligonal": "Núcleo entre caras (mm, 0 = el mayor que cabe)"},
}
# campos de Disposición que pueden ser la cota calculada
CAMPO_COTA = {"altura": ("altura",), "margen_sup": ("margen_sup",), "margenes": ("margen_inf", "margen_sup")}


class App(tk.Tk):
    def __init__(self, c: Carrete | None = None):
        super().__init__()
        self.title(t("Generador de carretes con ranura en C"))
        self.geometry("1400x900")
        self.c = c or Carrete()
        self.vars = {}
        self.etiquetas = {}
        self.filas = []
        self.pieza = None
        self.malla = (None, None)
        self.malla_rap = (None, None)
        self.az, self.el = 35.0, 25.0
        self._job = None
        self._ruta_json = None
        self._exactos = {}      # valores calculados: clave -> (texto mostrado, valor exacto)
        self.auto = tk.BooleanVar(value=True)
        self._construir_ui()
        self._cargar_en_ui(self.c)
        self.after(200, self.actualizar)
        self.protocol("WM_DELETE_WINDOW", self._cerrar)

    def _cerrar(self):
        self.pieza = None
        self.destroy()

    def _cambiar_idioma(self, e=None):
        """Cambia el idioma, lo recuerda para la próxima vez y rehace la interfaz con los mismos
        parámetros."""
        cod = {v: k for k, v in IDIOMAS.items()}.get(self.var_idioma.get(), idioma())
        if cod == idioma():
            return
        c = self._leer(silencioso=True) or self.c
        poner_idioma(cod, guardar=True)
        for job in (self._job, getattr(self, "_job3d", None)):
            if job:
                self.after_cancel(job)
        self._job = self._job3d = None
        for w in self.winfo_children():
            w.destroy()
        self.vars, self.filas, self.etiquetas = {}, [], {}
        self.title(t("Generador de carretes con ranura en C"))
        self._construir_ui()
        self._cargar_en_ui(c)
        self.actualizar()

    # ------------------------------------------------------------------ UI
    def _construir_ui(self):
        pan = ttk.PanedWindow(self, orient="horizontal")
        pan.pack(fill="both", expand=True)

        # --- izquierda: parámetros con scroll
        izq = ttk.Frame(pan)
        pan.add(izq, weight=0)
        cv = tk.Canvas(izq, width=470, highlightthickness=0)
        sb = ttk.Scrollbar(izq, orient="vertical", command=cv.yview)
        self.fp = ttk.Frame(cv)
        # el panel se ajusta al ancho de su contenido (tabla de devanados incluida)
        self.fp.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all"),
                                                           width=self.fp.winfo_reqwidth()))
        cv.create_window((0, 0), window=self.fp, anchor="nw")
        cv.configure(yscrollcommand=sb.set)
        cv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        cv.bind_all("<MouseWheel>", lambda e: cv.yview_scroll(int(-e.delta / 120), "units")
                    if str(e.widget).startswith(str(izq)) else None)

        fila = 0
        for titulo, campos in CAMPOS[:3]:
            fila = self._grupo(titulo, campos, fila)
        # devanados
        lf = ttk.LabelFrame(self.fp, text=t("Devanados (de abajo arriba)"))
        lf.grid(row=fila, column=0, sticky="ew", padx=6, pady=4); fila += 1
        self.fdev = ttk.Frame(lf)
        self.fdev.pack(fill="x", padx=4, pady=2)
        bb = ttk.Frame(lf); bb.pack(fill="x", padx=4, pady=2)
        ttk.Button(bb, text=t("+ Añadir"), command=self._add_dev).pack(side="left")
        ttk.Button(bb, text=t("− Quitar último"), command=self._del_dev).pack(side="left", padx=4)
        ttk.Label(lf, text=t("Sentido: D = dextrógiro (antihorario visto desde arriba al subir), I = levógiro.\n"
                             "Entra: cara por la que entra el cable (empieza en el extremo de esa cara). "
                             "Sale: cara por cuyo extremo sale; auto = la que deja las vueltas más próximas a las "
                             "pedidas. Reales: vueltas sobre el carrete y cara de salida. "
                             "Vacío en Ø/Paso/Sep = valor global o automático. En azul, valores calculados."),
                  foreground="#555", wraplength=440).pack(fill="x", padx=4, pady=2)
        for titulo, campos in CAMPOS[3:]:
            fila = self._grupo(titulo, campos, fila)

        # --- derecha
        der = ttk.Frame(pan)
        pan.add(der, weight=1)
        barra = ttk.Frame(der); barra.pack(fill="x", padx=6, pady=4)
        ttk.Button(barra, text=t("Actualizar vista"), command=self.actualizar).pack(side="left")
        ttk.Button(barra, text=t("Exportar STL…"), command=self.exportar).pack(side="left", padx=4)
        ttk.Button(barra, text=t("Guardar parámetros…"), command=self.guardar).pack(side="left", padx=4)
        ttk.Button(barra, text=t("Cargar parámetros…"), command=self.cargar).pack(side="left", padx=4)
        ttk.Button(barra, text="CATIA / Fusion…", command=self.exportar_cad).pack(side="left", padx=4)
        ttk.Checkbutton(barra, text=t("Actualizar al editar"), variable=self.auto).pack(side="left", padx=10)
        # idioma: a la derecha del todo
        self.var_idioma = tk.StringVar(value=IDIOMAS[idioma()])
        cb = ttk.Combobox(barra, textvariable=self.var_idioma, values=list(IDIOMAS.values()), state="readonly",
                          width=9)
        cb.pack(side="right")
        cb.bind("<<ComboboxSelected>>", self._cambiar_idioma)
        ttk.Label(barra, text="🌐 " + t("Idioma")).pack(side="right", padx=(10, 2))
        self.estado = ttk.Label(barra, text="", foreground="#06c")
        self.estado.pack(side="right")

        nb = ttk.Notebook(der); nb.pack(fill="both", expand=True, padx=6)
        f3d = ttk.Frame(nb); nb.add(f3d, text=t("Vista 3D"))
        self.lbl3d = tk.Canvas(f3d, bg="#fafafa", cursor="fleur", highlightthickness=0)
        self.lbl3d.pack(fill="both", expand=True)
        self.lbl3d.bind("<ButtonPress-1>", self._ini_drag)
        self.lbl3d.bind("<B1-Motion>", self._drag)
        self.lbl3d.bind("<ButtonRelease-1>", lambda e: self._pintar3d())
        self.lbl3d.bind("<Configure>", self._redim)
        ttk.Label(f3d, text=t("Arrastra para girar"), foreground="#777").pack()

        fsec = ttk.Frame(nb); nb.add(fsec, text=t("Secciones"))
        self.fig = Figure(figsize=(8, 6), dpi=90)
        self.canvas = FigureCanvasTkAgg(self.fig, master=fsec)
        NavigationToolbar2Tk(self.canvas, fsec).update()
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

        self.txt = tk.Text(der, height=9, wrap="word", font=("Consolas", 9))
        self.txt.pack(fill="x", padx=6, pady=4)

    def _campo(self, lf, r, cmp):
        """Etiqueta y control de un parámetro en la fila r del marco lf."""
        clave, etiqueta = cmp[0], cmp[1]
        et = ttk.Label(lf, text=t(etiqueta))
        et.grid(row=r, column=0, sticky="w", padx=4, pady=1)
        self.etiquetas[clave] = et
        if len(cmp) > 2 and cmp[2] == "bool":
            v = tk.BooleanVar()
            w = ttk.Checkbutton(lf, variable=v)
        elif len(cmp) > 2:
            v = tk.StringVar()
            op = [t(o) for o in cmp[2]]
            w = ttk.Combobox(lf, textvariable=v, values=op, state="readonly",
                             width=max(10, max(len(o) for o in op) + 1))
        else:
            v = tk.StringVar()
            w = ttk.Entry(lf, textvariable=v, width=12)
        w.grid(row=r, column=1, sticky="e", padx=4, pady=1)
        v.trace_add("write", lambda *a: self._cambio())
        self.vars[clave] = (v, w)

    def _formas(self, lf):
        """Pestañas Rectangular | Redondo | Poligonal con las medidas interiores de cada forma y,
        en las dos últimas, una casilla de ajustes avanzados (elíptico / polígono irregular)."""
        self.nb_forma = ttk.Notebook(lf)
        self.nb_forma.grid(row=0, column=0, columnspan=2, sticky="ew", padx=4, pady=(2, 4))
        self.avanzado = {}
        for forma in FORMAS:
            tit, campos, av = FORMAS_UI[forma]
            f = ttk.Frame(self.nb_forma)
            self.nb_forma.add(f, text=t(tit))
            for r, cmp in enumerate(campos):
                self._campo(f, r, cmp)
            if av is not None:
                clave, tit_av, etq = av
                va = tk.BooleanVar(value=False)
                r = len(campos)
                ttk.Checkbutton(f, text=t(tit_av), variable=va,
                                command=lambda fo=forma: self._avanzado(fo)).grid(row=r, column=0, columnspan=2,
                                                                                    sticky="w", padx=4, pady=1)
                fa = ttk.Frame(f)
                et = ttk.Label(fa, text=t(etq))
                v = tk.StringVar()
                ancho = 40 if clave == "vertices" else 12
                w = ttk.Entry(fa, textvariable=v, width=ancho)
                if clave == "vertices":
                    et.grid(row=0, column=0, sticky="w")
                    w.grid(row=1, column=0, sticky="ew")
                    ttk.Label(fa, text=t("Esquinas vivas de la cara interior, polígono convexo; la cara 1 va del "
                                         "vértice 1 al 2."), foreground="#555", wraplength=400
                              ).grid(row=2, column=0, sticky="w")
                    fa.columnconfigure(0, weight=1)
                else:
                    et.grid(row=0, column=0, sticky="w")
                    w.grid(row=0, column=1, sticky="e", padx=4)
                    fa.columnconfigure(0, weight=1)
                v.trace_add("write", lambda *a: self._cambio())
                self.vars[clave] = (v, w)
                self.etiquetas[clave] = et
                self.avanzado[forma] = (va, fa, r + 1, clave)
            f.columnconfigure(0, weight=1)
        self.nb_forma.bind("<<NotebookTabChanged>>", lambda e: self._cambio_forma())

    def _forma(self):
        return FORMAS[self.nb_forma.index(self.nb_forma.select())]

    def _avanzado(self, forma, cambio=True):
        """Muestra u oculta el campo avanzado de una forma. Al activar el polígono irregular sin
        vértices se rellena con los del regular actual, para editarlos."""
        va, fa, r, clave = self.avanzado[forma]
        if va.get():
            fa.grid(row=r, column=0, columnspan=2, sticky="ew", padx=4, pady=1)
            v = self.vars[clave][0]
            if cambio and not v.get().strip():
                c = self._leer(silencioso=True) or self.c
                if forma == "poligonal":
                    c.vertices = ""
                    try:
                        Q = vertices_poligono(c)
                    except (ValueError, ZeroDivisionError):
                        Q = []
                    v.set("; ".join(f"{self._fmt(x)} {self._fmt(y)}" for x, y in Q))
                else:
                    v.set(self._fmt(c.diam_int))
        else:
            fa.grid_remove()
        if cambio:
            self._cambio_forma()

    def _cambio_forma(self):
        """Ajusta etiquetas, campos activos y las caras de la tabla de devanados a la forma."""
        if not hasattr(self, "nb_forma") or "nucleo_fondo" not in self.vars:
            return
        forma = self._forma()
        irregular = self.avanzado["poligonal"][0].get()
        self.vars["lados"][1].configure(state="disabled" if irregular else "readonly")
        self.vars["entrecaras_int"][1].configure(state="disabled" if irregular else "normal")
        elip = self.avanzado["redondo"][0].get()
        self.etiquetas["diam_int"].configure(text=t("Diámetro interior en X (mm)" if elip else
                                                    "Diámetro interior (mm)"))
        for clave, d in ETIQ_FORMA.items():
            base = next(cmp[1] for _, campos in CAMPOS for cmp in campos if cmp[0] == clave)
            self.etiquetas[clave].configure(text=t(d.get(forma, base)))
        self.vars["radio_ext"][1].configure(state="disabled" if forma == "redondo" else "normal")
        self.vars["nucleo_fondo"][1].configure(state="normal" if forma == "rectangular" else "disabled")
        if getattr(self, "_cargando", False):
            return
        c = self._leer(silencioso=True)
        if c is not None and self.filas:
            caras = self._caras(c)
            if caras != getattr(self, "_caras_tabla", None):
                self._rehacer_tabla(c.devanados)
        self._cambio()

    def _caras(self, c):
        """Caras posibles con la forma de c (sin errores de geometría; si los hay, las del rectángulo)."""
        arcos, caras, redondo, Q, er = geometria(c)
        if er:
            return list(CARAS), None
        cont = Contorno(arcos, caras, 90.0, redondo)
        return list(cont.caras), cont

    def _grupo(self, titulo, campos, fila):
        lf = ttk.LabelFrame(self.fp, text=t(titulo))
        lf.grid(row=fila, column=0, sticky="ew", padx=6, pady=4)
        r0 = 0
        if titulo == "Núcleo y pared":
            self._formas(lf)
            r0 = 1
        for r, cmp in enumerate(campos, r0):
            self._campo(lf, r, cmp)
        clave = campos[-1][0]
        if clave == "nervio_chaflan":     # línea con los valores calculados de los nervios
            self.info_nervios = ttk.Label(lf, text="", foreground=COLOR_CALC, wraplength=430)
            self.info_nervios.grid(row=len(campos), column=0, columnspan=2, sticky="w", padx=4, pady=1)
        lf.columnconfigure(0, weight=1)
        return fila + 1

    def _rehacer_tabla(self, devs):
        for w in self.fdev.winfo_children():
            w.destroy()
        self.filas = []
        c = self._leer(silencioso=True, sin_devanados=True) if hasattr(self, "nb_forma") else None
        caras, cont = self._caras(c) if c is not None else (list(CARAS), None)
        self._caras_tabla = caras
        ttk.Label(self.fdev, text="#").grid(row=0, column=0)
        for j, (_, tit, _) in enumerate(COLS_DEV):
            ttk.Label(self.fdev, text=t(tit)).grid(row=0, column=j + 1, padx=1)
        ttk.Label(self.fdev, text=t("Reales")).grid(row=0, column=len(COLS_DEV) + 1, padx=1)
        for i, d in enumerate(devs):
            fila = {}
            ttk.Label(self.fdev, text=str(i + 1)).grid(row=i + 1, column=0)
            for j, (k, _, ancho) in enumerate(COLS_DEV):
                val = getattr(d, k)
                if k.startswith("bridas"):
                    v = tk.BooleanVar(value=bool(val))
                    w = ttk.Checkbutton(self.fdev, variable=v)
                elif k == "sentido":
                    v = tk.StringVar(value=val)
                    w = ttk.Combobox(self.fdev, textvariable=v, values=["D", "I"], width=3, state="readonly")
                elif k in ("cara_inicio", "cara_fin"):
                    if cont is not None and val not in caras and val != "auto":
                        val = resolver_cara(cont, val) or caras[0]     # +X... en un polígono -> su cara
                    v = tk.StringVar(value=val)
                    op = caras if k == "cara_inicio" else ["auto"] + caras
                    w = ttk.Combobox(self.fdev, textvariable=v, values=op, width=ancho, state="readonly")
                else:
                    v = tk.StringVar(value="" if val is None else self._texto((k, i), val))
                    w = ttk.Entry(self.fdev, textvariable=v, width=ancho)
                w.grid(row=i + 1, column=j + 1, padx=1, pady=1)
                v.trace_add("write", lambda *a: self._cambio())
                fila[k] = (v, w)
            fila["_reales"] = ttk.Label(self.fdev, text="", foreground=COLOR_CALC, width=8)
            fila["_reales"].grid(row=i + 1, column=len(COLS_DEV) + 1, padx=1)
            self.filas.append(fila)

    def _add_dev(self):
        c = self._leer(silencioso=True) or self.c
        ult = c.devanados[-1] if c.devanados else Devanado()
        c.devanados.append(Devanado(vueltas=ult.vueltas, sentido="I" if ult.sentido == "D" else "D",
                                    cara_inicio=ult.cara_inicio, cara_fin=ult.cara_fin))
        self._rehacer_tabla(c.devanados)
        self._cambio()

    def _del_dev(self):
        c = self._leer(silencioso=True) or self.c
        if len(c.devanados) > 1:
            c.devanados.pop()
            self._rehacer_tabla(c.devanados)
            self._cambio()

    # ------------------------------------------------------------------ datos
    def _cargar_en_ui(self, c: Carrete):
        self._cargando = True
        self._exactos = {}
        for k, (v, w) in self.vars.items():
            val = getattr(c, k)
            if k == "cota_calculada":
                val = t(COTA_TXT.get(val, val))
            elif k == "extremos":
                val = t(val)
            elif k in ("lados", "nervios"):
                val = str(int(val))
            elif k == "diam_int_y" and not val:
                val = ""
            v.set(val if isinstance(val, (str, bool)) else self._texto(k, val))
        self.avanzado["redondo"][0].set(c.diam_int_y > 0)
        self.avanzado["poligonal"][0].set(bool(str(c.vertices).strip()))
        for forma in ("redondo", "poligonal"):
            self._avanzado(forma, cambio=False)
        self.nb_forma.select(FORMAS.index(c.forma) if c.forma in FORMAS else 0)
        self._rehacer_tabla(c.devanados)
        self._cargando = False
        self._cambio_forma()

    def _leer(self, silencioso=False, sin_devanados=False):
        d = {"forma": self._forma()}
        malos = []
        for k, (v, w) in self.vars.items():
            if isinstance(v, tk.BooleanVar):
                d[k] = bool(v.get())
                continue
            if k == "vertices":
                d[k] = v.get().strip() if self.avanzado["poligonal"][0].get() else ""
                continue
            if k == "diam_int_y" and not self.avanzado["redondo"][0].get():
                d[k] = 0.0
                continue
            s = v.get().strip().replace(",", ".")
            if k == "cota_calculada":
                d[k] = {t(txt): cota for cota, txt in COTA_TXT.items()}.get(s, s)
                continue
            if k == "extremos":
                d[k] = {t(x): x for x in EXTREMOS}.get(s, s)
                continue
            if k in self._exactos and self._exactos[k][0] == v.get():
                d[k] = self._exactos[k][1]
                continue
            try:
                d[k] = int(float(s)) if k in ("res_circulo", "nervios", "lados") else float(s)
                if isinstance(w, ttk.Entry):
                    w.configure(foreground="black")
            except ValueError:
                malos.append(k)
                if isinstance(w, ttk.Entry):
                    w.configure(foreground="red")
        devs = []
        for i, f in enumerate([] if sin_devanados else self.filas):
            dv = {}
            for k, vw in f.items():
                if k.startswith("_"):          # etiquetas de valores calculados
                    continue
                v, w = vw
                if k.startswith("bridas"):
                    dv[k] = bool(v.get()); continue
                if k in ("sentido", "cara_inicio", "cara_fin"):
                    dv[k] = v.get(); continue
                s = v.get().strip().replace(",", ".")
                if s == "" and k in ("diam_cable", "paso", "sep_siguiente"):
                    dv[k] = None; continue
                ex_ = self._exactos.get((k, i))
                if ex_ is not None and ex_[0] == v.get():
                    dv[k] = ex_[1]; continue
                try:
                    dv[k] = float(s)
                except ValueError:
                    malos.append(f"dev{i+1}.{k}")
                    w.configure(foreground="red")
            devs.append(dv)
        if malos:
            if not silencioso:
                self._info(t("Valores no válidos: ") + ", ".join(malos))
            return None
        if devs:
            d["devanados"] = devs
        return Carrete.from_dict(d)

    def _info(self, s):
        self.txt.delete("1.0", "end")
        self.txt.insert("1.0", s)

    # ------------------------------------------------------------------ acciones
    def _cambio(self):
        if getattr(self, "_cargando", False):
            return
        c = self._leer(silencioso=True)
        if c is None:
            return
        dp = calcular(c)
        self._mostrar_calculados(c, dp)
        self._info(resumen(c, dp))
        if self.auto.get():
            if self._job:
                self.after_cancel(self._job)
            self._job = self.after(700, self.actualizar)

    @staticmethod
    def _fmt(x):
        s = f"{x:.3f}".rstrip("0").rstrip(".")
        return "0" if s == "-0" else s

    def _texto(self, clave, val):
        """Texto de un valor numérico al cargarlo en un campo. Si el texto lo redondea, recuerda
        el valor exacto (como _poner) para que cargar un archivo o cambiar de idioma no cambie la pieza."""
        s = self._fmt(val)
        if float(s) != val:
            self._exactos[clave] = (s, val)
        return s

    def _poner(self, var, texto, clave=None, valor=None):
        """Cambia el valor de un campo sin disparar el recálculo. Con clave, recuerda el valor
        exacto: mientras el texto no se edite, _leer usa ese valor y no el redondeado (al cambiar
        la cota calculada la pieza no cambia por el redondeo)."""
        if clave is not None:
            self._exactos[clave] = (texto, valor)
        if var.get() != texto:
            prev, self._cargando = getattr(self, "_cargando", False), True
            try:
                var.set(texto)
            finally:
                self._cargando = prev

    def _mostrar_calculados(self, c, dp):
        """Rellena en azul (y bloquea) las cotas que se deducen de las demás: la elegida en
        'Cota que se calcula' (o el paso de cada devanado si es el paso), las vueltas reales y la
        cara de salida, y los datos de los nervios."""
        cota = c.cota_calculada
        calc = set(CAMPO_COTA.get(cota, ()))
        hay = bool(dp.devs)
        for k in ("altura", "margen_inf", "margen_sup"):
            v, w = self.vars[k]
            if k in calc:
                val = getattr(dp, k)
                if hay:
                    self._poner(v, self._fmt(val), k, val)
                w.configure(state="readonly", foreground="#c00" if hay and val < -1e-6 else COLOR_CALC)
            else:
                w.configure(state="normal", foreground="black")
        for i, f in enumerate(self.filas):
            d = dp.devs[i] if hay and i < len(dp.devs) else None
            v, w = f["paso"]
            if cota == "paso":
                if d is not None:
                    self._poner(v, self._fmt(d.p), ("paso", i), d.p)
                w.configure(state="readonly", foreground=COLOR_CALC)
            else:
                w.configure(state="normal", foreground="black")
            for k in ("vueltas", "diam_cable", "sep_siguiente"):
                f[k][1].configure(foreground="black")
            f["_reales"].configure(text=f"{d.n:.2f} {d.cara_fin}" if d is not None else "")
        if c.nervios > 0 and dp.nervios:
            txt = texto_nervios(c, dp)
        elif dp.cont is None:
            txt = ""
        elif dp.forma == "redondo":
            txt = t("Núcleo máximo: diámetro {w:.2f} mm", w=dp.nucleo_max[0])
        elif dp.forma == "poligonal":
            txt = t("Núcleo máximo con esquinas vivas: {w:.2f} mm entre caras", w=dp.nucleo_max[0])
        else:
            txt = t("Núcleo máximo con esquinas vivas: {w:.2f} x {d:.2f} mm", w=dp.nucleo_max[0], d=dp.nucleo_max[1])
        self.info_nervios.configure(text=txt)

    def actualizar(self):
        self._job = None
        c = self._leer()
        if c is None:
            return
        self.c = c
        dp = calcular(c)
        self._mostrar_calculados(c, dp)
        txt = resumen(c, dp)
        if not dp.ok:
            self._info(txt)
            self.estado.configure(text=t("Hay errores"), foreground="#c00")
            return
        try:
            self.pieza = ml.construir(c, dp, log=lambda s: None)
        except Exception as e:  # noqa
            self._info(txt + "\n" + t("ERROR al construir: {e}", e=e))
            self.estado.configure(text=t("Fallo al construir"), foreground="#c00")
            return
        V, T = ml.malla_numpy(self.pieza)
        ntri = len(T)
        dim = float(np.ptp(V, axis=0).max())
        # para la vista se subdivide la malla: el algoritmo del pintor necesita triángulos pequeños
        self.malla = ml.malla_numpy(self.pieza.refine_to_length(dim / 40))
        self.malla_rap = ml.malla_numpy(self.pieza.refine_to_length(dim / 15))
        self._info(txt + "\n" + t("Malla: {n} triángulos, volumen {v:.2f} cm³ (≈ {g:.1f} g en PLA macizo)",
                                   n=ntri, v=self.pieza.volume() / 1000, g=self.pieza.volume() * 1.24e-3))
        self.estado.configure(text="OK", foreground="#080")
        self._pintar3d()
        self._pintar_secciones(c, dp)

    def _redim(self, e=None):
        tam = (self.lbl3d.winfo_width(), self.lbl3d.winfo_height())
        if tam == getattr(self, "_tam3d", None):
            return
        self._tam3d = tam
        if getattr(self, "_job3d", None):
            self.after_cancel(self._job3d)
        self._job3d = self.after(250, self._pintar3d)

    def _ini_drag(self, e):
        self._d0 = (e.x, e.y, self.az, self.el)

    def _drag(self, e):
        x0, y0, az0, el0 = self._d0
        self.az = az0 - 0.4 * (e.x - x0)
        self.el = max(-89, min(89, el0 + 0.4 * (e.y - y0)))
        self._pintar3d(rapido=True)

    def _pintar3d(self, rapido=False):
        V, T = self.malla_rap if rapido else self.malla
        W = max(200, self.lbl3d.winfo_width()); H = max(200, self.lbl3d.winfo_height())
        if V is None:
            return
        if rapido:
            img = dibujar_ejes(render(V, T, self.az, self.el, W // 2, H // 2, ejes=False).resize((W, H)),
                               self.az, self.el)
        else:
            img = render(V, T, self.az, self.el, W, H)
        self._img = ImageTk.PhotoImage(img)
        self.lbl3d.delete("all")
        self.lbl3d.create_image(W // 2, H // 2, image=self._img)

    def _pintar_secciones(self, c, dp):
        self.fig.clear()
        p = self.pieza
        ax1 = self.fig.add_subplot(1, 3, 1)
        ax2 = self.fig.add_subplot(1, 3, 2)
        ax3 = self.fig.add_subplot(1, 3, 3)
        for ax, eje, tit in ((ax1, "x", "Corte x = 0 (plano YZ)"), (ax2, "y", "Corte y = 0 (plano XZ)")):
            for poly in ml.seccion_vertical(p, eje, 0.0):
                q = np.vstack([poly, poly[:1]])
                ax.fill(q[:, 0], q[:, 1], color="#9cc3e6", ec="#1f5b8f", lw=0.6)
            ax.set_aspect("equal"); ax.grid(lw=0.3); ax.set_title(t(tit), fontsize=9)
            ax.set_xlabel("Y (mm)" if eje == "x" else "X (mm)", fontsize=8); ax.set_ylabel("Z (mm)", fontsize=8)
        zc = dp.devs[0].z0 + 0.5 * dp.devs[0].p
        for poly in ml.seccion_horizontal(p, zc):
            q = np.vstack([poly, poly[:1]])
            ax3.plot(q[:, 0], q[:, 1], color="#1f5b8f", lw=0.6)
        for d in dp.devs:
            for s, col in ((d.s0, "g"), (d.s0 + d.dirn * d.sN, "r")):
                P, N, _ = dp.cont.evaluar(s)
                q = P[0] + (d.F + 3) * N[0]
                ax3.plot([P[0][0], q[0]], [P[0][1], q[1]], color=col, lw=1.5)
        ax3.set_aspect("equal"); ax3.grid(lw=0.3)
        ax3.set_xlabel("X (mm)", fontsize=8); ax3.set_ylabel("Y (mm)", fontsize=8)
        ax3.set_title(t("Planta z = {z:.1f}  (verde inicio, rojo fin)", z=zc), fontsize=9)
        self.fig.tight_layout()
        self.canvas.draw_idle()

    def exportar(self):
        if self.pieza is None:
            self.actualizar()
            if self.pieza is None:
                return
        c = self.c
        nv = "-".join(f"{d.vueltas:g}{d.sentido}" for d in c.devanados)
        defecto = f"carrete_{nombre_medidas(c)}x{c.altura:g}_{nv}.stl"
        ruta = filedialog.asksaveasfilename(defaultextension=".stl", initialfile=defecto,
                                            filetypes=[("STL", "*.stl")])
        if not ruta:
            return
        n = ml.guardar_stl(self.pieza, ruta)
        c.guardar(os.path.splitext(ruta)[0] + ".json")
        ok, msg = ml.verificar_stl(*ml.malla_numpy(self.pieza))
        self.estado.configure(text=t("Guardado {f} ({n} triángulos) + .json", f=os.path.basename(ruta), n=n),
                              foreground="#080" if ok else "#c60")
        self.txt.insert("end", f"\n{msg}\n" + t("Guardado: {r}", r=ruta))

    # ------------------------------------------------------------------ CATIA / Fusion
    def _nombre_base(self, c):
        nv = "-".join(f"{d.vueltas:g}{d.sentido}" for d in c.devanados)
        return re.sub(r"\W", "_", f"Carrete_{nombre_medidas(c)}_{nv}")

    def exportar_cad(self):
        """Ventana con el bloque de parámetros para la macro de CATIA y para el script de Fusion,
        para copiarlo o guardar la macro / el script completos."""
        c = self._leer()
        if c is None:
            return
        dp = calcular(c)
        win = tk.Toplevel(self)
        win.title(t("Parámetros para CATIA y Fusion"))
        win.geometry("980x720")
        if dp.errores:
            ttk.Label(win, text=t("Ojo: con estos parámetros hay errores, CATIA y Fusion no construirán la pieza:\n")
                      + "\n".join(dp.errores), foreground="#c00").pack(fill="x", padx=8, pady=4)
        nb = ttk.Notebook(win)
        nb.pack(fill="both", expand=True, padx=6, pady=4)
        base = self._nombre_base(c)
        pestanas = [
            ("CATIA", ex.bloque_catia(c, base),
             t("Sustituye la Sub Parametros() de catia/Carrete.catvbs por este bloque, o guarda una macro "
               "completa con estos parámetros y ejecútala (Herramientas > Macro > Macros…)."),
             t("Guardar macro completa…"), lambda: self._guardar_catia(c, base)),
            ("Fusion", ex.bloque_fusion(c),
             t("Sustituye PARAMETROS en fusion/Carrete/Carrete.py por este bloque, o guarda un script completo "
               "(se crea una carpeta con el .py y el .manifest; en Fusion: Utilidades > Scripts y complementos > + "
               "> Script desde mi equipo)."),
             t("Guardar script completo…"), lambda: self._guardar_fusion(c, base)),
        ]
        for nombre, txt, ayuda, tit_guardar, guardar in pestanas:
            f = ttk.Frame(nb)
            nb.add(f, text=nombre)
            ttk.Label(f, text=ayuda, wraplength=940, foreground="#555").pack(fill="x", padx=4, pady=4)
            bb = ttk.Frame(f)
            bb.pack(fill="x", padx=4)
            ttk.Button(bb, text=t("Copiar al portapapeles"),
                       command=lambda s=txt: (self.clipboard_clear(), self.clipboard_append(s),
                                              self.estado.configure(text=t("Copiado"), foreground="#080"))
                       ).pack(side="left")
            ttk.Button(bb, text=tit_guardar, command=guardar).pack(side="left", padx=6)
            fr = ttk.Frame(f)
            fr.pack(fill="both", expand=True, padx=4, pady=4)
            caja = tk.Text(fr, wrap="none", font=("Consolas", 9))
            sy = ttk.Scrollbar(fr, orient="vertical", command=caja.yview)
            sx = ttk.Scrollbar(fr, orient="horizontal", command=caja.xview)
            caja.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
            sy.pack(side="right", fill="y")
            sx.pack(side="bottom", fill="x")
            caja.pack(fill="both", expand=True)
            caja.insert("1.0", txt)
            caja.configure(state="disabled")

    def _guardar_catia(self, c, base):
        ruta = filedialog.asksaveasfilename(defaultextension=".catvbs", initialfile=base + ".catvbs",
                                            filetypes=[(t("Macro CATIA"), "*.catvbs")])
        if ruta:
            ex.guardar_macro_catia(c, ruta, os.path.splitext(os.path.basename(ruta))[0])
            self.estado.configure(text=t("Macro guardada: {f}", f=os.path.basename(ruta)), foreground="#080")

    def _guardar_fusion(self, c, base):
        ruta = filedialog.asksaveasfilename(defaultextension=".py", initialfile=base + ".py",
                                            filetypes=[(t("Script de Fusion"), "*.py")])
        if ruta:
            carpeta = ex.guardar_script_fusion(c, ruta)
            self.estado.configure(text=t("Script guardado en la carpeta {r}", r=carpeta), foreground="#080")

    def guardar(self):
        c = self._leer()
        if c is None:
            return
        ruta = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[(t("Parámetros"), "*.json")])
        if ruta:
            c.guardar(ruta)

    def cargar(self):
        ruta = filedialog.askopenfilename(filetypes=[(t("Parámetros"), "*.json")])
        if not ruta:
            return
        try:
            c = Carrete.cargar(ruta)
        except Exception as e:  # noqa
            messagebox.showerror("Error", str(e)); return
        self._cargar_en_ui(c)
        self.actualizar()


def main(ruta_json=None):
    c = Carrete.cargar(ruta_json) if ruta_json else None
    App(c).mainloop()

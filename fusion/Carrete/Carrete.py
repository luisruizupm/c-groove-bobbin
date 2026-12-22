"""Carrete.py - Script de Autodesk Fusion que genera un carrete con ranura helicoidal en C.

Misma geometría que el programa Python (carrete/) y que la macro de CATIA (catia/Carrete.catvbs):
  - Eje del núcleo = Z, carrete de z = 0 a z = altura. X = ancho, Y = fondo (mm).
  - Forma rectangular, redonda (circular o elíptica) o poligonal (regular o con los vértices
    dados): siempre arcos tangentes unidos por rectas.
  - Caras: +X, +Y, -X, -Y (poligonal: "1", "2"...; redondo: puntos de normal 0, 90, 180 y 270°).
    Cada devanado empieza en el extremo de la cara por la que entra el
    cable (justo donde acaba la esquina) y termina en el extremo de la cara de salida; fuera de
    ese tramo la guía sigue recta por la tangente (el cable entra y sale recto).
  - La guía es el eje del cable, con pendiente constante a lo largo de ella misma: rectas en
    las caras planas y arcos de hélice en las esquinas, tangente-continua (Fusion lo exige)
    (cada tramo de barrido es una única NURBS cúbica C1, error < 0,001 mm).
  - Por devanado: extrusión de la banda (cuerpo aparte), barrido de corte de la ranura circular,
    4 barridos de corte "cuña" (extremos helicoidales) y unión (Combinar) con la pared.
  - Pestañas horizontales opcionales (desplazamiento del contorno exterior de la pared).
  - Ranuras pasantes para bridas, por encima y por debajo del cable, junto a la entrada y la
    salida de cada devanado.
  - Nervios interiores opcionales que tocan el núcleo y fijan el carrete.
  - cota_calculada dice qué cota de la altura se deduce de las demás (paso, altura total,
    margen superior o los dos márgenes).
  - PARAMETROS se puede generar desde el programa Python (botón "CATIA / Fusion…" o
    python -m carrete parametros.json --fusion carpeta).

Uso:
  Utilidades > Complementos > Scripts y complementos > "+" > Script desde mi equipo >
  selecciona esta carpeta (Carrete) > Ejecutar.
  Edita PARAMETROS (o pon en ARCHIVO_JSON la ruta de un .json guardado con el programa Python)
  y vuelve a ejecutar. Crea un diseño nuevo cada vez (no guarda nada).
"""
import json
import math
import os
import time

import adsk.core
import adsk.fusion

# ------------------------------------ PARÁMETROS (mm, grados) ------------------------------------
PARAMETROS = dict(
    # núcleo / pared (mm)
    forma="rectangular",    # "rectangular", "redondo" o "poligonal"
    ancho_int=79.2,         # rectangular: dimensión interior libre en X
    fondo_int=46.5,         # rectangular: dimensión interior libre en Y
    diam_int=50.0,          # redondo: diámetro interior (en X)
    diam_int_y=0.0,         # redondo: diámetro interior en Y (0 = circular, otro = elíptico)
    lados=6,                # poligonal regular: número de lados (la cara 1 mira a +X)
    entrecaras_int=50.0,    # poligonal regular: distancia interior entre caras opuestas
    vertices="",            # poligonal irregular: "x1 y1; x2 y2; ..." vértices interiores (convexo), "" = regular
    pared=1.0,              # grosor de pared
    radio_ext=4.0,          # radio de acuerdo de la cara exterior (rectangular y poligonal)
    altura=90.0,            # altura total
    # cable / perfil C
    diam_cable=4.6,
    holgura=0.2,            # holgura radial cable-ranura
    fondo_c=0.5,            # material entre el fondo de la ranura y la pared
    angulo_c=180.0,         # ángulo que abraza la C (180 = semicírculo, >180 = clip)
    land_min=0.6,           # pared mínima entre ranuras contiguas
    # disposición
    cota_calculada="paso",  # "paso" (rellena la altura), "altura", "margen_sup" o "margenes" (centrado)
    extremos="helicoidal",  # "helicoidal" o "plano"
    margen_inf=7.0,         # desde el extremo (o desde la pestaña, si la hay)
    margen_sup=7.0,
    sep_devanados=8.0,      # separación entre devanados
    # bridas: ranuras horizontales por encima y por debajo del cable, junto a su entrada/salida
    brida_ancho=4.6,        # ancho de la brida (largo horizontal de la ranura)
    brida_espesor=1.1,      # espesor de la brida (alto de la ranura)
    brida_holgura=0.2,      # holgura por lado
    brida_dist=1.0,         # distancia desde el extremo de la cara (entrada del cable) a la ranura
    # pestañas horizontales (desplazamiento del contorno exterior de la pared)
    pestana_inf=False,
    pestana_sup=False,
    pestana_entre=False,    # una pestaña centrada en cada hueco entre devanados
    pestana_vuelo=4.0,      # cuánto sobresale de la cara exterior de la pared
    pestana_espesor=1.0,    # espesor
    # nervios interiores: tocan el núcleo y fijan el carrete
    nervios=0,              # nervios por cara (0 = ninguno); en los redondos, en total
    nervio_ancho=2.0,
    nucleo_ancho=0.0,       # núcleo en X, su diámetro o entre caras (0 = el mayor que cabe)
    nucleo_fondo=0.0,       # núcleo en Y, solo rectangular (0 = el mayor que cabe)
    nervio_holgura=0.1,     # holgura nervio-núcleo (negativa = apriete)
    nervio_chaflan=0.5,     # chaflán de entrada a 45° arriba y abajo
    # devanados, de abajo arriba.
    #   cara_inicio: cara por la que entra el cable ("+X", "+Y", "-X", "-Y"; poligonales "1", "2"...)
    #   cara_fin: cara por la que sale, o "auto" (la que deja las vueltas más próximas a las pedidas)
    #   opcionales: diam_cable, paso (no se usa si cota_calculada = "paso"), sep_siguiente,
    #   bridas_inicio, bridas_fin
    devanados=[
        dict(vueltas=11, sentido="D", cara_inicio="-Y", cara_fin="auto"),
    ],
)
ARCHIVO_JSON = ""        # p. ej. r"C:\...\ejemplos\dos_devanados.json" (manda sobre PARAMETROS)
NUEVO_DOCUMENTO = True   # crear un diseño nuevo (si False, construye en el diseño activo)
MOSTRAR_MENSAJE = True   # cuadro de diálogo con el resumen al terminar

DEV_DEFECTO = dict(vueltas=10, sentido="D", cara_inicio="-Y", cara_fin="auto", diam_cable=None, paso=None,
                   sep_siguiente=None, bridas_inicio=True, bridas_fin=True, nombre="")
CARAS = ("+X", "+Y", "-X", "-Y")
COTAS = ("paso", "altura", "margen_sup", "margenes")


# =========================================== GEOMETRÍA ===========================================
FORMAS = ("rectangular", "redondo", "poligonal")
ARCOS_CUADRANTE = 6        # arcos por cuadrante con que se aproxima una elipse


class Contorno:
    """Contorno convexo cerrado antihorario: arcos de circunferencia unidos por rectas tangentes
    (réplica de carrete.modelo.Contorno). arcos: [(cx, cy, r, phi0, beta)], la normal exterior
    gira de phi0 a phi0 + beta en el arco; r = 0 es un vértice vivo. La recta que precede al arco
    k es la cara caras[k]; s = 0 en el punto medio de la cara 0. En los redondos las "caras" +X,
    +Y, -X, -Y son los puntos de normal 0, 90, 180 y 270°."""

    def __init__(self, arcos, caras=None, redondo=False):
        self.arcos = [tuple(float(v) for v in x) for x in arcos]
        self.redondo = redondo
        n = len(self.arcos)
        ini = [(cx + r * math.cos(p0), cy + r * math.sin(p0)) for cx, cy, r, p0, bb in self.arcos]
        fin = [(cx + r * math.cos(p0 + bb), cy + r * math.sin(p0 + bb)) for cx, cy, r, p0, bb in self.arcos]
        self.pz = []   # ("L", s0, long, p0, t, n) | ("A", s0, long, centro, phi0, r)
        s = 0.0

        def recta(pa, pb):
            nonlocal s
            ln = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
            if ln > 1e-9:
                tt = ((pb[0] - pa[0]) / ln, (pb[1] - pa[1]) / ln)
                self.pz.append(("L", s, ln, pa, tt, (tt[1], -tt[0])))
                s += ln
            return ln

        tramos = [None] * n
        medio = (0.5 * (fin[n - 1][0] + ini[0][0]), 0.5 * (fin[n - 1][1] + ini[0][1]))
        l0 = recta(medio, ini[0])
        tramos[0] = (-l0, l0)
        for k, (cx, cy, r, p0, bb) in enumerate(self.arcos):
            ln = r * bb
            if ln > 1e-12:
                self.pz.append(("A", s, ln, (cx, cy), p0, r))
                s += ln
            if k < n - 1:
                sa = s
                recta(fin[k], ini[k + 1])
                tramos[k + 1] = (sa, s)
        recta(fin[n - 1], medio)
        self.L = s
        if redondo:
            caras = list(CARAS)
            tramos = [(self.s_de_normal(0.5 * math.pi * k),) * 2 for k in range(4)]
        etiquetas = caras or [str(k + 1) for k in range(n)]
        self.normales = {} if redondo else dict(zip(etiquetas, [x[3] for x in self.arcos]))
        self.caras = dict(zip(etiquetas, tramos))
        rs = [x[2] for x in self.arcos if x[2] > 0]
        self.Rmin, self.Rmax = (min(rs), max(rs)) if rs else (0.0, 0.0)

    def s_de_normal(self, theta):
        for p in self.pz:
            if p[0] == "A":
                d = (theta - p[4]) % (2 * math.pi)
                if d <= p[2] / p[5] + 1e-12:
                    return p[1] + d * p[5]
        return 0.0

    def idx(self, s):
        s = s % self.L
        k = 0
        for j, p in enumerate(self.pz):
            if p[1] <= s:
                k = j
        return k

    def evaluar(self, s):
        """-> (px, py, nx, ny, tx, ty)"""
        s = s % self.L
        p = self.pz[self.idx(s)]
        ds = s - p[1]
        if p[0] == "L":
            return (p[3][0] + ds * p[4][0], p[3][1] + ds * p[4][1], p[5][0], p[5][1], p[4][0], p[4][1])
        phi = p[4] + ds / p[5]
        c, sn = math.cos(phi), math.sin(phi)
        return (p[3][0] + p[5] * c, p[3][1] + p[5] * sn, c, sn, -sn, c)

    def angulo_normal(self, s):
        px, py, nx, ny, tx, ty = self.evaluar(s)
        return math.degrees(math.atan2(ny, nx)) % 360.0

    def giro_acum(self, s):
        """Ángulo girado por la normal entre s = 0 y s (periódico: 2*pi por vuelta)."""
        m = math.floor(s / self.L)
        r = s - m * self.L
        acc = 0.0
        for p in self.pz:
            if p[0] == "A":
                acc += min(max(r - p[1], 0.0), p[2]) / p[5]
        return m * 2 * math.pi + acc

    def tramo_cara(self, cara):
        """(sa, sb): tramo recto de una cara en s. sa < 0 en la cara 1 (+X en el rectángulo)."""
        return self.caras[cara]

    def caja(self, u=0.0):
        xs, ys = [], []
        for p in self.pz:
            for f in (0.0, 0.5, 1.0):
                px, py, nx, ny, tx, ty = self.evaluar(p[1] + f * p[2])
                xs.append(px + u * nx)
                ys.append(py + u * ny)
        return max(xs) - min(xs), max(ys) - min(ys)


def _ang(x, y):
    return math.atan2(y, x)


def arcos_desplazados(arcos, u):
    """Arcos del contorno desplazado u; un radio <= 0 pasa a vértice vivo (corte de las rectas)."""
    out = []
    for cx, cy, r, p0, bb in arcos:
        ru = r + u
        if ru > 1e-9:
            out.append((cx, cy, ru, p0, bb))
        else:
            fm = ru / math.cos(bb / 2)
            pm = p0 + bb / 2
            out.append((cx + fm * math.cos(pm), cy + fm * math.sin(pm), 0.0, p0, bb))
    return out


def leer_vertices(txt):
    pts = []
    for trozo in str(txt).replace("\n", ";").split(";"):
        trozo = trozo.strip()
        if not trozo:
            continue
        v = trozo.replace(",", " ").split()
        if len(v) != 2:
            raise ValueError(trozo)
        pts.append((float(v[0]), float(v[1])))
    return pts


def vertices_poligono(c):
    """Polígono interior de esquinas vivas (antihorario), cara 1 = del vértice 1 al 2."""
    if str(c["vertices"]).strip():
        Q = leer_vertices(c["vertices"])
        if len(Q) >= 3:
            area = sum(Q[k][0] * Q[(k + 1) % len(Q)][1] - Q[(k + 1) % len(Q)][0] * Q[k][1] for k in range(len(Q)))
            if area < 0:
                Q = [Q[0]] + Q[:0:-1]
        return Q
    n = int(c["lados"])
    rc = 0.5 * c["entrecaras_int"] / math.cos(math.pi / n)
    return [(rc * math.cos(2 * math.pi * k / n - math.pi / n), rc * math.sin(2 * math.pi * k / n - math.pi / n))
            for k in range(n)]


def normales_poligono(Q):
    n = len(Q)
    nr = []
    for k in range(n):
        ex_, ey_ = Q[(k + 1) % n][0] - Q[k][0], Q[(k + 1) % n][1] - Q[k][1]
        ln = math.hypot(ex_, ey_)
        nr.append((ey_ / ln, -ex_ / ln))
    return nr


def arcos_poligono(Q, pared, R):
    """Arcos de la cara exterior (Q desplazado 'pared', radio R en cada vértice), empezando por
    el vértice 2. -> (arcos, normales de las caras)"""
    n = len(Q)
    nr = normales_poligono(Q)
    arcos = []
    for k in list(range(1, n)) + [0]:
        na, nb = nr[k - 1], nr[k]
        p0 = _ang(*na)
        beta = (_ang(*nb) - p0) % (2 * math.pi)
        f = (pared - R) / (1 + na[0] * nb[0] + na[1] * nb[1])
        arcos.append((Q[k][0] + f * (na[0] + nb[0]), Q[k][1] + f * (na[1] + nb[1]), R, p0, beta))
    return arcos, nr


def arcos_redondo(dx, dy, pared, k=ARCOS_CUADRANTE):
    """Arcos de la cara exterior de un redondo (círculo: 4 arcos; elipse: k arcos tangentes por
    cuadrante con los radios de curvatura corregidos para cerrar en (a, 0) y (0, b))."""
    a = dx / 2
    b = dy / 2 if dy > 0 else a
    if abs(a - b) < 1e-9:
        return [(0.0, 0.0, a + pared, 0.5 * math.pi * q, 0.5 * math.pi) for q in range(4)]
    th = [0.5 * math.pi * j / k for j in range(k + 1)]
    rho, dc, ds = [], [], []
    for j in range(k):
        tm = 0.5 * (th[j] + th[j + 1])
        t_ = math.atan2(b * math.sin(tm), a * math.cos(tm))
        rho.append((a * a * math.sin(t_) ** 2 + b * b * math.cos(t_) ** 2) ** 1.5 / (a * b))
        dc.append(math.cos(th[j + 1]) - math.cos(th[j]))
        ds.append(math.sin(th[j + 1]) - math.sin(th[j]))
    g11 = sum(x * x for x in dc); g12 = sum(x * y for x, y in zip(dc, ds)); g22 = sum(y * y for y in ds)
    r1 = -a - sum(r * x for r, x in zip(rho, dc)); r2 = b - sum(r * y for r, y in zip(rho, ds))
    det = g11 * g22 - g12 * g12
    l1 = (r1 * g22 - r2 * g12) / det
    l2 = (g11 * r2 - g12 * r1) / det
    rr = [r + l1 * x + l2 * y for r, x, y in zip(rho, dc, ds)]
    if min(rr) <= 1e-6:
        return []
    q1 = []
    px, py = a, 0.0
    for j in range(k):
        cx, cy = px - rr[j] * math.cos(th[j]), py - rr[j] * math.sin(th[j])
        q1.append((cx, cy, rr[j], th[j]))
        px, py = cx + rr[j] * math.cos(th[j + 1]), cy + rr[j] * math.sin(th[j + 1])
    db = 0.5 * math.pi / k
    arcos = [(cx, cy, r + pared, p0, db) for cx, cy, r, p0 in q1]
    arcos += [(-cx, cy, r + pared, math.pi - p0 - db, db) for cx, cy, r, p0 in q1[::-1]]
    arcos += [(-cx, -cy, r + pared, math.pi + p0, db) for cx, cy, r, p0 in q1]
    arcos += [(cx, -cy, r + pared, 2 * math.pi - p0 - db, db) for cx, cy, r, p0 in q1[::-1]]
    return arcos


def geometria(c):
    """Contorno exterior según la forma (réplica de carrete.modelo.geometria).
    -> (arcos, caras, redondo, Q, errores)"""
    forma = c["forma"]
    if forma not in FORMAS:
        return None, None, False, None, ["Forma '%s' no válida (%s)." % (forma, ", ".join(FORMAS))]
    if c["pared"] <= 0:
        return None, None, False, None, ["El grosor de pared debe ser > 0."]
    if forma == "redondo":
        if c["diam_int"] <= 0 or c["diam_int_y"] < 0:
            return None, None, True, None, ["El diámetro interior debe ser > 0."]
        arcos = arcos_redondo(c["diam_int"], c["diam_int_y"], c["pared"])
        if not arcos:
            return None, None, True, None, ["La elipse es demasiado alargada."]
        return arcos, list(CARAS), True, None, []
    R = c["radio_ext"]
    if R <= 0:
        return None, None, False, None, ["El radio de acuerdo exterior debe ser > 0."]
    if forma == "rectangular":
        A, B = c["ancho_int"] / 2, c["fondo_int"] / 2
        if A <= 0 or B <= 0:
            return None, None, False, None, ["Las dimensiones interiores deben ser > 0."]
        if R > min(A, B) + c["pared"]:
            return None, None, False, None, ["El radio de acuerdo es mayor que el semieje menor exterior."]
        Q = [(A, -B), (A, B), (-A, B), (-A, -B)]
        return arcos_poligono(Q, c["pared"], R)[0], list(CARAS), False, Q, []
    try:
        Q = vertices_poligono(c)
    except (ValueError, ZeroDivisionError):
        return None, None, False, None, ["Vértices del polígono no válidos (formato 'x1 y1; x2 y2; ...')."]
    if str(c["vertices"]).strip():
        if len(Q) < 3:
            return None, None, False, None, ["El polígono necesita al menos 3 vértices."]
    elif int(c["lados"]) < 3 or c["entrecaras_int"] <= 0:
        return None, None, False, None, ["El polígono regular necesita al menos 3 lados y una medida entre caras > 0."]
    n = len(Q)
    for k in range(n):
        (x0, y0), (x1, y1), (x2, y2) = Q[k - 1], Q[k], Q[(k + 1) % n]
        if math.hypot(x1 - x0, y1 - y0) < 1e-6:
            return None, None, False, None, ["El polígono tiene vértices repetidos."]
        if (x1 - x0) * (y2 - y1) - (y1 - y0) * (x2 - x1) <= 1e-9:
            return None, None, False, None, ["El polígono debe ser convexo."]
    arcos, nr = arcos_poligono(Q, c["pared"], R)
    tg = [R * math.tan(x[4] / 2) for x in arcos]
    p = c["pared"]

    def vext(k):
        na, nb = nr[k - 1], nr[k]
        den = 1 + na[0] * nb[0] + na[1] * nb[1]
        return Q[k][0] + p * (na[0] + nb[0]) / den, Q[k][1] + p * (na[1] + nb[1]) / den

    for k in range(n):
        k1 = (k + 1) % n
        Va, Vb = vext(k), vext(k1)
        if tg[(k - 1) % n] + tg[(k1 - 1) % n] > math.hypot(Vb[0] - Va[0], Vb[1] - Va[1]) + 1e-9:
            return None, None, False, None, ["El radio de acuerdo no cabe en las caras del polígono."]
    return arcos, [str(k + 1) for k in range(n)], False, Q, []


def resolver_cara(cont, cara):
    """Etiqueta de cara; en los poligonales +X, +Y, -X, -Y = la cara de normal más próxima."""
    if cara in cont.caras:
        return cara
    if cara in CARAS and cont.normales:
        th = 0.5 * math.pi * CARAS.index(cara)
        best = None
        for lab, ang in cont.normales.items():
            cs = math.cos(ang - th)
            if best is None or cs > best[0] + 1e-9:
                best = (cs, lab)
        return best[1]
    return None


def leer_parametros():
    c = dict(PARAMETROS)
    if ARCHIVO_JSON:
        with open(ARCHIVO_JSON, encoding="utf-8") as f:
            js = json.load(f)
        if "cota_calculada" not in js and "modo_paso" in js:                 # archivos antiguos
            js["cota_calculada"] = "paso" if js["modo_paso"] == "auto" else "margen_sup"
        c.update(js)
    c["nervios"] = int(c["nervios"])
    c["lados"] = int(c["lados"])
    devs = []
    for d in c["devanados"]:
        d = dict(d)
        if "cara_inicio" not in d and "angulo_inicio" in d:      # archivos antiguos
            d["cara_inicio"] = CARAS[int(round((float(d["angulo_inicio"]) % 360.0) / 90.0)) % 4]
        devs.append(dict(DEV_DEFECTO, **d))
    c["devanados"] = devs
    return c


def fin_devanado(cont, s0, dirn, vueltas, cara_fin):
    """Recorrido sN hasta el extremo (en el sentido de avance) de la cara de salida más próximo a
    'vueltas' vueltas (y al menos una vuelta). cara_fin = 'auto' prueba todas; en los redondos
    'auto' da las vueltas exactas."""
    L = cont.L
    if cont.redondo and cara_fin == "auto":
        sN = max(vueltas, 1.0) * L
        return sN, "%.0f°" % cont.angulo_normal(s0 + dirn * sN)
    caras = list(cont.caras) if cara_fin == "auto" else [resolver_cara(cont, cara_fin)]
    best = None
    for cf in caras:
        fa, fb = cont.tramo_cara(cf)
        base = (dirn * ((fb if dirn > 0 else fa) - s0)) % L
        k = max(round((vueltas * L - base) / L), math.ceil((L * (1 - 1e-9) - base) / L))
        sN = base + k * L
        if best is None or abs(sN - vueltas * L) < abs(best[0] - vueltas * L) - 1e-9:
            best = (sN, cf)
    return best


def ext_ranura(c, cont, dd):
    """Prolongación recta de la ranura en cada extremo (réplica de carrete.modelo.ext_ranura)."""
    if str(c["extremos"]).lower().startswith("h"):
        return min(2.0 * dd["rg"], 0.05 * cont.L)
    R = cont.Rmax
    return math.sqrt((R + dd["F"] + dd["rg"] + 0.5) ** 2 - (R + dd["uc"]) ** 2)


def calcular(c):
    """Disposición de los devanados (réplica de carrete.modelo.calcular)."""
    av = []
    arcos, caras, redondo, Q, er = geometria(c)
    if er:
        return dict(errores=er, avisos=av, devs=[], ventanas=[], pestanas=[])
    cont = Contorno(arcos, caras, redondo)
    arcos_int = arcos_desplazados(arcos, -c["pared"])
    cont_int = Contorno(arcos_int, caras, redondo)
    r_int = cont_int.Rmin if redondo else max(c["radio_ext"] - c["pared"], 0.0)
    eps = min(0.3, 0.5 * c["pared"], 0.5 * cont.Rmin)
    if not (90 <= c["angulo_c"] <= 300):
        er.append("El ángulo de la C debe estar entre 90° y 300°.")
    if c["fondo_c"] < 0:
        er.append("El espesor bajo la ranura no puede ser negativo.")
    devs_in = c["devanados"]
    if not devs_in:
        er.append("No hay devanados.")
    cota = c["cota_calculada"]
    if cota not in COTAS:
        er.append("Cota calculada '%s' no válida (%s)." % (cota, ", ".join(COTAS)))
    e_p = c["pestana_espesor"]
    if (c["pestana_inf"] or c["pestana_sup"] or c["pestana_entre"]) and (e_p <= 0 or c["pestana_vuelo"] <= 0):
        er.append("Las pestañas necesitan espesor y vuelo > 0.")
    e_inf = e_p if c["pestana_inf"] else 0.0
    e_sup = e_p if c["pestana_sup"] else 0.0
    geo = []
    for i, dv in enumerate(devs_in):
        d = dv["diam_cable"] if dv["diam_cable"] else c["diam_cable"]
        rg = d / 2 + c["holgura"]
        h = rg * math.sin(math.radians((c["angulo_c"] - 180.0) / 2))
        uc = c["fondo_c"] + rg
        geo.append((d, rg, uc, uc + h))
        if dv["vueltas"] < 1:
            er.append("Devanado %d: el número de vueltas debe ser >= 1." % (i + 1))
        if resolver_cara(cont, dv["cara_inicio"]) is None:
            er.append("Devanado %d: cara de inicio '%s' no válida." % (i + 1, dv["cara_inicio"]))
        if dv["cara_fin"] != "auto" and resolver_cara(cont, dv["cara_fin"]) is None:
            er.append("Devanado %d: cara de fin '%s' no válida." % (i + 1, dv["cara_fin"]))
    if er:
        return dict(errores=er, avisos=av, devs=[], ventanas=[], pestanas=[])
    fines = []
    for dv in devs_in:
        dirn = 1 if str(dv["sentido"]).upper().startswith("D") else -1
        ci = resolver_cara(cont, dv["cara_inicio"])
        sa, sb = cont.tramo_cara(ci)
        s0 = sa if dirn > 0 else sb
        sN, cf = fin_devanado(cont, s0, dirn, dv["vueltas"], dv["cara_fin"])
        fines.append((dirn, s0, sN, cf, ci))
    nreal = [f[2] / cont.L for f in fines]
    seps = [dv["sep_siguiente"] if dv["sep_siguiente"] is not None else c["sep_devanados"]
            for dv in devs_in[:-1]]
    # cadena de cotas: H = e_inf + m_inf + sum((n+1)*p) + sum(sep) + m_sup + e_sup
    H, m_inf, m_sup = c["altura"], c["margen_inf"], c["margen_sup"]
    if cota == "paso":
        disp = H - e_inf - e_sup - m_inf - m_sup - sum(seps)
        nsum = sum(n + 1 for n in nreal)
        ocup = sum((n + 1) * 2 * g[1] for n, g in zip(nreal, geo))
        land = (disp - ocup) / nsum if nsum > 0 else 0
        if land < c["land_min"]:
            er.append("No cabe: con pared mínima entre ranuras de %.2f mm faltan %.1f mm de altura."
                      % (c["land_min"], (c["land_min"] - land) * nsum))
        pasos = [2 * g[1] + land for g in geo]
    else:
        pasos = []
        for i, (dv, g) in enumerate(zip(devs_in, geo)):
            p = dv["paso"] if dv["paso"] else 2 * g[1] + max(c["land_min"], 1.0)
            if p - 2 * g[1] < c["land_min"] - 1e-9:
                er.append("Devanado %d: paso %.2f demasiado pequeño (mínimo %.2f)."
                          % (i + 1, p, 2 * g[1] + c["land_min"]))
            pasos.append(p)
        pila = sum((n + 1) * p for n, p in zip(nreal, pasos)) + sum(seps)
        libre = H - e_inf - e_sup - pila
        if cota == "altura":
            H = e_inf + m_inf + pila + m_sup + e_sup
        elif cota == "margen_sup":
            m_sup = libre - m_inf
            if m_sup < -1e-6:
                er.append("Los devanados se salen del carrete por %.2f mm." % -m_sup)
        else:
            m_inf = m_sup = libre / 2
            if libre < -1e-6:
                er.append("Los devanados no caben: faltan %.2f mm de altura." % -libre)
    devs = []
    z = e_inf + m_inf
    for i, (dv, g, p, fn) in enumerate(zip(devs_in, geo, pasos, fines)):
        d, rg, uc, F = g
        dirn, s0, sN, cf, ci = fn
        n = sN / cont.L
        z0 = z + p / 2
        z1 = z0 + n * p
        dd = dict(i=i, n=n, n_ped=dv["vueltas"], dirn=dirn, d=d, rg=rg, uc=uc, F=F, p=p, s0=s0, sN=sN,
                  z0=z0, z1=z1, ei=z, es=z1 + p / 2, cara_ini=ci, cara_fin=cf,
                  bi=dv["bridas_inicio"], bf=dv["bridas_fin"])
        if F <= 0:
            er.append("Devanado %d: la C queda sin material." % (i + 1))
        devs.append(dd)
        z = dd["es"] + (seps[i] if i < len(devs_in) - 1 else 0)
    # pestañas
    pestanas = []
    if c["pestana_inf"]:
        pestanas.append((0.0, e_p))
    if c["pestana_sup"]:
        pestanas.append((H - e_p, H))
    if c["pestana_entre"]:
        for d1, d2 in zip(devs[:-1], devs[1:]):
            if d2["ei"] - d1["es"] < e_p + 0.4:
                av.append("No cabe la pestaña entre los devanados %d y %d." % (d1["i"] + 1, d2["i"] + 1))
                continue
            zm = 0.5 * (d1["es"] + d2["ei"])
            pestanas.append((zm - e_p / 2, zm + e_p / 2))
    # ranuras de brida
    w_vent = c["brida_ancho"] + 2 * c["brida_holgura"]
    h_vent = c["brida_espesor"] + 2 * c["brida_holgura"]
    z_lo, z_hi = e_inf, H - e_sup
    ventanas = []
    for dd in devs:
        if not (dd["bi"] or dd["bf"]):
            continue
        off = min(0.4 * dd["d"], dd["p"] - dd["rg"] - h_vent - 0.3)
        if off < 0:
            av.append("Devanado %d: las ranuras de brida tocan la ranura de la vuelta contigua." % (dd["i"] + 1))
            off = 0.01      # no 0: el borde de la ranura caería justo en el eje del cable
        for tipo, activo in (("ini", dd["bi"]), ("fin", dd["bf"])):
            if not activo:
                continue
            nom = "inicio" if tipo == "ini" else "fin"
            sg = c["brida_dist"] + w_vent / 2 if tipo == "ini" else dd["sN"] - c["brida_dist"] - w_vent / 2
            s = dd["s0"] + dd["dirn"] * sg
            zc = z_guia(cont, dd, sg)
            for sgn in (-1, 1):
                zv = zc + sgn * (off + h_vent / 2)
                if zv - h_vent / 2 < z_lo + 0.3 or zv + h_vent / 2 > z_hi - 0.3:
                    av.append("Devanado %d: solo cabe una ranura de brida de %s." % (dd["i"] + 1, nom))
                    continue
                if any(zv + h_vent / 2 > pa - 0.3 and zv - h_vent / 2 < pb + 0.3 for pa, pb in pestanas):
                    av.append("Devanado %d: una ranura de brida de %s chocaría con una pestaña." % (dd["i"] + 1, nom))
                    continue
                ventanas.append((s, zv, dd["i"], tipo))
    # nervios interiores: desde la pared hasta el núcleo menos la holgura
    if c["nervios"] < 0:
        er.append("El número de nervios por cara no puede ser negativo.")
    elif c["nervios"] > 0 and c["nervio_ancho"] <= 0:
        er.append("El ancho de los nervios debe ser > 0.")
    nuc = Nucleo(c, cont_int, Q, r_int)
    nervios = nuc.nervios(H, er, av)
    return dict(errores=er, avisos=av, cont=cont, cont_int=cont_int, devs=devs, eps=eps, r_int=r_int,
                ventanas=ventanas, w_vent=w_vent, h_vent=h_vent, pestanas=pestanas, altura=H, margen_inf=m_inf,
                margen_sup=m_sup, nervios=nervios, nucleo=nuc.usado, forma=c["forma"])


def _chaflan(c, h, H):
    # chaflán como mucho 0,8*h: su plano no debe pasar por la arista de la pared
    ch = min(c["nervio_chaflan"], 0.8 * h, 0.45 * H)
    return ch if ch >= 0.01 else 0.0


class Nucleo:
    """Núcleo para los nervios y posición de estos (réplica de carrete.modelo.Nucleo)."""

    def __init__(self, c, cont_int, Q, r_int):
        self.c, self.ci, self.Q, self.r = c, cont_int, Q, r_int
        f = c["forma"]
        if f == "rectangular":
            W, D, self.cabe = nucleo_usado(c, r_int)
            self.usado = (W, D)
            self.dado = c["nucleo_ancho"] > 0 or c["nucleo_fondo"] > 0
        elif f == "poligonal":
            n = len(Q)
            self.nr = normales_poligono(Q)
            self.beta = [(_ang(*self.nr[k]) - _ang(*self.nr[k - 1])) % (2 * math.pi) for k in range(n)]
            self.dins = 2 * min(Q[k][0] * self.nr[k][0] + Q[k][1] * self.nr[k][1] for k in range(n))
            self.dmin = max(r_int * (1 - math.cos(b / 2)) for b in self.beta)
            self.dado = c["nucleo_ancho"] > 0
            dn = c["nucleo_ancho"] if self.dado else self.dins - 2 * self.dmin
            self.delta = (self.dins - dn) / 2
            self.cabe = self.delta >= self.dmin - 1e-9 and dn > 0
            self.usado = (dn, dn)
        else:
            A = c["diam_int"] / 2
            B = c["diam_int_y"] / 2 if c["diam_int_y"] > 0 else A
            self.dado = c["nucleo_ancho"] > 0
            dn = c["nucleo_ancho"] if self.dado else 2 * min(A, B)
            self.cabe = dn <= 2 * min(A, B) + 1e-9
            self.usado = (dn, dn)

    def nervios(self, H, er, av):
        """-> [(cara, px, py, nx, ny, alto, chaflán)]: (px, py) base del nervio en la cara interior"""
        c, nn = self.c, self.c["nervios"]
        out = []
        if self.dado and not self.cabe:
            er.append("El núcleo %.2f mm no cabe en el interior." % self.usado[0])
        if nn <= 0 or c["nervio_ancho"] <= 0 or not self.cabe:
            return out
        if c["forma"] == "rectangular":
            A, B, r_int = c["ancho_int"] / 2, c["fondo_int"] / 2, self.r
            Wn, Dn = self.usado
            for eje, caras_, hueco, Lf in (("X", (("+X", 1, 0), ("-X", -1, 0)), A - Wn / 2, 2 * (B - r_int)),
                                          ("Y", (("+Y", 0, 1), ("-Y", 0, -1)), B - Dn / 2, 2 * (A - r_int))):
                if nn * c["nervio_ancho"] > Lf + 1e-9:
                    er.append("Los nervios no caben en las caras ±%s." % eje)
                    continue
                h = hueco - c["nervio_holgura"]
                if h < 0.05:
                    av.append("El núcleo ya llena el interior en %s: sin nervios en las caras ±%s." % (eje, eje))
                    continue
                ch = _chaflan(c, h, H)
                for cara, nx, ny in caras_:
                    mitad = A if nx else B
                    for k in range(nn):
                        tt = Lf * ((k + 0.5) / nn - 0.5)
                        out.append((cara, nx * mitad - tt * ny, ny * mitad + tt * nx, float(nx), float(ny), h, ch))
        elif c["forma"] == "poligonal":
            Q, n, r_int = self.Q, len(self.Q), self.r
            h = self.delta - c["nervio_holgura"]
            if h < 0.05:
                av.append("El núcleo ya llena el interior: sin nervios.")
                return out
            ch = _chaflan(c, h, H)
            for k in range(n):
                k1 = (k + 1) % n
                nx, ny = self.nr[k]
                tx, ty = -ny, nx
                t0 = r_int * math.tan(self.beta[k] / 2)
                t1 = r_int * math.tan(self.beta[k1] / 2)
                Lf = math.hypot(Q[k1][0] - Q[k][0], Q[k1][1] - Q[k][1]) - t0 - t1
                if nn * c["nervio_ancho"] > Lf + 1e-9:
                    er.append("Los nervios no caben en la cara %d." % (k + 1))
                    continue
                mx, my = Q[k][0] + (t0 + Lf / 2) * tx, Q[k][1] + (t0 + Lf / 2) * ty
                for j in range(nn):
                    tt = Lf * ((j + 0.5) / nn - 0.5)
                    out.append((str(k + 1), mx + tt * tx, my + tt * ty, nx, ny, h, ch))
        else:
            ci = self.ci
            rc = self.usado[0] / 2
            if nn * c["nervio_ancho"] > min(ci.L, 2 * math.pi * rc) + 1e-9:
                er.append("Los nervios no caben alrededor del núcleo.")
                return out
            for k in range(nn):
                px, py, nx, ny, tx, ty = ci.evaluar(ci.L * k / nn)
                q = px * nx + py * ny
                hueco = q - math.sqrt(max(q * q - (px * px + py * py) + rc * rc, 0.0))
                h = hueco - c["nervio_holgura"]
                if h < 0.05:
                    if "El núcleo ya llena el interior: sin nervios." not in av:
                        av.append("El núcleo ya llena el interior: sin nervios.")
                    continue
                out.append((str(k + 1), px, py, nx, ny, h, _chaflan(c, h, H)))
        return out


def nucleo_usado(c, r_int):
    """Núcleo rectangular (X, Y) para los nervios: el dado o, donde es 0, el mayor que cabe con
    esquinas vivas (réplica de carrete.modelo.nucleo_usado). -> (W, D, cabe)"""
    A, B, r = c["ancho_int"] / 2, c["fondo_int"] / 2, r_int
    W, D = c["nucleo_ancho"], c["nucleo_fondo"]

    def otro(m, Am, Bo):
        e = max(0.0, m - (Am - r))
        return Bo - r + math.sqrt(max(r * r - e * e, 0.0))

    if W <= 0 and D <= 0:
        k = r * (1 - 1 / math.sqrt(2))
        return 2 * (A - k), 2 * (B - k), True
    if D <= 0:
        return (W, 2 * otro(W / 2, A, B), True) if W / 2 <= A + 1e-9 else (W, 0.0, False)
    if W <= 0:
        return (2 * otro(D / 2, B, A), D, True) if D / 2 <= B + 1e-9 else (0.0, D, False)
    ex, ey = max(0.0, W / 2 - (A - r)), max(0.0, D / 2 - (B - r))
    return W, D, W / 2 <= A + 1e-9 and D / 2 <= B + 1e-9 and ex * ex + ey * ey <= r * r + 1e-9


def puntos_guia(cont, dd, sa, sb):
    """Puntos de corte de la guía en sigma (recorrido desde s0 en el sentido del devanado):
    extremos, 0 y sN, y los cambios recta/esquina del contorno dentro de [0, sN] (fuera de ese
    tramo la guía es recta)."""
    bp = {round(sa, 9), round(sb, 9)}
    for f in (0.0, dd["sN"]):
        if sa < f < sb:
            bp.add(round(f, 9))
    L = cont.L
    m0, m1 = int(math.floor(sa / L)) - 1, int(math.ceil(sb / L)) + 1
    for p in cont.pz:
        base = (dd["dirn"] * (p[1] - dd["s0"])) % L
        for m in range(m0, m1 + 1):
            sg = base + m * L
            if max(sa, 0.0) + 1e-4 < sg < min(sb, dd["sN"]) - 1e-4:
                bp.add(round(sg, 9))
    bp = sorted(bp)
    out = [bp[0]]
    for v in bp[1:]:
        if v - out[-1] > 1e-4:
            out.append(v)
    return out


def z_guia(cont, dd, sig):
    """z del eje del cable: pendiente constante a lo largo de la propia guía (situada a uc de la
    pared), z lineal en su longitud de arco -> guía tangente-continua, paso exacto por vuelta.
    Fuera de [0, sN] la guía sigue recta con la misma pendiente."""
    u = dd["uc"]
    sc = min(max(sig, 0.0), dd["sN"])
    lam = sc + u * dd["dirn"] * (cont.giro_acum(dd["s0"] + dd["dirn"] * sc) - cont.giro_acum(dd["s0"]))
    return dd["z0"] + dd["p"] * (lam + sig - sc) / (cont.L + 2 * math.pi * u)


def marco(cont, dd, sig):
    """Punto de la pared, normal exterior y tangente de avance de la guía en sig
    (fuera de [0, sN] se prolonga recta por la tangente). -> (px, py, nx, ny, tx, ty)"""
    sc = min(max(sig, 0.0), dd["sN"])
    px, py, nx, ny, tx, ty = cont.evaluar(dd["s0"] + dd["dirn"] * sc)
    tx, ty = dd["dirn"] * tx, dd["dirn"] * ty
    return (px + (sig - sc) * tx, py + (sig - sc) * ty, nx, ny, tx, ty)


def punto_guia(cont, dd, sig, u, zoff=0.0):
    px, py, nx, ny, tx, ty = marco(cont, dd, sig)
    return (px + u * nx, py + u * ny, z_guia(cont, dd, sig) + zoff)


def nurbs_guia(cont, dd, u, sa, sb, zoff=0.0):
    """Guía entre sigma = sa y sb como UNA NURBS cúbica C1 (puntos de control, nudos).
    Tramos de Bézier con interpolación de Hermite (posición y tangente unitaria exactas en los
    extremos), parametrizados por longitud de arco: rectas exactas y arcos de hélice de
    <= 11.25° (error < 0,001 mm). Como la guía tiene pendiente constante es tangente-continua y
    la curva resultante es C1, que es lo que necesita el barrido de Fusion."""
    Lu = cont.L + 2 * math.pi * dd["uc"]
    pend = dd["p"] / Lu
    ks = math.sqrt(1 + pend * pend)
    tramos = []
    bp = puntos_guia(cont, dd, sa, sb)
    for s1, s2 in zip(bp[:-1], bp[1:]):
        recto = s2 <= 1e-9 or s1 >= dd["sN"] - 1e-9
        k = cont.idx(dd["s0"] + dd["dirn"] * 0.5 * (s1 + s2))
        if recto or cont.pz[k][0] == "L":
            tramos.append((s1, s2, 0.0))
        else:
            r = cont.pz[k][5]
            m = max(1, int(math.ceil(abs(s2 - s1) / r / (math.pi / 16) - 1e-9)))
            for j in range(m):
                tramos.append((s1 + (s2 - s1) * j / m, s1 + (s2 - s1) * (j + 1) / m, (r + u) / r))
    cps, kn, t = [], [0.0] * 4, 0.0

    def tangente(sg):
        tx, ty = marco(cont, dd, sg)[4:]
        return (tx / ks, ty / ks, pend / ks)

    for n, (s1, s2, fac) in enumerate(tramos):
        p0, p3 = punto_guia(cont, dd, s1, u, zoff), punto_guia(cont, dd, s2, u, zoff)
        t0, t3 = tangente(s1), tangente(s2)
        h = (s2 - s1) * (fac if fac else 1.0) * ks          # longitud 3D del tramo
        if n == 0:
            cps.append(p0)
        cps.append(tuple(p0[q] + h / 3 * t0[q] for q in range(3)))
        cps.append(tuple(p3[q] - h / 3 * t3[q] for q in range(3)))
        cps.append(p3)
        t += h
        kn += [t] * (3 if n < len(tramos) - 1 else 4)
    return cps, kn


def resumen(c, lay, t=None):
    lin = []
    if t is not None:
        lin.append("Carrete generado en %.1f s" % t)
    lin.append("Altura %.3f mm, margen inferior %.3f, superior %.3f (se calcula: %s)"
               % (lay["altura"], lay["margen_inf"], lay["margen_sup"], c["cota_calculada"]))
    if lay["nervios"]:
        lin.append("%d nervios interiores (núcleo %.2f x %.2f mm)" % ((len(lay["nervios"]),) + lay["nucleo"]))
    for dd in lay["devs"]:
        lin.append("Devanado %d: %.2f vueltas %s (pedidas %g), entra por %s y sale por %s, paso %.3f mm, "
                   "pared entre ranuras %.3f mm"
                   % (dd["i"] + 1, dd["n"], "D" if dd["dirn"] > 0 else "I", dd["n_ped"], dd["cara_ini"],
                      dd["cara_fin"], dd["p"], dd["p"] - 2 * dd["rg"]))
    lin += lay["avisos"]
    return "\n".join(lin)


# ============================================ FUSION =============================================
MM = 0.1   # la API de Fusion trabaja en cm


def P3(x, y, z=0.0):
    return adsk.core.Point3D.create(x * MM, y * MM, z * MM)


def VI(mm):
    return adsk.core.ValueInput.createByReal(mm * MM)


class Constructor:
    def __init__(self, design, c, lay):
        self.c, self.lay = c, lay
        self.root = design.rootComponent
        self.F = self.root.features
        self.cont = lay["cont"]
        self.sk_ptos = self.root.sketches.add(self.root.xYConstructionPlane)
        self.sk_ptos.name = "Puntos"

    # ---- bocetos -------------------------------------------------------------------------
    def contorno(self, sk, u, z):
        """Contorno de la pared desplazado u (arcos tangentes unidos por rectas; un radio que
        queda <= 0 es un vértice vivo) a la altura z."""
        m2s = lambda x, y: sk.modelToSketchSpace(P3(x, y, z))
        pts = sk.sketchPoints
        lines, arcs = sk.sketchCurves.sketchLines, sk.sketchCurves.sketchArcs
        seq = []        # por arco: (inicio, medio o None si es un vértice vivo, fin)
        for cx, cy, r, p0, bb in arcos_desplazados(self.lay["cont"].arcos, u):
            if r < 1e-4:
                seq.append(((cx, cy), None, (cx, cy)))
            else:
                seq.append(tuple((cx + r * math.cos(p0 + f * bb), cy + r * math.sin(p0 + f * bb))
                                 for f in (0.0, 0.5, 1.0)))
        n = len(seq)
        ini = [pts.add(m2s(*q[0])) for q in seq]
        fin = []
        for k, q in enumerate(seq):
            sig = seq[(k + 1) % n][0]
            if q[1] is None:
                fin.append(ini[k])
            elif math.hypot(q[2][0] - sig[0], q[2][1] - sig[1]) < 1e-6:     # recta de longitud nula
                fin.append(ini[(k + 1) % n])
            else:
                fin.append(pts.add(m2s(*q[2])))
        for k, q in enumerate(seq):
            if q[1] is not None:
                arcs.addByThreePoints(ini[k], m2s(*q[1]), fin[k])
            if fin[k] is not ini[(k + 1) % n]:
                lines.addByTwoPoints(fin[k], ini[(k + 1) % n])

    def perfil_mayor(self, sk, nlazos=None):
        best = None
        for k in range(sk.profiles.count):
            pr = sk.profiles.item(k)
            if nlazos is not None and pr.profileLoops.count != nlazos:
                continue
            ar = pr.areaProperties().area
            if best is None or ar > best[0]:
                best = (ar, pr)
        return best[1]

    def plano_vertical(self, x, y, z, hx, hy, nombre):
        """Plano vertical que contiene el punto (x, y, z), la dirección (hx, hy, 0) y Z."""
        pts = self.sk_ptos.sketchPoints
        p1 = pts.add(P3(x, y, z))
        p2 = pts.add(P3(x + 5 * hx, y + 5 * hy, z))
        p3 = pts.add(P3(x, y, z + 5))
        pi = self.root.constructionPlanes.createInput()
        pi.setByThreePoints(p1, p2, p3)
        pl = self.root.constructionPlanes.add(pi)
        pl.name = nombre
        pl.isLightBulbOn = False
        return pl

    def plano_horizontal(self, z, nombre):
        pi = self.root.constructionPlanes.createInput()
        pi.setByOffset(self.root.xYConstructionPlane, VI(z))
        pl = self.root.constructionPlanes.add(pi)
        pl.name = nombre
        pl.isLightBulbOn = False
        return pl

    def anillo(self, z, h, u_in, u_out, nombre):
        """Cuerpo nuevo: prisma entre los contornos desplazados u_in y u_out de la
        cara exterior de la pared, de z a z + h."""
        sk = self.root.sketches.add(self.plano_horizontal(z, "Base" + nombre))
        sk.name = nombre
        self.contorno(sk, u_out, z)
        self.contorno(sk, u_in, z)
        e = self.F.extrudeFeatures.addSimple(self.perfil_mayor(sk, 2), VI(h),
                                             adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
        e.name = nombre
        cuerpo = e.bodies.item(0)
        cuerpo.name = nombre
        return cuerpo

    def unir(self, destino, cuerpo, nombre):
        col = adsk.core.ObjectCollection.create()
        col.add(cuerpo)
        ci = self.F.combineFeatures.createInput(destino, col)
        ci.operation = adsk.fusion.FeatureOperations.JoinFeatureOperation
        self.F.combineFeatures.add(ci).name = nombre

    def poligono(self, sk, pts3):
        sp = [sk.sketchPoints.add(sk.modelToSketchSpace(P3(*p))) for p in pts3]
        for k in range(len(sp)):
            sk.sketchCurves.sketchLines.addByTwoPoints(sp[k], sp[(k + 1) % len(sp)])
        return sk.profiles.item(0)

    # ---- guía ----------------------------------------------------------------------------
    def curva_guia(self, sk, dd, sa, sb, zoff=0.0, invertir=False):
        """Curva (spline fija) de la guía entre sigma = sa y sb y su Path para el barrido.
        invertir=True: la curva empieza en sb (el perfil se coloca en sb)."""
        cps, kn = nurbs_guia(self.cont, dd, dd["uc"], sa, sb, zoff)
        if invertir:
            cps = cps[::-1]
            kn = [kn[-1] - v for v in kn[::-1]]
        nb = adsk.core.NurbsCurve3D.createNonRational([P3(*q) for q in cps], 3, [v * MM for v in kn], False)
        cur = sk.sketchCurves.sketchFixedSplines.addByNurbsCurve(nb)
        return self.F.createPath(cur, False)

    def barrido_corte(self, perfil, camino, cuerpo, nombre, rail=None):
        si = self.F.sweepFeatures.createInput(perfil, camino, adsk.fusion.FeatureOperations.CutFeatureOperation)
        si.orientation = adsk.fusion.SweepOrientationTypes.PerpendicularOrientationType
        if rail is not None:
            si.guideRail = rail
            si.profileScaling = adsk.fusion.SweepProfileScalingOptions.SweepProfileNoScalingOption
        si.participantBodies = [cuerpo]
        f = self.F.sweepFeatures.add(si)
        f.name = nombre
        return f

    # ---- pieza ---------------------------------------------------------------------------
    def construir(self, log=print):
        c, lay, cont, F = self.c, self.lay, self.cont, self.F
        root = self.root
        L = cont.L
        NEW = adsk.fusion.FeatureOperations.NewBodyFeatureOperation

        # pared
        sk = root.sketches.add(root.xYConstructionPlane)
        sk.name = "Pared"
        self.contorno(sk, 0.0, 0.0)
        self.contorno(sk, -c["pared"], 0.0)
        ext = F.extrudeFeatures.addSimple(self.perfil_mayor(sk, 2), VI(lay["altura"]), NEW)
        ext.name = "Pared"
        pared = ext.bodies.item(0)
        pared.name = "Carrete"
        log("pared")

        helic = str(c["extremos"]).lower().startswith("h")
        for dd in lay["devs"]:
            i = dd["i"] + 1
            sN = dd["sN"]
            if helic:
                dz, dsig = 0.01, min(0.5, 0.01 * L)
            else:
                dz = dsig = 0.0
            ext_s = ext_ranura(c, cont, dd)
            dl = min(0.05, 0.01 * dd["p"])

            # banda (prisma anular)
            banda = self.anillo(dd["ei"] - dz, dd["es"] - dd["ei"] + 2 * dz, -lay["eps"], dd["F"], "Banda%d" % i)

            # guía en el centro de la ranura (u = uc)
            sg = root.sketches.add(root.xYConstructionPlane)
            sg.name = "Guia%d" % i
            u = dd["uc"]

            # ranura: circunferencia en el plano vertical normal a la guía, barrida; se prolonga
            # recta por la tangente en los dos extremos
            x, y, zz = punto_guia(cont, dd, -ext_s, u)
            px, py, nx, ny, tx, ty = marco(cont, dd, -ext_s)
            pl = self.plano_vertical(x, y, zz, nx, ny, "PerfilRanura%d" % i)
            sk = root.sketches.add(pl)
            sk.name = "PerfilRanura%d" % i
            sk.sketchCurves.sketchCircles.addByCenterRadius(sk.modelToSketchSpace(P3(x, y, zz)), dd["rg"] * MM)
            self.barrido_corte(sk.profiles.item(0), self.curva_guia(sg, dd, -ext_s, sN + ext_s), banda, "Ranura%d" % i)
            log("ranura %d" % i)

            # extremos helicoidales: cuñas de media vuelta (rectángulo barrido con raíl = guía + 10 mm en Z)
            if helic:
                hw = dd["p"] + 1.5
                ua, ub = -lay["eps"] - 0.3, dd["F"] + 0.3
                sr = root.sketches.add(root.xYConstructionPlane)
                sr.name = "Rail%d" % i
                # Fusion deja la tapa final de un barrido perpendicular a la trayectoria (no
                # vertical): el perfil se pone siempre en el extremo que forma el escalón de la
                # banda (sigma = L abajo, sN - L arriba) y las dos medias cuñas se solapan un poco.
                sol = min(2.0, 0.1 * L)
                tramos = [(-dsig, 0.5 * L + sol, -1, False), (0.5 * L, L, -1, True),
                          (sN - L, sN - 0.5 * L + sol, 1, False), (sN - 0.5 * L, sN + dsig, 1, False)]
                for k, (s1, s2, lado, inv) in enumerate(tramos):
                    if lado < 0:
                        za, zb = -dd["p"] / 2 + dl - hw, -dd["p"] / 2 + dl
                    else:
                        za, zb = dd["p"] / 2 - dl, dd["p"] / 2 - dl + hw
                    sp = s2 if inv else s1
                    x, y, zz = punto_guia(cont, dd, sp, u)
                    px, py, nx, ny, tx, ty = marco(cont, dd, sp)
                    nom = "Cuna%s%d_%d" % ("Inf" if lado < 0 else "Sup", k % 2 + 1, i)
                    pl = self.plano_vertical(x, y, zz, nx, ny, nom)
                    sk = root.sketches.add(pl)
                    sk.name = nom
                    esq = [(ua - u, za), (ub - u, za), (ub - u, zb), (ua - u, zb)]
                    perfil = self.poligono(sk, [(x + h * nx, y + h * ny, zz + v) for h, v in esq])
                    self.barrido_corte(perfil, self.curva_guia(sg, dd, s1, s2, invertir=inv), banda, nom,
                                       self.curva_guia(sr, dd, s1, s2, zoff=10.0, invertir=inv))
                log("cuñas %d" % i)

            # unir la banda a la pared
            self.unir(pared, banda, "Union%d" % i)

        # pestañas horizontales
        for k, (za, zb) in enumerate(lay["pestanas"]):
            cuerpo = self.anillo(za, zb - za, -lay["eps"], c["pestana_vuelo"], "Pestana%d" % (k + 1))
            self.unir(pared, cuerpo, "UnionPestana%d" % (k + 1))

        # nervios interiores: perfil en el plano vertical que contiene la normal de la cara y Z,
        # con chaflanes de entrada; extrusión simétrica a lo ancho unida a la pared. Arranca
        # dentro de la pared (pared / 2) para unirse a ella.
        H, ein = lay["altura"], 0.5 * c["pared"]
        for k, (cara, x, y, nx, ny, h, ch) in enumerate(lay["nervios"]):
            if ch > 1e-6:
                loc = [(ein, 0.0), (-(h - ch), 0.0), (-h, ch), (-h, H - ch), (-(h - ch), H), (ein, H)]
            else:
                loc = [(ein, 0.0), (-h, 0.0), (-h, H), (ein, H)]
            nom = "Nervio%d" % (k + 1)
            pl = self.plano_vertical(x, y, 0.0, nx, ny, nom)
            sk = root.sketches.add(pl)
            sk.name = nom
            perfil = self.poligono(sk, [(x + hh * nx, y + hh * ny, vv) for hh, vv in loc])
            ei = F.extrudeFeatures.createInput(perfil, adsk.fusion.FeatureOperations.JoinFeatureOperation)
            ei.setSymmetricExtent(VI(c["nervio_ancho"] / 2), False)     # distancia a cada lado
            ei.participantBodies = [pared]
            F.extrudeFeatures.add(ei).name = nom

        # ranuras de bridas (horizontales, pasantes): simétricas respecto al plano medio de la
        # pared, Fm + 1 mm más allá de cada cara (como el Pocket de CATIA y la malla de Python)
        Fm = max([dd["F"] for dd in lay["devs"]] + [0.0])
        for k, (s, zc, idev, tipo) in enumerate(lay["ventanas"]):
            px, py, nx, ny, tx, ty = cont.evaluar(s)
            x, y = px - 0.5 * c["pared"] * nx, py - 0.5 * c["pared"] * ny
            pl = self.plano_vertical(x, y, zc, tx, ty, "Brida%d" % (k + 1))
            sk = root.sketches.add(pl)
            sk.name = "Brida%d" % (k + 1)
            w2, h2 = lay["w_vent"] / 2, lay["h_vent"] / 2
            perfil = self.poligono(sk, [(x + hh * tx, y + hh * ty, zc + vv)
                                        for hh, vv in ((-w2, -h2), (w2, -h2), (w2, h2), (-w2, h2))])
            ei = F.extrudeFeatures.createInput(perfil, adsk.fusion.FeatureOperations.CutFeatureOperation)
            ei.setSymmetricExtent(VI(Fm + 0.5 * c["pared"] + 1.0), False)     # distancia a cada lado
            ei.participantBodies = [pared]
            F.extrudeFeatures.add(ei).name = "Brida%d" % (k + 1)

        # ocultar construcción
        for k in range(root.sketches.count):
            root.sketches.item(k).isVisible = False
        return pared


def run(context):
    t0 = time.time()
    app = adsk.core.Application.get()
    ui = app.userInterface
    c = leer_parametros()
    lay = calcular(c)
    if lay["errores"]:
        msg = "No se puede construir el carrete:\n" + "\n".join(lay["errores"])
        print(msg)
        if MOSTRAR_MENSAJE:
            ui.messageBox(msg, "Carrete")
        return
    if NUEVO_DOCUMENTO:
        app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    design = adsk.fusion.Design.cast(app.activeProduct)
    design.designType = adsk.fusion.DesignTypes.ParametricDesignType
    Constructor(design, c, lay).construir(log=lambda *a: None)
    app.activeViewport.fit()
    msg = resumen(c, lay, time.time() - t0)
    print(msg)
    if MOSTRAR_MENSAJE:
        ui.messageBox(msg, "Carrete")

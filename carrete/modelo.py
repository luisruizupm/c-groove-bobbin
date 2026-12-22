"""
Modelo paramétrico de carretes con ranura helicoidal en C.

Sistema de coordenadas
----------------------
- Eje del núcleo = Z. El carrete va de z = 0 a z = altura.
- X = dimensión "ancho" interior, Y = dimensión "fondo" interior.
- Ángulos polares en grados, 0° = +X, crecen en sentido antihorario visto desde +Z.

Geometría
---------
- Pared con tres formas (forma):
  * rectangular: interior ancho_int x fondo_int; cara exterior = rectángulo redondeado de radio R.
  * poligonal: interior = polígono regular (lados, entrecaras_int; la cara 1 mira a +X) o el
    polígono convexo de 'vertices'; cara exterior = ese polígono desplazado 'pared' y redondeado
    con radio R. Caras "1", "2"... (también se admiten +X, +Y, -X, -Y: la cara más próxima).
  * redondo: interior circular (diam_int) o elíptico (diam_int, diam_int_y), aproximado por arcos
    tangentes; las caras +X, +Y, -X, -Y son los puntos de normal 0, 90, 180 y 270°.
  El contorno es siempre una cadena convexa de arcos unidos por rectas tangentes (Contorno).
  Cara interior = desplazamiento -pared (radio R - pared, o esquina viva si R <= pared).
- La guía es el eje del cable (a uc de la cara exterior) con pendiente constante a lo largo
  de ella misma: recta en las caras planas y arco de hélice en las esquinas (tangente-continua).
- Cada devanado empieza en el extremo de una cara plana (el cable entra recto, tangente a la
  cara, justo donde termina la esquina) y termina en el extremo de una cara (sale recto por la
  tangente). Fuera del tramo bobinado la guía sigue recta por la tangente.
- Perfil (sección en un plano vertical normal a la pared), coordenadas (u, zeta):
  u = distancia hacia fuera desde la cara exterior de la pared, zeta = z - z_guía.
  * ranura circular de radio rg = d/2 + holgura, centro en u = uc = fondo_c + rg
  * superficie exterior del relleno en u = F = uc + h, h = rg*sin((alfa-180)/2)
    (alfa = ángulo que abraza la C: 180° = semicírculo, >180° = encaje a presión)
  * cada vuelta ocupa zeta en [-p/2, p/2]; las vueltas adyacentes se tocan.
- Banda de un devanado = prisma anular (u en [-eps, F], z en [env_inf, env_sup])
  - cuña helicoidal inferior (1ª vuelta) - cuña superior (última vuelta)
  - tubo de la ranura.   (Con extremos "plano" no se quitan las cuñas y la ranura se prolonga
  recta hasta salir de la banda.)
- Pestañas horizontales opcionales: desplazamiento (offset) del contorno exterior de la pared.
- Ranuras de brida: dos ranuras horizontales pasantes (por encima y por debajo del cable) en la
  cara plana junto al punto por donde el cable entra o sale de la ranura.
- Nervios interiores opcionales: prismas verticales en las caras planas interiores (repartidos
  por el contorno en los redondos) que llegan hasta el núcleo y lo fijan.
- Cadena de cotas en altura: altura = pestaña inf + margen inf + devanados + separaciones +
  margen sup + pestaña sup. 'cota_calculada' dice cuál se deduce de las demás: el paso
  (rellena la altura), la altura total, el margen superior o los dos márgenes (centrado).
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field, asdict
from typing import List, Optional

import numpy as np

from .idioma import t


# --------------------------------------------------------------------------------------
# Parámetros
# --------------------------------------------------------------------------------------
CARAS = ("+X", "+Y", "-X", "-Y")
COTAS = ("paso", "altura", "margen_sup", "margenes")   # valores de Carrete.cota_calculada


def cara_de_angulo(ang):
    """Cara más próxima a un ángulo polar (compatibilidad con 'angulo_inicio')."""
    return CARAS[int(round((float(ang) % 360.0) / 90.0)) % 4]


@dataclass
class Devanado:
    vueltas: float = 10.0
    sentido: str = "D"            # "D" dextrógiro (antihorario visto desde arriba al subir), "I" levógiro
    cara_inicio: str = "-Y"       # cara por la que entra el cable (empieza en su extremo)
    cara_fin: str = "auto"        # cara por la que sale ("auto": la que deja las vueltas más próximas)
    diam_cable: Optional[float] = None   # None -> usa el global
    paso: Optional[float] = None         # se ignora si cota_calculada = "paso"; None -> 2*rg + max(land_min, 1)
    sep_siguiente: Optional[float] = None  # hueco hasta el devanado siguiente; None -> global
    bridas_inicio: bool = True
    bridas_fin: bool = True
    nombre: str = ""


@dataclass
class Carrete:
    # Núcleo / pared
    ancho_int: float = 79.2       # X, dimensión interior libre
    fondo_int: float = 46.5       # Y, dimensión interior libre
    pared: float = 1.0
    radio_ext: float = 4.0        # radio de acuerdo de la cara exterior de la pared (rectangular y poligonal)
    # Forma: "rectangular" (ancho_int x fondo_int), "redondo" (diam_int; elíptico si diam_int_y > 0)
    # o "poligonal" (regular de 'lados' lados y 'entrecaras_int' entre caras, o los 'vertices' dados)
    forma: str = "rectangular"
    diam_int: float = 50.0        # redondo: diámetro interior (en X)
    diam_int_y: float = 0.0       # redondo: diámetro interior en Y (0 = circular; otro valor = elíptico)
    lados: int = 6                # poligonal regular: número de lados (la cara 1 mira a +X)
    entrecaras_int: float = 50.0  # poligonal regular: distancia interior entre caras opuestas (diámetro inscrito)
    vertices: str = ""            # poligonal irregular: "x1 y1; x2 y2; ..." vértices interiores (esquinas vivas,
                                  # polígono convexo); si no está vacío manda sobre lados y entrecaras_int
    altura: float = 90.0
    # Cable / perfil C
    diam_cable: float = 4.6
    holgura: float = 0.2          # holgura radial cable-ranura
    fondo_c: float = 0.5          # material entre el fondo de la ranura y la pared
    angulo_c: float = 180.0       # ángulo que abraza la C (180 = semicírculo)
    land_min: float = 0.6         # pared mínima entre ranuras contiguas
    # Disposición
    # cota que se deduce de las demás: "paso" (el paso rellena la altura), "altura" (altura
    # total), "margen_sup" (margen superior) o "margenes" (los dos márgenes, iguales: centrado).
    # En las tres últimas el paso de cada devanado es dato.
    cota_calculada: str = "paso"
    extremos: str = "helicoidal"  # "helicoidal" | "plano"
    margen_inf: float = 7.0
    margen_sup: float = 7.0
    sep_devanados: float = 8.0
    # Bridas: ranuras horizontales pasantes por encima y por debajo del cable, en la cara plana
    # junto al punto por donde el cable entra (o sale) de la ranura
    brida_ancho: float = 4.6      # ancho de la brida (la ranura lo lleva en horizontal)
    brida_espesor: float = 1.1    # espesor de la brida (alto de la ranura)
    brida_holgura: float = 0.2    # holgura por lado
    brida_dist: float = 1.0       # distancia desde el extremo de la cara (entrada del cable) a la ranura
    # Pestañas horizontales (desplazamiento del contorno exterior de la pared)
    pestana_inf: bool = False
    pestana_sup: bool = False
    pestana_entre: bool = False   # una pestaña centrada en cada hueco entre devanados
    pestana_vuelo: float = 4.0    # cuánto sobresale de la cara exterior de la pared
    pestana_espesor: float = 1.0
    # Nervios interiores: prismas verticales en las caras planas interiores que tocan el núcleo
    nervios: int = 0              # nervios por cara (0 = ninguno), repartidos a lo largo de la cara;
                                  # en los redondos, nervios en total repartidos por el contorno
    nervio_ancho: float = 2.0
    nucleo_ancho: float = 0.0     # núcleo en X (rectangular), su diámetro (redondo) o entre caras
                                  # (poligonal, núcleo de la misma forma); 0 = el mayor que cabe
    nucleo_fondo: float = 0.0     # núcleo en Y (solo rectangular); 0 = el mayor que cabe
    nervio_holgura: float = 0.1   # holgura nervio-núcleo (negativa = apriete)
    nervio_chaflan: float = 0.5   # chaflán de entrada a 45° arriba y abajo
    # Resolución de malla (solo STL)
    res_angulo: float = 5.0       # grados por segmento en las esquinas
    res_circulo: int = 40         # segmentos de la circunferencia de la ranura
    devanados: List[Devanado] = field(default_factory=lambda: [Devanado(vueltas=11)])

    # ---------------- E/S ----------------
    def to_dict(self):
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "Carrete":
        d = dict(d)
        devs = []
        for x in d.pop("devanados", []):
            x = dict(x)
            if "cara_inicio" not in x and "angulo_inicio" in x:      # archivos antiguos
                x["cara_inicio"] = cara_de_angulo(x["angulo_inicio"])
            devs.append(Devanado(**{k: v for k, v in x.items() if k in Devanado.__dataclass_fields__}))
        if "cota_calculada" not in d and "modo_paso" in d:                # archivos antiguos
            d["cota_calculada"] = "paso" if d["modo_paso"] == "auto" else "margen_sup"
        known = {f for f in Carrete.__dataclass_fields__}
        c = Carrete(**{k: v for k, v in d.items() if k in known})
        c.nervios = int(c.nervios)
        c.lados = int(c.lados)
        c.devanados = devs or [Devanado()]
        return c

    def guardar(self, ruta):
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2, ensure_ascii=False)

    @staticmethod
    def cargar(ruta) -> "Carrete":
        with open(ruta, "r", encoding="utf-8") as f:
            return Carrete.from_dict(json.load(f))


# --------------------------------------------------------------------------------------
# Contorno: arcos de circunferencia unidos por rectas tangentes, parametrizado por longitud de arco
# --------------------------------------------------------------------------------------
FORMAS = ("rectangular", "redondo", "poligonal")
ARCOS_CUADRANTE = 6        # arcos por cuadrante con que se aproxima una elipse


def _ang(x, y):
    return math.atan2(y, x)


class Contorno:
    """Contorno convexo cerrado recorrido en sentido antihorario: arcos de circunferencia
    unidos por rectas tangentes. Sirve para el rectángulo y el polígono redondeados (un arco por
    vértice), el círculo (4 arcos) y la elipse (aproximada por 4*ARCOS_CUADRANTE arcos).

    arcos: [(cx, cy, r, phi0, beta)]: el arco k gira la normal exterior de phi0 a phi0 + beta
    (radianes, beta > 0). r = 0 es un vértice vivo (solo en contornos interiores). La recta que
    precede al arco k es la cara de etiqueta caras[k] (de longitud nula en los redondos).
    s = 0 en el punto medio de la cara 0 (la que precede al arco 0); en los redondos (caras
    puntuales, redondo=True) la "cara" es el punto de normal 0°, 90°, 180°, 270°.
    """

    def __init__(self, arcos, caras=None, res_angulo: float = 5.0, redondo: bool = False):
        self.arcos = [tuple(float(v) for v in a) for a in arcos]
        self.redondo = redondo
        n = len(self.arcos)
        ini = [np.array([cx + r * math.cos(p0), cy + r * math.sin(p0)]) for cx, cy, r, p0, b in self.arcos]
        fin = [np.array([cx + r * math.cos(p0 + b), cy + r * math.sin(p0 + b)]) for cx, cy, r, p0, b in self.arcos]
        pz = []  # ("L", s0, long, p0, t, n) | ("A", s0, long, centro, phi0, r)
        s = 0.0

        def recta(pa, pb):
            nonlocal s
            ln = float(np.hypot(*(pb - pa)))
            if ln > 1e-9:
                t_ = (pb - pa) / ln
                pz.append(("L", s, ln, pa.copy(), t_, np.array([t_[1], -t_[0]])))
                s += ln
            return ln

        tramos = [None] * n                         # (sa, sb) de la recta que precede a cada arco
        medio = 0.5 * (fin[n - 1] + ini[0])
        l0 = recta(medio, ini[0])
        tramos[0] = (-l0, l0)
        for k, (cx, cy, r, p0, b) in enumerate(self.arcos):
            ln = r * b
            if ln > 1e-12:
                pz.append(("A", s, ln, np.array([cx, cy]), p0, r))
                s += ln
            if k < n - 1:
                sa = s
                recta(fin[k], ini[k + 1])
                tramos[k + 1] = (sa, s)
        recta(fin[n - 1], medio)
        self.piezas = pz
        self.L = s
        self._s0 = np.array([p[1] for p in pz])
        if redondo:                                 # "caras" puntuales en las normales 0, 90, 180, 270°
            caras = list(CARAS)
            tramos = [(self.s_de_normal(0.5 * math.pi * k),) * 2 for k in range(4)]
        etiquetas = caras or [str(k + 1) for k in range(n)]
        self.normales = {} if redondo else dict(zip(etiquetas, [a[3] for a in self.arcos]))
        self.caras = dict(zip(etiquetas, tramos))
        rs = [a[2] for a in self.arcos if a[2] > 0]
        self.Rmin, self.Rmax = (min(rs), max(rs)) if rs else (0.0, 0.0)
        nudos = []
        for p in pz:
            if p[0] == "L":
                nudos.append(p[1])
            else:
                n_arc = max(2, int(math.ceil(math.degrees(p[2] / p[5]) / max(res_angulo, 0.5))))
                nudos.extend(p[1] + p[2] * np.arange(n_arc) / n_arc)
        self.nudos = np.array(nudos)

    def s_de_normal(self, theta: float) -> float:
        """s del punto cuya normal exterior forma el ángulo theta (0 <= theta < 2*pi) con +X,
        en un contorno que empieza con normal 0 (los redondos)."""
        for p in self.piezas:
            if p[0] == "A":
                d = (theta - p[4]) % (2 * math.pi)
                if d <= p[2] / p[5] + 1e-12:
                    return p[1] + d * p[5]
        return 0.0

    def evaluar(self, s):
        """s: array -> (P (n,2), N (n,2), T (n,2))"""
        s = np.mod(np.atleast_1d(np.asarray(s, float)), self.L)
        idx = np.clip(np.searchsorted(self._s0, s, side="right") - 1, 0, len(self.piezas) - 1)
        P = np.empty((len(s), 2)); N = np.empty((len(s), 2)); T = np.empty((len(s), 2))
        for k, p in enumerate(self.piezas):
            m = idx == k
            if not m.any():
                continue
            ds = s[m] - p[1]
            if p[0] == "L":
                P[m] = p[3] + ds[:, None] * p[4]
                N[m] = p[5]
                T[m] = p[4]
            else:
                phi = p[4] + ds / p[5]
                c, sn = np.cos(phi), np.sin(phi)
                N[m] = np.stack([c, sn], 1)
                T[m] = np.stack([-sn, c], 1)
                P[m] = p[3] + p[5] * N[m]
        return P, N, T

    def perimetro_offset(self, u: float) -> float:
        """Longitud del contorno desplazado u hacia fuera (u > -Rmin)."""
        return self.L + 2 * math.pi * u

    def giro_acum(self, s):
        """Ángulo girado por la normal (en las esquinas / arcos) entre s = 0 y s (cualquier s
        real, se extiende periódicamente: cada vuelta suma 2*pi)."""
        s = np.asarray(s, float)
        m = np.floor(s / self.L)
        r = s - m * self.L
        acc = np.zeros_like(r)
        for p in self.piezas:
            if p[0] == "A":
                acc = acc + np.clip(r - p[1], 0.0, p[2]) / p[5]
        return m * 2 * math.pi + acc

    def z_guia(self, s0: float, dirn: int, z0: float, paso: float, u: float, sig):
        """z del eje del cable (guía a la distancia u de la cara exterior) para el recorrido sig.
        Pendiente constante a lo largo de la propia guía: z lineal en su longitud de arco
        lambda = sig + u * (ángulo girado en las esquinas). Así la guía es tangente-continua
        (G1) en las transiciones recta/esquina y cada vuelta sube exactamente 'paso'."""
        sig = np.asarray(sig, float)
        lam = sig + u * dirn * (self.giro_acum(s0 + dirn * sig) - self.giro_acum(s0))
        return z0 + paso * lam / self.perimetro_offset(u)

    def tramo_cara(self, cara: str):
        """(sa, sb): tramo recto de una cara en s (sentido antihorario). sa < 0 en la cara 1
        (+X en el rectángulo). En los redondos sa = sb (punto de normal 0, 90, 180 o 270°)."""
        return self.caras[cara]

    def marco_guia(self, s0, dirn, z0, paso, u, sN, sig):
        """Para cada sig: punto de la pared P (n,2), normal N (n,2), tangente de avance T (n,2) y
        z del eje del cable. En [0, sN] la guía sigue el contorno (z_guia); fuera continúa RECTA
        por la tangente (el cable entra y sale tangente al extremo de una cara plana)."""
        sig = np.atleast_1d(np.asarray(sig, float))
        sc = np.clip(sig, 0.0, sN)
        P, N, T = self.evaluar(s0 + dirn * sc)
        T = dirn * T
        dd = sig - sc
        P = P + dd[:, None] * T
        z = self.z_guia(s0, dirn, z0, paso, u, sc) + paso * dd / self.perimetro_offset(u)
        return P, N, T, z

    def angulo_normal(self, s: float) -> float:
        """Ángulo (grados, 0-360) de la normal exterior en s."""
        _, N, _ = self.evaluar(s)
        return math.degrees(math.atan2(N[0, 1], N[0, 0])) % 360.0

    def muestras_sigma(self, s0: float, dirn: int, sa: float, sb: float, tol=1e-4):
        """Valores de sigma en [sa, sb] (sigma = recorrido desde s0 en sentido dirn)
        que incluyen todos los nudos del contorno (cambios recta/arco y subdivisiones)."""
        base = np.mod(dirn * (self.nudos - s0), self.L)
        m0 = math.floor(sa / self.L) - 1
        m1 = math.ceil(sb / self.L) + 1
        todos = (base[None, :] + self.L * np.arange(m0, m1 + 1)[:, None]).ravel()
        sel = todos[(todos > sa + tol) & (todos < sb - tol)]
        return np.unique(np.concatenate([[sa], sel, [sb]]))

    def poligono(self, u: float, fase: float = 0.0):
        """Polígono (n,2) del contorno desplazado u (u > -Rmin) en los nudos.
        fase en [0,1) desplaza los vértices entre nudos consecutivos: usando fases distintas
        para pared, prisma y barridos sus aristas nunca coinciden exactamente (evita
        intersecciones degeneradas en las booleanas y vértices casi duplicados)."""
        s = self.nudos
        if fase:
            s = s + fase * (np.append(s[1:], self.L) - s)
        P, N, _ = self.evaluar(s)
        return P + u * N

    def caja(self, u: float = 0.0):
        """Envolvente (ancho X, fondo Y) del contorno desplazado u."""
        P = self.poligono(u)
        return float(np.ptp(P[:, 0])), float(np.ptp(P[:, 1]))


def arcos_desplazados(arcos, u):
    """Arcos del contorno desplazado u (negativo hacia dentro). Un arco cuyo radio quedaría
    <= 0 se convierte en el vértice vivo donde se cortan las rectas desplazadas."""
    out = []
    for cx, cy, r, p0, b in arcos:
        ru = r + u
        if ru > 1e-9:
            out.append((cx, cy, ru, p0, b))
        else:
            fm = ru / math.cos(b / 2)
            pm = p0 + b / 2
            out.append((cx + fm * math.cos(pm), cy + fm * math.sin(pm), 0.0, p0, b))
    return out


def leer_vertices(txt: str):
    """'x1 y1; x2 y2; ...' (también con comas entre x e y) -> lista [(x, y)]."""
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


def vertices_poligono(c: "Carrete"):
    """Polígono interior de esquinas vivas (antihorario), cara 1 = del vértice 1 al 2.
    Regular: lados iguales, cara 1 centrada en +X. Irregular: c.vertices."""
    if str(c.vertices).strip():
        Q = leer_vertices(c.vertices)
        if len(Q) >= 3:
            area = sum(Q[k][0] * Q[(k + 1) % len(Q)][1] - Q[(k + 1) % len(Q)][0] * Q[k][1] for k in range(len(Q)))
            if area < 0:                    # se ordenan en sentido antihorario sin mover el vértice 1
                Q = [Q[0]] + Q[:0:-1]
        return Q
    n = int(c.lados)
    rc = 0.5 * c.entrecaras_int / math.cos(math.pi / n)
    return [(rc * math.cos(2 * math.pi * k / n - math.pi / n), rc * math.sin(2 * math.pi * k / n - math.pi / n))
            for k in range(n)]


def arcos_poligono(Q, pared, R):
    """Arcos de la cara exterior de un polígono redondeado. Q: polígono interior de esquinas
    vivas (antihorario). La cara exterior es Q desplazado 'pared' con radio de acuerdo R en
    cada vértice: centros = Q desplazado (pared - R). Empieza por el vértice 2 (el arco 0 va
    tras la cara 1). -> (arcos, normales de las caras, longitudes de las caras exteriores)"""
    n = len(Q)
    nr = []
    for k in range(n):
        ex_, ey_ = Q[(k + 1) % n][0] - Q[k][0], Q[(k + 1) % n][1] - Q[k][1]
        ln = math.hypot(ex_, ey_)
        nr.append((ey_ / ln, -ex_ / ln))
    arcos = []
    for k in list(range(1, n)) + [0]:
        na, nb = nr[k - 1], nr[k]
        p0 = _ang(*na)
        beta = (_ang(*nb) - p0) % (2 * math.pi)
        den = 1 + na[0] * nb[0] + na[1] * nb[1]
        f = (pared - R) / den
        arcos.append((Q[k][0] + f * (na[0] + nb[0]), Q[k][1] + f * (na[1] + nb[1]), R, p0, beta))
    return arcos, nr


def arcos_redondo(dx, dy, pared, k=ARCOS_CUADRANTE):
    """Arcos de la cara exterior de un carrete redondo de diámetros interiores dx (X) y dy (Y;
    0 = circular). Círculo: 4 arcos. Elipse: k arcos tangentes por cuadrante cuyos radios son
    los de curvatura de la elipse en el centro de cada tramo, corregidos para pasar exactamente
    por los vértices (a, 0) y (0, b). -> arcos (lista vacía si la elipse es demasiado alargada)"""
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


def geometria(c: "Carrete"):
    """Contorno exterior de la pared según c.forma. -> (arcos, caras, redondo, Q, errores)
    Q = polígono interior de esquinas vivas (rectangular y poligonal) o None."""
    forma = c.forma
    if forma not in FORMAS:
        return None, None, False, None, [t("Forma '{f}' no válida ({lista}).", f=forma, lista=", ".join(FORMAS))]
    if c.pared <= 0:
        return None, None, False, None, [t("El grosor de pared debe ser > 0.")]
    if forma == "redondo":
        if c.diam_int <= 0 or c.diam_int_y < 0:
            return None, None, True, None, [t("El diámetro interior debe ser > 0.")]
        arcos = arcos_redondo(c.diam_int, c.diam_int_y, c.pared)
        if not arcos:
            return None, None, True, None, [t("La elipse es demasiado alargada.")]
        return arcos, list(CARAS), True, None, []
    R = c.radio_ext
    if R <= 0:
        return None, None, False, None, [t("El radio de acuerdo exterior debe ser > 0.")]
    if forma == "rectangular":
        A, B = c.ancho_int / 2, c.fondo_int / 2
        if A <= 0 or B <= 0:
            return None, None, False, None, [t("Las dimensiones interiores deben ser > 0.")]
        if R > min(A, B) + c.pared:
            return None, None, False, None, [t("El radio de acuerdo es mayor que el semieje menor exterior.")]
        Q = [(A, -B), (A, B), (-A, B), (-A, -B)]
        arcos, _ = arcos_poligono(Q, c.pared, R)
        return arcos, list(CARAS), False, Q, []
    # poligonal
    try:
        Q = vertices_poligono(c)
    except (ValueError, ZeroDivisionError):
        return None, None, False, None, [t("Vértices del polígono no válidos (formato 'x1 y1; x2 y2; ...').")]
    if str(c.vertices).strip():
        if len(Q) < 3:
            return None, None, False, None, [t("El polígono necesita al menos 3 vértices.")]
    elif int(c.lados) < 3 or c.entrecaras_int <= 0:
        return None, None, False, None, [t("El polígono regular necesita al menos 3 lados y una medida entre caras > 0.")]
    n = len(Q)
    for k in range(n):
        (x0, y0), (x1, y1), (x2, y2) = Q[k - 1], Q[k], Q[(k + 1) % n]
        if math.hypot(x1 - x0, y1 - y0) < 1e-6:
            return None, None, False, None, [t("El polígono tiene vértices repetidos.")]
        if (x1 - x0) * (y2 - y1) - (y1 - y0) * (x2 - x1) <= 1e-9:
            return None, None, False, None, [t("El polígono debe ser convexo.")]
    arcos, nr = arcos_poligono(Q, c.pared, R)
    # el radio cabe si en cada cara exterior las dos tangencias no se cruzan
    tg = [R * math.tan(a[4] / 2) for a in arcos]           # tg[j]: vértice j + 2 (índice de Q)
    for k in range(n):
        Va = np.array(Q[k]) + c.pared * (np.array(nr[k - 1]) + nr[k]) / (1 + np.dot(nr[k - 1], nr[k]))
        k1 = (k + 1) % n
        Vb = np.array(Q[k1]) + c.pared * (np.array(nr[k]) + nr[k1]) / (1 + np.dot(nr[k], nr[k1]))
        if tg[(k - 1) % n] + tg[(k1 - 1) % n] > float(np.hypot(*(Vb - Va))) + 1e-9:
            return None, None, False, None, [t("El radio de acuerdo no cabe en las caras del polígono.")]
    return arcos, [str(k + 1) for k in range(n)], False, Q, []


def nombre_medidas(c: "Carrete") -> str:
    """Medidas interiores para nombres de archivo: 79.2x46.5, D50, D50x35, 6L50 o 5V (irregular)."""
    if c.forma == "redondo":
        return f"D{c.diam_int:g}" + (f"x{c.diam_int_y:g}" if c.diam_int_y > 0 else "")
    if c.forma == "poligonal":
        if str(c.vertices).strip():
            try:
                return f"{len(leer_vertices(c.vertices))}V"
            except ValueError:
                return "V"
        return f"{int(c.lados)}L{c.entrecaras_int:g}"
    return f"{c.ancho_int:g}x{c.fondo_int:g}"


def rect_redondeado(a, b, r, res_angulo=5.0):
    """Polígono de un rectángulo redondeado (r puede ser 0 -> esquinas vivas)."""
    Q = [(a, -b), (a, b), (-a, b), (-a, -b)]
    arcos, _ = arcos_poligono(Q, 0.0, max(r, 0.0))
    if r <= 1e-9:
        return np.array(Q, float)
    return Contorno(arcos, list(CARAS), res_angulo).poligono(0.0)


# --------------------------------------------------------------------------------------
# Disposición (cálculo de pasos, alturas, posiciones)
# --------------------------------------------------------------------------------------
@dataclass
class DevCalc:
    idx: int
    n: float           # vueltas reales sobre el carrete (sN / L)
    n_pedidas: float
    dirn: int
    d: float
    rg: float          # radio de la ranura
    uc: float          # centro de la ranura (desde la cara exterior de la pared)
    F: float           # superficie exterior del relleno
    abertura: float    # ancho de la boca de la C en la superficie
    p: float           # paso (z por vuelta)
    land: float        # pared entre ranuras (a la altura del centro)
    s0: float          # s de inicio (extremo de la cara de entrada)
    sN: float          # recorrido total sobre el contorno (sigma final)
    z0: float          # z del centro de la ranura al inicio
    z1: float          # z del centro de la ranura al final
    env_inf: float
    env_sup: float
    cara_ini: str
    cara_fin: str
    long_cable: float  # longitud del cable sobre el carrete (sin terminales)
    bridas_inicio: bool
    bridas_fin: bool


@dataclass
class Disposicion:
    cont: Contorno
    devs: List[DevCalc]
    eps: float
    r_int: float
    avisos: List[str]
    errores: List[str]
    nucleo_max: tuple
    ventanas: list      # [(s, z, idx_dev, 'ini'|'fin')] centros de las ranuras de brida
    w_vent: float       # largo de la ranura (horizontal, tangente a la pared)
    h_vent: float       # alto de la ranura (vertical)
    pestanas: list = field(default_factory=list)   # [(z_a, z_b)]
    vuelo: float = 0.0
    # cadena de cotas resuelta (una de ellas es la calculada)
    altura: float = 0.0
    margen_inf: float = 0.0
    margen_sup: float = 0.0
    # nervios interiores: [(cara, px, py, nx, ny, alto, chaflan)]; (px, py) = centro de la base del
    # nervio en la cara interior de la pared, (nx, ny) = normal exterior de la pared ahí. El
    # nervio va de la pared hacia dentro (alto) y es simétrico a lo largo de la tangente (-ny, nx)
    nervios: list = field(default_factory=list)
    nervio_ancho: float = 0.0
    nucleo: tuple = (0.0, 0.0)  # núcleo usado para los nervios (X, Y; diámetro o entre caras dos veces)
    forma: str = "rectangular"
    cont_int: object = None     # contorno de la cara interior de la pared

    @property
    def ok(self):
        return not self.errores


def resolver_cara(cont: Contorno, cara: str):
    """Etiqueta de cara del contorno. En los poligonales se admiten también +X, +Y, -X, -Y: la
    cara cuya normal está más próxima a esa dirección. None si no es válida."""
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


def fin_devanado(cont: Contorno, s0: float, dirn: int, vueltas: float, cara_fin: str):
    """Recorrido sN hasta el extremo (en el sentido de avance) de la cara de salida, eligiendo el
    más próximo a 'vueltas' vueltas (y al menos una vuelta). cara_fin = 'auto' prueba todas; en
    los redondos 'auto' da las vueltas exactas (el cable sale por donde termina).
    Devuelve (sN, cara)."""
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


def ext_ranura(c: Carrete, cont: Contorno, rg: float, uc: float, F: float, L: float) -> float:
    """Prolongación recta de la ranura en cada extremo. Con extremos helicoidales el cable ya
    sale libre por encima/debajo de la rampa: basta un poco (evita tapas coplanarias). Con
    extremos planos se prolonga hasta que el tubo sale de la banda por la esquina (con el mayor
    radio del contorno: en los demás sale antes)."""
    if c.extremos == "helicoidal":
        return min(2.0 * rg, 0.05 * L)
    R = cont.Rmax
    return math.sqrt((R + F + rg + 0.5) ** 2 - (R + uc) ** 2)


def calcular(c: Carrete) -> Disposicion:
    avisos, errores = [], []
    arcos, caras, redondo, Q, errores = geometria(c)
    if errores:
        return Disposicion(None, [], 0, 0, avisos, errores, (0, 0), [], 0, 0, forma=c.forma)
    cont = Contorno(arcos, caras, c.res_angulo, redondo)
    cont_int = Contorno(arcos_desplazados(arcos, -c.pared), caras, c.res_angulo, redondo)
    r_int = cont_int.Rmin if redondo else max(c.radio_ext - c.pared, 0.0)
    eps = min(0.3, 0.5 * c.pared, 0.5 * cont.Rmin)
    nuc = Nucleo(c, cont_int, Q, r_int)
    nucleo_max = nuc.maximo

    if not (90 <= c.angulo_c <= 300):
        errores.append(t("El ángulo de la C debe estar entre 90° y 300°."))
    if c.fondo_c < 0:
        errores.append(t("El espesor bajo la ranura no puede ser negativo."))
    if not c.devanados:
        errores.append(t("No hay devanados."))
    cota = c.cota_calculada
    if cota not in COTAS:
        errores.append(t("Cota calculada '{cota}' no válida ({lista}).", cota=cota, lista=", ".join(COTAS)))
    e_pest = c.pestana_espesor
    hay_pest = c.pestana_inf or c.pestana_sup or c.pestana_entre
    if hay_pest and (e_pest <= 0 or c.pestana_vuelo <= 0):
        errores.append(t("Las pestañas necesitan espesor y vuelo > 0."))
    e_inf = e_pest if c.pestana_inf else 0.0
    e_sup = e_pest if c.pestana_sup else 0.0

    nd = len(c.devanados)
    geo, fines = [], []
    for i, dv in enumerate(c.devanados):
        d = dv.diam_cable if dv.diam_cable else c.diam_cable
        rg = d / 2 + c.holgura
        h = rg * math.sin(math.radians((c.angulo_c - 180.0) / 2))
        uc = c.fondo_c + rg
        F = uc + h
        abertura = 2 * math.sqrt(max(rg * rg - h * h, 0.0))
        if dv.vueltas < 1:
            errores.append(t("Devanado {i}: el número de vueltas debe ser >= 1.", i=i + 1))
        if resolver_cara(cont, dv.cara_inicio) is None:
            errores.append(t("Devanado {i}: cara de inicio '{cara}' no válida ({lista}).", i=i + 1,
                             cara=dv.cara_inicio, lista=", ".join(cont.caras)))
        if dv.cara_fin != "auto" and resolver_cara(cont, dv.cara_fin) is None:
            errores.append(t("Devanado {i}: cara de fin '{cara}' no válida ({lista}).", i=i + 1,
                             cara=dv.cara_fin, lista=", ".join(["auto"] + list(cont.caras))))
        geo.append((d, rg, uc, F, abertura))
    if errores:
        return Disposicion(cont, [], eps, r_int, avisos, errores, nucleo_max, [], 0, 0, forma=c.forma,
                           cont_int=cont_int)
    for dv in c.devanados:
        dirn = 1 if dv.sentido.upper().startswith("D") else -1
        ci = resolver_cara(cont, dv.cara_inicio)
        sa, sb = cont.tramo_cara(ci)
        s0 = sa if dirn > 0 else sb
        sN, cf = fin_devanado(cont, s0, dirn, dv.vueltas, dv.cara_fin)
        fines.append((dirn, s0, sN, cf, ci))
    nreal = [f[2] / cont.L for f in fines]

    seps = []
    for i, dv in enumerate(c.devanados[:-1]):
        seps.append(dv.sep_siguiente if dv.sep_siguiente is not None else c.sep_devanados)

    # pasos y cadena de cotas en altura:
    # H = e_inf + m_inf + sum((n+1)*p) + sum(sep) + m_sup + e_sup  (cada devanado ocupa n+1 pasos)
    pasos = []
    H, m_inf, m_sup = c.altura, c.margen_inf, c.margen_sup
    if cota == "paso":
        disp = H - e_inf - e_sup - m_inf - m_sup - sum(seps)
        nsum = sum(n + 1 for n in nreal)
        ocup = sum((n + 1) * 2 * g[1] for n, g in zip(nreal, geo))
        land = (disp - ocup) / nsum if nsum > 0 else 0
        if land < c.land_min:
            falta = (c.land_min - land) * nsum
            errores.append(t("No cabe: con pared mínima entre ranuras de {land:.2f} mm faltan {falta:.1f} mm "
                             "de altura (o sobran vueltas / márgenes).", land=c.land_min, falta=falta))
        pasos = [2 * g[1] + land for g in geo]
    else:
        for i, (dv, g) in enumerate(zip(c.devanados, geo)):
            p = dv.paso if dv.paso else 2 * g[1] + max(c.land_min, 1.0)
            if p - 2 * g[1] < c.land_min - 1e-9:
                errores.append(t("Devanado {i}: paso {p:.2f} demasiado pequeño para la ranura (mínimo {m:.2f}).",
                                 i=i + 1, p=p, m=2 * g[1] + c.land_min))
            pasos.append(p)
        pila = sum((n + 1) * p for n, p in zip(nreal, pasos)) + sum(seps)
        libre = H - e_inf - e_sup - pila
        if cota == "altura":
            H = e_inf + m_inf + pila + m_sup + e_sup
        elif cota == "margen_sup":
            m_sup = libre - m_inf
            if m_sup < -1e-6:
                errores.append(t("Los devanados se salen del carrete por {x:.2f} mm (margen superior negativo).",
                                 x=-m_sup))
        else:
            m_inf = m_sup = libre / 2
            if libre < -1e-6:
                errores.append(t("Los devanados no caben: faltan {x:.2f} mm de altura.", x=-libre))

    devs = []
    z = e_inf + m_inf
    for i, (dv, g, p, fn) in enumerate(zip(c.devanados, geo, pasos, fines)):
        d, rg, uc, F, abertura = g
        dirn, s0, sN, cf, ci = fn
        n = sN / cont.L
        env_inf = z
        z0 = env_inf + p / 2
        z1 = z0 + n * p
        env_sup = z1 + p / 2
        Lc = cont.perimetro_offset(uc)
        long_cable = n * math.hypot(Lc, p)
        devs.append(DevCalc(i, n, dv.vueltas, dirn, d, rg, uc, F, abertura, p, p - 2 * rg,
                            s0, sN, z0, z1, env_inf, env_sup, ci, cf, long_cable,
                            dv.bridas_inicio, dv.bridas_fin))
        z = env_sup + (seps[i] if i < nd - 1 else 0)

    for dc in devs:
        if dc.F <= 0:
            errores.append(t("Devanado {i}: la C queda sin material (ángulo demasiado pequeño).", i=dc.idx + 1))

    # Pestañas
    pestanas = []
    if c.pestana_inf:
        pestanas.append((0.0, e_pest))
    if c.pestana_sup:
        pestanas.append((H - e_pest, H))
    if c.pestana_entre:
        for d1, d2 in zip(devs[:-1], devs[1:]):
            if d2.env_inf - d1.env_sup < e_pest + 0.4:
                avisos.append(t("No cabe la pestaña entre los devanados {a} y {b} (separación < espesor + 0,4 mm).",
                                a=d1.idx + 1, b=d2.idx + 1))
                continue
            zm = 0.5 * (d1.env_sup + d2.env_inf)
            pestanas.append((zm - e_pest / 2, zm + e_pest / 2))

    # Ranuras de brida: horizontales (largo w tangente a la pared, alto h), una por encima y otra
    # por debajo del cable, en la cara plana junto al punto de entrada (o salida) del cable.
    # Su borde interior queda a 0,4*d del eje del cable (la brida abraza el cable) sin acercarse
    # a menos de 0,3 mm de la ranura de la vuelta contigua.
    w_vent = c.brida_ancho + 2 * c.brida_holgura
    h_vent = c.brida_espesor + 2 * c.brida_holgura
    z_lo, z_hi = e_inf, H - e_sup
    ventanas = []
    for dc in devs:
        if not (dc.bridas_inicio or dc.bridas_fin):
            continue
        lim = dc.p - dc.rg - h_vent - 0.3
        off = min(0.4 * dc.d, lim)
        if off < 0:
            avisos.append(t("Devanado {i}: las ranuras de brida tocan la ranura de la vuelta contigua (aumenta el "
                            "paso o usa bridas más finas).", i=dc.idx + 1))
            off = 0.01      # no 0: el borde de la ranura caería justo en el eje del cable
        for tipo, activo in (("ini", dc.bridas_inicio), ("fin", dc.bridas_fin)):
            if not activo:
                continue
            nom = t("inicio" if tipo == "ini" else "fin")
            cara = dc.cara_ini if tipo == "ini" else dc.cara_fin
            fa, fb = cont.tramo_cara(cara) if cara in cont.caras else (0.0, 0.0)
            if not redondo and fb - fa < c.brida_dist + w_vent - 1e-9:
                avisos.append(t("Devanado {i}: la cara {cara} es más corta que la ranura de brida de {nom} "
                                "(la ranura invade la esquina).", i=dc.idx + 1, cara=cara, nom=nom))
            sg = c.brida_dist + w_vent / 2 if tipo == "ini" else dc.sN - c.brida_dist - w_vent / 2
            s = dc.s0 + dc.dirn * sg
            zc = float(cont.z_guia(dc.s0, dc.dirn, dc.z0, dc.p, dc.uc, sg))
            for sgn in (-1, 1):
                zv = zc + sgn * (off + h_vent / 2)
                if zv - h_vent / 2 < z_lo + 0.3 or zv + h_vent / 2 > z_hi - 0.3:
                    avisos.append(t("Devanado {i}: solo cabe una ranura de brida de {nom} (la brida rodea el "
                                    "extremo del carrete).", i=dc.idx + 1, nom=nom))
                    continue
                if any(zv + h_vent / 2 > pa - 0.3 and zv - h_vent / 2 < pb + 0.3 for pa, pb in pestanas):
                    avisos.append(t("Devanado {i}: una ranura de brida de {nom} chocaría con una pestaña y se "
                                    "omite.", i=dc.idx + 1, nom=nom))
                    continue
                ventanas.append((s, zv, dc.idx, tipo))
    for a_ in range(len(ventanas)):
        for b_ in range(a_ + 1, len(ventanas)):
            (sa_, za_, ia_, ta_), (sb_, zb_, ib_, tb_) = ventanas[a_], ventanas[b_]
            if (ia_, ta_) == (ib_, tb_):
                continue
            ds_ = abs((sa_ - sb_ + cont.L / 2) % cont.L - cont.L / 2)
            if ds_ < w_vent + 0.5 and abs(za_ - zb_) < h_vent + 0.5:
                m_ = t("Las ranuras de brida de {na} del devanado {ia} y de {nb} del devanado {ib} se solapan "
                       "(se funden en un hueco mayor).", na=t("inicio" if ta_ == "ini" else "fin"), ia=ia_ + 1,
                       nb=t("inicio" if tb_ == "ini" else "fin"), ib=ib_ + 1)
                if m_ not in avisos:
                    avisos.append(m_)
    for (s, zc, i, tipo) in ventanas:
        for dc in devs:
            if dc.idx == i:
                continue
            if zc + h_vent / 2 > dc.env_inf - 0.3 and zc - h_vent / 2 < dc.env_sup + 0.3:
                m_ = t("Una ranura de brida del devanado {i} invade el devanado {j}.", i=i + 1, j=dc.idx + 1)
                if m_ not in avisos:
                    avisos.append(m_)
                break

    # Nervios interiores: desde la pared hasta el núcleo menos la holgura
    if c.nervios < 0:
        errores.append(t("El número de nervios por cara no puede ser negativo."))
    elif c.nervios > 0 and c.nervio_ancho <= 0:
        errores.append(t("El ancho de los nervios debe ser > 0."))
    nervios, huecos = nuc.nervios(H, errores, avisos)
    # la brida pasa por dentro, entre la pared y el núcleo, de una ranura a la otra
    for k_, (cara, px, py, nx, ny, h, ch) in enumerate(nervios):
        Pe = np.array([px + c.pared * nx, py + c.pared * ny])      # pie del nervio en la cara exterior
        for (s, zv, i, tipo) in ventanas:
            P, N, _ = cont.evaluar(s)
            if not redondo and N[0, 0] * nx + N[0, 1] * ny < 0.999:
                continue
            if huecos[k_] < c.brida_espesor:
                m_ = t("La brida no pasa por dentro en la cara {cara}: hueco pared-núcleo {h:.2f} mm < "
                       "espesor {e:g} mm.", cara=cara, h=huecos[k_], e=c.brida_espesor)
                if m_ not in avisos:
                    avisos.append(m_)
            if float(np.hypot(*(P[0] - Pe))) < 0.5 * (w_vent + c.nervio_ancho):
                m_ = t("Un nervio de la cara {cara} tapa el paso de una brida del devanado {i}.", cara=cara, i=i + 1)
                if m_ not in avisos:
                    avisos.append(m_)

    return Disposicion(cont, devs, eps, r_int, avisos, errores, nucleo_max, ventanas, w_vent, h_vent,
                       pestanas, c.pestana_vuelo, H, m_inf, m_sup, nervios, c.nervio_ancho, nuc.usado,
                       c.forma, cont_int)


def _chaflan(c: Carrete, h: float, H: float) -> float:
    # chaflán como mucho 0,8*h: su plano no debe pasar por la arista de la pared
    ch = min(c.nervio_chaflan, 0.8 * h, 0.45 * H)
    return ch if ch >= 0.01 else 0.0


class Nucleo:
    """Núcleo para los nervios y posición de estos según la forma.
    rectangular: núcleo nucleo_ancho x nucleo_fondo (0 = el mayor con esquinas vivas), nervios
      por cara, de alto distinto en X e Y.
    poligonal: núcleo = el polígono interior de esquinas vivas reducido delta (misma forma);
      nucleo_ancho = su medida entre caras (2 x la menor distancia del eje a una cara).
    redondo: núcleo circular de diámetro nucleo_ancho; 'nervios' = nervios en total, repartidos
      a lo largo del contorno interior desde el punto de normal 0° (+X)."""

    def __init__(self, c: Carrete, cont_int: Contorno, Q, r_int: float):
        self.c, self.ci, self.Q, self.r = c, cont_int, Q, r_int
        f = c.forma
        if f == "rectangular":
            k = r_int * (1 - 1 / math.sqrt(2))
            self.maximo = (c.ancho_int - 2 * k, c.fondo_int - 2 * k)
            W, D, self.cabe = nucleo_usado(c, r_int)
            self.usado = (W, D)
            self.dado = c.nucleo_ancho > 0 or c.nucleo_fondo > 0
        elif f == "poligonal":
            n = len(Q)
            self.nr, self.beta = [], []
            for k in range(n):
                ex_, ey_ = Q[(k + 1) % n][0] - Q[k][0], Q[(k + 1) % n][1] - Q[k][1]
                ln = math.hypot(ex_, ey_)
                self.nr.append((ey_ / ln, -ex_ / ln))
            for k in range(n):
                na, nb = self.nr[k - 1], self.nr[k]
                self.beta.append((_ang(*nb) - _ang(*na)) % (2 * math.pi))     # giro en el vértice k
            self.dins = 2 * min(Q[k][0] * self.nr[k][0] + Q[k][1] * self.nr[k][1] for k in range(n))
            self.dmin = max(r_int * (1 - math.cos(b / 2)) for b in self.beta)
            dmax = self.dins - 2 * self.dmin
            self.maximo = (dmax, dmax)
            self.dado = c.nucleo_ancho > 0
            dn = c.nucleo_ancho if self.dado else dmax
            self.delta = (self.dins - dn) / 2
            self.cabe = self.delta >= self.dmin - 1e-9 and dn > 0
            self.usado = (dn, dn)
        else:
            A = c.diam_int / 2
            B = c.diam_int_y / 2 if c.diam_int_y > 0 else A
            dmax = 2 * min(A, B)
            self.maximo = (dmax, dmax)
            self.dado = c.nucleo_ancho > 0
            dn = c.nucleo_ancho if self.dado else dmax
            self.cabe = dn <= dmax + 1e-9
            self.usado = (dn, dn)

    def nervios(self, H, errores, avisos):
        """-> (lista de nervios (cara, px, py, nx, ny, alto, chaflán), hueco pared-núcleo de cada uno)"""
        c, nn = self.c, self.c.nervios
        out, huecos = [], []
        if self.dado and not self.cabe:
            if c.forma == "rectangular":
                errores.append(t("El núcleo {w:.2f} x {d:.2f} mm no cabe en el interior (esquinas interiores de "
                                 "radio {r:.2f} mm).", w=self.usado[0], d=self.usado[1], r=self.r))
            else:
                errores.append(t("El núcleo de {w:.2f} mm no cabe en el interior (máximo {m:.2f} mm).",
                                 w=self.usado[0], m=self.maximo[0]))
        if nn <= 0 or c.nervio_ancho <= 0 or not self.cabe:
            return out, huecos
        if c.forma == "rectangular":
            A, B, r_int = c.ancho_int / 2, c.fondo_int / 2, self.r
            Wn, Dn = self.usado
            for eje, caras_, hueco, Lf in (("X", (("+X", 1, 0), ("-X", -1, 0)), A - Wn / 2, 2 * (B - r_int)),
                                          ("Y", (("+Y", 0, 1), ("-Y", 0, -1)), B - Dn / 2, 2 * (A - r_int))):
                if nn * c.nervio_ancho > Lf + 1e-9:
                    errores.append(t("Los nervios no caben en las caras ±{eje}: {n} x {a:g} mm > {L:.2f} mm de "
                                     "cara plana.", eje=eje, n=nn, a=c.nervio_ancho, L=Lf))
                    continue
                h = hueco - c.nervio_holgura
                if h < 0.05:
                    avisos.append(t("El núcleo ya llena el interior en {eje} (hueco {h:.2f} mm): sin nervios en "
                                    "las caras ±{eje}.", eje=eje, h=hueco))
                    continue
                ch = _chaflan(c, h, H)
                for cara, nx, ny in caras_:
                    mitad = A if nx else B
                    for k in range(nn):
                        tt = Lf * ((k + 0.5) / nn - 0.5)
                        out.append((cara, nx * mitad - tt * ny, ny * mitad + tt * nx, float(nx), float(ny), h, ch))
                        huecos.append(hueco)
        elif c.forma == "poligonal":
            Q, n, r_int = self.Q, len(self.Q), self.r
            hueco = self.delta
            h = hueco - c.nervio_holgura
            if h < 0.05:
                avisos.append(t("El núcleo ya llena el interior (hueco {h:.2f} mm): sin nervios.", h=hueco))
                return out, huecos
            ch = _chaflan(c, h, H)
            for k in range(n):
                k1 = (k + 1) % n
                nx, ny = self.nr[k]
                tx, ty = -ny, nx
                t0 = r_int * math.tan(self.beta[k] / 2)
                t1 = r_int * math.tan(self.beta[k1] / 2)
                Lk = math.hypot(Q[k1][0] - Q[k][0], Q[k1][1] - Q[k][1])
                Lf = Lk - t0 - t1
                if nn * c.nervio_ancho > Lf + 1e-9:
                    errores.append(t("Los nervios no caben en la cara {cara}: {n} x {a:g} mm > {L:.2f} mm de cara "
                                     "plana.", cara=k + 1, n=nn, a=c.nervio_ancho, L=Lf))
                    continue
                mx, my = Q[k][0] + (t0 + Lf / 2) * tx, Q[k][1] + (t0 + Lf / 2) * ty
                for j in range(nn):
                    tt = Lf * ((j + 0.5) / nn - 0.5)
                    out.append((str(k + 1), mx + tt * tx, my + tt * ty, nx, ny, h, ch))
                    huecos.append(hueco)
        else:
            ci = self.ci
            rc = self.usado[0] / 2
            Lc = min(ci.L, 2 * math.pi * rc)      # se acercan hacia el núcleo: deben caber alrededor de él
            if nn * c.nervio_ancho > Lc + 1e-9:
                errores.append(t("Los nervios no caben: {n} x {a:g} mm > {L:.2f} mm de contorno alrededor del núcleo.",
                                 n=nn, a=c.nervio_ancho, L=Lc))
                return out, huecos
            P, N, _ = ci.evaluar(ci.L * np.arange(nn) / nn)
            for k in range(nn):
                q = float(P[k] @ N[k])
                d2 = float(P[k] @ P[k])
                hueco = q - math.sqrt(max(q * q - d2 + rc * rc, 0.0))
                h = hueco - c.nervio_holgura
                if h < 0.05:
                    m_ = t("El núcleo ya llena el interior (hueco {h:.2f} mm): sin nervios.", h=hueco)
                    if m_ not in avisos:
                        avisos.append(m_)
                    continue
                out.append((str(k + 1), float(P[k, 0]), float(P[k, 1]), float(N[k, 0]), float(N[k, 1]), h,
                            _chaflan(c, h, H)))
                huecos.append(hueco)
        return out, huecos


def nucleo_usado(c: Carrete, r_int: float):
    """Núcleo rectangular (X, Y) para los nervios: el dado o, donde es 0, el mayor que cabe en el
    interior con esquinas vivas (si faltan las dos, el de igual holgura en X e Y). -> (W, D, cabe)"""
    A, B, r = c.ancho_int / 2, c.fondo_int / 2, r_int
    W, D = c.nucleo_ancho, c.nucleo_fondo

    def otro(m, Am, Bo):          # semilado máximo en la otra dirección para un semilado m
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


def texto_nervios(c: Carrete, dp: Disposicion) -> str:
    """Una línea con los nervios: cuántos, alto y núcleo."""
    hs = [n[5] for n in dp.nervios]
    if dp.forma == "rectangular":
        d = {n[0][1]: n[5] for n in dp.nervios}
        altos = ", ".join(t("{h:.2f} mm en ±{e}", h=h, e=e) for e, h in sorted(d.items()))
        return t("Nervios: {n} por cara de {a:g} mm, alto {altos} (núcleo {w:.2f} x {d:.2f}, holgura {g:g})",
                 n=c.nervios, a=dp.nervio_ancho, altos=altos, w=dp.nucleo[0], d=dp.nucleo[1], g=c.nervio_holgura)
    altos = "%.2f" % hs[0] if max(hs) - min(hs) < 0.005 else "%.2f-%.2f" % (min(hs), max(hs))
    if dp.forma == "poligonal":
        return t("Nervios: {n} por cara de {a:g} mm, alto {altos} mm (núcleo {w:.2f} mm entre caras, holgura {g:g})",
                 n=c.nervios, a=dp.nervio_ancho, altos=altos, w=dp.nucleo[0], g=c.nervio_holgura)
    return t("Nervios: {n} de {a:g} mm, alto {altos} mm (núcleo de diámetro {w:.2f}, holgura {g:g})",
             n=len(dp.nervios), a=dp.nervio_ancho, altos=altos, w=dp.nucleo[0], g=c.nervio_holgura)


def resumen(c: Carrete, dp: Disposicion) -> str:
    lin = []
    if dp.cont is not None:
        X, Y = dp.cont.caja()
        if dp.forma == "redondo":
            lin.append(t("Exterior pared: {a:.2f} x {b:.2f} mm (redondo)", a=X, b=Y))
            lin.append(t("Núcleo máx.: diámetro {w:.2f} mm", w=dp.nucleo_max[0]))
        elif dp.forma == "poligonal":
            lin.append(t("Exterior pared: {n} lados, envolvente {a:.2f} x {b:.2f} mm, R={R:.2f}, radio interior "
                         "{r:.2f}", n=len(dp.cont.caras), a=X, b=Y, R=c.radio_ext, r=dp.r_int))
            lin.append(t("Núcleo máx. (esquinas vivas): {w:.2f} mm entre caras", w=dp.nucleo_max[0]))
        else:
            lin.append(t("Exterior pared: {a:.2f} x {b:.2f} mm, R={R:.2f}, radio interior {r:.2f}",
                         a=X, b=Y, R=c.radio_ext, r=dp.r_int))
            lin.append(t("Núcleo máx. (esquinas vivas): {w:.2f} x {d:.2f} mm", w=dp.nucleo_max[0],
                         d=dp.nucleo_max[1]))
        if dp.devs:
            Fm = max([d.F for d in dp.devs] + ([dp.vuelo] if dp.pestanas else []))
            X, Y = dp.cont.caja(Fm)
            lin.append(t("Envolvente exterior: {x:.2f} x {y:.2f} x {z:.2f} mm", x=X, y=Y, z=dp.altura))
            nom = t({"paso": "el paso", "altura": "la altura total", "margen_sup": "el margen superior",
                     "margenes": "los dos márgenes"}.get(c.cota_calculada, "?"))
            lin.append(t("Altura {h:.3f} mm, margen inferior {mi:.3f}, superior {ms:.3f} (se calcula {nom})",
                         h=dp.altura, mi=dp.margen_inf, ms=dp.margen_sup, nom=nom))
        if c.nervios > 0 and dp.nervios:
            lin.append(texto_nervios(c, dp))
    for d in dp.devs:
        sent = t("dextro" if d.dirn > 0 else "levo")
        lin.append(t("Dev {i}: {n:.2f} v ({sent}; pedidas {np:g}), entra por {ci} y sale por {cf}, cable {d:.2f}, "
                     "paso {p:.3f}, pared entre ranuras {land:.2f}, boca C {ab:.2f}, z {zi:.2f}-{zs:.2f}, "
                     "cable ≈ {lc:.3f} m", i=d.idx + 1, n=d.n, sent=sent, np=d.n_pedidas, ci=d.cara_ini,
                     cf=d.cara_fin, d=d.d, p=d.p, land=d.land, ab=d.abertura, zi=d.env_inf, zs=d.env_sup,
                     lc=d.long_cable / 1000))
    if dp.pestanas:
        lin.append(t("Pestañas (vuelo {v:.2f} mm): ", v=dp.vuelo) +
                   ", ".join(f"z {za:.2f}-{zb:.2f}" for za, zb in dp.pestanas))
    for e in dp.errores:
        lin.append(t("ERROR: ") + e)
    for w in dp.avisos:
        lin.append(t("Aviso: ") + w)
    return "\n".join(lin)

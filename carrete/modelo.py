"""
Modelo paramétrico de carretes con ranura helicoidal en C.

Sistema de coordenadas
----------------------
- Eje del núcleo = Z. El carrete va de z = 0 a z = altura.
- X = dimensión "ancho" interior, Y = dimensión "fondo" interior.
- Ángulos polares en grados, 0° = +X, crecen en sentido antihorario visto desde +Z.

Geometría
---------
- Pared: rectángulo redondeado. Cara exterior de semiejes a = ancho/2 + pared,
  b = fondo/2 + pared y radio de acuerdo R. Cara interior = desplazamiento -pared
  (radio R - pared, o esquina viva si R <= pared).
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
- Pestañas horizontales opcionales: desplazamiento (offset) del rectángulo exterior de la pared.
- Ranuras de brida: dos ranuras horizontales pasantes (por encima y por debajo del cable) en la
  cara plana junto al punto por donde el cable entra o sale de la ranura.
- Nervios interiores opcionales: prismas verticales en las caras planas interiores que llegan
  hasta el núcleo (el interior es mayor que el núcleo por los radios de acuerdo) y lo fijan.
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
    radio_ext: float = 4.0        # radio de acuerdo de la cara exterior de la pared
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
    # Pestañas horizontales (desplazamiento del rectángulo exterior de la pared)
    pestana_inf: bool = False
    pestana_sup: bool = False
    pestana_entre: bool = False   # una pestaña centrada en cada hueco entre devanados
    pestana_vuelo: float = 4.0    # cuánto sobresale de la cara exterior de la pared
    pestana_espesor: float = 1.0
    # Nervios interiores: prismas verticales en las caras planas interiores que tocan el núcleo
    nervios: int = 0              # nervios por cara (0 = ninguno), repartidos a lo largo de la cara
    nervio_ancho: float = 2.0
    nucleo_ancho: float = 0.0     # núcleo en X; 0 = el mayor que cabe (esquinas vivas)
    nucleo_fondo: float = 0.0     # núcleo en Y; 0 = el mayor que cabe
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
# Contorno: rectángulo redondeado parametrizado por longitud de arco
# --------------------------------------------------------------------------------------
class Contorno:
    """Rectángulo redondeado de semiejes a, b y radio R, recorrido antihorario.
    s = 0 en (a, 0). Devuelve punto, normal exterior y tangente para cualquier s."""

    def __init__(self, a: float, b: float, R: float, res_angulo: float = 5.0):
        if R <= 0 or R > min(a, b) + 1e-9:
            raise ValueError(t("El radio de acuerdo debe ser > 0 y <= semieje menor"))
        self.a, self.b, self.R = a, b, R
        ax, by = a - R, b - R
        pz = []  # (tipo, s0, longitud, datos)
        s = 0.0

        def L(p0, t, n, ln):
            nonlocal s
            if ln > 1e-9:
                pz.append(("L", s, ln, np.array(p0, float), np.array(t, float), np.array(n, float)))
                s += ln

        def A(c, phi0):
            nonlocal s
            ln = 0.5 * math.pi * R
            pz.append(("A", s, ln, np.array(c, float), phi0, None))
            s += ln

        L((a, 0), (0, 1), (1, 0), by)
        A((ax, by), 0.0)
        L((ax, b), (-1, 0), (0, 1), 2 * ax)
        A((-ax, by), 0.5 * math.pi)
        L((-a, by), (0, -1), (-1, 0), 2 * by)
        A((-ax, -by), math.pi)
        L((-ax, -b), (1, 0), (0, -1), 2 * ax)
        A((ax, -by), 1.5 * math.pi)
        L((a, -by), (0, 1), (1, 0), by)
        self.piezas = pz
        self.L = s
        self._s0 = np.array([p[1] for p in pz])
        n_arc = max(2, int(math.ceil(90.0 / max(res_angulo, 0.5))))
        nudos = []
        for p in pz:
            if p[0] == "L":
                nudos.append(p[1])
            else:
                nudos.extend(p[1] + p[2] * np.arange(n_arc) / n_arc)
        self.nudos = np.array(nudos)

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
                phi = p[4] + ds / self.R
                c, sn = np.cos(phi), np.sin(phi)
                N[m] = np.stack([c, sn], 1)
                T[m] = np.stack([-sn, c], 1)
                P[m] = p[3] + self.R * N[m]
        return P, N, T

    def perimetro_offset(self, u: float) -> float:
        """Longitud del contorno desplazado u hacia fuera (u > -R)."""
        return self.L + 2 * math.pi * u

    def arco_acum(self, s):
        """Longitud recorrida sobre las esquinas (arcos) entre s = 0 y s (cualquier s real,
        se extiende periódicamente: cada vuelta suma 2*pi*R)."""
        s = np.asarray(s, float)
        m = np.floor(s / self.L)
        r = s - m * self.L
        acc = np.zeros_like(r)
        for p in self.piezas:
            if p[0] == "A":
                acc = acc + np.clip(r - p[1], 0.0, p[2])
        return m * 2 * math.pi * self.R + acc

    def z_guia(self, s0: float, dirn: int, z0: float, paso: float, u: float, sig):
        """z del eje del cable (guía a la distancia u de la cara exterior) para el recorrido sig.
        Pendiente constante a lo largo de la propia guía: z lineal en su longitud de arco
        lambda = sig + u * (ángulo girado en las esquinas). Así la guía es tangente-continua
        (G1) en las transiciones recta/esquina y cada vuelta sube exactamente 'paso'."""
        sig = np.asarray(sig, float)
        lam = sig + (u / self.R) * dirn * (self.arco_acum(s0 + dirn * sig) - self.arco_acum(s0))
        return z0 + paso * lam / self.perimetro_offset(u)

    def tramo_cara(self, cara: str):
        """(sa, sb): tramo recto de una cara en s (sentido antihorario). sa < 0 en la cara +X."""
        ax, by, q = self.a - self.R, self.b - self.R, 0.5 * math.pi * self.R
        k = CARAS.index(cara)
        ini = (-by, by + q, by + 2 * q + 2 * ax, 3 * by + 3 * q + 2 * ax)[k]
        return ini, ini + (2 * by, 2 * ax, 2 * by, 2 * ax)[k]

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

    def s_de_angulo(self, ang_deg: float) -> float:
        """s del punto del contorno cuyo ángulo polar es ang_deg."""
        tgt = math.radians(ang_deg) % (2 * math.pi)
        lo, hi = 0.0, self.L
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            P, _, _ = self.evaluar(mid)
            a = math.atan2(P[0, 1], P[0, 0]) % (2 * math.pi)
            if mid < 1e-12:
                a = 0.0
            if a < tgt:
                lo = mid
            else:
                hi = mid
        return 0.5 * (lo + hi)

    def angulo_de_s(self, s: float) -> float:
        P, _, _ = self.evaluar(s)
        return math.degrees(math.atan2(P[0, 1], P[0, 0])) % 360.0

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
        """Polígono (n,2) del contorno desplazado u (u > -R) en los nudos.
        fase en [0,1) desplaza los vértices entre nudos consecutivos: usando fases distintas
        para pared, prisma y barridos sus aristas nunca coinciden exactamente (evita
        intersecciones degeneradas en las booleanas y vértices casi duplicados)."""
        s = self.nudos
        if fase:
            s = s + fase * (np.append(s[1:], self.L) - s)
        P, N, _ = self.evaluar(s)
        return P + u * N


def rect_redondeado(a, b, r, res_angulo=5.0):
    """Polígono de un rectángulo redondeado (r puede ser 0 -> esquinas vivas)."""
    if r <= 1e-9:
        return np.array([[a, -b], [a, b], [-a, b], [-a, -b]], float)
    return Contorno(a, b, r, res_angulo).poligono(0.0)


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
    # nervios interiores: [(cara, nx, ny, t, alto, chaflan)]; el nervio está en la cara interior
    # de normal exterior (nx, ny), centrado en t a lo largo de la tangente (-ny, nx)
    nervios: list = field(default_factory=list)
    nervio_ancho: float = 0.0
    nucleo: tuple = (0.0, 0.0)  # núcleo usado para los nervios (X, Y)

    @property
    def ok(self):
        return not self.errores


def fin_devanado(cont: Contorno, s0: float, dirn: int, vueltas: float, cara_fin: str):
    """Recorrido sN hasta el extremo (en el sentido de avance) de la cara de salida, eligiendo el
    más próximo a 'vueltas' vueltas (y al menos una vuelta). cara_fin = 'auto' prueba las cuatro.
    Devuelve (sN, cara)."""
    L = cont.L
    caras = CARAS if cara_fin not in CARAS else (cara_fin,)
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
    extremos planos se prolonga hasta que el tubo sale de la banda por la esquina."""
    if c.extremos == "helicoidal":
        return min(2.0 * rg, 0.05 * L)
    R = cont.R
    return math.sqrt((R + F + rg + 0.5) ** 2 - (R + uc) ** 2)


def calcular(c: Carrete) -> Disposicion:
    avisos, errores = [], []
    a = c.ancho_int / 2 + c.pared
    b = c.fondo_int / 2 + c.pared
    R = c.radio_ext
    if c.pared <= 0:
        errores.append(t("El grosor de pared debe ser > 0."))
    if R <= 0:
        errores.append(t("El radio de acuerdo exterior debe ser > 0."))
    if R > min(a, b):
        errores.append(t("El radio de acuerdo es mayor que el semieje menor exterior."))
    if errores:
        return Disposicion(None, [], 0, 0, avisos, errores, (0, 0), [], 0, 0)
    cont = Contorno(a, b, R, c.res_angulo)
    r_int = max(R - c.pared, 0.0)
    eps = min(0.3, 0.5 * c.pared, 0.5 * R)
    k = r_int * (1 - 1 / math.sqrt(2))
    nucleo_max = (c.ancho_int - 2 * k, c.fondo_int - 2 * k)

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
        if dv.cara_inicio not in CARAS:
            errores.append(t("Devanado {i}: cara de inicio '{cara}' no válida (+X, +Y, -X, -Y).", i=i + 1,
                             cara=dv.cara_inicio))
        if dv.cara_fin not in CARAS + ("auto",):
            errores.append(t("Devanado {i}: cara de fin '{cara}' no válida (auto, +X, +Y, -X, -Y).", i=i + 1,
                             cara=dv.cara_fin))
        geo.append((d, rg, uc, F, abertura))
    if errores:
        return Disposicion(cont, [], eps, r_int, avisos, errores, nucleo_max, [], 0, 0)
    for dv in c.devanados:
        dirn = 1 if dv.sentido.upper().startswith("D") else -1
        sa, sb = cont.tramo_cara(dv.cara_inicio)
        s0 = sa if dirn > 0 else sb
        sN, cf = fin_devanado(cont, s0, dirn, dv.vueltas, dv.cara_fin)
        fines.append((dirn, s0, sN, cf))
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
        dirn, s0, sN, cf = fn
        n = sN / cont.L
        env_inf = z
        z0 = env_inf + p / 2
        z1 = z0 + n * p
        env_sup = z1 + p / 2
        Lc = cont.perimetro_offset(uc)
        long_cable = n * math.hypot(Lc, p)
        devs.append(DevCalc(i, n, dv.vueltas, dirn, d, rg, uc, F, abertura, p, p - 2 * rg,
                            s0, sN, z0, z1, env_inf, env_sup, dv.cara_inicio, cf, long_cable,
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
            fa, fb = cont.tramo_cara(cara)
            if fb - fa < c.brida_dist + w_vent - 1e-9:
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

    # Nervios interiores: en el centro de cada tramo de cara plana interior (n por cara,
    # repartidos), desde la pared hasta el núcleo menos la holgura
    nervios = []
    Wn, Dn, cabe = nucleo_usado(c, r_int)
    if (c.nucleo_ancho > 0 or c.nucleo_fondo > 0) and not cabe:
        errores.append(t("El núcleo {w:.2f} x {d:.2f} mm no cabe en el interior (esquinas interiores de radio "
                         "{r:.2f} mm).", w=Wn, d=Dn, r=r_int))
    if c.nervios < 0:
        errores.append(t("El número de nervios por cara no puede ser negativo."))
    elif c.nervios > 0 and c.nervio_ancho <= 0:
        errores.append(t("El ancho de los nervios debe ser > 0."))
    elif c.nervios > 0 and cabe:
        A, B = c.ancho_int / 2, c.fondo_int / 2
        for eje, caras_, hueco, Lf in (("X", (("+X", 1, 0), ("-X", -1, 0)), A - Wn / 2, 2 * (B - r_int)),
                                      ("Y", (("+Y", 0, 1), ("-Y", 0, -1)), B - Dn / 2, 2 * (A - r_int))):
            if c.nervios * c.nervio_ancho > Lf + 1e-9:
                errores.append(t("Los nervios no caben en las caras ±{eje}: {n} x {a:g} mm > {L:.2f} mm de cara "
                                 "plana.", eje=eje, n=c.nervios, a=c.nervio_ancho, L=Lf))
                continue
            h = hueco - c.nervio_holgura
            if h < 0.05:
                avisos.append(t("El núcleo ya llena el interior en {eje} (hueco {h:.2f} mm): sin nervios en las "
                                "caras ±{eje}.", eje=eje, h=hueco))
                continue
            # chaflán como mucho 0,8*h: su plano no debe pasar por la arista de la pared
            ch = min(c.nervio_chaflan, 0.8 * h, 0.45 * H)
            ch = ch if ch >= 0.01 else 0.0
            for cara, nx, ny in caras_:
                ts = [Lf * ((k + 0.5) / c.nervios - 0.5) for k in range(c.nervios)]
                nervios += [(cara, nx, ny, t, h, ch) for t in ts]
                # la brida pasa por dentro, entre la pared y el núcleo, de una ranura a la otra
                for (s, zv, i, tipo) in ventanas:
                    P, N, _ = cont.evaluar(s)
                    if N[0, 0] * nx + N[0, 1] * ny < 0.999:
                        continue
                    if hueco < c.brida_espesor:
                        m_ = t("La brida no pasa por dentro en las caras ±{eje}: hueco pared-núcleo {h:.2f} mm < "
                               "espesor {e:g} mm.", eje=eje, h=hueco, e=c.brida_espesor)
                        if m_ not in avisos:
                            avisos.append(m_)
                    tv = -P[0, 0] * ny + P[0, 1] * nx
                    if any(abs(tv - t) < 0.5 * (w_vent + c.nervio_ancho) for t in ts):
                        m_ = t("Un nervio de la cara {cara} tapa el paso de una brida del devanado {i}.",
                               cara=cara, i=i + 1)
                        if m_ not in avisos:
                            avisos.append(m_)

    return Disposicion(cont, devs, eps, r_int, avisos, errores, nucleo_max, ventanas, w_vent, h_vent,
                       pestanas, c.pestana_vuelo, H, m_inf, m_sup, nervios, c.nervio_ancho, (Wn, Dn))


def nucleo_usado(c: Carrete, r_int: float):
    """Núcleo (X, Y) para los nervios: el dado o, donde es 0, el mayor que cabe en el interior
    con esquinas vivas (si faltan las dos, el de igual holgura en X e Y). -> (W, D, cabe)"""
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


def resumen(c: Carrete, dp: Disposicion) -> str:
    lin = []
    if dp.cont is not None:
        lin.append(t("Exterior pared: {a:.2f} x {b:.2f} mm, R={R:.2f}, radio interior {r:.2f}",
                     a=2 * dp.cont.a, b=2 * dp.cont.b, R=dp.cont.R, r=dp.r_int))
        lin.append(t("Núcleo máx. (esquinas vivas): {w:.2f} x {d:.2f} mm", w=dp.nucleo_max[0], d=dp.nucleo_max[1]))
        if dp.devs:
            Fm = max([d.F for d in dp.devs] + ([dp.vuelo] if dp.pestanas else []))
            lin.append(t("Envolvente exterior: {x:.2f} x {y:.2f} x {z:.2f} mm",
                         x=2 * (dp.cont.a + Fm), y=2 * (dp.cont.b + Fm), z=dp.altura))
            nom = t({"paso": "el paso", "altura": "la altura total", "margen_sup": "el margen superior",
                     "margenes": "los dos márgenes"}.get(c.cota_calculada, "?"))
            lin.append(t("Altura {h:.3f} mm, margen inferior {mi:.3f}, superior {ms:.3f} (se calcula {nom})",
                         h=dp.altura, mi=dp.margen_inf, ms=dp.margen_sup, nom=nom))
        if c.nervios > 0 and dp.nervios:
            hs = {n[0][1]: n[4] for n in dp.nervios}
            altos = ", ".join(t("{h:.2f} mm en ±{e}", h=h, e=e) for e, h in sorted(hs.items()))
            lin.append(t("Nervios: {n} por cara de {a:g} mm, alto {altos} (núcleo {w:.2f} x {d:.2f}, holgura {g:g})",
                         n=c.nervios, a=dp.nervio_ancho, altos=altos, w=dp.nucleo[0], d=dp.nucleo[1],
                         g=c.nervio_holgura))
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

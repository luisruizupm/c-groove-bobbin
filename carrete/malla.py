"""
Construcción de la malla del carrete con manifold3d (booleanas robustas, salida estanca).

pieza = (pared + nervios)  U  sum_i [ prisma_i - cuña_inf_i - cuña_sup_i - ranura_i ]  U  pestañas
        -  chaflanes de los nervios  -  ranuras de brida

Los nervios van en la misma sección 2D que la pared (una sola extrusión: sin caras coplanarias
en z = 0 y z = altura) y sus chaflanes se quitan con cuñas que sobresalen de la pieza.
"""
from __future__ import annotations

import math
import struct
import time

import numpy as np
import manifold3d as mf

from .modelo import Carrete, Disposicion, calcular, rect_redondeado, ext_ranura
from .idioma import t as tr


# --------------------------------------------------------------------------------------
# Barrido genérico a lo largo de la guía
# --------------------------------------------------------------------------------------
def barrido(cont, dc, sig, pu, pz, pabs=None):
    """Barre un perfil convexo (pu, pz) definido en el plano vertical (u normal a la pared,
    z vertical) a lo largo de la guía del devanado dc: s = s0 + dirn*sigma, z = z del eje del
    cable (pendiente constante sobre él), con prolongaciones rectas fuera de [0, sN]
    (Contorno.marco_guia).

    pu, pz : arrays (K,) del perfil cerrado (sin repetir el primer punto).
    pabs   : bool (K,) -> si True, pz es una z absoluta (no relativa a la guía).
    Devuelve un Manifold."""
    sig = np.asarray(sig, float)
    pu = np.asarray(pu, float); pz = np.asarray(pz, float)
    K = len(pu); M = len(sig)
    if pabs is None:
        pabs = np.zeros(K, bool)
    P, N, _, zc = cont.marco_guia(dc.s0, dc.dirn, dc.z0, dc.p, dc.uc, dc.sN, sig)
    XY = P[:, None, :] + pu[None, :, None] * N[:, None, :]          # (M,K,2)
    Z = np.where(pabs[None, :], pz[None, :], zc[:, None] + pz[None, :])  # (M,K)
    V = np.concatenate([XY.reshape(-1, 2), Z.reshape(-1, 1)], 1)
    # centros de las tapas
    cu, cz = pu.mean(), pz.mean()
    cabs = bool(pabs.any())
    caps = []
    for m in (0, M - 1):
        xy = P[m] + cu * N[m]
        zz = (np.where(pabs, pz, zc[m] + pz)).mean()
        caps.append([xy[0], xy[1], zz])
    V = np.vstack([V, np.array(caps)])
    c0, c1 = M * K, M * K + 1

    m = np.arange(M - 1)[:, None]
    j = np.arange(K)[None, :]
    jn = (j + 1) % K
    a = (m * K + j).ravel(); b = (m * K + jn).ravel()
    c = ((m + 1) * K + jn).ravel(); d = ((m + 1) * K + j).ravel()
    lados = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    jj = np.arange(K)
    tapa0 = np.stack([np.full(K, c0), (jj + 1) % K, jj], 1)
    e = (M - 1) * K
    tapa1 = np.stack([np.full(K, c1), e + jj, e + (jj + 1) % K], 1)
    T = np.concatenate([lados, tapa0, tapa1]).astype(np.uint64)

    # orientación: volumen con signo
    v0, v1, v2 = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    vol = np.einsum("ij,ij->i", v0, np.cross(v1, v2)).sum() / 6.0
    if vol < 0:
        T = T[:, ::-1].copy()
    malla = mf.Mesh64(vert_properties=np.ascontiguousarray(V, dtype=np.float64),
                      tri_verts=np.ascontiguousarray(T, dtype=np.uint64))
    r = mf.Manifold(malla)
    if r.status() != mf.Error.NoError:
        raise RuntimeError(tr("Barrido no válido: {s}", s=r.status()))
    return r


def prisma_anular(cont, u_in, u_out, z_a, z_b, fase=0.5):
    cs = mf.CrossSection([cont.poligono(u_out, fase), cont.poligono(u_in, fase)], mf.FillRule.EvenOdd)
    return mf.Manifold.extrude(cs, z_b - z_a).translate([0.0, 0.0, z_a])


def _marco_nervio(Pf, N, t0):
    """Matriz (q, z, w) -> P = Pf - q*N + (t0 + w)*T, z  con T = (-Ny, Nx)."""
    T = (-N[1], N[0])
    return np.array([[-N[0], 0.0, T[0], Pf[0] + t0 * T[0]],
                     [-N[1], 0.0, T[1], Pf[1] + t0 * T[1]],
                     [0.0, 1.0, 0.0, 0.0]])


def nervio_2d(Pf, N, t, h, ancho, e_in):
    """Rectángulo en planta del nervio de la cara interior de normal exterior N (Pf = punto de
    esa cara en el eje), centrado en t a lo largo de T = (-Ny, Nx): de q = -e_in (dentro de la
    pared) a q = h (hacia el núcleo)."""
    N = np.asarray(N, float); T = np.array([-N[1], N[0]])
    P = [Pf - q * N + s * T for q, s in ((-e_in, t - ancho / 2), (h, t - ancho / 2),
                                         (h, t + ancho / 2), (-e_in, t + ancho / 2))]
    return mf.CrossSection([np.array(P)], mf.FillRule.EvenOdd)


def cunas_chaflan(Pf, N, t, h, ch, ancho, H):
    """Cuñas que quitan los chaflanes de 45° (tamaño ch) de la punta del nervio en z = 0 y z = H.
    Sobresalen de la pieza por abajo/arriba, por la punta y 0,05 mm por los lados (no hay caras
    coplanarias); solo tocan material del nervio porque el plano del chaflán pasa por q >= 0."""
    d = 0.05
    abajo = [(h - ch - 1.0, -1.0), (h + 1.0, -1.0), (h + 1.0, ch + 1.0)]
    arriba = [(q, H - z) for q, z in abajo]
    M = _marco_nervio(Pf, N, t - ancho / 2 - d)
    return [mf.Manifold.extrude(mf.CrossSection([np.array(tri, float)], mf.FillRule.EvenOdd), ancho + 2 * d)
            .transform(M) for tri in (abajo, arriba)]


def caja_orientada(centro, T, N, tam):
    """Caja de tamaño (tangencial, radial, vertical) centrada en 'centro' con ejes T, N, Z."""
    base = mf.Manifold.cube(list(tam), center=True)
    Mt = np.array([[T[0], N[0], 0.0, centro[0]],
                   [T[1], N[1], 0.0, centro[1]],
                   [0.0, 0.0, 1.0, centro[2]]])
    return base.transform(Mt)


# --------------------------------------------------------------------------------------
# Pieza completa
# --------------------------------------------------------------------------------------
def construir(c: Carrete, dp: Disposicion | None = None, log=print):
    t0 = time.time()
    if dp is None:
        dp = calcular(c)
    if not dp.ok:
        raise ValueError("\n".join(dp.errores))
    cont = dp.cont
    L = cont.L

    # Pared, con los nervios interiores en la misma sección (arrancan dentro de la pared,
    # q = -pared/2, para unirse a ella); los chaflanes se quitan al final con cuñas
    ext = cont.poligono(0.0, 0.25)
    inn = rect_redondeado(c.ancho_int / 2, c.fondo_int / 2, dp.r_int, c.res_angulo)
    seccion = mf.CrossSection([ext, inn], mf.FillRule.EvenOdd)
    cunas = []
    if dp.nervios:
        rects = []
        for (cara, nx, ny, t, h, ch) in dp.nervios:
            Pf = np.array([nx, ny], float) * (c.ancho_int / 2 if nx else c.fondo_int / 2)
            rects.append(nervio_2d(Pf, (nx, ny), t, h, dp.nervio_ancho, 0.5 * c.pared))
            if ch > 1e-6:
                cunas += cunas_chaflan(Pf, (nx, ny), t, h, ch, dp.nervio_ancho, dp.altura)
        seccion = mf.CrossSection.batch_boolean([seccion] + rects, mf.OpType.Add)
    pared = mf.Manifold.extrude(seccion, dp.altura)

    bandas = []
    nseg = max(12, int(c.res_circulo)) | 1
    # polígono circunscrito (la ranura nunca es menor que la nominal) con un vértice en el
    # fondo (phi = pi, lo más cerca de la pared): con fondo_c = 0 el tubo corta la cara de la
    # pared en vez de quedar tangente. nseg impar: no hay vértices en phi = ±90°, así con
    # C de 180° ningún vértice cae exactamente sobre la superficie exterior u = F.
    phi = np.pi + 2 * np.pi * np.arange(nseg) / nseg
    k_circ = 1.0 / math.cos(math.pi / nseg)
    for dc in dp.devs:
        u_lo, u_hi = -dp.eps - 0.3, dc.F + 0.3
        sN = dc.sN
        helic = c.extremos == "helicoidal"
        # con extremos helicoidales el prisma sobresale 0.01 mm: las cuñas se lo comen y se
        # evita que la arista de arranque de la rampa quede contenida en la cara del prisma
        dz = 0.01 if helic else 0.0
        banda = prisma_anular(cont, -dp.eps, dc.F, dc.env_inf - dz, dc.env_sup + dz)
        quitar = []
        if helic:
            # cuña inferior: bajo z_guia - p/2 en la primera vuelta (dos medias vueltas)
            pu = [u_lo, u_hi, u_hi, u_lo]
            # los bordes libres se retranquean dl: con 1 vuelta exacta el principio y el final
            # de la vuelta se tocarían en una línea (arista no variedad)
            dl = min(0.05, 0.01 * dc.p)
            pz = [dc.env_inf - 1.0, dc.env_inf - 1.0, -dc.p / 2 + dl, -dc.p / 2 + dl]
            pabs = np.array([True, True, False, False])
            # la 1ª media cuña empieza un poco antes de s0 (ahí no hay material que dañar):
            # así su tapa no es coplanaria con la tapa final de la 2ª (el escalón)
            dsig = min(0.5, 0.01 * L)
            for sa, sb in ((-dsig, L / 2), (L / 2, L)):
                sig = cont.muestras_sigma(dc.s0, dc.dirn, sa, sb)
                quitar.append(barrido(cont, dc, sig, pu, pz, pabs))
            # cuña superior: sobre z_guia + p/2 en la última vuelta
            pz = [dc.p / 2 - dl, dc.p / 2 - dl, dc.env_sup + 1.0, dc.env_sup + 1.0]
            pabs = np.array([False, False, True, True])
            for sa, sb in ((sN - L, sN - L / 2), (sN - L / 2, sN + dsig)):
                sig = cont.muestras_sigma(dc.s0, dc.dirn, sa, sb)
                quitar.append(barrido(cont, dc, sig, pu, pz, pabs))
        # ranura (tubo circular), prolongada recta por la tangente en los dos extremos
        ext_s = ext_ranura(c, cont, dc.rg, dc.uc, dc.F, L)
        sig = cont.muestras_sigma(dc.s0, dc.dirn, -ext_s, sN + ext_s)
        pu = dc.uc + k_circ * dc.rg * np.cos(phi)
        pz = k_circ * dc.rg * np.sin(phi)
        quitar.append(barrido(cont, dc, sig, pu, pz))
        banda = mf.Manifold.batch_boolean([banda] + quitar, mf.OpType.Subtract)
        bandas.append(banda)

    # pestañas horizontales: desplazamiento del rectángulo exterior de la pared
    pestanas = [prisma_anular(cont, -dp.eps, dp.vuelo, za, zb, 0.75) for za, zb in dp.pestanas]

    pieza = mf.Manifold.batch_boolean([pared] + bandas + pestanas, mf.OpType.Add)

    cajas = []
    if dp.ventanas:
        # pasantes: simétricas respecto al plano medio de la pared, Fm + 1 mm a cada lado más
        # allá de las caras (igual que el Pocket simétrico de CATIA y la extrusión de Fusion)
        Fm = max(d.F for d in dp.devs)
        u_a, u_b = -c.pared - Fm - 1.0, Fm + 1.0
        for (s, zc, i, tipo) in dp.ventanas:
            P, N, T = cont.evaluar(s)
            P, N, T = P[0], N[0], T[0]
            um = 0.5 * (u_a + u_b)
            centro = (P[0] + um * N[0], P[1] + um * N[1], zc)
            cajas.append(caja_orientada(centro, T, N, (dp.w_vent, u_b - u_a, dp.h_vent)))
    if cajas or cunas:
        pieza = mf.Manifold.batch_boolean([pieza] + cunas + cajas, mf.OpType.Subtract)

    if pieza.status() != mf.Error.NoError or pieza.is_empty():
        raise RuntimeError(tr("Fallo en las booleanas: {s}", s=pieza.status()))
    log(tr("Malla: {n} triángulos, volumen {v:.2f} cm³, género {g}, {t:.2f} s", n=pieza.num_tri(),
          v=pieza.volume() / 1000, g=pieza.genus(), t=time.time() - t0))
    return pieza


# --------------------------------------------------------------------------------------
# Exportación
# --------------------------------------------------------------------------------------
def malla_numpy(pieza):
    m = pieza.to_mesh64() if hasattr(pieza, "to_mesh64") else pieza.to_mesh()
    V = np.asarray(m.vert_properties)[:, :3].astype(np.float64)
    T = np.asarray(m.tri_verts).astype(np.int64)
    return V, T


def verificar_stl(V, T):
    """Comprueba la malla tal como queda en el STL (coordenadas float32, vértices fusionados
    por posición): toda arista dirigida aparece una sola vez y tiene su opuesta, y no hay
    triángulos degenerados. Devuelve (ok, mensaje)."""
    V32 = V.astype(np.float32)
    _, inv = np.unique(V32, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    T2 = inv[T]
    nv = int(inv.max()) + 1
    degen = int(np.sum((T2[:, 0] == T2[:, 1]) | (T2[:, 1] == T2[:, 2]) | (T2[:, 0] == T2[:, 2])))
    a = np.concatenate([T2[:, 0], T2[:, 1], T2[:, 2]]).astype(np.int64)
    b = np.concatenate([T2[:, 1], T2[:, 2], T2[:, 0]]).astype(np.int64)
    k = np.sort(a * nv + b)
    rep = int(np.sum(k[1:] == k[:-1]))
    kr = b * nv + a
    sin_par = int(np.sum(~np.isin(kr, k)))
    ok = degen == 0 and rep == 0 and sin_par == 0
    if ok:
        return True, tr("STL estanco y variedad (verificado en float32)")
    return False, tr("STL con defectos: {a} triángulos degenerados, {b} aristas repetidas, {c} sin pareja",
                    a=degen, b=rep, c=sin_par)


def guardar_stl(pieza, ruta, nombre="carrete"):
    V, T = malla_numpy(pieza)
    tri = V[T]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    n = np.divide(n, ln, out=np.zeros_like(n), where=ln > 0)
    rec = np.zeros(len(T), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"] = n
    rec["v"] = tri
    with open(ruta, "wb") as f:
        cab = (f"{nombre} - generado por carrete.py").encode("ascii", "replace")[:80]
        f.write(cab.ljust(80, b" "))
        f.write(struct.pack("<I", len(T)))
        f.write(rec.tobytes())
    return len(T)


def seccion_vertical(pieza, eje: str, valor: float = 0.0):
    """Sección por el plano x=valor (eje='x') o y=valor (eje='y').
    Devuelve lista de polígonos (n,2) en coordenadas (coordenada horizontal, z)."""
    if eje == "x":
        # plano x = valor  -> rotamos para que x pase a ser z
        M = np.array([[0, 1, 0, 0], [0, 0, 1, 0], [1, 0, 0, -valor]], float)   # (y, z, x-valor)
    else:
        M = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, 1, 0, -valor]], float)   # (x, z, y-valor)
    cs = pieza.transform(M).slice(0.0)
    return [np.asarray(p) for p in cs.to_polygons()]


def seccion_horizontal(pieza, z):
    return [np.asarray(p) for p in pieza.slice(z).to_polygons()]

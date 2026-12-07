"""Render rápido de una malla a imagen PIL (algoritmo del pintor, sombreado Lambert)."""
from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .idioma import t


def _rot(az, el):
    az, el = math.radians(az), math.radians(el)
    Rz = np.array([[math.cos(az), -math.sin(az), 0], [math.sin(az), math.cos(az), 0], [0, 0, 1]])
    Rx = np.array([[1, 0, 0], [0, math.cos(el), -math.sin(el)], [0, math.sin(el), math.cos(el)]])
    return Rx @ Rz


def _fuente(tam):
    try:
        return ImageFont.truetype("arial.ttf", tam)
    except OSError:
        return ImageFont.load_default()


# Colores habituales en CAD: X rojo, Y verde, Z azul
COLOR_EJES = ((205, 40, 40), (30, 150, 50), (40, 80, 210))


def dibujar_ejes(img, az, el):
    """Triedro X/Y/Z en la esquina inferior izquierda, girado igual que la pieza en render()."""
    W, H = img.size
    L = max(22.0, min(60.0, 0.08 * min(W, H)))
    o = (14 + L, H - 14 - L)
    R = _rot(az, el)
    d = ImageDraw.Draw(img)
    f = _fuente(max(11, int(L * 0.36)))
    # cada eje es una columna de R; primero el más lejano (profundidad = componente y de la cámara)
    for i in sorted(range(3), key=lambda i: -R[1, i]):
        ux, uy = R[0, i], -R[2, i]
        tip = (o[0] + L * ux, o[1] + L * uy)
        col = COLOR_EJES[i]
        d.line([o, tip], fill=col, width=max(2, int(L / 18)))
        lp = math.hypot(ux, uy)
        if lp > 0.15:   # punta de flecha si el eje no apunta casi hacia la cámara
            ax_, ay_ = ux / lp, uy / lp
            a = 0.22 * L
            b = (tip[0] - a * ax_, tip[1] - a * ay_)
            n = (-ay_ * a * 0.45, ax_ * a * 0.45)
            d.polygon([tip, (b[0] + n[0], b[1] + n[1]), (b[0] - n[0], b[1] - n[1])], fill=col)
        if lp > 0.3:    # rótulo un poco más allá de la punta
            pos = (o[0] + (L + 0.3 * L / lp) * ux, o[1] + (L + 0.3 * L / lp) * uy)
        else:           # eje casi de frente: círculo en el origen y rótulo abajo a la izquierda
            rc = 0.12 * L
            d.ellipse([o[0] - rc, o[1] - rc, o[0] + rc, o[1] + rc], outline=col, width=2)
            pos = (o[0] - 0.35 * L, o[1] + 0.35 * L)
        d.text(pos, "XYZ"[i], fill=col, font=f, anchor="mm")
    return img


def render(V, T, az=35.0, el=25.0, W=700, H=600, color=(120, 170, 220), fondo=(250, 250, 250), ejes=True):
    """Imagen de la malla (V, T) vista con azimut az y elevación el. Con ejes=True dibuja el
    triedro X/Y/Z en una esquina."""
    img = Image.new("RGB", (W, H), fondo)
    if V is None or len(T) == 0:
        return img
    R = _rot(az, el)
    c = 0.5 * (V.max(0) + V.min(0))
    P = (V - c) @ R.T
    r = np.linalg.norm(V - c, axis=1).max()
    esc = 0.47 * min(W, H) / r
    sx = W / 2 + esc * P[:, 0]
    sy = H / 2 - esc * P[:, 2]
    tri = P[T]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    ln = np.linalg.norm(n, axis=1)
    ok = ln > 1e-12
    n[ok] /= ln[ok, None]
    vis = ok & (n[:, 1] < 0)          # cámara en -y mirando +y
    luz = np.array([-0.4, -0.7, 0.6]); luz /= np.linalg.norm(luz)      # hacia la luz principal
    luz2 = np.array([0.6, -0.3, -0.3]); luz2 /= np.linalg.norm(luz2)   # luz de relleno
    s = 0.25 + 0.65 * np.clip(n @ luz, 0, 1) + 0.18 * np.clip(n @ luz2, 0, 1)
    s = np.clip(s, 0, 1.1)
    prof = tri[:, :, 1].mean(1)
    idx = np.where(vis)[0]
    idx = idx[np.argsort(-prof[idx])]
    d = ImageDraw.Draw(img)
    cols = np.clip(np.array(color, float)[None, :] * s[idx, None], 0, 255).astype(int).tolist()
    pts = np.stack([sx[T[idx]], sy[T[idx]]], -1).tolist()   # (n,3,2)
    poly = d.polygon
    for q, cc in zip(pts, cols):
        cc = tuple(cc)
        poly([tuple(q[0]), tuple(q[1]), tuple(q[2])], fill=cc, outline=cc)
    if ejes:
        dibujar_ejes(img, az, el)
    return img


# (azimut, elevación, rótulo): con render(), az = 35 deja a la vista las caras -X (izquierda) y
# -Y (derecha); az = 215 las +X (izquierda) y +Y (derecha); la planta tiene +X a la derecha y +Y arriba.
VISTAS_PREVIA = ((35.0, 25.0, "caras -X (izq.) y -Y (dcha.)"), (215.0, 25.0, "caras +X (izq.) y +Y (dcha.)"),
                 (0.0, 89.0, "planta desde +Z (+X dcha., +Y arriba)"))


def vista_previa(pieza, ruta=None, lado=520):
    """Imagen con tres vistas de la pieza (manifold3d): dos isométricas opuestas y la planta.
    Si se da ruta, la guarda (PNG). Devuelve la imagen PIL."""
    from .malla import malla_numpy
    V, _ = malla_numpy(pieza)
    dim = float(np.ptp(V, axis=0).max())
    V, T = malla_numpy(pieza.refine_to_length(dim / 60))   # el pintor necesita triángulos pequeños
    img = Image.new("RGB", (lado * len(VISTAS_PREVIA), lado + 24), (250, 250, 250))
    d = ImageDraw.Draw(img)
    fuente = _fuente(15)
    for i, (az, el, txt) in enumerate(VISTAS_PREVIA):
        img.paste(render(V, T, az, el, lado, lado), (i * lado, 24))
        d.text((i * lado + 8, 4), t(txt), fill=(60, 60, 60), font=fuente)
    if ruta:
        img.save(ruta)
    return img

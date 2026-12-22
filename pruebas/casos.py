"""Generador de carretes aleatorios para las pruebas (casos(semilla, n) -> {k: Carrete}).

Cubre todas las opciones: formas rectangular, redonda (circular o elíptica) y poligonal (regular
o con vértices dados), 1-3 devanados, caras y sentidos, pasos y separaciones por devanado,
las cuatro cotas calculadas, extremos helicoidal/plano, pestañas, bridas y nervios con núcleo
dado o automático, holgura positiva/nula/negativa. Muchos casos salen no válidos a propósito
(los devanados no caben, etc.): las pruebas comprueban que las tres implementaciones coinciden
también en eso.
"""
from __future__ import annotations

import os
import random
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

from carrete.modelo import CARAS, COTAS, Carrete, Devanado      # noqa: E402


def _base(seed, n):
    random.seed(seed)
    out = {}
    for k in range(n):
        nd = random.choice([1, 1, 2, 3])
        devs = [Devanado(vueltas=round(random.uniform(1, 25) * random.choice([1, 2])) / 2,
                         sentido=random.choice("DI"), cara_inicio=random.choice(CARAS),
                         cara_fin=random.choice(("auto",) + CARAS),
                         diam_cable=random.choice([None, None, random.uniform(0.8, 5)]),
                         bridas_inicio=random.random() < 0.7, bridas_fin=random.random() < 0.7)
                for _ in range(nd)]
        c = Carrete(ancho_int=random.uniform(8, 90), fondo_int=random.uniform(8, 90), pared=random.uniform(0.6, 3),
                    radio_ext=1, altura=random.uniform(20, 160), diam_cable=random.uniform(0.5, 5),
                    holgura=random.uniform(0, 0.4), fondo_c=random.choice([0, random.uniform(0, 1.5)]),
                    angulo_c=random.choice([180, random.uniform(150, 250)]),
                    extremos=random.choice(["helicoidal", "plano"]), margen_inf=random.uniform(1, 8),
                    margen_sup=random.uniform(1, 8), sep_devanados=random.uniform(2, 10),
                    res_angulo=random.choice([3, 5, 10]), pestana_inf=random.random() < 0.4,
                    pestana_sup=random.random() < 0.4, pestana_entre=random.random() < 0.4,
                    pestana_vuelo=random.uniform(0.5, 8), pestana_espesor=random.uniform(0.6, 2),
                    brida_ancho=random.uniform(2, 5), brida_espesor=random.uniform(0.8, 1.5),
                    brida_dist=random.uniform(0, 3), res_circulo=random.choice([16, 32, 40, 48]), devanados=devs)
        c.radio_ext = random.choice([random.uniform(0.5, min(c.ancho_int, c.fondo_int) / 2 + c.pared),
                                     c.pared, 2 * c.pared])
        out[k] = c
    return out


def casos(seed: int, n: int = 120) -> dict:
    out = _base(seed, n)
    random.seed(seed + 1000)
    for c in out.values():
        c.cota_calculada = random.choice(COTAS)
        for d in c.devanados:
            d.paso = random.choice([None, random.uniform(1, 12)])
            d.sep_siguiente = random.choice([None, random.uniform(0.5, 10)])
        c.nervios = random.choice([0, 0, 1, 1, 2, 3])
        c.nervio_ancho = random.uniform(0.5, 4)
        c.nucleo_ancho = random.choice([0, 0, c.ancho_int - random.uniform(-0.5, 4)])
        c.nucleo_fondo = random.choice([0, 0, c.fondo_int - random.uniform(-0.5, 4)])
        c.nervio_holgura = random.choice([0.1, 0, -0.1, random.uniform(0, 0.5)])
        c.nervio_chaflan = random.choice([0, 0.5, random.uniform(0, 3)])
    random.seed(seed + 2000)
    for c in out.values():
        _forma(c, random.random())
    return out


def _forma(c, x):
    """Cambia a redondo o poligonal parte de los casos (x aleatorio en [0, 1))."""
    if x < 0.4:
        return
    if x < 0.7:
        c.forma = "redondo"
        c.diam_int = random.uniform(8, 90)
        c.diam_int_y = random.choice([0, 0, c.diam_int * random.uniform(0.5, 1.5)])
        dmin = min(c.diam_int, c.diam_int_y or c.diam_int)
        c.nucleo_ancho = random.choice([0, dmin - random.uniform(-0.5, 8)])
        c.nervios = random.choice([0, 0, 3, 4, 6, 8])
        caras = list(CARAS)
    else:
        c.forma = "poligonal"
        c.radio_ext = random.choice([random.uniform(0.3, 5), c.pared, 2 * c.pared])
        if random.random() < 0.6:
            c.lados = random.randint(3, 10)
            c.entrecaras_int = random.uniform(10, 90)
            n, din = c.lados, c.entrecaras_int
        else:
            n = random.randint(3, 8)
            a, b = random.uniform(8, 45), random.uniform(8, 45)
            x0, y0 = random.uniform(-0.2, 0.2) * a, random.uniform(-0.2, 0.2) * b
            ang = sorted(random.uniform(0, 360) for _ in range(n))
            import math
            c.vertices = "; ".join(f"{x0 + a * math.cos(math.radians(t)):.4f} {y0 + b * math.sin(math.radians(t)):.4f}"
                                   for t in ang)
            din = 2 * min(a, b) * math.cos(math.pi / n)
        c.nucleo_ancho = random.choice([0, din - random.uniform(-0.5, 8)])
        caras = [str(k + 1) for k in range(n)] + list(CARAS)
    for d in c.devanados:
        d.cara_inicio = random.choice(caras)
        d.cara_fin = random.choice(["auto", "auto"] + caras)

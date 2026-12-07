"""Generador de carretes aleatorios para las pruebas (casos(semilla, n) -> {k: Carrete}).

Cubre todas las opciones: 1-3 devanados, caras y sentidos, pasos y separaciones por devanado,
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
    return out

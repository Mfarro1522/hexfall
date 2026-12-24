"""Cuando empieza y cuando termina una orden, con niveles de sonido inventados (no graba)."""
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from voz import Detector

random.seed(4)


def corre(tramos, **k):
    """(segundos, dB de ruido) o (segundos, dB de voz, True): la voz baja 20 dB entre silabas."""
    d, t = Detector(**k), 0.0
    for dura, db, *voz in tramos:
        for _ in range(int(dura / 0.05)):
            t += 0.05
            silaba = -10 + 10 * math.sin(t * 2 * math.pi * 4) if voz else 0
            if (r := d.poner(t, db + silaba + random.uniform(-3, 3))) != "sigue":
                return r, round(t, 1)
    return "sigue", round(t, 1)


CASOS = [  # (nombre, tramos, resultado, entre que segundos)
    ("una orden normal", [(1, -62), (2.5, -28, True), (5, -62)], "fin", (4.5, 5.2)),
    ("empieza a hablar en seguida", [(2, -28, True), (5, -62)], "fin", (3, 3.6)),
    ("orden larga sin pausas desde el principio", [(12, -28, True), (5, -62)], "fin", (13, 13.6)),
    ("pausa corta en medio", [(0.6, -60), (1, -30, True), (0.8, -60), (1.5, -30, True), (5, -60)], "fin", (4.9, 5.7)),
    ("habitacion con ruido", [(1, -42), (2, -20, True), (5, -42)], "fin", (4, 4.8)),
    ("nadie habla", [(12, -62)], "nada", (6.9, 7.3)),
    ("ruido constante", [(12, -38)], "nada", (6.9, 7.3)),
    ("un golpe en la mesa", [(1, -62), (0.1, -20), (12, -62)], "nada", (6.9, 7.3)),
    ("un video de fondo cuando ya has terminado", [(0.5, -45, True), (2.5, -24, True), (15, -45, True)], "fin", (4, 5.2)),
    ("bajas la voz al final de la frase", [(1, -62), (2, -26, True), (1.2, -34, True), (5, -62)], "fin", (5.2, 6.2)),
    ("voz baja", [(1, -66), (2, -42, True), (5, -66)], "fin", (4, 4.8)),
]
mal = 0
for nombre, tramos, esperado, (a, b) in CASOS:
    r, t = corre(tramos)
    ok = r == esperado and a <= t <= b
    mal += not ok
    print("BIEN" if ok else "MAL ", nombre, r, t)
sys.exit(mal)

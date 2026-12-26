"""Símbolo de Hexfall. El cristal se genera una vez, la onda se dibuja al hablar."""

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

BASE = Path(__file__).resolve().parent / "iconos" / "cristal.png"


def cristal(lado):
    """Luz y pliegues del cristal en coordenadas polares, sin mapas de bits externos."""
    from math import atan2, cos, sin, sqrt, exp

    def mezcla(a, b, t):
        t = min(1, max(0, t))
        return tuple(x + (y-x)*t for x, y in zip(a, b))

    def luz(x, y):
        r, a = sqrt(x*x + y*y), atan2(y, x)
        ritmo = 5*a + 2.2
        borde = 0.897 + 0.074*cos(ritmo) - 0.014*cos(2*ritmo+0.8)
        u = r/borde
        if u > 1:
            return (0, 0, 0, 0)
        # El giro de la luz cambia antes que la silueta.
        onda = sin(ritmo + 5.2*(1-u))
        v = u + 0.10*onda
        color = mezcla((82, 227, 248), (92, 70, 223), 0.46 + 0.48*y + 0.31*x)
        color = mezcla(color, (63, 115, 255), exp(-((v-0.74)/0.23)**2)*0.62)
        color = mezcla(color, (206, 166, 255), exp(-((x-0.5)**2+(y-0.32)**2)/0.14)*0.95)
        color = mezcla(color, (222, 253, 255), exp(-((x+0.31)**2+(y+0.53)**2)/0.20)*0.84)
        color = mezcla(color, (199, 233, 255), exp(-((v/0.63)**3))*0.98)
        color = mezcla(color, (224, 255, 255), (0.5+0.5*onda)**2 * u**1.4 * 0.83)
        # Luz reflejada por el borde y línea de Fresnel.
        color = mezcla(color, (25, 66, 171), exp(-((u-0.96)/0.045)**2)*0.23)
        color = mezcla(color, (240, 254, 255), exp(-((u-0.971)/0.026)**2)*(0.48 - 0.34*y))
        color = mezcla(color, (247, 255, 255), exp(-((v-0.82)/0.052)**2)*max(0, -y)*0.88)
        return (*map(round, color), round(255*min(1, (1-u)*lado/2)))

    im = Image.new("RGBA", (lado, lado))
    im.putdata([luz((2*x+1)/lado-1, (2*y+1)/lado-1) for y in range(lado) for x in range(lado)])
    return im


@lru_cache(32)
def _fondo(lado):
    with Image.open(BASE) as im:
        return im.resize((lado, lado), Image.Resampling.LANCZOS)


@lru_cache(96)
def logo(lado, pulso=0):
    """Tres trazos de tinta. Cambian con el nivel de voz y se simplifican a tamaño pequeño."""
    n = min(lado*4, 512)
    k = n/64
    fondo = _fondo(n).copy()
    onda = Image.new("L", (n, n))
    d = ImageDraw.Draw(onda)
    mini = lado <= 24
    r = (3.45 if mini else 3.1)*k
    for i, alto in enumerate((13, 26, 18)):
        h = (alto + pulso*(1.1, 0.68, 0.8)[i]) * (1.18 if mini else 1)
        x = (32+(i-1)*(10.9 if mini else 9.65))*k
        y = (32 + (1, 0, -1)[i])*k
        d.rounded_rectangle((x-r, y-h*k/2, x+r, y+h*k/2), r, fill=255)
    onda = onda.rotate(-12, Image.Resampling.BICUBIC)
    if not mini:
        sombra = Image.new("RGBA", (n, n), "#193986")
        sombra.putalpha(onda.filter(ImageFilter.GaussianBlur(1.3*k)).point(lambda v: v//2))
        fondo.alpha_composite(sombra, (0, round(1.25*k)))
    tinta = ImageOps.colorize(Image.linear_gradient("L").resize((n, n)), "#4368A8", "#000F2C")
    fondo.paste(tinta, mask=onda)
    return fondo.resize((lado, lado), Image.Resampling.LANCZOS)

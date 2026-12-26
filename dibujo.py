"""Como se ve Hexfall: el hexagono, su etiqueta, el puntero y los iconos. Solo Pillow."""

import math
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

# estado: (color, color claro, nombre)
ESTADOS = {
    "reposo": ("#5E5E5E", "#EFEFEF", "En reposo"),
    "escucha": ("#0F6E56", "#E1F5EE", "Escuchando"),
    "piensa": ("#A8650F", "#FAEEDA", "Pensando"),
    "trabaja": ("#C04A22", "#FAECE7", "Trabajando"),
    "pregunta": ("#534AB7", "#EEEDFE", "Te pregunta"),
    "listo": ("#3B6D11", "#EAF3DE", "Listo"),
    "error": ("#A32D2D", "#FCEBEB", "Problema"),
}
ANCHO, ALTO, HEX = 440, 160, 64  # a escala 1
INVITA = "Habla o escribe…"
CUADROS = 24  # posiciones del anillo al girar
SS = 4  # se dibuja a 4x y se reduce: bordes suaves


@lru_cache(None)
def fuente(px: int, negrita: bool = False):
    return ImageFont.truetype(f"C:/Windows/Fonts/{'segoeuib' if negrita else 'segoeui'}.ttf", px)


def _vertices(c: float, r: float):
    return [(c + r * math.sin(math.radians(60 * i)), c - r * math.cos(math.radians(60 * i))) for i in range(6)]


def _signo(d: ImageDraw.ImageDraw, estado: str, c: float, u: float, color: str) -> None:
    """El dibujo del centro. u: unidad (1/64 del hexagono)."""
    def linea(*p, g=3.4):
        q = [(c + x * u, c + y * u) for x, y in p]
        d.line(q, fill=color, width=round(g * u), joint="curve")
        for x, y in (q[0], q[-1]):
            r = g * u / 2
            d.ellipse((x - r, y - r, x + r, y + r), fill=color)

    if estado == "escucha":
        d.rounded_rectangle((c - 4.5 * u, c - 12 * u, c + 4.5 * u, c + 3 * u), 4.5 * u, fill=color)
        d.arc((c - 9 * u, c - 9 * u, c + 9 * u, c + 8 * u), 15, 165, fill=color, width=round(2.8 * u))
        linea((0, 8), (0, 12), g=2.8)
    elif estado == "piensa":
        for x in (-8, 0, 8):
            d.ellipse((c + (x - 2.4) * u, c - 2.4 * u, c + (x + 2.4) * u, c + 2.4 * u), fill=color)
    elif estado == "trabaja":
        d.polygon([(c + x * u, c + y * u) for x, y in ((-8, -11), (11, -1), (2, 2), (-3, 11))], fill=color)
    elif estado == "pregunta":
        f = fuente(round(27 * u), True)
        d.text((c, c - u), "?", fill=color, font=f, anchor="mm")
    elif estado == "listo":
        linea((-9, 0), (-3, 7), (9, -7))
    elif estado == "error":
        linea((0, -10), (0, 2))
        d.ellipse((c - 2.2 * u, c + 7 * u, c + 2.2 * u, c + 11.4 * u), fill=color)
    else:  # reposo: un hexagono que cae
        d.polygon([(x, y + 2 * u) for x, y in _vertices(c, 8 * u)], outline=color, width=round(2.8 * u))


@lru_cache(400)
def hexagono(estado: str, lado: int, cuadro: int = 0, pulso: int = 0) -> Image.Image:
    """Un hexagono de `lado` px. cuadro: giro del anillo; pulso 0-10: el volumen de tu voz."""
    fondo, claro, _ = ESTADOS[estado]
    n = lado * SS
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c, u = n / 2, n / 64
    v = _vertices(c, (28 + pulso * 0.2) * u)
    # Anillo de seis tramos: uno por lado, que avanzan al girar.
    grosor, fase = round((3 + pulso * 0.12) * u), cuadro / CUADROS
    for i in range(6):
        a, b = v[i], v[(i + 1) % 6]
        for t0, t1 in ((fase, fase + 0.68),):
            tramos = [(t0, min(t1, 1.0))] + ([(0.0, t1 - 1.0)] if t1 > 1 else [])
            for s, e in tramos:
                p = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for t in (s, e)]
                d.line(p, fill=fondo, width=grosor)
                for x, y in p:
                    d.ellipse((x - grosor / 2, y - grosor / 2, x + grosor / 2, y + grosor / 2), fill=fondo)
    r = 3 * u
    dentro = _vertices(c, 21.5 * u - r)
    d.polygon(dentro, fill=fondo)
    d.line([*dentro, dentro[0], dentro[1]], fill=fondo, width=round(2 * r), joint="curve")
    _signo(d, estado, c, u, claro)
    return im.resize((lado, lado), Image.LANCZOS)


def _lineas(texto: str, f, ancho: float, maximo: int = 2) -> list[str]:
    filas, fila = [], ""
    for palabra in texto.split():
        prueba = f"{fila} {palabra}".strip()
        if f.getlength(prueba) <= ancho or not fila:
            fila = prueba
        else:
            filas.append(fila)
            fila = palabra
    filas.append(fila)
    if len(filas) > maximo:
        filas = filas[: maximo - 1] + [" ".join(filas[maximo - 1:])]
    for i, s in enumerate(filas):
        while f.getlength(s) > ancho and len(s) > 2:
            s = s[:-2].rstrip() + "…"
        filas[i] = s
    return filas


def colores(oscuro: bool) -> tuple[str, str, str, str]:
    """papel, tinta, tinta suave y borde"""
    return ("#2B2B2B", "#F2F2F2", "#A8A8A8", "#555555") if oscuro else ("#FFFFFF", "#1C1C1C", "#6A6A6A", "#B9B9B9")


@lru_cache(32)
def etiqueta(texto: str, botones: tuple[str, ...], estado: str, esc: float, oscuro: bool, campo: bool = False):
    """La pastilla con el texto y sus botones: (imagen, zonas de cada boton, zona del texto).
    campo: a todo lo ancho y vacia, porque encima va lo que estas escribiendo."""
    f = fuente(round(13 * esc * SS))
    papel, tinta, suave, borde = colores(oscuro)
    tinta_texto = suave if texto == INVITA else tinta
    k = esc * SS
    anchos = [f.getlength(b) + 22 * k for b in botones]
    libre = (ANCHO - 8) * k - sum(anchos) - 6 * k * len(botones) - 28 * k
    filas = [""] if campo else _lineas(texto, f, libre)
    alto_fila = 18 * k
    ancho_texto = libre if campo or texto == INVITA else max(f.getlength(s) for s in filas)
    w = ancho_texto + 28 * k + sum(anchos) + 6 * k * len(botones)
    h = max(alto_fila * len(filas) + 12 * k, 34 * k)
    im = Image.new("RGBA", (round(w), round(h)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((k / 2, k / 2, w - k / 2, h - k / 2), min(17 * k, h / 2), fill=papel, outline=borde, width=round(k))
    y = (h - alto_fila * len(filas)) / 2 + alto_fila / 2
    for s in filas:
        d.text((14 * k, y), s, fill=tinta_texto, font=f, anchor="lm")
        y += alto_fila
    zonas, x = [], w - 5 * k - sum(anchos) - 6 * k * (len(botones) - 1)
    for i, (b, a) in enumerate(zip(botones, anchos)):
        lleno = i == 0 and len(botones) > 1
        color = ESTADOS[estado][0]
        caja = (x, h / 2 - 12 * k, x + a, h / 2 + 12 * k)
        d.rounded_rectangle(caja, 12 * k, fill=color if lleno else None, outline=None if lleno else borde, width=round(k))
        d.text((x + a / 2, h / 2), b, fill="#FFFFFF" if lleno else tinta, font=f, anchor="mm")
        zonas.append(tuple(round(v / SS) for v in caja))
        x += a + 6 * k
    return im.resize((round(w / SS), round(h / SS)), Image.LANCZOS), tuple(zonas), \
        tuple(round(v / SS) for v in (14 * k, 0, 14 * k + ancho_texto, h))


@lru_cache(32)
def nota(texto: str, queda: int | None, esc: float, oscuro: bool) -> Image.Image:
    """La pastilla pequena de debajo. queda: tanto por ciento que llena su hexagono; None, sin hexagono."""
    k = esc * SS
    f = fuente(round(11.5 * k))
    papel, tinta, _, borde = colores(oscuro)
    izq = 26 * k if queda is not None else 12 * k
    filas = _lineas(texto, f, (ANCHO - 8) * k - izq - 12 * k)
    w, h = izq + max(f.getlength(s) for s in filas) + 12 * k, (15 * len(filas) + 8) * k
    im = Image.new("RGBA", (round(w), round(h)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((k / 2, k / 2, w - k / 2, h - k / 2), 11.5 * k, fill=papel, outline=borde, width=round(k))
    if queda is not None:
        color = ESTADOS["error" if queda < 5 else "piensa" if queda < 20 else "listo"][0] if not oscuro else \
            ("#F08A8A" if queda < 5 else "#E5A94F" if queda < 20 else "#8FC25A")
        lado = round(13 * k)
        lleno = Image.new("L", (lado, lado), 0)
        m = ImageDraw.Draw(lleno)
        m.polygon(_vertices(lado / 2, lado / 2 - k), fill=255)
        alto = lado - 2 * k
        m.rectangle((0, 0, lado, k + alto * (1 - queda / 100)), fill=0)
        o = (round(9 * k), round((h - lado) / 2))
        im.paste(color, (*o, o[0] + lado, o[1] + lado), lleno)
        v = [(x + o[0], y + o[1]) for x, y in _vertices(lado / 2, lado / 2 - k)]
        d.line([*v, v[0], v[1]], fill=color, width=round(1.4 * k), joint="curve")
    for i, s in enumerate(filas):
        d.text((izq, (4 + 15 * i + 7.5) * k), s, fill=tinta, font=f, anchor="lm")
    return im.resize((round(w / SS), round(h / SS)), Image.LANCZOS)


def flotante(estado, texto, botones, esc, oscuro, cuadro=0, pulso=0, campo=False, debajo=None):
    """La ventana entera: (imagen RGBA, zona del hexagono, zonas de los botones, zona del texto).
    debajo: (texto, tanto por ciento o None) de la pastilla pequena."""
    W, H, lado = round(ANCHO * esc), round(ALTO * esc), round(HEX * esc)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    hx = ((W - lado) // 2, round(2 * esc))
    im.alpha_composite(hexagono(estado, lado, cuadro, pulso), hx)
    zonas, zona_texto = (), (0, 0, 0, 0)
    if texto or campo:
        p, zs, zt = etiqueta(texto, tuple(botones), estado, esc, oscuro, campo)
        o = ((W - p.width) // 2, hx[1] + lado + round(4 * esc))
        im.alpha_composite(p, o)
        *zonas, zona_texto = ((a + o[0], b + o[1], c + o[0], d + o[1]) for a, b, c, d in (*zs, zt))
        if debajo:
            q = nota(*debajo, esc, oscuro)
            im.alpha_composite(q, ((W - q.width) // 2, o[1] + p.height + round(4 * esc)))
    return im, (*hx, hx[0] + lado, hx[1] + lado), tuple(zonas), zona_texto


@lru_cache(8)
def puntero(estado: str, esc: float) -> Image.Image:
    """La flecha de Hexfall con su nombre. La punta esta en (0, 0)."""
    k = esc * SS
    im = Image.new("RGBA", (round(92 * k), round(46 * k)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    color, claro, _ = ESTADOS[estado]
    flecha = [(1, 1), (21, 12), (12.5, 14.5), (8, 23)]
    p = [(x * k, y * k) for x, y in flecha]
    d.polygon(p, fill=color)
    d.line([*p, p[0], p[1]], fill="#FFFFFF", width=round(1.6 * k), joint="curve")
    f = fuente(round(11 * k))
    a = f.getlength("Hexfall")
    d.rounded_rectangle((20 * k, 22 * k, 34 * k + a, 40 * k), 9 * k, fill=color)
    d.text((27 * k, 31 * k), "Hexfall", fill=claro, font=f, anchor="lm")
    return im.resize((round(92 * esc), round(46 * esc)), Image.LANCZOS)


def bgra(im: Image.Image) -> bytes:
    """Como lo pide Windows: BGRA con el color multiplicado por la transparencia."""
    r, g, b, a = im.split()
    return Image.merge("RGBA", [ImageChops.multiply(c, a) for c in (b, g, r)] + [a]).tobytes()


def hacer_iconos(carpeta: Path) -> None:
    for estado in ESTADOS:
        tam = (16, 20, 24, 32, 40, 48, 64, 256)
        ims = [hexagono(estado, t, 4) for t in tam]
        ims[-1].save(carpeta / f"{estado}.ico", sizes=[(t, t) for t in tam], append_images=ims[:-1])


if __name__ == "__main__":
    hacer_iconos(Path(__file__).resolve().parent / "iconos")

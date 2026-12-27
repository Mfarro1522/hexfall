"""El flotante de Hexfall. Todas las medidas de diseño son píxeles a 96 ppp."""

import math
import sys
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter, ImageFont

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from marca import logo

# Acento sobre fondo claro, sobre fondo oscuro, nombre (también para Windows).
ESTADOS = {
    "reposo": ("#526074", "#AFBFD1", "En reposo"),
    "prepara": ("#526074", "#AFBFD1", "Conectando"),
    "escucha": ("#305CC7", "#91BBFF", "Escuchando"),
    "escribe": ("#305CC7", "#91BBFF", "Escribiendo"),
    "transcribe": ("#986000", "#FAC26A", "Transcribiendo"),
    "piensa": ("#986000", "#FAC26A", "Pensando"),
    "trabaja": ("#B34622", "#FF9F79", "Trabajando"),
    "pregunta": ("#6841B5", "#C2AAFF", "Confirmación"),
    "listo": ("#177846", "#69E0A1", "Listo"),
    "error": ("#B83046", "#FF8F9E", "Problema"),
}
ANCHO, HEX = 472, 50
MARGEN, ARRIBA = 12, 8  # espacio para la sombra
INVITA = "Habla o escribe…"
MENU = "…"
CUADROS = 24
SS = 4
TEXTO = 14
ANIMADOS = ("prepara", "transcribe", "piensa", "trabaja")
# La barra de tareas y el acceso de Inicio usan el mismo icono de aplicación.
ICONOS = dict.fromkeys(ESTADOS, "hexfall")
ICONOS.update(transcribe="piensa", piensa="piensa", trabaja="trabaja", pregunta="pregunta", listo="listo", error="error")


@lru_cache(64)
def fuente(px: int, negrita: bool = False):
    return ImageFont.truetype(f"C:/Windows/Fonts/{'seguisb' if negrita else 'segoeui'}.ttf", px)


def colores(oscuro):
    """Papel, tinta, tinta secundaria y separador. El editor nativo usa el mismo papel."""
    if oscuro:
        return "#191F2D", "#F4F7FF", "#B5C0D6", "#333E54"
    return "#FDFEFF", "#111F38", "#52617A", "#E1E7F2"


def _mezcla(a, b, t):
    return tuple(round(x * (1 - t) + y * t) for x, y in zip(ImageColor.getrgb(a), ImageColor.getrgb(b)))


def _lineas(texto, f, ancho, maximo=2):
    """Ajuste por palabras. Una URL muy larga no debe tapar los botones."""
    resto = " ".join(texto.split())
    filas = []
    while resto and len(filas) < maximo:
        if f.getlength(resto) <= ancho:
            filas.append(resto)
            break
        ultimo = len(filas) == maximo - 1
        limite = ancho - (f.getlength("…") if ultimo else 0)
        a, b = 1, len(resto)
        while a + 1 < b:
            m = (a + b) // 2
            if f.getlength(resto[:m]) <= limite:
                a = m
            else:
                b = m
        corte = resto.rfind(" ", 0, a + 1)
        n = a if ultimo or corte <= 0 else corte
        filas.append(resto[:n].rstrip() + ("…" if ultimo else ""))
        resto = resto[n:].lstrip()
    return filas or [""]


@lru_cache(24)
def _panel(ancho, alto, esc, oscuro, enfocado):
    """Sombra a resolución final, borde y esquinas con sobremuestreo."""
    k = max(SS, 2*esc)
    papel, _, _, borde = colores(oscuro)
    w, h = round(ancho * k), round(alto * k)
    r = round(min(20, alto / 2) * k)
    fondo = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(fondo)
    if enfocado:
        borde = ESTADOS["escribe"][oscuro]
    elif oscuro:
        borde = "#42505B"
    d.rounded_rectangle((0, 0, w-1, h-1), r, fill=papel, outline=borde, width=round(k))
    fondo = fondo.resize((round(ancho * esc), round(alto * esc)), Image.Resampling.LANCZOS)
    x, y = round(MARGEN * esc), round(ARRIBA * esc)
    im = Image.new("RGBA", (fondo.width + 2*x, fondo.height + 2*x))
    sombra = Image.new("L", im.size)
    sombra.paste(fondo.getchannel("A"), (x, y + round(3 * esc)))
    sombra = sombra.filter(ImageFilter.GaussianBlur(4 * esc))
    im.paste((4, 15, 28, 95 if oscuro else 54), (0, 0, *im.size), sombra)
    im.alpha_composite(fondo, (x, y))
    return im


def _trazo(d, k, color, x, y, puntos, grosor=1.65):
    p = [((x+a)*k, (y+b)*k) for a, b in puntos]
    d.line(p, fill=color, width=round(k * grosor), joint="curve")
    r = grosor * k / 2
    for a, b in (p[0], p[-1]):
        d.ellipse((a-r, b-r, a+r, b+r), fill=color)


def _boton(d, k, caja, nombre, oscuro, sobre, pulsado, habilitado):
    x, y, x2, y2 = caja
    cx, cy = (x + x2) / 2, (y + y2) / 2
    papel, tinta, suave, _ = colores(oscuro)
    activo = nombre == sobre and habilitado
    nivel = 0.19 if activo and pulsado else 0.11 if activo else 0.055
    principal = nombre in ("Enviar", "Sí")
    color = ESTADOS["pregunta" if nombre == "Sí" else "escribe"][oscuro]
    if principal and habilitado:
        fondo = _mezcla(color, tinta, nivel if activo else 0)
        tinta = papel
    else:
        if nombre == "Parar":
            tinta = ESTADOS["error"][oscuro]
            nivel += 0.035
        if not habilitado:
            tinta = suave
        fondo = _mezcla(papel, tinta, nivel) if activo or nombre != MENU else None
    if fondo is not None:
        d.rounded_rectangle(tuple(v*k for v in caja), 10*k, fill=fondo)
    if nombre == MENU:
        for dx in (-5, 0, 5):
            a, b, r = (cx + dx)*k, cy*k, 1.45*k
            d.ellipse((a-r, b-r, a+r, b+r), fill=suave)
    elif nombre == "×":
        for i in (1, -1):
            _trazo(d, k, tinta, cx, cy, [(-4*i, -4), (4*i, 4)])
    else:
        if nombre == "Parar":
            d.rounded_rectangle(((x+12)*k, (cy-4)*k, (x+20)*k, (cy+4)*k), 2*k, fill=tinta)
            cx += 7
        if nombre == "Enviar":
            _trazo(d, k, tinta, x2-16, cy, [(0, 5), (0, -5)])
            _trazo(d, k, tinta, x2-16, cy, [(-4, -1), (0, -5), (4, -1)])
            cx -= 7
        d.text((cx*k, (cy-0.6)*k), nombre, font=fuente(round(13*k), True), anchor="mm", fill=tinta)


def _estado(d, k, estado, oscuro, x, y):
    color, titulo = ESTADOS[estado][oscuro], ESTADOS[estado][2]
    # Los estados tienen un nombre además de color. El movimiento se compone aparte.
    if estado == "listo":
        _trazo(d, k, color, x, y, [(-4, 0), (-1, 3), (4, -3)], 2)
    elif estado == "escribe":
        _trazo(d, k, color, x, y, [(-4, 4), (-3, 1), (2, -4), (4, -2), (-1, 3), (-4, 4)], 1.4)
    elif estado not in ANIMADOS:
        r = 3.1
        d.ellipse(((x-r)*k, (y-r)*k, (x+r)*k, (y+r)*k), fill=color)
    f = fuente(round(12.5*k), True)
    d.text(((x+10)*k, (y-0.5)*k), titulo, font=f, anchor="lm", fill=color)
    return x + 10 + f.getlength(titulo) / k


def _pie(d, k, y, ancho, oscuro, texto, queda, filas):
    _, tinta, suave, borde = colores(oscuro)
    d.line((18*k, y*k, (ancho-18)*k, y*k), fill=borde, width=max(1, round(0.8*k)))
    if queda is None:
        for i, fila in enumerate(filas):
            d.text((18*k, (y+17+i*18)*k), fila, fill=tinta, font=fuente(round(13*k)), anchor="lm")
        return
    color = ESTADOS["error" if queda < 5 else "piensa" if queda < 20 else "escucha"][oscuro]
    f, fuerte = fuente(round(12*k)), fuente(round(12*k), True)
    cy = (y + 17.5)*k
    d.text((18*k, cy), "MiniMax", fill=suave, font=fuerte, anchor="lm")
    barra = (80*k, cy-2.5*k, 154*k, cy+2.5*k)
    d.rounded_rectangle(barra, 2.5*k, fill=borde)
    if queda:
        d.rounded_rectangle((barra[0], barra[1], (80+max(2, 74*queda/100))*k, barra[3]), 2.5*k, fill=color)
    d.text((164*k, cy), f"{queda} % disponible" if queda else "Sin cuota", fill=color, font=fuerte, anchor="lm")
    cuando = texto.partition("hasta ")[2]
    if cuando:
        d.text(((ancho-18)*k, cy), f"Hasta {cuando}", fill=suave, font=f, anchor="rm")


@lru_cache(16)
def _contenido(estado, texto, botones, esc, oscuro, debajo, sobre, pulsado, enviar, segundos):
    """Capa estática de la barra y zonas de interacción en píxeles físicos."""
    k = max(SS, 2*esc)
    w = ANCHO - 2*MARGEN
    _, tinta, suave, _ = colores(oscuro)
    campo = estado == "escribe"
    permiso = estado == "pregunta"
    f = fuente(round(TEXTO*k))
    anchos = {"Enviar": 78, "×": 32, "Parar": 76, "Cancelar": 81, "Sí": 62, "No": 62, MENU: 32}
    izq, der = 76, w-10
    cajas = {}
    for b in reversed(botones):
        if permiso and b != MENU:
            continue
        a = anchos[b]
        cajas[b] = (der-a, 20, der, 52)
        der -= a+6
    der -= 5
    if permiso:
        # Permiso y motivo ocupan todo el ancho, lejos de los botones de la tarea anterior.
        filas = _lineas(texto, f, (w-36)*k, 5)
        alto = 70 + 20*len(filas) + 58
        for i, b in enumerate(("No", "Sí")):
            x = w - 16 - i*68
            cajas[b] = (x-62, alto-46, x, alto-14)
    else:
        filas = [""] if campo else _lineas(texto, f, (der-izq)*k, 4)
        alto = 72 + (len(filas)-1)*20

    pie, extra = [], 0
    if debajo and not permiso:
        if debajo[1] is None:
            pie = _lineas(debajo[0], fuente(round(13*k)), (w-36)*k, 4)
        extra = 36 + 18*max(0, len(pie)-1)

    im = _panel(w, alto+extra, esc, oscuro, campo).copy()
    capa = Image.new("RGBA", (round(w*k), round((alto+extra)*k)))
    d = ImageDraw.Draw(capa)
    d.text((izq*k, (33 if permiso else 23.5)*k), "Hexfall", font=fuente(round(16*k), True),
           anchor="lm", fill=tinta)
    x = _estado(d, k, estado, oscuro, 142, 34 if permiso else 24)
    for i, s in enumerate(filas):
        color = suave if s == INVITA else tinta
        d.text(((18 if permiso else izq)*k, ((79 if permiso else 46)+20*i)*k),
               s, font=f, anchor="lm", fill=color)
    if permiso and segundos is not None:
        d.text((18*k, (alto-31)*k), f"Se cancela en {segundos} s", fill=suave,
               font=fuente(round(12*k)), anchor="lm")
    for b in botones:
        _boton(d, k, cajas[b], b, oscuro, sobre, pulsado, b != "Enviar" or enviar)
    if debajo and not permiso:
        _pie(d, k, alto, w, oscuro, *debajo, pie)
    if sobre == "campo" and not campo and not permiso:
        for i, s in enumerate(filas):
            y = (58 + 20*i)*k
            d.line((izq*k, y, izq*k+f.getlength(s), y), fill=ESTADOS["escribe"][oscuro], width=round(k))
    ox, oy = round(MARGEN*esc), round(ARRIBA*esc)
    im.alpha_composite(capa.resize((round(w*esc), round((alto+extra)*esc)), Image.Resampling.LANCZOS), (ox, oy))

    def zona(a, b, c, d):
        return ox+round(a*esc), oy+round(b*esc), ox+round(c*esc), oy+round(d*esc)

    zona_texto = zona(izq, 33, der, alto-10) if campo else zona(izq-4, 31, der+4, alto-6)
    centro = x + 35 if estado == "escucha" else 142
    actividad = (ox+round(centro*esc), oy+round(24*esc))
    return im, zona(14, 11, 14+HEX, 11+HEX), tuple(zona(*cajas[b]) for b in botones), zona_texto, actividad


@lru_cache(180)
def _actividad(estado, esc, oscuro, cuadro, pulso):
    """Solo se anima esta pequeña capa y el símbolo, nunca la tipografía."""
    k = SS*esc
    escucha = estado == "escucha"
    w = 48 if escucha else 14
    im = Image.new("RGBA", (round(w*k), round(20*k)))
    d = ImageDraw.Draw(im)
    color = ESTADOS[estado][oscuro]
    if escucha:
        for i in range(12):
            x = (2.2+3.95*i)*k
            onda = math.sin(i*1.35 + cuadro*math.tau/CUADROS)
            amp = math.sin((i+0.5)*math.pi/12)
            r = k*(1.3 + amp*(1.2 + pulso*0.57)*(0.66+0.34*onda))
            d.rounded_rectangle((x-1.15*k, 10*k-r, x+1.15*k, 10*k+r), 1.15*k, fill=color)
    else:
        caja = (1.5*k, 4.5*k, 12.5*k, 15.5*k)
        d.ellipse(caja, outline=_mezcla(colores(oscuro)[0], color, 0.22), width=round(2*k))
        inicio = cuadro*360/CUADROS
        d.arc(caja, inicio, inicio+218, fill=color, width=round(2*k))
    return im.resize((round(w*esc), round(20*esc)), Image.Resampling.LANCZOS)


def flotante(estado, texto, botones, esc, oscuro, cuadro=0, pulso=0, campo=False, debajo=None,
             sobre=None, pulsado=False, enviar=True, segundos=None):
    """Devuelve el RGBA y las zonas de la marca, los botones y el campo."""
    if campo:
        estado, texto = "escribe", ""
    if not texto and not campo:
        # En reposo solo queda el cristal. El lienzo conserva el centro al desplegarse.
        lado = round((60 if sobre == "hex" else 56)*esc)
        im = Image.new("RGBA", (round(ANCHO*esc), round(80*esc)))
        x, y = (im.width-lado)//2, round(40*esc)-lado//2
        marca = logo(lado)
        sombra = Image.new("L", im.size)
        sombra.paste(marca.getchannel("A"), (x, y+round(2*esc)))
        im.paste((12, 29, 73, 90), (0, 0, *im.size), sombra.filter(ImageFilter.GaussianBlur(3*esc)))
        im.alpha_composite(marca, (x, y))
        return im, (x, y, x+lado, y+lado), (), (0, 0, 0, 0)

    fondo, simbolo, zonas, campo_px, actividad = _contenido(
        estado, texto, tuple(botones), esc, oscuro, debajo, sobre, pulsado, enviar, segundos)
    im = fondo.copy()
    a, b, c, d = simbolo
    lado = round((HEX + (3 if sobre == "hex" and not pulsado else 0))*esc)
    marca = logo(lado, pulso if estado == "escucha" else 0)
    im.alpha_composite(marca, ((a+c-lado)//2, (b+d-lado)//2))
    if estado in ANIMADOS or estado == "escucha":
        escucha = estado == "escucha"
        anim = _actividad(estado, esc, oscuro, cuadro, pulso if escucha else 0)
        x, y = actividad
        im.alpha_composite(anim, (x-anim.width//2, y-anim.height//2))
    return im, simbolo, zonas, campo_px


@lru_cache(8)
def puntero(estado: str, esc: float) -> Image.Image:
    """Puntero de la tarea. Su punta está en (0, 0)."""
    k = esc*SS
    im = Image.new("RGBA", (round(102*k), round(50*k)))
    d = ImageDraw.Draw(im)
    puntos = [(x*k, y*k) for x, y in [(1, 1), (22, 12), (13, 15), (9, 24)]]
    d.polygon(puntos, fill="#27407D")
    d.line([*puntos, puntos[0], puntos[1]], fill="#FFFFFF", width=round(1.7*k), joint="curve")
    d.rounded_rectangle((18*k, 19*k, 97*k, 44*k), 12.5*k, fill="#18253F", outline="#CEDFFF", width=round(k))
    im.alpha_composite(logo(round(19*k)), (round(22*k), round(22*k)))
    d.text((45*k, 31*k), "Hexfall", fill="#F6FAFF", font=fuente(round(12*k), True), anchor="lm")
    return im.resize((round(102*esc), round(50*esc)), Image.Resampling.LANCZOS)


def bgra(im: Image.Image) -> bytes:
    """Windows espera BGRA con el color multiplicado por la transparencia."""
    r, g, b, a = im.split()
    return Image.merge("RGBA", [ImageChops.multiply(c, a) for c in (b, g, r)] + [a]).tobytes()


def icono(estado, lado):
    """La marca nunca cambia. Una insignia señala las tareas y avisos en la barra."""
    if estado == "hexfall" or ICONOS[estado] == "hexfall":
        return logo(lado)
    n = min(lado*SS, 512)
    im = logo(n).copy()
    d = ImageDraw.Draw(im)
    d.ellipse((0.61*n, 0.61*n, n-1, n-1), fill=ESTADOS[estado][0], outline="#FFFFFF", width=round(n*0.047))
    return im.resize((lado, lado), Image.Resampling.LANCZOS)


def hacer_iconos(carpeta: Path) -> None:
    from marca import BASE, cristal

    carpeta.mkdir(exist_ok=True)
    if carpeta.resolve() == BASE.parent:
        cristal(512).save(BASE)
    logo(512).save(carpeta / "hexfall.png")
    for estado in sorted(set(ICONOS.values())):
        # A 125 % el botón de Windows 11 necesita una imagen de 30 píxeles.
        tam = (16, 20, 24, 30, 32, 36, 40, 48, 60, 64, 72, 96, 128, 256) if estado == "hexfall" else (16, 20, 24, 32, 40, 48, 64, 256)
        ims = [icono(estado, t) for t in tam]
        ims[-1].save(carpeta / f"{estado}.ico", sizes=[(t, t) for t in tam], append_images=ims[:-1])
    # Accesos creados por versiones anteriores.
    for nombre in ("escucha", "reposo"):
        (carpeta / f"{nombre}.ico").write_bytes((carpeta / "hexfall.ico").read_bytes())


if __name__ == "__main__":
    hacer_iconos(Path(__file__).resolve().parent / "iconos")

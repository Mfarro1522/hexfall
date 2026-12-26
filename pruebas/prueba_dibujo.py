"""Composición, áreas clicables e iconos del flotante. No abre ventanas."""
import sys
from itertools import combinations
from pathlib import Path

from PIL import Image, ImageChops

AQUI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AQUI))
import dibujo as d


def se_cruzan(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def comprobar(esc, oscuro):
    cuota = ("MiniMax: te queda el 100 % hasta el próximo miércoles", 100)
    pregunta = "¿Envío el archivo con todos los cambios? " * 8
    for estado, texto, botones, pie in [
        ("escucha", d.INVITA, ("Cancelar", d.MENU), cuota),
        ("escribe", "", ("Enviar", "×", d.MENU), (pregunta, None)),
        ("trabaja", "Abriendo " + "a" * 500, ("Parar", d.MENU), None),
        ("pregunta", pregunta, ("Sí", "No", d.MENU), None),
        ("error", "Se perdió la conexión", (d.MENU,), ("MiniMax: sin cuota hasta las 12:00", 0)),
    ]:
        args = estado, texto, botones, esc, oscuro
        im, marca, zonas, campo = d.flotante(*args, campo=estado == "escribe", debajo=pie, segundos=10)
        assert im.mode == "RGBA" and im.getpixel((0, 0))[3] == 0
        assert len(zonas) == len(botones)
        areas = [marca, *zonas]
        if estado != "pregunta":
            areas.append(campo)
        for a, b, c, e in areas:
            assert 0 <= a < c <= im.width and 0 <= b < e <= im.height
            assert e - b >= 26*esc
        assert not any(se_cruzan(a, b) for a, b in combinations(areas, 2))
        if estado == "escucha":
            voz, *otras = d.flotante(*args, cuadro=5, pulso=10, debajo=pie)
            assert otras == [marca, zonas, campo]
            cambio = ImageChops.difference(voz, im).convert("RGB")
            assert cambio.crop(marca).getbbox() and not cambio.crop(zonas[0]).getbbox()
    print("BIEN barra y controles", esc, "oscuro" if oscuro else "claro")


for escala in (1, 1.25, 1.5, 2):
    for tema in (False, True):
        comprobar(escala, tema)

for nombre in set(d.ICONOS.values()):
    with Image.open(AQUI / "iconos" / f"{nombre}.ico") as ico:
        assert {(t, t) for t in (16, 20, 24, 32, 40, 48, 64, 256)} <= ico.ico.sizes()
        for tam in ico.ico.sizes():
            assert ico.ico.getimage(tam).getbbox()

with Image.open(AQUI / "iconos" / "hexfall.ico") as ico:
    for lado in (16, 20, 24, 30, 32, 36, 40, 48, 60, 64):
        assert (lado, lado) in ico.ico.sizes()
        assert ico.ico.getimage((lado, lado)).tobytes() == d.logo(lado).tobytes()
for anterior in ("escucha", "reposo"):
    assert (AQUI / "iconos" / f"{anterior}.ico").read_bytes() == (AQUI / "iconos" / "hexfall.ico").read_bytes()
print("BIEN iconos de Windows")

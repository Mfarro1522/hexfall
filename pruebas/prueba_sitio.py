"""Repite la orden real del 24/12 en la que escribio en Claude, con el modelo, las ventanas y
el teclado simulados. Las teclas no llegan a ninguna parte: se apuntan junto a su ventana."""
import contextlib
import io
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tarea as T
import raton
import freefall.act.backend as teclado
from freefall.providers.base import StreamTiming

CLAUDE, CHROME = 101, 202
mundo = {"delante": CLAUDE}
enviado, dicho = [], []


class Teclado:
    name, max_type_chars = "apunta", 1000

    def post(self, e):
        if e.kind == "unicode":
            enviado.append((mundo["delante"], e.text))
        elif e.kind == "key_down":
            enviado.append((mundo["delante"], e.key))


class Guion:
    """Un modelo que contesta lo que se le escribe, un paso cada vez."""

    supports_images, name, base_url = True, "guion", ""

    def __init__(self, pasos):
        self.pasos, self.timing = list(pasos), StreamTiming()

    async def stream(self, messages, *, images=(), tools=(), max_tokens=0):
        dicho.append(messages[-1].content)
        yield (self.pasos.pop(0) if self.pasos else 'done "listo"') + "\n"


class UI:
    def __getattr__(self, n):
        return lambda *a, **k: 0.0

    def apartada(self):
        return contextlib.nullcontext()


def abre(que):
    mundo["delante"] = CHROME
    return ""


T.instalar()
raton.crear(UI())
teclado.make_input_backend = lambda live: Teclado()
T.decide.get_decider = lambda spec, config=None: T._get_decider("local", config)
T.abrir.ventanas = lambda: [(CLAUDE, "claude.exe", "Claude"), (CHROME, "chrome.exe", "Correo")]
T.abrir.abrir = abre
PANEL = 303
T.abrir.es_panel = lambda h: h == PANEL
T.foco.user32 = type("U", (), {"GetForegroundWindow": staticmethod(lambda: mundo["delante"])})()
T.abrir.u = T.foco.user32
T.foco.programa_delante = lambda: "claude.exe" if mundo["delante"] == CLAUDE else "chrome.exe"
T.foco.leer = lambda: {"role": "field" if mundo["delante"] == CLAUDE else "AXSearchField", "title": "Prompt", "programa": T.foco.programa_delante()}
T.foco.en_punto = lambda x, y: None
T.foco.pulsar = lambda x, y: False
T.foco.dentro_de = lambda x, y: None if y < 60 else mundo["delante"]
os.environ[T.CLAVE] = "x" * 24
os.environ["FREEFALL_DATA_DIR"] = tempfile.mkdtemp()  # su propio turno: no choca con una tarea tuya en marcha
preguntas, mal = [], 0
T.Avisos.preguntar = staticmethod(lambda t: (preguntas.append(t), False)[1])


def corre(pasos, delante=CLAUDE):
    mundo["delante"] = delante
    enviado.clear(), dicho.clear(), preguntas.clear()
    T.providers.get_provider = lambda spec, config=None: Guion(pasos)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t, contextlib.redirect_stdout(io.StringIO()):
        aqui, T.AQUI = T.AQUI, Path(t)
        (T.AQUI / "config.toml").write_bytes((aqui / "config.toml").read_bytes())
        try:
            return T.hacer("Abre el navegador y busca la canción Bad de Michael Jackson")
        finally:
            T.AQUI = aqui


def ve(nombre, ok, *mas):
    global mal
    mal += not ok
    print("BIEN" if ok else "MAL ", nombre, *([] if ok else mas))


REAL = ["click 707 18 left", 'press ctrl+t\ntype "Bad Michael Jackson"\npress return\nwait 300']
r = corre([*REAL, 'open "https://www.youtube.com/results?search_query=Bad"', 'press ctrl+l\ntype "bad"\npress return', 'done "hecho"'])
ve("tu orden de las 17:30: a Claude no le llega ni una tecla", not [e for e in enviado if e[0] == CLAUDE], enviado)
ve("y no te pregunta nada", not preguntas, preguntas)
ve("se lo explica al modelo", any("refused: the window in front is Claude" in m for m in dicho), dicho[-1][:400])
ve("despues de abrir la pagina si escribe, en Chrome", (CHROME, "bad") in enviado, enviado)
ve("y termina", r[0] in ("done", "unverified"), r)
def teclas(h):
    return [k for q, k in enviado if q == h]


corre(['open "Chrome"\npress ctrl+l\ntype "bad"\npress return', 'done "x"'])
ve("la busqueda de las 17:45 va en una pestaña nueva", teclas(CHROME)[:2] == ["control", "t"] and "bad" in teclas(CHROME), enviado)
corre(["click 600 500 left", 'press ctrl+l\ntype "bad"', 'done "x"'], CHROME)
ve("en tu Chrome, la barra de direcciones es la de una pestaña nueva", teclas(CHROME)[:2] == ["control", "t"], enviado)
corre(['open "https://a.com/b"\npress ctrl+l\ntype "bad"', 'done "x"'])
ve("en una pestaña suya no abre otra", "t" not in teclas(CHROME) and "bad" in teclas(CHROME), enviado)
corre(["press alt+tab", 'done "x"'])
ve("Alt+Tab no se usa", not enviado and any("alt+tab only flips" in m for m in dicho), enviado)
corre(["click 600 500 left", 'type "gracias"', 'done "x"'])
ve("si pulsa dentro de la ventana, si puede escribir ahi", (CLAUDE, "gracias") in enviado, enviado)
corre(['type "bad michael jackson"\npress return', 'open "Chrome"', 'press ctrl+l\ntype "bad"', 'done "x"'], PANEL)
ve("con un panel de Windows delante no escribe ni pregunta", not [e for e in enviado if e[0] == PANEL] and not preguntas, enviado, preguntas)
ve("lo explica y sigue en Chrome", any("no app is in front" in m for m in dicho) and (CHROME, "bad") in enviado, enviado)
corre(["press win", 'done "x"'])
ve("abrir Inicio siempre se puede", (CLAUDE, "cmd") in enviado, enviado)
sys.exit(mal)

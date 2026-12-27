"""Repite la orden real del 24/12 en la que escribio en Claude, con el modelo, las ventanas y
el teclado simulados. Las teclas no llegan a ninguna parte: se apuntan junto a su ventana."""
import contextlib
import io
import os
import subprocess
import sys
import tempfile
from pathlib import Path

TANDAS = 7
if len(sys.argv) < 2:  # cada orden tarda unos 5 s: se reparten en procesos a la vez
    tandas = [subprocess.Popen([sys.executable, "-I", "-B", "-X", "utf8", __file__, str(n)]) for n in range(TANDAS)]
    sys.exit(max([p.wait() for p in tandas]))
van = 0  # por que orden va


def me_toca() -> bool:
    return van % TANDAS == int(sys.argv[1])


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import copiar
import tarea as T
import raton
import freefall.act.backend as teclado
import freefall.safety.acting as turno
from freefall.providers.base import StreamTiming

CLAUDE, CHROME = 101, 202
mundo = {"delante": CLAUDE}
enviado, dicho, rueda, clics = [], [], [], []


class Teclado:
    name, max_type_chars = "apunta", 1000

    def post(self, e):
        if e.kind == "unicode":
            enviado.append((mundo["delante"], e.text))
        elif e.kind == "key_down":
            enviado.append((mundo["delante"], e.key))
        elif e.kind == "scroll":
            rueda.append(e.dy)
        elif e.kind == "mouse_down":
            clics.append((round(e.x), round(e.y)))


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
T.interrupt.UserInputMonitor.handle = lambda *a, **k: None  # que tu uses el raton mientras no cuenta
raton.crear(UI())
raton.trozo_de_pantalla = lambda x, y: b"igual"  # lo que haya en tu pantalla mientras no cuenta
teclado.make_input_backend = lambda live: Teclado()
T.decide.get_decider = lambda spec, config=None: T._get_decider("local", config)
T.abrir.ventanas = lambda: [(CLAUDE, "claude.exe", "Claude"), (CHROME, "chrome.exe", "Correo")]
T.abrir.abrir = abre
PANEL = 303
T.abrir.es_panel = lambda h: h == PANEL
T.foco.user32 = type("U", (), {"GetForegroundWindow": staticmethod(lambda: mundo["delante"]), "GetDpiForWindow": staticmethod(lambda h: 120)})()
T.abrir.u = T.foco.user32
T.foco.programa_delante = lambda: "claude.exe" if mundo["delante"] == CLAUDE else "chrome.exe"
T.foco.leer = lambda: {"role": "field" if mundo["delante"] == CLAUDE else "AXSearchField", "title": "Prompt", "programa": T.foco.programa_delante()}
T.foco.en_punto = T.foco.enlace_cerca = lambda x, y: None
T.foco.pulsar = lambda x, y: False
T.foco.dentro_de = lambda x, y: None if y < 60 else mundo["delante"]
os.environ["FREEFALL_DATA_DIR"] = tempfile.mkdtemp()
turno.lock_path = lambda: Path(os.environ["FREEFALL_DATA_DIR"]) / "turno"  # no choca con una tarea tuya en marcha
preguntas, mal = [], 0
T.Avisos.preguntar = staticmethod(lambda t: (preguntas.append(t), False)[1])


def corre(pasos, delante=CLAUDE, tarea="Abre el navegador y busca la canción Bad de Michael Jackson"):
    global van
    van += 1
    dicho[:] = [""]
    if not me_toca():
        return "", ""
    mundo["delante"] = delante
    enviado.clear(), dicho.clear(), preguntas.clear()
    T.providers.get_provider = lambda spec, config=None: Guion(pasos)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t, contextlib.redirect_stdout(io.StringIO()):
        aqui, T.AQUI = T.AQUI, Path(t)
        (T.AQUI / "config.toml").write_bytes((aqui / "config.toml").read_bytes())
        try:
            return T.hacer(tarea)
        finally:
            T.AQUI = aqui


def ve(nombre, ok, *mas):
    global mal
    if not me_toca():
        return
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

# ---- copiar y pegar, con un portapapeles de mentira
porta = {"n": 1, "texto": "LO DE ANTES", "seleccion": ""}
copiar.numero, copiar.leer = lambda: porta["n"], lambda: porta["texto"]
copiar.poner = lambda t: porta.update(n=porta["n"] + 1, texto=t)
copiar.de_zona = lambda h, caja: ("Thank you to all our fans\n46 k", "51 comentarios | @Queen", [((120, 450, 900, 480), "Thank you to all our fans"), ((150, 510, 180, 525), "46 k")]) if caja[1] > 100 else ("", "", [])
_post = Teclado.post


def post(self, e):
    _post(self, e)
    if e.kind == "key_down" and e.key == "c" and porta["seleccion"]:
        copiar.poner(porta["seleccion"])


Teclado.post = post
ABRE = 'open "https://a.com/b"'
corre([ABRE, "click 428 268 x3\npress ctrl+c", 'open "Bloc de notas"\npress ctrl+n\npress ctrl+v', 'done "x"'])
ve("Ctrl+C sin nada seleccionado: ni pega lo de antes ni lo intenta", "v" not in teclas(CHROME), enviado)
ve("y se lo dice", any("copied nothing" in m for m in dicho) and any("holds something older" in m for m in dicho), dicho[-1][-600:])
porta["seleccion"] = "Don't stop me now"
corre([ABRE, "drag 10 200 300 220\npress ctrl+c", 'press ctrl+v', 'done "x"'])
ve("con texto seleccionado, copia, se lo enseña y pega", "v" in teclas(CHROME) and any("«Don't stop me now»" in m for m in dicho), dicho[-1][-600:])
corre([ABRE, "copy 80 300 600 40", 'press ctrl+v', 'done "x"'])
ve("copy trae el texto exacto y lo enseña en el paso siguiente", any("30 characters: «Thank you to all our fans\n46 k»" in m for m in dicho) and "v" in teclas(CHROME), dicho[-1][-600:])
ve("y donde esta cada trozo, en la captura, por si sobra alguno", any("80 300 520 20 «Thank you to all our fans»; 100 340 20 10 «46 k»" in m for m in dicho), dicho[-1][-700:])
ve("y dice que hay justo antes en la pagina", any("Right before it on the page: «51 comentarios | @Queen»." in m for m in dicho) and not any("by its place in the list" in m for m in dicho), dicho[-1][-600:])
corre([ABRE, "copy 80 300 600 40\nopen \"Bloc de notas\"\npress ctrl+v", 'press ctrl+v', 'done "x"'], tarea="copia el primer comentario de Bad en el bloc de notas")
ve("lo copiado se mira antes de pegarlo, y si pides el primero se lo recuerda", teclas(CHROME).count("v") == 1 and any("by its place in the list" in m for m in dicho), enviado, dicho[-1][-600:])
corre([ABRE, "copy 80 10 600 40\npress ctrl+v", 'done "x"'])
ve("copy donde no hay texto: lo dice y no pega", "v" not in teclas(CHROME) and any("no text I can read" in m for m in dicho), dicho[-1][-600:])
corre([ABRE, "scroll 600 400 0 500\nclick 600 300", 'done "x"'])
ve("tras mover la pagina no pulsa con coordenadas viejas", any("the screen has moved" in m for m in dicho), dicho[-1][-600:])
rueda.clear()
corre([ABRE, "scroll 600 400 0 500\nscroll 600 400 0 500\nscroll 600 400 0 500", "scroll 600 400 0 -3000", 'done "x"'])
abajo, arriba = -sum(d for d in rueda if d < 0), sum(d for d in rueda if d > 0)
ve("baja una pantalla por paso, y lo dice; hacia arriba, lo que pida", 0 < abajo < 0.3 * arriba and any("One screen down per turn" in m for m in dicho), abajo, arriba, dicho[-1][-500:])
imagenes = iter([b"a", b"b", b"c", b"d"])
raton.trozo_de_pantalla = lambda x, y: next(imagenes, b"quieta")
ve("tras la rueda espera a que la pagina se quede quieta", raton.ya_quieta(1, 1) == b"quieta")
raton.trozo_de_pantalla = lambda x, y: b"igual"
ve("si la pagina no se mueve, se lo dice", any("nothing moved there" in m for m in dicho), dicho[-1][-500:])
corre([ABRE, 'press ctrl+s', 'done "x"'])
ve("no guarda nada si no se lo pides", "s" not in teclas(CHROME) and any("does not ask to save" in m for m in dicho), enviado)
corre([ABRE, 'press ctrl+s', 'done "x"'], tarea="abre a.com y guarda la pagina en descargas")
ve("si se lo pides, si", "s" in teclas(CHROME), enviado)
corre([ABRE, 'press ctrl+v', 'done "x"'], tarea="pega lo que tengo copiado en el buscador")
ve("si le pides pegar lo tuyo, lo pega", "v" in teclas(CHROME), enviado)
def boton(nombre):
    T.foco.en_punto = lambda x, y: {"role": "button", "title": nombre, "id": "", "programa": "chrome.exe"}


boton("Me gusta este video junto con otras 11 mil personas")
r = corre([ABRE, "click 858 478\nwait 200", 'done "x"'])
ve("no da «Me gusta» si no se lo has pedido", any("speaks for the user" in m for m in dicho) and not any("landed on" in m for m in dicho) and not preguntas and r[0] in ("done", "unverified"), dicho[-1][-500:], r)
corre([ABRE, "click 858 478", 'done "x"'], tarea="dale me gusta al video")
ve("si se lo pides, si", not any("speaks for the user" in m for m in dicho) and any("landed on: button «Me gusta este video" in m for m in dicho), dicho[-1][-500:])
boton("Comentarios")
corre([ABRE, "click 858 520", 'done "x"'])
ve("le dice que boton ha pulsado", any("click 858 520 landed on: button «Comentarios»" in m for m in dicho), dicho[-1][-500:])
T.foco.en_punto = lambda x, y: {"role": "link", "title": "Billie Jean", "id": "", "programa": "chrome.exe"}
T.foco.pulsar = lambda x, y: True
raton.lo_que_hay = lambda x, y: (CHROME, "Correo", b"igual")
clics.clear()
corre([ABRE, "click 400 300", 'done "x"'])
ve("un enlace que dice que si y no hace nada, se pulsa con el raton", len(clics) == 1, clics)
va = iter([(CHROME, "Correo", b"igual")])
raton.lo_que_hay = lambda x, y: next(va, (CHROME, "Billie Jean", b"otra"))
clics.clear()
corre([ABRE, "click 400 300", 'done "x"'])
ve("si lleva a la pagina, no se pulsa dos veces", clics == [], clics)
T.foco.pulsar = lambda x, y: False
corre([ABRE, 'open "Chrome"', "press down", 'done "x"'])
ve("abrir el navegador que ya esta delante con su pagina no abre otra pestaña", "t" not in teclas(CHROME) and any("already in front, with the page you opened" in m for m in dicho), enviado, dicho[-1][-400:])
T.foco.en_punto = lambda x, y: None
T.foco.enlace_cerca = lambda x, y: (x, y + 12, {"role": "link", "title": "Billie Jean", "id": "", "programa": "chrome.exe"})
raton.lo_que_hay = lambda x, y: (CHROME, "Correo", b"igual")
clics.clear()
corre([ABRE, "click 700 192", 'done "x"'])
ve("si apunta al lado de un enlace, pulsa el enlace y se lo dice", len(clics) == 1 and abs(clics[0][1] - (192.5 * 1.5 + 12)) < 3 and any("click 700 192 landed on: link «Billie Jean»" in m for m in dicho), clics, dicho[-1][-400:])
T.foco.enlace_cerca = lambda x, y: None
r = corre([ABRE, 'say "Ya veo los comentarios, ahora voy a copiar"', "press down", 'done "x"'])
ve("pensar en voz alta no acaba la tarea", r[0] in ("done", "unverified") and any("only a say" in m for m in dicho), r)
r = corre([ABRE, 'say "¿Cuál de los dos vídeos quieres?"', 'done "x"'])
ve("una pregunta para ti, si", r[0] == "asked" and "¿Cuál" in r[1], r)
r = corre([ABRE, 'say "Tienes que entrar en tu cuenta"', 'say "Tienes que entrar en tu cuenta"', 'done "x"'])
ve("y si insiste en que te necesita, tambien", r[0] == "asked", r)
corre([ABRE, "press down", "press up", 'done "x"'])
ve("recuerda lo hecho paso a paso", "1. in " in dicho[-1] and 'open "https://a.com/b" (ok)' in dicho[-1] and "2. in " in dicho[-1] and "3. in " in dicho[-1], dicho[-1])
sys.exit(mal)

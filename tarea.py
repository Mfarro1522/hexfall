"""Una tarea de principio a fin, con el Freefall original (nucleo/) sin modificarlo.

Lo que se le anade, enganchado desde fuera:
  - el modelo y su clave, los de Pi Agent (modelos.py);
  - que se va a pulsar y donde se escribe (foco.py), para preguntar solo cuando importa;
  - memoria: Freefall empieza cada paso de cero, con las ultimas ordenes sueltas y la captura;
  - la comprobacion de "terminado" hecha por el modelo mirando la pantalla;
  - avisos para la interfaz: pensando, comprobando, esperando, preguntando.
"""

import asyncio
import contextlib
import difflib
import io
import json
import os
import re
import sys
import threading
import time
import tomllib
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI / "nucleo"))  # el Freefall original; motor\\ pone Python y sus librerias
sys.path.append(str(AQUI))

import abrir  # noqa: E402
import foco  # noqa: E402
import freefall.brain as paquete_cerebro  # noqa: E402
import freefall.brain.loop as cerebro  # noqa: E402
import freefall.decide as decide  # noqa: E402
import freefall.providers as providers  # noqa: E402
import freefall.providers._http as http  # noqa: E402
import freefall.safety as safety  # noqa: E402
import freefall.tasks as tareas  # noqa: E402
import lineas  # noqa: E402
import modelos  # noqa: E402
from freefall import cli  # noqa: E402
from freefall.act import interrupt  # noqa: E402
from freefall.act.mapping import Mapping  # noqa: E402
from freefall.decide.local import imperative  # noqa: E402
from freefall.safety.gate import TEXT_VERBS, SafetyGate, Verdict, has_line_break, presses_focus  # noqa: E402
from freefall.types import Frame  # noqa: E402

ESC = 0x1B


class Avisos:
    """Lo que la interfaz quiere saber. Se llaman desde el hilo de la tarea."""

    pensando = staticmethod(lambda: None)
    comprobando = staticmethod(lambda: None)
    esperando = staticmethod(lambda segundos, sin_red: None)
    preguntar = staticmethod(lambda texto: False)  # sin interfaz, nadie puede decir que si


# --------------------------------------------------------------- modelo
def modelo() -> str:
    """El de config.toml, como "pi:minimax/DeepSeek-Flash". FREEFALL_PROVIDER lo cambia para una prueba."""
    return os.environ.get("FREEFALL_PROVIDER") or tomllib.loads((AQUI / "config.toml").read_text(encoding="utf-8"))["provider"]


def comprobar_modelo() -> None:
    """Que pi lo tenga, vea imagenes y haya clave. Si no, SinModelo con el motivo."""
    if modelo().startswith("pi:"):
        modelos.ficha(modelo())
        modelos.clave(modelos.partes(modelo())[0])


def dar_modelo(spec, config=None, ordenes=False):
    """`ordenes`: es el que maneja el PC, no el que comprueba o arregla lo dictado."""
    if not spec.startswith("pi:"):
        return _get_provider(spec, config)
    p = modelos.crear(spec, config.reasoning_effort)
    p.ordenes = ordenes
    return p


# --------------------------------------------------------- confirmacion
class Pregunta:
    abierta = False
    cerrada = float("-inf")

    @classmethod
    def respondiendo(cls) -> bool:
        return cls.abierta or time.monotonic() - cls.cerrada < 0.4


MOTIVOS = (  # (en el motivo del proyecto, dicho para ti)
    ("payment", "Es un pago."), ("credentials", "Son datos de acceso."), ("signature", "Es una firma."),
    ("quits or closes", "Cierra algo que tienes abierto."), ("deletes", "Borra algo."),
    ("borraría", None), ("no puedo ver", None), ("Return", "Enter podría enviarlo."),
    ("focused element is unknown", "No veo en qué campo caería."), ("risk", "Podría enviar, borrar o pagar algo."),
)


TECLAS = {"return": "Enter", "delete": "Retroceso", "forwarddelete": "Supr", "control": "Ctrl", "option": "Alt", "shift": "Mayús",
          "cmd": "Windows", "space": "Espacio", "escape": "Esc", "tab": "Tab"}


def frase(cmd, motivo: str, el: dict | None, donde: str = "") -> str:
    """La pregunta del flotante: que va a hacer y por que lo pregunta."""
    a, nombre = cmd.args, (el or {}).get("title") or ""
    corto = lambda t: t if len(t) <= 40 else t[:38] + "…"  # noqa: E731
    if (el or {}).get("role") == "password":
        que = f"¿Escribo en el campo de contraseña{donde}?"
    elif cmd.verb == "type":
        que = f"¿Escribo «{corto(' '.join(a['text'].split()))}»{donde}?"
    elif cmd.verb == "press":
        que = f"¿Pulso {' + '.join(TECLAS.get(k, k) for k in a['keys'])}{f' en «{corto(nombre)}»' if nombre else ''}{donde}?"
    elif cmd.verb in ("click", "double"):
        que = f"¿Pulso «{corto(nombre)}»?" if nombre else "¿Pulso ahí?"
    else:
        que = f"¿Hago esto: {corto(cmd.raw)}?"
    for clave, dicho in MOTIVOS:
        if clave in motivo:
            return f"{que} {dicho or motivo[0].upper() + motivo[1:] + '.'}"
    return que


async def confirmar(cmd, verdict) -> bool:
    Pregunta.abierta = True
    try:
        donde = foco.nombre(foco.programa_delante())
        si = await asyncio.to_thread(Avisos.preguntar, frase(cmd, verdict.reason, PuertaWindows.elemento, f" en {donde}"))
        print(f"  pregunta ({cmd.verb} en {donde}: {verdict.reason}) -> {'si' if si else 'no'}", flush=True)
        return si
    finally:
        Pregunta.abierta, Pregunta.cerrada = False, time.monotonic()


raton_en_uso = threading.Event()  # el agente esta arrastrando algo con el raton de verdad
ultimo_toque = [float("-inf")]  # cuando hiciste clic o pulsaste una tecla por ultima vez
_handle = interrupt.UserInputMonitor.handle


def handle(self, kind, keycode, tagged, now=None):
    # Tu clic en Si/No no es "tomar el control". Esc dos veces sigue parando todo.
    if Pregunta.respondiendo() and keycode != ESC:
        return
    # Mover tu raton no molesta al agente, que tiene su puntero. Un clic o una tecla si lo
    # pausan: cambian la ventana activa.
    if kind in ("mouse_move", "scroll") and not raton_en_uso.is_set():
        return
    if kind == "mouse_down" and foco.es_nuestro():
        return  # tocar o arrastrar a Hexfall no es quitarle el control
    if not tagged:
        ultimo_toque[0] = time.monotonic()
    _handle(self, kind, keycode, tagged, now)


# ---------------------------------------------------- puerta de seguridad
BORRAN = {"delete", "forwarddelete", "return", "space"}


def pisa_seleccion(cmd) -> bool:
    """Lineas que sustituyen el texto seleccionado."""
    if cmd.verb in TEXT_VERBS:
        return True
    teclas = set(cmd.args["keys"]) if cmd.verb == "press" else set()
    return bool(teclas & BORRAN) or ("control" in teclas and bool(teclas & {"v", "x"}))


def perderia_texto(el: dict) -> str:
    """Por que escribir ahora borraria algo tuyo, o "". En un documento cuenta
    cualquier seleccion; en un campo corriente (que se reescribe entero a menudo),
    solo una larga."""
    n, documento = el.get("seleccion", 0), el.get("editor") or el["role"] == "document"
    if n is None:
        return "no puedo ver si hay texto seleccionado que se borraría" if documento else ""
    return f"borraría {n} caracteres seleccionados" if n > (0 if documento else 200) else ""


def es_suyo(el: dict) -> bool:
    """El documento de delante estaba vacio cuando el agente empezo a escribir: lo que hay es suyo y puede rehacerlo."""
    c, h = Cerebro.actual, foco.user32.GetForegroundWindow()
    if c is None or not el.get("editor"):
        return False
    if h not in c.mios and foco.contenido(1) == "":
        c.mios.add(h)
    return h in c.mios


async def campo_activo(limite_s: float = 6.0) -> dict | None:
    """Espera a que la ventana se asiente (una app arrancando) y lee el campo."""
    fin = time.monotonic() + limite_s
    while True:
        try:
            return await asyncio.to_thread(foco.leer)
        except foco.Inestable:
            if time.monotonic() >= fin:
                return None
            await asyncio.sleep(0.25)


async def en_punto(cmd, frame) -> dict | None:
    """El boton o enlace que hay de verdad en las coordenadas de un clic."""
    return await asyncio.to_thread(foco.en_punto, *Mapping.for_frame(frame).to_global(cmd.args["x"], cmd.args["y"]))


class PuertaWindows(SafetyGate):
    """Las reglas del proyecto, con el campo activo leido justo antes de cada
    linea de teclado. Sin ese dato pregunta en todos los Enter; con el, solo en
    los que pueden enviar algo, y ademas reconoce los campos de contraseña."""

    _activo = None  # (linea, elemento) mientras se decide esa linea
    elemento = None  # sobre que actua la linea que se esta decidiendo

    def rule_check(self, cmd, held=()):
        v = super().rule_check(cmd, held)
        if v is None or v.reason != "multiline text presses Return" or self._activo is None:
            return v
        linea, el = self._activo
        texto = cmd.args["text"]
        buscar = el["role"] == "AXSearchField" and not has_line_break(texto.rstrip("\r\n"))
        # Un Enter al final en un buscador, o lineas nuevas en un editor de texto.
        inocuo = linea is cmd and not self.held_keys(held) and (buscar or el.get("editor"))
        return None if inocuo else v

    async def assess(self, cmd, frame=None, context="", **plan):
        self.__dict__.setdefault("_planes", {})[id(cmd)] = (frame, context, plan)
        return await super().assess(cmd, frame, context, **plan)

    async def finalize(self, cmd, v):
        datos = self.__dict__.get("_planes", {}).pop(id(cmd), None)
        PuertaWindows.elemento = None
        if self.live and datos and datos[0] and cmd.verb in ("click", "double") and "x" in cmd.args and v.action != "deny":
            # El nombre del boton, que en la captura solo ve el modelo: "Enviar" o "Pagar" preguntan.
            frame, context, plan = datos
            boton = Cerebro.actual.bajo[1] if Cerebro.actual and Cerebro.actual.bajo[0] is cmd else await en_punto(cmd, frame)
            if boton is not None:
                PuertaWindows.elemento = boton
                print(f"  destino: {boton['programa']} ({boton['role']})", flush=True)
                v = await super().assess(cmd, frame, context, **{**plan, "targets": [boton]})
        teclado = presses_focus(cmd) or pisa_seleccion(cmd)
        if self.live and datos and teclado and v.action != "deny" and not v.force:
            elemento = self._mismo_campo() or await campo_activo()
            # Al registro: donde cae cada tecla (programa y tipo de campo, nunca su texto).
            print(f"  destino: {elemento.get('programa')} ({elemento['role']})" if elemento else "  destino: desconocido", flush=True)
            PuertaWindows.elemento = elemento
            if elemento is not None:
                frame, context, plan = datos
                self._activo = (cmd, elemento)
                v = await super().assess(cmd, frame, context, **{**plan, "targets": [elemento]})
                if v.action != "deny" and pisa_seleccion(cmd) and not await asyncio.to_thread(es_suyo, elemento) and (motivo := perderia_texto(elemento)):
                    v = Verdict("confirm", motivo, v.risk, v.decision_ms, v.backend, force=True)
            elif cmd.verb == "type" and v.action == "allow":
                # El proyecto solo pregunta si el texto lleva espacios; una direccion larga
                # tampoco deberia caer en un sitio desconocido.
                v = Verdict("confirm", "the focused element is unknown", v.risk, v.decision_ms, v.backend)
        if cmd.verb != "wait":
            self._tecleado = None
        try:
            v = await super().finalize(cmd, v)
            texto = cmd.args.get("text", "")
            if v.action != "deny" and cmd.verb == "type" and PuertaWindows.elemento and texto.isprintable():
                self._tecleado = (PuertaWindows.elemento, foco.user32.GetForegroundWindow(), time.monotonic())
            return v
        finally:
            self._activo = None

    _tecleado = None  # (campo, ventana, cuando) de lo ultimo que se escribio

    def _mismo_campo(self) -> dict | None:
        """Escribir texto corriente no cambia de campo: para el Enter que viene detras no
        hace falta volver a preguntar (Chrome tarda segundos mientras saca sugerencias)."""
        if self._tecleado is None:
            return None
        el, h, t = self._tecleado
        if ultimo_toque[0] >= t or time.monotonic() - t > 30 or h != foco.user32.GetForegroundWindow():
            return None
        return {**el, "seleccion": 0}


# ---------------------------------------------------- limite del servidor
ESPERAS = (5, 10, 20, 30)
CORTES = (1, 3, 6, 10)


def sin_red(exc) -> bool:
    """No se llego a conectar: la peticion no ha salido."""
    import httpx

    while exc and not isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout)):
        exc = exc.__cause__ or exc.__context__
    return exc is not None


def con_esperas(provider, piensa=True):
    """Una rafaga la cortan con un 429 que se pasa solo, la red se va unos segundos y algun modelo contesta a veces
    vacio. Repite, pero solo si aun no habia llegado nada: asi ninguna accion se ejecuta dos veces."""
    original = provider.stream

    async def stream(*a, **k):
        if piensa:
            Avisos.pensando()
        vacias = 0
        for espera, corte in zip((*ESPERAS, None), (*CORTES, None)):
            empezado = False
            try:
                async for trozo in original(*a, **k):
                    empezado = True
                    yield trozo
                if empezado or vacias == 2:
                    return
                vacias += 1
                print("respuesta vacia: se pide otra vez", flush=True)
            except Exception as exc:
                red = sin_red(exc)
                if empezado or espera is None or not red and (getattr(exc, "status", None) != 429 or modelos.agotado(str(exc))):
                    raise
                espera = corte if red else espera
                print(f"espera: {espera} s, " + ("no hay red" if red else f"por el limite de {modelos.empresa(provider.name)}"), flush=True)
                Avisos.esperando(espera, red)
                await asyncio.sleep(espera)

    provider.stream = stream
    return provider


# -------------------------------------------------- verificacion final
class ConMasTokens:
    """El modelo razona antes de contestar: deja sitio para la respuesta. Y la guarda: Freefall tira el motivo."""

    def __init__(self, provider):
        self._p, self.name, self.dicho = provider, provider.name, ""

    async def stream(self, messages, *, images=(), max_tokens=0):
        async for trozo in self._p.stream(messages, images=images, max_tokens=max(2500, max_tokens)):
            self.dicho += trozo
            yield trozo

    def por_que(self) -> str:
        m = re.search(r'"why"\s*:\s*("(?:[^"\\]|\\.)*")', self.dicho)
        return json.loads(m[1], strict=False)[:400] if m else ""


def pregunta_final(texto: str, pruebas: str = "") -> str:
    """La pregunta de "¿esta hecho?". El proyecto da por esperado lo que dice el agente, y
    el modelo a veces juzgaba eso en vez de lo que pediste: aqui es solo un dato dudoso."""
    tarea, _, informe = texto.partition("\nExpected effect: ")
    return (
        f"{tarea}\nExpected effect: the result this Task asks for is on the screen now.\n"
        f"Agent's report (unverified; it may be wrong or about another task): {informe}\n"
        + (f"Recorded by the computer (reliable):\n{pruebas}\n" if pruebas else "")
        + "Compare every specific detail of the Task (app, site, song, title, name, number, text, which one of "
        "several) with the images. A different app or a different song is not done: probability 0. A text that was "
        "asked for and is cut short, incomplete or not the one asked for is not done: probability 0. If the Task asks for the "
        "first, second or last of a list, count from where the whole list begins, not from what is visible. What comes right before "
        "the text on the page tells: the first has no other item of the list before it, the second has exactly one. The wrong one, "
        "or the right one together with others that were not asked for: probability 0. "
        'In your answer put "why" before "probability": one short sentence with the detail that decides it.'
        + (" The Task was dictated and a title may be misheard: judge by the real title it sounds like." if por_voz.is_set() else "")
        + f" Sound playing right now: {', '.join(abrir.sonido.sonando()) or 'none'}."
    )


class Decisor:
    """Riesgo y demas preguntas: el comprobador local del proyecto (gratis, inmediato).
    "¿Esta terminado?": el modelo con la captura, solo cuando el agente dice que acabo.
    El local contesta siempre 0,5 a esa pregunta, o sea, lo da todo por bueno."""

    name = "local + modelo"

    def __init__(self, config):
        from freefall.decide.structured import StructuredDecider

        self.local = _get_decider("local", config)
        self.modelo, self.preguntar = con_esperas(dar_modelo(config.provider, config), piensa=False), StructuredDecider

    async def decide(self, questions, *, text="", images=(), state=None):
        if [q.name for q in questions] == ["step_done"]:
            if "everything the task asks for is complete" in text:
                # Comprobacion adelantada de cada turno: "aun no", sin gastar una llamada.
                a = (await self.local.decide(questions, text=text))[0]
                a.probability = 0.0
                return [a]
            Avisos.comprobando()
            antes, pruebas = await asyncio.to_thread(Cerebro.actual.pruebas) if Cerebro.actual else ([], "")
            dicho, por_que = await self._comprobar(questions, text=pregunta_final(text, pruebas), images=[*antes, *images], state=state)
            if Cerebro.actual and por_que and (dicho[0].probability or 0) < 0.5:
                Cerebro.actual.falta(por_que)
            return dicho
        return await self.local.decide(questions, text=text, images=images, state=state)

    PACIENCIA = 7.0

    async def _comprobar(self, preguntas, **k) -> tuple[list, str]:
        """(respuesta, motivo). Razonando a fondo; si tarda, pregunta tambien deprisa y vale lo primero que llegue."""
        async def una(a_fondo):
            modelos.a_fondo.set(a_fondo)  # cada tarea tiene su copia
            oye = ConMasTokens(self.modelo)
            return await self.preguntar(oye).decide(preguntas, **k), oye.por_que()

        van = {asyncio.create_task(una(True))}
        try:
            listas, _ = await asyncio.wait(van, timeout=self.PACIENCIA)
            if not listas or next(iter(listas)).exception():
                van |= {asyncio.create_task(una(False))}
            fallo, quedan = None, set(van)
            while quedan:
                listas, quedan = await asyncio.wait(quedan, return_when=asyncio.FIRST_COMPLETED)
                for t in listas:
                    if not (fallo := t.exception()):
                        return t.result()
            raise fallo
        finally:
            for t in van:
                t.cancel()


REGLA = """
The user's own work comes first:
- In an editor or office app that the user already had open, start a new document (ctrl+n) before typing, unless the task names an existing one. Never type into, replace or close text that was already there. One that you open yourself comes up empty: no ctrl+n there, and what you put in it is yours. To redo it, press ctrl+a and paste or type again.
- Save a file only if the Task asks for it. Do what the Task asks and nothing after it: the moment it is done, write done.
- Never navigate away from a page the user had open: open "https://..." always uses a new tab.

- If the Task does not ask for anything (stray talk, a sentence that makes no sense), do nothing at all: never type it anywhere. Reply only: say "No he entendido la orden"
- Each turn says which apps are playing sound. If the browser is playing, the video or song is already running: do not click it again, that pauses it. If it should be playing and there is no sound, press play once and look at the next turn.
- say ends the Task: only to ask the user for something you cannot go on without, never to tell what you see, think or will do. If the Task is a question, its answer goes in done.
- In done, tell only what you did yourself and what the last screenshot shows, nothing more: a page of search results is not an open video, and an open video is not playing unless you see it playing.

Three more commands, the way to get anywhere on this computer and to carry text:
open "https://..."        (that page in a new browser tab, in front. Start here for anything on the web, straight at the search results when you can)
open "Name"               (switch to that app, or start it: open "Bloc de notas", open "Descargas"; open "Chrome" goes back to the page you had open there)
copy X Y W H              (puts the exact text inside that box of the screenshot on the clipboard, whole, also what the page hides behind "read more")
- To take text from one place to another: copy with a box around just that text, without the name, date or buttons next to it unless the Task asks for them. The turn ends there: next turn you are told what was copied and what comes right before it. If the whole text asked for is there, open the other app and press ctrl+v; a name or a date that came along with it does no harm. If only the name or the date is there, that is not it: copy again. Do not drag to select and do not retype it from memory.
- "The first one" is where the whole list begins, not the first you happen to see after scrolling. If the list goes on above, go back up to where it begins (press ctrl+home and come down again).
- A turn scrolls down one screen at most (about 570), so that nothing goes by unseen: one scroll, then look. press end goes to the very end.
- A page loads more as you scroll. An empty area is a part still loading: scroll back up a little and wait 1500.
- Each turn says which window is in front: your keys go there and nowhere else. If it is not the one you need, open the right one before you press or type anything.
- Use open first: it is instant. If it says the app was not found or it shows no window, find it like a person would: press win, open the full list of apps and click it by the name next to its icon. Never cycle with alt+tab.
"""
_TaskStore = tareas.TaskStore


def solo_esta_tarea(ruta=None, session="", **k):
    """Lista de tareas en memoria. El proyecto la guarda en disco entre usos, y una
    tarea vieja sin terminar se colaba al acabar la que habias pedido."""
    return _TaskStore(":memory:", session=session, **k)


DICTADA = """
The task was dictated and transcribed by a speech model, so a word may be misheard (often a foreign name or
title inside a Spanish sentence). If a word does not fit, use the one that sounds like it and makes sense.
Ignore leftover words that make no sense: never guess an extra action from them. The request comes first; unrelated
sentences after it are a video or people in the background, not part of the Task.
"""
por_voz = threading.Event()
_system_prompt = cerebro.system_prompt
_get_decider = decide.get_decider
_get_provider = providers.get_provider


_build_context = cerebro.build_context
# Botones que hablan por ti. Un modelo que apunta un poco alto le daba a «Me gusta» creyendo abrir los comentarios.
REACCION = re.compile(r"^(no )?me gusta|^ya no me gusta|^(dis)?like\b|^suscri|^subscribe|^seguir\b|^follow\b|^compartir en|^repost", re.I)
REACCIONA = re.compile(r"gust|\blike|suscri|subscri|\bsig[uo]|\bsegui|follow|compart|repost", re.I)
PUESTO = re.compile(r"\b(primer|segund[oa]|tercer|cuart[oa]|quint[oa]|[uú]ltim[oa]|first|second|third|last)|\b\d+(er|ro|ra|do|da|to|ta|st|nd|rd|th|[.]?[º°ª])", re.I)
GUARDAR = re.compile(r"guard|salv|archiv|ficher|export|descarg|\bpdf\b|\bsav|\bfile|download|ctrl", re.I)
PORTAPAPELES = re.compile(r"\bpeg[aáuo]|paste|portapapeles|clipboard|copiad", re.I)  # la tarea cuenta con lo que ya tenias copiado


def contexto(**k) -> str:
    """Lo que lee el modelo en cada paso. En vez de las 12 ultimas ordenes sueltas, todo lo hecho paso a paso
    y en que ventana: sin eso repetia caminos. Al registro va sin los titulos."""
    c = Cerebro.actual
    if c is not None and k["confirmed"] is c.confirmed:
        privado = bool(c.private_hints) and c.private_hints[0] in (k.get("hints") or ())
        pasos = [f"{n}. in {titulo if privado else app}: {'; '.join(o if len(o) <= 160 else o[:150] + '…' for o in hechas)}"
                 for n, app, titulo, hechas in c._pasos[-20:]]
        k["confirmed"] = ["(turn, window in front, lines)\n" + "\n".join(pasos)] if pasos else []
        if k.get("tasks_summary", "").count("\n") == 0:
            k["tasks_summary"] = ""  # solo repetia la tarea
    return _build_context(**k)


class Cerebro(cerebro.Brain):
    resultado = None  # como acabo la ultima tarea, con su texto entero
    actual = None

    bajado = 0  # cuanto ha bajado la pagina en este paso

    async def _turn(self, turn):
        """Antes de cada paso, que ventana hay delante y lo que se copio. Nada de eso va al registro."""
        self._apuntar()
        self.bajado = 0
        self._sitio = await asyncio.to_thread(abrir.delante)
        self._vistas.pop(self._sitio, None)
        self._vistas[self._sitio] = self.ring.newest()
        self._turno = turn
        self.hints = [h for h in self.hints if h not in self.private_hints]
        dichos, self._recados = self._recados, []
        if plan := getattr(self.provider, "plan", ""):
            dichos.insert(0, f"What you noted last turn: «{plan}»")
        self.private_hints = [await asyncio.to_thread(abrir.situacion), *dichos]
        self.hints += self.private_hints
        try:
            return await super()._turn(turn)
        except Exception:
            self._recados = dichos  # se vuelve a planear el mismo paso
            raise

    bajo = (None, None)  # (clic, el boton que hay de verdad en esas coordenadas)

    async def _dispatch(self, cmd, timing, frame, assessment=None, plan=None):
        if cmd.verb in ("click", "double") and "x" in cmd.args and frame is not None and not self.cfg.dry_run:
            boton = await en_punto(cmd, frame)
            if boton is None and foco.programa_delante() in abrir.WEB:
                m = Mapping.for_frame(frame)
                if cerca := await asyncio.to_thread(foco.enlace_cerca, *m.to_global(cmd.args["x"], cmd.args["y"])):
                    boton = cerca[2]
                    cmd.args["x"], cmd.args["y"] = m.to_shot(*cerca[:2]) or (cmd.args["x"], cmd.args["y"])
                    self.print(f"  apunto al lado de un enlace: pulsa en {cmd.args['x']} {cmd.args['y']}")
            self.bajo = (cmd, boton)
        await super()._dispatch(cmd, timing, frame, assessment, plan)

    def pulsado(self, cmd) -> None:
        """Lo que ha pulsado, por su nombre: si apunto mal, el modelo lo ve en el paso siguiente. No va al registro."""
        if self.bajo[0] is not None and self.bajo[0].raw == cmd.raw and self.bajo[1]:
            self._recados.append(f"{cmd.as_written} landed on: {self.bajo[1]['role']} «{self.bajo[1]['title'][:90]}».")

    def _apuntar(self) -> None:
        """Lo que hizo el paso anterior, con la ventana que tenia delante."""
        if nuevas := self.confirmed[self._apuntadas:]:
            self._pasos.append((self._turno, *self._sitio, nuevas))
        self._apuntadas = len(self.confirmed)

    def _inspect(self, cmd, frame):
        """Un zoom de verdad: esa parte de la pantalla de ahora, a su resolucion real. El proyecto estira la
        captura del principio del paso, ya reducida: ni mas detalle, ni lo que hay despues de un scroll."""
        a = cmd.args
        if a["w"] * a["h"] > 0.4 * frame.width * frame.height:
            self.feedback.append("inspect skipped: that is most of the screen, and every turn already brings a new full screenshot.")
            return
        try:
            self.extra_images.append(de_cerca(frame, (a["x"], a["y"], a["w"], a["h"])))
            self._inspect_source = self.ring.newest() or frame
        except Exception:
            super()._inspect(cmd, self.ring.newest() or frame)

    async def _decide(self, questions, *, text, images=()):
        """El proyecto da 8 s a cada pregunta. Mirar bien si esta terminado tarda a veces mas, y un trabajo bien
        hecho acababa en «no pude comprobarlo»."""
        if [q.name for q in questions] != ["step_done"]:
            return await super()._decide(questions, text=text, images=images)
        t0 = time.perf_counter()
        try:
            async with asyncio.timeout(30):
                dicho = await self.decider.decide(questions, text=text, images=list(images))
        except Exception as exc:
            self.print(f"decide step_done failed: {type(exc).__name__}: {str(exc)[:120]}")
            self._log("decision_error", questions=["step_done"], error=str(exc)[:300])
            return None
        self._log("decision", backend=self.decider.name, ms=round((time.perf_counter() - t0) * 1000, 1),
                  answers=[{k: v for k, v in a.__dict__.items() if v is not None} for a in dicho])
        return dicho

    _insiste = False

    def _asked(self) -> bool:
        """Un `say` suelto acaba la tarea, como si te preguntara algo. Hay modelos que piensan en voz alta con el:
        si no es una pregunta, se les dice una vez que sigan."""
        if not super()._asked():
            self._insiste = False
            return False
        if self._insiste or "?" in self.said[-1] or "No he entendido" in self.said[-1]:
            return True
        self._insiste = True
        self.feedback.append(
            'Your last reply was only a say, which would end the Task here, undone. If you can go on, write the next commands now. '
            'If it is finished, write done "..." with the result. Only if you cannot go on without the user, ask them a question with say.'
        )
        return False

    def falta(self, por_que: str) -> None:
        """Freefall solo le dice al modelo que aun no esta. Sin el motivo, contestaba "done" una y otra vez."""
        self._recados.append(f"The check looked at the result and says why it is not done: {por_que}")
        if os.environ.get("HEXFALL_DEPURAR"):  # solo en las pruebas: puede llevar texto de la pantalla
            self.print(f"  motivo: {por_que}")

    def corta(self, motivo: str) -> None:
        """Una linea no hizo lo que las siguientes daban por hecho: no se ejecutan."""
        self._refused_turn = True
        self.feedback.append(f"{motivo} The rest of that turn was skipped.")

    def copiado(self, texto: str, frame=None, caja=None, previo: str = "", trozos=()) -> None:
        """Hay algo nuevo en el portapapeles. El modelo ve que es en el paso siguiente; al registro, solo cuanto."""
        self._copias.append((texto, self._sitio[1], frame, caja, previo))
        corto = texto if len(texto) <= 1500 else f"{texto[:1000]} […] {texto[-400:]}"
        self._recados.append((f"On the clipboard now, {len(texto)} characters: «{corto}»" if texto else "On the clipboard now: something that is not text.")
                             + (" It is made of these pieces (X Y W H): " + "; ".join(f"{' '.join(map(str, z))} «{t.strip()[:40]}»" for z, t in trozos) + ". If one is not wanted, copy again with a box that leaves it out."
                                if 1 < len(trozos) <= 6 else "")
                             + (f" Right before it on the page: «{previo}»." if previo else "")
                             + (" The Task asks for one by its place in the list: the first has no other of its kind before it, the second has exactly one. "
                                "Count them there. If this is not the one, or you do not see where the list begins, go up and look." if previo and PUESTO.search(self.task) else ""))
        if caja:  # antes de pegarlo hay que mirar si es eso: lo que venga detras en este paso no se hace
            self._refused_turn = True
        self.print(f"  copiado: {len(texto)} letras")

    def pruebas(self) -> tuple[list, str]:
        """Para comprobar el final. La ultima captura no enseña de donde salio lo que se copio, ni si esta entero."""
        antes, dicho = [], []
        for texto, titulo, frame, caja, previo in self._copias[-2:]:
            corto = texto if len(texto) <= 3000 else f"{texto[:2000]} […] {texto[-800:]}"
            donde = ""
            if frame is not None:
                antes.append(marcada(frame, caja))
                donde = f", inside the red box of image {len(antes)}"
            dicho.append(f"- The agent copied this text, whole, from {titulo}{donde}: «{corto}»"
                         + (f". Right before it on the page, seen or not: «{previo}»" if previo else ""))
        if not antes:
            for sitio, frame in [v for v in self._vistas.items() if v[0] != self._sitio][-2:]:
                antes.append(frame)
                dicho.append(f"- Image {len(antes)}: {sitio[1]}, seen before.")
        if (t := foco.contenido()) is not None:
            dicho.append(f"- Whole text of the document in front now ({foco.nombre(foco.programa_delante())}): «{t}»")
            if self._copias and (ultimo := self._copias[-1][0].strip()) and ultimo in t and (sobra := t.replace(ultimo, "", 1).strip()):
                dicho.append(f"- Besides the last copied text, that document also holds this: «{sobra[:300]}»")
        if antes:
            dicho.append("- The last image is the screen now.")
        return antes, "\n".join(dicho)

    # ---- no escribir en tus ventanas si no toca. Lo que ya tenias abierto es tuyo: antes de
    # mandarle teclas, el agente tiene que haberlo elegido (con open, o pulsando dentro).
    _tuyas: frozenset = frozenset()
    _elegidas: set = frozenset()
    _motivo = None

    mios: set = frozenset()  # ventanas con un documento que empezo el agente, vacio

    def elegir(self, h) -> None:
        self._elegidas |= {h}

    def _fuera_de_sitio(self, cmd) -> str | None:
        """Por que esta linea no debe ir a la ventana de delante, o None."""
        if self.cfg.dry_run or self._releasing:
            return None
        if cmd.verb in ("click", "double", "drag", "copy") and self._turn_verbs & {"open", "scroll"}:
            return "the screen has moved since the screenshot you see, so those coordinates are now somewhere else. Do it next turn."
        if self.bajo[0] is cmd and self.bajo[1] and REACCION.search(self.bajo[1]["title"]) and not REACCIONA.search(self.task):
            return (f'that is the button "{self.bajo[1]["title"][:60]}", which speaks for the user and the Task does not ask for it. '
                    "What you want is somewhere else: look again at the exact place.")
        if cmd.verb not in ("type", "press"):
            return None
        teclas = set(cmd.args.get("keys", ()))
        if {"control", "v"} <= teclas and not self._copias and not PORTAPAPELES.search(self.task):
            return "nothing has been copied in this task, so the clipboard holds something older. Get the text with copy X Y W H first."
        if {"control", "s"} <= teclas and not GUARDAR.search(self.task):
            return "the Task does not ask to save anything, so leave it unsaved. If the rest is done, write done."
        if teclas == {"option", "tab"}:
            return 'alt+tab only flips between two windows. Use open "Name" or open "https://...".'
        if {"control", "o"} <= teclas:
            self.mios.discard(foco.user32.GetForegroundWindow())  # va a abrir otro ahi, que puede ser tuyo
        if "cmd" in teclas or (teclas and teclas <= {"escape", "volumeup", "volumedown", "mute"}):
            return None  # Inicio y el volumen no son de ninguna ventana
        h = foco.user32.GetForegroundWindow()
        if abrir.es_panel(h):
            return (
                "no app is in front, only the desktop, the taskbar or a Windows panel, so the keys would be lost. "
                'Bring the app you need with open "Name" or open "https://...", check that it is in front, then type.'
            )
        if h in self._elegidas or h not in self._tuyas:
            return None  # la eligio, o se ha abierto durante la tarea
        return (
            f"the window in front is {foco.nombre(foco.programa_delante())}, which the user already had open and you have not chosen. "
            'If the Task needs another app or a web page, go there first with open "Name" or open "https://...". '
            "Only if the Task is about this very window, click the place inside it where the text goes, then type."
        )

    def refuses(self, cmd):
        self._motivo = None
        if super().refuses(cmd):
            return True
        self._motivo = self._fuera_de_sitio(cmd)
        return self._motivo is not None

    def _refuse(self, cmd, timing, assessment):
        if self._motivo is None:
            return super()._refuse(cmd, timing, assessment)
        self._not_run(cmd)
        if assessment is not None:
            assessment.cancel()
        timing.dispatched_t = self.clock.now()
        timing.extra["verdict"] = "deny"
        self._refused_turn = True  # las lineas que quedan de este paso contaban con esta
        self.confirmed.append(f"{cmd.as_written} (refused)")
        self.feedback.append(f"{cmd.as_written} refused: {self._motivo} The rest of that turn was skipped.")
        self.print(f"  FUERA DE SITIO: {cmd.verb} en {foco.nombre(foco.programa_delante())}, no enviado")
        self._finish_timing(timing)

    async def run(self, task):
        Cerebro.actual = self
        self._pasos, self._apuntadas, self._turno, self._sitio = [], 0, 0, ("the desktop", "the desktop")
        self._recados, self._copias, self._vistas, self.mios = [], [], {}, set()
        self._tuyas, self._elegidas = frozenset(h for h, _, _ in abrir.ventanas()), set()
        Cerebro.resultado = await super().run(task)
        return Cerebro.resultado


def de_cerca(frame, caja) -> Frame:
    """Un trozo de la pantalla, sin reducir."""
    import mss
    from PIL import Image

    x, y, w, h = caja
    x2, y2 = min(x + w, frame.width), min(y + h, frame.height)
    m = Mapping.for_frame(frame)
    (izq, arr), (der, aba) = m.to_global(max(0, x), max(0, y)), m.to_global(x2, y2)
    with mss.MSS() as s:
        g = s.grab({"left": round(izq), "top": round(arr), "width": max(1, round(der - izq)), "height": max(1, round(aba - arr))})
    im = Image.frombytes("RGB", g.size, g.rgb)
    if (escala := min(3.0, 900 / max(im.size))) > 1:
        im = im.resize((round(im.width * escala), round(im.height * escala)), Image.LANCZOS)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=80)
    return Frame(jpeg=b.getvalue(), width=im.width, height=im.height, t=frame.t, label=f"inspect {(max(0, x), max(0, y), x2, y2)}")


def marcada(frame, caja):
    """La captura con un recuadro rojo en lo que se copio."""
    from PIL import Image, ImageDraw

    im = Image.open(io.BytesIO(frame.jpeg)).convert("RGB")
    x, y, w, h = caja
    ImageDraw.Draw(im).rectangle((x - 3, y - 3, x + w + 3, y + h + 3), outline="red", width=3)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=75)
    return Frame(jpeg=b.getvalue(), width=im.width, height=im.height, t=frame.t)


class Freno(safety.KillSwitch):
    actual = None

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        Freno.actual = self


def instalar() -> None:
    paquete_cerebro.Brain = Cerebro
    safety.KillSwitch = Freno
    safety.terminal_confirm = confirmar
    safety.SafetyGate = PuertaWindows
    tareas.TaskStore = solo_esta_tarea
    # Sin la parte de dibujar sobre la pantalla: Hexfall no la tiene y el modelo perdia lineas marcando cosas.
    cerebro.system_prompt = lambda *a, **k: _system_prompt(*a, **{**k, "draw": False}) + REGLA.replace('open "Chrome"', f'open "{abrir.navegador()}"') + (DICTADA if por_voz.is_set() else "")
    cerebro.build_context = contexto
    cerebro.LineParser = lineas.Lineas
    providers.get_provider = lambda spec, config=None: con_esperas(dar_modelo(spec, config, ordenes=True))
    interrupt.UserInputMonitor.handle = handle
    decide.get_decider = lambda spec, config=None: Decisor(config)


OIDO = """A desktop assistant heard the text below through an open microphone. A Spanish speech recognizer wrote it down, and it often mangles foreign names and titles.

If it asks the assistant for nothing (people talking to each other, a video, a song, stray words), answer only: OTHER

Otherwise someone is telling the assistant to do something on the computer: open, search, play, write, copy, summarize, find, change, read or explain something (a page, a comment, a file). Answer only with that request as the person most likely said it, in the same language, on one line:
- Fix misheard words with what makes sense together. A title next to an artist must be a real one by that artist that sounds like what was written: "la canción jei yud de los bítels" is "la canción Hey Jude de los Beatles".
- Drop whatever follows the request and has nothing to do with it (a video, other people, noise).
- Never add, answer or change what is asked. If nothing is wrong, repeat it exactly."""


def suena_igual(oido: str, dicho: str) -> bool:
    """¿El arreglo es lo mismo mejor escrito, o se lo ha inventado? Cada trozo cambiado tiene
    que parecerse al que sustituye. Quitar el ruido del final se puede; anadir cosas, no."""
    a, b = ([p.strip("«».,;:¿?¡!\"'") for p in abrir.llano(t).split()] for t in (oido, dicho))
    for tipo, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        viejo, nuevo = " ".join(a[i1:i2]), " ".join(b[j1:j2])
        if tipo == "insert" and any(len(p) > 3 for p in b[j1:j2]):
            return False
        if tipo == "delete" and i2 < len(a) and any(len(p) > 3 for p in a[i1:i2]):
            return False
        if tipo == "replace":
            mejor = max(difflib.SequenceMatcher(None, viejo[:n], nuevo, autojunk=False).ratio() for n in (len(viejo), len(nuevo) + 2))
            if mejor < 0.5 or (i2 < len(a) and len(viejo) > 2 * len(nuevo) + 6):
                return False
    return bool(b)


async def _entender(texto: str) -> str:
    cfg = cli.load_config(AQUI / "config.toml")
    modelo, dicho = dar_modelo(cfg.provider, cfg), ""
    try:
        async with asyncio.timeout(5):
            async for trozo in modelo.stream([providers.Message("system", OIDO), providers.Message("user", texto)], max_tokens=900):
                dicho += trozo
    finally:
        await http.aclose_all()
    return " ".join(dicho.split())


def entender(texto: str) -> tuple[bool, str]:
    """(va para Hexfall, la orden con lo mal oido arreglado). El modelo ve solo el texto, sin captura.
    Si no contesta a tiempo o se inventa algo, la orden se queda como se oyo."""
    evidente = imperative(texto)
    try:
        dicho = asyncio.run(_entender(texto))
    except Exception:
        return evidente, texto
    if not dicho or dicho.strip(" .").upper() == "OTHER":
        return evidente, texto
    return True, dicho if suena_igual(texto, dicho) else texto


def parar() -> None:
    if Freno.actual:
        Freno.actual.trigger("parado desde Hexfall")


def hacer(orden: str, dictada: bool = False, extra=("--live", "--yes-live")):
    """Hace la tarea. Devuelve (estado, texto para ti): done, asked, unverified, max_turns,
    timeout, stopped, stuck o error. Todo lo que pasa va a registros."""
    registros = AQUI / "registros"
    registros.mkdir(exist_ok=True)
    Cerebro.resultado = None
    por_voz.set() if dictada else por_voz.clear()
    ruta = registros / f"{time.strftime('%Y%m%d-%H%M%S')}.log"
    with open(ruta, "w", encoding="utf-8", buffering=1) as f, contextlib.redirect_stdout(f), contextlib.redirect_stderr(f):
        try:
            cli.main(["run", *extra, "--config", str(AQUI / "config.toml"), "--runs-dir", str(registros), "--text", orden])
        except modelos.SinModelo as exc:
            print(exc)
            return "error", str(exc)
        except Exception as exc:
            import traceback

            traceback.print_exc()
            return "error", modelos.explicar(type(exc).__name__, modelo())
        finally:
            raton_en_uso.clear()
    if (r := Cerebro.resultado) is None:
        return "error", ""  # no llego a arrancar: el motivo, en el registro
    if r.status in ("done", "asked"):
        return r.status, r.summary or ""
    return r.status, modelos.explicar(r.error or "", modelo()) if r.status == "error" else ""

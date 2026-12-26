"""Una tarea de principio a fin, con el Freefall original (nucleo/) sin modificarlo.

Lo que se le anade, enganchado desde fuera:
  - la clave de MiniMax, leida de Pi Agent y solo en memoria;
  - que se va a pulsar y donde se escribe (foco.py), para preguntar solo cuando importa;
  - la comprobacion de "terminado" hecha por MiniMax mirando la pantalla;
  - avisos para la interfaz: pensando, comprobando, esperando, preguntando.
"""

import asyncio
import contextlib
import contextvars
import difflib
import json
import os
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
import freefall.providers.anthropic as anthropic  # noqa: E402
import freefall.safety as safety  # noqa: E402
import freefall.tasks as tareas  # noqa: E402
from freefall import cli  # noqa: E402
from freefall.act import interrupt  # noqa: E402
from freefall.act.mapping import Mapping  # noqa: E402
from freefall.decide.local import imperative  # noqa: E402
from freefall.safety.gate import TEXT_VERBS, SafetyGate, Verdict, has_line_break, presses_focus  # noqa: E402

CLAVE = "FREEFALL_MINIMAX_KEY"
ESC = 0x1B


class Avisos:
    """Lo que la interfaz quiere saber. Se llaman desde el hilo de la tarea."""

    pensando = staticmethod(lambda: None)
    comprobando = staticmethod(lambda: None)
    esperando = staticmethod(lambda segundos: None)
    preguntar = staticmethod(lambda texto: False)  # sin interfaz, nadie puede decir que si


# ---------------------------------------------------------------- clave
def cargar_clave() -> None:
    datos = json.loads((Path.home() / ".pi/agent/auth.json").read_text(encoding="utf-8-sig"))
    os.environ[CLAVE] = datos["minimax"]["key"]


def modelo() -> str:
    """El de config.toml, sin el formato de API que lleva delante."""
    return tomllib.loads((AQUI / "config.toml").read_text(encoding="utf-8"))["provider"].partition(":")[2]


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
            boton = await asyncio.to_thread(foco.en_punto, *Mapping.for_frame(frame).to_global(cmd.args["x"], cmd.args["y"]))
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
                if v.action != "deny" and pisa_seleccion(cmd) and (motivo := perderia_texto(elemento)):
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


# ------------------------------------------------------ limite de MiniMax
ESPERAS = (5, 10, 20, 30)
ESFUERZO = tomllib.loads((AQUI / "config.toml").read_text(encoding="utf-8")).get("reasoning_effort", "")
_build_payload = anthropic.build_payload
a_fondo = contextvars.ContextVar("a_fondo", default=False)  # comprobar el final si razona todo lo que quiera


def con_esfuerzo(*a) -> dict:
    """reasoning_effort de config.toml, que el proyecto solo aplica a otros servidores.
    Sin el, MiniMax razona hasta 15 s para contestar una linea."""
    bajo = ESFUERZO and not a_fondo.get()
    return {**_build_payload(*a), **({"output_config": {"effort": ESFUERZO}} if bajo else {})}


def con_esperas(provider, piensa=True):
    """MiniMax corta las rafagas con un 429 que se pasa solo. Espera y repite, pero
    solo si aun no habia llegado nada: asi ninguna accion se ejecuta dos veces."""
    original = provider.stream

    async def stream(*a, **k):
        if piensa:
            Avisos.pensando()
        for espera in (*ESPERAS, None):
            empezado = False
            try:
                async for trozo in original(*a, **k):
                    empezado = True
                    yield trozo
                return
            except providers.ProviderError as exc:
                if empezado or espera is None or getattr(exc, "status", None) != 429:
                    raise
                print(f"espera: {espera} s por el limite de MiniMax", flush=True)
                Avisos.esperando(espera)
                await asyncio.sleep(espera)

    provider.stream = stream
    return provider


# -------------------------------------------------- verificacion final
class ConMasTokens:
    """El modelo razona antes de contestar: deja sitio para la respuesta."""

    def __init__(self, provider):
        self._p, self.name = provider, provider.name

    def stream(self, messages, *, images=(), max_tokens=0):
        return self._p.stream(messages, images=images, max_tokens=max(2500, max_tokens))


def pregunta_final(texto: str) -> str:
    """La pregunta de "¿esta hecho?". El proyecto da por esperado lo que dice el agente, y
    el modelo a veces juzgaba eso en vez de lo que pediste: aqui es solo un dato dudoso."""
    tarea, _, informe = texto.partition("\nExpected effect: ")
    return (
        f"{tarea}\nExpected effect: the result this Task asks for is on the screen now.\n"
        f"Agent's report (unverified; it may be wrong or about another task): {informe}\n"
        "Compare every specific detail of the Task (app, site, song, title, name, number, text) with the "
        "screenshot. A different app or a different song is not done: probability 0."
        + (" The Task was dictated and a title may be misheard: judge by the real title it sounds like." if por_voz.is_set() else "")
        + f" Sound playing right now: {', '.join(abrir.sonido.sonando()) or 'none'}."
    )


class Decisor:
    """Riesgo y demas preguntas: el comprobador local del proyecto (gratis, inmediato).
    "¿Esta terminado?": MiniMax con la captura, solo cuando el agente dice que acabo.
    El local contesta siempre 0,5 a esa pregunta, o sea, lo da todo por bueno."""

    name = "local + minimax"

    def __init__(self, config):
        from freefall.decide.structured import StructuredDecider

        self.local = _get_decider("local", config)
        self.modelo = StructuredDecider(ConMasTokens(con_esperas(_get_provider(config.provider, config), piensa=False)))

    async def decide(self, questions, *, text="", images=(), state=None):
        if [q.name for q in questions] == ["step_done"]:
            if "everything the task asks for is complete" in text:
                # Comprobacion adelantada de cada turno: "aun no", sin gastar una llamada.
                a = (await self.local.decide(questions, text=text))[0]
                a.probability = 0.0
                return [a]
            Avisos.comprobando()
            marca = a_fondo.set(True)
            try:
                return await self.modelo.decide(questions, text=pregunta_final(text), images=images, state=state)
            finally:
                a_fondo.reset(marca)
        return await self.local.decide(questions, text=text, images=images, state=state)


REGLA = """
The user's own work comes first:
- In an editor or office app, always start a new document (ctrl+n) before typing, unless the task names an existing one. Never type into, replace or close text that was already there.
- Never navigate away from a page the user had open: open "https://..." always uses a new tab.

- If the Task does not ask for anything (stray talk, a sentence that makes no sense), do nothing at all: never type it anywhere. Reply only: say "No he entendido la orden"
- Each turn says which apps are playing sound. If the browser is playing, the video or song is already running: do not click it again, that pauses it. If it should be playing and there is no sound, press play once and look at the next turn.
- In done, tell only what you did yourself and what the last screenshot shows, nothing more: a page of search results is not an open video, and an open video is not playing unless you see it playing.

Two more commands, the way to get anywhere on this computer:
open "https://..."        (that page in a new browser tab, in front. Start here for anything on the web, straight at the search results when you can)
open "Name"               (switch to that app, or start it: open "Bloc de notas", open "Descargas"; a browser opens in a new tab)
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


class Cerebro(cerebro.Brain):
    resultado = None  # como acabo la ultima tarea, con su texto entero
    actual = None

    async def _turn(self, turn):
        """Antes de cada paso, que ventana hay delante. Los titulos no van al registro."""
        self.hints = [h for h in self.hints if h not in self.private_hints]
        self.private_hints = [await asyncio.to_thread(abrir.situacion)]
        self.hints += self.private_hints
        return await super()._turn(turn)

    # ---- no escribir en tus ventanas si no toca. Lo que ya tenias abierto es tuyo: antes de
    # mandarle teclas, el agente tiene que haberlo elegido (con open, o pulsando dentro).
    _tuyas: frozenset = frozenset()
    _elegidas: set = frozenset()
    _motivo = None

    def elegir(self, h) -> None:
        self._elegidas |= {h}

    def _fuera_de_sitio(self, cmd) -> str | None:
        """Por que esta linea no debe ir a la ventana de delante, o None."""
        if cmd.verb not in ("type", "press") or self.cfg.dry_run or self._releasing:
            return None
        teclas = set(cmd.args.get("keys", ()))
        if teclas == {"option", "tab"}:
            return 'alt+tab only flips between two windows. Use open "Name" or open "https://...".'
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
        self._tuyas, self._elegidas = frozenset(h for h, _, _ in abrir.ventanas()), set()
        Cerebro.resultado = await super().run(task)
        return Cerebro.resultado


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
    cerebro.system_prompt = lambda *a, **k: _system_prompt(*a, **k) + REGLA + (DICTADA if por_voz.is_set() else "")
    providers.get_provider = lambda spec, config=None: con_esperas(_get_provider(spec, config))
    anthropic.build_payload = con_esfuerzo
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
    modelo, dicho = _get_provider(cfg.provider, cfg), ""
    try:
        async with asyncio.timeout(5):
            async for trozo in modelo.stream([providers.Message("system", OIDO), providers.Message("user", texto)], max_tokens=900):
                dicho += trozo
    finally:
        await http.aclose_all()
    return " ".join(dicho.split())


def entender(texto: str) -> tuple[bool, str]:
    """(va para Hexfall, la orden con lo mal oido arreglado). MiniMax ve solo el texto, sin captura.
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
    """Hace la tarea. Devuelve (estado, texto): done, asked, unverified, max_turns,
    timeout, stopped, stuck o error. Todo lo que pasa va a registros."""
    registros = AQUI / "registros"
    registros.mkdir(exist_ok=True)
    Cerebro.resultado = None
    por_voz.set() if dictada else por_voz.clear()
    ruta = registros / f"{time.strftime('%Y%m%d-%H%M%S')}.log"
    with open(ruta, "w", encoding="utf-8", buffering=1) as f, contextlib.redirect_stdout(f), contextlib.redirect_stderr(f):
        try:
            cli.main(["run", *extra, "--config", str(AQUI / "config.toml"), "--runs-dir", str(registros), "--text", orden])
        except Exception as exc:
            import traceback

            traceback.print_exc()
            return "error", type(exc).__name__
        finally:
            raton_en_uso.clear()
    if (r := Cerebro.resultado) is None:
        ultima = [x for x in ruta.read_text(encoding="utf-8").splitlines() if x.strip()][-1:]
        return "error", ultima[0] if ultima else "no arrancó"
    return r.status, (r.error if r.status == "error" else r.summary) or r.error or ""

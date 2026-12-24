"""Freefall en modo real con MiniMax.

Usa `freefall run --live` del proyecto original sin modificarlo. Aqui solo hay:
  1. la clave de MiniMax, leida de Pi Agent y solo en memoria;
  2. la ventana de confirmacion (Si/No) en lugar de la pregunta en la terminal,
     para que despues el foco vuelva a la aplicacion y no a la consola;
  3. el campo activo de Windows (foco.py), para preguntar solo cuando importa;
  4. la comprobacion de "tarea terminada" hecha por MiniMax mirando la pantalla.
"""

import asyncio
import contextlib
import ctypes
import json
import msvcrt
import os
import queue
import re
import sys
import threading
import time
import tomllib
from ctypes import wintypes
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI / "nucleo"))  # el Freefall original; motor\\ pone Python y sus librerias
sys.path.append(str(AQUI))

import foco  # noqa: E402
import voz  # noqa: E402
import freefall.brain.loop as cerebro  # noqa: E402
import freefall.decide as decide  # noqa: E402
import freefall.providers as providers  # noqa: E402
import freefall.safety as safety  # noqa: E402
import freefall.tasks as tareas  # noqa: E402
from freefall import cli  # noqa: E402
from freefall.act import interrupt  # noqa: E402
from freefall.commands import describe_command  # noqa: E402
from freefall.safety.gate import TEXT_VERBS, SafetyGate, Verdict, has_line_break, presses_focus  # noqa: E402

CLAVE = "FREEFALL_MINIMAX_KEY"
ESC = 0x1B
user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.GetForegroundWindow.restype = wintypes.HWND
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.MessageBoxTimeoutW.argtypes = [
    wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT, wintypes.WORD, wintypes.DWORD]
MB_SI_NO, MB_AVISO, MB_NO_POR_DEFECTO, MB_DELANTE, MB_ENCIMA = 0x4, 0x30, 0x100, 0x10000, 0x40000
SI = 6
MINIMIZAR, MOSTRAR_SIN_FOCO = 6, 4
MB_ACEPTAR_CANCELAR, CANCELAR = 0x1, 2
CONSOLAS = {"ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS"}


# ---------------------------------------------------------------- clave
def cargar_clave() -> None:
    datos = json.loads((Path.home() / ".pi/agent/auth.json").read_text(encoding="utf-8-sig"))
    os.environ[CLAVE] = datos["minimax"]["key"]


# --------------------------------------------------------- confirmacion
class Pregunta:
    abierta = False
    cerrada = float("-inf")

    @classmethod
    def respondiendo(cls) -> bool:
        return cls.abierta or time.monotonic() - cls.cerrada < 0.4


def preguntar(texto: str, espera_ms: int = 60_000) -> bool:
    """Si/No por encima de todo; "No" por defecto y si nadie responde. Solo vale
    un Si si la aplicacion que estaba delante vuelve a estarlo: asi lo siguiente
    que se escriba nunca cae en otra ventana."""
    antes = user32.GetForegroundWindow()
    Pregunta.abierta = True
    try:
        r = user32.MessageBoxTimeoutW(
            None, texto, "Freefall necesita tu permiso",
            MB_SI_NO | MB_AVISO | MB_NO_POR_DEFECTO | MB_DELANTE | MB_ENCIMA, 0, espera_ms)
    finally:
        Pregunta.abierta, Pregunta.cerrada = False, time.monotonic()
    if r != SI:
        return False
    for _ in range(20):
        if user32.GetForegroundWindow() == antes:
            return True
        user32.SetForegroundWindow(antes)
        time.sleep(0.05)
    return False


async def confirmar(cmd, verdict) -> bool:
    return await asyncio.to_thread(
        preguntar, f"Freefall quiere hacer esto:\n\n{describe_command(cmd)}\n\nMotivo: {verdict.reason}\n\n¿Permitirlo?")


_handle = interrupt.UserInputMonitor.handle


def handle(self, kind, keycode, tagged, now=None):
    # Tu clic en Si/No no es "tomar el control". Esc dos veces sigue parando todo.
    if Pregunta.respondiendo() and keycode != ESC:
        return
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
        return "no puedo ver si hay texto seleccionado que se borraria" if documento else ""
    return f"borraria {n} caracteres que estan seleccionados" if n > (0 if documento else 200) else ""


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
        teclado = presses_focus(cmd) or pisa_seleccion(cmd)
        if self.live and datos and teclado and v.action != "deny" and not v.force:
            elemento = await campo_activo()
            # Al registro: donde cae cada tecla (programa y tipo de campo, nunca su texto).
            print(f"  destino: {elemento.get('programa')} ({elemento['role']})" if elemento else "  destino: desconocido", flush=True)
            if elemento is not None:
                frame, context, plan = datos
                self._activo = (cmd, elemento)
                v = await super().assess(cmd, frame, context, **{**plan, "targets": [elemento]})
                if v.action != "deny" and pisa_seleccion(cmd) and (motivo := perderia_texto(elemento)):
                    v = Verdict("confirm", motivo, v.risk, v.decision_ms, v.backend, force=True)
        try:
            return await super().finalize(cmd, v)
        finally:
            self._activo = None


# ------------------------------------------------------ limite de MiniMax
ESPERAS = (5, 10, 20, 30)


def con_esperas(provider):
    """MiniMax corta las rafagas con un 429 que se pasa solo. Espera y repite, pero
    solo si aun no habia llegado nada: asi ninguna accion se ejecuta dos veces."""
    original = provider.stream

    async def stream(*a, **k):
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


JUEZ = """
Judge the Task itself. The expected effect is only the agent's own claim: if it describes something
other than what the Task asks for, or the screenshot does not show the Task's result, the probability is 0.
Compare every specific detail of the Task (song, title, name, number, text) with what is written on the
screen. A different one, for example another song by the same artist, is not done: probability 0."""


class Decisor:
    """Riesgo y demas preguntas: el comprobador local del proyecto (gratis, inmediato).
    "¿Esta terminado?": MiniMax con la captura, solo cuando el agente dice que acabo.
    El local contesta siempre 0,5 a esa pregunta, o sea, lo da todo por bueno."""

    name = "local + minimax"

    def __init__(self, config):
        from freefall.decide.structured import StructuredDecider
        from freefall.providers import get_provider

        self.local = _get_decider("local", config)
        self.modelo = StructuredDecider(ConMasTokens(get_provider(config.provider, config)))

    async def decide(self, questions, *, text="", images=(), state=None):
        if [q.name for q in questions] == ["step_done"]:
            if "everything the task asks for is complete" in text:
                # Comprobacion adelantada de cada turno: "aun no", sin gastar una llamada.
                a = (await self.local.decide(questions, text=text))[0]
                a.probability = 0.0
                return [a]
            return await self.modelo.decide(questions, text=text + JUEZ, images=images, state=state)
        return await self.local.decide(questions, text=text, images=images, state=state)


REGLA = """
The user's own work comes first:
- In an editor or office app, always start a new document (ctrl+n) before typing, unless the task names an existing one. Never type into, replace or close text that was already there.
- In a browser, always open a new tab (ctrl+t) first. Never navigate away from a page the user had open.
"""
_TaskStore = tareas.TaskStore


def solo_esta_tarea(ruta=None, session="", **k):
    """Lista de tareas en memoria. El proyecto la guarda en disco entre usos, y una
    tarea vieja sin terminar se colaba al acabar la que habias pedido."""
    return _TaskStore(":memory:", session=session, **k)


DICTADA = """
The task was dictated and transcribed by a speech model, so a word may be misheard (often a foreign name or
title inside a Spanish sentence). If a word does not fit, use the one that sounds like it and makes sense.
"""
por_voz = threading.Event()
_system_prompt = cerebro.system_prompt
_get_decider = decide.get_decider
_get_provider = providers.get_provider


def instalar() -> None:
    safety.terminal_confirm = confirmar
    safety.SafetyGate = PuertaWindows
    tareas.TaskStore = solo_esta_tarea
    cerebro.system_prompt = lambda *a, **k: _system_prompt(*a, **k) + REGLA + (DICTADA if por_voz.is_set() else "")
    providers.get_provider = lambda spec, config=None: con_esperas(_get_provider(spec, config))
    interrupt.UserInputMonitor.handle = handle
    decide.get_decider = lambda spec, config=None: Decisor(config)


# --------------------------------------------------------------- consola
ESTADOS = {
    "done": "Listo, comprobado en pantalla",
    "asked": "Freefall te pregunta",
    "unverified": "Dice que termino, pero no se pudo comprobar",
    "max_turns": "Se quedo sin pasos antes de terminar",
    "timeout": "Se acabo el tiempo",
    "stopped": "Detenido",
    "stuck": "Se atasco repitiendo lo mismo",
    "error": "Error",
}


class Salida:
    """Todo va al registro; en pantalla, solo lo que importa."""

    encoding = "utf-8"

    def __init__(self, consola, archivo):
        self.consola, self.archivo, self.resto = consola, archivo, ""

    def write(self, s):
        self.archivo.write(s)
        self.resto += s
        while "\n" in self.resto:
            linea, self.resto = self.resto.split("\n", 1)
            if texto := resumen(linea):
                print(texto, file=self.consola, flush=True)
        return len(s)

    def flush(self):
        self.archivo.flush()

    def isatty(self):
        return False


def resumen(linea: str) -> str | None:
    linea = re.sub(r"^\[\s*[\d.]+\] ", "", linea)
    if m := re.match(r'say: "(.*)"$', linea):
        return f"  Freefall: {m[1]}"
    if m := re.match(r"espera: (\d+) s", linea):
        return f"  MiniMax pide ir mas despacio: espero {m[1]} s y sigo."
    if "HTTP 429" in linea:
        return "  MiniMax ha puesto un limite a tu plan por ahora. Espera un poco y repite la tarea."
    if m := re.match(r"result: (\w+) after (\d+) turn\(s\), (\d+) command\(s\)(.*)$", linea):
        return f"\n  {ESTADOS.get(m[1], m[1])} ({m[2]} pasos, {m[3]} acciones){m[4]}"
    if linea.startswith(("KILL SWITCH", "refusing", "capture unavailable", "error:", "warning:", "  why:")):
        return f"  {linea.strip()}"
    return None


def ventana_consola():
    """La ventana donde se abrio Freefall, si es una consola."""
    h = user32.GetForegroundWindow()
    clase = ctypes.create_unicode_buffer(64)
    user32.GetClassNameW(h, clase, 64)
    return h if clase.value in CONSOLAS else None


def ejecutar(tarea: str, extra=("--live", "--yes-live"), consola=None) -> int:
    registros = AQUI / "registros"
    registros.mkdir(exist_ok=True)
    consola = consola or ventana_consola()
    if consola:
        user32.ShowWindow(consola, MINIMIZAR)  # si no, taparia la pantalla y recibiria las teclas
        time.sleep(0.4)
    with open(registros / f"{time.strftime('%Y%m%d-%H%M%S')}.log", "w", encoding="utf-8") as f:
        salida = Salida(sys.stdout, f)
        try:
            with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(salida):
                return cli.main(["run", *extra, "--config", str(AQUI / "config.toml"),
                                 "--runs-dir", str(registros), "--text", tarea])
        finally:
            if consola:
                user32.ShowWindow(consola, MOSTRAR_SIN_FOCO)


def confirmar_oido(texto: str) -> bool:
    """Lo que entendio Hex, unos segundos a la vista. Esc cancela; sin respuesta, sigue."""
    Pregunta.abierta = True
    try:
        r = user32.MessageBoxTimeoutW(
            None, f"{texto}\n\nEmpiezo en un momento. Esc para cancelar.", "Freefall te ha oido",
            MB_ACEPTAR_CANCELAR | MB_DELANTE | MB_ENCIMA, 0, 2500)
    finally:
        Pregunta.abierta, Pregunta.cerrada = False, time.monotonic()
    return r != CANCELAR


def leer_orden(ordenes: queue.Queue) -> tuple[str, str]:
    """La siguiente orden, escrita aqui o dicha a Hex: (origen, texto)."""
    escrito = ""
    while True:
        try:
            return ordenes.get(timeout=0.03)
        except queue.Empty:
            pass
        while msvcrt.kbhit():
            c = msvcrt.getwch()
            if c in "\x00\xe0":
                msvcrt.getwch()  # flechas y teclas de funcion
            elif c in "\r\n":
                print()
                return "teclado", escrito.strip()
            elif c == "\x03":
                raise KeyboardInterrupt
            elif c == "\x08":
                if escrito:
                    escrito = escrito[:-1]
                    print("\b \b", end="", flush=True)
            elif c.isprintable():
                escrito += c
                print(c, end="", flush=True)


def activar_voz(ordenes: queue.Queue, ocupado: threading.Event) -> str:
    nombre = tomllib.loads((AQUI / "voz.toml").read_text(encoding="utf-8"))["tecla"]
    if falta := voz.preparar():
        return f"Voz apagada: {falta}"
    voz.vigilar(voz.TECLAS[nombre], ocupado, lambda t, e: ordenes.put(("voz", t) if t else ("aviso", e)))
    return f"Para hablar, mantén pulsado {nombre.capitalize()}, di la orden y suelta."


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        cargar_clave()
    except (OSError, ValueError, KeyError):
        print("No encuentro la clave de MiniMax en Pi Agent (~/.pi/agent/auth.json).")
        return 2
    instalar()
    if len(sys.argv) > 1:
        return ejecutar(" ".join(sys.argv[1:]))
    consola, ordenes, ocupado = ventana_consola(), queue.Queue(), threading.Event()
    print("\n  FREEFALL · modo real · MiniMax\n")
    print(f"  {activar_voz(ordenes, ocupado)}")
    print("  O escribe aqui lo que quieres que haga. Usa tu raton y tu teclado.")
    print("  Esc dos veces lo para todo. Si mueves el raton, espera a que termines.")
    print("  Mientras trabaja envia capturas de toda tu pantalla a MiniMax: cierra antes lo privado.\n")
    while True:
        print("  ¿Que hago? > ", end="", flush=True)
        try:
            origen, tarea = leer_orden(ordenes)
        except KeyboardInterrupt:
            return 0
        if origen == "aviso":
            print(f"\n  {tarea}")
            continue
        if origen == "voz":
            print(f"(voz) {tarea}")
        if tarea.lower().strip(" .") in {"salir", "/salir", "exit"}:
            return 0
        if not tarea:
            continue
        ocupado.set()
        try:
            if origen == "voz" and not confirmar_oido(tarea):
                print("  Cancelado.")
                continue
            if origen == "voz":
                por_voz.set()
            ejecutar(tarea, consola=consola)
        finally:
            por_voz.clear()
            ocupado.clear()
        print()


if __name__ == "__main__":
    sys.exit(main())

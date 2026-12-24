"""La voz: Hex (anoma.ly/hex) escucha y transcribe en este PC; aqui solo se le
dice cuando empezar y cuando parar, y se recoge el texto sin pegarlo en ningun sitio."""

import ctypes
import os
import subprocess
import threading
import time
from pathlib import Path

HEX = Path(os.environ["APPDATA"]) / "hex" / "bin" / "hex.com"
SIN_VENTANA = 0x08000000
MINIMO_S, MAXIMO_S = 0.2, 60.0  # menos: un toque sin querer; mas: tecla atascada
HABLAR_S = 0.6  # si se suelta antes se descarta: con casi silencio, el modelo de voz inventa frases
TECLAS = {"ctrl derecho": 0xA3, "bloq mayus": 0x14, "f8": 0x77, "f10": 0x79, "pausa": 0x13}
_user32 = ctypes.WinDLL("user32")


class SinVoz(Exception):
    """Por que no hay texto, dicho para la persona."""


def hex_(*orden: str, espera_s: float = 20) -> subprocess.CompletedProcess:
    return subprocess.run([str(HEX), *orden], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=espera_s, creationflags=SIN_VENTANA)


def preparar() -> str | None:
    """Abre Hex si hace falta. Devuelve que falta, o None si puede escuchar."""
    if not HEX.is_file():
        return "Hex no esta instalado."
    try:
        r = hex_("start", espera_s=40)
        estado = hex_("status").stdout
    except (OSError, subprocess.TimeoutExpired):
        return "Hex no responde."
    if r.returncode:
        return (r.stderr or r.stdout).strip() or "Hex no arranca."
    lineas = {k: v.strip() for k, _, v in (l.partition("  ") for l in estado.splitlines())}
    if "not installed" in lineas.get("Model", ""):
        return "Hex aun esta descargando su modelo de voz."
    oido = lineas.get("Listener", "")
    return None if not oido.startswith("waiting") else f"Hex aun no escucha: abre su ventana y termina la configuracion ({oido})."


def _pulsada(vk: int) -> bool:
    return bool(_user32.GetAsyncKeyState(vk) & 0x8000)


def _otra(vk: int) -> bool:
    """Otra tecla a la vez: es un atajo (Ctrl+C), no una orden de voz."""
    propias = {vk, 0x11} if vk == 0xA3 else {vk}
    return any(_pulsada(k) for k in range(0x08, 0xDF) if k not in propias)


def escuchar(vk: int) -> str | None:
    """Con la tecla ya pulsada: graba hasta soltarla y devuelve el texto. None si se cancelo."""
    inicio = time.monotonic()
    r = hex_("dictation", "start")
    if r.returncode:
        raise SinVoz((r.stderr or r.stdout).strip() or "Hex no pudo empezar a grabar.")
    while _pulsada(vk) and time.monotonic() - inicio < MAXIMO_S:
        if _otra(vk):
            hex_("dictation", "cancel")
            return None
        time.sleep(0.02)
    if time.monotonic() - inicio < HABLAR_S:
        hex_("dictation", "cancel")
        return None
    r = hex_("dictation", "stop", "--print", espera_s=60)
    if r.returncode == 4:
        raise SinVoz("No te he oido. Mantén la tecla mientras hablas.")
    if r.returncode:
        raise SinVoz((r.stderr or r.stdout).strip() or "Hex no pudo transcribir.")
    return " ".join(r.stdout.split()) or None


def vigilar(vk: int, ocupado: threading.Event, al_terminar) -> threading.Thread:
    """Espera la tecla en segundo plano. `al_terminar(texto, error)` por cada orden."""

    def bucle():
        while True:
            time.sleep(0.02)
            if not _pulsada(vk):
                continue
            t, solo = time.monotonic(), True
            while _pulsada(vk) and solo and time.monotonic() - t < MINIMO_S:
                solo = not _otra(vk)
                time.sleep(0.01)
            if _pulsada(vk) and solo and not ocupado.is_set():
                try:
                    if texto := escuchar(vk):
                        al_terminar(texto, None)
                except SinVoz as exc:
                    al_terminar(None, str(exc))
                except (OSError, subprocess.TimeoutExpired):
                    al_terminar(None, "Hex no responde.")
            while _pulsada(vk):
                time.sleep(0.02)

    h = threading.Thread(target=bucle, name="voz", daemon=True)
    h.start()
    return h

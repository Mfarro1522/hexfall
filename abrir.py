"""Abrir una app, una carpeta o una pagina, y saber que ventana hay delante.
El Freefall de terminal no lo tiene en Windows y el modelo iba a ciegas con Alt+Tab."""

import contextlib
import ctypes
import json
import os
import subprocess
import threading
import time
import unicodedata
from ctypes import wintypes
from pathlib import Path

import foco
import sonido

u = foco.user32
u.IsWindowVisible.argtypes = u.IsIconic.argtypes = u.GetWindowTextLengthW.argtypes = u.BringWindowToTop.argtypes = [wintypes.HWND]
u.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
u.SetForegroundWindow.argtypes = [wintypes.HWND]
u.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
u.GetWindowLongPtrW.argtypes, u.GetWindowLongPtrW.restype = [wintypes.HWND, ctypes.c_int], ctypes.c_ssize_t
_CADA = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
u.keybd_event.argtypes = [ctypes.c_ubyte, ctypes.c_ubyte, wintypes.DWORD, ctypes.c_size_t]
u.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
u.EnumWindows.argtypes = [_CADA, wintypes.LPARAM]
_oculta = ctypes.WinDLL("dwmapi").DwmGetWindowAttribute
_oculta.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]

WEB = ("chrome.exe", "msedge.exe", "brave.exe", "firefox.exe", "opera.exe", "vivaldi.exe")
CARPETAS = {"descargas": "Downloads", "downloads": "Downloads", "documentos": "Documents", "documents": "Documents",
            "escritorio": "Desktop", "desktop": "Desktop", "imagenes": "Pictures", "pictures": "Pictures",
            "musica": "Music", "music": "Music", "videos": "Videos"}
# Las que trae Windows y a veces no salen en Inicio, o salen en otro idioma.
DE_WINDOWS = {"bloc de notas": "System32/notepad.exe", "notepad": "System32/notepad.exe",
              "explorador de archivos": "explorer.exe", "file explorer": "explorer.exe", "explorador": "explorer.exe"}
CAJON = ("Look for it yourself: press win, open the full list of apps (All / Todas), scroll it, "
         "and click the app by the name next to its icon")
_apps: dict[str, str] = {}  # nombre en el menu Inicio -> su identificador
_listas = threading.Event()


def llano(t: str) -> str:
    """Sin acentos ni mayusculas, para comparar nombres."""
    return " ".join("".join(c for c in unicodedata.normalize("NFD", t.casefold()) if unicodedata.category(c) != "Mn").split())


def cargar_apps() -> None:
    """Las apps del menu Inicio. Tarda un segundo: se llama al arrancar, en otro hilo."""
    with contextlib.suppress(OSError, ValueError, subprocess.TimeoutExpired):
        r = subprocess.run(["powershell", "-NoProfile", "-Command",
                            "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | ConvertTo-Json -Compress"],
                           capture_output=True, timeout=30, creationflags=0x08000000)
        _apps.update({a["Name"]: a["AppID"] for a in json.loads(r.stdout.decode("utf-8")) if a.get("Name")})
    _listas.set()


def ventanas() -> list[tuple[int, str, str]]:
    """(ventana, programa, titulo) de lo que hay abierto, de delante atras."""
    filas = []

    def una(h, _):
        if u.IsWindowVisible(h) and u.GetWindowTextLengthW(h) and not u.GetWindowLongPtrW(h, -20) & 0x80:
            tapada = wintypes.DWORD()
            _oculta(h, 14, ctypes.byref(tapada), 4)  # DWMWA_CLOAKED: apps suspendidas u otros escritorios
            pid = foco._pid(h)
            if not tapada.value and pid != os.getpid():
                t = ctypes.create_unicode_buffer(200)
                u.GetWindowTextW(h, t, 200)
                p = foco._programa(pid)
                if not (p == "explorer.exe" and t.value == "Program Manager"):
                    filas.append((h, p, t.value))
        return True

    u.EnumWindows(_CADA(una), 0)
    return filas


def es_panel(h) -> bool:
    """Un panel de Windows (notificaciones, ajustes rapidos), la barra de tareas o el escritorio:
    ahi no se escribe, y mientras tiene el foco no deja pasar delante a ninguna app."""
    if not h:
        return True
    p = foco._programa(foco._pid(h))
    if p in ("shellexperiencehost.exe", "shellhost.exe"):
        return True
    clase = ctypes.create_unicode_buffer(64)
    u.GetClassNameW(h, clase, 64)
    return p == "explorer.exe" and clase.value not in ("CabinetWClass", "#32770")


def situacion() -> str:
    """Para el modelo, en cada paso: adonde van las teclas y que mas hay abierto."""
    filas, delante = ventanas(), u.GetForegroundWindow()
    actual = next((f"{foco.nombre(p)} (\"{t[:80]}\")" for h, p, t in filas if h == delante), "none (the desktop, the taskbar or a Windows panel): open something before you type")
    otras = list(dict.fromkeys(foco.nombre(p) for h, p, _ in filas if h != delante))
    return f"Window in front, where your keys go: {actual}. Also open, behind it: {', '.join(otras) or 'nothing'}. Sound playing right now: {', '.join(sonido.sonando()) or 'none'}."


def _elegir(nombre: str, opciones) -> str | None:
    """El que se llama igual; si no, el mas corto que empieza asi o lo contiene."""
    q = llano(nombre).removesuffix(".exe")
    por = {o: llano(o) for o in opciones}
    for prueba in (lambda o: o == q, lambda o: o.startswith(q), lambda o: f" {q}" in f" {o}", lambda o: len(o) > 3 and f" {o} " in f" {q} "):
        if v := sorted((o for o in por if prueba(por[o])), key=len):
            return v[0]
    return None


def _traer(h) -> bool:
    if u.IsIconic(h):
        u.ShowWindow(h, 9)
    for intento in range(12):
        if u.GetForegroundWindow() == h:
            time.sleep(0.15)
            if u.GetForegroundWindow() == h:  # y sigue: no fue un parpadeo
                return True
        if es_panel(u.GetForegroundWindow()) and intento % 4 == 0:
            for soltar in (0, 2):  # Esc cierra el panel
                u.keybd_event(0x1B, 0, soltar, 0x05C7D1FE)
            time.sleep(0.15)
        if intento == 7:  # a la fuerza: al restaurarla, Windows la pone delante
            u.ShowWindow(h, 6)
            u.ShowWindow(h, 9)
        for soltar in (0, 2):  # una tecla que no existe: da derecho a cambiar de ventana y no hace nada mas
            u.keybd_event(0xE8, 0, soltar, 0x05C7D1FE)
        yo, otro = ctypes.windll.kernel32.GetCurrentThreadId(), u.GetWindowThreadProcessId(u.GetForegroundWindow(), None)
        u.AttachThreadInput(yo, otro, True)  # Windows solo deja cambiar de ventana a quien tiene el teclado
        u.BringWindowToTop(h)
        u.SetForegroundWindow(h)
        u.AttachThreadInput(yo, otro, False)
        time.sleep(0.1)
    return u.GetForegroundWindow() == h


def _esperar(cambio, limite_s: float = 8.0) -> bool:
    fin = time.monotonic() + limite_s
    while time.monotonic() < fin:
        if cambio():
            time.sleep(0.4)  # que termine de dibujarse
            return True
        time.sleep(0.1)
    return False


def _lanzar(*orden: str) -> None:
    subprocess.Popen(orden, creationflags=0x8, close_fds=True)  # DETACHED_PROCESS


def abrir(que: str) -> str:
    """Lo abre y espera a que este delante. "" si fue bien; si no, que paso (para el modelo)."""
    que = que.strip()
    antes = ventanas()
    if "://" in que or que.startswith("mailto:"):  # solo http, https y mailto llegan hasta aqui
        nav = next(((h, p) for h, p, _ in antes if p in WEB), None)
        if nav is None or que.startswith("mailto:"):
            os.startfile(que)
            return "" if _esperar(lambda: foco.programa_delante() in WEB or len(ventanas()) > len(antes)) else "the page may still be opening"
        _lanzar(foco.ruta_programa(foco._pid(nav[0])), que)  # pestaña nueva en el navegador que ya usas
        titulo = {h: t for h, _, t in antes}
        _esperar(lambda: any(p == nav[1] and titulo.get(h) != t for h, p, t in ventanas()), 5)
        h = next((h for h, p, _ in ventanas() if p == nav[1]), nav[0])
        return "" if _traer(h) else "the page is open but its window did not come to the front"
    ruta = Path(que).expanduser() if que.startswith("~") else Path.home() / CARPETAS.get(llano(que), "\0")
    with contextlib.suppress(OSError, ValueError):
        if ruta.is_dir():
            os.startfile(ruta)
            return "" if _esperar(lambda: foco.programa_delante() == "explorer.exe") else "the folder may still be opening"
    abiertas = {foco.nombre(p): h for h, p, _ in reversed(antes)}  # la de mas adelante gana
    if n := _elegir(que, abiertas):  # ya esta abierta: nunca se abre otra ventana igual
        return "" if _traer(abiertas[n]) else f"{n} is open but Windows did not let it come to the front. Click its window or its taskbar icon"
    _listas.wait(10)
    exacta = next((n for n in _apps if llano(n) == llano(que)), None)
    propia = Path(os.environ["SystemRoot"]) / DE_WINDOWS.get(llano(que).removesuffix(".exe"), "\0")
    n, vistas = exacta or que, {h for h, _, _ in antes}
    if exacta is None and "\0" not in str(propia) and propia.is_file():
        _lanzar(str(propia))
    elif n := exacta or _elegir(que, _apps):
        _lanzar("explorer.exe", f"shell:AppsFolder\\{_apps[n]}")
    else:
        return f'no app called "{que}" was found by name. {CAJON}'
    nueva = lambda: next((h for h, _, _ in ventanas() if h not in vistas), None)  # noqa: E731
    if not _esperar(lambda: nueva() or foco.nombre(foco.programa_delante()) == n):
        return f"{n} did not show a window yet. Look at the screen; if it is not there: {CAJON}"
    if (h := nueva()) and not _traer(h):
        return f"{n} is open but Windows did not let it come to the front. Click its window or its taskbar icon"
    return ""

"""Que campo tiene el foco en Windows (UI Automation, solo ctypes).

El cliente de terminal de Freefall no lo sabe en Windows y por eso pregunta en
cada Enter y en cada texto con espacios. Solo se lee el elemento activo: tipo,
nombre, identificador, si es de contraseña y cuantos caracteres hay seleccionados.
Nunca se guarda ni se envia su contenido.
"""

import contextlib
import ctypes
import os
import time
from ctypes import POINTER, byref, c_int, c_size_t, c_void_p, wintypes
from pathlib import PureWindowsPath

ole32 = ctypes.WinDLL("ole32")
oleaut32 = ctypes.WinDLL("oleaut32")
user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowRect.argtypes = [wintypes.HWND, POINTER(wintypes.RECT)]
user32.WindowFromPoint.argtypes, user32.WindowFromPoint.restype = [wintypes.POINT], wintypes.HWND
user32.GetAncestor.argtypes, user32.GetAncestor.restype = [wintypes.HWND, wintypes.UINT], wintypes.HWND
user32.GetDpiForWindow.argtypes = [wintypes.HWND]
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, c_int]
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, POINTER(wintypes.DWORD)]
oleaut32.SysFreeString.argtypes = [c_void_p]
oleaut32.SysStringLen.argtypes = [c_void_p]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, POINTER(wintypes.DWORD)]
user32.SendMessageTimeoutW.argtypes = [
    c_void_p, wintypes.UINT, c_size_t, ctypes.c_ssize_t, wintypes.UINT, wintypes.UINT, POINTER(c_size_t)]


class GUID(ctypes.Structure):
    _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]

    def __init__(self, texto):
        super().__init__()
        ole32.CLSIDFromString(ctypes.c_wchar_p(texto), byref(self))


CLSID_UIA = GUID("{E22AD333-B25F-460C-83D0-0581107395C9}")  # CUIAutomation8
IID_UIA = GUID("{34723AFF-0C9D-49D0-9896-7AB52DF8CD8A}")  # IUIAutomation2

# Los mismos nombres de tipo que usa el cliente de Windows del proyecto (clients/windows/src/uia.rs).
TIPOS = {50000: "button", 50031: "button", 50004: "field", 50030: "document", 50005: "link", 50019: "tab",
         50011: "menuitem", 50029: "cell", 50007: "row", 50024: "row", 50002: "checkbox", 50013: "radio",
         50003: "combobox", 50015: "slider", 50016: "slider", 50020: "text", 50006: "image", 50032: "window"}
PULSABLES = {"button", "link", "menuitem", "row"}
PULSABLES_ID = {k for k, v in TIPOS.items() if v in PULSABLES}
ZONA = 50026  # una zona de una web que responde al clic sin decir que es un boton
NAVEGADORES = {"msedge.exe", "chrome.exe", "brave.exe"}
BUSCADOR_WINDOWS = {"searchhost.exe", "startmenuexperiencehost.exe", "searchapp.exe"}
NOMBRES = {"notepad.exe": "Bloc de notas", "notepad++.exe": "Notepad++", "chrome.exe": "Chrome", "msedge.exe": "Edge",
           "explorer.exe": "Explorador de archivos", "searchhost.exe": "Inicio", "winword.exe": "Word", "excel.exe": "Excel",
           "powerpnt.exe": "PowerPoint", "whatsapp.exe": "WhatsApp", "windowsterminal.exe": "Terminal", "code.exe": "Visual Studio Code"}
EDITORES = {"notepad.exe", "notepad++.exe", "winword.exe"}


def _metodo(p, indice, *tipos):
    tabla = ctypes.cast(p, POINTER(POINTER(c_void_p))).contents
    return ctypes.WINFUNCTYPE(ctypes.HRESULT, c_void_p, *tipos)(tabla[indice])


def _soltar(p):
    if p:
        tabla = ctypes.cast(p, POINTER(POINTER(c_void_p))).contents
        ctypes.WINFUNCTYPE(wintypes.ULONG, c_void_p)(tabla[2])(p)


def _entero(el, indice) -> int:
    v = c_int()
    _metodo(el, indice, POINTER(c_int))(el, byref(v))
    return v.value


def _texto(el, indice) -> str:
    v = c_void_p()
    _metodo(el, indice, POINTER(c_void_p))(el, byref(v))
    if not v:
        return ""
    try:
        return ctypes.wstring_at(v)[:200]
    finally:
        oleaut32.SysFreeString(v)


def ruta_programa(pid: int) -> str:
    h = kernel32.OpenProcess(0x1000, False, pid)
    if not h:
        return ""
    try:
        ruta, n = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        return ruta.value if kernel32.QueryFullProcessImageNameW(h, 0, ruta, byref(n)) else ""
    finally:
        kernel32.CloseHandle(h)


def _programa(pid: int) -> str:
    return PureWindowsPath(ruta_programa(pid)).name.lower()


def nombre(programa: str) -> str:
    """Como lo llamas tu: "Bloc de notas" y no notepad.exe."""
    return NOMBRES.get(programa) or programa.removesuffix(".exe").capitalize() or "la pantalla"


def _arriba_del_todo(r: wintypes.RECT) -> bool:
    """En la franja de pestañas y direcciones: una pagina web no puede dibujar ahi."""
    v, h = wintypes.RECT(), user32.GetForegroundWindow()
    if not h or not user32.GetWindowRect(h, byref(v)):
        return False
    return 0 <= (r.top + r.bottom) / 2 - v.top <= 80 * (user32.GetDpiForWindow(h) or 96) / 96


def _clase(h) -> str:
    t = ctypes.create_unicode_buffer(64)
    user32.GetClassNameW(h, t, 64)
    return t.value


class Inestable(Exception):
    """La ventana activa estaba cambiando o no contesta: hay que volver a leer."""


def _pid(h) -> int:
    p = wintypes.DWORD()
    user32.GetWindowThreadProcessId(h, byref(p))
    return p.value


def _seleccion(el, clase: str) -> int | None:
    """Cuantos caracteres hay seleccionados (los que se borrarian al escribir);
    None si no se puede saber. Cuenta, no guarda el texto."""
    if clase == "Scintilla":
        h = c_void_p()
        _metodo(el, 36, POINTER(c_void_p))(el, byref(h))  # NativeWindowHandle
        extremos = []
        for mensaje in (2143, 2145):  # SCI_GETSELECTIONSTART, SCI_GETSELECTIONEND
            r = c_size_t()
            if not h or not user32.SendMessageTimeoutW(h, mensaje, 0, 0, 2, 500, byref(r)):
                return None
            extremos.append(r.value)
        return abs(extremos[1] - extremos[0])
    patron, lista, rango = c_void_p(), c_void_p(), c_void_p()
    try:
        _metodo(el, 16, c_int, POINTER(c_void_p))(el, 10014, byref(patron))  # TextPattern
        if not patron:
            return None
        _metodo(patron, 5, POINTER(c_void_p))(patron, byref(lista))  # GetSelection
        if not lista:
            return None
        total = 0
        for i in range(_entero(lista, 3)):
            rango = c_void_p()
            _metodo(lista, 4, c_int, POINTER(c_void_p))(lista, i, byref(rango))
            t = c_void_p()
            _metodo(rango, 12, c_int, POINTER(c_void_p))(rango, 100_000, byref(t))  # GetText
            if t:
                total += oleaut32.SysStringLen(t)
                oleaut32.SysFreeString(t)
            _soltar(rango)
        return total
    except OSError:
        return None
    finally:
        _soltar(lista)
        _soltar(patron)


@contextlib.contextmanager
def _uia():
    """UI Automation con esperas cortas (de fabrica, 2 y 20 s)."""
    iniciado = ole32.CoInitializeEx(None, 0) >= 0
    uia = c_void_p()
    try:
        if ole32.CoCreateInstance(byref(CLSID_UIA), None, 1, byref(IID_UIA), byref(uia)) < 0:
            raise OSError("UI Automation no disponible")
        for indice in (61, 63):  # ConnectionTimeout y TransactionTimeout
            _metodo(uia, indice, wintypes.DWORD)(uia, 800)
        yield uia
    finally:
        _soltar(uia)
        if iniciado:
            ole32.CoUninitialize()


def _del_punto(uia, x: float, y: float):
    """El elemento bajo el punto y sus tres contenedores mas cercanos (el texto de un
    boton suele ser un elemento aparte dentro de el). Solo de la ventana activa."""
    p = wintypes.POINT(int(x), int(y))
    raiz = user32.GetAncestor(user32.WindowFromPoint(p), 2)
    if not raiz or raiz != user32.GetForegroundWindow() or _pid(raiz) == os.getpid():
        return
    andador, el = c_void_p(), c_void_p()
    try:
        _metodo(uia, 7, wintypes.POINT, POINTER(c_void_p))(uia, p, byref(el))  # ElementFromPoint
        _metodo(uia, 14, POINTER(c_void_p))(uia, byref(andador))  # ControlViewWalker
        for _ in range(4):
            if not el:
                return
            r = wintypes.RECT()
            _metodo(el, 43, POINTER(wintypes.RECT))(el, byref(r))
            if (r.right - r.left) * (r.bottom - r.top) > 400_000:  # un panel entero, no un control
                return
            yield el
            padre = c_void_p()
            _metodo(andador, 3, c_void_p, POINTER(c_void_p))(andador, el, byref(padre))
            _soltar(el)
            el = padre
    finally:
        _soltar(el)
        _soltar(andador)


def en_punto(x: float, y: float) -> dict | None:
    """Que se pulsaria ahi: el control con nombre mas cercano. None si no se sabe."""
    for intento in range(2):
        el = _en_punto(x, y)
        if el is not None or intento:
            return el
        time.sleep(0.15)  # un navegador no describe su pagina hasta que se le pregunta una vez


def _en_punto(x: float, y: float) -> dict | None:
    try:
        with _uia() as uia, contextlib.closing(_del_punto(uia, x, y)) as elementos:
            for el in elementos:
                rol, nombre = TIPOS.get(_entero(el, 21), "group"), _texto(el, 23)
                if rol in PULSABLES | {"field", "combobox", "checkbox", "radio"} and nombre:
                    return {"role": "password" if _entero(el, 35) else rol, "title": nombre, "id": _texto(el, 29),
                            "programa": _programa(_entero(el, 20))}
    except OSError:
        pass
    return None


def enlace_cerca(x: float, y: float) -> tuple[float, float, dict] | None:
    """(x, y, enlace) del mas cercano a un punto donde no hay nada que pulsar: apunto unos pixeles fuera.
    Solo enlaces: equivocarse de boton puede hacer algo; de enlace, no."""
    for d in (12, 20, 28):
        for dx, dy in ((0, d), (0, -d), (d, 0), (-d, 0)):
            el = _en_punto(x + dx, y + dy)
            if el and el["role"] == "link":
                return x + dx, y + dy, el
    return None


def pulsar(x: float, y: float) -> bool:
    """Pulsa el boton o enlace de ese punto sin usar el raton. False: no se pulso nada."""
    patron = c_void_p()
    try:
        with _uia() as uia, contextlib.closing(_del_punto(uia, x, y)) as elementos:
            for el in elementos:
                tipo = _entero(el, 21)
                if not _entero(el, 28) or tipo not in PULSABLES_ID | {ZONA}:  # IsEnabled
                    continue
                if tipo == ZONA:  # se pulsa por su centro: solo si es pequeña, para acertar en lo mismo
                    r = wintypes.RECT()
                    _metodo(el, 43, POINTER(wintypes.RECT))(el, byref(r))
                    if (r.right - r.left) * (r.bottom - r.top) > 120_000:
                        return False
                _metodo(el, 16, c_int, POINTER(c_void_p))(el, 10000, byref(patron))  # InvokePattern
                if not patron:
                    continue
                try:
                    _metodo(patron, 3)(patron)
                except OSError:
                    pass  # ya se envio: un dialogo que se abre tarda en contestar. Repetirlo pulsaria dos veces
                finally:
                    _soltar(patron)
                return True
    except OSError:
        pass
    return False


TEXTO, ENLACE, IMAGEN = 50020, 50005, 50006


def textos(h, limite_ms: int = 4000) -> list[tuple[tuple[int, int, int, int], str]]:
    """((izquierda, arriba, derecha, abajo), texto) de cada trozo de texto de la ventana, en orden de lectura
    y entero: tambien lo que no cabe en pantalla o la pagina corta con «Leer más». [] si la app no lo dice."""
    raiz, todo, cache, lista, salen = c_void_p(), c_void_p(), c_void_p(), c_void_p(), []
    sueltos = []
    try:
        with _uia() as uia:
            try:
                for indice in (61, 63):
                    _metodo(uia, indice, wintypes.DWORD)(uia, limite_ms)
                _metodo(uia, 6, wintypes.HWND, POINTER(c_void_p))(uia, h, byref(raiz))  # ElementFromHandle
                _metodo(uia, 18, POINTER(c_void_p))(uia, byref(todo))  # ControlViewCondition
                _metodo(uia, 20, POINTER(c_void_p))(uia, byref(cache))  # CreateCacheRequest
                sueltos += [raiz, todo, cache]
                for propiedad in (30001, 30003, 30005):  # zona, tipo y nombre: vienen todos en una sola llamada
                    _metodo(cache, 3, c_int)(cache, propiedad)
                _metodo(raiz, 8, c_int, c_void_p, c_void_p, POINTER(c_void_p))(raiz, 4, todo, cache, byref(lista))
                sueltos.append(lista)
                for i in range(_entero(lista, 3) if lista else 0):
                    el, r, v = c_void_p(), wintypes.RECT(), c_void_p()
                    _metodo(lista, 4, c_int, POINTER(c_void_p))(lista, i, byref(el))
                    try:
                        tipo = _entero(el, 53)
                        if tipo not in (TEXTO, ENLACE, IMAGEN):
                            continue
                        _metodo(el, 75, POINTER(wintypes.RECT))(el, byref(r))
                        _metodo(el, 55, POINTER(c_void_p))(el, byref(v))
                        t = ctypes.wstring_at(v) if v else ""
                        oleaut32.SysFreeString(v)
                    finally:
                        _soltar(el)
                    if not t.strip() or r.right <= r.left or r.bottom <= r.top:
                        continue
                    if tipo == IMAGEN and any(c.isascii() and c.isalnum() for c in t):
                        continue  # la descripcion de una foto no es texto de la pagina; un emoji si
                    salen.append((tipo, (r.left, r.top, r.right, r.bottom), t))
            finally:
                for p in reversed(sueltos):
                    _soltar(p)
    except OSError:
        return []
    # un enlace y el texto que lleva dentro dicen lo mismo: queda el texto
    dichos = {t.strip() for tipo, _, t in salen if tipo == TEXTO}
    return [(z, t) for tipo, z, t in salen if tipo != ENLACE or t.strip() not in dichos]


def contenido(maximo: int = 4000) -> str | None:
    """Lo que pone en el documento con el foco, si es un editor de texto. None: no lo es o no lo dice."""
    if programa_delante() not in EDITORES:
        return None
    el, patron, rango, t = c_void_p(), c_void_p(), c_void_p(), c_void_p()
    try:
        with _uia() as uia:
            try:
                _metodo(uia, 8, POINTER(c_void_p))(uia, byref(el))  # GetFocusedElement
                _metodo(el, 16, c_int, POINTER(c_void_p))(el, 10014, byref(patron))  # TextPattern
                if not patron:
                    return None
                _metodo(patron, 7, POINTER(c_void_p))(patron, byref(rango))  # DocumentRange
                _metodo(rango, 12, c_int, POINTER(c_void_p))(rango, maximo, byref(t))  # GetText
                return ctypes.wstring_at(t).replace("\r\n", "\n").replace("\r", "\n") if t else ""
            finally:
                oleaut32.SysFreeString(t)
                for p in (rango, patron, el):
                    _soltar(p)
    except OSError:
        return None


def dentro_de(x: float, y: float):
    """La ventana de ese punto. None en su barra de titulo: pulsar ahi la trae delante,
    pero no dice que se quiera escribir en ella."""
    h = user32.GetAncestor(user32.WindowFromPoint(wintypes.POINT(int(x), int(y))), 2)
    r = wintypes.RECT()
    if not h or not user32.GetWindowRect(h, byref(r)):
        return None
    return h if y - r.top > 44 * (user32.GetDpiForWindow(h) or 96) / 96 else None


def es_nuestro() -> bool:
    """El raton esta sobre una ventana de Hexfall."""
    p = wintypes.POINT()
    user32.GetCursorPos(byref(p))
    h = user32.WindowFromPoint(p)
    return bool(h) and _pid(h) == os.getpid()


def programa_delante() -> str:
    return _programa(_pid(user32.GetForegroundWindow()))


def leer() -> dict | None:
    """El elemento activo, como los que entiende la puerta de seguridad. None: no
    dice que es. Inestable: aun no hay respuesta fiable (una app arrancando)."""
    el = c_void_p()
    try:
        with _uia() as uia:
            try:
                ventana = user32.GetForegroundWindow()
                _metodo(uia, 8, POINTER(c_void_p))(uia, byref(el))  # GetFocusedElement
                if not el or not ventana:
                    raise Inestable
                rol = TIPOS.get(_entero(el, 21), "group")
                nombre, ident, clase = _texto(el, 23), _texto(el, 29), _texto(el, 30)
                pid = _entero(el, 20)
                programa, delante = _programa(pid), _pid(ventana)
                if pid != delante and _programa(delante) != "applicationframehost.exe":
                    raise Inestable  # el foco es de otra ventana que la que esta delante
                datos = {"title": nombre, "id": ident, "programa": programa, "clase": clase}
                if _entero(el, 35):
                    return {"role": "password", **datos}
                editor = programa in EDITORES and (rol in ("document", "field") or clase == "Scintilla")
                seleccion = _seleccion(el, clase) if editor or rol in ("document", "field") else 0
                r = wintypes.RECT()
                _metodo(el, 43, POINTER(wintypes.RECT))(el, byref(r))
                direcciones = programa in NAVEGADORES and clase == "OmniboxViewViews" and _arriba_del_todo(r)
                if user32.GetForegroundWindow() != ventana:
                    raise Inestable
                if editor:
                    rol = "group"  # Enter aqui es una linea nueva
                elif rol in ("group", "window", "image"):
                    return None  # no dice que es: mejor no saberlo y preguntar
                elif rol in ("field", "combobox") and (direcciones or programa in BUSCADOR_WINDOWS):
                    rol = "AXSearchField"  # Enter aqui busca o abre: no envia nada
                if editor and _clase(ventana) == "#32770":
                    editor = False  # el nombre del archivo en «Guardar como»: no es tu documento
                return {"role": rol, **datos, "editor": editor, "seleccion": seleccion}
            finally:
                _soltar(el)
    except OSError as exc:
        raise Inestable from exc

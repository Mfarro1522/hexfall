"""Las ventanas de Hexfall: el flotante (que tambien es el icono de la barra), su puntero y el
campo para escribir. Solo el campo toma el foco, cuando lo pulsas, y lo devuelve al acabar.
Ninguna sale en las capturas que ve el modelo."""

import contextlib
import ctypes
import json
import os
import threading
import time
from ctypes import POINTER, byref, c_int, c_size_t, c_ssize_t, c_void_p, wintypes
from pathlib import Path

import abrir
import dibujo

AQUI = Path(__file__).resolve().parent
POSICION = AQUI / "registros" / "posicion.json"
MARCA_AGENTE = 0x05C7D1FE  # _win32.OUR_TAG: los clics del agente llevan esta marca
AVISO, INVOCAR = 0x8001, 0x8002
MAXIMO = 4000  # letras que caben en una orden escrita
CLASE = os.environ.get("HEXFALL_NOMBRE", "Hexfall")  # otro nombre: una copia de pruebas que no se cruza con la tuya
ESCRIBIBLE = ("escucha", "reposo", "listo", "error")  # en los demas esta ocupado: tus teclas serian del agente
TOPMOST, CAPAS, NO_ACTIVA, EN_BARRA, HERRAMIENTA, TRASPASA = 0x8, 0x80000, 0x08000000, 0x40000, 0x80, 0x20

u = ctypes.WinDLL("user32", use_last_error=True)
g = ctypes.WinDLL("gdi32", use_last_error=True)
PROC = ctypes.WINFUNCTYPE(c_ssize_t, wintypes.HWND, wintypes.UINT, c_size_t, c_ssize_t)


class WNDCLASS(ctypes.Structure):
    _fields_ = [("style", wintypes.UINT), ("proc", PROC), ("a", c_int), ("b", c_int), ("inst", wintypes.HINSTANCE),
                ("icon", wintypes.HANDLE), ("cursor", wintypes.HANDLE), ("fondo", wintypes.HANDLE),
                ("menu", wintypes.LPCWSTR), ("nombre", wintypes.LPCWSTR)]


class BLEND(ctypes.Structure):
    _fields_ = [("op", ctypes.c_ubyte), ("flags", ctypes.c_ubyte), ("alfa", ctypes.c_ubyte), ("fmt", ctypes.c_ubyte)]


class BMIH(ctypes.Structure):
    _fields_ = [("n", wintypes.DWORD), ("w", wintypes.LONG), ("h", wintypes.LONG), ("planos", wintypes.WORD),
                ("bits", wintypes.WORD), ("comp", wintypes.DWORD), ("tam", wintypes.DWORD), ("x", wintypes.LONG),
                ("y", wintypes.LONG), ("c1", wintypes.DWORD), ("c2", wintypes.DWORD)]


def _firma(f, res, *args):
    f.restype, f.argtypes = res, args


H = wintypes.HWND
_firma(u.CreateWindowExW, H, wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, c_int, c_int, c_int, c_int, H,
       wintypes.HMENU, wintypes.HINSTANCE, c_void_p)
_firma(u.DefWindowProcW, c_ssize_t, H, wintypes.UINT, c_size_t, c_ssize_t)
_firma(u.SendMessageW, c_ssize_t, H, wintypes.UINT, c_size_t, c_ssize_t)
_firma(u.PostMessageW, wintypes.BOOL, H, wintypes.UINT, c_size_t, c_ssize_t)
_firma(u.UpdateLayeredWindow, wintypes.BOOL, H, wintypes.HDC, POINTER(wintypes.POINT), POINTER(wintypes.SIZE), wintypes.HDC,
       POINTER(wintypes.POINT), wintypes.DWORD, POINTER(BLEND), wintypes.DWORD)
_firma(u.SetWindowPos, wintypes.BOOL, H, H, c_int, c_int, c_int, c_int, wintypes.UINT)
_firma(u.GetWindowLongPtrW, c_ssize_t, H, c_int)
_firma(u.SetWindowLongPtrW, c_ssize_t, H, c_int, c_ssize_t)
_firma(u.LoadImageW, wintypes.HANDLE, wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, c_int, c_int, wintypes.UINT)
_firma(u.LoadCursorW, wintypes.HANDLE, wintypes.HINSTANCE, c_void_p)
_firma(u.SetWindowDisplayAffinity, wintypes.BOOL, H, wintypes.DWORD)
_firma(u.SetTimer, c_size_t, H, c_size_t, wintypes.UINT, c_void_p)
_firma(u.GetMessageExtraInfo, c_ssize_t)
_firma(u.GetForegroundWindow, H)
_firma(u.SetForegroundWindow, wintypes.BOOL, H)
_firma(u.FindWindowW, H, wintypes.LPCWSTR, wintypes.LPCWSTR)
_firma(u.CreatePopupMenu, wintypes.HMENU)
_firma(u.AppendMenuW, wintypes.BOOL, wintypes.HMENU, wintypes.UINT, c_size_t, wintypes.LPCWSTR)
_firma(u.TrackPopupMenu, c_int, wintypes.HMENU, wintypes.UINT, c_int, c_int, c_int, H, c_void_p)
_firma(u.DestroyMenu, wintypes.BOOL, wintypes.HMENU)
_firma(u.GetWindowRect, wintypes.BOOL, H, POINTER(wintypes.RECT))
_firma(u.ShowWindow, wintypes.BOOL, H, c_int)
_firma(u.SetCapture, H, H)
_firma(u.GetDC, wintypes.HDC, H)
_firma(u.ReleaseDC, c_int, H, wintypes.HDC)
_firma(u.DestroyWindow, wintypes.BOOL, H)
_firma(u.SetFocus, H, H)
_firma(u.GetWindowTextW, c_int, H, wintypes.LPWSTR, c_int)
_firma(u.SetCursor, wintypes.HANDLE, wintypes.HANDLE)
_firma(u.ScreenToClient, wintypes.BOOL, H, POINTER(wintypes.POINT))
_firma(g.CreateSolidBrush, wintypes.HANDLE, wintypes.DWORD)
_firma(g.SetTextColor, wintypes.DWORD, wintypes.HDC, wintypes.DWORD)
_firma(g.SetBkColor, wintypes.DWORD, wintypes.HDC, wintypes.DWORD)
_firma(g.CreateFontW, c_size_t, *[c_int] * 5, *[wintypes.DWORD] * 8, wintypes.LPCWSTR)
_firma(g.CreateCompatibleDC, wintypes.HDC, wintypes.HDC)
_firma(g.CreateDIBSection, wintypes.HBITMAP, wintypes.HDC, POINTER(BMIH), wintypes.UINT, POINTER(c_void_p), wintypes.HANDLE, wintypes.DWORD)
_firma(g.SelectObject, wintypes.HGDIOBJ, wintypes.HDC, wintypes.HGDIOBJ)
_firma(g.DeleteObject, wintypes.BOOL, wintypes.HGDIOBJ)
_firma(g.DeleteDC, wintypes.BOOL, wintypes.HDC)


def pintar(h, im, x: int, y: int) -> None:
    """Pone la imagen, con sus transparencias, como contenido de la ventana."""
    datos = dibujo.bgra(im)
    pantalla = u.GetDC(None)
    dc = g.CreateCompatibleDC(pantalla)
    bits = c_void_p()
    cab = BMIH(ctypes.sizeof(BMIH), im.width, -im.height, 1, 32)
    bmp = g.CreateDIBSection(dc, byref(cab), 0, byref(bits), None, 0)
    viejo = g.SelectObject(dc, bmp)
    try:
        ctypes.memmove(bits, datos, len(datos))
        u.UpdateLayeredWindow(h, pantalla, byref(wintypes.POINT(x, y)), byref(wintypes.SIZE(im.width, im.height)), dc,
                              byref(wintypes.POINT(0, 0)), 0, byref(BLEND(0, 0, 255, 1)), 2)
    finally:
        g.SelectObject(dc, viejo)
        g.DeleteObject(bmp)
        g.DeleteDC(dc)
        u.ReleaseDC(None, pantalla)


def _bgr(color: str) -> int:
    return int(color[5:7] + color[3:5] + color[1:3], 16)


def _oscuro() -> bool:
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except OSError:
        return False


class Interfaz:
    """`al_tocar(accion)`: "hex", "barra", "salir", "registros", el texto de un boton o, al escribir,
    "escribiendo" y despues "orden:..." o "sin orden"."""

    def __init__(self, al_tocar):
        self.al_tocar = al_tocar
        self.estado, self.texto, self.botones = "reposo", "", ()
        self.h = self.hp = self._letra = None
        self.hc = self.he = None  # el campo para escribir: su ventana y, dentro, la linea de texto
        self.cuota: tuple[int, str] | None = None  # lo que da cuota.resumen
        self.duda: str | None = None  # lo que te ha preguntado y vas a contestar
        self.lista = threading.Event()
        self._proc = PROC(self._mensaje)
        self._zonas, self._zona_hex, self._zona_texto = (), (0, 0, 0, 0), (0, 0, 0, 0)
        self._cuadro = self._tic = 0
        self._nivel = self._pulso = 0.0
        self._sucio, self._pintado = True, None
        self._nombres = ()  # los botones que hay pintados
        self._agarre = None  # arrastre: (raton, ventana, movido)
        self._visto = None
        self._antes = None  # la ventana que usabas antes de tocar la barra
        self._menu = False
        self._p = None  # puntero: (x0, y0, x1, y1, t0)
        self._p_en = None
        self._p_visible = False
        self._respuesta: threading.Event | None = None
        self._si = False
        self._traspasos = 0

    # ---------------------------------------------- desde cualquier hilo
    def poner(self, estado: str, texto: str = "", *botones: str) -> None:
        self.estado, self.texto, self.botones = estado, texto, botones
        self._sucio = True
        self.repintar()

    def repintar(self) -> None:
        if self.h:
            u.PostMessageW(self.h, AVISO, 0, 0)

    @property
    def escribiendo(self) -> bool:
        return self.hc is not None

    def quitar_campo(self) -> None:
        """Quita el campo sin dar la orden. Vuelve cuando ya no esta y tu app tiene otra vez el foco."""
        if self.hc:
            u.SendMessageW(self.h, 0x8004, 0, 0)

    def nivel(self, v: float) -> None:
        self._nivel = v

    def puntero_a(self, x: float, y: float) -> float:
        """Lleva el puntero de Hexfall a ese punto. Devuelve lo que tarda."""
        ini = self._p_en or (x + 120, y + 80)
        dist = ((ini[0] - x) ** 2 + (ini[1] - y) ** 2) ** 0.5
        dura = min(0.45, 0.12 + dist / 3500)
        self._p = (*ini, x, y, time.monotonic(), dura)
        self._p_visible = True
        return dura

    def puntero_fuera(self) -> None:
        self._p_visible, self._p, self._p_en = False, None, None

    def preguntar(self, texto: str, espera_s: float = 60) -> bool:
        """Si o No en el flotante. Sin respuesta es No."""
        antes = self.estado, self.texto, *self.botones
        self._si, self._respuesta = False, threading.Event()
        self.poner("pregunta", texto, "Sí", "No")
        try:
            return self._respuesta.wait(espera_s) and self._si
        finally:
            self._respuesta = None
            self.poner(*antes)

    @contextlib.contextmanager
    def apartada(self):
        """Mientras el agente usa el raton, los clics atraviesan el flotante: el modelo
        no lo ve en sus capturas y podria querer pulsar algo que queda debajo."""
        self._traspaso(1)
        try:
            yield
        finally:
            self._traspaso(-1)

    def _traspaso(self, n: int) -> None:
        self._traspasos += n
        if self.h:
            ex = u.GetWindowLongPtrW(self.h, -20)
            u.SetWindowLongPtrW(self.h, -20, ex | TRASPASA if self._traspasos else ex & ~TRASPASA)

    def cerrar(self) -> None:
        if self.h:
            u.PostMessageW(self.h, 0x8003, 0, 0)

    # -------------------------------------------------- hilo de ventanas
    def bucle(self) -> None:
        u.SetProcessDpiAwarenessContext(c_void_p(-4))
        ctypes.WinDLL("shell32").SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p("Hexfall.App"))
        wc = WNDCLASS(proc=self._proc, cursor=u.LoadCursorW(None, 32512), nombre=CLASE)
        u.RegisterClassW(byref(wc))
        wc.nombre = CLASE + "Puntero"  # con otro nombre: quien busque a Hexfall encuentra el flotante
        u.RegisterClassW(byref(wc))
        self.oscuro = _oscuro()
        papel, tinta, *_ = dibujo.colores(self.oscuro)
        self._papel, self._tinta, self._brocha = _bgr(papel), _bgr(tinta), g.CreateSolidBrush(_bgr(papel))
        wc.nombre, wc.fondo = CLASE + "Campo", self._brocha
        u.RegisterClassW(byref(wc))
        self.iconos = {e: [u.LoadImageW(None, str(AQUI / "iconos" / f"{e}.ico"), 1, t, t, 0x10) for t in (16, 32)]
                       for e in dibujo.ESTADOS}
        self.h = u.CreateWindowExW(TOPMOST | CAPAS | NO_ACTIVA | EN_BARRA, CLASE, "Hexfall", 0x80000000, 0, 0, 10, 10, None, None, None, None)
        self.hp = u.CreateWindowExW(TOPMOST | CAPAS | NO_ACTIVA | HERRAMIENTA | TRASPASA, CLASE + "Puntero", "", 0x80000000, 0, 0, 10, 10, None, None, None, None)
        if not os.environ.get("HEXFALL_VISIBLE"):
            for h in (self.h, self.hp):
                u.SetWindowDisplayAffinity(h, 0x11)  # WDA_EXCLUDEFROMCAPTURE
        self._colocar()
        self._repintar()
        u.ShowWindow(self.h, 4)
        u.SetTimer(self.h, 1, 15, None)
        self.lista.set()
        m = wintypes.MSG()
        while u.GetMessageW(byref(m), None, 0, 0) > 0:
            if m.message == 0x100 and self.he and m.hWnd == self.he and self._tecla_escribir(m.wParam):
                continue
            u.TranslateMessage(byref(m))
            u.DispatchMessageW(byref(m))

    def _colocar(self) -> None:
        self.esc = max(1.0, u.GetDpiForSystem() / 96)
        zona = wintypes.RECT()
        u.SystemParametersInfoW(0x30, 0, byref(zona), 0)  # sin la barra de tareas
        w, h = round(dibujo.ANCHO * self.esc), round(dibujo.ALTO * self.esc)
        self.x, self.y = (zona.left + zona.right - w) // 2, zona.top + round(10 * self.esc)
        with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
            p = json.loads(POSICION.read_text(encoding="utf-8"))
            self.x = min(max(int(p["x"]), zona.left - w // 3), zona.right - 2 * w // 3)
            self.y = min(max(int(p["y"]), zona.top), zona.bottom - h // 2)

    def _repintar(self) -> None:
        campo = self.hc is not None
        botones = ("Enviar", "×") if campo else self.botones
        # Debajo, lo que te pregunto mientras le contestas; si no, la cuota. Trabajando, nada que distraiga.
        debajo = (self.duda, None) if campo and self.duda else self.cuota and self.cuota[::-1]
        if self.estado not in ESCRIBIBLE:
            debajo = None
        clave = (self.estado, self.texto, botones, self._cuadro, round(self._pulso), self.x, self.y, campo, debajo)
        if clave == self._pintado:
            return
        nuevo_estado = self._pintado is None or self._pintado[0] != self.estado
        self._pintado = clave
        im, self._zona_hex, self._zonas, self._zona_texto = dibujo.flotante(
            self.estado, self.texto, botones, self.esc, self.oscuro, self._cuadro, round(self._pulso), campo, debajo)
        self._nombres = botones
        pintar(self.h, im, self.x, self.y)
        if campo:
            self._colocar_campo()
        if nuevo_estado:
            chico, grande = self.iconos[self.estado]
            u.SendMessageW(self.h, 0x80, 0, chico or 0)
            u.SendMessageW(self.h, 0x80, 1, grande or 0)
            u.SetWindowTextW(self.h, f"Hexfall · {dibujo.ESTADOS[self.estado][2]}")
            for h in (self.h, self.hp, self.hc):
                if h:
                    u.SetWindowPos(h, H(-1), 0, 0, 0, 0, 0x13)

    def _tictac(self) -> None:
        self._tic += 1
        frente = u.GetForegroundWindow()
        if frente != self._visto:
            self._visto = frente
            if frente not in (self.h, self.hp, self.hc) and not abrir.es_panel(frente):
                self._antes = frente  # solo apps: volver a la barra o a un panel dejaria las teclas en el aire
        if self._tic % 3 == 0:
            self._pulso += (self._nivel * 10 - self._pulso) * 0.45 if self.estado == "escucha" else -self._pulso
            if self.estado in ("piensa", "trabaja") and self._tic % 6 == 0:
                self._cuadro = (self._cuadro + 1) % dibujo.CUADROS
            self._repintar()
        self._mover_puntero()

    def _mover_puntero(self) -> None:
        if not self._p_visible:
            if u.IsWindowVisible(self.hp):
                u.ShowWindow(self.hp, 0)
            return
        if (p := self._p) is None:
            return
        x0, y0, x1, y1, t0, dura = p
        t = min(1.0, (time.monotonic() - t0) / dura)
        s = 1 - (1 - t) ** 3
        self._p_en = (x0 + (x1 - x0) * s, y0 + (y1 - y0) * s)
        pintar(self.hp, dibujo.puntero("trabaja", self.esc), round(self._p_en[0]), round(self._p_en[1]))
        if not u.IsWindowVisible(self.hp):
            u.ShowWindow(self.hp, 4)
        if t >= 1 and self._p is p:
            self._p = None

    def _donde(self, x: int, y: int) -> str | None:
        for (a, b, c, d), nombre in (*zip(self._zonas, self._nombres), (self._zona_hex, "hex"), (self._zona_texto, "campo")):
            if a <= x < c and b <= y < d:
                return nombre if nombre != "campo" or self.estado in ESCRIBIBLE else None
        return None

    def _accion(self, que: str) -> None:
        if self._respuesta is not None and que in ("Sí", "No"):
            self._si = que == "Sí"
            self._respuesta.set()
        elif que == "campo":
            self._escribir()
        elif self.hc and que in ("Enviar", "×"):
            self._acabar_de_escribir(que == "Enviar")
        else:
            self.al_tocar(que)

    def _abrir_menu(self) -> None:
        m = u.CreatePopupMenu()
        for i, t in ((1, "Escuchar"), (4, "Escribir una orden…"), (2, "Ver registros"), (0, None), (3, "Salir de Hexfall")):
            gris = i == 4 and self.estado not in ESCRIBIBLE
            u.AppendMenuW(m, (1 if gris else 0) if t else 0x800, i, t)
        p = wintypes.POINT()
        u.GetCursorPos(byref(p))
        antes, self._menu = self._antes, True
        try:
            u.SetForegroundWindow(self.h)
            r = u.TrackPopupMenu(m, 0x100, p.x, p.y, 0, self.h, None)
        finally:
            self._menu = False
            u.DestroyMenu(m)
            if antes and r != 4:
                u.SetForegroundWindow(antes)
        if r == 4:
            self._escribir()
        elif r:
            self.al_tocar({1: "hex", 2: "registros", 3: "salir"}[r])

    def _escribir(self) -> None:
        """El texto de la pastilla pasa a ser un campo. Enter o Enviar da la orden; Esc o × lo quita."""
        if self.hc:
            u.SetForegroundWindow(self.hc)
            return
        if self.estado not in ESCRIBIBLE:
            return
        self.hc = u.CreateWindowExW(TOPMOST | HERRAMIENTA, CLASE + "Campo", "", 0x80000000, 0, 0, 10, 10, None, None, None, None)
        if not os.environ.get("HEXFALL_VISIBLE"):
            u.SetWindowDisplayAffinity(self.hc, 0x11)
        self.he = u.CreateWindowExW(0, "EDIT", "", 0x50000080, 0, 0, 10, 10, self.hc, None, None, None)
        self._letra = self._letra or g.CreateFontW(-round(13 * self.esc), 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 5, 0, "Segoe UI")
        u.SendMessageW(self.he, 0x30, self._letra, 1)
        u.SendMessageW(self.he, 0xC5, MAXIMO, 0)
        guia = ctypes.create_unicode_buffer("Escribe tu respuesta…" if self.duda else "Escribe tu orden…")
        u.SendMessageW(self.he, 0x1501, 1, ctypes.addressof(guia))
        self._repintar()
        u.ShowWindow(self.hc, 5)
        u.SetForegroundWindow(self.hc)
        u.SetFocus(self.he)
        self.al_tocar("escribiendo")

    def _colocar_campo(self) -> None:
        a, b, c, d = self._zona_texto
        alto = round(20 * self.esc)
        u.SetWindowPos(self.hc, None, self.x + a, self.y + (b + d - alto) // 2, c - a, alto, 0x14)
        u.SetWindowPos(self.he, None, 0, 0, c - a, alto, 0x14)

    def _tecla_escribir(self, vk: int) -> bool:
        if vk not in (0x0D, 0x1B):
            return False
        self._acabar_de_escribir(vk == 0x0D)
        return True

    def _acabar_de_escribir(self, enviar: bool, avisar: bool = True) -> None:
        if not self.hc:
            return
        t = ctypes.create_unicode_buffer(MAXIMO + 1)
        u.GetWindowTextW(self.he, t, MAXIMO + 1)
        texto, era_suyo = t.value.strip(), u.GetForegroundWindow() == self.hc
        if enviar and not texto:
            u.SetForegroundWindow(self.hc)  # nada que enviar todavia
            return
        if era_suyo and self._antes:  # antes de quitarla: si no, Windows elige a quien da el foco
            u.SetForegroundWindow(self._antes)
        h, self.hc, self.he = self.hc, None, None
        u.DestroyWindow(h)
        self._repintar()
        if avisar:
            self.al_tocar("orden:" + texto if enviar else "sin orden")

    def _mensaje(self, h, msg, w, l):
        try:
            r = self._atender(h, msg, w, l)
        except Exception:
            import traceback

            traceback.print_exc()
            r = None
        return u.DefWindowProcW(h, msg, w, l) if r is None else r

    def _atender(self, h, msg, w, l):
        if self.hc and h == self.hc:
            if msg == 0x133:  # WM_CTLCOLOREDIT: del color de la pastilla
                g.SetTextColor(w, self._tinta)
                g.SetBkColor(w, self._papel)
                return self._brocha
            if msg == 0x7:
                u.SetFocus(self.he)
                return 0
            if msg == 0x10:
                self._acabar_de_escribir(False)
                return 0
            return None
        if h != self.h or self.h is None:
            return 3 if msg == 0x21 else None
        if msg == 0x113:
            self._tictac()
        elif msg == AVISO:
            self._repintar()
        elif msg == 0x20 and l & 0xFFFF == 1:  # WM_SETCURSOR: sobre el texto, el cursor de escribir
            p = wintypes.POINT()
            u.GetCursorPos(byref(p))
            u.ScreenToClient(self.h, byref(p))
            if self._donde(p.x, p.y) != "campo":
                return None
            u.SetCursor(u.LoadCursorW(None, 32513))
            return 1
        elif msg == 0x21:  # WM_MOUSEACTIVATE: que un clic aqui no quite el foco a tu app
            return 3
        elif msg in (0x201, 0x204) and u.GetMessageExtraInfo() & 0xFFFFFFFF == MARCA_AGENTE:
            return 0  # el agente no puede tocar sus propios botones (ni decirse que Si)
        elif msg == 0x201:
            p = wintypes.POINT()
            u.GetCursorPos(byref(p))
            self._agarre = [(p.x, p.y), (self.x, self.y), False]
            u.SetCapture(self.h)
        elif msg == 0x200 and self._agarre:
            p = wintypes.POINT()
            u.GetCursorPos(byref(p))
            (mx, my), (vx, vy), movido = self._agarre
            if movido or abs(p.x - mx) + abs(p.y - my) > 6:
                self._agarre[2] = True
                self.x, self.y = vx + p.x - mx, vy + p.y - my
                self._repintar()
        elif msg == 0x202 and self._agarre:
            movido, self._agarre = self._agarre[2], None
            u.ReleaseCapture()
            if movido:
                POSICION.parent.mkdir(exist_ok=True)
                POSICION.write_text(json.dumps({"x": self.x, "y": self.y}), encoding="utf-8")
            elif que := self._donde(ctypes.c_short(l & 0xFFFF).value, ctypes.c_short(l >> 16 & 0xFFFF).value):
                self._accion(que)
        elif msg == 0x205:
            self._abrir_menu()
        elif msg == 0x6 and w & 0xFFFF and not self._menu:  # activada: has pulsado su icono en la barra
            if self.hc:
                u.SetForegroundWindow(self.hc)
                return 0
            if self._antes:
                u.SetForegroundWindow(self._antes)
            self.al_tocar("barra")
        elif msg == INVOCAR:
            self._escribir() if self.hc else self.al_tocar("barra")
        elif msg == 0x10:
            self.al_tocar("salir")
            return 0
        elif msg == 0x8004:
            self._acabar_de_escribir(False, avisar=False)
        elif msg == 0x8003:
            u.DestroyWindow(self.hp)
            u.DestroyWindow(self.h)
        elif msg == 0x2:
            u.PostQuitMessage(0)
        elif msg in (0x7E, 0x2E0):  # cambio de pantalla o de escala
            self._colocar()
            self._pintado = self._letra = None
            self._repintar()
        else:
            return None
        return 0

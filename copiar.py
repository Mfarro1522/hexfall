"""Copiar texto exacto y saber que hay en el portapapeles.

Seleccionar arrastrando depende de la punteria y corta lo que la pagina esconde tras «Leer más». Aqui el texto
de una zona se le pide a Windows (foco.textos). Y si un Ctrl+C no copio nada, se nota: antes se pegaba lo viejo.
"""

import ctypes
import time
from ctypes import byref, c_size_t, c_void_p, wintypes

import foco

u, k = foco.user32, foco.kernel32
u.OpenClipboard.argtypes = [wintypes.HWND]
u.GetClipboardData.argtypes, u.GetClipboardData.restype = [wintypes.UINT], wintypes.HANDLE
u.SetClipboardData.argtypes, u.SetClipboardData.restype = [wintypes.UINT, wintypes.HANDLE], wintypes.HANDLE
k.GlobalAlloc.argtypes, k.GlobalAlloc.restype = [wintypes.UINT, c_size_t], wintypes.HANDLE
k.GlobalLock.argtypes, k.GlobalLock.restype = [wintypes.HANDLE], c_void_p
k.GlobalUnlock.argtypes = [wintypes.HANDLE]
k.GlobalFree.argtypes = [wintypes.HANDLE]
TEXTO = 13  # CF_UNICODETEXT


def _con_portapapeles(hacer):
    """Otra app puede tenerlo cogido un instante."""
    for _ in range(20):
        if u.OpenClipboard(None):
            try:
                return hacer()
            finally:
                u.CloseClipboard()
        time.sleep(0.03)
    raise OSError("el portapapeles está ocupado")


def numero() -> int:
    """Sube cada vez que alguien copia algo."""
    return u.GetClipboardSequenceNumber()


def leer() -> str:
    """El texto que hay copiado, o ""."""
    def hacer():
        h = u.GetClipboardData(TEXTO)
        p = k.GlobalLock(h) if h else None
        try:
            return ctypes.wstring_at(p).replace("\r\n", "\n") if p else ""
        finally:
            if p:
                k.GlobalUnlock(h)

    return _con_portapapeles(hacer)


def poner(texto: str) -> None:
    datos = ctypes.create_unicode_buffer(texto.replace("\r\n", "\n").replace("\n", "\r\n"))

    def hacer():
        u.EmptyClipboard()
        h = k.GlobalAlloc(0x2, ctypes.sizeof(datos))  # GMEM_MOVEABLE: al ponerlo pasa a ser de Windows
        ctypes.memmove(k.GlobalLock(h), datos, ctypes.sizeof(datos))
        k.GlobalUnlock(h)
        if not u.SetClipboardData(TEXTO, h):
            k.GlobalFree(h)
            raise OSError("Windows no aceptó el texto")

    _con_portapapeles(hacer)


def _dentro(z, caja) -> float:
    """Que parte de z cae en la caja, de 0 a 1."""
    ancho = min(z[2], caja[2]) - max(z[0], caja[0])
    alto = min(z[3], caja[3]) - max(z[1], caja[1])
    area = (z[2] - z[0]) * (z[3] - z[1])
    return ancho * alto / area if ancho > 0 and alto > 0 and area > 0 else 0.0


def unir(trozos) -> str:
    """Los seguidos en la misma linea van juntos; lo demas, en su linea."""
    texto, antes = "", None
    for z, t in trozos:
        if antes is not None:
            juntos = texto[-1:].isalnum() and t[:1].isalnum()  # «@autor» y «hace 2 años» se tocan
            if z[1] >= antes[3] - 3 or z[3] <= antes[1] + 3:
                texto = texto.rstrip("\n") + "\n"
            elif (juntos or z[0] - antes[2] > 2) and not texto[-1:].isspace() and not t[:1].isspace():
                texto += " "
        texto += t
        antes = z
    return texto.strip()


def de_zona(h, caja) -> tuple[str, str, list]:
    """(el texto de la ventana h que se ve dentro de la caja x1, y1, x2, y2 de la pantalla, con cada trozo entero;
    lo que va justo antes en la pagina, aunque ya no se vea: ahi se nota si de verdad es el primero;
    los trozos, cada uno con su sitio)."""
    r = wintypes.RECT()
    if not u.GetWindowRect(h, byref(r)):
        return "", "", []
    ventana, elegidos, contiene = (r.left, r.top, r.right, r.bottom), [], []
    trozos = foco.textos(h)
    for z, t in trozos:
        vista = tuple(f(a, b) for f, a, b in zip((max, max, min, min), z, ventana))
        if vista[2] <= vista[0] or vista[3] <= vista[1]:
            continue
        if _dentro(vista, caja) >= 0.5:
            elegidos.append((z, t))
        elif _dentro(caja, vista) >= 0.7:  # la caja cayo dentro de un parrafo mas grande: ese parrafo
            contiene.append((z, t))
    elegidos = elegidos or contiene[-1:]
    if not elegidos:
        return "", "", []
    i = trozos.index(elegidos[0])
    return unir(elegidos), " | ".join(t.strip()[:80] for _, t in trozos[max(0, i - 16):i]), elegidos

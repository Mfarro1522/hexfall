"""Que programas estan sonando ahora mismo. Sin esto el modelo no sabe si un video esta en
marcha y le da al play y a la pausa una y otra vez. Solo mira el volumen: no graba nada."""

import ctypes
import time
from ctypes import POINTER, byref, c_float, c_int, c_void_p, wintypes

import foco

_ENUMERADOR = foco.GUID("{BCDE0395-E52F-467C-8E3D-C4579291692E}")
_IID_ENUMERADOR = foco.GUID("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
_IID_SESIONES = foco.GUID("{77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F}")
_IID_CONTROL = foco.GUID("{BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D}")
_IID_MEDIDOR = foco.GUID("{C02216F6-8C67-4B5B-9D00-D008E73E0064}")


def _pedir(p, iid):
    """QueryInterface."""
    q = c_void_p()
    foco._metodo(p, 0, POINTER(foco.GUID), POINTER(c_void_p))(p, byref(iid), byref(q))
    return q


def sonando(durante_s: float = 0.25) -> list[str]:
    """Nombres de las apps que suenan. Mira varias veces: la musica tiene silencios."""
    m, vivos, sueltos = foco._metodo, [], []
    iniciado = foco.ole32.CoInitializeEx(None, 0) >= 0
    try:
        enu, disp, ges, lista, n = c_void_p(), c_void_p(), c_void_p(), c_void_p(), c_int()
        if foco.ole32.CoCreateInstance(byref(_ENUMERADOR), None, 23, byref(_IID_ENUMERADOR), byref(enu)) < 0:
            return []
        sueltos.append(enu)
        m(enu, 4, c_int, c_int, POINTER(c_void_p))(enu, 0, 1, byref(disp))  # salida de sonido por defecto
        sueltos.append(disp)
        m(disp, 3, POINTER(foco.GUID), wintypes.DWORD, c_void_p, POINTER(c_void_p))(disp, byref(_IID_SESIONES), 23, None, byref(ges))
        sueltos.append(ges)
        m(ges, 5, POINTER(c_void_p))(ges, byref(lista))
        sueltos.append(lista)
        m(lista, 3, POINTER(c_int))(lista, byref(n))
        for i in range(n.value):
            s, pid = c_void_p(), wintypes.DWORD()
            m(lista, 4, c_int, POINTER(c_void_p))(lista, i, byref(s))
            sueltos.append(s)
            control, medidor = _pedir(s, _IID_CONTROL), _pedir(s, _IID_MEDIDOR)
            sueltos += [control, medidor]
            ctypes.WINFUNCTYPE(ctypes.c_long, c_void_p, POINTER(wintypes.DWORD))(
                ctypes.cast(control, POINTER(POINTER(c_void_p))).contents[14])(control, byref(pid))
            if pid.value:
                vivos.append((pid.value, medidor))
        suenan, fin = set(), time.monotonic() + durante_s
        while time.monotonic() < fin and len(suenan) < len(vivos):
            for pid, medidor in vivos:
                v = c_float()
                m(medidor, 3, POINTER(c_float))(medidor, byref(v))
                if v.value > 0.001:
                    suenan.add(pid)
            time.sleep(0.04)
        return sorted({foco.nombre(foco._programa(p)) for p in suenan} - {"la pantalla", "Hex"})
    except OSError:
        return []
    finally:
        for p in reversed(sueltos):
            foco._soltar(p)
        if iniciado:
            foco.ole32.CoUninitialize()

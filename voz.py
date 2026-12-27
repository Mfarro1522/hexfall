"""La voz, con Hex (anoma.ly/hex): graba y transcribe en este PC por su API local.
Aqui se decide cuando empezar y se nota cuando has terminado de hablar."""

import json
import os
import subprocess
import threading
import time
from pathlib import Path

import httpx

DATOS = Path(os.environ["APPDATA"]) / "hex"
HEX = DATOS / "bin" / "hex.com"
SIN_VENTANA = 0x08000000


class SinVoz(Exception):
    """Por que no hay orden, dicho para la persona."""


def _hex(*orden: str, espera_s: float = 20) -> subprocess.CompletedProcess:
    return subprocess.run([str(HEX), *orden], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=espera_s, creationflags=SIN_VENTANA)


def preparar(cancelar: threading.Event) -> None:
    """Abre Hex si hace falta y espera a que pueda escuchar, o a que canceles."""
    if not HEX.is_file():
        raise SinVoz("Falta Hex: ejecuta instalar.ps1")
    try:
        abriendo = subprocess.Popen([str(HEX), "start"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, creationflags=SIN_VENTANA)
        fin = time.monotonic() + 40
        while abriendo.poll() is None and time.monotonic() < fin:
            if cancelar.wait(0.1):
                return
        for _ in range(40):
            estado = _hex("status").stdout
            if "not installed" in estado:
                raise SinVoz("Hex aún está descargando su modelo de voz")
            if "running: Enabled" in estado or cancelar.wait(0.25):
                return
    except (OSError, subprocess.TimeoutExpired):
        pass
    raise SinVoz("Hex no está listo: abre su ventana y revisa el micrófono")


class Detector:
    """Con el nivel de sonido, dice si estas hablando y cuando has terminado.

    La voz sube y baja con cada silaba y el ruido no: el fondo es lo mas bajo que se oyo
    hace poco, y voz es lo que lo supera con claridad. Tu voz, junto al microfono, suena mas
    fuerte que un video o gente al fondo: lo que queda muy por debajo de ella ya no es tuyo.
    Se vuelve a mirar todo lo grabado
    en cada paso, porque al empezar hablando aun no se sabe cual es el fondo."""

    def __init__(self, silencio_s=1.3, sin_voz_s=7.0, maximo_s=60.0):
        self.silencio_s, self.sin_voz_s, self.maximo_s = silencio_s, sin_voz_s, maximo_s
        self.t: list[float] = []
        self.db: list[float] = []
        self.inicio = None
        self.hay_voz = False

    def umbral(self) -> float:
        cerca = sorted(n for t, n in zip(self.t, self.db) if self.t[-1] - t <= 6)
        fondo = cerca[len(cerca) // 10] if cerca else -60.0
        base = max(fondo + 10, -55.0)
        fuerte = sorted(n for n in self.db if n > base)
        if len(fuerte) * 0.03 < 0.6:  # aun no ha hablado lo bastante para saber como suena
            return base
        return max(base, fuerte[len(fuerte) * 9 // 10] - 13)

    def poner(self, t: float, db: float) -> str:
        """sigue | fin | nada (nadie hablo)"""
        if self.inicio is None:
            self.inicio = t
        self.t.append(t)
        self.db.append(max(db, -90.0))
        u, hablado, ultima = self.umbral(), 0.0, self.inicio
        for a, b, n in zip(self.t, self.t[1:], self.db[1:]):
            if n > u:
                hablado += min(b - a, 0.2)
                ultima = b
        self.hay_voz = hablado >= 0.25
        if self.hay_voz and t - ultima >= self.silencio_s:
            return "fin"
        if not self.hay_voz and t - self.inicio >= self.sin_voz_s:
            return "nada"
        return "fin" if t - self.inicio >= self.maximo_s else "sigue"


class Grabacion:
    """Una grabacion de Hex que es solo nuestra: devuelve el texto y no lo pega."""

    def __init__(self):
        d = json.loads((DATOS / "local-api.json").read_text(encoding="utf-8"))
        self.pid = d.get("pid")
        self.http = httpx.Client(base_url=f"http://127.0.0.1:{d['port']}", trust_env=False, timeout=10,
                                 headers={"authorization": f"Bearer {d['token']}"})
        r = self.http.post("/dictations", json={"source": "hexfall"})
        if r.status_code != 201:
            self.http.close()
            raise SinVoz("Hex está ocupado con otro dictado" if r.status_code == 409 else "Hex no puede grabar ahora")
        self.id, self.cab = r.json()["id"], {"x-hex-dictation-token": r.json()["ownerToken"]}
        self._viva = threading.Event()
        threading.Thread(target=self._latido, daemon=True).start()

    def _latido(self):
        while not self._viva.wait(3):
            try:
                self.http.post(f"/dictations/{self.id}/heartbeat", headers=self.cab)
            except (httpx.HTTPError, RuntimeError):
                return

    def niveles(self):
        with self.http.stream("GET", f"/dictations/{self.id}/levels", headers=self.cab) as r:
            for linea in r.iter_lines():
                if linea.startswith("data:"):
                    yield float(json.loads(linea[5:])["rmsDb"])

    def cerrar(self, transcribir: bool) -> str:
        self._viva.set()
        try:
            r = self.http.post(f"/dictations/{self.id}/{'finish' if transcribir else 'cancel'}", headers=self.cab, timeout=60)
            if not transcribir:
                return ""
            if r.status_code != 200:
                raise SinVoz("Se perdió el micrófono" if "microphone" in r.text else "Hex no pudo transcribir")
            return " ".join(r.json()["transcript"].split())
        finally:
            self.http.close()


def oir(cancelar: threading.Event, basta: threading.Event, sigue_pulsada=None, al_nivel=lambda v: None,
        al_estado=lambda estado, pid: None) -> str | None:
    """Escucha una orden. Termina solo cuando callas, con `basta` o, si hay
    `sigue_pulsada`, al soltar la tecla. None si se cancelo."""
    try:
        g = Grabacion()
    except (OSError, ValueError, KeyError, httpx.HTTPError):
        preparar(cancelar)
        if cancelar.is_set():
            return None
        try:
            g = Grabacion()
        except (OSError, ValueError, KeyError, httpx.HTTPError):
            raise SinVoz("Hex no responde") from None
    det, final = Detector(maximo_s=60 if sigue_pulsada else 20), "nada"  # sin tecla, una charla larga no es una orden
    try:
        al_estado("escucha", g.pid)
        for db in g.niveles():
            estado = det.poner(time.monotonic(), db)
            al_nivel(max(0.0, min(1.0, (db - det.umbral() + 6) / 26)))
            if cancelar.is_set():
                final = "cancelado"
                break
            if basta.is_set():
                final = "fin" if det.hay_voz else "nada"
                break
            if sigue_pulsada is not None:
                if sigue_pulsada() and time.monotonic() - det.inicio < det.maximo_s:
                    continue
                final = "fin" if det.hay_voz else "nada"
                break
            if estado != "sigue":
                final = estado
                break
        else:
            raise SinVoz("Se cortó la grabación")
    except httpx.HTTPError:
        raise SinVoz("Se cortó la conexión con Hex") from None
    finally:
        try:
            if final == "fin":
                al_estado("transcribe", None)
        finally:
            texto = g.cerrar(final == "fin")
    if final == "cancelado" or cancelar.is_set():
        return None
    if not texto:
        raise SinVoz("No te he oído")
    return texto

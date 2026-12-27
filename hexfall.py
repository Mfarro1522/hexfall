"""Hexfall: un compañero flotante. Le dices o le escribes algo y lo hace en tu PC."""

import contextlib
import ctypes
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import cuota  # noqa: E402
import dibujo  # noqa: E402
import ventana  # noqa: E402

u = ctypes.WinDLL("user32")
CTRL_DERECHO = 0xA3
AYUDA = "Escribe aquí o mantén Ctrl derecho"
FINALES = {  # estado de Freefall: (color, que se dice si no hay texto)
    "done": ("listo", "Hecho"), "unverified": ("error", "Creo que está, pero no pude comprobarlo"),
    "max_turns": ("error", "Me quedé sin pasos antes de terminar"), "timeout": ("error", "Se acabó el tiempo"),
    "stopped": ("reposo", "Parado"), "asked": ("reposo", "No he entendido la orden"), "stuck": ("error", "Me atasqué repitiendo lo mismo"), "error": ("error", "Algo falló"),
}


def final(estado: str, texto: str) -> tuple[str, str]:
    color, dicho = FINALES.get(estado, ("error", "Algo falló"))
    return color, texto or dicho


def version() -> str:
    """El ultimo cambio guardado en el repo: si es otro que al abrir, hay version nueva."""
    try:
        return (AQUI / ".git" / "refs" / "heads" / "main").read_text(encoding="ascii").strip()
    except OSError:
        return ""


class Hexfall:
    def __init__(self):
        self.ui = ventana.Interfaz(self.tocar)
        self.cola: queue.Queue = queue.Queue()
        self.cancelar, self.basta = threading.Event(), threading.Event()
        self.fase = "quieto"  # quieto | escuchando | mostrando | trabajando
        self.version = version()
        self.pendiente = None  # (orden, pregunta) cuando el agente necesita una respuesta
        self.a_mano = False  # has dejado de hablar para escribir
        self._cuota_t = float("-inf")

    # ------------------------------------------ lo que tocas (hilo de ventanas)
    def tocar(self, que: str) -> None:
        if que.startswith("orden:"):
            self.cola.put(("orden", que[6:]))
        elif que == "escribiendo":
            self.mirar_cuota()
            if self.fase == "escuchando":
                self.a_mano = True  # el microfono se apaga mientras escribes
                self.cancelar.set()
        elif que == "sin orden":
            self.cola.put(("dejarlo", None))
        elif que in ("hex", "barra"):
            if self.fase == "quieto":
                self.cola.put(("oir", None))
            elif self.fase == "escuchando":
                self.basta.set()
        elif que == "Cancelar":
            self.cola.put(("dejarlo", None)) if self.fase == "quieto" else self.cancelar.set()
        elif que == "Parar":
            self.motor.parar()
        elif que == "registros":
            os.startfile(AQUI / "registros")
        elif que == "salir":
            self.cancelar.set()
            if self.fase == "trabajando":
                self.motor.parar()
            self.cola.put(("salir", None))

    def vigilar_tecla(self) -> None:
        """Mantener Ctrl derecho, solo, es hablar."""
        def baja(vk):
            return bool(u.GetAsyncKeyState(vk) & 0x8000)

        def sola():
            return not any(baja(k) for k in range(0x08, 0xDF) if k not in (CTRL_DERECHO, 0x11))

        while True:
            time.sleep(0.02)
            if not baja(CTRL_DERECHO):
                continue
            t, vale = time.monotonic(), True
            while baja(CTRL_DERECHO) and vale and time.monotonic() - t < 0.2:
                vale = sola()
                time.sleep(0.01)
            if vale and baja(CTRL_DERECHO) and self.fase == "quieto" and not self.ui.escribiendo:
                self.cola.put(("oir", lambda: baja(CTRL_DERECHO)))
            while baja(CTRL_DERECHO):
                if not sola() and self.fase == "escuchando":
                    self.cancelar.set()  # era un atajo (Ctrl+C), no una orden
                time.sleep(0.02)

    def mirar_cuota(self) -> None:
        """Pide la cuota aparte, para no hacerte esperar. Si no llega, no se ensena una vieja."""
        if time.monotonic() - self._cuota_t < 20 or self.fase == "sin clave":
            return
        self._cuota_t = time.monotonic()

        def pedir():
            try:
                quien, cual = self.motor.modelos.partes(self.motor.modelo())
                self.ui.cuota = cuota.resumen(cuota.leer(self.motor.modelos.clave(quien)), cual) if quien == "minimax" else None
            except Exception as exc:
                self.ui.cuota = None
                print(f"cuota: no la pude leer ({type(exc).__name__})", flush=True)
            self.ui.repintar()

        threading.Thread(target=pedir, daemon=True).start()

    # ------------------------------------------------------ hilo de trabajo
    def trabajar(self) -> None:
        import tarea
        import voz

        self.motor, self.voz = tarea, voz
        threading.Thread(target=tarea.abrir.cargar_apps, daemon=True).start()
        try:
            tarea.comprobar_modelo()
        except tarea.modelos.SinModelo as exc:
            self.sin_modelo = str(exc)
            self.ui.poner("error", self.sin_modelo)
            self.fase = "sin clave"
        tarea.instalar()
        import raton

        raton.crear(self.ui)
        A = tarea.Avisos
        A.pensando = lambda: self.ui.poner("piensa", "Mirando la pantalla…", "Parar")
        A.comprobando = lambda: self.ui.poner("piensa", "Comprobando que está hecho…", "Parar")
        A.esperando = lambda s, sin_red: self.ui.poner("piensa", f"{'Sin conexión' if sin_red else tarea.modelos.empresa(tarea.modelo()) + ' pide ir más despacio'}: sigo en {s} s", "Parar")
        A.preguntar = self.ui.preguntar
        threading.Thread(target=self.vigilar_tecla, daemon=True).start()
        if "--orden" in sys.argv:
            self.cola.put(("orden", sys.argv[sys.argv.index("--orden") + 1]))
        elif self.fase == "quieto" and "--callado" not in sys.argv:
            self.cola.put(("oir", None))  # al abrirse ya escucha
        while True:
            try:
                que, dato = self.cola.get(timeout=9)
            except queue.Empty:
                if self.fase == "quieto" and self.ui.estado != "pregunta" and not self.ui.escribiendo and not self.pendiente:
                    self.ui.poner("reposo")  # sin texto: que no estorbe
                continue
            if que == "salir":
                break
            if que == "dejarlo":
                self.dejarlo()
                continue
            if self.fase == "sin clave" and que == "orden":
                self.ui.poner("error", self.sin_modelo)
                continue
            if version() != self.version:
                self.renovar(dato if que == "orden" else None)
                break
            try:
                if que == "oir" and self.fase == "quieto":
                    self.oir(dato)
                elif que == "orden" and self.fase == "quieto":
                    self.hacer(dato, dictada=False)
            except Exception:
                import traceback

                traceback.print_exc()
                self.ui.poner("error", "Algo falló: mira los registros")
            finally:
                if self.fase != "sin clave":
                    self.fase = "quieto"
        self.ui.cerrar()

    def renovar(self, orden: str | None) -> None:
        """Hay version nueva: se abre otra vez con ella y sigue donde estaba."""
        self.ui.poner("piensa", "Actualizándome…")
        mas = ["--orden", orden] if orden else []
        subprocess.Popen([sys.executable, "-I", "-B", str(AQUI / "hexfall.py"), "--tras", str(os.getpid()), *mas],
                         creationflags=0x8, close_fds=True)

    def dejarlo(self) -> None:
        self.pendiente = self.ui.duda = None
        if self.fase == "quieto":
            self.ui.poner("reposo", AYUDA)

    def oir(self, pulsada) -> None:
        self.ui.quitar_campo()  # si estabas escribiendo, has preferido hablar
        self.cancelar.clear()
        self.basta.clear()
        self.a_mano = False
        self.fase = "escuchando"
        self.ui.duda = pregunta = self.pendiente[1] if self.pendiente else None
        self.ui.poner("prepara", pregunta or "Preparando el micrófono…", "Cancelar")
        self.mirar_cuota()

        def al_estado(estado, pid):
            if self.cancelar.is_set():
                return
            self.ui.pid_hex = pid
            mensaje = dibujo.INVITA if estado == "escucha" else "Procesando tu voz…"
            self.ui.poner(estado, pregunta or mensaje, "Cancelar")

        try:
            texto = self.voz.oir(self.cancelar, self.basta, pulsada, self.ui.nivel, al_estado)
        except self.voz.SinVoz as exc:
            texto = None
            if not self.a_mano:
                if pregunta:  # quiza no puedes hablar: la pregunta se queda para que la contestes por escrito
                    self.ui.poner("reposo", pregunta, "Cancelar")
                else:
                    self.ui.poner("reposo", f"{exc}. {AYUDA}")
                return
        finally:
            self.ui.pid_hex = None
            self.ui.nivel(0)
        if self.a_mano:  # sigue en el campo: la pregunta pendiente, si la hay, se contesta ahi
            self.ui.poner("reposo", AYUDA)
            return
        if texto is None:
            self.pendiente = self.ui.duda = None
            self.ui.poner("reposo", AYUDA)
            return
        self.fase = "mostrando"
        self.ui.poner("piensa", f"«{texto}»", "Cancelar")
        desde, para_mi = time.monotonic(), True
        if self.pendiente is None:  # contestar a una pregunta suya no necesita arreglos
            para_mi, bien = self.motor.entender(texto)
            para_mi = para_mi or pulsada is not None  # con la tecla pulsada, seguro que me hablas a mi
            if bien != texto and para_mi:
                texto, desde = bien, time.monotonic()  # que te de tiempo a leer lo que ha entendido
                self.ui.poner("piensa", f"«{texto}»", "Cancelar")
        if self.cancelar.wait(max(0.0, 2 - (time.monotonic() - desde))):
            self.pendiente = None
            self.ui.poner("reposo", f"Cancelado. {AYUDA}")
            return
        if not para_mi and not self.ui.preguntar(f"¿Era para mí? «{texto}»", 12):
            self.ui.poner("reposo", f"Vale, no hago nada. {AYUDA}")
            return
        self.hacer(texto, dictada=True)

    def hacer(self, orden: str, dictada: bool) -> None:
        self.ui.quitar_campo()
        self.fase = "trabajando"
        if self.pendiente:
            antes, pregunta = self.pendiente
            orden = f"{antes}\n(You asked: {pregunta}\nThe user answered: {orden})"
            self.pendiente = None
        self.ui.duda = None
        self.ui.poner("piensa", "Mirando la pantalla…", "Parar")
        try:
            estado, texto = self.motor.hacer(orden, dictada)
        finally:
            self.ui.puntero_fuera()
        if estado == "asked" and "No he entendido" not in texto:
            self.pendiente = (orden, texto)
            self.cola.put(("oir", None))  # te pregunta y te escucha
            return
        self.ui.poner(*final(estado, texto))
        self._cuota_t = float("-inf")  # acaba de gastar: la de antes ya no vale
        self.mirar_cuota()


def main() -> None:
    registros = AQUI / "registros"
    registros.mkdir(exist_ok=True)
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    if "--tras" in sys.argv:  # la version anterior se esta cerrando
        k.OpenProcess.restype = ctypes.c_void_p
        if p := k.OpenProcess(0x100000, False, int(sys.argv[sys.argv.index("--tras") + 1])):
            k.WaitForSingleObject(ctypes.c_void_p(p), 10_000)
    k.CreateMutexW(None, False, f"Local\\{ventana.CLASE}")
    if ctypes.get_last_error() == 183:
        if otra := ventana.u.FindWindowW(ventana.CLASE, None):
            ventana.u.PostMessageW(otra, ventana.INVOCAR, 0, 0)  # ya esta abierto: que escuche
        return
    if sys.stdout is None or "--registro" in sys.argv:
        sys.stdout = sys.stderr = open(registros / "hexfall.log", "a", encoding="utf-8", buffering=1)
    app = Hexfall()

    def arrancar():
        app.ui.lista.wait(20)
        with contextlib.suppress(SystemExit):
            app.trabajar()

    threading.Thread(target=arrancar, daemon=True).start()
    app.ui.bucle()


if __name__ == "__main__":
    main()

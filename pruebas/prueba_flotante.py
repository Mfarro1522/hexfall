"""El flotante: aparece un momento en pantalla. No escucha ni mueve el raton."""
import ctypes
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ventana

toques, mal = [], 0
ui = ventana.Interfaz(toques.append)
hilo = threading.Thread(target=ui.bucle, daemon=True)
hilo.start()
ui.lista.wait(10)
u = ventana.u


def ve(nombre, ok):
    global mal
    mal += not ok
    print("BIEN" if ok else "MAL ", nombre)


def clic(zona, marca=0):
    """Un clic como mensaje: solo le llega a esta ventana."""
    x, y = (zona[0] + zona[2]) // 2, (zona[1] + zona[3]) // 2
    u.GetMessageExtraInfo = lambda: marca
    for m in (0x201, 0x202):
        u.SendMessageW(ui.h, m, 1, y << 16 | x)
    time.sleep(0.05)


antes = u.GetForegroundWindow()
time.sleep(0.3)
ve("no roba el foco", u.GetForegroundWindow() == antes)
ex = u.GetWindowLongPtrW(ui.h, -20)
ve("sale en la barra de tareas y por encima", bool(ex & ventana.EN_BARRA) and bool(ex & ventana.TOPMOST))
a = ctypes.c_uint()
u.GetWindowDisplayAffinity(ui.h, ctypes.byref(a))
ve("no sale en las capturas", a.value == 0x11)
clic(ui._zona_hex)
ve("tocar el hexagono", toques == ["hex"])
ui.poner("trabaja", "Escribiendo en Bloc de notas", "Parar")
time.sleep(0.2)
clic(ui._zonas[0])
ve("tocar Parar", toques[-1] == "Parar")
r = []
for boton, marca, espera in ((0, 0, True), (1, 0, False), (0, ventana.MARCA_AGENTE, False)):
    h = threading.Thread(target=lambda: r.append(ui.preguntar("¿Pulso «Enviar»?", 0.8)))
    h.start()
    time.sleep(0.3)
    clic(ui._zonas[boton], marca)
    h.join()
    ve(f"pregunta: {['Si', 'No'][boton]}{' pulsado por el propio agente' if marca else ''} -> {r[-1]}", r[-1] is espera)
ve("vuelve a lo que estaba", ui.estado == "trabaja" and ui.botones == ("Parar",))
with ui.apartada():
    ve("los clics del agente lo atraviesan", bool(u.GetWindowLongPtrW(ui.h, -20) & ventana.TRASPASA))
ve("y luego vuelve a poder tocarse", not u.GetWindowLongPtrW(ui.h, -20) & ventana.TRASPASA)
h = u.FindWindowW(ventana.CLASE, None)
ve("quien busca a Hexfall encuentra el flotante", h == ui.h)
u.PostMessageW(h, ventana.INVOCAR, 0, 0)
time.sleep(0.1)
ve("abrirlo otra vez le avisa", toques[-1] == "barra")
u.PostMessageW(h, 0x10, 0, 0)
time.sleep(0.1)
ve("cerrar su ventana pide salir", toques[-1] == "salir")
ui.cerrar()
hilo.join(3)
ve("y se cierra", not hilo.is_alive())
sys.exit(mal)

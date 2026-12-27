"""El flotante: aparece un momento en pantalla. No escucha ni mueve el raton."""
import ctypes
import ctypes.wintypes
import os
import sys
import threading
import time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("HEXFALL_NOMBRE", f"HexfallPrueba{os.getpid()}")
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


def propiedades_barra():
    """Lee lo que Windows usaría al anclar la ventana, sin anclar nada."""
    foco = ventana.foco
    props = ctypes.c_void_p()
    iid = foco.GUID("{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}")
    formato = foco.GUID("{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}")
    datos = {}
    iniciado = foco.ole32.CoInitializeEx(None, 2) >= 0
    try:
        ventana.shell.SHGetPropertyStoreForWindow(ui.h, ctypes.byref(iid), ctypes.byref(props))
        leer = foco._metodo(props, 5, ctypes.POINTER(ventana.PROPERTYKEY), ctypes.POINTER(ventana.PROPVARIANT))
        for n in (2, 3, 4, 5):
            clave, valor = ventana.PROPERTYKEY(formato, n), ventana.PROPVARIANT()
            leer(props, ctypes.byref(clave), ctypes.byref(valor))
            datos[n] = valor.texto
            foco.ole32.PropVariantClear(ctypes.byref(valor))
        return datos
    finally:
        foco._soltar(props)
        if iniciado:
            foco.ole32.CoUninitialize()


antes = u.GetForegroundWindow()
time.sleep(0.3)
ve("no roba el foco", u.GetForegroundWindow() == antes)
ex = u.GetWindowLongPtrW(ui.h, -20)
ve("sale en la barra de tareas y por encima", bool(ex & ventana.EN_BARRA) and bool(ex & ventana.TOPMOST))
a = ctypes.c_uint()
u.GetWindowDisplayAffinity(ui.h, ctypes.byref(a))
ve("no sale en las capturas", a.value == 0x11)
ve("los iconos de Windows se cargan", all(all(par) for par in ui.iconos.values()))
props = propiedades_barra()
ve("el botón de la barra apunta al logo de Hexfall", props[3] == f"{ventana.AQUI / 'iconos' / 'hexfall.ico'},0")
ve("el acceso vuelve a abrir la misma app", props[4] == "Hexfall" and props[5] == "Hexfall.App"
   and 'pythonw.exe"' in props[2] and props[2].endswith('hexfall.py"'))
ve("reposo usa el logo de la app", [u.SendMessageW(ui.h, 0x7F, i, 0) for i in (0, 1)] == ui.iconos["hexfall"])
clic(ui._zona_hex)
ve("tocar el símbolo", toques == ["hex"])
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

# --- escribir. El foco no se pide de verdad, para no quitartelo: se apunta quien lo pide.
focos, pedir_foco = [], u.SetForegroundWindow
u.SetForegroundWindow = lambda h: focos.append(h) or 1
frente = u.GetForegroundWindow
u.GetForegroundWindow = lambda: focos[-1] if focos else frente()


def teclea(texto, fin=0x0D):
    for c in texto:
        u.SendMessageW(ui.he, 0x102, ord(c), 0)
    u.PostMessageW(ui.he, 0x100, fin, 0)
    time.sleep(0.15)


def abre_campo():
    toques.clear()
    focos.clear()
    clic(ui._zona_texto)
    time.sleep(0.1)


clic(ui._zona_texto)
ve("mientras trabaja no se puede escribir", not ui.escribiendo)
ui.cuota = (98, "MiniMax: te queda el 98 % hasta el domingo")
ui.poner("escucha", ventana.dibujo.INVITA, "Cancelar")
time.sleep(0.2)
ve("el menú también tiene botón", ui._nombres[-1] == ventana.dibujo.MENU)
ve("escucha usa el logo de la app", [u.SendMessageW(ui.h, 0x7F, i, 0) for i in (0, 1)] == ui.iconos["hexfall"])
posiciones = ui._zona_hex, ui._zona_texto, ui._zonas
animar, ui._animar = ui._animar, True
ui.nivel(1)
time.sleep(0.2)
ve("la voz anima la marca sin desplazar los controles", ui._pulso > 0 and posiciones == (ui._zona_hex, ui._zona_texto, ui._zonas))
ui.nivel(0)
ui._animar = animar
ui._antes = tuya = antes or 1
abre_campo()
ve("clic en el texto abre el campo y le da el foco", ui.escribiendo and focos == [ui.hc] and toques == ["escribiendo"])
ve("cambia de escucha a escritura al instante", ui._pintado[0] == "escribe")
clic(ui._zona_hex)
ve("la marca no descarta el borrador", ui.escribiendo and toques == ["escribiendo"])
u.GetWindowDisplayAffinity(ui.hc, ctypes.byref(a))
ve("el campo tampoco sale en las capturas", a.value == 0x11)
r1, r2 = ctypes.wintypes.RECT(), ui._zona_texto
u.GetWindowRect(ui.hc, ctypes.byref(r1))
ve("encaja dentro de la barra", r1.left == ui.x + r2[0] and r1.right == ui.x + r2[2] and ui.y + r2[1] < r1.top < r1.bottom < ui.y + r2[3])
teclea("", 0x0D)
ve("Enter sin nada escrito no lo cierra", ui.escribiendo and toques == ["escribiendo"])
teclea("Abre YouTube y pon «Mañana» ")
ve("Enter da la orden, con tildes y eñes", toques[-1] == "orden:Abre YouTube y pon «Mañana»" and not ui.escribiendo)
ve("y el foco vuelve a tu app", focos[-1] == tuya)
abre_campo()
teclea("no", 0x1B)
ve("Esc lo quita sin dar la orden", toques[-1] == "sin orden" and not ui.escribiendo)
abre_campo()
u.SendMessageW(ui.he, 0x102, ord(" "), 0)
clic(ui._zonas[0])
ve("Enviar está desactivado si solo hay espacios", not ui._enviar and ui.escribiendo)
for c in "hola":
    u.SendMessageW(ui.he, 0x102, ord(c), 0)
ve("Enviar se habilita al escribir", ui._enviar)
clic(ui._zonas[0])
ve("boton Enviar", toques[-1] == "orden:hola")
abre_campo()
clic(ui._zonas[1])
ve("boton ×", toques[-1] == "sin orden")
abre_campo()
ui.quitar_campo()
ve("al empezar una tarea se quita solo, sin avisar", not ui.escribiendo and toques == ["escribiendo"] and focos[-1] == tuya)
u.SetForegroundWindow, u.GetForegroundWindow = pedir_foco, frente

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

# Un indicador desechable fuera de la pantalla. Nunca se busca la ventana real de Hex.
hud = u.CreateWindowExW(ventana.NO_ACTIVA | ventana.HERRAMIENTA, "STATIC", "hex-hud",
                        0x80000000, -20000, -20000, 24, 24, None, None, None, None)
try:
    u.ShowWindow(hud, 4)
    with patch.object(u, "FindWindowW", return_value=hud):
        ventana._ocultar_indicador_hex(os.getpid() + 1)
        ve("respeta el indicador de otro proceso", u.IsWindowVisible(hud))
        ventana._ocultar_indicador_hex(os.getpid())
        # ShowWindowAsync se procesa en la cola del hilo que creó la ventana.
        mensaje = ctypes.wintypes.MSG()
        while u.PeekMessageW(ctypes.byref(mensaje), hud, 0, 0, 1):
            u.DispatchMessageW(ctypes.byref(mensaje))
        ve("retira el indicador del dictado propio", not u.IsWindowVisible(hud))
finally:
    u.DestroyWindow(hud)
sys.exit(mal)

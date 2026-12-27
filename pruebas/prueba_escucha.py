"""Que hace Hexfall con lo que oye: orden, charla, tecla pulsada. Sin microfono, sin internet y sin ventanas."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hexfall as X

mal = 0


class UI:
    estado = "reposo"

    def __init__(self, si):
        self.si, self.vistos, self.preguntas = si, [], []

    def poner(self, e, t="", *b):
        self.estado = e
        self.vistos.append((e, t))

    def preguntar(self, t, s=60):
        self.preguntas.append(t)
        return self.si

    nivel = puntero_fuera = quitar_campo = repintar = lambda self, *a: None
    escribiendo, duda, cuota = False, None, None


def caso(nombre, texto, *, orden, si=False, tecla=None, final=("done", "Hecho"), hace, pregunta, sigue=False, pendiente=None, arreglo=None):
    global mal
    a = X.Hexfall.__new__(X.Hexfall)
    a.ui, a.cola, a.pendiente, hechas, mirados = UI(si), X.queue.Queue(), pendiente, [], []
    a.cancelar, a.basta = X.threading.Event(), X.threading.Event()
    a.cancelar.wait, a.mirar_cuota = lambda s=0: False, lambda: None
    a.voz = type("V", (), {"oir": staticmethod(lambda *k: texto), "SinVoz": RuntimeError})
    a.motor = type("M", (), {"entender": staticmethod(lambda t: (mirados.append(t), (orden, arreglo or t))[1]),
                             "hacer": staticmethod(lambda o, d: (hechas.append(o), final)[1])})
    a.oir(tecla)
    ok = bool(hechas) == hace and bool(a.ui.preguntas) == pregunta and (not a.cola.empty()) == sigue and (pendiente is None or not mirados) and (not arreglo or hechas == [arreglo])
    mal += not ok
    print("BIEN" if ok else "MAL ", nombre, "" if ok else (hechas, a.ui.preguntas, a.ui.vistos))


CHARLA = "No, se llama Pecano, no, estos son a cardo. No, saben apoyo bruster."
caso("una orden se hace sin preguntar", "Abre YouTube", orden=True, hace=True, pregunta=False)
caso("hace la orden ya arreglada", "Pon la canción trailer de Michael Jackson", orden=True, arreglo="Pon la canción Thriller de Michael Jackson", hace=True, pregunta=False)
caso("la charla real de las 17:35 no se hace sola", CHARLA, orden=False, hace=False, pregunta=True)
caso("si dices que si era para el, la hace", "Copia eso", orden=False, si=True, hace=True, pregunta=True)
caso("con Ctrl derecho pulsado no duda", CHARLA, orden=False, tecla=lambda: False, hace=True, pregunta=False)
caso("al contestarle tampoco duda", "el segundo", orden=False, pendiente=("Abre Word", "¿Cual?"), hace=True, pregunta=False)
caso("si te pregunta algo, vuelve a escuchar", "Abre Word", orden=True, final=("asked", "¿Cual de los dos?"), hace=True, pregunta=False, sigue=True)
caso("si no entendio la orden, no se queda escuchando", "Abre", orden=True, final=("asked", "No he entendido la orden"), hace=True, pregunta=False)


def a_mano(nombre, pasos, *, hechas, vistos=None, pendiente=None, queda=None):
    """Sin poder hablar. pasos: lo que tocas; "calla" es escuchar sin que digas nada, y "clic" pulsar el campo mientras escucha."""
    global mal
    a = X.Hexfall.__new__(X.Hexfall)
    a.ui, a.cola, a.pendiente, dadas = UI(False), X.queue.Queue(), pendiente, []
    a.cancelar, a.basta, a.fase, a.a_mano, a.version, a.mirar_cuota = X.threading.Event(), X.threading.Event(), "quieto", False, X.version(), lambda: None

    def oir(cancelar, basta, tecla, nivel, al_estado):
        al_estado("escucha", 123)
        if oyendo[0] == "clic":
            a.tocar("escribiendo")
            return None if cancelar.is_set() else "NO SE APAGO EL MICROFONO"
        raise a.voz.SinVoz("No te he oído")

    oyendo = [None]
    a.voz = type("V", (), {"oir": staticmethod(oir), "SinVoz": type("SinVoz", (Exception,), {})})
    a.motor = type("M", (), {"hacer": staticmethod(lambda o, d: (dadas.append((o, d)), ("done", "Hecho"))[1])})
    for paso in pasos:
        if paso in ("calla", "clic"):
            oyendo[0] = paso
            a.oir(None)
        else:
            a.tocar(paso)
            que, dato = a.cola.get_nowait()
            a.hacer(dato, dictada=False) if que == "orden" else a.dejarlo()
        a.fase = "quieto"
    ok = dadas == hechas and a.pendiente == queda and (vistos is None or a.ui.vistos[-1][1] == vistos)
    mal += not ok
    print("BIEN" if ok else "MAL ", nombre, "" if ok else (dadas, a.pendiente, a.ui.vistos))


DUDA = ("Abre Word", "¿Cuál de los dos?")
RESPUESTA = "Abre Word\n(You asked: ¿Cuál de los dos?\nThe user answered: el segundo)"
a_mano("clic en el campo apaga el microfono y hace lo escrito tal cual", ["clic", "orden:Abre YouTube"], hechas=[("Abre YouTube", False)])
a_mano("si no hablas, te dice que puedes escribir", ["calla"], hechas=[], vistos="No te he oído. Escribe aquí o mantén Ctrl derecho")
a_mano("contestarle por escrito mientras escucha", ["clic", "orden:el segundo"], pendiente=DUDA, hechas=[(RESPUESTA, False)])
a_mano("si no contestas hablando, la pregunta sigue ahi", ["calla"], pendiente=DUDA, hechas=[], vistos=DUDA[1], queda=DUDA)
a_mano("y se puede contestar escribiendo", ["calla", "clic", "orden:el segundo"], pendiente=DUDA, hechas=[(RESPUESTA, False)])
a_mano("o cancelar", ["calla", "Cancelar"], pendiente=DUDA, hechas=[])
a_mano("Esc al escribir la olvida", ["clic", "sin orden", "orden:Abre YouTube"], pendiente=DUDA, hechas=[("Abre YouTube", False)])
sys.exit(mal)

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

    nivel = puntero_fuera = lambda self, *a: None


def caso(nombre, texto, *, orden, si=False, tecla=None, final=("done", "Hecho"), hace, pregunta, sigue=False, pendiente=None, arreglo=None):
    global mal
    a = X.Hexfall.__new__(X.Hexfall)
    a.ui, a.cola, a.pendiente, hechas, mirados = UI(si), X.queue.Queue(), pendiente, [], []
    a.cancelar, a.basta = X.threading.Event(), X.threading.Event()
    a.cancelar.wait = lambda s=0: False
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
sys.exit(mal)

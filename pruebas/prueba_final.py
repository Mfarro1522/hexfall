"""La comprobacion de "terminado": que se pregunta, y que una respuesta lenta o fallida no estropee un trabajo bien hecho."""
import asyncio
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "nucleo"), str(RAIZ)]
sys.stdout.reconfigure(encoding="utf-8")
import tarea as T

mal = 0


def ve(nombre, ok, *mas):
    global mal
    mal += not ok
    print("BIEN" if ok else "MAL ", nombre, *([] if ok else mas))


class Modelo:
    """Contesta lo que diga el guion: {a fondo: (segundos, respuesta o fallo)}."""

    def __init__(self, guion):
        self.guion, self.pedidas = guion, []

    async def decide(self, preguntas, **k):
        fondo = T.modelos.a_fondo.get()
        self.pedidas.append(fondo)
        espera, dice = self.guion[fondo]
        await asyncio.sleep(espera)
        if isinstance(dice, Exception):
            raise dice
        return dice


def comprueba(guion):
    d, m = T.Decisor.__new__(T.Decisor), Modelo(guion)
    d.modelo, d.preguntar, d.PACIENCIA = type("P", (), {"name": "x"})(), lambda oye: m, 0.1
    t = time.monotonic()
    try:
        sale = asyncio.run(d._comprobar(["p"], text="", images=[], state=None))[0]
    except Exception as exc:
        sale = exc
    return sale, m.pedidas, time.monotonic() - t


sale, pedidas, _ = comprueba({True: (0, "si"), False: (0, "no")})
ve("si contesta pronto, una sola pregunta, razonando a fondo", (sale, pedidas) == ("si", [True]), sale, pedidas)
sale, pedidas, tardo = comprueba({True: (3, "tarde"), False: (0.05, "si")})
ve("si tarda, pregunta tambien deprisa y no espera a la lenta", (sale, pedidas) == ("si", [True, False]) and tardo < 1, sale, pedidas, tardo)
sale, pedidas, _ = comprueba({True: (0.2, "si"), False: (3, "tarde")})
ve("o vale la lenta, si llega antes", (sale, pedidas) == ("si", [True, False]), sale, pedidas)
sale, pedidas, _ = comprueba({True: (0, ValueError("no es JSON")), False: (0, "si")})
ve("si contesta algo que no se entiende, repite", (sale, pedidas) == ("si", [True, False]), sale, pedidas)
sale, pedidas, _ = comprueba({True: (0, ValueError("a")), False: (0, ValueError("b"))})
ve("si fallan las dos, lo dice", isinstance(sale, ValueError), sale)

class Dice:
    name = "x"

    async def stream(self, messages, *, images=(), max_tokens=0):
        for trozo in ('{"answers":[{"name":"step_done","type":"predicate","why":"es el \\"segu', 'ndo\\", no el primero","probability":0}]}'):
            yield trozo


async def oye():
    o = T.ConMasTokens(Dice())
    return "".join([x async for x in o.stream([])]), o.por_que()


dicho, por_que = asyncio.run(oye())
ve("se queda con el motivo", por_que == 'es el "segundo", no el primero' and dicho.startswith('{"answers"'), por_que)
c = T.Cerebro.__new__(T.Cerebro)
c._recados = []
c.falta(por_que)
ve("y el modelo lo lee en el paso siguiente", por_que in c._recados[0], c._recados)

q = T.pregunta_final("Task: copia el primer comentario\nExpected effect: Copiado", "- The agent copied «x»")
ve("lo que dice el agente es un dato dudoso", "unverified; it may be wrong or about another task): Copiado" in q and "Expected effect: the result this Task asks for" in q, q)
ve("lo que apunto el PC, fiable", "Recorded by the computer (reliable):\n- The agent copied «x»" in q, q)
ve("y sin datos no lo menciona", "Recorded by" not in T.pregunta_final("Task: abre Chrome\nExpected effect: Abierto"))
sys.exit(mal)

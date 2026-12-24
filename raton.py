"""El puntero de Hexfall. Pulsa botones y enlaces sin tocar tu raton; cuando una app no
lo permite, lo usa un instante y te lo devuelve donde estaba."""

import asyncio

import abrir
import foco
import freefall.act.executor as brazo
from freefall.act.events import OSEvent
from freefall.act.mapping import Mapping
from freefall.capture.displays import cursor_position
from tarea import Cerebro, raton_en_uso

def que_hago(verbo: str) -> str:
    return {"click": "Pulsando en {}", "double": "Abriendo en {}", "type": "Escribiendo en {}", "press": "Usando el teclado en {}",
            "scroll": "Desplazando en {}", "drag": "Arrastrando en {}", "move": "Señalando en {}", "wait": "Esperando a {}"
            }.get(verbo, "Trabajando en {}").format(foco.nombre(foco.programa_delante()))


def crear(ui):
    class Brazo(brazo.Executor):
        _vuelta = None  # donde estaba tu raton
        _sin_raton = None  # ultimo punto pulsado sin raton: si se repite, es que no funciono

        async def execute(self, cmd, frame):
            v, a = cmd.verb, cmd.args
            if v == "open" and self.live and not self.killswitch.stopped:
                ui.poner("trabaja", f"Abriendo {a['text'].split('://')[-1].split('/')[0]}", "Parar")
                problema = await asyncio.to_thread(abrir.abrir, a["text"])
                if not problema:
                    Cerebro.actual.elegir(foco.user32.GetForegroundWindow())
                    if "://" in a["text"]:
                        self._pestana_propia = True
                    elif foco.programa_delante() in abrir.WEB:
                        await self._pestana_nueva()  # abrir "Chrome" es para usarlo: en su pestaña, no en la tuya
                res = brazo.ExecResult(cmd)
                res.posted_t, res.injected = self.clock.now(), True
                if problema:  # no es motivo para rendirse: que el modelo lo sepa y busque otra forma
                    Cerebro.actual.feedback.append(f"{cmd.as_written}: {problema}.")
                return res
            if v not in brazo.INPUT_VERBS or not self.live:
                return await super().execute(cmd, frame)
            if v == "press" and foco.programa_delante() in abrir.WEB:
                teclas = set(a["keys"])
                if teclas == {"control", "l"} and not self._pestana_propia:
                    await self._pestana_nueva()  # la barra de direcciones de tu pestaña no se toca
                elif teclas == {"control", "t"}:
                    self._pestana_propia = True
                elif "control" in teclas and teclas & {"tab", "pageup", "pagedown", *"123456789"}:
                    self._pestana_propia = False  # ha pasado a otra, que puede ser tuya
            ui.poner("trabaja", que_hago(v), "Parar")
            if frame is None or v not in ("click", "double", "move", "scroll", "drag"):
                return await super().execute(cmd, frame)
            m = Mapping.for_frame(frame)
            x, y = m.to_global(a.get("x", a.get("x1", 0)), a.get("y", a.get("y1", 0)))
            await asyncio.sleep(ui.puntero_a(x, y))
            if self.killswitch.stopped:
                return await super().execute(cmd, frame)  # el original dice que esta parado
            if v in ("click", "double", "drag") and (h := foco.dentro_de(x, y)):
                Cerebro.actual.elegir(h)
            elif v in ("click", "double") and foco.programa_delante() in abrir.WEB:
                self._pestana_propia = False  # ha pulsado arriba, donde estan las pestañas
            simple = v == "click" and a.get("button", "left") == "left" and a.get("count", 1) == 1
            repetido = self._sin_raton and abs(self._sin_raton[0] - x) < 15 and abs(self._sin_raton[1] - y) < 15
            self._sin_raton = None
            if simple and not repetido and not self.held.keys and not self.held.button:
                if await asyncio.to_thread(foco.pulsar, x, y):
                    print("  pulsado sin raton", flush=True)
                    self._sin_raton = (x, y)
                    res = brazo.ExecResult(cmd)
                    res.posted_t, res.injected = self.clock.now(), True
                    return res
            if self._vuelta is None:
                self._vuelta = cursor_position()
            if v == "drag" or self.held.button:
                raton_en_uso.set()  # solo aqui estorba que muevas el tuyo: un clic lleva su sitio incluido
            try:
                with ui.apartada():
                    res = await super().execute(cmd, frame)
                    await asyncio.sleep(0.05)
                if v == "drag":
                    ui.puntero_a(*m.to_global(a["x2"], a["y2"]))
            finally:
                if v != "move" and not self.held.button:  # señalar algo abre menus: ahi se queda
                    self.devolver()
            return res

        _pestana_propia = False  # la pestaña activa la ha abierto el agente

        async def _pestana_nueva(self):
            for tipo, tecla in (("key_down", "control"), ("key_down", "t"), ("key_up", "t"), ("key_up", "control")):
                self.backend.post(OSEvent(tipo, key=tecla))
            self._pestana_propia = True
            print("  pestaña nueva, para no tocar la tuya", flush=True)
            await asyncio.sleep(0.5)

        def devolver(self):
            if self._vuelta is not None:
                self.backend.post(OSEvent("mouse_move", *self._vuelta))
                self._vuelta = None
            raton_en_uso.clear()

        def release_all(self):
            evs = super().release_all()
            if self.live:
                try:
                    self.devolver()
                except Exception:
                    pass
            return evs

    brazo.Executor = Brazo
    return Brazo

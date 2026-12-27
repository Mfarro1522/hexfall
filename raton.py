"""El puntero de Hexfall. Pulsa botones y enlaces sin tocar tu raton; cuando una app no
lo permite, lo usa un instante y te lo devuelve donde estaba."""

import asyncio
import time
from dataclasses import replace

import abrir
import copiar
import foco
import freefall.act.events as eventos
import freefall.act.executor as brazo
from freefall.act.events import OSEvent
from freefall.act.mapping import Mapping
from freefall.capture.displays import cursor_position
from tarea import Cerebro, raton_en_uso

def que_hago(verbo: str) -> str:
    return {"click": "Pulsando en {}", "double": "Abriendo en {}", "type": "Escribiendo en {}", "press": "Usando el teclado en {}",
            "scroll": "Desplazando en {}", "drag": "Arrastrando en {}", "move": "Señalando en {}", "wait": "Esperando a {}", "copy": "Copiando en {}"
            }.get(verbo, "Trabajando en {}").format(foco.nombre(foco.programa_delante()))


_plan = brazo.plan_events


def con_pausas(cmd, mapping, held):
    """La rueda, muesca a muesca. De golpe, una pagina que carga segun se baja se salta lo que aun no habia cargado."""
    evs = _plan(cmd, mapping, held)
    if cmd.verb != "scroll":
        return evs
    mover, e = evs
    signo = lambda d, i: ((d > 0) - (d < 0)) if i < abs(d) else 0  # noqa: E731
    muescas = [OSEvent("scroll", e.x, e.y, dx=signo(e.dx, i), dy=signo(e.dy, i), flags=e.flags) for i in range(max(abs(e.dx), abs(e.dy)))]
    return [mover] + [x for m in muescas for x in (m, OSEvent("sleep", ms=45))]


def trozo_de_pantalla(x: float, y: float) -> bytes:
    """Lo que se ve alrededor de un punto, para saber si algo se ha movido."""
    import mss

    with mss.MSS() as s:
        m = s.monitors[0]
        izq, arr = max(m["left"], round(x) - 300), max(m["top"], round(y) - 200)
        return s.grab({"left": izq, "top": arr, "width": min(600, m["left"] + m["width"] - izq), "height": min(400, m["top"] + m["height"] - arr)}).rgb


def ya_quieta(x: float, y: float, limite_s: float = 1.6) -> bytes:
    """Lo que se ve ahi cuando lleva 0,3 s sin cambiar. La pagina sigue deslizandose tras la rueda: con la captura
    a medio camino, el modelo no veia lo que buscaba y bajaba otra vez."""
    fin, antes, iguales = time.monotonic() + limite_s, b"", 0
    while iguales < 3 and time.monotonic() < fin:
        time.sleep(0.1)
        ahora = trozo_de_pantalla(x, y)
        iguales = iguales + 1 if ahora == antes else 0
        antes = ahora
    return antes


def lo_que_hay(x: float, y: float) -> tuple:
    h = foco.user32.GetForegroundWindow()
    return h, next((t for v, _, t in abrir.ventanas() if v == h), ""), trozo_de_pantalla(x, y)


def cambia(habia: tuple, x: float, y: float, limite_s: float = 1.6) -> bool:
    """¿Ha pasado algo tras pulsar un enlace? Si lleva a otra pagina, espera a que se pinte."""
    fin, algo = time.monotonic() + limite_s, False
    while time.monotonic() < fin:
        hay = lo_que_hay(x, y)
        algo = algo or hay != habia
        if hay[1] != habia[1]:  # otro titulo: otra pagina
            abrir.esperar_pagina(hay[0], 2.5)
            break
        time.sleep(0.1)
    return algo


def crear(ui):
    class Brazo(brazo.Executor):
        _vuelta = None  # donde estaba tu raton
        _sin_raton = None  # ultimo punto pulsado sin raton: si se repite, es que no funciono

        async def execute(self, cmd, frame):
            v, a = cmd.verb, cmd.args
            if v == "open" and self.live and not self.killswitch.stopped:
                ui.poner("trabaja", f"Abriendo {a['text'].split('://')[-1].split('/')[0]}", "Parar")
                pedido, delante, que = self.clock.now(), foco.programa_delante(), abrir.cual(a["text"], Cerebro.actual.task)
                if self._pestana_propia and delante in abrir.WEB and que == foco.nombre(delante):
                    Cerebro.actual.feedback.append(f"{cmd.as_written}: it is already in front, with the page you opened. Go on from there.")
                    res = brazo.ExecResult(cmd)
                    res.posted_t, res.injected = pedido, True
                    return res
                problema = await asyncio.to_thread(abrir.abrir, que)
                if not problema:
                    Cerebro.actual.elegir(foco.user32.GetForegroundWindow())
                    if "://" in a["text"]:
                        self._pestana_propia = True
                    elif foco.programa_delante() in abrir.WEB and not self._pestana_propia:
                        await self._pestana_nueva()  # abrir "Chrome" es para usarlo: en su pestaña, no en la tuya
                res = brazo.ExecResult(cmd)
                res.posted_t, res.injected = pedido, True  # desde que se pidio: Freefall esperaba 1,5 s mas a que cambiara algo
                if problema:  # no es motivo para rendirse: que el modelo lo sepa y busque otra forma
                    Cerebro.actual.feedback.append(f"{cmd.as_written}: {problema}.")
                return res
            if v == "copy" and self.live and frame is not None and not self.killswitch.stopped:
                return await self._copiar(cmd, frame)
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
            if v == "press" and "control" in a["keys"] and {"c", "x"} & set(a["keys"]):
                return await self._ctrl_c(cmd, frame)
            if frame is None or v not in ("click", "double", "move", "scroll", "drag"):
                return await super().execute(cmd, frame)
            if v == "scroll" and a.get("dy", 0) > 0:
                # Hacia abajo, una pantalla por paso: lo que pasa sin salir en una captura, el modelo no sabe que existe.
                queda = max(0, round(0.8 * frame.height) - Cerebro.actual.bajado)
                Cerebro.actual.bajado += min(a["dy"], queda)
                if a["dy"] > queda:
                    Cerebro.actual.feedback.append(f"{cmd.as_written}: scrolled {queda} of {a['dy']}. One screen down per turn, so nothing goes by unseen: look at the new screenshot, then go on.")
                    cmd = replace(cmd, args={**a, "dy": queda})
                    if not queda:
                        res = brazo.ExecResult(cmd)
                        res.posted_t, res.injected = self.clock.now(), True
                        return res
            if v == "scroll":
                # Una muesca de la rueda son 100 px de una pagina. El proyecto contaba 40 y la pagina corria el doble
                # de lo pedido: se saltaba justo lo que el modelo buscaba.
                escala = (foco.user32.GetDpiForWindow(foco.user32.GetForegroundWindow()) or 96) / 96
                eventos.SCROLL_PX_PER_LINE = 100 * escala * frame.width / (frame.display.width_pt if frame.display else frame.width)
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
            web = foco.programa_delante() in abrir.WEB
            enlace = simple and web and (Cerebro.actual.bajo[1] or {}).get("role") == "link"
            habia = await asyncio.to_thread(lo_que_hay, x, y) if enlace else None
            if simple and not repetido and not self.held.keys and not self.held.button:
                pedido = self.clock.now()
                if await asyncio.to_thread(foco.pulsar, x, y):
                    print("  pulsado sin raton", flush=True)
                    # las miniaturas de YouTube dicen que si y no hacen nada: entonces, con el raton. En un enlace, repetir no hace daño
                    if not enlace or await asyncio.to_thread(cambia, habia, x, y):
                        Cerebro.actual.pulsado(cmd)
                        self._sin_raton = (x, y)
                        res = brazo.ExecResult(cmd)
                        res.posted_t, res.injected = pedido, True
                        return res
                    print("  y no hizo nada: con el raton", flush=True)
            if self._vuelta is None:
                self._vuelta = cursor_position()
            antes = await asyncio.to_thread(trozo_de_pantalla, x, y) if v == "scroll" else None
            if v == "drag" or self.held.button:
                raton_en_uso.set()  # solo aqui estorba que muevas el tuyo: un clic lleva su sitio incluido
            try:
                with ui.apartada():
                    res = await super().execute(cmd, frame)
                    await asyncio.sleep(0.05)
                    if antes is not None:
                        if await asyncio.to_thread(ya_quieta, x, y) == antes:  # sin esto, repetia la misma rueda diez pasos
                            Cerebro.actual.feedback.append(f"{cmd.as_written}: nothing moved there. It is already at that end, still loading, or something in front "
                                                           "covers it (press escape). If you need to move it, try another way: press pagedown, or click the page first.")
                    if enlace:
                        await asyncio.to_thread(cambia, habia, x, y)
                if v in ("click", "double"):
                    Cerebro.actual.pulsado(cmd)
                if v == "drag":
                    ui.puntero_a(*m.to_global(a["x2"], a["y2"]))
            finally:
                if v != "move" and not self.held.button:  # señalar algo abre menus: ahi se queda
                    self.devolver()
            return res

        async def _copiar(self, cmd, frame):
            """El texto que hay dentro de la caja, al portapapeles."""
            ui.poner("trabaja", que_hago("copy"), "Parar")
            a, m, res = cmd.args, Mapping.for_frame(frame), brazo.ExecResult(cmd)
            caja = (*m.to_global(a["x"], a["y"]), *m.to_global(a["x"] + a["w"], a["y"] + a["h"]))
            await asyncio.sleep(ui.puntero_a((caja[0] + caja[2]) / 2, (caja[1] + caja[3]) / 2))
            try:
                texto, previo, trozos = await asyncio.to_thread(copiar.de_zona, foco.user32.GetForegroundWindow(), caja)
                if texto:
                    copiar.poner(texto)
            except OSError as exc:
                texto = ""
                print(f"  copiar: {exc}", flush=True)
            res.posted_t, res.injected = self.clock.now(), True
            if texto:
                def en_captura(z):  # de la pantalla a la captura que ve el modelo: x, y, ancho, alto
                    ex, ey = m.shot_w / m.width_pt, m.shot_h / m.height_pt
                    return round((z[0] - m.origin_x) * ex), round((z[1] - m.origin_y) * ey), round((z[2] - z[0]) * ex), round((z[3] - z[1]) * ey)

                Cerebro.actual.copiado(texto, frame, (a["x"], a["y"], a["w"], a["h"]), previo, [(en_captura(z), t) for z, t in trozos])
            else:
                Cerebro.actual.corta(f"{cmd.as_written}: there is no text I can read in that box, so nothing was copied. Check the box, or select the text with the mouse and press ctrl+c.")
            return res

        async def _ctrl_c(self, cmd, frame):
            """Si no habia nada seleccionado no copia nada, y sin decirlo el modelo pegaba lo que hubiera de antes."""
            antes = copiar.numero()
            res = await super().execute(cmd, frame)
            for _ in range(12):
                if copiar.numero() != antes:
                    try:
                        Cerebro.actual.copiado(copiar.leer())
                    except OSError:
                        Cerebro.actual.copiado("")
                    return res
                await asyncio.sleep(0.05)
            Cerebro.actual.corta(f"{cmd.as_written} copied nothing: no text was selected. Use copy X Y W H around the text.")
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

    brazo.Executor, brazo.plan_events = Brazo, con_pausas
    return Brazo

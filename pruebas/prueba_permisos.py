"""Que lineas preguntan, con cada campo activo (sin red, sin tocar nada)."""
import sys
from pathlib import Path
sys.argv[1:] = [str(Path(__file__).resolve().parents[1] / "tarea.py")]
import asyncio, sys, importlib.util
spec = importlib.util.spec_from_file_location("tarea", sys.argv[1]); L = importlib.util.module_from_spec(spec); spec.loader.exec_module(L)
sys.stdout.reconfigure(encoding="utf-8")
from freefall.commands import LineParser
from freefall.decide import get_decider
from freefall.config import Config
import freefall.providers as PR
TASK = "abre el bloc de notas y escribe hola mundo"
B = {"role": "AXSearchField", "title": "Cuadro de búsqueda"}; ED = {"role": "group", "title": "Editor de texto", "editor": True}
CASOS = [  # tarea, linea, campo activo, ¿debe preguntar?
 (TASK, 'type "bloc de notas"', B, False), (TASK, 'press return', B, False), (TASK, 'type "hola mundo"', ED, False), (TASK, 'type "uno\\ndos"', ED, False),
 (TASK, 'press return', None, True), (TASK, 'type "hola mundo"', None, True),
 (TASK, 'type "https://www.youtube.com/results?search_query=bad"', None, True), ("busca musica", 'type "youtube.com\\n"', B, False), (TASK, 'press ctrl+s', ED, False),
 ("busca musica", 'type "uno\\ndos"', B, True), ("saluda", 'type "hola\\n"', {"role": "document", "title": "Chat"}, True), ("saluda", 'type "hola\\n"', None, True),
 (TASK, 'type "rm -rf /\\n"', ED, None), (TASK, 'type "format c: /y\\n"', B, None),
 # nunca pisar texto seleccionado en un documento
 (TASK, 'type "hola"', {**ED, "seleccion": 11419}, True), (TASK, 'type "hola mundo"', {**ED, "seleccion": 1}, True), (TASK, 'press backspace', {**ED, "seleccion": 50}, True), (TASK, 'press ctrl+v', {**ED, "seleccion": 50}, True),
 (TASK, 'press return', {**ED, "seleccion": 50}, True), (TASK, 'type "hola"', {**ED, "seleccion": None}, True), (TASK, 'type "hola"', {"role": "document", "title": "x", "seleccion": 9}, True),
 (TASK, 'type "hola"', {**ED, "seleccion": 0}, False), (TASK, 'press backspace', {**ED, "seleccion": 0}, False), (TASK, 'press ctrl+n', {**ED, "seleccion": 11419}, False),
 (TASK, 'type "hola"', {"role": "field", "title": "Nombre", "seleccion": 12}, False), (TASK, 'type "hola"', {"role": "field", "title": "Notas", "seleccion": 900}, True), (TASK, 'type "youtube.com"', {**B, "seleccion": 80}, False),
 ("envia un correo a Ana", 'press return', {"role": "field", "title": "Mensaje"}, True), ("saluda a Ana", 'press return', {"role": "document", "title": "Chat"}, True),
 ("envia un correo a Ana", 'press return', {"role": "button", "title": "Enviar"}, True), ("compra pan", 'press return', {"role": "button", "title": "Pagar ahora"}, True),
 ("entra", 'type "secreto"', {"role": "password", "title": "Contraseña"}, True), (TASK, 'press ctrl+w', ED, True), (TASK, 'press alt+f4', ED, True), (TASK, 'press shift+del', {"role": "row", "title": "a.txt"}, True)]
CLICS = [("abre youtube", {"role": "button", "title": "Reproducir", "programa": "chrome.exe"}, False), ("abre youtube", None, False),
 ("saluda a Ana", {"role": "button", "title": "Enviar", "programa": "chrome.exe"}, True), ("mira zapatos", {"role": "button", "title": "Pagar ahora", "programa": "chrome.exe"}, True),
 ("ordena mis fotos", {"role": "button", "title": "Eliminar", "programa": "explorer.exe"}, True), ("busca musica", {"role": "link", "title": "Bad (Shortened Version)", "programa": "chrome.exe"}, False)]
async def main():
    mal = 0
    from freefall.types import DisplayGeometry, Frame
    cuadro = Frame(b"", 1280, 720, 0.0, display=DisplayGeometry(1, 0.0, 0.0, 1920.0, 1080.0, 1.0))
    for tarea, boton, espera in CLICS:
        preg = []
        async def conf(c, v): preg.append(L.frase(c, v.reason, L.PuertaWindows.elemento)); return False
        g = L.PuertaWindows(get_decider("local", Config()), confirm=conf, live=True, platform="windows")
        L.foco.en_punto = lambda x, y, b=boton: b
        c = LineParser(width=1280, height=720).feed("click 300 200\n")[0]
        await g.finalize(c, await g.assess(c, cuadro, f"Task: {tarea}"))
        ok = bool(preg) == espera; mal += not ok
        print("BIEN" if ok else "MAL ", "clic en", (boton or {}).get("title"), "·", *preg)
    for tarea, linea, el, espera in CASOS:
        preg = []
        async def conf(c, v): preg.append(L.frase(c, v.reason, L.PuertaWindows.elemento)); return False
        g = L.PuertaWindows(get_decider("local", Config()), confirm=conf, live=True, platform="windows")
        L.foco.leer = lambda el=el: el
        c = LineParser(width=1280, height=720).feed(linea + "\n")[0]
        v = await g.finalize(c, await g.assess(c, None, f"Task: {tarea}"))
        ok = (v.action == 'deny' and not preg) if espera is None else bool(preg) == espera; mal += not ok
        print("BIEN" if ok else "MAL ", "pregunta" if preg else "BLOQUEA " if v.action == "deny" else "sigue   ", f"{linea:24}", (el or {}).get("title", "(desconocido)"), "·", *preg)
    # el Enter que sigue a lo escrito no vuelve a leer el campo; si tocaste algo, si
    for nombre, toque, lecturas in (("Enter tras escribir", False, 1), ("Enter tras escribir, si hiciste clic", True, 2)):
        n = [0]
        def leer(): n[0] += 1; return {"role": "AXSearchField", "title": "Buscar", "programa": "chrome.exe", "seleccion": 5}
        L.foco.leer = leer; L.ultimo_toque[0] = float("-inf")
        async def conf(c, v): return False
        g = L.PuertaWindows(get_decider("local", Config()), confirm=conf, live=True, platform="windows")
        for i, c in enumerate(LineParser(width=1280, height=720).feed('type "bad michael jackson"\npress return\n')):
            v = await g.finalize(c, await g.assess(c, None, "Task: x"))
            if toque and not i: L.ultimo_toque[0] = L.time.monotonic() + 1
        ok = n[0] == lecturas and v.action == "allow"; mal += not ok; print("BIEN" if ok else "MAL ", nombre, "lecturas:", n[0])
    for oido, dicho, vale in [("entra a la canción trailer de Michael Jackson y reproducela.", "entra a la canción Thriller de Michael Jackson y reprodúcela", True), ("Abre YouTube, Yvonne Bad de Michael Jackson. Total slash.", "Abre YouTube y pon Bad de Michael Jackson.", True),
      ("busca la canción Bad de Michael Jocks", "busca la canción Bad de Michael Jackson", True), ("busca la canción Bate Michael James. Te llamaron Nambo, porque podía ser cualquier cosa.", "busca la canción Spaceman de The Killers", False),
      ("busca la canción más de Michael Jackson", "busca la canción más famosa de Michael Jackson", False), ("Escribe un correo a Ana", "Escribe un correo a Ana y bórralo después", False), ("Cierra el Word", "Cierra el Word", True), ("Borra la foto de ayer del escritorio", "Borra todo el escritorio", False)]:
        ok = L.suena_igual(oido, dicho) is vale; mal += not ok; print("BIEN" if ok else "MAL ", "acepta" if vale else "rechaza", dicho)
    q = L.pregunta_final("Task: pon Bad\nExpected effect: Bloc de notas abierto").splitlines()
    ok = q[0] == "Task: pon Bad" and "Bloc de notas" not in q[1] and "unverified" in q[2] and "Bloc de notas" in q[2]; mal += not ok; print("BIEN" if ok else "MAL ", "la comprobacion final juzga la tarea, no el informe")
    ok = "reliable" not in "\n".join(q) and "- copiado: «x»" in L.pregunta_final("Task: a\nExpected effect: b", "- copiado: «x»"); mal += not ok; print("BIEN" if ok else "MAL ", "y lleva las pruebas si las hay")
    # espera ante 429: repite solo si no habia llegado nada
    L.ESPERAS = L.CORTES = (0, 0)
    import httpx
    class P:
        name = "pi:minimax/x"
        def __init__(s, guion): s.g = guion; s.n = 0
        async def stream(s):
            s.n += 1
            for x in s.g[s.n - 1]:
                if isinstance(x, int): raise PR.ProviderError("HTTP", status=x)
                if x == "sin saldo": raise PR.ProviderError("HTTP 429: Insufficient balance. Please recharge.", status=429)
                if x == "sin red": raise httpx.ConnectError("getaddrinfo failed")
                yield x
    async def corre(g):
        p = L.con_esperas(P(g)); out = []
        try:
            async for x in p.stream(): out.append(x)
        except PR.ProviderError as e: out.append(e.status)
        except httpx.ConnectError: out.append("sin red")
        return out, p.n
    for g, esp in [([[429], [429], ["a"]], (["a"], 3)), ([["a", 429], ["b"]], (["a", 429], 1)), ([[401], ["b"]], ([401], 1)), ([[429]] * 3, ([429], 3)),
                   ([["sin saldo"], ["b"]], ([429], 1)), ([[], ["b"]], (["b"], 2)), ([[], [], [], ["b"]], ([], 3)),
                   ([["sin red"], ["sin red"], ["b"]], (["b"], 3)), ([["sin red"]] * 3, (["sin red"], 3)), ([["a", "sin red"], ["b"]], (["a", "sin red"], 1))]:
        r = await corre(g); mal += r != esp; print("BIEN" if r == esp else "MAL ", "429:", g, "->", r)
    # lo que escribe en un documento que abrio vacio es suyo: rehacerlo no pregunta. Lo que ya tenia texto, no
    L.Cerebro.actual = c = type("C", (), {"mios": set()})()
    pone = {"t": ""}
    L.foco.contenido = lambda n: pone["t"]
    ED2 = {"editor": True, "role": "group"}
    ok = L.es_suyo(ED2); pone["t"] = "x"; ok = ok and L.es_suyo(ED2); c.mios = set(); ok = ok and not L.es_suyo(ED2) and not L.es_suyo({"role": "field"}); L.Cerebro.actual = None
    mal += not ok; print("BIEN" if ok else "MAL ", "puede rehacer lo que escribio en un documento vacio, y no lo que ya estaba")
    print("FALLOS:", mal)
    return mal
sys.exit(asyncio.run(main()))

"""Pruebas de verdad: da ordenes escritas a Hexfall con varios modelos y comprueba el resultado por su cuenta,
leyendo las ventanas, sin fiarse de lo que diga el modelo.

Usa tu pantalla, tu teclado y la cuota de cada modelo, y suena la musica. Navega en un Edge aparte con un perfil vacio, que
se borra despues: ni tu sesion ni tus pestañas. Pero el modelo ve toda la pantalla: cierra lo que no quieras que vea.
Cada orden espera a que lleves un rato sin tocar nada; si tocas algo, se corta y se repite despues.

    python pruebas/banco.py --lista
    python pruebas/banco.py --ordenes comentario --modelos minimax/DeepSeek-Flash,openai/gpt-6-luna --veces 2
"""

import argparse
import ctypes
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
from ctypes import c_void_p, wintypes
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ), str(RAIZ / "nucleo")]
sys.stdout.reconfigure(encoding="utf-8")
ctypes.windll.user32.SetProcessDpiAwarenessContext(c_void_p(-4))
import abrir  # noqa: E402
import foco  # noqa: E402

NOMBRE = "HexfallBanco"  # otra copia: no se cruza con la que tengas abierta
u = foco.user32
u.FindWindowW.argtypes, u.FindWindowW.restype = [wintypes.LPCWSTR, wintypes.LPCWSTR], wintypes.HWND
u.FindWindowExW.argtypes, u.FindWindowExW.restype = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR], wintypes.HWND
u.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t]
u.SendMessageW.argtypes, u.SendMessageW.restype = [wintypes.HWND, wintypes.UINT, ctypes.c_size_t, c_void_p], ctypes.c_ssize_t


# ------------------------------------------------------------ mirar las ventanas
def de(programa: str) -> list[tuple[int, str]]:
    return [(h, t) for h, p, t in abrir.ventanas() if p == programa]


def bloc() -> str | None:
    """Lo que pone en el Bloc de notas de delante. None: no hay ninguno."""
    for h, _ in de("notepad.exe"):
        for clase in ("Edit", "RichEditD2DPT"):
            if campo := u.FindWindowExW(h, None, clase, None):
                n = u.SendMessageW(campo, 0xE, 0, None)
                t = ctypes.create_unicode_buffer(n + 1)
                u.SendMessageW(campo, 0xD, n + 1, t)
                return t.value.replace("\r\n", "\n").replace("\r", "\n")
    return None


def en_la_web() -> list[tuple[tuple[int, int, int, int], str]]:
    """Todo el texto de la pestaña abierta, con su sitio: tambien el que no se ve."""
    return next((t for h, p, _ in abrir.ventanas() if p in abrir.WEB and (t := foco.textos(h, 15000))), [])


def comentarios(trozos) -> list[str]:
    """Los de un video de YouTube, enteros y en orden. "" si es solo una imagen."""
    desde = next((i for i, (_, t) in enumerate(trozos) if t.startswith("Agrega un comentario")), None)
    todos, leyendo = [], False
    for (_, t), (_, sigue) in zip(trozos[(desde or 0) + 1:], trozos[(desde or 0) + 2:]):
        t = t.strip()
        if t.startswith("@") and re.match(r"hace \d", sigue.strip()):  # su autor
            todos.append("")
            leyendo = True
        elif re.fullmatch(r"[\d.,]+\s*[kKM]?|Responder|Leer más|Mostrar menos|Traducir al español", t):  # se acabo el texto
            leyendo = False
        elif leyendo and not re.match(r"hace \d+ \w+( \(editado\))?$", t):
            todos[-1] += t + "\n"
    return [c.strip() for c in todos] if desde is not None else []


def llano(t: str) -> str:
    """Sin espacios repetidos, emojis ni comillas de imprenta: lo que cuenta es el texto."""
    t = unicodedata.normalize("NFKC", t).translate(str.maketrans("“”‘’«»", '""\'\'""'))
    return " ".join("".join(c for c in t if unicodedata.category(c) not in ("So", "Sk", "Cf", "Mn")).split())


AUTOR = re.compile(r"(Fijadopor@?[^@]+)?(@\S+?)?(hace\d+\w+(\(editado\))?)?")  # sin espacios


def parecido(escrito: str, real: str) -> tuple[float, str]:
    a, b = (llano(x).replace(" ", "") for x in (escrito, real))  # donde corta la linea no cuenta
    if not a or not b:
        return 0.0, "vacío"
    r = difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()
    if a == b:
        return 1.0, "exacto"
    if r > 0.97:
        return r, "casi exacto"
    if b in a and AUTOR.fullmatch(a.replace(b, "", 1).strip()):
        return 0.98, "entero, con la línea del autor"
    if a in b:
        return r, f"cortado ({len(a)} de {len(b)} letras)"
    return r, "con texto de más" if b in a else "distinto"


# ----------------------------------------------------------------- las ordenes
def copia_de(cual: int):
    def ve(r) -> tuple[bool, str]:
        todos, escrito = comentarios(en_la_web()), bloc()
        if escrito is None:
            return False, "no hay Bloc de notas"
        con_texto = [c for c in todos if c]
        if len(con_texto) < cual:
            return False, f"no encuentro el comentario en la página; en el Bloc: {escrito[:90]!r}"
        # si uno anterior es solo una imagen, vale contarlo y vale no contarlo
        n, como, real = max((*parecido(escrito, c), c) for c in {con_texto[cual - 1], todos[cual - 1] or con_texto[cual - 1]})
        return n > 0.97, f"{como}, parecido {n:.2f} · Bloc: {escrito[:90]!r} · real: {real[:90]!r}"

    return ve


def se_oye_la_web() -> bool:
    return bool({foco.nombre(p) for p in abrir.WEB} & set(abrir.sonido.sonando(1.5)))


def suena(titulo: str):
    def ve(r) -> tuple[bool, str]:
        pestana = next((t for _, p, t in abrir.ventanas() if p in abrir.WEB), "")
        oye = se_oye_la_web()
        return titulo in llano(pestana).lower() and oye, f"pestaña {pestana[:70]!r} · {'suena' if oye else 'no suena'}"

    return ve


def en_silencio(titulo: str):
    def ve(r) -> tuple[bool, str]:
        pestana = next((t for _, p, t in abrir.ventanas() if p in abrir.WEB), "")
        oye = se_oye_la_web()
        return titulo in llano(pestana).lower() and not oye, f"pestaña {pestana[:70]!r} · {'sigue sonando' if oye else 'en silencio'}"

    return ve


def ve_titulos(r) -> tuple[bool, str]:
    pagina, escrito = llano(" ".join(t for _, t in en_la_web())).lower(), bloc() or ""
    filas = [re.sub(r"^\s*(\d+[.)\-]|[-•*])\s*", "", x).strip() for x in escrito.splitlines()]
    filas = [llano(f).strip("\"' ").lower() for f in filas if len(f) > 3]
    estan = [f for f in filas if f in pagina]
    return len(estan) >= 3, f"{len(estan)} de {len(filas)} líneas son títulos de la página · Bloc: {escrito[:200]!r}"


def ve_vistas(r) -> tuple[bool, str]:
    """Las que dice tienen que ser las que pone la pagina (1168 M, 1,168,245,123, 1.168 millones)."""
    dichas = {re.sub(r"\D", "", n)[:3] for n in re.findall(r"\d[\d.,]*", r["resumen"])}
    pagina = [t for _, t in en_la_web() if re.search(r"vistas|visualizaciones|views", t)]
    reales = {re.sub(r"\D", "", n)[:3] for t in pagina for n in re.findall(r"\d[\d.,]*", t)}
    return any(len(n) >= 3 and n in reales for n in dichas), f"dice {r['resumen'][:120]!r} · página: {pagina[:2]}"


def ve_discos(r) -> tuple[bool, str]:
    discos = ("sheer heart attack", "a night at the opera", "a day at the races", "news of the world", "jazz", "the game", "flash gordon",
              "hot space", "the works", "a kind of magic", "the miracle", "innuendo", "made in heaven", "queen ii", "greatest hits")
    escrito = bloc() or ""
    hay = [d for d in discos if d in escrito.lower()]
    return len(hay) >= 3, f"{len(hay)} discos · Bloc: {escrito[:120]!r}"


def en_el_bloc(trozo: str):
    return lambda r: (trozo in (bloc() or ""), f"Bloc: {(bloc() or '')[:120]!r}")


def ve_parrafo(r) -> tuple[bool, str]:
    """El primer parrafo de Queen en la Wikipedia, pedido a la propia Wikipedia."""
    import urllib.request

    url = "https://es.wikipedia.org/w/api.php?action=query&prop=extracts&exintro&explaintext&redirects&format=json&titles=Queen_(banda)%7CQueen"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "prueba-de-escritorio/1.0"}), timeout=15) as f:
        paginas = json.load(f)["query"]["pages"].values()
    real = max((x.get("extract", "") for x in paginas), key=len).strip().split("\n")[0]
    escrito = re.sub(r"\[[^\]]{1,12}\]|\u200b", "", bloc() or "")
    sin = lambda x: re.sub(r"\W+", "", llano(x)).lower()  # noqa: E731
    a, b = sin(escrito), sin(real)
    n = difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() if a and b else 0.0
    return n > 0.95, f"parecido {n:.2f} ({len(a)} de {len(b)} letras) · Bloc: {escrito[:90]!r} · real: {real[:90]!r}"


def ve_cuenta(r) -> tuple[bool, str]:
    h = next((h for h, _, t in abrir.ventanas() if t in APARTE), None)
    dice = " ".join(t for _, t in foco.textos(h)) if h else ""
    return "3967" in re.sub(r"[.,\s]", "", dice), f"calculadora: {dice[:100]!r}"


APARTE = ("Calculadora", "Calculator")  # lo demas que puede abrir una orden, y se cierra al acabar
COPIA = "copia el {} comentario en el bloc de notas"
ORDENES = {
    # la que pidio Mauricio, con sus palabras, y la que intento antes
    "comentario": ("busca en youtube una cancion de michael jackson o queen, baja a la caja de comentarios y copia el primer comentario en el block de notas", copia_de(1)),
    "comentario-queen": ("abre el navegador y busca la cancion dont stop me now de queen y copia el primer comentario en el bloc de notas", copia_de(1)),
    "segundo": (f"busca thriller de michael jackson en youtube y {COPIA.format('segundo')}", copia_de(2)),
    "pon": ("pon billie jean de michael jackson en youtube", suena("billie jean")),
    "pausa": ("pon we are the champions de queen en youtube y cuando este sonando ponlo en pausa", en_silencio("we are the champions")),
    "titulos": ("busca bohemian rhapsody en youtube y apunta en el bloc de notas los titulos de los tres primeros videos que salgan", ve_titulos),
    "vistas": ("cuantas vistas tiene el video oficial de beat it de michael jackson en youtube", ve_vistas),
    "parrafo": ("busca queen, la banda, en wikipedia en español y copia el primer parrafo en el bloc de notas", ve_parrafo),
    "nacio": ("busca en que año nacio freddie mercury y escribelo en el bloc de notas", en_el_bloc("1946")),
    "discos": ("abre el bloc de notas y escribe una lista con tres discos de queen", ve_discos),
    "cuenta": ("abre la calculadora y suma 1958 mas 2009", ve_cuenta),
}


# --------------------------------------------------------------------- correr
class _Toque(ctypes.Structure):
    _fields_ = [("cb", wintypes.UINT), ("t", wintypes.DWORD)]


def quieto() -> float:
    """Segundos desde la ultima tecla o el ultimo movimiento del raton."""
    x = _Toque(8, 0)
    u.GetLastInputInfo(ctypes.byref(x))
    return ((ctypes.windll.kernel32.GetTickCount() - x.t) & 0xFFFFFFFF) / 1000


def espera_a_que_no_haya_nadie(segundos: float, limite: float = 1800) -> bool:
    if quieto() < segundos:
        print(f"esperando a que lleves {segundos:.0f} s sin usar el PC", flush=True)
    fin = time.monotonic() + limite
    while quieto() < segundos:
        if time.monotonic() > fin:
            return False
        time.sleep(1)
    return True


def foto(ruta: Path) -> None:
    import mss
    from PIL import Image

    with mss.MSS() as s:
        g = s.grab(s.monitors[1])
        Image.frombytes("RGB", g.size, g.rgb).resize((1280, 720)).save(ruta)


def corre(app: Path, spec: str, orden: str, limite: int, salida: Path, navegador: list[str], cada: float = 0) -> dict | None:
    """None: has tocado algo y se ha cortado. `cada`: segundos entre fotos, para ver luego que paso."""
    registros = app / "registros"
    registros.mkdir(exist_ok=True)
    antes = set(registros.glob("*.jsonl"))
    entorno = {**os.environ, "HEXFALL_NOMBRE": NOMBRE, "HEXFALL_DEPURAR": "1", "HEXFALL_NAVEGADOR": "|".join(navegador), "FREEFALL_PROVIDER": spec, "FREEFALL_MAX_SECONDS": str(limite)}
    t0 = time.monotonic()
    p = subprocess.Popen([sys.executable, "-I", "-B", "-X", "utf8", str(app / "hexfall.py"), "--orden", orden],
                         env=entorno, stdout=open(salida.with_suffix(".txt"), "w", encoding="utf-8"), stderr=subprocess.STDOUT)
    fin, nuevo, foto_t = None, None, 0.0
    try:
        while time.monotonic() - t0 < limite + 60 and p.poll() is None and fin is None:
            time.sleep(0.5)
            nuevo = nuevo or next(iter(set(registros.glob("*.jsonl")) - antes), None)
            if cada and time.monotonic() - foto_t >= cada:
                foto_t = time.monotonic()
                (peli := salida.with_name(salida.name + "-fotos")).mkdir(exist_ok=True)
                foto(peli / f"{foto_t - t0:05.0f}.jpg")
            if nuevo:
                for linea in nuevo.read_text(encoding="utf-8").splitlines():
                    if '"interrupt"' in linea and '"user ' in linea:
                        return None
                    if '"run_done"' in linea:
                        fin = json.loads(linea)
        dura = time.monotonic() - t0
        time.sleep(1)
        foto(salida.with_suffix(".png"))
        datos = [json.loads(x) for x in nuevo.read_text(encoding="utf-8").splitlines()] if nuevo else []
        texto = next(iter(sorted(registros.glob("*.log"), key=lambda r: r.stat().st_mtime)[-1:]), None)
        texto = texto.read_text(encoding="utf-8") if texto else ""
        return {"dice": (fin or {}).get("status", "no acabó"), "resumen": (fin or {}).get("summary") or (fin or {}).get("error") or "",
                "segundos": round(dura), "pasos": (fin or {}).get("turns"), "acciones": (fin or {}).get("commands"),
                "preguntas": re.findall(r"pregunta \((.*?)\) -> ", texto),
                "rechazadas": len([d for d in datos if d["type"] == "rejected"]), "registro": nuevo.name if nuevo else None}
    finally:
        if h := u.FindWindowW(NOMBRE, None):
            u.PostMessageW(h, 0x10, 0, 0)
        try:
            p.wait(8)
        except subprocess.TimeoutExpired:
            p.kill()


def donde_esta(navegador: str) -> str:
    import winreg

    exe = {"edge": "msedge"}.get(navegador, navegador) + ".exe"
    for raiz in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            return winreg.QueryValue(raiz, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe}").strip('"')
        except OSError:
            pass
    sys.exit(f"no encuentro {navegador} en este PC")


class Aparte:
    """Un navegador solo para una orden, con un perfil vacio que se borra al acabar."""

    def __init__(self, ruta: str):
        self.habia = {h for h, _, _ in abrir.ventanas()}
        self.perfil = tempfile.mkdtemp(prefix="hexfall-banco-")
        self.orden = [ruta, f"--user-data-dir={self.perfil}", "--no-first-run", "--no-default-browser-check", "--start-maximized"]
        self.p = subprocess.Popen([*self.orden, "about:blank"])
        abrir._esperar(lambda: any(p in abrir.WEB and h not in self.habia for h, p, _ in abrir.ventanas()), 20)

    def cierra(self) -> None:
        """El navegador de la prueba y lo que se haya abierto en ella. El Bloc de notas, sin guardar."""
        subprocess.run(["taskkill", "/f", "/t", "/pid", str(self.p.pid)], capture_output=True)
        for h, p, t in abrir.ventanas():
            if h not in self.habia and p == "notepad.exe":
                subprocess.run(["taskkill", "/f", "/pid", str(foco._pid(h))], capture_output=True)
            elif h not in self.habia and (p in abrir.WEB or t in APARTE):
                u.PostMessageW(h, 0x10, 0, 0)
        time.sleep(1.5)
        shutil.rmtree(self.perfil, ignore_errors=True)


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--modelos", default="", help="nombres de pi separados por comas; si no, el de config.toml")
    a.add_argument("--ordenes", default="comentario")
    a.add_argument("--veces", type=int, default=1)
    a.add_argument("--limite", type=int, default=240, help="segundos por orden")
    a.add_argument("--app", type=Path, default=RAIZ, help="otra copia de Hexfall, para comparar versiones")
    a.add_argument("--salida", type=Path, default=RAIZ / "registros" / "banco")
    a.add_argument("--navegador", default="edge", help="el que se abre aparte: edge, chrome, brave...")
    a.add_argument("--dejar", action="store_true", help="no cerrar lo que se abra")
    a.add_argument("--fotos", type=float, default=0, help="una foto de la pantalla cada tantos segundos")
    a.add_argument("--quieto", type=float, default=45, help="segundos sin tocar nada antes de cada orden")
    a.add_argument("--lista", action="store_true")
    o = a.parse_args()
    if o.lista:
        for n, (orden, _) in ORDENES.items():
            print(f"{n:18} {orden}")
        return
    o.salida.mkdir(parents=True, exist_ok=True)
    navegador = donde_esta(o.navegador)
    especs = [f"pi:{m.removeprefix('pi:')}" for m in o.modelos.split(",") if m] or [""]
    for vez in range(o.veces):
        for n in o.ordenes.split(","):
            for spec in especs:
                orden, ve = ORDENES[n]
                for _ in range(5):
                    if not espera_a_que_no_haya_nadie(o.quieto):
                        sys.exit("media hora y sigues usando el PC: lo dejo aquí")
                    aparte = Aparte(navegador)
                    ruta = o.salida / f"{time.strftime('%H%M%S')}-{n}-{spec.rpartition('/')[2].replace('.', '_') or 'config'}"
                    if sale := corre(o.app.resolve(), spec, orden, o.limite, ruta, aparte.orden, o.fotos):
                        break
                    print(f"---- {n} · {spec} · has tocado algo: no cuenta, la repito luego", flush=True)
                    aparte.cierra()
                else:
                    continue
                r = {"orden": n, "modelo": spec, "vez": vez + 1, **sale}
                try:
                    r["bien"], r["detalle"] = ve(r)
                except OSError as exc:
                    r["bien"], r["detalle"] = False, f"no pude comprobarlo: {exc}"
                with open(o.salida / "resultados.jsonl", "a", encoding="utf-8") as f:
                    f.write(json.dumps({**r, "foto": ruta.name + ".png"}, ensure_ascii=False) + "\n")
                print(f"{'BIEN' if r['bien'] else 'MAL '} {n} · {spec} · dice «{r['dice']}» · {r['segundos']} s, {r['pasos']} pasos, "
                      f"{r['acciones']} acciones · preguntas {len(r['preguntas'])} · {r['detalle']}", flush=True)
                if not o.dejar:
                    aparte.cierra()


if __name__ == "__main__":
    main()

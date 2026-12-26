"""Encontrar la app por su nombre y con que se abre cada cosa. No abre nada."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import abrir

APPS = ["Bloc de notas", "Notepad++", "Google Chrome", "Microsoft Edge", "Calculadora", "Word", "WordPad", "Excel", "Configuración",
        "Visual Studio Code", "Visual Studio Installer", "Spotify", "Paint", "Paint 3D", "Explorador de archivos", "WhatsApp"]
mal = 0


def ve(nombre, ok, *mas):
    global mal
    mal += not ok
    print("BIEN" if ok else "MAL ", nombre, *mas)


for pide, espera in [("bloc de notas", "Bloc de notas"), ("Chrome", "Google Chrome"), ("chrome.exe", "Google Chrome"), ("CALCULADORA", "Calculadora"),
                     ("word", "Word"), ("configuracion", "Configuración"), ("Visual Studio Code", "Visual Studio Code"), ("paint", "Paint"), ("Edge", "Microsoft Edge"),
                     ("explorador", "Explorador de archivos"), ("la app Spotify", "Spotify"), ("Photoshop", None), ("notas raras", None)]:
    ve(f"{pide!r} ->", (r := abrir._elegir(pide, APPS)) == espera, r)
ordenes = []
abrir._lanzar = lambda *a: ordenes.append(a)
abrir._traer = lambda h: True
abrir._esperar = lambda f, s=0: True
abrir.foco.ruta_programa = lambda pid: r"C:\\Chrome\\chrome.exe"
abrir.ventanas = lambda: [(1, "claude.exe", "Claude"), (2, "chrome.exe", "Correo"), (3, "notepad.exe", "x")]
ve("una pagina, en el navegador que ya usas", abrir.abrir("https://youtube.com/a") == "" and ordenes[-1][1] == "https://youtube.com/a" and "chrome" in ordenes[-1][0])
n = len(ordenes)
ve("una app abierta se trae, no se abre otra", abrir.abrir("Bloc de notas") == "" and len(ordenes) == n)
abrir._listas.set()
abrir._apps["Calculadora"] = "Calc!App"
ve("una app cerrada se abre desde Inicio", abrir.abrir("calculadora") == "" and ordenes[-1] == ("explorer.exe", "shell:AppsFolder\\\\Calc!App".replace("\\\\", "\\")), ordenes[-1])
ve("una de Windows que no sale en Inicio", abrir.abrir("explorador de archivos") == "" and ordenes[-1][0].lower().endswith("explorer.exe") and len(ordenes[-1]) == 1, ordenes[-1])
ve("si no la encuentra, manda mirar el cajon de apps", "press win" in abrir.abrir("Photoshop") and "Photoshop" in abrir.abrir("Photoshop"))
abrir.u.GetForegroundWindow = lambda: 1
abrir.sonido.sonando = lambda: ["Chrome"]
ve("dice que app suena", abrir.situacion().endswith("Sound playing right now: Chrome."))
ve("dice que hay delante", abrir.situacion().startswith('Window in front, where your keys go: Claude ("Claude")') and "Chrome, Bloc de notas" in abrir.situacion(), abrir.situacion())
abrir.ventanas = lambda: [(1, "claude.exe", "Claude"), (2, "msedge.exe", "YouTube")]
for pide, orden, espera in [("Chrome", "busca thriller en youtube", "Edge"), ("Google Chrome", "abre el navegador y busca bad", "Edge"), ("el navegador", "abre el navegador", "Edge"),
                            ("Chrome", "abre chrome y busca bad", "Chrome"), ("Bloc de notas", "copialo en el bloc de notas", "Bloc de notas")]:
    ve(f"{pide!r} en «{orden}» ->", (r := abrir.cual(pide, orden)) == espera, r)
abiertas, traidas = [(1, "claude.exe", "Claude")], []
abrir.ventanas = lambda: list(abiertas)
abrir._traer = lambda h: not traidas.append(h)
abrir.os.startfile = lambda que: abiertas.append((9, "chrome.exe", "Nueva pestaña"))
espera_pagina, abrir.esperar_pagina = abrir.esperar_pagina, lambda *a: None
ve("con el navegador cerrado, lo abre y lo trae delante", abrir.abrir("https://youtube.com/a") == "" and traidas == [9], traidas)
abrir.esperar_pagina = espera_pagina
va = iter([1.0, 1.0, 0.87, 0.74, 0.71, 0.71])
abrir._liso = lambda h: next(va)
abrir.esperar_pagina(1)
ve("espera a que la pagina se pinte y se quede quieta", next(va, "agotada") == "agotada")
abrir._liso = lambda h: 1.0
desde = time.monotonic()
abrir.esperar_pagina(1, 0.6)
ve("pero no para siempre", 0.5 < time.monotonic() - desde < 1.5)
sys.exit(mal)

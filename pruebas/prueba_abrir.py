"""Encontrar la app por su nombre y con que se abre cada cosa. No abre nada."""
import sys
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
sys.exit(mal)

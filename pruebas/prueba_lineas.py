"""Como se lee lo que escriben los modelos de verdad, con sus manias. Casi todas salen de registros reales."""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "nucleo"), str(RAIZ)]
sys.stdout.reconfigure(encoding="utf-8")
from freefall.commands import Rejected
from lineas import Lineas

mal = 0


def lee(texto):
    p = Lineas(width=1280, height=720)
    return ["NO: " + c.reason if isinstance(c, Rejected) else c.raw for c in p.feed(texto + "\n") + p.flush()]


def ve(nombre, texto, espera):
    global mal
    sale = lee(texto)
    ok = sale == espera
    mal += not ok
    print("BIEN" if ok else "MAL ", nombre, "" if ok else f"\n     sale   {sale}\n     espera {espera}")


ve("lo normal no cambia", 'open "https://a.com/b?q=don\'t+stop"\nclick 10 20 left\npress ctrl+shift+t\ntype "uno; click 3 4 \\"dos\\""\nscroll 1 2 0 -300\ndone "Listo; ya está"',
   ['open "https://a.com/b?q=don\'t+stop"', "click 10 20 left", "press ctrl+shift+t", 'type "uno; click 3 4 \\"dos\\""', "scroll 1 2 0 -300", 'done "Listo; ya está"'])
ve("un texto con etiquetas se escribe tal cual", 'type "<b>hola</b>"\ntype "a </think> b"', ['type "<b>hola</b>"', 'type "a </think> b"'])
ve("comillas dentro de las comillas", 'done "He puesto "Bad" en YouTube"', ['done "He puesto "Bad" en YouTube"'])
ve("DeepSeek: su formato pegado al final", "wait 1500</｜DSML｜ parameter>\n</｜DSML｜ invoke>\n</｜DSML｜ calls>", ["wait 1500"])
ve("DeepSeek: y al principio", '<｜DSML｜ calls>\n<｜DSML｜ invoke name="run">\n<｜DSML｜ parameter name="lines" string="true">click 400 300', ["click 400 300"])
ve("MiniMax: piensa en voz alta y la orden va detras", "]<]minimax[>[<tool_call>\n\n<mm:think>El comentario parece cortado.\nclick 1 1\nPlan: abrir Chrome.</mm:think>click 671 19\ninspect 100 150 800 400",
   ["click 671 19", "inspect 100 150 800 400"])
ve("lo pensado en una sola linea", "<think>abro Chrome: click 1 1</think>click 2 2\n<thinking>\nclick 3 3\n</thinking>\nclick 4 4", ["click 2 2", "click 4 4"])
ve("si no acaba de pensar, se le dice", "<think>\nclick 1 1", ["NO: the reply ended inside this thinking block, so nothing after it ran. Keep the thinking short, close it with </think>, then write the command lines"])
ve("GLM: marcas de caja", "<|begin_of_box|>click 640 300<|end_of_box|>", ["click 640 300"])
ve("Luna: dos ordenes sin salto de linea", 'note "Alfa"click 91 71 left\ndone "Se pulsó"  ж', ['note "Alfa"', "click 91 71 left", 'done "Se pulsó"'])
ve("varias en una linea con punto y coma", "scroll 640 400 0 300; wait 500; press ctrl+c", ["scroll 640 400 0 300", "wait 500", "press ctrl+c"])
ve("triple clic, con cualquier nombre", "triple 428 268\ntriple_click 1 2", ["click 428 268 x3", "click 1 2 x3"])
ve("clic con el numero suelto", "click 90 70 left 1\nclick 90 70 left 3", ["click 90 70 left x1", "click 90 70 left x3"])
ve("teclas separadas por espacios", "press ctrl c\npress ctrl + v\npress ctrl+a, ctrl+c\npress tab tab return\npress win\npress \"alt+f\"", ["press ctrl+c", "press ctrl+v", "press ctrl+a", "press ctrl+c", "press tab", "press tab", "press return", "press win", "press alt+f"])
ve("pegar y Enter por su nombre", "paste\nenter", ["press ctrl+v", "press return"])
ve("esperar en segundos", "wait 2\npress tab\nwait 1.5\npress tab\nwait 800", ["wait 2000", "press tab", "wait 1500", "press tab", "wait 800"])
ve("rueda con una sola distancia", "scroll 640 400 500", ["scroll 640 400 0 500"])
ve("Luna: abrir lo mismo tres veces y esperar en cadena", 'open "https://a.com"\nwait 5000\nwait 5000\nopen "https://a.com"\nwait 3000\nopen "Bloc de notas"\nwait 500',
   ['open "https://a.com"', "wait 5000", 'open "Bloc de notas"', "wait 500"])
ve("un verbo que no existe se rechaza, no se calla", 'select 10 20 30 40\nzoom(1, 2)', ["NO: there is no command 'select'; use only the ones listed", "NO: there is no command 'zoom'; use only the ones listed"])
ve("la prosa sigue siendo prosa", "Voy a abrir Chrome.\nthe comment is below\nok", [])
sys.exit(mal)

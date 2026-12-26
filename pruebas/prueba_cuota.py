"""Lo que se ensena de la cuota, con respuestas de MiniMax inventadas a partir de la real del 24/12. Sin internet."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cuota

mal = 0
AHORA = time.mktime((2026, 12, 24, 20, 54, 0, 0, 0, -1))
EN = lambda horas: (AHORA + horas * 3600) * 1000  # noqa: E731


def datos(cinco="0%", semana="2%", total="100%", estados=(1, 1), fin5=3.1, fin7=70.1):
    return {"model_remains": [
        {"model_name": "video", "current_interval_status": 3, "current_weekly_status": 3},
        {"model_name": "general", "end_time": EN(fin5), "weekly_end_time": EN(fin7),
         "current_interval_used_percent": cinco, "current_interval_total_percent": total, "current_interval_status": estados[0],
         "current_weekly_used_percent": semana, "current_weekly_total_percent": "100%", "current_weekly_status": estados[1]}]}


def ve(nombre, sale, espera):
    global mal
    mal += sale != espera
    print("BIEN" if sale == espera else "MAL ", nombre, sale)


FLASH = "MiniMax-M3.1-Flash"
ve("la respuesta real", cuota.resumen(datos(), FLASH, AHORA), (98, "MiniMax: te queda el 98 % hasta el domingo"))
ve("manda el limite que antes se acaba", cuota.resumen(datos("60%"), FLASH, AHORA), (40, "MiniMax: te queda el 40 % hasta las 0:00"))
ve("M4 no gasta del de 5 horas", cuota.resumen(datos("60%"), "MiniMax-M4", AHORA), (98, "MiniMax: te queda el 98 % hasta el domingo"))
ve("agotado", cuota.resumen(datos("100%", estados=(2, 1)), FLASH, AHORA), (0, "MiniMax: sin cuota hasta las 0:00"))
ve("con mas del 100 %", cuota.resumen(datos("75%", total="150%"), FLASH, AHORA), (50, "MiniMax: te queda el 50 % hasta las 0:00"))
ve("sin limite no dice nada", cuota.resumen(datos(estados=(3, 3)), FLASH, AHORA), None)
ve("mismo dia de la semana que viene", cuota.resumen(datos(fin7=167), FLASH, AHORA), (98, "MiniMax: te queda el 98 % hasta el próximo jueves"))
for raro in ({}, {"model_remains": []}, {"model_remains": None}, {"base_resp": {"status_code": 1016}}, {"model_remains": [{"model_name": "general"}]}):
    ve("si MiniMax contesta otra cosa, nada", cuota.resumen(raro, FLASH, AHORA), None)
sys.exit(mal)

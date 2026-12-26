"""Cuanto queda del plan de MiniMax. Se lo pregunta a MiniMax: no gasta plan ni manda nada tuyo.
Formato: platform.minimax.io/docs/m-plan/usage-rules"""

import time

import httpx

URL = "https://api.minimax.io/backend/account/token_plan/remains_percent"
SOLO_SEMANA = ("minimax-m4", "deepseek")  # estos modelos no gastan de la ventana de 5 horas
DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


def leer(clave: str) -> dict:
    r = httpx.get(URL, headers={"Authorization": f"Bearer {clave}"}, timeout=10)
    r.raise_for_status()
    return r.json()


def _numero(v) -> float:
    return float(str(v).rstrip("% "))


def _cuando(ms: float, ahora: float) -> str:
    t, hoy = time.localtime(ms / 1000), time.localtime(ahora)
    if t[:3] == hoy[:3] or ms / 1000 - ahora < 12 * 3600:
        return f"hasta {'la' if t.tm_hour == 1 else 'las'} {t.tm_hour}:{t.tm_min:02}"
    return f"hasta el {'próximo ' if t.tm_wday == hoy.tm_wday else ''}{DIAS[t.tm_wday]}"


def resumen(datos: dict, modelo: str = "", ahora: float | None = None) -> tuple[int, str] | None:
    """(tanto por ciento que queda, frase) del limite que antes se acaba. None: no lo dice."""
    ahora = time.time() if ahora is None else ahora
    try:
        plan = next(m for m in datos["model_remains"] if m["model_name"] == "general")
        limites = [("current_weekly", "weekly_end_time")]
        if not modelo.lower().startswith(SOLO_SEMANA):
            limites.append(("current_interval", "end_time"))
        quedan = []
        for cual, fin in limites:
            estado = plan[f"{cual}_status"]
            if estado == 3:  # sin limite
                continue
            total, usado = _numero(plan[f"{cual}_total_percent"]), _numero(plan[f"{cual}_used_percent"])
            queda = 0 if estado == 2 else max(0, min(100, round(100 * (total - usado) / total)))
            quedan.append((queda, plan[fin]))
        if not quedan:
            return None
        # Si empatan, el que mas tarda en renovarse.
        queda, fin = min(quedan, key=lambda q: (q[0], -q[1]))
        cuando = _cuando(fin, ahora)
    except (StopIteration, KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError, OSError):
        return None
    return queda, f"MiniMax: te queda el {queda} % {cuando}" if queda else f"MiniMax: sin cuota {cuando}"

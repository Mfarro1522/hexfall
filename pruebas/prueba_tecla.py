"""Logica de la tecla, con Hex y teclado simulados (no graba)."""
import sys
from pathlib import Path
sys.argv[1:] = [str(Path(__file__).resolve().parents[1] / "")]
import sys, time, threading, queue, types; sys.path.insert(0, sys.argv[1]); sys.stdout.reconfigure(encoding="utf-8")
import voz
real = voz.hex_
E = {}; OC = threading.Event(); RES = queue.Queue()
voz._pulsada = lambda vk: E.get('t0', 9e9) <= time.monotonic() < E.get('t1', 0)
voz.vigilar(0xA3, OC, lambda t, e: RES.put((t, e)))
def caso(nombre, pulsado_s, otra_en=None, salida=("abre youtube\n", 0), ocupado=False, espera=None):
    llamadas, res, t0 = [], RES, time.monotonic() + 0.1
    voz.hex_ = lambda *a, espera_s=20: (llamadas.append(" ".join(a)), types.SimpleNamespace(returncode=salida[1] if "stop" in a else 0, stdout=salida[0] if "stop" in a else "", stderr=""))[1]
    voz._otra = lambda vk: otra_en is not None and time.monotonic() >= t0 + otra_en
    OC.set() if ocupado else OC.clear(); E.update(t0=t0, t1=t0 + pulsado_s); time.sleep(pulsado_s + 0.35)
    r = res.get_nowait() if not res.empty() else None
    ok = (r, llamadas) == espera; print("BIEN" if ok else "MAL ", nombre, r, llamadas); return ok
S, P = "dictation start", "dictation stop --print"
ok = [caso("pulsacion breve", .5, espera=(None, [S, "dictation cancel"])), caso("mantener y soltar", 1.0, espera=(("abre youtube", None), [S, P])), caso("toque corto", .08, espera=(None, [])),
      caso("atajo Ctrl+C", .3, otra_en=0.05, espera=(None, [])), caso("otra tecla grabando", .6, otra_en=.35, espera=(None, [S, "dictation cancel"])),
      caso("silencio", 1.0, salida=("", 4), espera=((None, "No te he oido. Mantén la tecla mientras hablas."), [S, P])), caso("ya trabajando", .4, ocupado=True, espera=(None, []))]
print("FALLOS", ok.count(False))
sys.exit(ok.count(False))

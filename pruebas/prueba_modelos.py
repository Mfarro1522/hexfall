"""Que se le manda a cada empresa y con que clave, con un Pi Agent de mentira. Sin internet."""
import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "nucleo"), str(RAIZ)]
sys.stdout.reconfigure(encoding="utf-8")
import modelos as M
from freefall.providers import ProviderError
from freefall.types import Frame, Message

mal = 0


def ve(nombre, sale, espera=True):
    global mal
    ok = sale == espera
    mal += not ok
    print("BIEN" if ok else "MAL ", nombre, "" if ok else f"\n     sale   {sale}\n     espera {espera}")


def falla(hacer):
    try:
        hacer()
    except M.SinModelo as exc:
        return str(exc)


def modelo(cual, api, url, **mas):
    return {"id": cual, "name": cual, "api": api, "baseUrl": url, "input": ["text", "image"], "type": "chat", **mas}


M.PI = Path(tempfile.mkdtemp())
BAJO_ALTO = {"low": "low", "medium": None, "high": "high", "max": "max"}
(M.PI / "models-store.json").write_text(json.dumps({
    "minimax": {"models": [modelo("MiniMax-M3.1-Flash", "anthropic-messages", "https://api.minimax.io/anthropic"),
                           modelo("DeepSeek-Flash", "anthropic-messages", "https://api.minimax.io/anthropic", thinkingLevelMap=BAJO_ALTO)]},
    "zai": {"models": [modelo("glm-5.3-flash", "openai-completions", "https://api.z.ai/x/v4", thinkingLevelMap=BAJO_ALTO, compat={"thinkingFormat": "zai"}),
                       modelo("glm-5.3", "openai-completions", "https://api.z.ai/x/v4", name="GLM-5.3", input=["text"])]},
    "openai": {"models": [modelo("gpt-6-luna", "openai-decisions", "https://api.openai.com/v1", type="classifier"),
                          modelo("gpt-6-luna", "openai-responses", "https://api.openai.com/v1")]},
}), encoding="utf-8")


def claves(caduca_min=60):
    (M.PI / "auth.json").write_text(json.dumps({
        "minimax": {"type": "api_key", "key": "clave-mm"}, "zai": {"type": "api_key", "key": "clave-zai"},
        "openai": {"type": "oauth", "access": "sesion", "refresh": "r", "expires": (time.time() + caduca_min * 60) * 1000}}), encoding="utf-8")


claves()
visto = {}


async def sse(url, *, headers, payload, timing=None, base_url="", model_spec=""):
    visto.update(url=url, clave=headers.get("x-api-key") or headers["authorization" if "authorization" in headers else "Authorization"], cuerpo=payload)
    for ev in guion:
        yield ev


M.sse_json = M.anthropic.sse_json = sse
import freefall.providers.openai_compatible as C
C.sse_json = sse
FOTO = Frame(jpeg=b"x", width=10, height=10, t=0)


ultimo = []


def pide(spec, esfuerzo="low", dice=(), ordenes=False):
    global guion
    guion = dice
    visto.clear()

    async def corre():
        p, sale = M.crear(spec, esfuerzo), ""
        p.ordenes = ordenes
        ultimo[:] = [p]
        async for t in p.stream([Message("system", "S"), Message("user", "U")], images=[FOTO], max_tokens=2000):
            sale += t
        return sale

    return asyncio.run(corre())


ANT = [{"type": "content_block_delta", "delta": {"type": "text_delta", "text": "hola"}}, {"type": "message_stop"}]
ve("MiniMax contesta", pide("pi:minimax/MiniMax-M3.1-Flash", dice=ANT), "hola")
ve("  en su direccion y con su clave", (visto["url"], visto["clave"]), ("https://api.minimax.io/anthropic/v1/messages", "clave-mm"))
ve("  razona poco al decidir", visto["cuerpo"].get("output_config"), {"effort": "low"})
pide("pi:minimax/DeepSeek-Flash", "medium", ANT)
ve("  y si no tiene ese nivel, el siguiente", visto["cuerpo"].get("output_config"), {"effort": "high"})
marca = M.a_fondo.set(True)
pide("pi:minimax/MiniMax-M3.1-Flash", dice=ANT)
M.a_fondo.reset(marca)
ve("  a fondo al comprobar el final", "output_config" in visto["cuerpo"], False)
ve("Z.ai contesta", pide("pi:zai/glm-5.3-flash", dice=[{"choices": [{"delta": {"content": "hola"}}]}]), "hola")
ve("  con su clave y su forma de razonar", (visto["clave"], visto["cuerpo"]["thinking"], visto["cuerpo"]["reasoning_effort"]), ("Bearer clave-zai", {"type": "enabled"}, "low"))
RESP = [{"type": "response.output_text.delta", "delta": "hola"}, {"type": "response.completed", "response": {"usage": {}}}]
ve("OpenAI contesta con la sesion de ChatGPT", pide("pi:openai/gpt-6-luna", dice=RESP), "hola")
ve("  sin lo que esa sesion rechaza", (visto["clave"], {"max_output_tokens", "temperature"} & set(visto["cuerpo"]), visto["cuerpo"]["reasoning"]), ("Bearer sesion", set(), {"effort": "low"}))
ve("  la captura va dentro", any(p.get("type") == "input_image" for p in visto["cuerpo"]["input"][-1]["content"]))
try:
    ve("  si se corta, es un fallo", pide("pi:openai/gpt-6-luna", dice=RESP[:1]), None)
except ProviderError:
    ve("  si se corta, es un fallo", True)

ve("  al comprobar o arreglar lo dictado contesta con texto", "tools" in visto["cuerpo"], False)
FASES = [{"type": "response.output_item.added", "output_index": 0, "item": {"type": "message", "phase": "commentary"}},
         {"type": "response.output_text.delta", "output_index": 0, "delta": "voy a mirar"},
         {"type": "response.output_item.added", "output_index": 1, "item": {"type": "message", "phase": "final_answer"}},
         {"type": "response.output_text.delta", "output_index": 1, "delta": "hola"}, RESP[1]]
ve("  sin lo que piensa en voz alta", pide("pi:openai/gpt-6-luna", dice=FASES), "hola")
ve("  salvo que no diga nada mas", pide("pi:openai/gpt-6-luna", dice=[*FASES[:2], RESP[1]]), "voy a mirar")
trozos = ['{"plan":"abrir [\\"lines\\"] y ya","li', 'nes":["cli', 'ck 1 2","type \\"a, \\\\\\"b\\\\\\"', '\\"","wa', 'it 500"]}']
HERR = [{"type": "response.function_call_arguments.delta", "output_index": 0, "delta": x} for x in trozos] + [RESP[1]]
ve("  las ordenes, con una herramienta y linea a linea", pide("pi:openai/gpt-6-luna", dice=HERR, ordenes=True), 'click 1 2\ntype "a, \\"b\\""\nwait 500\n')
ve("  con una frase de plan, que recuerda en el paso siguiente", ultimo[0].plan, 'abrir ["lines"] y ya')
ve("  que es la unica que tiene y tiene que usar", ([h["name"] for h in visto["cuerpo"]["tools"]], visto["cuerpo"]["tool_choice"]), (["run"], "required"))

ve("un modelo que no ve imagenes no vale", falla(lambda: M.ficha("pi:zai/glm-5.3")), "GLM-5.3 no ve imágenes: elige otro modelo")
ve("uno que pi no tiene, tampoco", falla(lambda: M.ficha("pi:zai/glm-9")), "Pi Agent no tiene el modelo zai/glm-9")
ve("sin clave lo dice", falla(lambda: M.clave("nadie")), "No encuentro la clave de Nadie en Pi Agent")
pedidos = []
M.shutil.which = lambda n: "pi.cmd"
M.subprocess.run = lambda orden, **k: (pedidos.append(orden[1:]), type("R", (), {"returncode": 0, "stdout": "nueva\n"}))[1]
ve("una sesion vigente se usa tal cual", (M.clave("openai"), pedidos), ("sesion", []))
claves(caduca_min=5)
ve("a punto de caducar, la renueva pi", (M.clave("openai"), pedidos), ("nueva", [["auth", "print-bearer-token", "--provider", "openai", "--min-expiry", "16m"]]))
M.subprocess.run = lambda orden, **k: type("R", (), {"returncode": 1, "stdout": ""})
ve("y si no puede, lo dice", falla(lambda: M.clave("openai")), "La sesión de OpenAI ha caducado: vuelve a entrar en Pi Agent")
ve("sin saldo no es ir deprisa", M.explicar("HTTP 429 from api.z.ai: Insufficient balance or no resource package. Please recharge. (1113)", "pi:zai/glm-5.3-flash"), "Tu cuenta de Z.ai no tiene saldo: recárgala o elige otro modelo")
ve("al limite", M.explicar("HTTP 429 from api.minimax.io: rate limit", "pi:minimax/x"), "MiniMax tiene tu plan al límite: prueba en un rato")
ve("sin conexion", M.explicar("ConnectError", "pi:openai/x"), "No llego a OpenAI: revisa tu conexión")
ve("otro fallo no se atribuye a la empresa", M.explicar("boom", "pi:openai/x"), "")
sys.exit(mal)

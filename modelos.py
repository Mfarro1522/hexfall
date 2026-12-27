"""Los modelos de Pi Agent: con que formato, direccion y clave se habla con cada uno.

En config.toml van con el nombre que usa pi: "pi:minimax/DeepSeek-Flash", "pi:zai/glm-5.3-flash",
"pi:openai/gpt-6-luna". Vale cualquiera de su catalogo que vea imagenes. Las claves son las de pi y solo
estan en memoria: ni en el entorno (lo heredarian las apps que se abren) ni en los registros.
"""

import contextvars
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

import freefall.providers.anthropic as anthropic
import freefall.providers.openai_responses as responses
from freefall.providers._http import sse_json
from freefall.providers.base import ProviderError, StreamTiming
from freefall.providers.openai_compatible import OpenAICompatibleProvider

PI = Path.home() / ".pi" / "agent"
EMPRESAS = {"minimax": "MiniMax", "zai": "Z.ai", "openai": "OpenAI"}
# Por si pi aun no ha bajado su catalogo: lo minimo para hablar con cada uno.
DE_FABRICA = {"minimax": ("anthropic-messages", "https://api.minimax.io/anthropic"),
              "zai": ("openai-completions", "https://api.z.ai/api/coding/paas/v4"),
              "openai": ("openai-responses", "https://api.openai.com/v1")}
NIVELES = ("low", "medium", "high", "xhigh", "max")
a_fondo = contextvars.ContextVar("a_fondo", default=False)  # comprobar el final si razona todo lo que quiera


class SinModelo(ValueError):
    """Pi no tiene ese modelo o su clave. El texto es para ti."""


def partes(spec: str) -> tuple[str, str]:
    """"pi:zai/glm-5.3-flash" -> ("zai", "glm-5.3-flash")."""
    quien, _, cual = spec.removeprefix("pi:").partition("/")
    return quien, cual


def empresa(spec: str) -> str:
    """Quien recibe las capturas, para decirlo en la barra."""
    quien = partes(spec)[0]
    return EMPRESAS.get(quien, quien.capitalize())


def ficha(spec: str) -> dict:
    """Lo que pi sabe del modelo: formato, direccion, niveles de razonamiento y si ve imagenes."""
    quien, cual = partes(spec)
    try:
        lista = json.loads((PI / "models-store.json").read_text(encoding="utf-8-sig"))[quien]["models"]
    except (OSError, ValueError, KeyError):
        lista = []
    f = next((m for m in lista if m.get("id", "").lower() == cual.lower() and m.get("type", "chat") == "chat"), None)
    if f is None:
        if quien not in DE_FABRICA or lista:
            raise SinModelo(f"Pi Agent no tiene el modelo {quien}/{cual}")
        f = dict(zip(("api", "baseUrl"), DE_FABRICA[quien]), id=cual)
    if "image" not in f.get("input", ["image"]):
        raise SinModelo(f"{f.get('name', cual)} no ve imágenes: elige otro modelo")
    return f


def clave(quien: str) -> str:
    """La de pi. Una sesion iniciada caduca: entonces la renueva pi, que es de quien es."""
    try:
        c = json.loads((PI / "auth.json").read_text(encoding="utf-8-sig"))[quien]
        if c["type"] == "api_key":
            return c["key"]
        if c["expires"] / 1000 - time.time() > 16 * 60:  # lo que puede durar una tarea
            return c["access"]
    except (OSError, ValueError, KeyError, TypeError):
        raise SinModelo(f"No encuentro la clave de {empresa(quien)} en Pi Agent") from None
    pi = shutil.which("pi.cmd") or shutil.which("pi")
    try:
        r = subprocess.run([pi or "pi", "auth", "print-bearer-token", "--provider", quien, "--min-expiry", "16m"],
                           capture_output=True, text=True, timeout=30, creationflags=0x08000000)
    except (OSError, subprocess.TimeoutExpired):
        r = None
    if r is None or r.returncode or not r.stdout.strip():
        raise SinModelo(f"La sesión de {empresa(quien)} ha caducado: vuelve a entrar en Pi Agent")
    return r.stdout.strip()


SIN_SALDO = ("balance", "recharge", "resource package", "billing")
SIN_PLAN = ("usage limit", "usage_limit", "quota")


def agotado(error: str) -> bool:
    """Un 429 que no se pasa esperando un poco: no hay saldo o se acabo el plan."""
    return any(p in error.lower() for p in SIN_SALDO + SIN_PLAN)


def explicar(error: str, spec: str) -> str:
    """Un fallo del servidor, dicho para ti. "" si no es cosa suya."""
    quien = empresa(spec)
    if "429" in error:
        if any(p in error.lower() for p in SIN_SALDO):
            return f"Tu cuenta de {quien} no tiene saldo: recárgala o elige otro modelo"
        return f"{quien} tiene tu plan al límite: prueba en un rato"
    if any(p in error for p in ("ConnectError", "connection", "Timeout")):
        return f"No llego a {quien}: revisa tu conexión"
    if any(p in error for p in ("401", "403", "API key")):
        return f"{quien} no acepta la clave: revísala en Pi Agent"
    return ""


def nivel(f: dict, pedido: str) -> str:
    """El razonamiento pedido o, si el modelo no lo tiene, el siguiente que si. "" = el de fabrica."""
    if not pedido or a_fondo.get():
        return ""
    mapa = f.get("thinkingLevelMap") or {}
    for n in NIVELES[NIVELES.index(pedido) if pedido in NIVELES else 0:]:
        if mapa.get(n, n):
            return mapa.get(n, n)
    return ""


# ------------------------------------------------------------ los tres formatos
class _DePi:
    """Lo comun. `f` es la ficha de pi y `esfuerzo`, el reasoning_effort de config.toml."""

    plan = ""  # lo que penso hacer, si el formato lo pide: es su memoria para el paso siguiente

    def preparar(self, spec: str, f: dict, esfuerzo: str):
        self.name, self.f, self.esfuerzo = spec, f, esfuerzo
        return self


class Mensajes(_DePi, anthropic.AnthropicProvider):
    """El de Anthropic, que es el que habla MiniMax."""

    def stream(self, messages, *, images=(), tools=(), max_tokens=800):
        _nivel.set(nivel(self.f, self.esfuerzo))
        return super().stream(messages, images=images, tools=tools, max_tokens=max_tokens)


class Completions(_DePi, OpenAICompatibleProvider):
    """El de OpenAI de antes, que hablan Z.ai y casi todos los demas."""

    def payload(self, messages, images, max_tokens):
        p = super().payload(messages, images, max_tokens)
        if (self.f.get("compat") or {}).get("thinkingFormat") == "zai":
            p["thinking"] = {"type": "enabled"}
        if n := nivel(self.f, self.esfuerzo):
            p["reasoning_effort"] = n
        return p


CORRE = {"type": "function", "name": "run", "description": "Runs your command lines on the user's computer.", "strict": True,
         "parameters": {"type": "object", "additionalProperties": False, "required": ["plan", "lines"], "properties": {
             # Sin una frase de plan, Luna contesta sin pensar nada: pulsaba a ciegas. Cuesta medio segundo por paso
             "plan": {"type": "string", "description": "One short sentence: what this screen shows of the Task, what is still missing and the next step."},
             "lines": {"type": "array", "items": {"type": "string"}, "description": "One command per item, exactly as listed in the instructions."}}}}


class _Lista:
    """Las cadenas de {"plan": "...", "lines": ["...", "..."]} segun se van cerrando."""

    def __init__(self):
        self.json, self.i = "", 0

    def plan(self) -> str:
        try:
            return str(json.loads(self.json, strict=False).get("plan", ""))[:300]
        except ValueError:
            return ""

    def mas(self, trozo: str):
        self.json += trozo
        if not self.i and (m := re.search(r'"lines"\s*:\s*\[', self.json)):
            self.i = m.end()
        while self.i and (m := _CADENA.search(self.json, self.i)):
            self.i = m.end()
            yield json.loads(m[0], strict=False) + "\n"


_CADENA = re.compile(r'"(?:[^"\\]|\\.)*"', re.S)


class Responses(_DePi, responses.OpenAIResponses):
    """El de OpenAI de ahora. Con la sesion de ChatGPT no admite limite de tokens."""

    ordenes = False  # las ordenes las pide con una herramienta: escritas como texto, Luna las repetia, las mezclaba con prosa o no mandaba nada

    async def stream(self, messages, *, images=(), tools=(), max_tokens=800):
        self.timing = StreamTiming()
        cuerpo = {"model": self.model, "input": responses.inputs(messages, images), "stream": True, "store": False}
        if self.ordenes:
            cuerpo |= {"tools": [CORRE], "tool_choice": "required", "parallel_tool_calls": False}
        lista, comentarios, dicho, aparte = _Lista(), set(), False, ""
        if n := nivel(self.f, self.esfuerzo):
            cuerpo["reasoning"] = {"effort": n}
        if self.api_key.startswith("sk-"):
            cuerpo["max_output_tokens"] = max_tokens
        async for ev in sse_json(f"{self.base_url}/responses", headers={"Authorization": f"Bearer {self.api_key}"},
                                 payload=cuerpo, timing=self.timing, base_url=self.base_url, model_spec=self.name):
            tipo = ev.get("type")
            if tipo == "response.output_item.added" and ev["item"].get("phase") == "commentary":
                comentarios.add(ev.get("output_index"))
            elif tipo == "response.function_call_arguments.delta":
                self.timing.mark_token()
                for linea in lista.mas(ev["delta"]):
                    yield linea
            elif tipo == "response.output_text.delta" and ev.get("output_index") in comentarios:
                aparte += ev["delta"]  # piensa en voz alta: solo vale si luego no contesta nada
            elif tipo == "response.output_text.delta":
                self.timing.mark_token()
                dicho = True
                yield ev["delta"]
            elif tipo == "response.completed":
                self.plan = lista.plan()
                if aparte.strip() and not dicho and not self.ordenes:
                    yield aparte
                uso = ev["response"].get("usage") or {}
                self.timing.input_tokens, self.timing.output_tokens = uso.get("input_tokens"), uso.get("output_tokens")
                self.timing.mark_done()
                return
            elif tipo == "response.incomplete":
                self.timing.truncated = True
                self.timing.mark_done()
                return
            elif tipo in ("error", "response.failed"):
                raise ProviderError(f"{self.name}: {tipo}{responses._event_reason(ev)}")
        raise ProviderError(f"{self.name}: la respuesta se cortó")


_nivel = contextvars.ContextVar("nivel", default="")
_build_payload = anthropic.build_payload


def _con_esfuerzo(*a) -> dict:
    """El adaptador de Anthropic no tiene donde poner el razonamiento. Sin el, MiniMax piensa
    hasta 15 s para contestar una linea."""
    n = _nivel.get()
    return {**_build_payload(*a), **({"output_config": {"effort": n}} if n else {})}


anthropic.build_payload = _con_esfuerzo


def crear(spec: str, esfuerzo: str = ""):
    """El modelo de pi listo para usar, como los del proyecto."""
    f = ficha(spec)
    k, url = clave(partes(spec)[0]), f["baseUrl"].rstrip("/")
    if f["api"] == "anthropic-messages":
        p = Mensajes(f["id"], k, url.removesuffix("/v1") + "/v1")
    elif f["api"] == "openai-completions":
        p = Completions(f["id"], k, url)
    elif f["api"] == "openai-responses":
        p = Responses(f["id"], api_key=k, base_url=url)
    else:
        raise SinModelo(f"Hexfall no sabe hablar con {f['id']} ({f['api']})")
    return p.preparar(spec, f, esfuerzo)

"""Lo que escribe el modelo, limpio, antes de leerlo como ordenes.

Cada modelo ensucia a su manera: etiquetas de su formato interno, su razonamiento en voz alta, dos ordenes
pegadas, un verbo que no existe. Freefall se saltaba esas lineas sin decir nada y hacia las siguientes, que
contaban con ellas: sin el clic que selecciona, Ctrl+C no copia y Ctrl+V pega lo de antes.
"""

import re

from freefall.act.keys import MODIFIERS, normalize_key
from freefall.commands import STRING_VERBS, VERB_ALIASES, VERBS, LineParser, Rejected

_PIENSA = re.compile(r"\s*<(?:\w+:)?(?:think|thinking|thought|reasoning)>")
_PENSADO = re.compile(r"</(?:\w+:)?(?:think|thinking|thought|reasoning)>")
# <tool_call>, </invoke>, <|begin_of_box|>, </｜DSML｜ parameter>, ]<]minimax[>[
_ETIQUETA = r"(?:</?(?:[｜|][^<>｜|]*[｜|]\s*)?[A-Za-z_][\w:.\-]*(?:\s[^<>]*)?>|<[｜|][^<>]*[｜|]>|\]<\][\w.\-]*\[>\[)"
_DELANTE = re.compile(rf"^\s*(?:{_ETIQUETA}\s*)+")
_DETRAS = re.compile(rf"(?:\s*{_ETIQUETA})+\s*$")
_VERBOS = "|".join(sorted((VERBS | set(VERB_ALIASES)) - {"ink"}, key=len, reverse=True))
_CADENA = r'"(?:[^"\\]|\\.)*"'
# una orden acabada y, sin salto de linea, otra: done "..."click 1 2 · wait 500; scroll 1 2 3 4
_PEGADAS = re.compile(rf"^((?:{_VERBOS})\b(?:[^\"]*?{_CADENA}|[^\"]*?\d))\s*;?\s*(?=(?:{_VERBOS})\b\s*(?:[\"\d#-]|(?:ctrl|alt|shift|win|enter|return)\b))(.*)$")
_DESCONOCIDA = re.compile(r"^([a-z][a-z_]*)(?:\s+(?:-?\d|[\"'#]).*|\(.*\))$")
_SOLAS = {"paste": "press ctrl+v", "enter": "press return"}


def limpiar(linea: str) -> list[str]:
    """La linea como las ordenes sueltas que son."""
    s = _DELANTE.sub("", linea).strip()
    if not s.endswith('"'):
        s = _DETRAS.sub("", s)
    salen = []
    while m := _PEGADAS.match(s):
        salen.append(m[1])
        s = m[2]
    return [x for o in (*salen, s) for x in _arreglar(o)]


def _arreglar(s: str) -> list[str]:
    s = _SOLAS.get(s.lower(), s)
    verbo, _, resto = s.partition(" ")
    verbo, resto = verbo.lower(), resto.strip()
    if verbo in ("triple", "tripleclick", "triple_click"):
        return [f"click {resto} x3"]
    if verbo == "click":
        return [re.sub(r"\s+([1-3])$", r" x\1", s) if len(resto.split()) == 4 else s]
    if verbo == "scroll" and re.fullmatch(r"-?\d+[\s,]+-?\d+[\s,]+-?\d+", resto):
        x, y, d = re.split(r"[\s,]+", resto)
        return [f"scroll {x} {y} 0 {d}"]
    if verbo == "wait" and re.fullmatch(r"\d(?:\.\d+)?\s*s?", resto):
        return [f"wait {round(float(resto.rstrip('s ')) * 1000)}"]  # «wait 2» son segundos
    if VERB_ALIASES.get(verbo, verbo) == "press":
        return _teclas(resto) or [s]
    if VERB_ALIASES.get(verbo, verbo) in STRING_VERBS and resto.startswith('"') and not resto.endswith('"') and resto.count('"') > 1:
        return [f"{verbo} {resto[:resto.rindex(chr(34)) + 1]}"]  # basura tras las comillas
    return [s]


def _teclas(resto: str) -> list[str]:
    """"ctrl c" es ctrl+c; "ctrl+a, ctrl+c" y "tab tab" son varias. Freefall solo leia la primera."""
    partes = [p for p in re.split(r"[\s,]+(?:then\s+)?", re.sub(r"\s*\+\s*", "+", resto.strip("\"'"))) if p]
    if not partes or not all(normalize_key(k) for p in partes for k in p.split("+")):
        return []
    salen, mods = [], []
    for p in partes:
        if "+" not in p and normalize_key(p) in MODIFIERS:
            mods.append(p)
        else:
            salen.append("press " + "+".join((*mods, p)))
            mods = []
    return salen + ["press " + "+".join(mods)] * bool(mods)


class Lineas(LineParser):
    """Lee una respuesta entera: hay una por paso."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._abiertas, self._antes = set(), None

    def _de_mas(self, orden) -> bool:
        """Abrir otra vez lo mismo, o seguir esperando, sin haber visto nada nuevo. Luna abria tres veces la misma
        pagina y encadenaba 25 s de esperas en un solo paso."""
        if orden.verb == "open":
            if orden.args["text"] in self._abiertas:
                return True
            self._abiertas.add(orden.args["text"])
        elif orden.verb == "wait" and self._antes == "wait":
            return True
        self._antes = orden.verb
        return False

    def _line(self, linea: str) -> list:
        while self.thinking or _PIENSA.match(linea):
            fin = _PENSADO.search(linea)
            self.thinking = fin is None
            if self.thinking:
                return []  # habla solo: ahi dentro hay ordenes que luego descarta
            linea = linea[fin.end():]
        salen = []
        for orden in limpiar(linea):
            leidas = super()._line(orden)
            if not leidas and (m := _DESCONOCIDA.match(orden)) and VERB_ALIASES.get(m[1], m[1]) not in VERBS:
                self.prose.pop()
                leidas = [Rejected(raw=orden[:80], reason=f"there is no command {m[1]!r}; use only the ones listed", index=self.count)]
                self.count += 1
            salen += [x for x in leidas if isinstance(x, Rejected) or not self._de_mas(x)]
        return salen

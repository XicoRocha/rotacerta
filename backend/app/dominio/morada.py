"""US20 — morada estruturada: separar rua, porta, andar, código postal e freguesia.

A mesma casa aparece escrita de formas diferentes de dia para dia ("R. do Exemplo Nº12 1ºDto",
"Rua Exemplo, 12", "Rua do Exemplo 12, 4410-123 Canelas"). Para a reconhecer, compara-se só o
que identifica a porta: a rua normalizada, o número de porta e o código postal ou a freguesia.
O andar fica guardado para o motorista, mas não conta para dizer se é a mesma casa.
"""
import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Optional

from .geocodificacao import freguesia_na_morada, normalizar

_CP = re.compile(r"\b(\d{4})\s*-\s*(\d{3})\b")
# andar / porta / fração: "1º Dto", "2.º esq", "R/C", "rés-do-chão", "Hab. 2.1", "Bloco B", "Casa 3", "Frt"
_ANDAR = re.compile(
    r"(\b\d{1,2}\s*\.?\s*[ºª°o]?\s*(andar\s*)?(dto|drt|dt|dir|esq|frt|frente|tras|trás|e|d)\b\.?"
    r"(\s*(frt|frente|tras|trás))?"
    r"|\br\s*/\s*c\b\.?(\s*(dto|drt|dt|dir|esq|frt|frente))?"
    r"|\bres?-do-ch[aã]o\b"
    r"|\bhab\.?\s*\d+(\.\d+)?"
    r"|\bbloco\s*\w+"
    r"|\bcasa\s*\d+\w?"
    r"|\b(fra[cç][aã]o|frac\.?)\s*\w+)",
    re.IGNORECASE)
_NUMERO_PORTA = re.compile(r"\b(?:n\.?\s*[ºo°]\.?\s*)?(\d{1,5})\s*([a-zA-Z])?\b(?![\-ºª°])", re.IGNORECASE)
_ABREVIATURAS = [
    (r"^r\b\.?", "rua"), (r"^tv\b\.?|^trav\b\.?|^travess\b\.?", "travessa"), (r"^av\b\.?|^avd\b\.?", "avenida"),
    (r"^lg\b\.?", "largo"), (r"^pc\b\.?|^pç\b\.?|^praca\b", "praca"), (r"^estr\b\.?", "estrada"),
    (r"^cc\b\.?|^calc\b\.?", "calcada"), (r"^qta\b\.?", "quinta"), (r"^urb\b\.?", "urbanizacao"),
    (r"^bc\b\.?", "beco"), (r"^vl\b\.?", "viela"),
]
_PALAVRAS_VAZIAS = {"de", "do", "da", "dos", "das", "d", "e"}


@dataclass
class Morada:
    rua: str = ""
    porta: str = ""
    andar: str = ""
    codigo_postal: str = ""
    freguesia: str = ""
    texto_original: str = ""

    @property
    def rua_norm(self) -> str:
        return normalizar_rua(self.rua)

    @property
    def freguesia_norm(self) -> str:
        return normalizar(self.freguesia)

    def texto(self) -> str:
        """Morada arrumada, para mostrar e para guardar como nome do ponto."""
        linha = f"{self.rua} {self.porta}".strip()
        if self.andar:
            linha += f", {self.andar}"
        fim = " ".join(x for x in (self.codigo_postal, self.freguesia) if x)
        return f"{linha}, {fim}" if fim else linha


def normalizar_rua(rua: str) -> str:
    """'R. do Exemplo' e 'Rua Exemplo' ficam iguais: 'rua exemplo'."""
    t = normalizar(rua).replace(".", ". ").strip()
    t = " ".join(t.split())
    for padrao, por in _ABREVIATURAS:
        t = re.sub(padrao, por, t)
    t = re.sub(r"[^a-z0-9 ]", " ", t)
    return " ".join(p for p in t.split() if p not in _PALAVRAS_VAZIAS)


def analisar_morada(texto: str, freguesia: Optional[str] = None) -> Morada:
    """Separa uma morada em texto livre nos seus campos (o que não se reconhece fica na rua)."""
    original = " ".join((texto or "").split())
    resto = original
    m = Morada(texto_original=original)

    cp = _CP.search(resto)
    if cp:
        m.codigo_postal = f"{cp.group(1)}-{cp.group(2)}"
        resto = resto[:cp.start()] + resto[cp.end():]

    m.freguesia = freguesia or freguesia_na_morada(resto) or ""
    if m.freguesia:
        # tirar a freguesia (e o concelho) do fim, para não ser confundida com a rua
        for nome in (m.freguesia, "Vila Nova de Gaia", "V.N. Gaia", "VN Gaia", "Gaia"):
            resto = re.sub(r",?\s*" + re.escape(nome) + r"\s*$", "", resto.strip(" ,"), flags=re.IGNORECASE)

    andares = [a.group(0).strip(" ,") for a in _ANDAR.finditer(resto)]
    if andares:
        m.andar = " ".join(andares)
        resto = _ANDAR.sub(" ", resto)

    partes = [p.strip(" .-") for p in resto.split(",") if p.strip(" .-")]
    rua = partes[0] if partes else ""
    # número de porta: o último número da parte da rua, ou a parte seguinte se for só um número
    numeros = list(_NUMERO_PORTA.finditer(rua))
    if numeros:
        n = numeros[-1]
        m.porta = n.group(1) + (n.group(2) or "").upper()
        rua = (rua[:n.start()] + rua[n.end():])
    elif len(partes) > 1:
        n = _NUMERO_PORTA.fullmatch(partes[1].strip()) or _NUMERO_PORTA.match(partes[1].strip())
        if n:
            m.porta = n.group(1) + (n.group(2) or "").upper()
    rua = re.sub(r"\bn\.?\s*[ºo°]\.?\s*$", "", rua.strip(" ,"), flags=re.IGNORECASE)
    m.rua = " ".join(rua.split()).strip(" ,.-")
    return m


def semelhanca_rua(a: str, b: str) -> float:
    """0 a 1: quão parecidos são os nomes de duas ruas (já normalizados)."""
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()

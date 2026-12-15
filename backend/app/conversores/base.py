"""Peças comuns a todos os conversores (US21)."""
import re
from typing import Optional

from ..dominio.geocodificacao import normalizar
from ..dominio.modelos import ErroLinha

_HORA = re.compile(r"(\d{1,2}):(\d{2})")
MOBILIDADES = {"sentado": "sentado", "cadeira": "cadeira", "cadeira de rodas": "cadeira",
               "maca": "maca", "acamado": "maca", "deitado": "maca"}


class ErroImportacao(Exception):
    """Ficheiro rejeitado: cada erro indica a linha e o campo (NF05)."""

    def __init__(self, erros):
        self.erros = erros
        super().__init__("; ".join(e.texto() for e in erros))


def ler_hora(valor) -> Optional[int]:
    """'04/12/2026 09:30' ou '09:30' -> 570 (minutos desde as 00:00)."""
    m = _HORA.search(str(valor or ""))
    if not m:
        return None
    h, mi = int(m.group(1)), int(m.group(2))
    if h > 23 or mi > 59:
        return None
    return h * 60 + mi


def ler_sim(valor) -> Optional[bool]:
    if isinstance(valor, bool):
        return valor
    v = normalizar(str(valor or ""))
    if v in ("sim", "s", "yes", "1", "true"):
        return True
    if v in ("nao", "n", "no", "0", "false", ""):
        return False
    return None


def ler_mobilidade(valor) -> str:
    p = normalizar(str(valor or ""))
    if "maca" in p or "acamado" in p or "deitado" in p:
        return "maca"
    if "cadeira" in p:
        return "cadeira"
    return MOBILIDADES.get(p, "sentado")


def texto_do_ficheiro(conteudo: bytes) -> str:
    for codificacao in ("utf-8-sig", "cp1252"):
        try:
            return conteudo.decode(codificacao)
        except UnicodeDecodeError:
            continue
    raise ErroImportacao([ErroLinha(0, "ficheiro", "codificação desconhecida (use UTF-8 ou Windows-1252)")])

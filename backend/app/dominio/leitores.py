"""US01 e US02 — leitura dos ficheiros exportados pelo SGTD e pelo sistema da Decimal.

Os dois formatos têm colunas diferentes, mas ambos são convertidos para o mesmo
formato interno (ServicoImportado). Se houver uma única linha inválida, nada é
importado e cada erro indica a linha e o campo (NF05).
"""
import csv
import io
import re
from typing import Callable, Optional

from .modelos import ErroLinha, ServicoImportado
from .pseudonimizacao import pseudonimo

# Mapeamento: campo interno -> nome da coluna em cada fonte
COLUNAS = {
    "sgtd": {
        "utente": "Utente",
        "mobilidade": "Posição",
        "origem": "Origem",
        "destino": "Destino",
        "hora_ida": "D.H. Ida",
        "tem_retorno": "Retorno",
        "hora_retorno": "D.H. Retorno",
        "morada": "Embarque/Morada",
    },
    "decimal": {
        "utente": "Nome Utente",
        "mobilidade": "Mobilidade",
        "origem": "Local Recolha",
        "destino": "Local Destino",
        "hora_ida": "Hora Ida",
        "tem_retorno": "Regresso (S/N)",
        "hora_retorno": "Hora Regresso",
        "morada": "Morada Embarque",
    },
}

MOBILIDADES = {"sentado": "sentado", "cadeira": "cadeira", "cadeira de rodas": "cadeira", "maca": "maca", "acamado": "maca"}
_HORA = re.compile(r"(\d{1,2}):(\d{2})")


class ErroImportacao(Exception):
    def __init__(self, erros):
        self.erros = erros
        super().__init__("; ".join(e.texto() for e in erros))


def _texto(conteudo: bytes) -> str:
    for codificacao in ("utf-8-sig", "cp1252"):
        try:
            return conteudo.decode(codificacao)
        except UnicodeDecodeError:
            continue
    raise ErroImportacao([ErroLinha(0, "ficheiro", "codificação desconhecida (use UTF-8 ou Windows-1252)")])


def ler_hora(valor: str) -> Optional[int]:
    """'04/12/2026 09:30' ou '09:30' -> 570 (minutos desde as 00:00)."""
    m = _HORA.search(valor or "")
    if not m:
        return None
    h, mi = int(m.group(1)), int(m.group(2))
    if h > 23 or mi > 59:
        return None
    return h * 60 + mi


def _sim(valor: str) -> Optional[bool]:
    v = (valor or "").strip().lower()
    if v in ("sim", "s", "yes", "1", "true"):
        return True
    if v in ("não", "nao", "n", "no", "0", "false", ""):
        return False
    return None


def ler_listagem(conteudo: bytes, fonte: str) -> list:
    """Lê um ficheiro CSV (separador ';' ou ',') e devolve a lista de ServicoImportado."""
    if fonte not in COLUNAS:
        raise ErroImportacao([ErroLinha(0, "fonte", f"fonte desconhecida '{fonte}' (use 'sgtd' ou 'decimal')")])
    texto = _texto(conteudo)
    if not texto.strip():
        raise ErroImportacao([ErroLinha(0, "ficheiro", "o ficheiro está vazio")])
    separador = ";" if texto.splitlines()[0].count(";") >= texto.splitlines()[0].count(",") else ","
    leitor = csv.DictReader(io.StringIO(texto), delimiter=separador)
    mapa = COLUNAS[fonte]
    em_falta = [c for c in mapa.values() if c not in (leitor.fieldnames or [])]
    if em_falta:
        raise ErroImportacao([ErroLinha(1, c, "coluna em falta no cabeçalho") for c in em_falta])

    servicos, erros = [], []
    for n, linha in enumerate(leitor, start=2):
        if not any((v or "").strip() for v in linha.values()):
            continue  # linha em branco
        def campo(nome: str) -> str:
            return (linha.get(mapa[nome]) or "").strip()

        def erro(nome: str, msg: str):
            erros.append(ErroLinha(n, mapa[nome], msg))

        utente, morada = campo("utente"), campo("morada")
        origem, destino = campo("origem"), campo("destino")
        for nome, valor in (("utente", utente), ("origem", origem), ("destino", destino)):
            if not valor:
                erro(nome, "campo obrigatório vazio")
        hora_ida = ler_hora(campo("hora_ida"))
        if hora_ida is None:
            erro("hora_ida", f"hora inválida '{campo('hora_ida')}' (use HH:MM)")
        tem_retorno = _sim(campo("tem_retorno"))
        if tem_retorno is None:
            erro("tem_retorno", f"valor inválido '{campo('tem_retorno')}' (use Sim ou Não)")
        hora_retorno = ler_hora(campo("hora_retorno")) if campo("hora_retorno") else None
        if tem_retorno and hora_retorno is None:
            erro("hora_retorno", "o serviço tem retorno mas a hora de retorno está vazia ou inválida")
        mobilidade = MOBILIDADES.get(campo("mobilidade").lower(), "sentado")

        if not erros or erros[-1].linha != n:
            servicos.append(ServicoImportado(
                linha=n, utente_ref=pseudonimo(utente, morada), origem=origem, destino=destino,
                morada_embarque=morada, hora_ida=hora_ida, hora_retorno=hora_retorno,
                tem_retorno=bool(tem_retorno), mobilidade=mobilidade,
            ))
    if erros:
        raise ErroImportacao(erros)
    if not servicos:
        raise ErroImportacao([ErroLinha(0, "ficheiro", "não há serviços no ficheiro")])
    return servicos


def ler_sgtd(conteudo: bytes) -> list:
    return ler_listagem(conteudo, "sgtd")


def ler_decimal(conteudo: bytes) -> list:
    return ler_listagem(conteudo, "decimal")

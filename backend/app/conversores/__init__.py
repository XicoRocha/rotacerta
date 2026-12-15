"""US21 — conversores: transformam cada fonte no formato RotaCerta (ServicoImportado).

Para acrescentar uma fonte nova (outra exportação, uma API), basta um conversor novo aqui;
o resto da aplicação (moradas, viagens, distribuição) não muda.
"""
from dataclasses import dataclass, field

from ..dominio.modelos import ErroLinha
from .base import ErroImportacao, ler_hora
from .decimal_pdf import e_pdf, ler_listagem_pdf
from .rotacerta import e_csv_rotacerta, e_json, ler_formato_rotacerta

__all__ = ["ErroImportacao", "ler_hora", "converter", "Conversao", "FONTES"]

FONTES = {"decimal_pdf": "Listagem de Transportados da Decimal (PDF)", "rotacerta": "Formato RotaCerta (CSV/JSON)"}


@dataclass
class Conversao:
    fonte: str
    servicos: list
    data: str = None
    avisos: list = field(default_factory=list)


def converter(conteudo: bytes) -> Conversao:
    """Reconhece o formato pelo conteúdo do ficheiro e converte-o (a centralista não escolhe nada)."""
    if not conteudo or not conteudo.strip():
        raise ErroImportacao([ErroLinha(0, "ficheiro", "o ficheiro está vazio")])
    if e_pdf(conteudo):
        servicos, data, avisos = ler_listagem_pdf(conteudo)
        return Conversao("decimal_pdf", servicos, data, avisos)
    if e_json(conteudo) or e_csv_rotacerta(conteudo):
        servicos, data, avisos = ler_formato_rotacerta(conteudo)
        return Conversao("rotacerta", servicos, data, avisos)
    raise ErroImportacao([ErroLinha(0, "ficheiro",
                                    "formato não reconhecido: use o PDF da Decimal ou o formato RotaCerta "
                                    "(CSV ou JSON, ver dados_exemplo/modelo_rotacerta.csv)")])

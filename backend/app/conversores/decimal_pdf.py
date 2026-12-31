"""Conversor: "Listagem de Transportados" em PDF, tal como sai do software da Decimal -> formato RotaCerta (US21).

O PDF tem uma tabela por página, com as colunas:
Proc. | Serviço | Viatura | D.H. Ida | H. Consulta | Utente | Nº Telem. | Morada | Embarque |
Origem | Posição | Destino | Retorno | Acomp. | D.H. Retorno | Motorista

Regras observadas numa listagem real (23-11-2026, pseudonimizada na análise):
* cada linha é casa -> instituição (ida) ou instituição -> casa (regresso); o lado "casa"
  aparece como o nome da freguesia e a morada está em Embarque/Morada;
* ida: chegar até à H. Consulta; se Retorno = Sim e D.H. Retorno tiver hora, junta-se o regresso;
* regresso numa linha própria (instituição -> casa): recolher a partir da hora do D.H. Ida;
* D.H. Retorno às 00:00 = hora de regresso ainda por marcar -> não se cria o regresso e avisa-se;
* acompanhante = mais um lugar ocupado na viatura;
* a morada é separada em campos (US20): rua e porta vêm do Embarque, o código postal da Morada
  (quando é a mesma rua).

O telefone do utente nunca é guardado. O nome só fica na base de dados até ao dia seguinte ao serviço, para o
motorista reconhecer quem vai buscar; depois disso fica só o pseudónimo (US12, decisão do Sprint 3).
"""
import io
import re
from datetime import date
from typing import Optional

from ..dominio.geocodificacao import FREGUESIAS, normalizar
from ..dominio.modelos import ErroLinha, ServicoImportado
from ..dominio.morada import analisar_morada, semelhanca_rua
from ..dominio.pseudonimizacao import chave_utente, nome_para_motorista, pseudonimo
from .base import ErroImportacao, ler_hora

# nome interno -> como a coluna aparece no cabeçalho (normalizado, sem espaços)
CABECALHOS = {
    "proc": "proc.", "servico": "servico", "viatura": "viatura", "dh_ida": "d.h.ida",
    "h_consulta": "h.consulta", "utente": "utente", "morada": "morada", "embarque": "embarque",
    "origem": "origem", "posicao": "posicao", "destino": "destino", "retorno": "retorno",
    "acomp": "acomp.", "dh_retorno": "d.h.retorno", "motorista": "motorista",
}
OBRIGATORIAS = ("utente", "origem", "destino", "dh_ida", "retorno", "posicao")
_DATA = re.compile(r"Data dos Transportes:\s*(\d{2})-(\d{2})-(\d{4})")
_INSTITUICAO = re.compile(r"(^|\W)(clinica|clin|hosp|hospital|centro|lar|unidade|ass|chvng|ipo|c\.n|c\.p\.i)(\W|$)")


def _morada_estruturada(embarque: str, morada: str, freguesia: str):
    """A casa é o Embarque (onde se vai buscar o utente); se a Morada for a mesma rua, traz o código postal."""
    m = analisar_morada(embarque or morada, freguesia or None)
    if embarque and morada and not m.codigo_postal:
        residencia = analisar_morada(morada, freguesia or None)
        if residencia.codigo_postal and semelhanca_rua(m.rua_norm, residencia.rua_norm) >= 0.8:
            m.codigo_postal = residencia.codigo_postal
    return m


def e_pdf(conteudo: bytes) -> bool:
    return conteudo[:5] == b"%PDF-"


def _chave(texto: str) -> str:
    return normalizar(texto or "").replace(" ", "")


def _celula(valor) -> str:
    """Junta as linhas de uma célula; '23-11-' + '2026' volta a ser '23-11-2026'."""
    texto = ""
    for parte in (valor or "").split("\n"):
        parte = parte.strip()
        if parte:
            texto += parte if (not texto or texto.endswith("-")) else " " + parte
    return " ".join(texto.split())


def _mobilidade(posicao: str) -> str:
    p = normalizar(posicao)
    if "maca" in p or "acamado" in p or "deitado" in p:
        return "maca"
    if "cadeira" in p:
        return "cadeira"
    return "sentado"


def _e_casa(local: str, morada: str) -> bool:
    """A origem/destino é a casa do utente quando é o nome de uma freguesia (e não uma instituição)."""
    n = normalizar(local)
    if not n or _INSTITUICAO.search(n):
        return False
    if any(normalizar(f) == n for f in FREGUESIAS):
        return True
    return n in normalizar(morada)


def _sim(valor: str) -> Optional[bool]:
    v = normalizar(valor)
    if v in ("sim", "s"):
        return True
    if v in ("nao", "n", ""):
        return False
    return None


def _hora_marcada(valor: str) -> Optional[int]:
    """Hora de 'dd-mm-aaaa HH:MM'; 00:00 significa 'por marcar' e devolve None."""
    h = ler_hora(valor)
    return None if h in (None, 0) else h


def ler_listagem_pdf(conteudo: bytes):
    """Devolve (servicos, data_iso, avisos). Lança ErroImportacao com o processo e o campo em erro."""
    try:
        import pdfplumber
    except ImportError:  # pragma: no cover
        raise ErroImportacao([ErroLinha(0, "ficheiro", "falta instalar o pdfplumber (pip install -r requirements.txt)")])
    try:
        pdf = pdfplumber.open(io.BytesIO(conteudo))
    except Exception:
        raise ErroImportacao([ErroLinha(0, "ficheiro", "não foi possível abrir o PDF")])

    data_iso, linhas, colunas = None, [], None
    with pdf:
        for n_pag, pagina in enumerate(pdf.pages, start=1):
            if data_iso is None:
                m = _DATA.search(pagina.extract_text() or "")
                if m:
                    d, mth, y = (int(x) for x in m.groups())
                    data_iso = date(y, mth, d).isoformat()
            for tabela in pagina.extract_tables():
                for linha in tabela:
                    celulas = [_celula(c) for c in linha]
                    if celulas and _chave(celulas[0]).startswith("proc"):
                        cab = [_chave(c) for c in celulas]
                        colunas = {k: cab.index(v) for k, v in CABECALHOS.items() if v in cab}
                        em_falta = [CABECALHOS[k] for k in OBRIGATORIAS if k not in colunas]
                        if em_falta:
                            raise ErroImportacao([ErroLinha(0, c, "coluna em falta no cabeçalho do PDF") for c in em_falta])
                        continue
                    if colunas and any(celulas):
                        linhas.append((n_pag, celulas))

    if colunas is None:
        raise ErroImportacao([ErroLinha(0, "ficheiro",
                                        "o PDF não tem a tabela da 'Listagem de Transportados' (cabeçalho Proc. … Motorista)")])

    servicos, erros, avisos = [], [], []
    for n, (n_pag, c) in enumerate(linhas, start=1):
        def campo(nome: str) -> str:
            i = colunas.get(nome)
            return c[i] if i is not None and i < len(c) else ""

        ref = f"Proc. {campo('proc').replace(' ', '') or '?'} (pág. {n_pag})"

        def erro(nome: str, msg: str):
            erros.append(ErroLinha(n, CABECALHOS[nome], f"{ref}: {msg}"))

        utente, morada, embarque = campo("utente"), campo("morada"), campo("embarque")
        origem, destino = campo("origem"), campo("destino")
        for nome, valor in (("utente", utente), ("origem", origem), ("destino", destino)):
            if not valor:
                erro(nome, "campo obrigatório vazio")
        origem_casa, destino_casa = _e_casa(origem, morada), _e_casa(destino, morada)
        freguesia = origem if origem_casa else destino if destino_casa else ""
        casa = embarque or morada
        if freguesia and normalizar(freguesia) not in normalizar(casa):
            casa = f"{casa}, {freguesia}"
        estruturada = _morada_estruturada(embarque, morada, freguesia) if (origem_casa or destino_casa) else None

        tem_retorno = _sim(campo("retorno"))
        if tem_retorno is None:
            erro("retorno", f"valor inválido '{campo('retorno')}' (Sim ou Não)")
        hora_saida = ler_hora(campo("dh_ida"))
        hora_consulta = _hora_marcada(campo("h_consulta"))

        if not origem_casa and destino_casa:
            # regresso numa linha própria: recolher na instituição à hora do D.H. Ida
            hora_ida, hora_retorno, tem_retorno = hora_saida, None, False
        else:
            hora_ida = hora_consulta if hora_consulta is not None else hora_saida
            hora_retorno = _hora_marcada(campo("dh_retorno")) if tem_retorno else None
            if tem_retorno and hora_retorno is None:
                avisos.append(f"{ref}: regresso sem hora marcada ({campo('dh_retorno') or 'vazio'}); "
                              "a viagem de regresso não foi criada")
                tem_retorno = False
        if hora_ida is None:
            erro("dh_ida", f"hora inválida '{campo('dh_ida')}'")

        if not erros or erros[-1].linha != n:
            servicos.append(ServicoImportado(
                linha=n, utente_ref=pseudonimo(utente, morada), origem=origem, destino=destino,
                morada_embarque=casa, hora_ida=hora_ida, hora_retorno=hora_retorno,
                tem_retorno=bool(tem_retorno), mobilidade=_mobilidade(campo("posicao")),
                acompanhante=bool(_sim(campo("acomp"))), origem_e_casa=origem_casa, destino_e_casa=destino_casa,
                processo=campo("proc").replace(" ", "") or None,
                hora_recolha=hora_saida if (origem_casa and hora_saida is not None) else None,
                morada=estruturada, utente_chave=chave_utente(utente), utente_nome=nome_para_motorista(utente),
            ))
    if erros:
        raise ErroImportacao(erros)
    if not servicos:
        raise ErroImportacao([ErroLinha(0, "ficheiro", "não há serviços no PDF")])
    return servicos, data_iso, avisos

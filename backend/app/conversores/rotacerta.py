"""Conversor do formato RotaCerta (US21): o formato único de entrada, em CSV (separador ';') ou JSON.

Qualquer fonte (outra exportação da Decimal, um Excel, uma futura API) pode ser guardada neste
formato e entra sem mudar mais nada na aplicação. Colunas (ver dados_exemplo/modelo_rotacerta.csv):

  data           dia do serviço (dd/mm/aaaa ou aaaa-mm-dd)
  processo       n.º do processo (opcional)
  utente         nome do utente — pseudónimo (US12) e nome para o motorista, apagado no dia seguinte ao serviço
  rua, porta, andar, codigo_postal, freguesia   morada da casa, já separada (US20)
  origem, destino   "casa" ou o nome da instituição (hospital, clínica…)
  hora_recolha   hora marcada para ir buscar o utente (na ida, à casa; no regresso, à instituição)
  hora_consulta  hora da consulta (a entrega na ida tem de ser até esta hora)
  regresso       Sim/Não — juntar a viagem de regresso
  hora_regresso  hora a que o utente está pronto para voltar
  mobilidade     sentado | cadeira | maca
  acompanhante   Sim/Não — o acompanhante ocupa um lugar
"""
import csv
import io
import json
from datetime import date
from typing import Optional

from ..dominio.geocodificacao import normalizar
from ..dominio.modelos import ErroLinha, ServicoImportado
from ..dominio.morada import Morada
from ..dominio.pseudonimizacao import chave_utente, nome_para_motorista, pseudonimo
from .base import ErroImportacao, ler_hora, ler_mobilidade, ler_sim, texto_do_ficheiro

COLUNAS = ["data", "processo", "utente", "rua", "porta", "andar", "codigo_postal", "freguesia",
           "origem", "destino", "hora_recolha", "hora_consulta", "regresso", "hora_regresso",
           "mobilidade", "acompanhante"]
OBRIGATORIAS = ["utente", "origem", "destino"]
CASA = "casa"


def e_json(conteudo: bytes) -> bool:
    return conteudo.lstrip()[:1] in (b"{", b"[")


def e_csv_rotacerta(conteudo: bytes) -> bool:
    try:
        cabecalho = texto_do_ficheiro(conteudo).splitlines()[0]
    except (ErroImportacao, IndexError):
        return False
    campos = {normalizar(c) for c in cabecalho.replace(",", ";").split(";")}
    return set(OBRIGATORIAS) <= campos


def _data_iso(valor) -> Optional[str]:
    v = str(valor or "").strip()
    try:
        if "/" in v:
            d, m, a = v.split()[0].split("/")
            return date(int(a), int(m), int(d)).isoformat()
        if v:
            return date.fromisoformat(v[:10]).isoformat()
    except ValueError:
        return None
    return None


def _linhas_csv(conteudo: bytes):
    texto = texto_do_ficheiro(conteudo)
    if not texto.strip():
        raise ErroImportacao([ErroLinha(0, "ficheiro", "o ficheiro está vazio")])
    primeira = texto.splitlines()[0]
    sep = ";" if primeira.count(";") >= primeira.count(",") else ","
    leitor = csv.DictReader(io.StringIO(texto), delimiter=sep)
    nomes = {normalizar(c): c for c in (leitor.fieldnames or [])}
    em_falta = [c for c in OBRIGATORIAS if c not in nomes]
    if em_falta:
        raise ErroImportacao([ErroLinha(1, c, "coluna em falta no cabeçalho (ver o modelo do formato RotaCerta)")
                              for c in em_falta])
    for n, linha in enumerate(leitor, start=2):
        valores = {k: (linha.get(nomes[k]) or "").strip() for k in COLUNAS if k in nomes}
        if any(valores.values()):
            yield n, valores


def _linhas_json(conteudo: bytes):
    try:
        dados = json.loads(texto_do_ficheiro(conteudo))
    except json.JSONDecodeError as e:
        raise ErroImportacao([ErroLinha(e.lineno, "ficheiro", f"JSON inválido: {e.msg}")])
    data_geral = dados.get("data") if isinstance(dados, dict) else None
    servicos = dados.get("servicos") if isinstance(dados, dict) else dados
    if not isinstance(servicos, list):
        raise ErroImportacao([ErroLinha(0, "servicos", "o JSON tem de ter uma lista 'servicos'")])
    for n, s in enumerate(servicos, start=1):
        if not isinstance(s, dict):
            raise ErroImportacao([ErroLinha(n, "servicos", "cada serviço tem de ser um objeto")])
        valores = {k: s.get(k) for k in COLUNAS if s.get(k) is not None}
        if data_geral and "data" not in valores:
            valores["data"] = data_geral
        yield n, valores


def ler_formato_rotacerta(conteudo: bytes):
    """Devolve (servicos, data_iso, avisos). Se houver uma linha inválida, nada é importado (NF05)."""
    linhas = _linhas_json(conteudo) if e_json(conteudo) else _linhas_csv(conteudo)
    servicos, erros, avisos, datas = [], [], [], set()
    for n, v in linhas:
        def campo(nome):
            return str(v.get(nome) if v.get(nome) is not None else "").strip()

        def erro(nome, msg):
            erros.append(ErroLinha(n, nome, msg))

        antes = len(erros)
        for nome in OBRIGATORIAS:
            if not campo(nome):
                erro(nome, "campo obrigatório vazio")
        origem, destino = campo("origem"), campo("destino")
        origem_casa, destino_casa = normalizar(origem) == CASA, normalizar(destino) == CASA
        if origem and destino and origem_casa and destino_casa:
            erro("destino", "origem e destino não podem ser os dois 'casa'")
        morada = None
        if origem_casa or destino_casa:
            morada = Morada(rua=campo("rua"), porta=campo("porta"), andar=campo("andar"),
                            codigo_postal=campo("codigo_postal"), freguesia=campo("freguesia"))
            if not morada.rua:
                erro("rua", "a casa do utente precisa da rua")
            if not (morada.freguesia or morada.codigo_postal):
                erro("freguesia", "indique a freguesia ou o código postal da casa")
            morada.texto_original = morada.texto()

        hora_recolha = ler_hora(campo("hora_recolha")) if campo("hora_recolha") else None
        hora_consulta = ler_hora(campo("hora_consulta")) if campo("hora_consulta") else None
        for nome in ("hora_recolha", "hora_consulta", "hora_regresso"):
            if campo(nome) and ler_hora(campo(nome)) is None:
                erro(nome, f"hora inválida '{campo(nome)}' (use HH:MM)")
        regresso = ler_sim(campo("regresso"))
        if regresso is None:
            erro("regresso", f"valor inválido '{campo('regresso')}' (use Sim ou Não)")
        acompanhante = ler_sim(campo("acompanhante"))
        if acompanhante is None:
            erro("acompanhante", f"valor inválido '{campo('acompanhante')}' (use Sim ou Não)")
        hora_regresso = ler_hora(campo("hora_regresso")) if campo("hora_regresso") else None

        regresso_proprio = (not origem_casa) and destino_casa
        if regresso_proprio:
            hora_ida = hora_recolha if hora_recolha is not None else hora_consulta
            if hora_ida is None:
                erro("hora_recolha", "no regresso a casa indique a hora de recolha")
        else:
            hora_ida = hora_consulta
            if hora_ida is None and not campo("hora_consulta"):
                erro("hora_consulta", "indique a hora da consulta (a entrega é até essa hora)")
            if regresso and hora_regresso is None and not campo("hora_regresso"):
                avisos.append(f"Linha {n}: regresso sem hora marcada; a viagem de regresso não foi criada")
                regresso = False
        if campo("data"):
            d = _data_iso(campo("data"))
            if d is None:
                erro("data", f"data inválida '{campo('data')}' (use dd/mm/aaaa)")
            else:
                datas.add(d)

        if len(erros) == antes:
            texto_casa = morada.texto() if morada else ""
            utente = campo("utente")
            servicos.append(ServicoImportado(
                linha=n, utente_ref=pseudonimo(utente, texto_casa), origem=origem, destino=destino,
                morada_embarque=texto_casa, hora_ida=hora_ida,
                hora_retorno=None if regresso_proprio else hora_regresso,
                tem_retorno=bool(regresso) and not regresso_proprio,
                mobilidade=ler_mobilidade(campo("mobilidade")), acompanhante=bool(acompanhante),
                processo=campo("processo") or None,
                hora_recolha=hora_recolha if (origem_casa and not regresso_proprio) else None,
                origem_e_casa=origem_casa, destino_e_casa=destino_casa,
                morada=morada, utente_chave=chave_utente(utente), utente_nome=nome_para_motorista(utente),
            ))
    if erros:
        raise ErroImportacao(erros)
    if not servicos:
        raise ErroImportacao([ErroLinha(0, "ficheiro", "não há serviços no ficheiro")])
    if len(datas) > 1:
        avisos.append(f"O ficheiro tem serviços de {len(datas)} dias diferentes; foi usado o primeiro.")
    return servicos, (min(datas) if datas else None), avisos

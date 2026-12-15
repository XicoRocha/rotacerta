"""US03 — pernas de ida e de retorno."""
from backend.app.dominio.modelos import ServicoImportado
from backend.app.dominio.pernas import gerar_pernas


def servico(origem, destino, ida, retorno=None, tem_retorno=False):
    return ServicoImportado(2, "U-x", origem, destino, "Rua A 1, Canelas", ida, retorno, tem_retorno)


def test_US03_ida_com_retorno_gera_duas_pernas():
    pernas = gerar_pernas(servico("Canelas", "Hospital de São João", 570, 690, True))
    assert [p.tipo for p in pernas] == ["ida", "retorno"]
    ida, ret = pernas
    assert ida.recolha == "Rua A 1, Canelas" and ida.entrega == "Hospital de São João"
    assert ida.entrega_max == 570                   # chegar até à hora da consulta
    assert ret.recolha == "Hospital de São João" and ret.entrega == "Rua A 1, Canelas"
    assert ret.recolha_min == 690                   # recolher a partir da hora de retorno


def test_US03_ida_sem_retorno_gera_uma_perna():
    pernas = gerar_pernas(servico("Canelas", "IPO Porto", 600))
    assert [p.tipo for p in pernas] == ["ida"]


def test_US03_origem_hospital_e_o_proprio_retorno():
    pernas = gerar_pernas(servico("IPO Porto", "Canelas", 780))
    assert len(pernas) == 1 and pernas[0].tipo == "retorno"
    assert pernas[0].recolha == "IPO Porto" and pernas[0].recolha_min == 780


def test_US03_retorno_igual_a_ida_e_ruido_ignorado():
    pernas = gerar_pernas(servico("Canelas", "IPO Porto", 600, 600, True))
    assert [p.tipo for p in pernas] == ["ida"]


def test_US03_exemplo_gera_pernas_esperadas(cliente):
    r = cliente.post("/api/listagens/exemplo?fonte=rotacerta").json()
    # 14 ida+retorno + 1 maca com retorno = 30; 4 só ida + 1 ruído + 1 sem freguesia = 6; 3 só retorno = 3
    assert r["n_servicos"] == 24 and r["n_pernas"] == 39

"""US05 — distribuição automática e equilibrada pelos motoristas."""
from backend.app.dominio.distribuicao import distribuir
from backend.app.dominio.modelos import Local, PernaParaOtimizar, TurnoParaOtimizar


def _hora(t):
    h, m = t.split(":")
    return int(h) * 60 + int(m)


def test_US05_todos_os_servicos_localizados_sao_atribuidos(dia_distribuido):
    _, r = dia_distribuido
    assert r["por_atribuir"] == []
    assert sum(x["n_viagens"] for x in r["rotas"]) == 39


def test_US05_nenhum_servico_fora_do_horario_do_motorista(dia_distribuido):
    c, r = dia_distribuido
    for resumo in r["rotas"]:
        rota = c.get(f"/api/rotas/{resumo['id']}").json()
        for p in rota["paragens"]:
            assert _hora(rota["inicio"]) <= _hora(p["hora_prevista"]) <= _hora(rota["fim"])


def test_US05_capacidade_da_viatura_nunca_excedida(dia_distribuido):
    c, r = dia_distribuido
    for resumo in r["rotas"]:
        rota = c.get(f"/api/rotas/{resumo['id']}").json()
        a_bordo = 0
        for p in rota["paragens"]:
            carga = 2 if p["mobilidade"] == "maca" else 1
            a_bordo += carga if p["acao"] == "recolha" else -carga
            assert 0 <= a_bordo <= rota["capacidade"]


def test_US05_desequilibrio_dentro_do_limite(dia_distribuido):
    _, r = dia_distribuido
    assert r["dentro_do_limite"] is True
    assert r["desequilibrio_min"] <= r["limite_min"] == 45


def test_US05_servico_impossivel_fica_por_atribuir_com_motivo():
    casa, hosp = Local(41.08, -8.60), Local(41.18, -8.60)
    perna_noite = PernaParaOtimizar(1, casa, hosp, entrega_min=21 * 60, entrega_max=22 * 60)
    resultado = distribuir([perna_noite], [TurnoParaOtimizar(1, 8 * 60, 16 * 60, 4)], tempo_s=1)
    assert resultado.por_atribuir == [(1, "fora do horário de todos os motoristas")]

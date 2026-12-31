"""Decisão do Sprint 3: o motorista vê o nome do utente na sua rota (RGPD: só no dia do serviço).

O nome fica apenas na tabela dos serviços, é apagado no dia seguinte ao serviço e nunca vai para as cópias
de segurança; a direção (resumo) continua sem nomes.
"""
import sqlite3
from datetime import date

from fastapi.testclient import TestClient

from backend.app import servicos
from backend.app.dados.bd import copia_de_seguranca
from backend.app.main import criar_app

from conftest import com_sessao_de_administrador


def _nomes_da_rota(c, rota_id):
    return [p["utente_nome"] for p in c.get(f"/api/rotas/{rota_id}").json()["paragens"]]


def test_US12_motorista_ve_o_nome_do_utente_na_rota(dia_distribuido):
    c, r = dia_distribuido
    nomes = _nomes_da_rota(c, r["rotas"][0]["id"])
    assert nomes and all(n and "Utente Fictício" in n for n in nomes)


def test_US12_resumo_da_direcao_nao_tem_nomes(dia_distribuido):
    c, _ = dia_distribuido
    assert "Fictício" not in c.get("/api/relatorios/diario?data=2026-12-04").text


def test_US12_nome_fica_no_dia_seguinte_e_e_apagado_depois(cliente):
    cliente.post("/api/listagens/exemplo?fonte=rotacerta")
    con = cliente.app.state.con
    hoje = date.today()
    assert servicos.apagar_nomes_antigos(con, hoje=hoje) == 0          # importada hoje: os nomes ficam
    assert servicos.apagar_nomes_antigos(con, hoje=date.fromordinal(hoje.toordinal() + 1)) == 0
    apagados = servicos.apagar_nomes_antigos(con, hoje=date.fromordinal(hoje.toordinal() + 2))
    assert apagados > 0
    assert con.execute("SELECT COUNT(*) FROM servico WHERE utente_nome IS NOT NULL").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM servico").fetchone()[0] == apagados   # os serviços ficam


def test_US12_copia_de_seguranca_nao_leva_os_nomes(tmp_path):
    bd = tmp_path / "rotacerta.db"
    c = com_sessao_de_administrador(TestClient(criar_app(str(bd))))
    c.post("/api/listagens/exemplo?fonte=rotacerta")
    assert c.app.state.con.execute("SELECT COUNT(*) FROM servico WHERE utente_nome IS NOT NULL").fetchone()[0] > 0
    copia = copia_de_seguranca(bd)
    assert b"Fict" not in copia.read_bytes()                              # nem em páginas livres do ficheiro
    with sqlite3.connect(copia) as x:
        assert x.execute("SELECT COUNT(*) FROM servico WHERE utente_nome IS NOT NULL").fetchone()[0] == 0
        assert x.execute("SELECT COUNT(*) FROM servico").fetchone()[0] > 0

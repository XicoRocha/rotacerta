"""US20 — morada estruturada e reconhecimento da mesma casa de um dia para o outro."""
import pytest

from backend.app.conversores.rotacerta import COLUNAS
from backend.app.dominio.morada import analisar_morada

CAB = ";".join(COLUNAS) + "\n"


@pytest.mark.parametrize("texto, rua, porta, andar, cp, freguesia", [
    ("Rua de Barroco Nº59 1ºDRT, Vilar do Paraíso", "rua barroco", "59", "1ºDRT", "", "Vilar do Paraíso"),
    ("R. Barroco, 59", "rua barroco", "59", "", "", ""),
    ("Rua do Exemplo 12, 4410-123 Canelas", "rua exemplo", "12", "", "4410-123", "Canelas"),
    ("Tv. do Rio,34, Vilar do Paraíso", "travessa rio", "34", "", "", "Vilar do Paraíso"),
    ("Rua dos Republicanos, 71 1º Drt Frt, Canelas", "rua republicanos", "71", "1º Drt Frt", "", "Canelas"),
    ("Travessa dos Loureiros, 11, Hab. 2.1, Gulpilhares", "travessa loureiros", "11", "Hab. 2.1", "", "Gulpilhares"),
    ("Avenida da República 819, R/C Esq, 4430-201 Vila Nova de Gaia", "avenida republica", "819", "R/C Esq", "4430-201", ""),
    ("Rua 5 de Outubro 120, Canelas", "rua 5 outubro", "120", "", "", "Canelas"),
])
def test_US20_morada_separada_em_campos(texto, rua, porta, andar, cp, freguesia):
    m = analisar_morada(texto)
    assert (m.rua_norm, m.porta, m.andar, m.codigo_postal, m.freguesia) == (rua, porta, andar, cp, freguesia)


def _listagem(cliente, data, *linhas):
    conteudo = (CAB + "".join(";".join(l.get(c, d) for c, d in zip(COLUNAS, [
        data, "1", "Ana Teste", "Rua A", "1", "", "", "Canelas", "casa", "IPO Porto", "", "09:30", "Não", "",
        "sentado", "Não"])) + "\n" for l in linhas)).encode()
    r = cliente.post("/api/listagens", files={"ficheiro": (f"{data}.csv", conteudo)})
    assert r.status_code == 201, r.text
    return r.json()


def _confirmar_tudo(cliente, lid):
    for p in cliente.get(f"/api/listagens/{lid}/pontos").json():
        cliente.patch(f"/api/pontos/{p['id']}", json={"lat": 41.08, "lon": -8.61})


def test_US20_mesma_casa_escrita_de_outra_forma_e_reconhecida(cliente):
    d1 = _listagem(cliente, "01/12/2026", dict(utente="Utente X", rua="Rua de Barroco", porta="59", andar="1º Dto",
                                                 freguesia="Vilar do Paraíso"))
    _confirmar_tudo(cliente, d1["id"])
    # outro dia, outra escrita (abreviada, sem "de", sem andar) e outro utente: rua + porta + freguesia
    d2 = _listagem(cliente, "02/12/2026", dict(utente="Utente Y", rua="R. Barroco", porta="59",
                                                 freguesia="Vilar do Paraíso"))
    assert d2["moradas_por_confirmar"] == 0


def test_US20_codigo_postal_e_porta_identificam_a_casa(cliente):
    d1 = _listagem(cliente, "01/12/2026", dict(rua="Rua do Exemplo", porta="12", codigo_postal="4410-123"))
    _confirmar_tudo(cliente, d1["id"])
    d2 = _listagem(cliente, "02/12/2026", dict(utente="Outro", rua="Rua Exemplo", porta="12",
                                                 codigo_postal="4410-123", freguesia=""))
    assert d2["moradas_por_confirmar"] == 0


def test_US20_memoria_do_utente_reconhece_a_casa(cliente):
    d1 = _listagem(cliente, "01/12/2026", dict(utente="Maria Teste", rua="Rua da Fonte Velha", porta="8"))
    _confirmar_tudo(cliente, d1["id"])
    # a central escreveu a rua de outra maneira: é o mesmo utente e a mesma porta
    d2 = _listagem(cliente, "02/12/2026", dict(utente="Maria Teste", rua="Rua Fonte-Velha", porta="8"))
    assert d2["moradas_por_confirmar"] == 0


def test_US20_porta_diferente_e_outra_casa(cliente):
    d1 = _listagem(cliente, "01/12/2026", dict(rua="Rua do Exemplo", porta="12", codigo_postal="4410-123"))
    _confirmar_tudo(cliente, d1["id"])
    d2 = _listagem(cliente, "02/12/2026", dict(rua="Rua do Exemplo", porta="14", codigo_postal="4410-123"))
    assert d2["moradas_por_confirmar"] == 1


def test_US20_parecida_pede_confirmacao_com_um_clique(cliente):
    d1 = _listagem(cliente, "01/12/2026", dict(utente="A", rua="Rua Nova do Painçal", porta="170",
                                                 freguesia="Vilar do Paraíso"))
    _confirmar_tudo(cliente, d1["id"])
    d2 = _listagem(cliente, "02/12/2026", dict(utente="B", rua="Rua Nova do Pinçal", porta="170",
                                                 freguesia="Vilar do Paraíso"))
    assert d2["moradas_por_confirmar"] == 1
    p = cliente.get(f"/api/listagens/{d2['id']}/pontos").json()[0]
    assert p["sugestao_id"] and p["sugestao_nome"].startswith("Rua Nova do Painçal 170")
    r = cliente.post(f"/api/pontos/{p['id']}/mesma")
    assert r.status_code == 200 and r.json()["id"] == p["sugestao_id"]
    assert cliente.get(f"/api/listagens/{d2['id']}/pontos").json() == []
    # na próxima listagem com a mesma escrita já não pergunta
    d3 = _listagem(cliente, "03/12/2026", dict(utente="B", rua="Rua Nova do Pinçal", porta="170",
                                                 freguesia="Vilar do Paraíso"))
    assert d3["moradas_por_confirmar"] == 0


def test_US20_casas_antigas_recebem_campos_estruturados():
    from backend.app.dados.bd import ligar
    from backend.app.servicos import preencher_moradas_estruturadas
    con = ligar(":memory:")
    con.execute("INSERT INTO ponto (tipo, nome, chave, lat, lon, confianca, confirmado) "
                "VALUES ('casa', 'Rua do Calvário 54, 4400-101 Serzedo', 'x', 41.05, -8.61, 'alta', 1)")
    assert preencher_moradas_estruturadas(con) == 1
    p = con.execute("SELECT * FROM ponto").fetchone()
    assert (p["rua_norm"], p["porta"], p["codigo_postal"], p["freguesia_norm"]) == ("rua calvario", "54", "4400-101", "serzedo")


def test_US20_base_de_dados_antiga_e_migrada_sem_perder_dados(tmp_path):
    """Uma base de dados do Sprint 2 (fonte só 'sgtd'/'decimal', ponto sem campos novos) abre sem perder nada."""
    import sqlite3
    from backend.app.dados.bd import ligar
    caminho = tmp_path / "antiga.db"
    velha = sqlite3.connect(caminho)
    velha.executescript("""
        CREATE TABLE listagem (id INTEGER PRIMARY KEY, data TEXT NOT NULL,
            fonte TEXT NOT NULL CHECK (fonte IN ('sgtd', 'decimal')), ficheiro TEXT,
            hash_ficheiro TEXT NOT NULL UNIQUE, importada_em TEXT NOT NULL DEFAULT (datetime('now')));
        CREATE TABLE ponto (id INTEGER PRIMARY KEY, tipo TEXT NOT NULL, nome TEXT NOT NULL, chave TEXT NOT NULL UNIQUE,
            lat REAL, lon REAL, confianca TEXT NOT NULL, confirmado INTEGER NOT NULL DEFAULT 0);
        INSERT INTO listagem (data, fonte, ficheiro, hash_ficheiro) VALUES ('2026-12-03', 'sgtd', 'dia.pdf', 'h1');
        INSERT INTO ponto (tipo, nome, chave, lat, lon, confianca, confirmado)
            VALUES ('casa', 'Rua A 1, Canelas', 'rua a 1 canelas', 41.08, -8.6, 'alta', 1);""")
    velha.commit(); velha.close()
    con = ligar(caminho)
    assert dict(con.execute("SELECT data, fonte FROM listagem").fetchone()) == {"data": "2026-12-03", "fonte": "decimal_pdf"}
    p = con.execute("SELECT * FROM ponto").fetchone()
    assert p["confirmado"] == 1 and "rua_norm" in p.keys()
    con.execute("INSERT INTO listagem (data, fonte, hash_ficheiro) VALUES ('2026-12-04', 'rotacerta', 'h2')")

"""US08 (navegar), US09 (só lista) e US11 (enviar ligação ao motorista)."""
from urllib.parse import parse_qs, urlparse

from backend.app.dominio.ligacoes import ligacoes_navegacao


def test_US08_ligacao_leva_so_coordenadas():
    url = ligacoes_navegacao([(41.0961, -8.6376), (41.08, -8.60), (41.1833, -8.6023)])[0]
    q = parse_qs(urlparse(url).query)
    assert q["origin"] == ["41.096100,-8.637600"]
    assert q["waypoints"] == ["41.080000,-8.600000"]
    assert all(ch in "0123456789.,-|" for ch in q["waypoints"][0])   # nenhum nome nem morada (NF02)


def test_US08_rota_longa_e_partida_em_trocos():
    pontos = [(41.0 + i / 1000, -8.6) for i in range(25)]
    ligacoes = ligacoes_navegacao(pontos)
    assert len(ligacoes) == 3
    for url in ligacoes:
        q = parse_qs(urlparse(url).query)
        assert len(q.get("waypoints", [""])[0].split("|")) <= 9


def test_US11_rota_por_aprovar_nao_pode_ser_enviada(dia_distribuido):
    c, r = dia_distribuido
    rota_id = r["rotas"][0]["id"]
    assert c.post(f"/api/rotas/{rota_id}/ligacao").status_code == 409


def test_US11_enviar_ligacao_apos_aprovacao(dia_distribuido):
    c, r = dia_distribuido
    rota_id = r["rotas"][1]["id"]
    c.patch(f"/api/rotas/{rota_id}", json={"estado": "aprovada"})
    resp = c.post(f"/api/rotas/{rota_id}/ligacao").json()
    assert resp["ligacoes_navegacao"][0].startswith("https://www.google.com/maps/dir/")
    assert resp["url_lista"].startswith("/motorista.html?motorista=")
    assert c.get(f"/api/rotas/{rota_id}").json()["estado"] == "enviada"


def test_US08_motorista_ve_apenas_a_sua_rota(dia_distribuido):
    c, r = dia_distribuido
    resumo = r["rotas"][2]
    c.patch(f"/api/rotas/{resumo['id']}", json={"estado": "aprovada"})
    rota = c.get(f"/api/motoristas/{resumo['motorista_id']}/rota?data=2026-12-04").json()
    assert rota["id"] == resumo["id"] and rota["motorista"] == resumo["motorista"]
    assert rota["ligacoes_navegacao"]


def test_US08_sem_rota_aprovada_devolve_404(dia_distribuido):
    c, r = dia_distribuido
    resumo = r["rotas"][3]
    assert c.get(f"/api/motoristas/{resumo['motorista_id']}/rota?data=2026-12-04").status_code == 404


def test_US09_modo_so_lista_fica_memorizado(dia_distribuido):
    c, r = dia_distribuido
    mid = r["rotas"][0]["motorista_id"]
    assert c.patch(f"/api/motoristas/{mid}", json={"modo_preferido": "lista"}).status_code == 200
    m = [x for x in c.get("/api/motoristas").json() if x["id"] == mid][0]
    assert m["modo_preferido"] == "lista"
    assert c.patch(f"/api/motoristas/{mid}", json={"modo_preferido": "voar"}).status_code == 400

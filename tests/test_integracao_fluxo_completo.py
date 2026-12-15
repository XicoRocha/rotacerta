"""Teste de integração: o percurso real de um dia, do ficheiro do SGTD até ao telemóvel do motorista."""


def test_INT01_dia_completo_da_importacao_ao_motorista(cliente):
    # 1. a centralista importa a listagem do SGTD e os turnos
    imp = cliente.post("/api/listagens/exemplo?fonte=rotacerta")
    assert imp.status_code == 201 and imp.json()["moradas_por_confirmar"] == 3
    assert cliente.post("/api/turnos/exemplo").json()["turnos_importados"] == 5

    # 2. confirma as 3 moradas no mapa
    for p in cliente.get("/api/listagens/1/pontos").json():
        assert cliente.patch(f"/api/pontos/{p['id']}", json={"lat": 41.09, "lon": -8.62}).status_code == 200

    # 3. distribui: tudo atribuído e equilibrado
    dist = cliente.post("/api/listagens/1/distribuir", json={}).json()
    assert dist["por_atribuir"] == [] and dist["dentro_do_limite"]

    # 4. aprova e envia a rota do primeiro motorista
    rota = dist["rotas"][0]
    cliente.patch(f"/api/rotas/{rota['id']}", json={"estado": "aprovada"})
    envio = cliente.post(f"/api/rotas/{rota['id']}/ligacao").json()

    # 5. o motorista abre a sua rota no telemóvel
    minha = cliente.get(f"/api/motoristas/{rota['motorista_id']}/rota?data=2026-12-04").json()
    assert minha["estado"] == "enviada" and len(minha["paragens"]) == 2 * rota["n_viagens"]
    assert minha["ligacoes_navegacao"] == envio["ligacoes_navegacao"]

    # 6. a direção vê o resumo do dia
    resumo = cliente.get("/api/relatorios/diario?data=2026-12-04").json()
    assert resumo["total_viagens"] == 39 and resumo["por_atribuir"] == 0


def test_INT02_interface_web_e_documentacao_disponiveis(cliente):
    assert cliente.get("/").status_code == 200
    assert cliente.get("/motorista.html").status_code == 200
    assert cliente.get("/direcao.html").status_code == 200
    assert cliente.get("/docs").status_code == 200

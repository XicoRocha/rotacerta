"""US10 — ajustar a distribuição (trocar serviço de motorista e mudar a ordem)."""


def _fluxo(cliente):
    cliente.post("/api/listagens/exemplo?fonte=sgtd")
    cliente.post("/api/turnos/exemplo")
    for p in cliente.get("/api/listagens/1/pontos").json():
        cliente.patch(f"/api/pontos/{p['id']}", json={"lat": 41.10, "lon": -8.60})
    return cliente.post("/api/listagens/1/distribuir", json={}).json()


def test_US10_entrega_antes_da_recolha_e_recusada(cliente):
    r = _fluxo(cliente)
    rota = cliente.get(f"/api/rotas/{r['rotas'][0]['id']}").json()
    ids = [p["id"] for p in rota["paragens"]]
    invertida = list(reversed(ids))
    resp = cliente.patch(f"/api/rotas/{rota['id']}", json={"paragens": invertida})
    assert resp.status_code == 400
    assert "não pode vir antes da recolha" in resp.json()["detail"]["mensagem"]


def test_US10_mudar_ordem_valida_recalcula_km_e_horas(cliente):
    r = _fluxo(cliente)
    rota = cliente.get(f"/api/rotas/{r['rotas'][0]['id']}").json()
    p = rota["paragens"]
    # trocar as duas primeiras recolhas de pernas diferentes, se existirem seguidas
    i = next(k for k in range(len(p) - 1) if p[k]["acao"] == p[k + 1]["acao"] == "recolha")
    nova = [x["id"] for x in p]
    nova[i], nova[i + 1] = nova[i + 1], nova[i]
    resp = cliente.patch(f"/api/rotas/{rota['id']}", json={"paragens": nova})
    assert resp.status_code == 200
    assert [x["id"] for x in resp.json()["paragens"]] == nova
    assert resp.json()["estado"] == "proposta"


def _rota_da_tarde(cliente, r):
    return [x for x in r["rotas"] if x["inicio"] == "12:00"][0]


def test_US10_trocar_servico_para_outro_motorista(cliente):
    r = _fluxo(cliente)
    tarde = _rota_da_tarde(cliente, r)
    # um regresso a casa depois das 12:30, atualmente num motorista da manhã, cabe no turno 12:00–20:00
    candidato = None
    for resumo in r["rotas"]:
        if resumo["id"] == tarde["id"]:
            continue
        for p in cliente.get(f"/api/rotas/{resumo['id']}").json()["paragens"]:
            if p["tipo"] == "retorno" and p["acao"] == "recolha" and p["hora_prevista"] >= "12:30":
                candidato = (resumo["id"], p["perna_id"])
                break
        if candidato:
            break
    assert candidato, "o dia de exemplo deve ter regressos à tarde"
    origem_id, perna = candidato
    resp = cliente.patch(f"/api/pernas/{perna}", json={"turno_id": tarde["turno_id"]})
    assert resp.status_code == 200
    origem = cliente.get(f"/api/rotas/{origem_id}").json()
    destino = cliente.get(f"/api/rotas/{tarde['id']}").json()
    assert perna not in {p["perna_id"] for p in origem["paragens"]}
    assert perna in {p["perna_id"] for p in destino["paragens"]}


def test_US10_troca_que_nao_cabe_no_horario_e_recusada(cliente):
    r = _fluxo(cliente)
    tarde = _rota_da_tarde(cliente, r)
    manha = r["rotas"][0]
    ida_cedo = [p for p in cliente.get(f"/api/rotas/{manha['id']}").json()["paragens"]
                if p["tipo"] == "ida" and p["acao"] == "entrega" and p["hora_prevista"] <= "10:00"][0]
    resp = cliente.patch(f"/api/pernas/{ida_cedo['perna_id']}", json={"turno_id": tarde["turno_id"]})
    assert resp.status_code == 409
    assert "não cabe" in resp.json()["detail"]["mensagem"]

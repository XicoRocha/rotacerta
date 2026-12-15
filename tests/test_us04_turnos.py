"""US04 — horários dos motoristas e viaturas do dia."""


def test_US04_registar_turno(cliente):
    r = cliente.post("/api/turnos", json={"data": "2026-12-04", "motorista": "Motorista Z", "viatura": "VDTD 09",
                                          "capacidade": 3, "inicio": "08:00", "fim": "16:00"})
    assert r.status_code == 201
    turnos = cliente.get("/api/turnos?data=2026-12-04").json()
    assert turnos == [{"id": r.json()["id"], "data": "2026-12-04", "inicio": "08:00", "fim": "16:00",
                       "motorista_id": turnos[0]["motorista_id"], "motorista": "Motorista Z",
                       "viatura": "VDTD 09", "capacidade": 3, "origem": "dia", "horario_semanal": None}]


def test_US04_horario_invalido_e_recusado(cliente):
    r = cliente.post("/api/turnos", json={"data": "2026-12-04", "motorista": "Motorista Z", "viatura": "VDTD 09",
                                          "capacidade": 3, "inicio": "16:00", "fim": "08:00"})
    assert r.status_code == 400
    assert "fim depois do início" in r.json()["detail"]["mensagem"]


def test_US04_importar_turnos_do_dia(cliente):
    assert cliente.post("/api/turnos/exemplo").json() == {"turnos_importados": 5}
    assert len(cliente.get("/api/turnos?data=2026-12-04").json()) == 5


def test_US04_sem_turnos_nao_distribui(cliente):
    cliente.post("/api/listagens/exemplo?fonte=rotacerta")
    r = cliente.post("/api/listagens/1/distribuir", json={})
    assert r.status_code == 409
    assert "registe os horários" in r.json()["detail"]["mensagem"]

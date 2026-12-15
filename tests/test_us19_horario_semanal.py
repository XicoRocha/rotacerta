"""US19 — horário semanal dos motoristas: preenche-se uma vez e serve para todos os dias;
o que a central muda num dia (folga, horas, viatura) vale só para esse dia."""
import sqlite3
from datetime import date

import pytest

from backend.app import servicos
from backend.app.dados.bd import ligar

# 2026-12-04 é sexta-feira; 2026-12-05 sábado; 2026-12-06 domingo; 2026-12-11 sexta seguinte
SEXTA, SABADO, DOMINGO, SEXTA_SEGUINTE = "2026-12-04", "2026-12-05", "2026-12-06", "2026-12-11"
UTEIS = ["07:00-15:00"] * 5 + ["", ""]


@pytest.fixture
def antes_do_dia(monkeypatch):
    """Faz de conta que hoje é 1 de dezembro: os dias de exemplo ainda são futuros."""
    monkeypatch.setattr(servicos, "_hoje", lambda: date(2026, 12, 1))


def _guardar(cliente, *motoristas):
    return cliente.put("/api/horario-semanal", json={"motoristas": [
        {"motorista": m, "viatura": v, "capacidade": 4, "dias": d} for m, v, d in motoristas]})


def _turnos(cliente, data):
    return {t["motorista"]: t for t in cliente.get(f"/api/turnos?data={data}").json()}


def test_US19_guardar_e_ler_aceita_varias_formas_de_escrever_as_horas(cliente):
    r = _guardar(cliente, ("Ana", "VDTD 01", ["7-15", "7h30-15h", "08:00 às 16:00", "folga", "", "9.15-13", ""]))
    assert r.status_code == 200 and r.json()["motoristas"] == 1
    assert cliente.get("/api/horario-semanal").json() == [{
        "motorista_id": 1, "motorista": "Ana", "viatura_id": 1, "viatura": "VDTD 01", "capacidade": 4,
        "dias": ["07:00-15:00", "07:30-15:00", "08:00-16:00", "", "", "09:15-13:00", ""]}]


@pytest.mark.parametrize("texto", ["bla", "15-07", "25-26", "08:00-"])
def test_US19_horario_invalido_nao_grava_nada(cliente, texto):
    _guardar(cliente, ("Ana", "VDTD 01", UTEIS))
    r = _guardar(cliente, ("Ana", "VDTD 01", UTEIS), ("Rui", "VDTD 02", [texto] + [""] * 6))
    assert r.status_code == 400
    assert "linha 2 (Rui), Seg" in r.json()["detail"]["mensagem"]
    assert [m["motorista"] for m in cliente.get("/api/horario-semanal").json()] == ["Ana"]


def test_US19_motorista_repetido_e_recusado(cliente):
    r = _guardar(cliente, ("Ana", "VDTD 01", UTEIS), ("ana", "", UTEIS))
    assert r.status_code == 400 and "repetido" in r.json()["detail"]["mensagem"]


def test_US19_viatura_habitual_e_opcional_e_o_dia_recebe_uma_viatura_livre(cliente):
    cliente.put("/api/viaturas", json={"viaturas": [{"matricula": "VDTD 01", "capacidade": 4},
                                                    {"matricula": "VDTD 02", "capacidade": 6}]})
    assert _guardar(cliente, ("Ana", "VDTD 01", UTEIS), ("Rui", "", UTEIS)).status_code == 200
    sexta = _turnos(cliente, SEXTA)
    assert sexta["Ana"]["viatura"] == "VDTD 01"     # habitual
    assert sexta["Rui"]["viatura"] == "VDTD 02"     # a livre, sem tirar a da Ana


def test_US19_horario_partido(cliente):
    partido = ["12:00-18:00 + 21:30-23:00", "", "12-18 e 21h30-23h", "", "12:00-18:00 / 21:30-23:00", "", ""]
    cliente.put("/api/viaturas", json={"viaturas": [{"matricula": "VDTD 01", "capacidade": 4}]})
    assert _guardar(cliente, ("Joaquim", "", partido)).status_code == 200
    assert cliente.get("/api/horario-semanal").json()[0]["dias"][2] == "12:00-18:00 + 21:30-23:00"
    periodos = [(t["inicio"], t["fim"]) for t in cliente.get(f"/api/turnos?data={SEXTA}").json()]
    assert periodos == [("12:00", "18:00"), ("21:30", "23:00")]
    assert _guardar(cliente, ("Joaquim", "", ["12-18 + 17-23"] + [""] * 6)).json()["detail"]["mensagem"].endswith("os períodos sobrepõem-se")


def test_US19_cada_dia_recebe_os_motoristas_desse_dia_da_semana(cliente):
    assert cliente.post("/api/horario-semanal/exemplo").json()["motoristas"] == 5
    sexta = _turnos(cliente, SEXTA)
    assert sorted(sexta) == ["Motorista A", "Motorista B", "Motorista C", "Motorista D", "Motorista E"]
    assert (sexta["Motorista E"]["inicio"], sexta["Motorista E"]["fim"]) == ("12:00", "20:00")
    assert all(t["origem"] == "semanal" for t in sexta.values())
    assert list(_turnos(cliente, SABADO)) == ["Motorista B"]
    assert list(_turnos(cliente, DOMINGO)) == ["Motorista D"]


def test_US19_mudar_um_dia_nao_muda_o_horario_semanal(cliente):
    _guardar(cliente, ("Ana", "VDTD 01", UTEIS))
    r = cliente.post("/api/turnos", json={"data": SEXTA, "motorista": "Ana", "viatura": "VDTD 07",
                                          "capacidade": 3, "inicio": "09:00", "fim": "13:00"})
    assert r.status_code == 201
    ana = _turnos(cliente, SEXTA)["Ana"]
    assert (ana["inicio"], ana["viatura"], ana["origem"], ana["horario_semanal"]) == ("09:00", "VDTD 07", "dia", "07:00–15:00")
    seguinte = _turnos(cliente, SEXTA_SEGUINTE)["Ana"]
    assert (seguinte["inicio"], seguinte["viatura"], seguinte["origem"]) == ("07:00", "VDTD 01", "semanal")
    assert cliente.get("/api/horario-semanal").json()[0]["dias"][4] == "07:00-15:00"


def test_US19_folga_num_dia_e_repor(cliente):
    _guardar(cliente, ("Ana", "VDTD 01", UTEIS), ("Rui", "VDTD 02", UTEIS))
    rui = _turnos(cliente, SEXTA)["Rui"]
    assert cliente.delete(f"/api/turnos/{rui['id']}").json()["folga"] is True
    assert list(_turnos(cliente, SEXTA)) == ["Ana"]          # não volta a aparecer ao recarregar
    assert cliente.get(f"/api/turnos/folgas?data={SEXTA}").json() == [
        {"motorista_id": rui["motorista_id"], "motorista": "Rui", "horario_semanal": "07:00–15:00"}]
    assert "Rui" in _turnos(cliente, SEXTA_SEGUINTE)         # a folga é só daquele dia
    r = cliente.post("/api/turnos/repor", json={"data": SEXTA, "motorista_id": rui["motorista_id"]})
    assert r.status_code == 200 and sorted(t["motorista"] for t in r.json()) == ["Ana", "Rui"]
    assert cliente.get(f"/api/turnos/folgas?data={SEXTA}").json() == []


def test_US19_repor_desfaz_a_alteracao_do_dia(cliente):
    _guardar(cliente, ("Ana", "VDTD 01", UTEIS))
    cliente.post("/api/turnos", json={"data": SEXTA, "motorista": "Ana", "viatura": "VDTD 01",
                                      "capacidade": 4, "inicio": "10:00", "fim": "14:00"})
    mid = _turnos(cliente, SEXTA)["Ana"]["motorista_id"]
    ana = cliente.post("/api/turnos/repor", json={"data": SEXTA, "motorista_id": mid}).json()[0]
    assert (ana["inicio"], ana["fim"], ana["origem"]) == ("07:00", "15:00", "semanal")


def test_US19_mudanca_no_semanal_chega_aos_dias_futuros_mas_respeita_o_que_foi_mudado_so_num_dia(cliente, antes_do_dia):
    _guardar(cliente, ("Ana", "VDTD 01", UTEIS), ("Rui", "VDTD 02", UTEIS))
    _turnos(cliente, SEXTA)
    cliente.post("/api/turnos", json={"data": SEXTA, "motorista": "Rui", "viatura": "VDTD 02",
                                      "capacidade": 4, "inicio": "10:00", "fim": "14:00"})
    novo = ["08:00-16:00"] * 5 + ["", ""]
    r = _guardar(cliente, ("Ana", "VDTD 01", novo), ("Rui", "VDTD 02", novo))
    assert r.json()["dias_atualizados"] == [SEXTA]
    sexta = _turnos(cliente, SEXTA)
    assert sexta["Ana"]["inicio"] == "08:00"     # veio do semanal: acompanha a mudança
    assert sexta["Rui"]["inicio"] == "10:00"     # foi mudado só neste dia: fica como a central o deixou


def test_US19_dias_passados_nao_mudam(cliente, monkeypatch):
    _guardar(cliente, ("Ana", "VDTD 01", UTEIS))
    _turnos(cliente, SEXTA)                       # o dia foi usado (hoje real: já passou)
    _guardar(cliente, ("Ana", "VDTD 01", ["08:00-16:00"] * 5 + ["", ""]))
    assert _turnos(cliente, SEXTA)["Ana"]["inicio"] == "07:00"


def test_US19_sair_do_horario_semanal_tira_o_motorista_dos_dias_futuros(cliente, antes_do_dia):
    _guardar(cliente, ("Ana", "VDTD 01", UTEIS), ("Rui", "VDTD 02", UTEIS))
    _turnos(cliente, SEXTA)
    _guardar(cliente, ("Ana", "VDTD 01", UTEIS))
    assert list(_turnos(cliente, SEXTA)) == ["Ana"]
    assert [m["motorista"] for m in cliente.get("/api/horario-semanal").json()] == ["Ana"]


def test_US19_distribui_so_com_o_horario_semanal_e_protege_rotas_aprovadas(cliente, antes_do_dia):
    cliente.post("/api/horario-semanal/exemplo")
    cliente.post("/api/listagens/exemplo?fonte=rotacerta")          # listagem de sexta, 04-12
    for p in cliente.get("/api/listagens/1/pontos").json():
        cliente.patch(f"/api/pontos/{p['id']}", json={"lat": 41.10, "lon": -8.60})
    assert cliente.post("/api/listagens/1/distribuir", json={}).status_code == 200
    rotas = {r["motorista"]: r for r in cliente.get("/api/listagens/1/rotas").json()["rotas"]}
    assert len(rotas) == 5
    cliente.patch(f"/api/rotas/{rotas['Motorista A']['id']}", json={"estado": "aprovada"})
    semanal = cliente.get("/api/horario-semanal").json()
    for m in semanal:
        if m["motorista"] in ("Motorista A", "Motorista B"):
            m["dias"][4] = "09:00-17:00"
    cliente.put("/api/horario-semanal", json={"motoristas": semanal})
    sexta = _turnos(cliente, SEXTA)
    assert sexta["Motorista A"]["inicio"] == "07:00"   # rota aprovada: o turno não muda
    assert sexta["Motorista B"]["inicio"] == "09:00"   # só proposta: muda e a rota tem de ser refeita
    depois = {r["motorista"] for r in cliente.get("/api/listagens/1/rotas").json()["rotas"]}
    assert "Motorista A" in depois and "Motorista B" not in depois


def test_US19_importar_e_exportar_csv(cliente):
    cliente.post("/api/horario-semanal/exemplo")
    csv = cliente.get("/api/horario-semanal/ficheiro.csv")
    assert csv.status_code == 200 and "attachment" in csv.headers["content-disposition"]
    texto = csv.content.decode("utf-8-sig")
    assert texto.splitlines()[0] == "Motorista;Viatura;Capacidade;Seg;Ter;Qua;Qui;Sex;Sáb;Dom"
    _guardar(cliente, ("Outro", "VDTD 09", UTEIS))
    r = cliente.post("/api/horario-semanal/importar", files={"ficheiro": ("h.csv", csv.content, "text/csv")})
    assert r.json()["motoristas"] == 5
    assert len(cliente.get("/api/horario-semanal").json()) == 5
    mau = cliente.post("/api/horario-semanal/importar", files={"ficheiro": ("h.csv", b"Nome;Seg\nAna;7-15\n", "text/csv")})
    assert mau.status_code == 400 and "colunas" in mau.json()["detail"]["mensagem"]


def test_US19_base_de_dados_antiga_recebe_as_colunas_novas(tmp_path):
    caminho = tmp_path / "antiga.db"
    con = sqlite3.connect(caminho)
    con.executescript("""
        CREATE TABLE motorista (id INTEGER PRIMARY KEY, nome TEXT NOT NULL UNIQUE, modo_preferido TEXT NOT NULL DEFAULT 'navegacao');
        CREATE TABLE viatura (id INTEGER PRIMARY KEY, matricula TEXT NOT NULL UNIQUE, tipo TEXT NOT NULL DEFAULT 'VDTD', capacidade INTEGER NOT NULL);
        CREATE TABLE turno (id INTEGER PRIMARY KEY, data TEXT NOT NULL, motorista_id INTEGER NOT NULL, viatura_id INTEGER NOT NULL,
                            inicio INTEGER NOT NULL, fim INTEGER NOT NULL, UNIQUE (data, motorista_id));
        INSERT INTO motorista (nome) VALUES ('Ana'); INSERT INTO viatura (matricula, capacidade) VALUES ('VDTD 01', 4);
        INSERT INTO turno (data, motorista_id, viatura_id, inicio, fim) VALUES ('2026-12-04', 1, 1, 420, 900);""")
    con.commit(); con.close()
    nova = ligar(caminho)
    assert nova.execute("SELECT origem FROM turno").fetchone()[0] == "dia"      # turnos antigos ficam como estavam
    assert nova.execute("SELECT viatura_habitual_id FROM motorista").fetchone()[0] is None
    assert servicos.listar_turnos(nova, "2026-12-04")[0]["inicio"] == "07:00"

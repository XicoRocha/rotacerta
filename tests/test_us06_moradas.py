"""US06 — localizar e confirmar moradas."""
from backend.app.dominio.geocodificacao import localizar, normalizar


def test_US06_ponto_fixo_tem_confianca_alta():
    loc = localizar("Hospital de São João", {})
    assert (loc.tipo, loc.confianca) == ("fixo", "alta")


def test_US06_morada_ja_confirmada_tem_confianca_alta():
    cache = {normalizar("Rua A 1, Canelas"): (41.08, -8.60)}
    loc = localizar("Rua A 1, Canelas", cache)
    assert (loc.lat, loc.lon, loc.confianca) == (41.08, -8.60, "alta")


def test_US06_morada_so_com_freguesia_tem_confianca_baixa():
    loc = localizar("Rua Nova 5, 4410-000 Canelas", {})
    assert loc.confianca == "baixa" and abs(loc.lat - 41.08) < 0.01


def test_US06_morada_sem_freguesia_fica_sem_localizacao():
    loc = localizar("Rua do Exemplo 9, 4400-999 Vila Nova de Gaia", {})
    assert loc.confianca == "nenhuma" and loc.lat is None


def test_US06_confirmar_morada_no_mapa(cliente):
    cliente.post("/api/listagens/exemplo?fonte=rotacerta")
    pendentes = cliente.get("/api/listagens/1/pontos").json()
    assert len(pendentes) == 3
    r = cliente.patch(f"/api/pontos/{pendentes[0]['id']}", json={"lat": 41.09, "lon": -8.63})
    assert r.status_code == 200 and r.json()["confirmado"] == 1
    assert len(cliente.get("/api/listagens/1/pontos").json()) == 2


def test_US06_morada_confirmada_nao_volta_a_ser_pedida(cliente):
    cliente.post("/api/listagens/exemplo?fonte=rotacerta")
    pendente = cliente.get("/api/listagens/1/pontos").json()[0]
    cliente.patch(f"/api/pontos/{pendente['id']}", json={"lat": 41.09, "lon": -8.63})
    # no dia seguinte chega outro ficheiro com a mesma morada: já não é pedida
    from backend.app.conversores.rotacerta import COLUNAS
    from backend.app.dominio.morada import analisar_morada
    m = analisar_morada(pendente["nome"])
    valores = dict(data="05/12/2026", utente="Outro Utente", rua=m.rua, porta=m.porta, codigo_postal=m.codigo_postal,
                   freguesia=m.freguesia, origem="casa", destino="IPO Porto", hora_consulta="10:00", regresso="Não")
    conteudo = (";".join(COLUNAS) + "\n" + ";".join(valores.get(c, "") for c in COLUNAS) + "\n").encode()
    r = cliente.post("/api/listagens", files={"ficheiro": ("dia2.csv", conteudo)})
    assert r.status_code == 201 and r.json()["moradas_por_confirmar"] == 0


def test_US06_coordenadas_fora_de_portugal_sao_recusadas(cliente):
    cliente.post("/api/listagens/exemplo?fonte=rotacerta")
    p = cliente.get("/api/listagens/1/pontos").json()[0]
    r = cliente.patch(f"/api/pontos/{p['id']}", json={"lat": 48.85, "lon": 2.35})
    assert r.status_code == 400


def test_US06_instituicoes_da_listagem_real_sao_pontos_fixos():
    from backend.app.dominio.geocodificacao import localizar
    for nome in ("I.P.O Porto", "Clinica Hemo-Atlântico", "Clinica Nephrocare", "Hosp. S. João"):
        assert localizar(nome, {}).confianca == "alta", nome


def test_US06_clinica_acrescentada_a_tabela_deixa_de_estar_por_confirmar():
    from backend.app.dados.bd import ligar
    from backend.app.servicos import atualizar_pontos_fixos
    con = ligar(":memory:")
    con.execute("INSERT INTO ponto (tipo, nome, chave, confianca, confirmado) VALUES ('casa', 'I.P.O Porto', 'i.p.o porto', 'nenhuma', 0)")
    assert atualizar_pontos_fixos(con) == 1
    p = con.execute("SELECT * FROM ponto").fetchone()
    assert p["confirmado"] == 1 and p["confianca"] == "alta" and p["lat"] is not None


def test_US06_confirmar_sem_mover_o_pino_e_recusado(cliente):
    cliente.post("/api/listagens/exemplo?fonte=rotacerta")
    p = [x for x in cliente.get("/api/listagens/1/pontos").json() if x["confianca"] == "baixa"][0]
    r = cliente.patch(f"/api/pontos/{p['id']}", json={"lat": p["lat"], "lon": p["lon"]})
    assert r.status_code == 400 and "posição aproximada" in r.json()["detail"]["mensagem"]
    r = cliente.patch(f"/api/pontos/{p['id']}", json={"lat": p["lat"] + 0.001, "lon": p["lon"]})
    assert r.status_code == 200


def test_US06_confirmacoes_na_posicao_aproximada_sao_desfeitas():
    from backend.app.dados.bd import ligar
    from backend.app.dominio.geocodificacao import localizar
    from backend.app.servicos import desfazer_confirmacoes_aproximadas
    con = ligar(":memory:")
    nome_mau, nome_bom = "Rua de Barroco 59, Vilar do Paraíso", "Rua Nova 5, Canelas"
    mau, bom = localizar(nome_mau, {}), localizar(nome_bom, {})
    for nome, lat in ((nome_mau, mau.lat), (nome_bom, bom.lat + 0.002)):
        con.execute("INSERT INTO ponto (tipo, nome, chave, lat, lon, confianca, confirmado) VALUES ('casa', ?, ?, ?, ?, 'alta', 1)",
                    (nome, nome.lower(), lat, localizar(nome, {}).lon))
    assert desfazer_confirmacoes_aproximadas(con) == 1          # só a que ficou no centro da freguesia
    estados = {r["nome"]: (r["confirmado"], r["confianca"]) for r in con.execute("SELECT * FROM ponto")}
    assert estados[nome_mau] == (0, "baixa") and estados[nome_bom] == (1, "alta")

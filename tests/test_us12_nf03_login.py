"""US12/NF03 — login por perfil: administrador, central, direção e motorista (nome + PIN)."""
import pytest

from backend.app import autenticacao, config
from tests.conftest import ADMIN, com_sessao_de_administrador


def _contas(c):
    """Administrador cria uma conta de cada perfil e sai."""
    com_sessao_de_administrador(c)
    assert c.post("/api/contas", json={"perfil": "central", "nome": "Centralista", "utilizador": "central1",
                                       "segredo": "central-123"}).status_code == 201
    assert c.post("/api/contas", json={"perfil": "direcao", "nome": "Presidente", "utilizador": "direcao",
                                       "segredo": "direcao-123"}).status_code == 201
    mot = c.post("/api/contas", json={"perfil": "motorista", "nome": "Joaquim Júlio", "segredo": "4821"}).json()
    c.post("/api/auth/sair")
    return mot


def test_US12_sem_sessao_a_api_esta_fechada(sem_sessao):
    for metodo, url in [("get", "/api/listagens"), ("get", "/api/turnos?data=2026-12-04"), ("get", "/api/viaturas"),
                        ("post", "/api/listagens/exemplo"), ("get", "/api/relatorios/diario?data=2026-12-04"),
                        ("get", "/api/contas")]:
        r = getattr(sem_sessao, metodo)(url)
        assert r.status_code == 401, url
    assert sem_sessao.get("/api/saude").status_code == 200


def test_US12_primeira_vez_cria_o_administrador_e_so_uma_vez(sem_sessao):
    assert sem_sessao.get("/api/auth/estado").json() == {"ha_contas": False, "motoristas": [], "endereco_publico": None}
    r = sem_sessao.post("/api/auth/primeiro-administrador", json=ADMIN)
    assert r.status_code == 201 and r.json()["perfil"] == "administrador"
    assert sem_sessao.get("/api/auth/eu").json()["utilizador"] == "admin"
    outra = sem_sessao.post("/api/auth/primeiro-administrador", json={**ADMIN, "utilizador": "intruso"})
    assert outra.status_code == 409


def test_NF03_palavra_passe_nunca_e_guardada(sem_sessao):
    com_sessao_de_administrador(sem_sessao)
    guardado = sem_sessao.app.state.con.execute("SELECT segredo FROM utilizador").fetchone()[0]
    assert ADMIN["palavra_passe"] not in guardado and guardado.startswith("scrypt$")
    sessoes = sem_sessao.app.state.con.execute("SELECT token_hash FROM sessao").fetchall()
    assert sem_sessao.cookies.get("rotacerta_sessao") not in [s[0] for s in sessoes]


@pytest.mark.parametrize("perfil,url,esperado", [
    ("central", "/api/listagens", 200), ("central", "/api/relatorios/diario?data=2026-01-01", 404),
    ("central", "/api/contas", 403),
    ("direcao", "/api/relatorios/diario?data=2026-01-01", 404), ("direcao", "/api/listagens", 403),
    ("direcao", "/api/viaturas", 403),
])
def test_US12_cada_perfil_so_ve_a_sua_parte(sem_sessao, perfil, url, esperado):
    _contas(sem_sessao)
    credenciais = {"central": ("central1", "central-123"), "direcao": ("direcao", "direcao-123")}[perfil]
    assert sem_sessao.post("/api/auth/entrar", json=dict(zip(("utilizador", "palavra_passe"), credenciais))).status_code == 200
    assert sem_sessao.get(url).status_code == esperado      # 404 = tem acesso, mas não há dados nesse dia


def test_US12_motorista_entra_com_nome_e_pin_e_so_ve_a_sua_rota(sem_sessao):
    mot = _contas(sem_sessao)
    estado = sem_sessao.get("/api/auth/estado").json()
    assert estado["motoristas"] == [{"motorista_id": mot["motorista_id"], "nome": "Joaquim Júlio"}]
    assert sem_sessao.post("/api/auth/entrar-motorista", json={"motorista_id": mot["motorista_id"], "pin": "0000"}).status_code == 401
    r = sem_sessao.post("/api/auth/entrar-motorista", json={"motorista_id": mot["motorista_id"], "pin": "4821"})
    assert r.status_code == 200 and r.json()["perfil"] == "motorista"
    propria = sem_sessao.get(f"/api/motoristas/{mot['motorista_id']}/rota?data=2026-12-04")
    assert propria.status_code == 404 and "ainda não há rota" in propria.json()["detail"]["mensagem"]
    assert sem_sessao.get(f"/api/motoristas/{mot['motorista_id'] + 1}/rota?data=2026-12-04").status_code == 403
    assert sem_sessao.get("/api/motoristas").status_code == 403
    assert sem_sessao.get("/api/listagens").status_code == 403
    assert sem_sessao.patch(f"/api/motoristas/{mot['motorista_id']}", json={"modo_preferido": "lista"}).status_code == 200


def test_NF03_bloqueia_depois_de_varias_tentativas_erradas(sem_sessao):
    _contas(sem_sessao)
    for _ in range(config.TENTATIVAS_ANTES_DE_BLOQUEAR):
        assert sem_sessao.post("/api/auth/entrar", json={"utilizador": "central1", "palavra_passe": "errada!!"}).status_code == 401
    r = sem_sessao.post("/api/auth/entrar", json={"utilizador": "central1", "palavra_passe": "central-123"})
    assert r.status_code == 429 and "demasiadas tentativas" in r.json()["detail"]["mensagem"]


def test_NF03_conta_inexistente_da_a_mesma_mensagem(sem_sessao):
    _contas(sem_sessao)
    a = sem_sessao.post("/api/auth/entrar", json={"utilizador": "ninguem", "palavra_passe": "qualquer-coisa"})
    b = sem_sessao.post("/api/auth/entrar", json={"utilizador": "central1", "palavra_passe": "qualquer-coisa"})
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


@pytest.mark.parametrize("perfil,segredo,erro", [("motorista", "12a4", "4 a 6 algarismos"), ("motorista", "1111", "fácil"),
                                                  ("motorista", "1234", "fácil"), ("central", "curta", "8 caracteres")])
def test_NF03_segredos_fracos_sao_recusados(cliente, perfil, segredo, erro):
    r = cliente.post("/api/contas", json={"perfil": perfil, "nome": "Teste", "utilizador": "teste", "segredo": segredo})
    assert r.status_code == 400 and erro in r.json()["detail"]["mensagem"]


def test_US12_desativar_conta_fecha_a_sessao_e_nao_deixa_ficar_sem_administrador(sem_sessao):
    from fastapi.testclient import TestClient
    _contas(sem_sessao)
    central = TestClient(sem_sessao.app)
    central.post("/api/auth/entrar", json={"utilizador": "central1", "palavra_passe": "central-123"})
    assert central.get("/api/listagens").status_code == 200
    sem_sessao.post("/api/auth/entrar", json={"utilizador": ADMIN["utilizador"], "palavra_passe": ADMIN["palavra_passe"]})
    contas = {c["utilizador"]: c for c in sem_sessao.get("/api/contas").json()}
    assert sem_sessao.patch(f"/api/contas/{contas['central1']['id']}", json={"ativo": False}).json()["ativo"] is False
    assert central.get("/api/listagens").status_code == 401
    assert central.post("/api/auth/entrar", json={"utilizador": "central1", "palavra_passe": "central-123"}).status_code == 403
    r = sem_sessao.patch(f"/api/contas/{contas['admin']['id']}", json={"ativo": False})
    assert r.status_code == 400 and "própria conta" in r.json()["detail"]["mensagem"]


def test_US12_administrador_repoe_o_pin_e_o_utilizador_muda_a_sua_palavra_passe(sem_sessao):
    mot = _contas(sem_sessao)
    sem_sessao.post("/api/auth/entrar", json={"utilizador": ADMIN["utilizador"], "palavra_passe": ADMIN["palavra_passe"]})
    conta = [c for c in sem_sessao.get("/api/contas").json() if c["perfil"] == "motorista"][0]
    assert sem_sessao.patch(f"/api/contas/{conta['id']}", json={"segredo": "7305"}).status_code == 200
    sem_sessao.post("/api/auth/sair")
    assert sem_sessao.get("/api/auth/eu").status_code == 401
    assert sem_sessao.post("/api/auth/entrar-motorista", json={"motorista_id": mot["motorista_id"], "pin": "7305"}).status_code == 200
    sem_sessao.post("/api/auth/entrar", json={"utilizador": "central1", "palavra_passe": "central-123"})
    assert sem_sessao.post("/api/auth/palavra-passe", json={"atual": "errada-123", "nova": "nova-palavra"}).status_code == 401
    assert sem_sessao.post("/api/auth/palavra-passe", json={"atual": "central-123", "nova": "nova-palavra"}).status_code == 200
    assert sem_sessao.get("/api/listagens").status_code == 200      # continua com sessão
    sem_sessao.post("/api/auth/sair")
    assert sem_sessao.post("/api/auth/entrar", json={"utilizador": "central1", "palavra_passe": "nova-palavra"}).status_code == 200


def test_US12_conta_de_motorista_liga_ao_motorista_do_horario(cliente):
    cliente.post("/api/horario-semanal/exemplo")
    r = cliente.post("/api/contas", json={"perfil": "motorista", "nome": "Motorista C", "segredo": "5093"}).json()
    semanal = {m["motorista"]: m["motorista_id"] for m in cliente.get("/api/horario-semanal").json()}
    assert r["motorista_id"] == semanal["Motorista C"]
    assert cliente.post("/api/contas", json={"perfil": "motorista", "nome": "Motorista C", "segredo": "5094"}).status_code == 409


def test_NF03_sessao_expirada_deixa_de_valer(sem_sessao, monkeypatch):
    com_sessao_de_administrador(sem_sessao)
    sem_sessao.app.state.con.execute("UPDATE sessao SET expira_em='2000-01-01T00:00:00'")
    assert sem_sessao.get("/api/listagens").status_code == 401


def test_NF03_hash_verifica_e_recusa():
    h = autenticacao.hash_segredo("abc12345")
    assert autenticacao.segredo_certo("abc12345", h) and not autenticacao.segredo_certo("abc12346", h)
    assert autenticacao.hash_segredo("abc12345") != h          # sal diferente em cada hash

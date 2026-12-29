"""Implantação (Sprint 3): sal secreto fora do repositório, cópia do sal e endereço do servidor na rede."""
from backend.app import config
from backend.app.dados.bd import copia_de_seguranca, sal_do_servidor
from backend.app.dominio.pseudonimizacao import chave_utente, pseudonimo


def test_sal_secreto_e_criado_ao_lado_da_base_de_dados_e_mantem_se(tmp_path):
    bd = tmp_path / "rotacerta.db"
    sal = sal_do_servidor(bd)
    assert (tmp_path / "rotacerta.sal").read_text().strip() == sal
    assert len(sal) == 64 and sal != config.SAL_DEMONSTRACAO
    assert sal_do_servidor(bd) == sal                       # no arranque seguinte é o mesmo
    assert sal_do_servidor(tmp_path / "outra.db") != sal     # cada instalação tem o seu
    assert sal_do_servidor(":memory:") is None


def test_pseudonimos_dependem_do_sal(monkeypatch):
    monkeypatch.setattr(config, "SAL_PSEUDONIMO", "sal-a")
    a = (pseudonimo("Maria Silva", "Rua X 1"), chave_utente("Maria Silva"))
    monkeypatch.setattr(config, "SAL_PSEUDONIMO", "sal-b")
    b = (pseudonimo("Maria Silva", "Rua X 1"), chave_utente("Maria Silva"))
    assert a[0] != b[0] and a[1] != b[1]


def test_arranque_com_ficheiro_usa_o_sal_do_servidor(tmp_path, monkeypatch):
    from backend.app.main import criar_app
    monkeypatch.delenv("ROTACERTA_SAL", raising=False)
    monkeypatch.setattr(config, "SAL_PSEUDONIMO", config.SAL_DEMONSTRACAO)
    criar_app(tmp_path / "rotacerta.db")
    assert config.SAL_PSEUDONIMO == (tmp_path / "rotacerta.sal").read_text().strip()


def test_copia_de_seguranca_leva_tambem_o_sal(tmp_path):
    from backend.app.dados.bd import ligar
    bd = tmp_path / "rotacerta.db"
    ligar(bd).close()
    sal = sal_do_servidor(bd)
    copia = copia_de_seguranca(bd)
    assert (copia.parent / "rotacerta.sal").read_text().strip() == sal


def test_endereco_do_servidor_para_as_ligacoes_dos_motoristas(sem_sessao, monkeypatch):
    assert sem_sessao.get("/api/auth/estado").json()["endereco_publico"] is None
    monkeypatch.setattr(config, "ENDERECO_PUBLICO", "http://192.168.1.50:8000")
    assert sem_sessao.get("/api/auth/estado").json()["endereco_publico"] == "http://192.168.1.50:8000"

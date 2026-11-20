"""US01 (importar SGTD) e US02 (importar Decimal)."""
import pytest

from backend.app.dominio.leitores import ErroImportacao, ler_decimal, ler_sgtd
from conftest import EXEMPLOS

CAB_SGTD = "Viatura;Motorista;Utente;Posição;Origem;Destino;D.H. Ida;Retorno;D.H. Retorno;Embarque/Morada\n"


def test_US01_importa_ficheiro_sgtd_valido():
    servicos = ler_sgtd((EXEMPLOS / "sgtd_2026-12-04.csv").read_bytes())
    assert len(servicos) == 24
    s = servicos[0]
    assert s.origem == "Serzedo" and s.destino == "Hospital da Prelada"
    assert s.hora_ida == 9 * 60 + 30 and s.tem_retorno and s.hora_retorno == 11 * 60 + 30
    assert s.morada_embarque.endswith("Serzedo")


def test_US02_importa_ficheiro_decimal_no_mesmo_formato_interno():
    decimal = ler_decimal((EXEMPLOS / "decimal_2026-12-04.csv").read_bytes())
    sgtd = ler_sgtd((EXEMPLOS / "sgtd_2026-12-04.csv").read_bytes())
    assert len(decimal) == 10
    assert type(decimal[0]) is type(sgtd[0])
    assert vars(decimal[0]).keys() == vars(sgtd[0]).keys()
    assert decimal[2].mobilidade == "cadeira"


def test_US01_ficheiro_invalido_indica_linha_e_campo():
    conteudo = (CAB_SGTD + ";;Ana;Sentado;Canelas;IPO Porto;04/12/2026 09:30;Não;;Rua A 1, Canelas\n"
                ";;Rui;Sentado;Madalena;IPO Porto;25:99;Não;;Rua B 2, Madalena\n").encode()
    with pytest.raises(ErroImportacao) as e:
        ler_sgtd(conteudo)
    assert e.value.erros[0].linha == 3
    assert e.value.erros[0].campo == "D.H. Ida"


def test_US01_coluna_em_falta_e_rejeitada():
    with pytest.raises(ErroImportacao) as e:
        ler_sgtd("Utente;Origem\nAna;Canelas\n".encode())
    assert any(x.campo == "Destino" for x in e.value.erros)


def test_US01_ficheiro_invalido_nao_importa_nada(cliente):
    conteudo = (CAB_SGTD + ";;Ana;Sentado;Canelas;IPO Porto;04/12/2026 09:30;Talvez;;Rua A 1, Canelas\n").encode()
    r = cliente.post("/api/listagens", files={"ficheiro": ("x.csv", conteudo)}, data={"fonte": "sgtd"})
    assert r.status_code == 400
    assert r.json()["detail"]["erros"][0] == {"linha": 2, "campo": "Retorno",
                                              "mensagem": "valor inválido 'Talvez' (use Sim ou Não)"}
    assert cliente.get("/api/listagens").json() == []


def test_US01_importar_duas_vezes_nao_duplica(cliente):
    conteudo = (EXEMPLOS / "sgtd_2026-12-04.csv").read_bytes()
    r1 = cliente.post("/api/listagens", files={"ficheiro": ("a.csv", conteudo)}, data={"fonte": "sgtd"})
    r2 = cliente.post("/api/listagens", files={"ficheiro": ("a.csv", conteudo)}, data={"fonte": "sgtd"})
    assert r1.json()["duplicada"] is False and r2.json()["duplicada"] is True
    assert len(cliente.get("/api/listagens").json()) == 1
    assert len(cliente.get("/api/listagens/1/servicos").json()) == 24

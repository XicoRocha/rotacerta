"""US01/US02/US21 — importar a listagem: formato RotaCerta (CSV/JSON) e reconhecimento automático do formato."""
import json

import pytest

from backend.app.conversores import ErroImportacao, converter
from backend.app.conversores.rotacerta import COLUNAS, ler_formato_rotacerta
from conftest import EXEMPLOS

CAB = ";".join(COLUNAS) + "\n"


def linha(**v):
    base = dict(data="04/12/2026", processo="1", utente="Ana Teste", rua="Rua A", porta="1", andar="",
                codigo_postal="4410-001", freguesia="Canelas", origem="casa", destino="IPO Porto",
                hora_recolha="", hora_consulta="09:30", regresso="Não", hora_regresso="", mobilidade="sentado",
                acompanhante="Não")
    base.update(v)
    return ";".join(base[c] for c in COLUNAS) + "\n"


def test_US21_le_o_formato_rotacerta_csv():
    servicos, data, avisos = ler_formato_rotacerta((EXEMPLOS / "rotacerta_2026-12-04.csv").read_bytes())
    assert len(servicos) == 24 and data == "2026-12-04" and avisos == []
    s = servicos[0]
    assert s.origem == "casa" and s.destino == "Hospital da Prelada" and s.processo == "1001"
    assert s.hora_ida == 9 * 60 + 30 and s.tem_retorno and s.hora_retorno == 11 * 60 + 30
    assert (s.morada.rua, s.morada.porta, s.morada.codigo_postal, s.morada.freguesia) == \
        ("Rua do Calvário", "54", "4400-101", "Serzedo")


def test_US21_json_e_csv_dao_o_mesmo_resultado():
    csv_ = (CAB + linha(regresso="Sim", hora_regresso="11:30", hora_recolha="08:45")).encode()
    obj = {"data": "2026-12-04", "servicos": [dict(processo="1", utente="Ana Teste", rua="Rua A", porta="1",
           codigo_postal="4410-001", freguesia="Canelas", origem="casa", destino="IPO Porto", hora_recolha="08:45",
           hora_consulta="09:30", regresso=True, hora_regresso="11:30", mobilidade="sentado", acompanhante=False)]}
    a, _, _ = ler_formato_rotacerta(csv_)
    b, data, _ = ler_formato_rotacerta(json.dumps(obj).encode())
    assert data == "2026-12-04"
    for campo in ("hora_ida", "hora_retorno", "tem_retorno", "hora_recolha", "utente_ref", "utente_chave"):
        assert getattr(a[0], campo) == getattr(b[0], campo), campo


def test_US21_formato_reconhecido_sozinho():
    assert converter((EXEMPLOS / "rotacerta_2026-12-04.csv").read_bytes()).fonte == "rotacerta"
    assert converter((EXEMPLOS / "listagem_transportados_2026-12-04.pdf").read_bytes()).fonte == "decimal_pdf"
    assert converter(b'{"servicos": []}'.replace(b"[]", b'[{"utente":"A","origem":"casa","destino":"IPO Porto",'
                                                       b'"rua":"Rua A","freguesia":"Canelas","hora_consulta":"09:00"}]')).fonte == "rotacerta"
    with pytest.raises(ErroImportacao) as e:
        converter("Viatura;Motorista;Utente;Posição\n1;2;3;4\n".encode())
    assert "formato não reconhecido" in e.value.erros[0].mensagem


def test_US21_linha_invalida_indica_linha_e_campo():
    with pytest.raises(ErroImportacao) as e:
        ler_formato_rotacerta((CAB + linha() + linha(hora_consulta="25:99")).encode())
    assert (e.value.erros[0].linha, e.value.erros[0].campo) == (3, "hora_consulta")


def test_US21_casa_sem_rua_ou_sem_freguesia_e_rejeitada():
    with pytest.raises(ErroImportacao) as e:
        ler_formato_rotacerta((CAB + linha(rua="", codigo_postal="", freguesia="")).encode())
    assert {x.campo for x in e.value.erros} == {"rua", "freguesia"}


def test_US21_coluna_em_falta_e_rejeitada():
    with pytest.raises(ErroImportacao) as e:
        ler_formato_rotacerta("utente;origem\nAna;casa\n".encode())
    assert any(x.campo == "destino" for x in e.value.erros)


def test_US21_regresso_em_linha_propria_e_regresso_sem_hora():
    servicos, _, avisos = ler_formato_rotacerta((CAB + linha(origem="IPO Porto", destino="casa", hora_recolha="12:00",
                                                             hora_consulta="") +
                                                 linha(regresso="Sim", hora_regresso="")).encode())
    assert servicos[0].hora_ida == 12 * 60 and servicos[0].destino_e_casa and not servicos[0].tem_retorno
    assert not servicos[1].tem_retorno and len(avisos) == 1


def test_US01_ficheiro_invalido_nao_importa_nada(cliente):
    r = cliente.post("/api/listagens", files={"ficheiro": ("x.csv", (CAB + linha(regresso="Talvez")).encode())})
    assert r.status_code == 400
    assert r.json()["detail"]["erros"][0] == {"linha": 2, "campo": "regresso",
                                              "mensagem": "valor inválido 'Talvez' (use Sim ou Não)"}
    assert cliente.get("/api/listagens").json() == []


def test_US01_importar_duas_vezes_nao_duplica(cliente):
    conteudo = (EXEMPLOS / "rotacerta_2026-12-04.csv").read_bytes()
    r1 = cliente.post("/api/listagens", files={"ficheiro": ("a.csv", conteudo)})
    r2 = cliente.post("/api/listagens", files={"ficheiro": ("a.csv", conteudo)})
    assert r1.json()["duplicada"] is False and r2.json()["duplicada"] is True
    assert len(cliente.get("/api/listagens").json()) == 1
    assert len(cliente.get("/api/listagens/1/servicos").json()) == 24


def test_US21_entrada_json_pela_api_e_modelo_disponivel(cliente):
    corpo = {"data": "2026-12-04", "servicos": [{"processo": "77", "utente": "Ana Teste", "rua": "Rua A", "porta": "1",
             "freguesia": "Canelas", "origem": "casa", "destino": "IPO Porto", "hora_consulta": "10:00",
             "regresso": "Sim", "hora_regresso": "12:00"}]}
    r = cliente.post("/api/listagens/json", json=corpo)
    assert r.status_code == 201 and r.json()["n_pernas"] == 2 and r.json()["fonte"] == "rotacerta"
    modelo = cliente.get("/api/formato/modelo.csv")
    assert modelo.status_code == 200 and "codigo_postal" in modelo.text
    servicos, _, _ = ler_formato_rotacerta(modelo.content)          # o modelo é ele próprio válido
    assert len(servicos) == 3

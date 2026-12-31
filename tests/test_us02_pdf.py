"""US01/US02 — importar a "Listagem de Transportados" em PDF (formato exportado pelo software da Decimal).

O PDF de exemplo é fictício e gerado por ferramentas/gerar_pdf_exemplo.py com o mesmo formato do real.
"""
import pytest

from backend.app.conversores.decimal_pdf import ler_listagem_pdf
from backend.app.conversores import ErroImportacao
from backend.app.dominio.pernas import gerar_pernas
from conftest import EXEMPLOS

PDF = EXEMPLOS / "listagem_transportados_2026-12-04.pdf"


@pytest.fixture(scope="module")
def lido():
    return ler_listagem_pdf(PDF.read_bytes())


def test_US02_pdf_le_a_listagem_de_transportados(lido):
    servicos, data, _ = lido
    assert len(servicos) == 12 and data == "2026-12-04"
    s = servicos[0]
    assert s.origem == "Serzedo" and s.destino == "Clínica de Hemodiálise Gaia Sul"
    assert s.origem_e_casa and not s.destino_e_casa
    assert s.hora_ida == 8 * 60 + 30       # chegar até à H. Consulta
    assert s.tem_retorno and s.hora_retorno == 11 * 60 + 30
    assert servicos[1].mobilidade == "cadeira"


def test_US02_pdf_regresso_em_linha_propria_e_uma_so_perna(lido):
    servicos, _, _ = lido
    regresso = servicos[4]                 # Proc. 9004, Hosp. S. João -> casa
    pernas = gerar_pernas(regresso)
    assert len(pernas) == 1 and pernas[0].tipo == "retorno"
    assert pernas[0].recolha == "Hosp. S. João" and pernas[0].recolha_min == 12 * 60
    assert sum(len(gerar_pernas(s)) for s in servicos) == 18


def test_US02_pdf_regresso_sem_hora_marcada_gera_aviso(lido):
    servicos, _, avisos = lido
    assert len(avisos) == 1 and "Proc. 9003" in avisos[0]
    assert [p.tipo for p in gerar_pernas(servicos[2])] == ["ida"]


def test_US02_pdf_importado_pela_api_fica_pronto_a_distribuir(cliente):
    r = cliente.post("/api/listagens", files={"ficheiro": ("listagem.pdf", PDF.read_bytes(), "application/pdf")},
                     data={"fonte": "pdf"})
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["n_servicos"] == 12 and j["n_pernas"] == 18 and j["data"] == "2026-12-04"
    assert j["moradas_por_confirmar"] == 0     # hospitais conhecidos (também pelos nomes curtos) e moradas confirmadas
    assert len(j["avisos"]) == 1
    cliente.post("/api/turnos/exemplo")
    d = cliente.post(f"/api/listagens/{j['id']}/distribuir", json={}).json()
    assert d["por_atribuir"] == []
    assert sum(r["n_viagens"] for r in d["rotas"]) == 18


def test_US02_pdf_acompanhante_ocupa_um_lugar(cliente):
    cliente.post("/api/listagens/exemplo?fonte=pdf")
    con = cliente.app.state.con
    cargas = [r[0] for r in con.execute("""SELECT e.carga FROM perna e JOIN servico s ON s.id = e.servico_id
                                         JOIN ponto p ON p.id = e.entrega_ponto_id WHERE p.nome = 'IPO Porto'""")]
    assert cargas == [2]                   # Proc. 9005: utente sentado + acompanhante


def test_US02_ficheiro_de_formato_desconhecido_e_recusado(cliente):
    r = cliente.post("/api/listagens", files={"ficheiro": ("x.csv", b"a;b\n1;2\n", "text/csv")})
    assert r.status_code == 400 and "formato não reconhecido" in r.text


def test_US02_pdf_danificado_e_recusado():
    with pytest.raises(ErroImportacao) as e:
        ler_listagem_pdf(b"%PDF-1.4 isto nao e um pdf")
    assert "PDF" in e.value.erros[0].mensagem


def test_US12_pdf_telefones_nunca_sao_guardados_e_o_nome_so_no_servico_do_dia(cliente):
    cliente.post("/api/listagens/exemplo?fonte=pdf")
    con = cliente.app.state.con
    for (tabela,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
        for linha in con.execute(f"SELECT * FROM {tabela}").fetchall():
            d = dict(linha)
            d.pop("utente_nome", None)   # o nome só pode estar aqui (e é apagado depois do serviço)
            texto = " ".join(str(v) for v in d.values())
            assert "Fictício PDF" not in texto and "9000000" not in texto


def test_US02_pdf_guarda_o_processo_e_a_hora_marcada_de_recolha(lido):
    servicos, _, _ = lido
    s = servicos[0]                                   # Proc. 9001: sair às 08:00 para a consulta das 08:30
    assert s.processo == "9001" and s.hora_recolha == 8 * 60
    ida = gerar_pernas(s)[0]
    assert ida.recolha_min == 8 * 60 - 15             # não ir buscar o utente mais de 15 min antes da hora marcada
    assert servicos[4].hora_recolha is None           # regresso: a hora já é a da recolha na clínica


def test_US02_rota_mostra_o_processo_e_a_hora_marcada(cliente):
    cliente.post("/api/listagens/exemplo?fonte=pdf")
    cliente.post("/api/turnos/exemplo")
    rota = cliente.post("/api/listagens/1/distribuir", json={}).json()["rotas"][0]
    paragens = cliente.get(f"/api/rotas/{rota['id']}").json()["paragens"]
    assert all(p["utente_ref"].startswith("Proc. 9") for p in paragens)
    assert all(p["marcado"] for p in paragens if p["acao"] == "recolha" or p["tipo"] == "ida")
    for p in paragens:                                # a hora prevista respeita o que a listagem marca
        if p["marcado"].startswith("consulta"):
            assert p["hora_prevista"] <= p["marcado"][-5:]


def test_US02_importar_de_novo_mantem_as_moradas_confirmadas(cliente):
    def enviar(substituir):
        return cliente.post("/api/listagens", files={"ficheiro": ("l.pdf", PDF.read_bytes(), "application/pdf")},
                            data={"fonte": "pdf", "substituir": str(substituir).lower()})
    primeira = enviar(False).json()
    assert enviar(False).json()["duplicada"] is True
    nova = enviar(True)
    assert nova.status_code == 201 and nova.json()["duplicada"] is False and primeira["n_servicos"] == nova.json()["n_servicos"]
    assert len(cliente.get("/api/listagens").json()) == 1
    assert nova.json()["moradas_por_confirmar"] == 0

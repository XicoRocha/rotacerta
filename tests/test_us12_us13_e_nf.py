"""US12 (privacidade), US13 (resumo para a direção) e requisitos não funcionais."""
import time

from backend.app.dominio import distancias
from backend.app.dominio.pseudonimizacao import pseudonimo


def test_US12_nomes_dos_utentes_nunca_sao_guardados(cliente):
    cliente.post("/api/listagens/exemplo?fonte=sgtd")
    con = cliente.app.state.con
    tabelas = [t[0] for t in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    for t in tabelas:
        for linha in con.execute(f"SELECT * FROM {t}"):
            assert "Utente Fictício" not in " ".join(str(v) for v in tuple(linha))


def test_US12_pseudonimo_estavel_e_distinto():
    assert pseudonimo("Ana Silva", "Rua A 1") == pseudonimo("ana silva ", "Rua A 1")
    assert pseudonimo("Ana Silva", "Rua A 1") != pseudonimo("Ana Silva", "Rua B 2")
    assert pseudonimo("Ana Silva", "Rua A 1").startswith("U-")


def test_US13_resumo_diario_por_motorista(dia_distribuido):
    c, r = dia_distribuido
    resumo = c.get("/api/relatorios/diario?data=2026-12-04").json()
    assert len(resumo["motoristas"]) == 5
    assert resumo["total_viagens"] == sum(m["viagens"] for m in resumo["motoristas"]) == 39
    assert resumo["desequilibrio_min"] <= resumo["limite_min"]


def test_US13_dia_sem_distribuicao_devolve_404(cliente):
    assert cliente.get("/api/relatorios/diario?data=2026-01-01").status_code == 404


def test_NF01_distribuicao_de_um_dia_em_menos_de_60_segundos(cliente):
    cliente.post("/api/listagens/exemplo?fonte=sgtd")
    cliente.post("/api/turnos/exemplo")
    t = time.time()
    assert cliente.post("/api/listagens/1/distribuir", json={}).status_code == 200
    assert time.time() - t < 60


def test_NF02_osrm_indisponivel_usa_calculo_local(monkeypatch):
    monkeypatch.setattr(distancias.config, "OSRM_URL", "http://127.0.0.1:9")   # porta fechada
    distancias._cache.clear()
    km, mins = distancias.matriz([(41.10, -8.60), (41.18, -8.60)])
    assert 10 < km[0][1] < 13 and mins[0][1] > 0


def test_NF10_matriz_de_distancias_fica_em_cache():
    distancias._cache.clear()
    pts = [(41.10, -8.60), (41.18, -8.60)]
    assert distancias.matriz(pts) is distancias.matriz(pts)


def test_haversine_porto_lisboa():
    assert 270 < distancias.haversine_km((41.1496, -8.6109), (38.7223, -9.1393)) < 280

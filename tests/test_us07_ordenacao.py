"""US07 — ordenar a rota respeitando horas de consulta e capacidade."""
import itertools

from backend.app.dominio.distancias import km_estrada
from backend.app.dominio.distribuicao import ordenar_rota
from backend.app.dominio.modelos import Local, PernaParaOtimizar, TurnoParaOtimizar

Q = (41.0961, -8.6376)


def _km(ordem):
    pts = [Q] + ordem + [Q]
    return sum(km_estrada(a, b) for a, b in zip(pts, pts[1:]))


def _forca_bruta(pernas):
    """Melhor ordem possível testando todas as permutações com recolha antes da entrega."""
    nos = [(k, a) for k in range(len(pernas)) for a in ("r", "e")]
    melhor = None
    for perm in itertools.permutations(nos):
        vistos = set()
        ok = True
        for k, a in perm:
            if a == "e" and k not in vistos:
                ok = False
                break
            vistos.add(k)
        if not ok:
            continue
        pts = [((pernas[k].recolha if a == "r" else pernas[k].entrega).lat,
                (pernas[k].recolha if a == "r" else pernas[k].entrega).lon) for k, a in perm]
        d = _km(pts)
        melhor = d if melhor is None or d < melhor else melhor
    return melhor


PERNAS = [
    PernaParaOtimizar(1, Local(41.0797, -8.6015), Local(41.1833, -8.6023)),
    PernaParaOtimizar(2, Local(41.1110, -8.6495), Local(41.1795, -8.6035)),
    PernaParaOtimizar(3, Local(41.0630, -8.6330), Local(41.1070, -8.5920)),
]
TURNO = TurnoParaOtimizar(1, 7 * 60, 15 * 60, 4)


def test_US07_recolha_sempre_antes_da_entrega():
    rota = ordenar_rota(PERNAS, TURNO, tempo_s=1).rotas[0]
    vistos = set()
    for p in rota.paragens:
        if p.acao == "entrega":
            assert p.perna_id in vistos
        vistos.add(p.perna_id)


def test_US07_chega_ao_hospital_ate_a_hora_da_consulta():
    perna = PernaParaOtimizar(1, Local(41.0797, -8.6015), Local(41.1833, -8.6023), entrega_min=510, entrega_max=570)
    rota = ordenar_rota([perna], TURNO, tempo_s=1).rotas[0]
    entrega = [p for p in rota.paragens if p.acao == "entrega"][0]
    assert 510 <= entrega.minuto <= 570


def test_US07_nao_e_pior_do_que_forca_bruta_em_casos_pequenos():
    rota = ordenar_rota(PERNAS, TURNO, tempo_s=2).rotas[0]
    assert rota.km <= round(_forca_bruta(PERNAS), 1) + 0.1

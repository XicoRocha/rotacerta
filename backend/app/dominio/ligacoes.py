"""US08 e US11 — ligação de navegação para o telemóvel do motorista.

Só leva coordenadas, nunca nomes nem moradas (NF02). O Google Maps aceita no máximo
9 paragens intermédias por ligação, por isso as rotas longas são partidas em troços.
"""
from urllib.parse import urlencode

MAX_PARAGENS_INTERMEDIAS = 9


def _c(p) -> str:
    return f"{p[0]:.6f},{p[1]:.6f}"


def ligacoes_navegacao(pontos) -> list:
    """pontos: [(lat, lon), ...] pela ordem da rota (incluindo partida e chegada)."""
    if len(pontos) < 2:
        return []
    troco = MAX_PARAGENS_INTERMEDIAS + 1
    ligacoes = []
    inicio = 0
    while inicio < len(pontos) - 1:
        fim = min(inicio + troco, len(pontos) - 1)
        parte = pontos[inicio:fim + 1]
        q = {"api": "1", "origin": _c(parte[0]), "destination": _c(parte[-1]), "travelmode": "driving"}
        if len(parte) > 2:
            q["waypoints"] = "|".join(_c(p) for p in parte[1:-1])
        ligacoes.append("https://www.google.com/maps/dir/?" + urlencode(q, safe=",|"))
        inicio = fim
    return ligacoes

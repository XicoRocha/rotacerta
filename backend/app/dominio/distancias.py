"""Distâncias e tempos de viagem.

Por omissão usa-se a distância em linha reta (haversine) × fator de estrada e uma
velocidade média urbana. Se ROTACERTA_OSRM_URL estiver definido, pede a matriz ao
OSRM local; se o OSRM falhar, volta ao cálculo local (a aplicação nunca para).
"""
import json
import math
import urllib.request

from .. import config

RAIO_TERRA_KM = 6371.0


def haversine_km(a, b) -> float:
    """Distância em linha reta entre (lat, lon) a e b, em km."""
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * RAIO_TERRA_KM * math.asin(math.sqrt(h))


def km_estrada(a, b) -> float:
    return haversine_km(a, b) * config.FATOR_ESTRADA


def minutos_viagem(km: float) -> int:
    return int(round(km / config.VELOCIDADE_MEDIA_KMH * 60))


def matriz_local(pontos):
    """Devolve (km[i][j], minutos[i][j]) para a lista de pontos (lat, lon)."""
    n = len(pontos)
    km = [[0.0] * n for _ in range(n)]
    mins = [[0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i != j:
                km[i][j] = km_estrada(pontos[i], pontos[j])
                mins[i][j] = minutos_viagem(km[i][j])
    return km, mins


def matriz_osrm(pontos, url: str, timeout: float = 5.0):
    coords = ";".join(f"{lon},{lat}" for lat, lon in pontos)
    pedido = f"{url.rstrip('/')}/table/v1/driving/{coords}?annotations=distance,duration"
    with urllib.request.urlopen(pedido, timeout=timeout) as r:
        dados = json.load(r)
    km = [[d / 1000 for d in linha] for linha in dados["distances"]]
    mins = [[int(round(s / 60)) for s in linha] for linha in dados["durations"]]
    return km, mins


# cache em memória: o mesmo conjunto de pontos não é recalculado (NF10)
_cache = {}


def matriz(pontos):
    chave = tuple((round(a, 5), round(b, 5)) for a, b in pontos)
    if chave in _cache:
        return _cache[chave]
    resultado = None
    if config.OSRM_URL:
        try:
            resultado = matriz_osrm(pontos, config.OSRM_URL)
        except Exception:
            resultado = None  # OSRM indisponível: usar cálculo local
    if resultado is None:
        resultado = matriz_local(pontos)
    if len(_cache) > 200:
        _cache.clear()
    _cache[chave] = resultado
    return resultado

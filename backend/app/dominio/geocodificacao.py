"""US06 — localizar moradas e pontos fixos.

Ordem de resolução:
1. o texto é um ponto fixo (hospital/clínica) -> coordenadas da tabela, confiança alta;
2. a morada já foi confirmada antes (cache) -> confiança alta;
3. encontra-se a freguesia na morada -> centro aproximado da freguesia, confiança BAIXA
   (a centralista tem de confirmar no mapa);
4. nada encontrado -> sem localização (o serviço não pode ser distribuído).

O Nominatim instalado localmente fica para o Sprint 3 (ver documentação "as built").
"""
import hashlib
import unicodedata
from dataclasses import dataclass
from typing import Optional

# Pontos fixos de destino (coordenadas aproximadas, a confirmar pelo administrador — US15)
PONTOS_FIXOS = {
    "Hospital de São João": (41.1833, -8.6023),
    "Hospital Santos Silva": (41.1070, -8.5920),
    "IPO Porto": (41.18234, -8.60605),
    "Hospital da Prelada": (41.1730, -8.6380),
    "Clínica de Hemodiálise Gaia Sul": (41.0900, -8.6050),
    # Instituições da listagem real (coordenadas do OpenStreetMap; confirmar no mapa se necessário)
    "Clinica Hemo-Atlântico": (41.07199, -8.62541),       # Diaverum, R. Salvador Brandão 99, Gulpilhares
    "Centro Dia Salvador Brandão": (41.07199, -8.62541),  # Rua de Salvador Brandão, Gulpilhares
    "Clinica Nephrocare": (41.11280, -8.59933),           # R. Fernando Lopes Vieira, Mafamude
    "Clinica Central de Gaia": (41.13135, -8.60648),      # Av. da República 819
    "Clinica FisioAvenida": (41.13089, -8.60679),         # Av. da República 856
    "Lar Santa Isabel": (41.11202, -8.60173),             # Rua de Santa Isabel, Mafamude
    "SASU do Barão do Corvo": (41.12652, -8.62517),       # Centro de Saúde de Barão do Corvo
}

# Outros nomes do mesmo ponto fixo, tal como aparecem nas listagens
ALIASES = {
    "Hosp. S. João": "Hospital de São João",
    "Hospital S. João": "Hospital de São João",
    "CHVNG Unidade I (Gaia I)": "Hospital Santos Silva",
    "CHVNG Unidade I": "Hospital Santos Silva",
    "I.P.O Porto": "IPO Porto",
    "Instituto Português de Oncologia do Porto": "IPO Porto",
}

# Centros aproximados das freguesias de Vila Nova de Gaia usadas nos dados de exemplo
FREGUESIAS = {
    "Arcozelo": (41.0630, -8.6330), "Canelas": (41.0797, -8.6015), "Canidelo": (41.1260, -8.6440),
    "Grijó": (41.0300, -8.5800), "Gulpilhares": (41.0820, -8.6430), "Madalena": (41.1110, -8.6495),
    "Mafamude": (41.1250, -8.6090), "Oliveira do Douro": (41.1170, -8.5850), "Pedroso": (41.0700, -8.5600),
    "Perosinho": (41.0640, -8.5920), "Serzedo": (41.0530, -8.6100), "Valadares": (41.0930, -8.6330),
    "Santa Marinha": (41.1360, -8.6150), "Afurada": (41.1430, -8.6460), "Avintes": (41.1080, -8.5520),
    "São Félix da Marinha": (41.0350, -8.6380),
    "Vilar de Andorinho": (41.1020, -8.5790), "Vilar do Paraíso": (41.1130, -8.6270),
}


def normalizar(texto: str) -> str:
    """Minúsculas, sem acentos e sem espaços repetidos (para comparar textos)."""
    t = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()
    return " ".join(t.replace(",", " ").split())


@dataclass
class Localizacao:
    lat: Optional[float]
    lon: Optional[float]
    confianca: str          # alta | baixa | nenhuma
    tipo: str               # fixo | casa
    nome: str


def ponto_fixo(texto: str) -> Optional[str]:
    """Devolve o nome do ponto fixo se o texto corresponder a um hospital/clínica conhecido."""
    alvo = normalizar(texto)
    sem_pontos = alvo.replace(".", "").replace(" ", "")
    for alias, nome in ALIASES.items():
        if normalizar(alias) == alvo or normalizar(alias).replace(".", "").replace(" ", "") == sem_pontos:
            return nome
    for nome in PONTOS_FIXOS:
        if normalizar(nome) == alvo or normalizar(nome) in alvo:
            return nome
    return None


def e_ponto_fixo(texto: str) -> bool:
    if ponto_fixo(texto):
        return True
    alvo = normalizar(texto)
    return any(p in alvo for p in ("hospital", "clinica", "centro de saude", "ipo", "unidade de saude"))


def freguesia_na_morada(morada: str) -> Optional[str]:
    alvo = normalizar(morada)
    # nomes mais longos primeiro ("Vilar do Paraíso" antes de "Vilar")
    for nome in sorted(FREGUESIAS, key=len, reverse=True):
        if normalizar(nome) in alvo:
            return nome
    return None


def localizar(texto: str, cache: dict) -> Localizacao:
    """cache: {morada_normalizada: (lat, lon)} com as moradas já confirmadas."""
    fixo = ponto_fixo(texto)
    if fixo:
        lat, lon = PONTOS_FIXOS[fixo]
        return Localizacao(lat, lon, "alta", "fixo", fixo)
    chave = normalizar(texto)
    if chave in cache:
        lat, lon = cache[chave]
        return Localizacao(lat, lon, "alta", "casa", texto)
    freg = freguesia_na_morada(texto)
    if freg:
        lat, lon = FREGUESIAS[freg]
        # pequeno desvio estável para os pinos não ficarem todos em cima uns dos outros
        h = hashlib.md5(chave.encode()).digest()
        lat += (h[0] - 128) / 128 * 0.004
        lon += (h[1] - 128) / 128 * 0.004
        return Localizacao(round(lat, 6), round(lon, 6), "baixa", "casa", texto)
    return Localizacao(None, None, "nenhuma", "casa", texto)

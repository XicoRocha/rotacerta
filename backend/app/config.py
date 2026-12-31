"""Configuração do RotaCerta.

Os valores podem ser alterados com variáveis de ambiente, sem mexer no código.
"""
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]

# Base de dados SQLite (um ficheiro local; nunca vai para o repositório)
CAMINHO_BD = Path(os.environ.get("ROTACERTA_BD", RAIZ / "rotacerta.db"))

# Pasta com a interface web
PASTA_FRONTEND = RAIZ / "frontend"
PASTA_EXEMPLOS = RAIZ / "dados_exemplo"

# Ponto de partida e chegada das viaturas (quartel da AHBVV, coordenadas aproximadas)
QUARTEL = {"nome": "Quartel", "lat": 41.0961, "lon": -8.6376}

# Serviços externos opcionais. Se não estiverem definidos, usa-se o cálculo local.
# (OSRM e Nominatim instalados no servidor da corporação ficam para o Sprint 3.)
OSRM_URL = os.environ.get("ROTACERTA_OSRM_URL")  # ex.: http://localhost:5000

# Parâmetros do cálculo de tempos quando não há OSRM
FATOR_ESTRADA = 1.3          # distância por estrada ≈ 1,3 × distância em linha reta
VELOCIDADE_MEDIA_KMH = 32    # média urbana em Gaia/Porto
MINUTOS_POR_PARAGEM = 5      # tempo para entrar/sair um utente

# Distribuição
LIMITE_DESEQUILIBRIO_MIN = 45    # diferença máxima de trabalho entre motoristas do mesmo turno
TEMPO_MAX_OTIMIZACAO_S = 20      # tempo MÁXIMO por distribuição (pára antes se já estiver equilibrado)

# Sal da pseudonimização (mudar em produção)
SAL_DEMONSTRACAO = "rotacerta-demo"
# Sal secreto dos pseudónimos dos utentes. Em produção vem de ROTACERTA_SAL ou do ficheiro rotacerta.sal criado
# sozinho ao lado da base de dados na primeira vez (main.py); "rotacerta-demo" só para testes e exemplos.
SAL_PSEUDONIMO = os.environ.get("ROTACERTA_SAL", SAL_DEMONSTRACAO)

# Nome do utente (decisão do Sprint 3): o motorista vê-o na sua rota; é apagado da base de dados quando o
# serviço tem mais de DIAS_NOME_UTENTE dias (1 = fica até ao fim do dia seguinte, por causa dos regressos tardios)
DIAS_NOME_UTENTE = int(os.environ.get("ROTACERTA_DIAS_NOME", "1"))

# Login (US12/NF03)
SESSAO_HORAS = 12                 # central, direção e administrador
SESSAO_MOTORISTA_DIAS = 30        # o motorista fica com a sessão aberta no telemóvel
TENTATIVAS_ANTES_DE_BLOQUEAR = 5
MINUTOS_BLOQUEIO = 5
# Com HTTPS (servidor publicado), pôr ROTACERTA_COOKIE_SEGURO=1 para o cookie só viajar cifrado
COOKIE_SEGURO = os.environ.get("ROTACERTA_COOKIE_SEGURO") == "1"

# Implantação: endereço com que os telemóveis e os outros PCs chegam ao servidor (ex.: http://192.168.1.50:8000).
# O iniciar_servidor.bat preenche-o sozinho; serve para as ligações enviadas aos motoristas.
ENDERECO_PUBLICO = (os.environ.get("ROTACERTA_ENDERECO") or "").rstrip("/") or None

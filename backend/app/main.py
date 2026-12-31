"""Ponto de entrada da aplicação RotaCerta.

Correr:  iniciar.bat (só neste PC) ou iniciar_servidor.bat (PCs e telemóveis da rede; ver docs/implantacao.md)
Abrir:   http://localhost:8000          (entrar)
         http://localhost:8000/docs     (documentação da API)
"""
import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from . import config
from .api import rotas_api, rotas_auth
from .dados.bd import copia_de_seguranca, ligar, sal_do_servidor
from .servicos import (apagar_nomes_antigos, atualizar_pontos_fixos, carregar_moradas_confirmadas,
                       desfazer_confirmacoes_aproximadas, preencher_moradas_estruturadas)


def criar_app(caminho_bd=None) -> FastAPI:
    caminho = caminho_bd or config.CAMINHO_BD
    if not os.environ.get("ROTACERTA_SAL"):
        config.SAL_PSEUDONIMO = sal_do_servidor(caminho) or config.SAL_DEMONSTRACAO
    copia_de_seguranca(caminho)   # uma cópia por dia em copias_bd/, antes de qualquer migração
    con = ligar(caminho)
    moradas = config.PASTA_EXEMPLOS / "moradas_confirmadas.csv"
    if moradas.exists() and con.execute("SELECT COUNT(*) FROM ponto").fetchone()[0] == 0:
        carregar_moradas_confirmadas(con, moradas.read_bytes())
    atualizar_pontos_fixos(con)   # clínicas novas na tabela deixam de ficar "sem localização"
    desfazer_confirmacoes_aproximadas(con)   # moradas "confirmadas" sem mover o pino voltam a ser pedidas
    preencher_moradas_estruturadas(con)      # US20: casas antigas recebem rua, porta, código postal e freguesia
    apagar_nomes_antigos(con)                # RGPD: nomes de utentes de serviços já passados

    app = FastAPI(title="RotaCerta API", version="0.3.0",
                  description="Rotas otimizadas para o transporte não urgente de doentes (Sprint 3).")
    app.state.con = con
    app.dependency_overrides[rotas_auth.get_con] = lambda: con
    app.include_router(rotas_auth.router)
    app.include_router(rotas_api.router)
    app.mount("/", StaticFiles(directory=config.PASTA_FRONTEND, html=True), name="frontend")
    return app


app = criar_app()

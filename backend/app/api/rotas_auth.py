"""Login por perfil (US12/NF03): entrar, sair, quem sou eu e gestão de contas (administrador).

O acesso à restante API é verificado em `autorizar`, aplicado a todas as rotas de rotas_api.
"""
import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

from .. import autenticacao as a
from .. import config

COOKIE = "rotacerta_sessao"
router = APIRouter(prefix="/api")


def get_con():  # substituído em main.py
    raise NotImplementedError


def _executar(func, *args):
    try:
        return func(*args)
    except a.ErroAutenticacao as e:
        raise HTTPException(e.codigo, {"mensagem": str(e)})


def _cookie(resposta: Response, token: str, segundos: int):
    resposta.set_cookie(COOKIE, token, max_age=segundos, httponly=True, samesite="strict",
                        secure=config.COOKIE_SEGURO, path="/")


def utilizador_atual(request: Request, con=Depends(get_con)):
    u = a.sessao(con, request.cookies.get(COOKIE))
    if not u:
        raise HTTPException(401, {"mensagem": "sessão terminada: entre outra vez"})
    return u


_ROTA_MOTORISTA = re.compile(r"/api/motoristas/(\d+)(?:/rota)?")


def autorizar(request: Request, u=Depends(utilizador_atual)):
    """Quem pode o quê. Administrador: tudo. Central: todo o trabalho do dia. Direção: só o resumo.
    Motorista: só a sua própria rota e o seu modo preferido."""
    if u["perfil"] == "administrador":
        return u
    caminho = request.url.path
    m = _ROTA_MOTORISTA.fullmatch(caminho)
    if caminho == "/api/relatorios/diario":
        permitidos = {"central", "direcao"}
    elif m:
        if u["perfil"] == "motorista" and int(m.group(1)) == u["motorista_id"]:
            return u
        permitidos = {"central"}
    else:
        permitidos = {"central"}
    if u["perfil"] not in permitidos:
        raise HTTPException(403, {"mensagem": f"o perfil {u['nome_perfil']} não tem acesso a esta parte do RotaCerta"})
    return u


def so_administrador(u=Depends(utilizador_atual)):
    if u["perfil"] != "administrador":
        raise HTTPException(403, {"mensagem": "só o administrador gere as contas"})
    return u


class Entrada(BaseModel):
    utilizador: str
    palavra_passe: str


class EntradaMotorista(BaseModel):
    motorista_id: int
    pin: str


class PrimeiroAdministrador(BaseModel):
    utilizador: str
    nome: str
    palavra_passe: str


class NovaConta(BaseModel):
    perfil: str
    nome: str
    utilizador: Optional[str] = None
    segredo: str


class AlteracaoConta(BaseModel):
    nome: Optional[str] = None
    ativo: Optional[bool] = None
    segredo: Optional[str] = None


class MudarPalavraPasse(BaseModel):
    atual: str
    nova: str


@router.get("/saude")
def saude():
    return {"estado": "ok"}


@router.get("/auth/estado")
def estado(con=Depends(get_con)):
    """Para o ecrã de entrada: se ainda não há contas, mostra-se a criação do administrador."""
    return {"ha_contas": a.ha_contas(con), "motoristas": a.motoristas_com_conta(con),
            "endereco_publico": config.ENDERECO_PUBLICO}


@router.post("/auth/primeiro-administrador", status_code=201)
def primeiro_administrador(corpo: PrimeiroAdministrador, resposta: Response, con=Depends(get_con)):
    token, segundos, u = _executar(a.criar_primeiro_administrador, con, corpo.utilizador, corpo.nome, corpo.palavra_passe)
    _cookie(resposta, token, segundos)
    return u


@router.post("/auth/entrar")
def entrar(corpo: Entrada, resposta: Response, con=Depends(get_con)):
    token, segundos, u = _executar(a.entrar, con, corpo.utilizador, corpo.palavra_passe)
    _cookie(resposta, token, segundos)
    return u


@router.post("/auth/entrar-motorista")
def entrar_motorista(corpo: EntradaMotorista, resposta: Response, con=Depends(get_con)):
    token, segundos, u = _executar(a.entrar_motorista, con, corpo.motorista_id, corpo.pin)
    _cookie(resposta, token, segundos)
    return u


@router.post("/auth/sair")
def sair(request: Request, resposta: Response, con=Depends(get_con)):
    a.sair(con, request.cookies.get(COOKIE))
    resposta.delete_cookie(COOKIE, path="/")
    return {"saiu": True}


@router.get("/auth/eu")
def eu(u=Depends(utilizador_atual)):
    return u


@router.post("/auth/palavra-passe")
def mudar_palavra_passe(corpo: MudarPalavraPasse, resposta: Response, u=Depends(utilizador_atual), con=Depends(get_con)):
    _executar(a.mudar_minha_palavra_passe, con, u, corpo.atual, corpo.nova)
    token, segundos, u = _executar(a.entrar, con, u["utilizador"], corpo.nova)   # as outras sessões foram fechadas
    _cookie(resposta, token, segundos)
    return {"mudada": True}


# ---- contas (só administrador)
@router.get("/contas")
def contas(_=Depends(so_administrador), con=Depends(get_con)):
    return a.listar_contas(con)


@router.post("/contas", status_code=201)
def nova_conta(corpo: NovaConta, _=Depends(so_administrador), con=Depends(get_con)):
    return _executar(a.criar_conta, con, corpo.model_dump())


@router.patch("/contas/{conta_id}")
def alterar_conta(conta_id: int, corpo: AlteracaoConta, quem=Depends(so_administrador), con=Depends(get_con)):
    return _executar(a.alterar_conta, con, conta_id, corpo.model_dump(), quem)

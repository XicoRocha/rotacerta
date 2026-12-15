"""Login por perfil (US12/NF03): contas, palavras-passe/PIN e sessões.

Perfis: administrador (gere as contas e pode tudo), central (trabalho do dia), direção (só o resumo)
e motorista (só a sua rota; entra com o nome e um PIN). As palavras-passe e os PIN nunca são
guardados: só o hash scrypt com sal. As sessões guardam só o hash do código que vai no cookie.
"""
import hashlib
import hmac
import os
import re
import secrets
from datetime import datetime, timedelta

from . import config

PERFIS = ("administrador", "central", "motorista", "direcao")
NOME_PERFIL = {"administrador": "Administrador", "central": "Central", "motorista": "Motorista", "direcao": "Direção"}


class ErroAutenticacao(Exception):
    def __init__(self, mensagem, codigo=400):
        super().__init__(mensagem)
        self.codigo = codigo


# ---------------------------------------------------------------- segredos
def hash_segredo(segredo: str) -> str:
    sal = os.urandom(16)
    dk = hashlib.scrypt(segredo.encode(), salt=sal, n=2 ** 14, r=8, p=1, dklen=32)
    return f"scrypt$16384$8$1${sal.hex()}${dk.hex()}"


def segredo_certo(segredo: str, guardado: str) -> bool:
    try:
        _, n, r, p, sal, dk = guardado.split("$")
        calc = hashlib.scrypt(segredo.encode(), salt=bytes.fromhex(sal), n=int(n), r=int(r), p=int(p), dklen=32)
        return hmac.compare_digest(calc.hex(), dk)
    except (ValueError, TypeError):
        return False


_HASH_FALSO = hash_segredo("x" * 12)   # para o tempo de resposta ser igual quando a conta não existe


def validar_segredo(perfil: str, segredo: str):
    segredo = segredo or ""
    if perfil == "motorista":
        if not re.fullmatch(r"\d{4,6}", segredo):
            raise ErroAutenticacao("o PIN do motorista tem de ter 4 a 6 algarismos")
        if len(set(segredo)) == 1 or segredo in "01234567890" or segredo in "09876543210":
            raise ErroAutenticacao("PIN demasiado fácil de adivinhar (ex.: 1111 ou 1234): escolha outro")
    elif len(segredo) < 8:
        raise ErroAutenticacao("a palavra-passe tem de ter pelo menos 8 caracteres")


def _agora():
    return datetime.now().replace(microsecond=0)


# ---------------------------------------------------------------- sessões
def _publico(u):
    return {"id": u["id"], "utilizador": u["utilizador"], "nome": u["nome"], "perfil": u["perfil"],
            "nome_perfil": NOME_PERFIL[u["perfil"]], "motorista_id": u["motorista_id"]}


def _abrir_sessao(con, u):
    token = secrets.token_urlsafe(32)
    validade = timedelta(days=config.SESSAO_MOTORISTA_DIAS) if u["perfil"] == "motorista" else timedelta(hours=config.SESSAO_HORAS)
    con.execute("DELETE FROM sessao WHERE expira_em < ?", (_agora().isoformat(),))
    con.execute("INSERT INTO sessao (token_hash, utilizador_id, expira_em) VALUES (?,?,?)",
                (hashlib.sha256(token.encode()).hexdigest(), u["id"], (_agora() + validade).isoformat()))
    con.execute("UPDATE utilizador SET tentativas=0, bloqueado_ate=NULL, ultima_entrada=? WHERE id=?",
                (_agora().isoformat(), u["id"]))
    con.commit()
    return token, int(validade.total_seconds())


def _verificar(con, u, segredo):
    """Confere o segredo, com bloqueio temporário depois de várias tentativas erradas."""
    if u is None:
        segredo_certo(segredo or "", _HASH_FALSO)
        raise ErroAutenticacao("utilizador ou palavra-passe errados", 401)
    if u["bloqueado_ate"] and u["bloqueado_ate"] > _agora().isoformat():
        raise ErroAutenticacao(f"demasiadas tentativas erradas: tente de novo depois das {u['bloqueado_ate'][11:16]}", 429)
    if not segredo_certo(segredo or "", u["segredo"]):
        tentativas = u["tentativas"] + 1
        bloqueio = None
        if tentativas >= config.TENTATIVAS_ANTES_DE_BLOQUEAR:
            bloqueio, tentativas = (_agora() + timedelta(minutes=config.MINUTOS_BLOQUEIO)).isoformat(), 0
        con.execute("UPDATE utilizador SET tentativas=?, bloqueado_ate=? WHERE id=?", (tentativas, bloqueio, u["id"]))
        con.commit()
        raise ErroAutenticacao("utilizador ou palavra-passe errados" if u["perfil"] != "motorista" else "PIN errado", 401)
    if not u["ativo"]:
        raise ErroAutenticacao("esta conta está desativada: fale com o administrador", 403)


def entrar(con, utilizador, palavra_passe):
    u = con.execute("SELECT * FROM utilizador WHERE utilizador=? AND perfil<>'motorista'", (str(utilizador or "").strip(),)).fetchone()
    _verificar(con, u, palavra_passe)
    return (*_abrir_sessao(con, u), _publico(u))


def entrar_motorista(con, motorista_id, pin):
    u = con.execute("SELECT * FROM utilizador WHERE motorista_id=? AND perfil='motorista'", (motorista_id,)).fetchone()
    _verificar(con, u, pin)
    return (*_abrir_sessao(con, u), _publico(u))


def sessao(con, token):
    if not token:
        return None
    u = con.execute("""SELECT u.* FROM sessao s JOIN utilizador u ON u.id=s.utilizador_id
                       WHERE s.token_hash=? AND s.expira_em>? AND u.ativo=1""",
                    (hashlib.sha256(token.encode()).hexdigest(), _agora().isoformat())).fetchone()
    return _publico(u) if u else None


def sair(con, token):
    if token:
        con.execute("DELETE FROM sessao WHERE token_hash=?", (hashlib.sha256(token.encode()).hexdigest(),))
        con.commit()


def motoristas_com_conta(con):
    """Para o ecrã de entrada do motorista: só os nomes de quem tem conta ativa."""
    return [dict(r) for r in con.execute("""SELECT m.id AS motorista_id, m.nome FROM utilizador u
                                             JOIN motorista m ON m.id=u.motorista_id
                                             WHERE u.perfil='motorista' AND u.ativo=1 ORDER BY m.nome""")]


# ---------------------------------------------------------------- contas (administrador)
def ha_contas(con):
    return con.execute("SELECT 1 FROM utilizador LIMIT 1").fetchone() is not None


def criar_primeiro_administrador(con, utilizador, nome, palavra_passe):
    """Só funciona com a base de dados sem contas (primeira vez que o RotaCerta arranca)."""
    if ha_contas(con):
        raise ErroAutenticacao("já existe um administrador: entre com a sua conta", 409)
    u = criar_conta(con, {"utilizador": utilizador, "nome": nome, "perfil": "administrador", "segredo": palavra_passe})
    return entrar(con, u["utilizador"], palavra_passe)


def listar_contas(con):
    return [{**_publico(u), "ativo": bool(u["ativo"]), "criado_em": u["criado_em"], "ultima_entrada": u["ultima_entrada"],
             "bloqueado": bool(u["bloqueado_ate"] and u["bloqueado_ate"] > _agora().isoformat())}
            for u in con.execute("SELECT * FROM utilizador ORDER BY perfil, nome")]


def criar_conta(con, dados):
    perfil = dados.get("perfil")
    if perfil not in PERFIS:
        raise ErroAutenticacao("perfil inválido")
    nome = str(dados.get("nome") or "").strip()
    if not nome:
        raise ErroAutenticacao("indique o nome")
    validar_segredo(perfil, dados.get("segredo"))
    motorista_id = None
    if perfil == "motorista":
        # a conta do motorista liga-se ao motorista do horário (o mesmo nome); se não existir, é criado
        con.execute("INSERT OR IGNORE INTO motorista (nome) VALUES (?)", (nome,))
        motorista_id = con.execute("SELECT id FROM motorista WHERE nome=?", (nome,)).fetchone()[0]
        if con.execute("SELECT 1 FROM utilizador WHERE motorista_id=?", (motorista_id,)).fetchone():
            raise ErroAutenticacao(f"{nome} já tem conta", 409)
        utilizador = nome
    else:
        utilizador = str(dados.get("utilizador") or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9._-]{3,40}", utilizador):
            raise ErroAutenticacao("o utilizador tem de ter 3 a 40 letras, números, ponto, hífen ou _ (sem espaços)")
    if con.execute("SELECT 1 FROM utilizador WHERE utilizador=?", (utilizador,)).fetchone():
        raise ErroAutenticacao(f"já existe a conta «{utilizador}»", 409)
    uid = con.execute("INSERT INTO utilizador (utilizador, nome, perfil, segredo, motorista_id) VALUES (?,?,?,?,?)",
                      (utilizador, nome, perfil, hash_segredo(dados["segredo"]), motorista_id)).lastrowid
    con.commit()
    return _publico(con.execute("SELECT * FROM utilizador WHERE id=?", (uid,)).fetchone())


def _administradores_ativos(con):
    return con.execute("SELECT COUNT(*) FROM utilizador WHERE perfil='administrador' AND ativo=1").fetchone()[0]


def alterar_conta(con, conta_id, dados, quem):
    """Mudar o nome, ativar/desativar ou definir uma palavra-passe/PIN nova (fecha as sessões abertas)."""
    u = con.execute("SELECT * FROM utilizador WHERE id=?", (conta_id,)).fetchone()
    if not u:
        raise ErroAutenticacao("conta não encontrada", 404)
    if dados.get("ativo") is False and u["ativo"]:
        if u["id"] == quem["id"]:
            raise ErroAutenticacao("não pode desativar a sua própria conta")
        if u["perfil"] == "administrador" and _administradores_ativos(con) <= 1:
            raise ErroAutenticacao("tem de ficar pelo menos um administrador ativo")
        con.execute("UPDATE utilizador SET ativo=0 WHERE id=?", (u["id"],))
        con.execute("DELETE FROM sessao WHERE utilizador_id=?", (u["id"],))
    elif dados.get("ativo") is True:
        con.execute("UPDATE utilizador SET ativo=1 WHERE id=?", (u["id"],))
    if dados.get("nome") and u["perfil"] != "motorista":
        con.execute("UPDATE utilizador SET nome=? WHERE id=?", (str(dados["nome"]).strip(), u["id"]))
    if dados.get("segredo"):
        validar_segredo(u["perfil"], dados["segredo"])
        con.execute("UPDATE utilizador SET segredo=?, tentativas=0, bloqueado_ate=NULL WHERE id=?",
                    (hash_segredo(dados["segredo"]), u["id"]))
        con.execute("DELETE FROM sessao WHERE utilizador_id=?", (u["id"],))
    con.commit()
    return next(c for c in listar_contas(con) if c["id"] == u["id"])


def mudar_minha_palavra_passe(con, quem, atual, nova):
    u = con.execute("SELECT * FROM utilizador WHERE id=?", (quem["id"],)).fetchone()
    if not segredo_certo(atual or "", u["segredo"]):
        raise ErroAutenticacao("a palavra-passe atual não está certa", 401)
    validar_segredo(u["perfil"], nova)
    con.execute("UPDATE utilizador SET segredo=? WHERE id=?", (hash_segredo(nova), u["id"]))
    con.execute("DELETE FROM sessao WHERE utilizador_id=?", (u["id"],))
    con.commit()

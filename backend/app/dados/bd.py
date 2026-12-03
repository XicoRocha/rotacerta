"""Camada de dados — base de dados SQLite (biblioteca padrão do Python, sem ORM)."""
import sqlite3
from pathlib import Path

ESQUEMA = """
CREATE TABLE IF NOT EXISTS listagem (
    id INTEGER PRIMARY KEY,
    data TEXT NOT NULL,
    fonte TEXT NOT NULL CHECK (fonte IN ('sgtd', 'decimal')),
    ficheiro TEXT,
    hash_ficheiro TEXT NOT NULL UNIQUE,
    importada_em TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS ponto (
    id INTEGER PRIMARY KEY,
    tipo TEXT NOT NULL CHECK (tipo IN ('casa', 'fixo')),
    nome TEXT NOT NULL,
    chave TEXT NOT NULL UNIQUE,          -- texto normalizado (cache de geocodificação)
    lat REAL, lon REAL,
    confianca TEXT NOT NULL CHECK (confianca IN ('alta', 'baixa', 'nenhuma')),
    confirmado INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS servico (
    id INTEGER PRIMARY KEY,
    listagem_id INTEGER NOT NULL REFERENCES listagem(id) ON DELETE CASCADE,
    linha INTEGER NOT NULL,
    utente_ref TEXT NOT NULL,            -- pseudónimo; o nome do utente NÃO é guardado (US12)
    origem TEXT NOT NULL,
    destino TEXT NOT NULL,
    morada_embarque TEXT,
    hora_ida INTEGER NOT NULL,
    hora_retorno INTEGER,
    tem_retorno INTEGER NOT NULL,
    mobilidade TEXT NOT NULL,
    processo TEXT                        -- n.º do processo na listagem (Proc.), se existir
);
CREATE TABLE IF NOT EXISTS perna (
    id INTEGER PRIMARY KEY,
    servico_id INTEGER NOT NULL REFERENCES servico(id) ON DELETE CASCADE,
    tipo TEXT NOT NULL CHECK (tipo IN ('ida', 'retorno')),
    recolha_ponto_id INTEGER NOT NULL REFERENCES ponto(id),
    entrega_ponto_id INTEGER NOT NULL REFERENCES ponto(id),
    recolha_min INTEGER, recolha_max INTEGER,
    entrega_min INTEGER, entrega_max INTEGER,
    carga INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS motorista (
    id INTEGER PRIMARY KEY,
    nome TEXT NOT NULL UNIQUE,
    modo_preferido TEXT NOT NULL DEFAULT 'navegacao' CHECK (modo_preferido IN ('navegacao', 'lista'))
);
CREATE TABLE IF NOT EXISTS viatura (
    id INTEGER PRIMARY KEY,
    matricula TEXT NOT NULL UNIQUE,
    tipo TEXT NOT NULL DEFAULT 'VDTD',
    capacidade INTEGER NOT NULL CHECK (capacidade > 0)
);
CREATE TABLE IF NOT EXISTS turno (
    id INTEGER PRIMARY KEY,
    data TEXT NOT NULL,
    motorista_id INTEGER NOT NULL REFERENCES motorista(id),
    viatura_id INTEGER NOT NULL REFERENCES viatura(id),
    inicio INTEGER NOT NULL,
    fim INTEGER NOT NULL CHECK (fim > inicio),
    UNIQUE (data, motorista_id)
);
CREATE TABLE IF NOT EXISTS rota (
    id INTEGER PRIMARY KEY,
    listagem_id INTEGER NOT NULL REFERENCES listagem(id) ON DELETE CASCADE,
    turno_id INTEGER NOT NULL REFERENCES turno(id),
    estado TEXT NOT NULL DEFAULT 'proposta' CHECK (estado IN ('proposta', 'aprovada', 'enviada')),
    km REAL NOT NULL DEFAULT 0,
    minutos_trabalho INTEGER NOT NULL DEFAULT 0,
    UNIQUE (listagem_id, turno_id)
);
CREATE TABLE IF NOT EXISTS paragem (
    id INTEGER PRIMARY KEY,
    rota_id INTEGER NOT NULL REFERENCES rota(id) ON DELETE CASCADE,
    ordem INTEGER NOT NULL,
    perna_id INTEGER NOT NULL REFERENCES perna(id) ON DELETE CASCADE,
    acao TEXT NOT NULL CHECK (acao IN ('recolha', 'entrega')),
    hora_prevista INTEGER
);
CREATE TABLE IF NOT EXISTS por_atribuir (
    listagem_id INTEGER NOT NULL REFERENCES listagem(id) ON DELETE CASCADE,
    perna_id INTEGER NOT NULL REFERENCES perna(id) ON DELETE CASCADE,
    motivo TEXT NOT NULL
);
"""


def ligar(caminho) -> sqlite3.Connection:
    """Abre (e cria, se preciso) a base de dados."""
    caminho = str(caminho)
    if caminho != ":memory:":
        Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(caminho, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(ESQUEMA)
    # migração: bases de dados criadas antes da coluna "processo"
    if "processo" not in {c["name"] for c in con.execute("PRAGMA table_info(servico)")}:
        con.execute("ALTER TABLE servico ADD COLUMN processo TEXT")
        con.commit()
    return con

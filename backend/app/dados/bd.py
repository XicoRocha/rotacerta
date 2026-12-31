"""Camada de dados — base de dados SQLite (biblioteca padrão do Python, sem ORM)."""
import sqlite3
from datetime import date
from pathlib import Path

ESQUEMA = """
CREATE TABLE IF NOT EXISTS listagem (
    id INTEGER PRIMARY KEY,
    data TEXT NOT NULL,
    fonte TEXT NOT NULL,                 -- conversor usado: decimal_pdf | rotacerta (US21)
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
    confirmado INTEGER NOT NULL DEFAULT 0,
    -- morada estruturada (US20): o que identifica a porta, para reconhecer a mesma casa
    rua_norm TEXT, porta TEXT, codigo_postal TEXT, freguesia_norm TEXT,
    sugestao_id INTEGER REFERENCES ponto(id) ON DELETE SET NULL   -- "é a mesma que…?"
);
CREATE TABLE IF NOT EXISTS ponto_alias (     -- US20: outra escrita da mesma casa ("é a mesma que…")
    chave TEXT PRIMARY KEY,
    ponto_id INTEGER NOT NULL REFERENCES ponto(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS utente_morada (   -- US20: a casa de cada utente (só o código do nome)
    utente_chave TEXT NOT NULL,
    ponto_id INTEGER NOT NULL REFERENCES ponto(id) ON DELETE CASCADE,
    vezes INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (utente_chave, ponto_id)
);
CREATE TABLE IF NOT EXISTS servico (
    id INTEGER PRIMARY KEY,
    listagem_id INTEGER NOT NULL REFERENCES listagem(id) ON DELETE CASCADE,
    linha INTEGER NOT NULL,
    utente_ref TEXT NOT NULL,            -- pseudónimo (US12)
    utente_nome TEXT,                    -- só até ao dia seguinte ao serviço; nunca vai para as cópias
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
    modo_preferido TEXT NOT NULL DEFAULT 'navegacao' CHECK (modo_preferido IN ('navegacao', 'lista')),
    viatura_habitual_id INTEGER REFERENCES viatura(id),   -- US19: opcional
    no_horario INTEGER NOT NULL DEFAULT 0                 -- US19: 1 = está no horário semanal
);
CREATE TABLE IF NOT EXISTS viatura (
    id INTEGER PRIMARY KEY,
    matricula TEXT NOT NULL UNIQUE,
    tipo TEXT NOT NULL DEFAULT 'VDTD',
    capacidade INTEGER NOT NULL CHECK (capacidade > 0),
    ativa INTEGER NOT NULL DEFAULT 1   -- US19: 0 = não disponível (oficina, abatida)
);
CREATE TABLE IF NOT EXISTS turno (
    id INTEGER PRIMARY KEY,
    data TEXT NOT NULL,
    motorista_id INTEGER NOT NULL REFERENCES motorista(id),
    viatura_id INTEGER REFERENCES viatura(id),   -- vazio = falta escolher a viatura neste dia
    inicio INTEGER NOT NULL,
    fim INTEGER NOT NULL CHECK (fim > inicio),
    origem TEXT NOT NULL DEFAULT 'dia',   -- US19: 'semanal' (veio do horário semanal) ou 'dia' (só este dia)
    UNIQUE (data, motorista_id, inicio)   -- um motorista pode ter vários períodos no mesmo dia (horário partido)
);
-- US19: horário semanal de cada motorista (dia 0 = segunda ... 6 = domingo); sem linha = folga
CREATE TABLE IF NOT EXISTS horario_semanal (
    motorista_id INTEGER NOT NULL REFERENCES motorista(id) ON DELETE CASCADE,
    dia INTEGER NOT NULL CHECK (dia BETWEEN 0 AND 6),
    inicio INTEGER NOT NULL,
    fim INTEGER NOT NULL CHECK (fim > inicio),
    PRIMARY KEY (motorista_id, dia, inicio)   -- vários períodos no mesmo dia (horário partido)
);
-- US19: motorista que tem horário semanal nesse dia mas não trabalha (folga, férias, troca)
CREATE TABLE IF NOT EXISTS turno_folga (
    data TEXT NOT NULL,
    motorista_id INTEGER NOT NULL REFERENCES motorista(id) ON DELETE CASCADE,
    PRIMARY KEY (data, motorista_id)
);
-- US12/NF03: contas por perfil. A palavra-passe / PIN só é guardada como hash (scrypt com sal).
CREATE TABLE IF NOT EXISTS utilizador (
    id INTEGER PRIMARY KEY,
    utilizador TEXT NOT NULL UNIQUE COLLATE NOCASE,
    nome TEXT NOT NULL,
    perfil TEXT NOT NULL CHECK (perfil IN ('administrador', 'central', 'motorista', 'direcao')),
    segredo TEXT NOT NULL,
    motorista_id INTEGER UNIQUE REFERENCES motorista(id),
    ativo INTEGER NOT NULL DEFAULT 1,
    tentativas INTEGER NOT NULL DEFAULT 0,
    bloqueado_ate TEXT,
    criado_em TEXT NOT NULL DEFAULT (datetime('now')),
    ultima_entrada TEXT,
    CHECK ((perfil = 'motorista') = (motorista_id IS NOT NULL))
);
-- sessões abertas: guarda-se o hash do código da sessão, nunca o próprio código
CREATE TABLE IF NOT EXISTS sessao (
    token_hash TEXT PRIMARY KEY,
    utilizador_id INTEGER NOT NULL REFERENCES utilizador(id) ON DELETE CASCADE,
    criada_em TEXT NOT NULL DEFAULT (datetime('now')),
    expira_em TEXT NOT NULL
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


def sal_do_servidor(caminho):
    """Sal secreto dos pseudónimos (RGPD): fica no ficheiro rotacerta.sal ao lado da base de dados, fora do
    Git, e é criado ao acaso na primeira vez. Sem ele os códigos dos utentes não se conseguem recalcular a
    partir de uma lista de nomes. Se o ficheiro se perder, os dados não se perdem: só a memória «este utente
    mora aqui» (US20) recomeça."""
    caminho = Path(caminho)
    if str(caminho) == ":memory:":
        return None
    ficheiro = caminho.with_suffix(".sal")
    if not ficheiro.exists():
        import secrets
        ficheiro.write_text(secrets.token_hex(32), encoding="utf-8")
    return ficheiro.read_text(encoding="utf-8").strip()


def copia_de_seguranca(caminho, guardar=14):
    """Antes de abrir a base de dados, guarda uma cópia por dia em copias_bd/ (ao lado do ficheiro) e
    mantém as últimas `guardar`. Assim nunca se perde o trabalho da central (moradas, horários, viaturas)."""
    caminho = Path(caminho)
    if str(caminho) == ":memory:" or not caminho.exists():
        return None
    pasta = caminho.parent / "copias_bd"
    pasta.mkdir(exist_ok=True)
    destino = pasta / f"auto_{date.today().isoformat()}_{caminho.stem}.db"
    sal = caminho.with_suffix(".sal")
    if sal.exists() and not (pasta / sal.name).exists():
        (pasta / sal.name).write_bytes(sal.read_bytes())   # sem o sal, uma cópia antiga perde a memória dos utentes
    if not destino.exists():
        origem = sqlite3.connect(caminho)
        copia = sqlite3.connect(destino)
        with copia:
            origem.backup(copia)
            if any(c[1] == "utente_nome" for c in copia.execute("PRAGMA table_info(servico)")):
                copia.execute("UPDATE servico SET utente_nome=NULL")   # os nomes dos utentes não ficam nas cópias
        copia.execute("VACUUM")   # sem restos dos nomes nas páginas livres do ficheiro
        copia.close()
        origem.close()
    for antiga in sorted(pasta.glob(f"auto_*_{caminho.stem}.db"))[:-guardar]:
        antiga.unlink()
    return destino


def ligar(caminho) -> sqlite3.Connection:
    """Abre (e cria, se preciso) a base de dados."""
    caminho = str(caminho)
    if caminho != ":memory:":
        Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(caminho, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA secure_delete = ON")   # nomes apagados são mesmo apagados do ficheiro (RGPD)
    _migrar_listagem(con)
    _migrar_colunas(con)
    _migrar_horarios(con)
    con.executescript(ESQUEMA)
    con.executescript(INDICES)
    return con


INDICES = """
CREATE INDEX IF NOT EXISTS ponto_cp_porta ON ponto (codigo_postal, porta);
CREATE INDEX IF NOT EXISTS ponto_rua_porta ON ponto (rua_norm, porta);
"""

# colunas acrescentadas depois da primeira versão (bases de dados antigas recebem-nas sem perder dados)
COLUNAS_NOVAS = {
    "servico": [("processo", "TEXT"), ("utente_nome", "TEXT")],
    "motorista": [("viatura_habitual_id", "INTEGER REFERENCES viatura(id)"), ("no_horario", "INTEGER NOT NULL DEFAULT 0")],
    "viatura": [("ativa", "INTEGER NOT NULL DEFAULT 1")],
    "turno": [("origem", "TEXT NOT NULL DEFAULT 'dia'")],
    "ponto": [("rua_norm", "TEXT"), ("porta", "TEXT"), ("codigo_postal", "TEXT"), ("freguesia_norm", "TEXT"),
              ("sugestao_id", "INTEGER REFERENCES ponto(id) ON DELETE SET NULL")],
}


def _migrar_colunas(con):
    for tabela, colunas in COLUNAS_NOVAS.items():
        existentes = {c["name"] for c in con.execute(f"PRAGMA table_info({tabela})")}
        if not existentes:
            continue   # tabela ainda não existe: é criada com o esquema completo
        for nome, tipo in colunas:
            if nome not in existentes:
                con.execute(f"ALTER TABLE {tabela} ADD COLUMN {nome} {tipo}")
                if (tabela, nome) == ("motorista", "no_horario"):
                    # 1.ª versão do horário semanal: estar no horário era ter viatura habitual
                    con.execute("UPDATE motorista SET no_horario=1 WHERE viatura_habitual_id IS NOT NULL")
    con.commit()


def _recriar(con, tabela, sql_novo, colunas):
    """O SQLite não altera restrições (NOT NULL, UNIQUE, PRIMARY KEY): cria-se a tabela nova e copiam-se
    os dados, mantendo os identificadores (as rotas continuam ligadas aos mesmos turnos)."""
    con.execute("PRAGMA foreign_keys = OFF")
    con.executescript(f"""
        BEGIN;
        {sql_novo.replace(f"CREATE TABLE IF NOT EXISTS {tabela} (", f"CREATE TABLE {tabela}_nova (")}
        INSERT INTO {tabela}_nova ({colunas}) SELECT {colunas} FROM {tabela};
        DROP TABLE {tabela};
        ALTER TABLE {tabela}_nova RENAME TO {tabela};
        COMMIT;""")
    con.execute("PRAGMA foreign_keys = ON")


def _tabela_do_esquema(tabela):
    inicio = ESQUEMA.index(f"CREATE TABLE IF NOT EXISTS {tabela} (")
    return ESQUEMA[inicio:ESQUEMA.index(");", inicio) + 2]


def _migrar_horarios(con):
    """US19: viatura do turno passou a ser opcional e um motorista pode ter vários períodos por dia."""
    turno = con.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='turno'").fetchone()
    if turno and "UNIQUE (data, motorista_id, inicio)" not in turno["sql"]:
        _recriar(con, "turno", _tabela_do_esquema("turno"), "id, data, motorista_id, viatura_id, inicio, fim, origem")
    semanal = con.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='horario_semanal'").fetchone()
    if semanal and "PRIMARY KEY (motorista_id, dia, inicio)" not in semanal["sql"]:
        _recriar(con, "horario_semanal", _tabela_do_esquema("horario_semanal"), "motorista_id, dia, inicio, fim")


def _migrar_listagem(con):
    """US21: a coluna 'fonte' deixou de aceitar só 'sgtd'/'decimal'. O SQLite não altera um CHECK,
    por isso a tabela é recriada com os mesmos dados (serviços, rotas e moradas não são tocados)."""
    sql = con.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='listagem'").fetchone()
    if not sql or "CHECK (fonte IN" not in sql["sql"]:
        return
    con.execute("PRAGMA foreign_keys = OFF")
    con.executescript("""
        BEGIN;
        CREATE TABLE listagem_nova (
            id INTEGER PRIMARY KEY, data TEXT NOT NULL, fonte TEXT NOT NULL, ficheiro TEXT,
            hash_ficheiro TEXT NOT NULL UNIQUE, importada_em TEXT NOT NULL DEFAULT (datetime('now')));
        INSERT INTO listagem_nova SELECT id, data,
            CASE WHEN ficheiro LIKE '%.pdf' THEN 'decimal_pdf' ELSE fonte END, ficheiro, hash_ficheiro, importada_em
            FROM listagem;
        DROP TABLE listagem;
        ALTER TABLE listagem_nova RENAME TO listagem;
        COMMIT;""")
    con.execute("PRAGMA foreign_keys = ON")

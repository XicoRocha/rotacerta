"""Camada de lógica (casos de uso): junta as regras do domínio com a camada de dados.

Cada função recebe a ligação à base de dados e devolve dicionários prontos para a API.
"""
import csv
import hashlib
import io
import re
from datetime import date

from . import config
from .dominio.distribuicao import distribuir, ordenar_rota
from .dominio.distancias import km_estrada, minutos_viagem
from .config import QUARTEL
from .dominio.geocodificacao import PONTOS_FIXOS, localizar, normalizar, ponto_fixo
from .conversores import ErroImportacao, converter, ler_hora
from .dominio.morada import Morada, analisar_morada, semelhanca_rua
from .dominio.pernas import TOLERANCIA_RECOLHA
from .dominio.ligacoes import ligacoes_navegacao
from .dominio.modelos import ErroLinha, Local, PernaParaOtimizar, TurnoParaOtimizar
from .dominio.pernas import gerar_pernas

CARGA = {"sentado": 1, "cadeira": 1, "maca": 2}


class ErroNegocio(Exception):
    """Erro de regra de negócio com código HTTP sugerido."""
    def __init__(self, mensagem, codigo=400):
        super().__init__(mensagem)
        self.codigo = codigo


def hhmm(minutos):
    if minutos is None:
        return None
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


# ---------------------------------------------------------------- pontos (US06)
def _por_chave(con, chave):
    """Ponto com esta escrita exata, ou a casa a que esta escrita foi juntada ("é a mesma")."""
    return (con.execute("SELECT * FROM ponto WHERE chave = ?", (chave,)).fetchone()
            or con.execute("""SELECT p.* FROM ponto_alias a JOIN ponto p ON p.id = a.ponto_id
                              WHERE a.chave = ?""", (chave,)).fetchone())


def obter_ponto(con, texto, morada: Morada = None, sugestao_id=None, instituicao=False):
    """instituicao=True: o conversor já sabe que é uma clínica/hospital (nunca a casa de um utente)."""
    chave = normalizar(texto)
    linha = _por_chave(con, chave)
    if linha:
        return linha
    loc = localizar(texto, {})
    if instituicao and loc.tipo == "casa":
        # clínica ainda sem coordenadas na tabela: fica por confirmar, mas como instituição
        loc.tipo, loc.nome = "fixo", texto
        morada = None
    m = morada if morada is not None else (analisar_morada(texto) if loc.tipo == "casa" else None)
    cur = con.execute(
        """INSERT INTO ponto (tipo, nome, chave, lat, lon, confianca, confirmado,
                              rua_norm, porta, codigo_postal, freguesia_norm, sugestao_id)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (loc.tipo, loc.nome, chave, loc.lat, loc.lon, loc.confianca, 1 if loc.confianca == "alta" else 0,
         m.rua_norm if m else None, m.porta if m else None, (m.codigo_postal or None) if m else None,
         (m.freguesia_norm or None) if m else None, sugestao_id))
    return con.execute("SELECT * FROM ponto WHERE id = ?", (cur.lastrowid,)).fetchone()


# ---------------------------------------------------------------- reconhecer a mesma casa (US20)
SEMELHANCA_SUGESTAO = 0.65   # só sugere: a centralista confirma com um clique


def _mesma_porta(m: Morada):
    return m is not None and bool(m.porta)


def encontrar_casa(con, m: Morada, utente_chave=None):
    """Procura uma casa já conhecida. Devolve (ponto, como) ou (None, sugestao_id).

    Por ordem: 1) o mesmo utente com a mesma porta; 2) código postal + porta; 3) rua + porta +
    freguesia. Se só houver uma parecida (mesma porta, rua quase igual), devolve-a como sugestão.
    """
    if not _mesma_porta(m):
        return None, None
    if utente_chave:
        p = con.execute("""SELECT p.* FROM utente_morada u JOIN ponto p ON p.id = u.ponto_id
                           WHERE u.utente_chave = ? AND p.porta = ?
                             AND (p.codigo_postal = ? OR p.rua_norm = ? OR p.freguesia_norm = ?)
                           ORDER BY p.confirmado DESC, u.vezes DESC LIMIT 1""",
                        (utente_chave, m.porta, m.codigo_postal or "-", m.rua_norm, m.freguesia_norm or "-")).fetchone()
        if p:
            return p, "utente"
    if m.codigo_postal:
        p = con.execute("""SELECT * FROM ponto WHERE tipo='casa' AND codigo_postal = ? AND porta = ?
                           ORDER BY confirmado DESC, id LIMIT 1""", (m.codigo_postal, m.porta)).fetchone()
        if p and (not p["rua_norm"] or semelhanca_rua(p["rua_norm"], m.rua_norm) >= 0.5):
            return p, "codigo_postal"
    if m.rua_norm and m.freguesia_norm:
        p = con.execute("""SELECT * FROM ponto WHERE tipo='casa' AND rua_norm = ? AND porta = ? AND freguesia_norm = ?
                           ORDER BY confirmado DESC, id LIMIT 1""", (m.rua_norm, m.porta, m.freguesia_norm)).fetchone()
        if p:
            return p, "rua"
    # parecida: mesma porta, mesma freguesia ou código postal, rua quase igual -> perguntar
    candidatos = con.execute("""SELECT * FROM ponto WHERE tipo='casa' AND confirmado = 1 AND porta = ?
                                AND (freguesia_norm = ? OR codigo_postal = ?)""",
                             (m.porta, m.freguesia_norm or "-", m.codigo_postal or "-")).fetchall()
    melhor = max(candidatos, key=lambda c: semelhanca_rua(c["rua_norm"], m.rua_norm), default=None)
    if melhor is not None and semelhanca_rua(melhor["rua_norm"], m.rua_norm) >= SEMELHANCA_SUGESTAO:
        return None, melhor["id"]
    return None, None


def obter_casa(con, texto, m: Morada, utente_chave=None):
    """Ponto da casa do utente: reutiliza uma casa conhecida ou cria uma nova (com sugestão, se houver)."""
    p = _por_chave(con, normalizar(texto))
    if p is None:
        p, sugestao = encontrar_casa(con, m, utente_chave)
        if p is None:
            p = obter_ponto(con, texto, m, sugestao if isinstance(sugestao, int) else None)
    if utente_chave:
        con.execute("""INSERT INTO utente_morada (utente_chave, ponto_id) VALUES (?, ?)
                       ON CONFLICT (utente_chave, ponto_id) DO UPDATE SET vezes = vezes + 1""",
                    (utente_chave, p["id"]))
    return p


def usar_sugestao(con, ponto_id):
    """'É a mesma casa': junta este ponto ao sugerido (as viagens passam a usar o já confirmado)."""
    p = con.execute("SELECT * FROM ponto WHERE id=?", (ponto_id,)).fetchone()
    if p is None:
        raise ErroNegocio("ponto não encontrado", 404)
    if not p["sugestao_id"]:
        raise ErroNegocio("este ponto não tem nenhuma sugestão")
    outro = p["sugestao_id"]
    con.execute("UPDATE perna SET recolha_ponto_id=? WHERE recolha_ponto_id=?", (outro, ponto_id))
    con.execute("UPDATE perna SET entrega_ponto_id=? WHERE entrega_ponto_id=?", (outro, ponto_id))
    for u in con.execute("SELECT utente_chave, vezes FROM utente_morada WHERE ponto_id=?", (ponto_id,)).fetchall():
        con.execute("""INSERT INTO utente_morada (utente_chave, ponto_id, vezes) VALUES (?, ?, ?)
                       ON CONFLICT (utente_chave, ponto_id) DO UPDATE SET vezes = vezes + excluded.vezes""",
                    (u["utente_chave"], outro, u["vezes"]))
    # esta escrita fica a apontar para a casa confirmada: nas próximas listagens é reconhecida logo
    con.execute("DELETE FROM ponto WHERE id=?", (ponto_id,))
    con.execute("INSERT OR REPLACE INTO ponto_alias (chave, ponto_id) VALUES (?, ?)", (p["chave"], outro))
    con.commit()
    return dict(con.execute("SELECT * FROM ponto WHERE id=?", (outro,)).fetchone())


def preencher_moradas_estruturadas(con) -> int:
    """Migração (US20): casas guardadas antes da morada estruturada recebem rua, porta, CP e freguesia."""
    from .conversores.decimal_pdf import _INSTITUICAO
    # clínicas guardadas como "casa" antes da US20 (ex.: Corgas, Fisineme): passam a instituição
    for p in con.execute("SELECT id, nome FROM ponto WHERE tipo='casa' AND rua_norm IS NULL").fetchall():
        if _INSTITUICAO.search(normalizar(p["nome"])) and not analisar_morada(p["nome"]).porta:
            con.execute("UPDATE ponto SET tipo='fixo' WHERE id=?", (p["id"],))
    n = 0
    for p in con.execute("SELECT id, nome FROM ponto WHERE tipo='casa' AND rua_norm IS NULL").fetchall():
        m = analisar_morada(p["nome"])
        con.execute("UPDATE ponto SET rua_norm=?, porta=?, codigo_postal=?, freguesia_norm=? WHERE id=?",
                    (m.rua_norm, m.porta or None, m.codigo_postal or None, m.freguesia_norm or None, p["id"]))
        n += 1
    con.commit()
    return n


def atualizar_pontos_fixos(con) -> int:
    """Locais ainda por confirmar que entretanto passaram a ser pontos fixos conhecidos
    (ex.: uma clínica acrescentada à tabela) ficam com as coordenadas da tabela."""
    n = 0
    for p in con.execute("SELECT id, nome FROM ponto WHERE confirmado = 0").fetchall():
        nome = ponto_fixo(p["nome"])
        if nome:
            lat, lon = PONTOS_FIXOS[nome]
            con.execute("UPDATE ponto SET tipo='fixo', lat=?, lon=?, confianca='alta', confirmado=1 WHERE id=?",
                        (lat, lon, p["id"]))
            n += 1
    con.commit()
    return n


def carregar_moradas_confirmadas(con, conteudo: bytes) -> int:
    """Carrega moradas já confirmadas em dias anteriores (memória do sistema)."""
    leitor = csv.DictReader(io.StringIO(conteudo.decode("utf-8-sig")), delimiter=";")
    n = 0
    for l in leitor:
        chave = normalizar(l["Morada"])
        m = analisar_morada(l["Morada"])
        con.execute("""INSERT INTO ponto (tipo, nome, chave, lat, lon, confianca, confirmado,
                                          rua_norm, porta, codigo_postal, freguesia_norm)
                       VALUES ('casa', ?, ?, ?, ?, 'alta', 1, ?, ?, ?, ?)
                       ON CONFLICT(chave) DO UPDATE SET lat=excluded.lat, lon=excluded.lon,
                       confianca='alta', confirmado=1""",
                    (l["Morada"], chave, float(l["Latitude"]), float(l["Longitude"]),
                     m.rua_norm, m.porta or None, m.codigo_postal or None, m.freguesia_norm or None))
        n += 1
    con.commit()
    return n


def pontos_por_confirmar(con, listagem_id):
    # primeiro os locais sem localização e os que afetam mais viagens (ex.: uma clínica)
    linhas = con.execute("""
        SELECT p.*, COUNT(DISTINCT e.id) AS n_viagens,
               g.nome AS sugestao_nome, g.lat AS sugestao_lat, g.lon AS sugestao_lon
        FROM ponto p
        JOIN perna e ON p.id IN (e.recolha_ponto_id, e.entrega_ponto_id)
        JOIN servico s ON s.id = e.servico_id
        LEFT JOIN ponto g ON g.id = p.sugestao_id
        WHERE s.listagem_id = ? AND p.confirmado = 0
        GROUP BY p.id
        ORDER BY (p.confianca = 'nenhuma') DESC, (p.sugestao_id IS NOT NULL) DESC, n_viagens DESC, p.nome""",
                         (listagem_id,)).fetchall()
    resultado = []
    for l in linhas:
        d = dict(l)
        if d["tipo"] == "casa":   # o que o botão Procurar envia ao mapa: rua e porta, sem andar nem nome
            m = analisar_morada(d["nome"])
            d["procura"] = {"rua": f"{m.rua} {m.porta}".strip(), "codigo_postal": m.codigo_postal,
                            "freguesia": m.freguesia}
        resultado.append(d)
    return resultado


def _posicao_aproximada(nome, lat, lon) -> bool:
    """True se (lat, lon) é só a posição que a aplicação adivinhou (centro da freguesia ou quartel)."""
    if lat is None or lon is None:
        return False
    loc = localizar(nome, {})
    perto = lambda a, b: b is not None and abs(a - b) < 1e-6
    if loc.confianca == "baixa" and perto(lat, loc.lat) and perto(lon, loc.lon):
        return True
    return perto(lat, QUARTEL["lat"]) and perto(lon, QUARTEL["lon"])


def desfazer_confirmacoes_aproximadas(con) -> int:
    """Moradas confirmadas sem mover o pino ficaram com a posição adivinhada: voltam a ficar por confirmar."""
    n = 0
    for p in con.execute("SELECT id, nome, lat, lon FROM ponto WHERE confirmado = 1 AND tipo <> 'fixo'").fetchall():
        if _posicao_aproximada(p["nome"], p["lat"], p["lon"]):
            loc = localizar(p["nome"], {})
            con.execute("UPDATE ponto SET lat=?, lon=?, confianca=?, confirmado=0 WHERE id=?",
                        (loc.lat, loc.lon, loc.confianca, p["id"]))
            n += 1
    con.commit()
    return n


def confirmar_ponto(con, ponto_id, lat, lon):
    if not (36 <= lat <= 43 and -10 <= lon <= -6):
        raise ErroNegocio("coordenadas fora de Portugal continental")
    linha = con.execute("SELECT nome FROM ponto WHERE id=?", (ponto_id,)).fetchone()
    if linha and _posicao_aproximada(linha["nome"], lat, lon):
        raise ErroNegocio("o pino ainda está na posição aproximada: arraste-o para a porta (ou use Procurar) antes de confirmar")
    cur = con.execute("UPDATE ponto SET lat=?, lon=?, confianca='alta', confirmado=1, sugestao_id=NULL WHERE id=?",
                      (lat, lon, ponto_id))
    if cur.rowcount == 0:
        raise ErroNegocio("ponto não encontrado", 404)
    con.commit()
    return dict(con.execute("SELECT * FROM ponto WHERE id=?", (ponto_id,)).fetchone())


# ---------------------------------------------------------------- importação (US01, US02, US03, US12)
def importar_listagem(con, conteudo: bytes, fonte: str, nome_ficheiro: str = "", data: str = None,
                      substituir: bool = False):
    h = hashlib.sha256(conteudo).hexdigest()
    existente = con.execute("SELECT id FROM listagem WHERE hash_ficheiro = ?", (h,)).fetchone()
    if existente and not substituir:
        r = resumo_listagem(con, existente["id"])
        r["duplicada"] = True
        return r
    if existente:
        # importar de novo o mesmo ficheiro (ex.: depois de uma atualização da aplicação).
        # As moradas confirmadas e os turnos ficam; as rotas propostas desta listagem são refeitas.
        if con.execute("SELECT 1 FROM rota WHERE listagem_id=? AND estado IN ('aprovada','enviada')",
                       (existente["id"],)).fetchone():
            raise ErroNegocio("esta listagem já tem rotas aprovadas ou enviadas: não pode ser substituída", 409)
        con.execute("DELETE FROM listagem WHERE id=?", (existente["id"],))
    conv = converter(conteudo)          # US21: reconhece o formato e converte (lança ErroImportacao)
    servicos, avisos, fonte = conv.servicos, conv.avisos, conv.fonte
    data = data or conv.data or date.today().isoformat()
    try:
        cur = con.execute("INSERT INTO listagem (data, fonte, ficheiro, hash_ficheiro) VALUES (?,?,?,?)",
                          (data, fonte, nome_ficheiro, h))
        listagem_id = cur.lastrowid
        for s in servicos:
            sid = con.execute("""INSERT INTO servico (listagem_id, linha, utente_ref, processo, origem, destino,
                                 morada_embarque, hora_ida, hora_retorno, tem_retorno, mobilidade)
                                 VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                              (listagem_id, s.linha, s.utente_ref, s.processo, s.origem, s.destino, s.morada_embarque,
                               s.hora_ida, s.hora_retorno, int(s.tem_retorno), s.mobilidade)).lastrowid
            for p in gerar_pernas(s):
                rec = obter_casa(con, p.recolha, s.morada, s.utente_chave) if (p.recolha_e_casa and s.morada) \
                    else obter_ponto(con, p.recolha, instituicao=s.morada is not None and not p.recolha_e_casa)
                ent = obter_casa(con, p.entrega, s.morada, s.utente_chave) if (p.entrega_e_casa and s.morada) \
                    else obter_ponto(con, p.entrega, instituicao=s.morada is not None and not p.entrega_e_casa)
                con.execute("""INSERT INTO perna (servico_id, tipo, recolha_ponto_id, entrega_ponto_id,
                               recolha_min, recolha_max, entrega_min, entrega_max, carga)
                               VALUES (?,?,?,?,?,?,?,?,?)""",
                            (sid, p.tipo, rec["id"], ent["id"], p.recolha_min, p.recolha_max,
                             p.entrega_min, p.entrega_max, CARGA.get(s.mobilidade, 1) + int(s.acompanhante)))
        con.commit()
    except Exception:
        con.rollback()
        raise
    r = resumo_listagem(con, listagem_id)
    r["duplicada"] = False
    r["avisos"] = avisos
    return r


def resumo_listagem(con, listagem_id):
    l = con.execute("SELECT * FROM listagem WHERE id=?", (listagem_id,)).fetchone()
    if not l:
        raise ErroNegocio("listagem não encontrada", 404)
    n_serv = con.execute("SELECT COUNT(*) FROM servico WHERE listagem_id=?", (listagem_id,)).fetchone()[0]
    n_pernas = con.execute("""SELECT COUNT(*) FROM perna e JOIN servico s ON s.id=e.servico_id
                              WHERE s.listagem_id=?""", (listagem_id,)).fetchone()[0]
    return {"id": l["id"], "data": l["data"], "fonte": l["fonte"], "ficheiro": l["ficheiro"],
            "n_servicos": n_serv, "n_pernas": n_pernas,
            "moradas_por_confirmar": len(pontos_por_confirmar(con, listagem_id))}


def listar_listagens(con):
    return [resumo_listagem(con, l["id"]) for l in
            con.execute("SELECT id FROM listagem ORDER BY id DESC").fetchall()]


def servicos_da_listagem(con, listagem_id):
    linhas = con.execute("SELECT * FROM servico WHERE listagem_id=? ORDER BY hora_ida", (listagem_id,)).fetchall()
    return [{**dict(l), "hora_ida": hhmm(l["hora_ida"]), "hora_retorno": hhmm(l["hora_retorno"]),
             "tem_retorno": bool(l["tem_retorno"])} for l in linhas]


# ---------------------------------------------------------------- turnos (US04)
def criar_turno(con, data, motorista, viatura, capacidade, inicio, fim):
    i, f = ler_hora(inicio), ler_hora(fim)
    if i is None or f is None or f <= i:
        raise ErroNegocio("horário inválido: use HH:MM e fim depois do início")
    if int(capacidade) <= 0:
        raise ErroNegocio("a capacidade da viatura tem de ser maior do que 0")
    con.execute("INSERT OR IGNORE INTO motorista (nome) VALUES (?)", (motorista,))
    con.execute("INSERT INTO viatura (matricula, capacidade) VALUES (?, ?) "
                "ON CONFLICT(matricula) DO UPDATE SET capacidade=excluded.capacidade", (viatura, int(capacidade)))
    mid = con.execute("SELECT id FROM motorista WHERE nome=?", (motorista,)).fetchone()[0]
    vid = con.execute("SELECT id FROM viatura WHERE matricula=?", (viatura,)).fetchone()[0]
    con.execute("""INSERT INTO turno (data, motorista_id, viatura_id, inicio, fim) VALUES (?,?,?,?,?)
                   ON CONFLICT(data, motorista_id) DO UPDATE SET viatura_id=excluded.viatura_id,
                   inicio=excluded.inicio, fim=excluded.fim""", (data, mid, vid, i, f))
    con.commit()
    return con.execute("SELECT id FROM turno WHERE data=? AND motorista_id=?", (data, mid)).fetchone()[0]


def importar_turnos(con, conteudo: bytes) -> int:
    leitor = csv.DictReader(io.StringIO(conteudo.decode("utf-8-sig")), delimiter=";")
    n = 0
    for k, l in enumerate(leitor, start=2):
        try:
            d, m, y = l["Data"].strip().split("/")
            criar_turno(con, f"{y}-{m}-{d}", l["Motorista"].strip(), l["Viatura"].strip(),
                        l["Capacidade"], l["Início"], l["Fim"])
        except ErroNegocio as e:
            raise ErroImportacao([ErroLinha(k, "Início/Fim", str(e))])
        except (KeyError, ValueError):
            raise ErroImportacao([ErroLinha(k, "Data", "linha de turno inválida")])
        n += 1
    return n


def listar_turnos(con, data):
    linhas = con.execute("""SELECT t.id, t.data, t.inicio, t.fim, m.id AS motorista_id, m.nome AS motorista,
                            v.matricula AS viatura, v.capacidade FROM turno t
                            JOIN motorista m ON m.id=t.motorista_id JOIN viatura v ON v.id=t.viatura_id
                            WHERE t.data=? ORDER BY t.inicio, m.nome""", (data,)).fetchall()
    return [{**dict(l), "inicio": hhmm(l["inicio"]), "fim": hhmm(l["fim"])} for l in linhas]


def apagar_turno(con, turno_id):
    """Apaga um turno registado por engano. As rotas ainda propostas desse turno são removidas
    (é preciso distribuir de novo); se a rota já foi aprovada ou enviada, o turno não pode ser apagado."""
    if not con.execute("SELECT 1 FROM turno WHERE id=?", (turno_id,)).fetchone():
        raise ErroNegocio("turno não encontrado", 404)
    if con.execute("SELECT 1 FROM rota WHERE turno_id=? AND estado IN ('aprovada', 'enviada')", (turno_id,)).fetchone():
        raise ErroNegocio("a rota deste motorista já foi aprovada ou enviada: não é possível apagar o turno", 409)
    rotas = con.execute("SELECT COUNT(*) FROM rota WHERE turno_id=?", (turno_id,)).fetchone()[0]
    con.execute("DELETE FROM paragem WHERE rota_id IN (SELECT id FROM rota WHERE turno_id=?)", (turno_id,))
    con.execute("DELETE FROM rota WHERE turno_id=?", (turno_id,))
    con.execute("DELETE FROM turno WHERE id=?", (turno_id,))
    con.commit()
    return {"apagado": turno_id, "rotas_removidas": rotas}


# ---------------------------------------------------------------- distribuição (US05, US07)
def _pernas_da_listagem(con, listagem_id, ids=None):
    sql = """SELECT e.*, r.lat AS r_lat, r.lon AS r_lon, d.lat AS d_lat, d.lon AS d_lon
             FROM perna e JOIN servico s ON s.id=e.servico_id
             JOIN ponto r ON r.id=e.recolha_ponto_id JOIN ponto d ON d.id=e.entrega_ponto_id
             WHERE s.listagem_id=?"""
    linhas = con.execute(sql, (listagem_id,)).fetchall()
    if ids is not None:
        linhas = [l for l in linhas if l["id"] in ids]
    return linhas


def _para_otimizar(l):
    return PernaParaOtimizar(l["id"], Local(l["r_lat"], l["r_lon"]), Local(l["d_lat"], l["d_lon"]), l["carga"],
                             l["recolha_min"], l["recolha_max"], l["entrega_min"], l["entrega_max"])


def _turnos_otimizar(con, data):
    return [TurnoParaOtimizar(t["id"], t["inicio"], t["fim"], t["capacidade"]) for t in con.execute(
        "SELECT t.id, t.inicio, t.fim, v.capacidade FROM turno t JOIN viatura v ON v.id=t.viatura_id "
        "WHERE t.data=? ORDER BY t.id", (data,)).fetchall()]


def _gravar_rota(con, listagem_id, rota):
    """Grava (ou substitui) a rota de um turno, mantendo o mesmo identificador se já existir."""
    existente = con.execute("SELECT id FROM rota WHERE listagem_id=? AND turno_id=?",
                            (listagem_id, rota.turno_id)).fetchone()
    if existente:
        rid = existente["id"]
        con.execute("UPDATE rota SET km=?, minutos_trabalho=?, estado='proposta' WHERE id=?",
                    (rota.km, rota.minutos_trabalho, rid))
        con.execute("DELETE FROM paragem WHERE rota_id=?", (rid,))
    else:
        rid = con.execute("INSERT INTO rota (listagem_id, turno_id, km, minutos_trabalho) VALUES (?,?,?,?)",
                          (listagem_id, rota.turno_id, rota.km, rota.minutos_trabalho)).lastrowid
    for k, p in enumerate(rota.paragens, start=1):
        con.execute("INSERT INTO paragem (rota_id, ordem, perna_id, acao, hora_prevista) VALUES (?,?,?,?,?)",
                    (rid, k, p.perna_id, p.acao, p.minuto))
    return rid


def distribuir_listagem(con, listagem_id, limite=None):
    l = con.execute("SELECT * FROM listagem WHERE id=?", (listagem_id,)).fetchone()
    if not l:
        raise ErroNegocio("listagem não encontrada", 404)
    turnos = _turnos_otimizar(con, l["data"])
    if not turnos:
        raise ErroNegocio(f"não há turnos registados para {l['data']}: registe os horários primeiro (US04)", 409)
    linhas = _pernas_da_listagem(con, listagem_id)
    sem_local = [x for x in linhas if x["r_lat"] is None or x["d_lat"] is None]
    pernas = [_para_otimizar(x) for x in linhas if x not in sem_local]
    resultado = distribuir(pernas, turnos, limite=limite)

    con.execute("DELETE FROM rota WHERE listagem_id=?", (listagem_id,))
    con.execute("DELETE FROM por_atribuir WHERE listagem_id=?", (listagem_id,))
    for r in resultado.rotas:
        _gravar_rota(con, listagem_id, r)
    motivos = [(x["id"], "morada sem localização: confirme-a no mapa") for x in sem_local] + resultado.por_atribuir
    for pid, motivo in motivos:
        con.execute("INSERT INTO por_atribuir (listagem_id, perna_id, motivo) VALUES (?,?,?)", (listagem_id, pid, motivo))
    con.commit()
    return {"rotas": listar_rotas(con, listagem_id), "por_atribuir": listar_por_atribuir(con, listagem_id),
            "desequilibrio_min": resultado.desequilibrio_min, "dentro_do_limite": resultado.dentro_do_limite,
            "limite_min": config.LIMITE_DESEQUILIBRIO_MIN if limite is None else limite}


def listar_por_atribuir(con, listagem_id):
    return [dict(x) for x in con.execute("""
        SELECT a.perna_id, a.motivo, COALESCE('Proc. ' || s.processo, s.utente_ref) AS utente_ref, e.tipo, s.origem, s.destino FROM por_atribuir a
        JOIN perna e ON e.id=a.perna_id JOIN servico s ON s.id=e.servico_id
        WHERE a.listagem_id=?""", (listagem_id,)).fetchall()]


def listar_rotas(con, listagem_id):
    linhas = con.execute("""
        SELECT r.id, r.estado, r.km, r.minutos_trabalho, t.id AS turno_id, t.inicio, t.fim,
               m.id AS motorista_id, m.nome AS motorista, v.matricula AS viatura,
               (SELECT COUNT(*) FROM paragem p WHERE p.rota_id=r.id AND p.acao='recolha') AS n_viagens
        FROM rota r JOIN turno t ON t.id=r.turno_id JOIN motorista m ON m.id=t.motorista_id
        JOIN viatura v ON v.id=t.viatura_id WHERE r.listagem_id=? ORDER BY t.inicio, m.nome""",
                         (listagem_id,)).fetchall()
    return [{**dict(x), "inicio": hhmm(x["inicio"]), "fim": hhmm(x["fim"])} for x in linhas]


def detalhe_rota(con, rota_id):
    r = con.execute("""SELECT r.*, t.inicio, t.fim, t.data, m.id AS motorista_id, m.nome AS motorista,
                       m.modo_preferido, v.matricula AS viatura, v.capacidade
                       FROM rota r JOIN turno t ON t.id=r.turno_id JOIN motorista m ON m.id=t.motorista_id
                       JOIN viatura v ON v.id=t.viatura_id WHERE r.id=?""", (rota_id,)).fetchone()
    if not r:
        raise ErroNegocio("rota não encontrada", 404)
    paragens = con.execute("""
        SELECT p.id, p.ordem, p.acao, p.hora_prevista, p.perna_id, e.tipo, COALESCE('Proc. ' || s.processo, s.utente_ref) AS utente_ref, s.mobilidade,
               pt.nome AS local, pt.lat, pt.lon, pt.tipo AS tipo_local,
               CASE p.acao WHEN 'recolha' THEN e.recolha_min ELSE NULL END AS marcado_desde,
               CASE p.acao WHEN 'entrega' THEN e.entrega_max ELSE NULL END AS marcado_ate
        FROM paragem p JOIN perna e ON e.id=p.perna_id JOIN servico s ON s.id=e.servico_id
        JOIN ponto pt ON pt.id = CASE p.acao WHEN 'recolha' THEN e.recolha_ponto_id ELSE e.entrega_ponto_id END
        WHERE p.rota_id=? ORDER BY p.ordem""", (rota_id,)).fetchall()
    return {"id": r["id"], "listagem_id": r["listagem_id"], "estado": r["estado"], "data": r["data"],
            "turno_id": r["turno_id"], "motorista_id": r["motorista_id"], "motorista": r["motorista"],
            "modo_preferido": r["modo_preferido"], "viatura": r["viatura"], "capacidade": r["capacidade"],
            "inicio": hhmm(r["inicio"]), "fim": hhmm(r["fim"]), "km": r["km"],
            "minutos_trabalho": r["minutos_trabalho"], "quartel": config.QUARTEL,
            "paragens": [{**dict(p), "hora_prevista": hhmm(p["hora_prevista"]),
                          "marcado": _marcado(p)} for p in paragens]}


def _marcado(p) -> str:
    """O que a listagem marca para esta paragem, para comparar com a hora prevista."""
    if p["marcado_ate"] is not None:
        return f"consulta às {hhmm(p['marcado_ate'])}"
    if p["marcado_desde"] is not None:
        desde = p["marcado_desde"] + (TOLERANCIA_RECOLHA if p["tipo"] == "ida" else 0)
        return f"marcado às {hhmm(desde)}"
    return ""


# ---------------------------------------------------------------- ajustes (US10)
def _simular(con, rota_id, ordem_ids):
    """Recalcula horas, km e trabalho para uma ordem de paragens escolhida à mão."""
    r = con.execute("SELECT t.inicio FROM rota r JOIN turno t ON t.id=r.turno_id WHERE r.id=?", (rota_id,)).fetchone()
    det = {p["id"]: p for p in detalhe_rota(con, rota_id)["paragens"]}
    janelas = {x["id"]: x for x in con.execute("SELECT * FROM perna WHERE id IN (%s)" % ",".join(
        str(det[i]["perna_id"]) for i in ordem_ids) if ordem_ids else "SELECT * FROM perna WHERE 0").fetchall()}
    q = (config.QUARTEL["lat"], config.QUARTEL["lon"])
    pos, t, km, trabalho, avisos, horas = q, r["inicio"], 0.0, 0, [], {}
    for pid in ordem_ids:
        p = det[pid]
        destino = (p["lat"], p["lon"])
        d = km_estrada(pos, destino)
        km += d
        t += minutos_viagem(d)
        trabalho += minutos_viagem(d) + config.MINUTOS_POR_PARAGEM
        j = janelas[p["perna_id"]]
        mn, mx = (j["recolha_min"], j["recolha_max"]) if p["acao"] == "recolha" else (j["entrega_min"], j["entrega_max"])
        if mn is not None and t < mn:
            t = mn
        if mx is not None and t > mx:
            avisos.append(f"{p['utente_ref']}: {p['acao']} às {hhmm(t)}, depois do limite {hhmm(mx)}")
        horas[pid] = t
        t += config.MINUTOS_POR_PARAGEM
        pos = destino
    km += km_estrada(pos, q)
    trabalho += minutos_viagem(km_estrada(pos, q))
    return horas, round(km, 1), trabalho, avisos


def reordenar_rota(con, rota_id, ordem_ids):
    atual = detalhe_rota(con, rota_id)
    ids_atuais = [p["id"] for p in atual["paragens"]]
    if sorted(ordem_ids) != sorted(ids_atuais):
        raise ErroNegocio("a nova ordem tem de conter exatamente as mesmas paragens da rota")
    vistos = set()
    por_id = {p["id"]: p for p in atual["paragens"]}
    for pid in ordem_ids:
        p = por_id[pid]
        if p["acao"] == "entrega" and p["perna_id"] not in vistos:
            raise ErroNegocio(f"{p['utente_ref']}: a entrega não pode vir antes da recolha")
        vistos.add(p["perna_id"])
    horas, km, trabalho, avisos = _simular(con, rota_id, ordem_ids)
    for k, pid in enumerate(ordem_ids, start=1):
        con.execute("UPDATE paragem SET ordem=?, hora_prevista=? WHERE id=?", (k, horas[pid], pid))
    con.execute("UPDATE rota SET km=?, minutos_trabalho=?, estado='proposta' WHERE id=?", (km, trabalho, rota_id))
    con.commit()
    return {**detalhe_rota(con, rota_id), "avisos": avisos}


def mudar_estado(con, rota_id, estado):
    if estado not in ("proposta", "aprovada", "enviada"):
        raise ErroNegocio("estado inválido")
    detalhe_rota(con, rota_id)
    con.execute("UPDATE rota SET estado=? WHERE id=?", (estado, rota_id))
    con.commit()
    return detalhe_rota(con, rota_id)


def _reotimizar(con, listagem_id, turno_id, perna_ids):
    t = con.execute("SELECT t.id, t.inicio, t.fim, v.capacidade FROM turno t JOIN viatura v ON v.id=t.viatura_id "
                    "WHERE t.id=?", (turno_id,)).fetchone()
    turno = TurnoParaOtimizar(t["id"], t["inicio"], t["fim"], t["capacidade"])
    pernas = [_para_otimizar(x) for x in _pernas_da_listagem(con, listagem_id, set(perna_ids))]
    return ordenar_rota(pernas, turno)


def trocar_perna(con, perna_id, turno_destino_id):
    """Passa um serviço para outro motorista e reordena as duas rotas."""
    origem = con.execute("SELECT DISTINCT r.id, r.listagem_id, r.turno_id FROM paragem p JOIN rota r ON r.id=p.rota_id "
                         "WHERE p.perna_id=?", (perna_id,)).fetchone()
    pendente = con.execute("SELECT listagem_id FROM por_atribuir WHERE perna_id=?", (perna_id,)).fetchone()
    if not origem and not pendente:
        raise ErroNegocio("serviço não encontrado em nenhuma rota", 404)
    listagem_id = origem["listagem_id"] if origem else pendente["listagem_id"]
    destino = con.execute("SELECT id FROM rota WHERE listagem_id=? AND turno_id=?",
                          (listagem_id, turno_destino_id)).fetchone()
    if not destino:
        raise ErroNegocio("o motorista de destino não tem rota nesta listagem", 404)
    if origem and origem["turno_id"] == turno_destino_id:
        raise ErroNegocio("o serviço já está nesta rota")

    ids_destino = {x["perna_id"] for x in con.execute("SELECT perna_id FROM paragem WHERE rota_id=?", (destino["id"],))}
    novo_destino = _reotimizar(con, listagem_id, turno_destino_id, ids_destino | {perna_id})
    if novo_destino.por_atribuir:
        raise ErroNegocio("o serviço não cabe no horário ou na viatura deste motorista sem atrasar outros", 409)
    _gravar_rota(con, listagem_id, novo_destino.rotas[0])
    if origem:
        ids_origem = {x["perna_id"] for x in con.execute("SELECT perna_id FROM paragem WHERE rota_id=?", (origem["id"],))}
        novo_origem = _reotimizar(con, listagem_id, origem["turno_id"], ids_origem - {perna_id})
        _gravar_rota(con, listagem_id, novo_origem.rotas[0])
    con.execute("DELETE FROM por_atribuir WHERE perna_id=?", (perna_id,))
    con.commit()
    return {"rotas": listar_rotas(con, listagem_id), "por_atribuir": listar_por_atribuir(con, listagem_id)}


# ---------------------------------------------------------------- motorista (US08, US09, US11)
def gerar_ligacao(con, rota_id):
    r = detalhe_rota(con, rota_id)
    if r["estado"] == "proposta":
        raise ErroNegocio("aprove a rota antes de a enviar ao motorista", 409)
    q = (config.QUARTEL["lat"], config.QUARTEL["lon"])
    pontos = [q] + [(p["lat"], p["lon"]) for p in r["paragens"]] + [q]
    con.execute("UPDATE rota SET estado='enviada' WHERE id=?", (rota_id,))
    con.commit()
    return {"rota_id": rota_id, "motorista": r["motorista"], "ligacoes_navegacao": ligacoes_navegacao(pontos),
            "url_lista": f"/motorista.html?motorista={r['motorista_id']}&data={r['data']}"}


def rota_do_motorista(con, motorista_id, data):
    r = con.execute("""SELECT r.id FROM rota r JOIN turno t ON t.id=r.turno_id
                       WHERE t.motorista_id=? AND t.data=? AND r.estado IN ('aprovada','enviada')
                       ORDER BY r.listagem_id DESC LIMIT 1""", (motorista_id, data)).fetchone()
    if not r:
        raise ErroNegocio("ainda não há rota aprovada para este motorista neste dia", 404)
    det = detalhe_rota(con, r["id"])
    q = (config.QUARTEL["lat"], config.QUARTEL["lon"])
    det["ligacoes_navegacao"] = ligacoes_navegacao([q] + [(p["lat"], p["lon"]) for p in det["paragens"]] + [q])
    return det


def definir_modo(con, motorista_id, modo):
    if modo not in ("navegacao", "lista"):
        raise ErroNegocio("modo inválido: use 'navegacao' ou 'lista'")
    cur = con.execute("UPDATE motorista SET modo_preferido=? WHERE id=?", (modo, motorista_id))
    if cur.rowcount == 0:
        raise ErroNegocio("motorista não encontrado", 404)
    con.commit()
    return {"motorista_id": motorista_id, "modo_preferido": modo}


def listar_motoristas(con):
    return [dict(x) for x in con.execute("SELECT * FROM motorista ORDER BY nome")]


# ---------------------------------------------------------------- direção (US13)
def relatorio_diario(con, data):
    l = con.execute("SELECT id FROM listagem WHERE data=? AND id IN (SELECT listagem_id FROM rota) "
                    "ORDER BY id DESC LIMIT 1", (data,)).fetchone()
    if not l:
        raise ErroNegocio(f"não há distribuição feita para {data}", 404)
    rotas = listar_rotas(con, l["id"])
    linhas = [{"motorista": r["motorista"], "viatura": r["viatura"], "turno": f"{r['inicio']}–{r['fim']}",
               "viagens": r["n_viagens"], "horas": round(r["minutos_trabalho"] / 60, 1), "km": r["km"],
               "estado": r["estado"]} for r in rotas]
    grupos = {}
    for r in rotas:
        grupos.setdefault(r["inicio"] + r["fim"], []).append(r["minutos_trabalho"])
    deseq = max((max(g) - min(g) for g in grupos.values() if len(g) > 1), default=0)
    return {"data": data, "listagem_id": l["id"], "motoristas": linhas,
            "total_viagens": sum(x["viagens"] for x in linhas), "total_km": round(sum(x["km"] for x in linhas), 1),
            "por_atribuir": len(listar_por_atribuir(con, l["id"])), "desequilibrio_min": deseq,
            "limite_min": config.LIMITE_DESEQUILIBRIO_MIN}


def pontos_fixos():
    return [{"nome": n, "lat": la, "lon": lo} for n, (la, lo) in PONTOS_FIXOS.items()]

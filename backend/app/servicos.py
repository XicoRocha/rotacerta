"""Camada de lógica (casos de uso): junta as regras do domínio com a camada de dados.

Cada função recebe a ligação à base de dados e devolve dicionários prontos para a API.
"""
import csv
import hashlib
import io
import re
from datetime import date, timedelta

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
            sid = con.execute("""INSERT INTO servico (listagem_id, linha, utente_ref, utente_nome, processo, origem, destino,
                                 morada_embarque, hora_ida, hora_retorno, tem_retorno, mobilidade)
                                 VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                              (listagem_id, s.linha, s.utente_ref, s.utente_nome, s.processo, s.origem, s.destino,
                               s.morada_embarque, s.hora_ida, s.hora_retorno, int(s.tem_retorno), s.mobilidade)).lastrowid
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
    apagar_nomes_antigos(con)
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


# ---------------------------------------------------------------- turnos do dia (US04)
def _hoje():
    return date.today()   # função à parte para os testes poderem fixar o dia


def apagar_nomes_antigos(con, hoje=None):
    """RGPD (decisão do Sprint 3): o nome do utente só serve no dia do serviço. Apaga-o quando já passaram
    DIAS_NOME_UTENTE dias desde o serviço e desde a importação (uma listagem antiga importada hoje, como a
    de exemplo, mantém os nomes até amanhã). Corre no arranque, em cada importação e sempre que um
    motorista abre a rota; devolve quantos nomes apagou."""
    limite = ((hoje or _hoje()) - timedelta(days=config.DIAS_NOME_UTENTE)).isoformat()
    cur = con.execute("""UPDATE servico SET utente_nome=NULL WHERE utente_nome IS NOT NULL
                         AND listagem_id IN (SELECT id FROM listagem WHERE data < ? AND date(importada_em) < ?)""",
                      (limite, limite))
    con.commit()
    return cur.rowcount


def _data(texto):
    try:
        return date.fromisoformat(str(texto))
    except ValueError:
        raise ErroNegocio("data inválida: use AAAA-MM-DD")


def _rota_fechada(con, turno_id):
    return con.execute("SELECT 1 FROM rota WHERE turno_id=? AND estado IN ('aprovada', 'enviada')",
                       (turno_id,)).fetchone() is not None


def _remover_rotas_propostas(con, turno_id):
    """Os horários deste turno mudaram: a rota proposta deixa de servir e é preciso distribuir de novo."""
    n = con.execute("SELECT COUNT(*) FROM rota WHERE turno_id=?", (turno_id,)).fetchone()[0]
    con.execute("DELETE FROM paragem WHERE rota_id IN (SELECT id FROM rota WHERE turno_id=?)", (turno_id,))
    con.execute("DELETE FROM rota WHERE turno_id=?", (turno_id,))
    return n


def _id_motorista(con, nome):
    nome = str(nome or "").strip()
    if not nome:
        raise ErroNegocio("indique o motorista")
    con.execute("INSERT OR IGNORE INTO motorista (nome) VALUES (?)", (nome,))
    return con.execute("SELECT id FROM motorista WHERE nome=?", (nome,)).fetchone()[0]


def _id_viatura(con, matricula, capacidade=None):
    """Viatura pela matrícula; se ainda não existir na lista de viaturas, é acrescentada."""
    matricula = str(matricula or "").strip()
    if not matricula:
        return None
    v = con.execute("SELECT id FROM viatura WHERE matricula=? COLLATE NOCASE", (matricula,)).fetchone()
    if v:
        if capacidade not in (None, ""):
            if int(capacidade) <= 0:
                raise ErroNegocio("a capacidade da viatura tem de ser maior do que 0")
            con.execute("UPDATE viatura SET capacidade=? WHERE id=?", (int(capacidade), v["id"]))
        return v["id"]
    cap = int(capacidade) if capacidade not in (None, "") else 4
    if cap <= 0:
        raise ErroNegocio("a capacidade da viatura tem de ser maior do que 0")
    return con.execute("INSERT INTO viatura (matricula, capacidade) VALUES (?, ?)", (matricula, cap)).lastrowid


def _viatura_livre(con, data, inicio, fim, sem_ser=(), motorista_id=None):
    """Uma viatura disponível que ninguém usa nesse dia à mesma hora. Prefere a que o mesmo motorista já
    tem noutro período do dia, depois as que não são a viatura habitual de outro motorista e, entre essas,
    as que levam mais utentes. Uma viatura pode servir dois motoristas em horas diferentes."""
    ocupadas = {r[0] for r in con.execute(
        "SELECT viatura_id FROM turno WHERE data=? AND viatura_id IS NOT NULL AND inicio < ? AND fim > ?",
        (data, fim, inicio))}
    do_motorista = {r[0] for r in con.execute(
        "SELECT viatura_id FROM turno WHERE data=? AND motorista_id=? AND viatura_id IS NOT NULL", (data, motorista_id))}
    livres = [r for r in con.execute("SELECT id, capacidade, matricula FROM viatura WHERE ativa=1") if r["id"] not in ocupadas]
    livres.sort(key=lambda r: (r["id"] not in do_motorista, r["id"] in sem_ser, -r["capacidade"], r["matricula"]))
    return livres[0]["id"] if livres else None


def _texto_periodos(periodos):
    return " + ".join(f"{hhmm(i)}–{hhmm(f)}" for i, f in periodos)


def _semanal_do_dia(con, data):
    """{motorista_id: {"periodos": [(inicio, fim), ...], "viatura_id": habitual ou None}} para esse dia da semana."""
    d = _data(data)
    res = {}
    for h in con.execute("""SELECT h.motorista_id, h.inicio, h.fim, v.id AS viatura_id FROM horario_semanal h
                            JOIN motorista m ON m.id=h.motorista_id
                            LEFT JOIN viatura v ON v.id=m.viatura_habitual_id AND v.ativa=1
                            WHERE h.dia=? AND m.no_horario=1 ORDER BY h.inicio""", (d.weekday(),)):
        res.setdefault(h["motorista_id"], {"periodos": [], "viatura_id": h["viatura_id"]})["periodos"].append(
            (h["inicio"], h["fim"]))
    return res


def _aplicar_semanal(con, data, mid, previsto, linhas, habituais):
    """Põe os turnos semanais de um motorista nesse dia iguais ao horário semanal (período a período)."""
    mudou = False
    periodos = previsto["periodos"] if previsto else []
    for k, (i, f) in enumerate(periodos):
        t = linhas[k] if k < len(linhas) else None
        if t is None:
            vid = previsto["viatura_id"] or _viatura_livre(con, data, i, f, habituais, mid)
            con.execute("INSERT INTO turno (data, motorista_id, viatura_id, inicio, fim, origem) VALUES (?,?,?,?,?,'semanal')",
                        (data, mid, vid, i, f))
            mudou = True
            continue
        vid = previsto["viatura_id"] or t["viatura_id"] or _viatura_livre(con, data, i, f, habituais, mid)
        if (t["inicio"], t["fim"], t["viatura_id"]) != (i, f, vid) and not _rota_fechada(con, t["id"]):
            _remover_rotas_propostas(con, t["id"])
            con.execute("UPDATE turno SET inicio=?, fim=?, viatura_id=? WHERE id=?", (i, f, vid, t["id"]))
            mudou = True
    for t in linhas[len(periodos):]:
        if not _rota_fechada(con, t["id"]):
            _remover_rotas_propostas(con, t["id"])
            con.execute("DELETE FROM turno WHERE id=?", (t["id"],))
            mudou = True
    return mudou


def preparar_dia(con, data):
    """US19: os turnos de um dia vêm do horário semanal. Quem tem horário nesse dia da semana recebe os
    seus períodos, exceto se a central lhe deu folga ou mudou o dia dele (origem 'dia'). Se o horário
    semanal mudar, os dias de hoje em diante acompanham; os dias passados que já tinham turnos e as rotas
    aprovadas ou enviadas nunca são alterados."""
    d = _data(data)
    existentes = {}
    for t in con.execute("SELECT id, motorista_id, viatura_id, inicio, fim, origem FROM turno WHERE data=? ORDER BY inicio",
                         (data,)):
        existentes.setdefault(t["motorista_id"], []).append(t)
    folgas = {r[0] for r in con.execute("SELECT motorista_id FROM turno_folga WHERE data=?", (data,))}
    if d < _hoje() and (existentes or folgas):
        return False
    previstos = _semanal_do_dia(con, data)
    habituais = {p["viatura_id"] for p in previstos.values() if p["viatura_id"]}
    mudou = False
    def ordem(m):   # primeiro quem tem viatura habitual; depois por hora de entrada
        p = previstos.get(m)
        return (p is None or p["viatura_id"] is None, p["periodos"][0][0] if p else 0, m)
    for mid in sorted(set(previstos) | set(existentes), key=ordem):
        linhas = existentes.get(mid, [])
        if mid in folgas or any(t["origem"] == "dia" for t in linhas):
            continue   # a central tratou deste motorista só para este dia
        mudou |= _aplicar_semanal(con, data, mid, previstos.get(mid), linhas, habituais)
    if mudou:
        con.commit()
    return mudou


def _sobrepoe(a_i, a_f, b_i, b_f):
    return a_i < b_f and b_i < a_f


def criar_turno(con, data, motorista, viatura, capacidade, inicio, fim, turno_id=None):
    """Turno só para este dia: acrescenta um motorista ou um período, ou muda as horas/viatura de um
    período (o indicado em turno_id, ou o que se sobrepõe às horas novas). O horário semanal não muda."""
    _data(data)
    i, f = ler_hora(inicio), ler_hora(fim)
    if i is None or f is None or f <= i:
        raise ErroNegocio("horário inválido: use HH:MM e fim depois do início")
    mid = _id_motorista(con, motorista)
    vid = _id_viatura(con, viatura, capacidade)
    linhas = con.execute("SELECT id, viatura_id, inicio, fim FROM turno WHERE data=? AND motorista_id=?",
                         (data, mid)).fetchall()
    if turno_id is not None:
        alvo = next((t for t in linhas if t["id"] == turno_id), None)
        if alvo is None:
            raise ErroNegocio("turno não encontrado neste dia para este motorista", 404)
    else:
        alvo = next((t for t in linhas if _sobrepoe(i, f, t["inicio"], t["fim"])), None)
    outros = [t for t in linhas if not alvo or t["id"] != alvo["id"]]
    if any(_sobrepoe(i, f, t["inicio"], t["fim"]) for t in outros):
        raise ErroNegocio("este período sobrepõe-se a outro período do mesmo motorista neste dia")
    if alvo:
        if (alvo["viatura_id"], alvo["inicio"], alvo["fim"]) != (vid, i, f):
            if _rota_fechada(con, alvo["id"]):
                raise ErroNegocio("a rota deste motorista já foi aprovada ou enviada: não é possível mudar o turno", 409)
            _remover_rotas_propostas(con, alvo["id"])
        con.execute("UPDATE turno SET viatura_id=?, inicio=?, fim=?, origem='dia' WHERE id=?", (vid, i, f, alvo["id"]))
        tid = alvo["id"]
    else:
        tid = con.execute("INSERT INTO turno (data, motorista_id, viatura_id, inicio, fim, origem) VALUES (?,?,?,?,?,'dia')",
                          (data, mid, vid, i, f)).lastrowid
    con.execute("UPDATE turno SET origem='dia' WHERE data=? AND motorista_id=?", (data, mid))
    con.execute("DELETE FROM turno_folga WHERE data=? AND motorista_id=?", (data, mid))
    con.commit()
    return tid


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
    preparar_dia(con, data)
    semanal = _semanal_do_dia(con, data)
    linhas = con.execute("""SELECT t.id, t.data, t.inicio, t.fim, t.origem, m.id AS motorista_id, m.nome AS motorista,
                            v.matricula AS viatura, v.capacidade FROM turno t
                            JOIN motorista m ON m.id=t.motorista_id LEFT JOIN viatura v ON v.id=t.viatura_id
                            WHERE t.data=? ORDER BY t.inicio, m.nome""", (data,)).fetchall()
    return [{**dict(l), "inicio": hhmm(l["inicio"]), "fim": hhmm(l["fim"]),
             "horario_semanal": _texto_periodos(semanal[l["motorista_id"]]["periodos"]) if l["motorista_id"] in semanal else None}
            for l in linhas]


def folgas_do_dia(con, data):
    """Motoristas que têm horário semanal neste dia mas foram tirados só deste dia."""
    semanal = _semanal_do_dia(con, data)
    return [{"motorista_id": r["id"], "motorista": r["nome"],
             "horario_semanal": _texto_periodos(semanal[r["id"]]["periodos"]) if r["id"] in semanal else None}
            for r in con.execute("""SELECT m.id, m.nome FROM turno_folga f JOIN motorista m ON m.id=f.motorista_id
                                    WHERE f.data=? ORDER BY m.nome""", (data,))]


def apagar_turno(con, turno_id):
    """Tira um período de um motorista num dia. Se ele tem horário semanal nesse dia, o dia dele passa a
    ser tratado à mão (e, se não ficar nenhum período, fica de folga); o horário semanal não muda.
    As rotas ainda propostas desse turno são removidas; se já foi aprovada ou enviada, não pode ser apagado."""
    t = con.execute("SELECT id, data, motorista_id FROM turno WHERE id=?", (turno_id,)).fetchone()
    if not t:
        raise ErroNegocio("turno não encontrado", 404)
    if _rota_fechada(con, turno_id):
        raise ErroNegocio("a rota deste motorista já foi aprovada ou enviada: não é possível apagar o turno", 409)
    rotas = _remover_rotas_propostas(con, turno_id)
    con.execute("DELETE FROM turno WHERE id=?", (turno_id,))
    folga = False
    if t["motorista_id"] in _semanal_do_dia(con, t["data"]):
        con.execute("UPDATE turno SET origem='dia' WHERE data=? AND motorista_id=?", (t["data"], t["motorista_id"]))
        resto = con.execute("SELECT COUNT(*) FROM turno WHERE data=? AND motorista_id=?",
                            (t["data"], t["motorista_id"])).fetchone()[0]
        if not resto:
            con.execute("INSERT OR IGNORE INTO turno_folga (data, motorista_id) VALUES (?, ?)", (t["data"], t["motorista_id"]))
            folga = True
    con.commit()
    return {"apagado": turno_id, "rotas_removidas": rotas, "folga": folga}


def repor_semanal(con, data, motorista_id):
    """Desfaz o que foi mudado só neste dia: o motorista volta aos períodos do horário semanal."""
    semanal = _semanal_do_dia(con, data)
    if motorista_id not in semanal:
        raise ErroNegocio("este motorista não tem horário semanal neste dia", 404)
    linhas = con.execute("SELECT id, viatura_id, inicio, fim, origem FROM turno WHERE data=? AND motorista_id=? ORDER BY inicio",
                         (data, motorista_id)).fetchall()
    for t in linhas:
        if _rota_fechada(con, t["id"]):
            raise ErroNegocio("a rota deste motorista já foi aprovada ou enviada: não é possível mudar o turno", 409)
    con.execute("DELETE FROM turno_folga WHERE data=? AND motorista_id=?", (data, motorista_id))
    con.execute("UPDATE turno SET origem='semanal' WHERE data=? AND motorista_id=?", (data, motorista_id))
    habituais = {p["viatura_id"] for p in semanal.values() if p["viatura_id"]}
    _aplicar_semanal(con, data, motorista_id, semanal[motorista_id], linhas, habituais)
    con.commit()
    return listar_turnos(con, data)


# ---------------------------------------------------------------- viaturas (US19)
def listar_viaturas(con):
    return [{**dict(v), "ativa": bool(v["ativa"])} for v in con.execute(
        """SELECT v.id, v.matricula, v.tipo, v.capacidade, v.ativa,
                  (SELECT COUNT(*) FROM motorista m WHERE m.viatura_habitual_id=v.id AND m.no_horario=1) AS habitual_de
           FROM viatura v ORDER BY v.ativa DESC, v.matricula""")]


def guardar_viaturas(con, viaturas):
    """Substitui a lista de viaturas. As que saem da lista são apagadas; se já foram usadas em dias
    anteriores, ficam guardadas para o histórico mas marcadas como não disponíveis."""
    erros, vistos = [], set()
    for k, v in enumerate(viaturas, start=1):
        mat = str(v.get("matricula") or "").strip()
        rot = f"linha {k}" + (f" ({mat})" if mat else "")
        if not mat:
            erros.append(f"{rot}: falta a matrícula ou identificação")
        elif mat.lower() in vistos:
            erros.append(f"{rot}: a viatura aparece repetida")
        vistos.add(mat.lower())
        try:
            if int(v.get("capacidade") or 0) <= 0:
                raise ValueError
        except (TypeError, ValueError):
            erros.append(f"{rot}: os lugares têm de ser um número maior do que 0")
    if erros:
        raise ErroNegocio("as viaturas não foram guardadas:\n" + "\n".join(erros))
    ficam = set()
    for v in viaturas:
        mat, tipo = str(v["matricula"]).strip(), str(v.get("tipo") or "VDTD").strip() or "VDTD"
        atual = None
        if v.get("id"):
            atual = con.execute("SELECT id FROM viatura WHERE id=?", (v["id"],)).fetchone()
        if not atual:
            atual = con.execute("SELECT id FROM viatura WHERE matricula=? COLLATE NOCASE", (mat,)).fetchone()
        if atual:
            outra = con.execute("SELECT id FROM viatura WHERE matricula=? COLLATE NOCASE AND id<>?", (mat, atual["id"])).fetchone()
            if outra:   # mudou o nome para o de uma viatura já guardada: junta-as
                con.execute("UPDATE turno SET viatura_id=? WHERE viatura_id=?", (atual["id"], outra["id"]))
                con.execute("UPDATE motorista SET viatura_habitual_id=? WHERE viatura_habitual_id=?", (atual["id"], outra["id"]))
                con.execute("DELETE FROM viatura WHERE id=?", (outra["id"],))
            con.execute("UPDATE viatura SET matricula=?, tipo=?, capacidade=?, ativa=? WHERE id=?",
                        (mat, tipo, int(v["capacidade"]), 1 if v.get("ativa", True) else 0, atual["id"]))
            ficam.add(atual["id"])
        else:
            ficam.add(con.execute("INSERT INTO viatura (matricula, tipo, capacidade, ativa) VALUES (?,?,?,?)",
                                  (mat, tipo, int(v["capacidade"]), 1 if v.get("ativa", True) else 0)).lastrowid)
    for (vid,) in con.execute("SELECT id FROM viatura").fetchall():
        if vid in ficam:
            continue
        con.execute("UPDATE motorista SET viatura_habitual_id=NULL WHERE viatura_habitual_id=?", (vid,))
        if con.execute("SELECT 1 FROM turno WHERE viatura_id=?", (vid,)).fetchone():
            con.execute("UPDATE viatura SET ativa=0 WHERE id=?", (vid,))
        else:
            con.execute("DELETE FROM viatura WHERE id=?", (vid,))
    con.commit()
    return listar_viaturas(con)


# ---------------------------------------------------------------- horário semanal (US19)
DIAS_SEMANA = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
_INTERVALO = re.compile(r"^\s*(\d{1,2})(?:[:h.](\d{2}))?\s*h?\s*(?:-|–|—|a|às|as|até)\s*(\d{1,2})(?:[:h.](\d{2}))?\s*h?\s*$",
                        re.IGNORECASE)
_SEPARADOR_PERIODOS = re.compile(r"\s*(?:\+|/|;|\|| e )\s*", re.IGNORECASE)


def ler_intervalo(texto):
    """'07:00-15:00', '7-15', '7h30-15h' ou '08:00 às 16:00' -> (420, 900)."""
    t = str(texto or "").strip()
    m = _INTERVALO.match(t)
    if not m:
        raise ErroNegocio(f"«{t}» não é um horário: escreva por exemplo 07:00-15:00 (ou deixe vazio para folga)")
    h1, m1, h2, m2 = int(m.group(1)), int(m.group(2) or 0), int(m.group(3)), int(m.group(4) or 0)
    if h1 > 23 or h2 > 24 or m1 > 59 or m2 > 59 or (h2 == 24 and m2):
        raise ErroNegocio(f"«{t}» tem horas impossíveis")
    i, f = h1 * 60 + m1, h2 * 60 + m2
    if f <= i:
        raise ErroNegocio(f"«{t}»: o fim tem de ser depois do início (turnos que passam a meia-noite ainda não são aceites)")
    return i, f


def ler_periodos(texto):
    """'12:00-18:00 + 21:30-23:00' -> [(720, 1080), (1290, 1380)]. Vazio ou 'folga' -> []."""
    t = str(texto or "").strip()
    if not t or normalizar(t) in ("folga", "-", "–", "f"):
        return []
    periodos = sorted(ler_intervalo(p) for p in _SEPARADOR_PERIODOS.split(t) if p.strip())
    for (a_i, a_f), (b_i, b_f) in zip(periodos, periodos[1:]):
        if b_i < a_f:
            raise ErroNegocio(f"«{t}»: os períodos sobrepõem-se")
    return periodos


def _texto_semanal(periodos):
    return " + ".join(f"{hhmm(i)}-{hhmm(f)}" for i, f in periodos)


def horario_semanal(con):
    linhas = con.execute("""SELECT m.id, m.nome, v.id AS viatura_id, v.matricula, v.capacidade FROM motorista m
                            LEFT JOIN viatura v ON v.id=m.viatura_habitual_id
                            WHERE m.no_horario=1 ORDER BY m.nome""").fetchall()
    resultado = []
    for m in linhas:
        dias = [[] for _ in range(7)]
        for h in con.execute("SELECT dia, inicio, fim FROM horario_semanal WHERE motorista_id=? ORDER BY inicio", (m["id"],)):
            dias[h["dia"]].append((h["inicio"], h["fim"]))
        resultado.append({"motorista_id": m["id"], "motorista": m["nome"], "viatura_id": m["viatura_id"],
                          "viatura": m["matricula"] or "", "capacidade": m["capacidade"],
                          "dias": [_texto_semanal(d) for d in dias]})
    return resultado


def guardar_horario_semanal(con, motoristas):
    """Substitui o horário semanal inteiro (é o que a central vê na aba «Horários semanais»).
    A viatura habitual é opcional. Primeiro valida tudo; se houver um erro, nada é gravado.
    Depois os dias de hoje em diante que já tinham turnos acompanham a mudança."""
    erros, vistos, validos = [], set(), []
    for k, m in enumerate(motoristas, start=1):
        nome = str(m.get("motorista") or "").strip()
        rotulo = f"linha {k}" + (f" ({nome})" if nome else "")
        if not nome:
            erros.append(f"{rotulo}: falta o nome do motorista")
            continue
        if nome.lower() in vistos:
            erros.append(f"{rotulo}: o motorista aparece repetido")
        vistos.add(nome.lower())
        dias = list(m.get("dias") or [])
        if len(dias) != 7:
            erros.append(f"{rotulo}: são precisos os 7 dias da semana (vazio = folga)")
            continue
        periodos = []
        for d, texto in enumerate(dias):
            try:
                periodos.append(ler_periodos(texto))
            except ErroNegocio as e:
                erros.append(f"{rotulo}, {DIAS_SEMANA[d]}: {e}")
        validos.append((nome, m.get("viatura_id"), str(m.get("viatura") or "").strip(), m.get("capacidade"), periodos))
    if erros:
        raise ErroNegocio("o horário semanal não foi guardado:\n" + "\n".join(erros))
    ficam = set()
    for nome, viatura_id, viatura, capacidade, periodos in validos:
        mid = _id_motorista(con, nome)
        if viatura_id and con.execute("SELECT 1 FROM viatura WHERE id=?", (viatura_id,)).fetchone():
            vid = viatura_id
        else:   # pelo nome (ficheiro CSV ou versão antiga do ecrã); uma viatura nova entra na lista
            existe = con.execute("SELECT id FROM viatura WHERE matricula=? COLLATE NOCASE", (viatura,)).fetchone() if viatura else None
            vid = existe["id"] if existe else _id_viatura(con, viatura, capacidade)
        ficam.add(mid)
        con.execute("UPDATE motorista SET viatura_habitual_id=?, no_horario=1 WHERE id=?", (vid, mid))
        con.execute("DELETE FROM horario_semanal WHERE motorista_id=?", (mid,))
        con.executemany("INSERT INTO horario_semanal (motorista_id, dia, inicio, fim) VALUES (?,?,?,?)",
                        [(mid, d, i, f) for d, ps in enumerate(periodos) for i, f in ps])
    for (mid,) in con.execute("SELECT id FROM motorista WHERE no_horario=1").fetchall():
        if mid not in ficam:   # saiu do horário semanal
            con.execute("UPDATE motorista SET no_horario=0, viatura_habitual_id=NULL WHERE id=?", (mid,))
            con.execute("DELETE FROM horario_semanal WHERE motorista_id=?", (mid,))
    con.commit()
    dias = [r[0] for r in con.execute(
        "SELECT data FROM turno WHERE data>=? UNION SELECT data FROM turno_folga WHERE data>=? ORDER BY 1",
        (_hoje().isoformat(), _hoje().isoformat()))]
    atualizados = [d for d in dias if preparar_dia(con, d)]
    return {"motoristas": len(validos), "dias_atualizados": atualizados}


def importar_horario_semanal(con, conteudo: bytes):
    """CSV com ';': Motorista;Viatura;Capacidade;Seg;Ter;Qua;Qui;Sex;Sáb;Dom (vazio = folga;
    horário partido: 12:00-18:00 + 21:30-23:00; a viatura é opcional)."""
    leitor = csv.reader(io.StringIO(conteudo.decode("utf-8-sig")), delimiter=";")
    cabecalho = [normalizar(c) for c in next(leitor, [])]
    if cabecalho[:3] != ["motorista", "viatura", "capacidade"] or len(cabecalho) < 10:
        raise ErroNegocio("o ficheiro tem de ter as colunas Motorista;Viatura;Capacidade;Seg;Ter;Qua;Qui;Sex;Sáb;Dom")
    motoristas = [{"motorista": l[0], "viatura": l[1], "capacidade": (l[2] or None), "dias": (l[3:10] + [""] * 7)[:7]}
                  for l in leitor if any(c.strip() for c in l)]
    return guardar_horario_semanal(con, motoristas)


def exportar_horario_semanal(con):
    linhas = ["Motorista;Viatura;Capacidade;" + ";".join(DIAS_SEMANA)]
    linhas += [f"{m['motorista']};{m['viatura']};{m['capacidade'] or ''};" + ";".join(m["dias"]) for m in horario_semanal(con)]
    return "﻿" + "\r\n".join(linhas) + "\r\n"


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
    preparar_dia(con, data)
    sem_viatura = con.execute("""SELECT m.nome, t.inicio, t.fim FROM turno t JOIN motorista m ON m.id=t.motorista_id
                                 WHERE t.data=? AND t.viatura_id IS NULL ORDER BY t.inicio""", (data,)).fetchall()
    if sem_viatura:
        raise ErroNegocio("falta escolher a viatura de: " + ", ".join(
            f"{r['nome']} ({hhmm(r['inicio'])}–{hhmm(r['fim'])})" for r in sem_viatura) +
            ". Escolha-a no passo 2 ou acrescente viaturas disponíveis na aba «Viaturas».", 409)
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
        raise ErroNegocio(f"não há turnos registados para {l['data']}: registe os horários primeiro (aba «Horários semanais» ou só para este dia)", 409)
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
        LEFT JOIN viatura v ON v.id=t.viatura_id WHERE r.listagem_id=? ORDER BY t.inicio, m.nome""",
                         (listagem_id,)).fetchall()
    return [{**dict(x), "inicio": hhmm(x["inicio"]), "fim": hhmm(x["fim"])} for x in linhas]


def detalhe_rota(con, rota_id):
    r = con.execute("""SELECT r.*, t.inicio, t.fim, t.data, m.id AS motorista_id, m.nome AS motorista,
                       m.modo_preferido, v.matricula AS viatura, v.capacidade
                       FROM rota r JOIN turno t ON t.id=r.turno_id JOIN motorista m ON m.id=t.motorista_id
                       LEFT JOIN viatura v ON v.id=t.viatura_id WHERE r.id=?""", (rota_id,)).fetchone()
    if not r:
        raise ErroNegocio("rota não encontrada", 404)
    paragens = con.execute("""
        SELECT p.id, p.ordem, p.acao, p.hora_prevista, p.perna_id, e.tipo, COALESCE('Proc. ' || s.processo, s.utente_ref) AS utente_ref, s.utente_nome, s.mobilidade,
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


def rota_do_motorista(con, motorista_id, data, turno_id=None, agora=None):
    """A rota aprovada do motorista nesse dia. Com horário partido há uma rota por período: abre a do
    período pedido (turno_id) ou, sem pedido, a do período que ainda não acabou."""
    apagar_nomes_antigos(con)
    rotas = con.execute("""SELECT r.id, r.listagem_id, t.id AS turno_id, t.inicio, t.fim FROM rota r JOIN turno t ON t.id=r.turno_id
                           WHERE t.motorista_id=? AND t.data=? AND r.estado IN ('aprovada','enviada')
                           ORDER BY r.listagem_id DESC, t.inicio""", (motorista_id, data)).fetchall()
    rotas = [x for x in rotas if x["listagem_id"] == rotas[0]["listagem_id"]] if rotas else []
    if not rotas:
        raise ErroNegocio("ainda não há rota aprovada para este motorista neste dia", 404)
    if turno_id is not None:
        r = next((x for x in rotas if x["turno_id"] == turno_id), None)
        if r is None:
            raise ErroNegocio("este período não tem rota aprovada", 404)
    else:
        if agora is None:
            from datetime import datetime
            agora = datetime.now().hour * 60 + datetime.now().minute if data == _hoje().isoformat() else -1
        r = next((x for x in rotas if x["fim"] > agora), rotas[-1])
    det = detalhe_rota(con, r["id"])
    det["periodos"] = [{"turno_id": x["turno_id"], "inicio": hhmm(x["inicio"]), "fim": hhmm(x["fim"])} for x in rotas]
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

"""Camada de interface — API REST (JSON). Documentação automática em /docs (OpenAPI)."""
from typing import List, Optional

from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from .. import servicos as s
from ..config import PASTA_EXEMPLOS
from ..conversores import FONTES, ErroImportacao
from ..conversores.rotacerta import COLUNAS

from .rotas_auth import autorizar, get_con   # noqa: E402  (a mesma ligação, substituída em main.py)

# US12/NF03: todas as rotas desta API exigem sessão aberta e um perfil com acesso (ver rotas_auth.autorizar)
router = APIRouter(prefix="/api", dependencies=[Depends(autorizar)])


def _executar(func, *args, **kwargs):
    try:
        return func(*args, **kwargs)
    except ErroImportacao as e:
        raise HTTPException(400, {"mensagem": "ficheiro inválido: nada foi importado",
                                  "erros": [{"linha": x.linha, "campo": x.campo, "mensagem": x.mensagem} for x in e.erros]})
    except s.ErroNegocio as e:
        raise HTTPException(e.codigo, {"mensagem": str(e)})


class PontoCoords(BaseModel):
    lat: float
    lon: float


class NovoTurno(BaseModel):
    data: str = Field(..., examples=["2026-12-04"])
    motorista: str
    viatura: Optional[str] = None
    capacidade: Optional[int] = None
    turno_id: Optional[int] = Field(None, description="período a mudar; sem ele, muda o que se sobrepõe ou acrescenta um")
    inicio: str = Field(..., examples=["08:00"])
    fim: str = Field(..., examples=["16:00"])


class MotoristaSemanal(BaseModel):
    motorista: str
    viatura_id: Optional[int] = None
    viatura: Optional[str] = Field(None, description="viatura habitual (opcional)")
    capacidade: Optional[int] = None
    dias: List[str] = Field(..., min_length=7, max_length=7,
                            description="Seg..Dom; vazio = folga; horário partido: 12:00-18:00 + 21:30-23:00",
                            examples=[["07:00-15:00"] * 5 + ["", ""]])


class Viatura(BaseModel):
    id: Optional[int] = None
    matricula: str
    tipo: str = "VDTD"
    capacidade: int = 4
    ativa: bool = True


class ListaViaturas(BaseModel):
    viaturas: List[Viatura]


class HorarioSemanal(BaseModel):
    motoristas: List[MotoristaSemanal]


class ReporTurno(BaseModel):
    data: str
    motorista_id: int


class PedidoDistribuir(BaseModel):
    limite_desequilibrio_min: Optional[int] = None


class AlteracaoRota(BaseModel):
    paragens: Optional[List[int]] = None
    estado: Optional[str] = None


class TrocaPerna(BaseModel):
    turno_id: int


class ModoMotorista(BaseModel):
    modo_preferido: str


# ---- listagens (US01, US02, US03, US21)
@router.post("/listagens", status_code=201)
async def importar(ficheiro: UploadFile = File(...), fonte: Optional[str] = Form(None), data: Optional[str] = Form(None),
                   substituir: bool = Form(False), con=Depends(get_con)):
    """Importa um ficheiro: o formato (PDF da Decimal ou formato RotaCerta CSV/JSON) é reconhecido sozinho."""
    conteudo = await ficheiro.read()
    return _executar(s.importar_listagem, con, conteudo, fonte, ficheiro.filename, data, substituir)


@router.post("/listagens/json", status_code=201)
def importar_json(corpo: dict = Body(..., examples=[{"data": "2026-12-04", "servicos": [
        {"processo": "2430", "utente": "Nome", "rua": "Rua do Exemplo", "porta": "12", "codigo_postal": "4410-123",
         "freguesia": "Canelas", "origem": "casa", "destino": "Hospital Santos Silva", "hora_recolha": "08:15",
         "hora_consulta": "09:00", "regresso": "Sim", "hora_regresso": "11:30", "mobilidade": "sentado",
         "acompanhante": "Não"}]}]),
                  substituir: bool = False, con=Depends(get_con)):
    """Entrada para outros sistemas (US21): a listagem no formato RotaCerta em JSON."""
    import json
    conteudo = json.dumps(corpo, ensure_ascii=False).encode("utf-8")
    return _executar(s.importar_listagem, con, conteudo, "rotacerta", "api.json", None, substituir)


@router.get("/formato")
def formato():
    """O formato RotaCerta: colunas aceites e fontes reconhecidas."""
    return {"colunas": COLUNAS, "obrigatorias": ["utente", "origem", "destino"], "fontes": FONTES,
            "modelo": "/api/formato/modelo.csv"}


@router.get("/formato/modelo.csv")
def modelo_formato():
    return FileResponse(PASTA_EXEMPLOS / "modelo_rotacerta.csv", media_type="text/csv",
                        filename="modelo_rotacerta.csv")


@router.post("/listagens/exemplo", status_code=201)
def importar_exemplo(fonte: str = "rotacerta", con=Depends(get_con)):
    nome = {"rotacerta": "rotacerta_2026-12-04.csv", "pdf": "listagem_transportados_2026-12-04.pdf"}.get(fonte)
    if not nome:
        raise HTTPException(400, {"mensagem": "exemplo inválido (use rotacerta ou pdf)"})
    return _executar(s.importar_listagem, con, (PASTA_EXEMPLOS / nome).read_bytes(), fonte, nome)


@router.get("/listagens")
def listagens(con=Depends(get_con)):
    return s.listar_listagens(con)


@router.get("/listagens/{listagem_id}")
def listagem(listagem_id: int, con=Depends(get_con)):
    return _executar(s.resumo_listagem, con, listagem_id)


@router.get("/listagens/{listagem_id}/servicos")
def servicos(listagem_id: int, con=Depends(get_con)):
    return s.servicos_da_listagem(con, listagem_id)


# ---- moradas (US06, US20)
@router.post("/pontos/{ponto_id}/mesma")
def mesma_casa(ponto_id: int, con=Depends(get_con)):
    """'É a mesma casa que a sugerida': junta as duas e as viagens passam a usar a já confirmada."""
    return _executar(s.usar_sugestao, con, ponto_id)


@router.get("/listagens/{listagem_id}/pontos")
def pontos(listagem_id: int, confirmado: bool = False, con=Depends(get_con)):
    return s.pontos_por_confirmar(con, listagem_id) if not confirmado else []


@router.patch("/pontos/{ponto_id}")
def confirmar(ponto_id: int, corpo: PontoCoords, con=Depends(get_con)):
    return _executar(s.confirmar_ponto, con, ponto_id, corpo.lat, corpo.lon)


@router.get("/pontos-fixos")
def fixos():
    return s.pontos_fixos()


# ---- turnos (US04)
@router.get("/turnos")
def turnos(data: str, con=Depends(get_con)):
    return _executar(s.listar_turnos, con, data)


@router.post("/turnos", status_code=201)
def novo_turno(t: NovoTurno, con=Depends(get_con)):
    tid = _executar(s.criar_turno, con, t.data, t.motorista, t.viatura, t.capacidade, t.inicio, t.fim, t.turno_id)
    return {"id": tid}


@router.delete("/turnos/{turno_id}")
def apagar_turno(turno_id: int, con=Depends(get_con)):
    return _executar(s.apagar_turno, con, turno_id)


@router.get("/turnos/folgas")
def folgas(data: str, con=Depends(get_con)):
    return _executar(s.folgas_do_dia, con, data)


@router.post("/turnos/repor")
def repor_turno(corpo: ReporTurno, con=Depends(get_con)):
    return _executar(s.repor_semanal, con, corpo.data, corpo.motorista_id)


# ---- horário semanal (US19)
@router.get("/horario-semanal")
def ver_horario_semanal(con=Depends(get_con)):
    return s.horario_semanal(con)


@router.get("/horario-semanal/ficheiro.csv")
def exportar_horario_semanal(con=Depends(get_con)):
    return Response(s.exportar_horario_semanal(con), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="horario_semanal.csv"'})


# ---- viaturas disponíveis (US19)
@router.get("/viaturas")
def viaturas(con=Depends(get_con)):
    return s.listar_viaturas(con)


@router.put("/viaturas")
def guardar_viaturas(corpo: ListaViaturas, con=Depends(get_con)):
    return _executar(s.guardar_viaturas, con, [v.model_dump() for v in corpo.viaturas])


@router.put("/horario-semanal")
def guardar_horario_semanal(corpo: HorarioSemanal, con=Depends(get_con)):
    return _executar(s.guardar_horario_semanal, con, [m.model_dump() for m in corpo.motoristas])


@router.post("/horario-semanal/importar")
async def importar_horario_semanal(ficheiro: UploadFile = File(...), con=Depends(get_con)):
    return _executar(s.importar_horario_semanal, con, await ficheiro.read())


@router.post("/horario-semanal/exemplo")
def horario_semanal_exemplo(con=Depends(get_con)):
    return _executar(s.importar_horario_semanal, con, (PASTA_EXEMPLOS / "horario_semanal.csv").read_bytes())


@router.post("/turnos/importar", status_code=201)
async def importar_turnos(ficheiro: UploadFile = File(...), con=Depends(get_con)):
    return {"turnos_importados": _executar(s.importar_turnos, con, await ficheiro.read())}


@router.post("/turnos/exemplo", status_code=201)
def turnos_exemplo(con=Depends(get_con)):
    n = _executar(s.importar_turnos, con, (PASTA_EXEMPLOS / "turnos_2026-12-04.csv").read_bytes())
    return {"turnos_importados": n}


# ---- distribuição e rotas (US05, US07, US10)
@router.post("/listagens/{listagem_id}/distribuir")
def distribuir(listagem_id: int, corpo: PedidoDistribuir = PedidoDistribuir(), con=Depends(get_con)):
    return _executar(s.distribuir_listagem, con, listagem_id, corpo.limite_desequilibrio_min)


@router.get("/listagens/{listagem_id}/rotas")
def rotas(listagem_id: int, con=Depends(get_con)):
    return {"rotas": s.listar_rotas(con, listagem_id), "por_atribuir": s.listar_por_atribuir(con, listagem_id)}


@router.get("/rotas/{rota_id}")
def rota(rota_id: int, con=Depends(get_con)):
    return _executar(s.detalhe_rota, con, rota_id)


@router.patch("/rotas/{rota_id}")
def alterar_rota(rota_id: int, corpo: AlteracaoRota, con=Depends(get_con)):
    resultado = None
    if corpo.paragens is not None:
        resultado = _executar(s.reordenar_rota, con, rota_id, corpo.paragens)
    if corpo.estado is not None:
        resultado = _executar(s.mudar_estado, con, rota_id, corpo.estado)
    return resultado or _executar(s.detalhe_rota, con, rota_id)


@router.patch("/pernas/{perna_id}")
def trocar(perna_id: int, corpo: TrocaPerna, con=Depends(get_con)):
    return _executar(s.trocar_perna, con, perna_id, corpo.turno_id)


# ---- motorista (US08, US09, US11)
@router.post("/rotas/{rota_id}/ligacao")
def ligacao(rota_id: int, con=Depends(get_con)):
    return _executar(s.gerar_ligacao, con, rota_id)


@router.get("/motoristas")
def motoristas(con=Depends(get_con)):
    return s.listar_motoristas(con)


@router.get("/motoristas/{motorista_id}/rota")
def rota_motorista(motorista_id: int, data: str, turno_id: Optional[int] = None, con=Depends(get_con)):
    return _executar(s.rota_do_motorista, con, motorista_id, data, turno_id)


@router.patch("/motoristas/{motorista_id}")
def modo(motorista_id: int, corpo: ModoMotorista, con=Depends(get_con)):
    return _executar(s.definir_modo, con, motorista_id, corpo.modo_preferido)


# ---- direção (US13)
@router.get("/relatorios/diario")
def relatorio(data: str, con=Depends(get_con)):
    return _executar(s.relatorio_diario, con, data)

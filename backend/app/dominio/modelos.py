"""Estruturas de dados da camada de lógica (independentes da base de dados e da API)."""
from dataclasses import dataclass, field
from typing import Optional

from .morada import Morada


@dataclass
class ServicoImportado:
    """Um serviço no formato RotaCerta: o que todos os conversores produzem, venha de onde vier (US21)."""
    linha: int
    utente_ref: str            # pseudónimo (US12): o que fica nos registos e nas cópias de segurança
    origem: str
    destino: str
    morada_embarque: str
    hora_ida: int              # minutos desde as 00:00
    hora_retorno: Optional[int]
    tem_retorno: bool
    mobilidade: str = "sentado"  # sentado | cadeira | maca
    acompanhante: bool = False   # o acompanhante ocupa um lugar na viatura
    processo: Optional[str] = None       # n.º do processo na listagem (Proc.), para a central reconhecer o serviço
    hora_recolha: Optional[int] = None   # hora marcada para ir buscar o utente a casa (D.H. Ida), se a listagem a tiver
    # Na listagem em PDF a origem/destino é a freguesia (casa) ou a instituição.
    # None = decidir pelo texto (CSV); True/False = já decidido pelo leitor.
    origem_e_casa: Optional[bool] = None
    destino_e_casa: Optional[bool] = None
    morada: Optional[Morada] = None        # morada da casa já separada em campos (US20)
    utente_chave: Optional[str] = None     # código do nome, para lembrar a casa do utente (nunca mostrado)
    utente_nome: Optional[str] = None      # nome para o motorista reconhecer o utente; apagado depois do serviço


@dataclass
class ErroLinha:
    linha: int
    campo: str
    mensagem: str

    def texto(self) -> str:
        return f"Linha {self.linha}, campo '{self.campo}': {self.mensagem}"


@dataclass
class PernaPlaneada:
    """Uma viagem de um utente: recolher num ponto e entregar noutro."""
    tipo: str                  # ida | retorno
    recolha: str               # texto do local de recolha (morada ou ponto fixo)
    entrega: str
    recolha_e_casa: bool
    entrega_e_casa: bool
    # janelas temporais em minutos desde as 00:00 (None = sem restrição)
    recolha_min: Optional[int] = None
    recolha_max: Optional[int] = None
    entrega_min: Optional[int] = None
    entrega_max: Optional[int] = None


@dataclass
class Local:
    lat: float
    lon: float


@dataclass
class PernaParaOtimizar:
    id: int
    recolha: Local
    entrega: Local
    carga: int = 1
    recolha_min: Optional[int] = None
    recolha_max: Optional[int] = None
    entrega_min: Optional[int] = None
    entrega_max: Optional[int] = None


@dataclass
class TurnoParaOtimizar:
    id: int
    inicio: int
    fim: int
    capacidade: int


@dataclass
class ParagemResultado:
    perna_id: int
    acao: str          # recolha | entrega
    minuto: int        # hora prevista (minutos desde as 00:00)


@dataclass
class RotaResultado:
    turno_id: int
    paragens: list = field(default_factory=list)
    km: float = 0.0
    minutos_trabalho: int = 0


@dataclass
class ResultadoDistribuicao:
    rotas: list
    por_atribuir: list           # [(perna_id, motivo)]
    desequilibrio_min: int
    dentro_do_limite: bool

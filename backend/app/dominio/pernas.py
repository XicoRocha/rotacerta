"""US03 — gerar as pernas de ida e de retorno de cada serviço.

Regras (levantamento junto da central da AHBVV):
* origem = casa (freguesia) e destino = ponto fixo -> perna de IDA, a entregar até à hora indicada;
  se Retorno = Sim, junta-se a perna de RETORNO invertida, a recolher a partir da hora de retorno;
* origem = ponto fixo e destino = casa -> é o próprio retorno (uma só perna), a recolher a partir da hora;
* um D.H. Retorno igual à hora de ida é ruído da exportação e é ignorado.
"""
from .geocodificacao import e_ponto_fixo
from .modelos import PernaPlaneada, ServicoImportado

ANTECEDENCIA_MAX = 60   # chegar no máximo 60 min antes da consulta
ESPERA_MAX_RETORNO = 60  # recolher no máximo 60 min depois da hora de retorno
TOLERANCIA_RECOLHA = 15  # na ida, chegar a casa do utente no máximo 15 min antes da hora marcada (D.H. Ida)


def gerar_pernas(s: ServicoImportado) -> list:
    origem_fixa = (not s.origem_e_casa) if s.origem_e_casa is not None else e_ponto_fixo(s.origem)
    destino_fixo = (not s.destino_e_casa) if s.destino_e_casa is not None else e_ponto_fixo(s.destino)
    # a casa do utente é sempre a morada de embarque
    local_origem = s.origem if origem_fixa else s.morada_embarque
    local_destino = s.destino if destino_fixo else s.morada_embarque

    if origem_fixa and not destino_fixo:
        # já é o regresso a casa: recolher no hospital a partir da hora indicada
        return [PernaPlaneada("retorno", local_origem, local_destino, False, True,
                              recolha_min=s.hora_ida, recolha_max=s.hora_ida + ESPERA_MAX_RETORNO)]

    recolha_min = None
    if s.hora_recolha is not None and s.hora_recolha < s.hora_ida:
        # o utente está pronto à hora marcada na listagem: não o ir buscar muito antes
        recolha_min = s.hora_recolha - TOLERANCIA_RECOLHA
    pernas = [PernaPlaneada("ida", local_origem, local_destino, not origem_fixa, not destino_fixo,
                            recolha_min=recolha_min,
                            entrega_min=s.hora_ida - ANTECEDENCIA_MAX, entrega_max=s.hora_ida)]
    retorno_valido = s.tem_retorno and s.hora_retorno is not None and s.hora_retorno != s.hora_ida
    if retorno_valido:
        pernas.append(PernaPlaneada("retorno", local_destino, local_origem, not destino_fixo, not origem_fixa,
                                    recolha_min=s.hora_retorno, recolha_max=s.hora_retorno + ESPERA_MAX_RETORNO))
    return pernas

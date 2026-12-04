"""US05 e US07 — distribuir os serviços pelos motoristas e ordenar cada rota.

Modelo de recolha-entrega com várias viaturas (Google OR-Tools):
* cada viatura corresponde ao turno de um motorista (sai e volta ao quartel dentro do horário);
* cada perna é um par recolha -> entrega na mesma viatura, com a recolha antes da entrega;
* janelas temporais: chegar ao hospital até à hora da consulta; recolher depois da hora de retorno;
* capacidade: utentes a bordo (maca conta 2) nunca acima da capacidade da viatura;
* equilíbrio: penaliza-se o trabalho acima da média + metade do limite de desequilíbrio, para que
  a diferença entre motoristas do mesmo turno fique abaixo do limite (por omissão 45 min);
* uma perna que não cabe em nenhuma rota fica "por atribuir", com o motivo.
"""
import math
import time

from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from .. import config
from .distancias import matriz
from .modelos import ParagemResultado, PernaParaOtimizar, ResultadoDistribuicao, RotaResultado, TurnoParaOtimizar

DIA = 24 * 60
PENALIZACAO_NAO_ATRIBUIDA = 10_000_000   # muito maior do que qualquer custo de distância
# LOCAL_CHEAPEST_INSERTION distribui melhor pelos motoristas do que PARALLEL (que deixava viaturas paradas)
ESTRATEGIA = routing_enums_pb2.FirstSolutionStrategy.LOCAL_CHEAPEST_INSERTION
CUSTO_SPAN = 300                         # por minuto do motorista com mais trabalho (passagens de equilíbrio)
CUSTO_MINUTO_DESEQUILIBRIO = 1500        # 1 min de trabalho acima do alvo ≈ 1,5 km de distância extra


def _resolver(pernas, turnos, deposito, alvos, tempo_s, minimos=None, parar=None):
    """parar = (limite_min, n_minimo_de_pernas): termina a procura logo que o desequilíbrio
    fique dentro do limite sem deixar pernas por atribuir (não depende da velocidade do PC)."""
    pontos = [deposito]
    for p in pernas:
        pontos += [(p.recolha.lat, p.recolha.lon), (p.entrega.lat, p.entrega.lon)]
    km, mins = matriz(pontos)
    n, V = len(pontos), len(turnos)
    servico = [0] + [config.MINUTOS_POR_PARAGEM] * (n - 1)

    gestor = pywrapcp.RoutingIndexManager(n, V, 0)
    modelo = pywrapcp.RoutingModel(gestor)

    def custo_distancia(i, j):
        return int(km[gestor.IndexToNode(i)][gestor.IndexToNode(j)] * 1000)

    def custo_tempo(i, j):
        a, b = gestor.IndexToNode(i), gestor.IndexToNode(j)
        return mins[a][b] + servico[a]

    cb_dist = modelo.RegisterTransitCallback(custo_distancia)
    cb_tempo = modelo.RegisterTransitCallback(custo_tempo)
    modelo.SetArcCostEvaluatorOfAllVehicles(cb_dist)

    # Tempo de relógio (com esperas) e trabalho efetivo (condução + paragens, sem esperas)
    modelo.AddDimension(cb_tempo, 240, DIA, False, "Tempo")
    modelo.AddDimension(cb_tempo, 0, DIA, True, "Trabalho")
    tempo = modelo.GetDimensionOrDie("Tempo")
    trabalho = modelo.GetDimensionOrDie("Trabalho")
    if alvos is not None:
        # nas passagens de equilíbrio, penalizar também quem tem mais trabalho de todos (empurra
        # serviços para os motoristas com menos, incluindo os que ficaram parados)
        trabalho.SetGlobalSpanCostCoefficient(CUSTO_SPAN)

    for v, t in enumerate(turnos):
        tempo.CumulVar(modelo.Start(v)).SetRange(t.inicio, t.fim)
        tempo.CumulVar(modelo.End(v)).SetRange(t.inicio, t.fim)
        if alvos is not None:
            trabalho.SetCumulVarSoftUpperBound(modelo.End(v), alvos[t.id], CUSTO_MINUTO_DESEQUILIBRIO)
        if minimos is not None and minimos.get(t.id, 0) > 0:
            # quem está abaixo da sua parte justa "pede" trabalho (evita motoristas quase parados)
            trabalho.SetCumulVarSoftLowerBound(modelo.End(v), minimos[t.id], CUSTO_MINUTO_DESEQUILIBRIO)
        modelo.AddVariableMinimizedByFinalizer(tempo.CumulVar(modelo.Start(v)))
        modelo.AddVariableMinimizedByFinalizer(tempo.CumulVar(modelo.End(v)))

    def carga(i):
        no = gestor.IndexToNode(i)
        if no == 0:
            return 0
        p = pernas[(no - 1) // 2]
        return p.carga if no % 2 == 1 else -p.carga

    cb_carga = modelo.RegisterUnaryTransitCallback(carga)
    modelo.AddDimensionWithVehicleCapacity(cb_carga, 0, [t.capacidade for t in turnos], True, "Carga")

    for k, p in enumerate(pernas):
        ir, ie = gestor.NodeToIndex(1 + 2 * k), gestor.NodeToIndex(2 + 2 * k)
        modelo.AddPickupAndDelivery(ir, ie)
        modelo.solver().Add(modelo.VehicleVar(ir) == modelo.VehicleVar(ie))
        modelo.solver().Add(tempo.CumulVar(ir) <= tempo.CumulVar(ie))
        tempo.CumulVar(ir).SetRange(p.recolha_min if p.recolha_min is not None else 0,
                                    p.recolha_max if p.recolha_max is not None else DIA)
        tempo.CumulVar(ie).SetRange(p.entrega_min if p.entrega_min is not None else 0,
                                    p.entrega_max if p.entrega_max is not None else DIA)
        modelo.AddDisjunction([ir], PENALIZACAO_NAO_ATRIBUIDA)
        modelo.AddDisjunction([ie], PENALIZACAO_NAO_ATRIBUIDA)

    parametros = pywrapcp.DefaultRoutingSearchParameters()
    parametros.first_solution_strategy = ESTRATEGIA
    parametros.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    parametros.time_limit.FromMilliseconds(int(tempo_s * 1000))
    if parar is not None:
        limite, minimo_pernas = parar
        recolhas = [gestor.NodeToIndex(1 + 2 * k) for k in range(len(pernas))]

        def ao_encontrar_solucao():
            feitas = sum(1 for i in recolhas if modelo.NextVar(i).Value() != i)
            if feitas < minimo_pernas:
                return
            rotas_parciais = [RotaResultado(turno_id=t.id, minutos_trabalho=trabalho.CumulVar(modelo.End(v)).Value())
                              for v, t in enumerate(turnos)]
            if desequilibrio(rotas_parciais, turnos) <= limite:
                modelo.solver().FinishCurrentSearch()

        modelo.AddAtSolutionCallback(ao_encontrar_solucao)
    solucao = modelo.SolveWithParameters(parametros)
    if solucao is None:
        return None

    rotas, visitadas = [], set()
    for v, t in enumerate(turnos):
        rota = RotaResultado(turno_id=t.id)
        i = modelo.Start(v)
        anterior = 0
        while not modelo.IsEnd(i):
            no = gestor.IndexToNode(i)
            if no != 0:
                k = (no - 1) // 2
                visitadas.add(k)
                rota.paragens.append(ParagemResultado(pernas[k].id, "recolha" if no % 2 == 1 else "entrega",
                                                      solucao.Min(tempo.CumulVar(i))))
            rota.km += km[anterior][no]
            anterior = no
            i = solucao.Value(modelo.NextVar(i))
        rota.km = round(rota.km + km[anterior][0], 1) if rota.paragens else 0.0
        rota.minutos_trabalho = solucao.Value(trabalho.CumulVar(modelo.End(v))) if rota.paragens else 0
        rotas.append(rota)
    return rotas, visitadas


def _motivo(p, turnos):
    if p.carga > max(t.capacidade for t in turnos):
        return "excede a capacidade de todas as viaturas"
    limites = [x for x in (p.recolha_min, p.entrega_max, p.recolha_max) if x is not None]
    if limites and all(not (t.inicio <= min(limites) and max(limites) <= t.fim) for t in turnos):
        return "fora do horário de todos os motoristas"
    return "não cabe em nenhuma rota sem atrasar outros serviços"


def partes_justas(rotas, turnos) -> dict:
    """Parte justa de cada motorista: o trabalho total dividido na proporção das horas de turno.
    Um motorista de 8 h deve ter o dobro do trabalho de um de 4 h; dois do mesmo turno, o mesmo."""
    total = sum(r.minutos_trabalho for r in rotas)
    horas = {t.id: max(1, t.fim - t.inicio) for t in turnos}
    soma = sum(horas.values())
    return {t.id: total * horas[t.id] / soma for t in turnos}


def desequilibrio(rotas, turnos) -> int:
    """Maior diferença (min) entre o trabalho de um motorista e a sua parte justa."""
    partes = partes_justas(rotas, turnos)
    trabalho = {r.turno_id: r.minutos_trabalho for r in rotas}
    return round(max((abs(trabalho.get(t.id, 0) - partes[t.id]) for t in turnos), default=0))


def distribuir(pernas, turnos, deposito=None, limite=None, tempo_s=None) -> ResultadoDistribuicao:
    deposito = deposito or (config.QUARTEL["lat"], config.QUARTEL["lon"])
    limite = config.LIMITE_DESEQUILIBRIO_MIN if limite is None else limite
    if tempo_s is None:
        # Tempo MÁXIMO (NF01 < 60 s). As passagens de equilíbrio terminam assim que o desequilíbrio
        # fica dentro do limite, por isso num PC rápido acaba muito antes; num PC lento tem margem.
        tempo_s = max(config.TEMPO_MAX_OTIMIZACAO_S, min(45, 0.25 * len(pernas)))
    if not turnos:
        return ResultadoDistribuicao([], [(p.id, "não há motoristas de serviço") for p in pernas], 0, True)
    if not pernas:
        return ResultadoDistribuicao([RotaResultado(t.id) for t in turnos], [], 0, True)
    fim = time.monotonic() + tempo_s

    # 1.ª passagem: melhor solução em distância (tempo curto).
    primeira = _resolver(pernas, turnos, deposito, None, min(tempo_s / 4, 3 + 0.02 * len(pernas)))
    if primeira is None:
        return ResultadoDistribuicao([RotaResultado(t.id) for t in turnos],
                                     [(p.id, _motivo(p, turnos)) for p in pernas], 0, True)
    rotas, visitadas = primeira
    # Passagens seguintes: limites mínimo e máximo por motorista à volta da sua parte justa,
    # apertando enquanto o desequilíbrio estiver acima do limite (no máximo 3 tentativas).
    melhor = (desequilibrio(rotas, turnos), rotas, visitadas)
    folga = limite // 2
    for tentativa in range(3):
        restante = fim - time.monotonic()
        if melhor[0] <= limite or len(turnos) < 2 or restante < 0.5:
            break
        partes = partes_justas(melhor[1], turnos)
        alvos = {t.id: max(0, math.ceil(partes[t.id]) + folga) for t in turnos}
        minimos = {t.id: max(0, math.floor(partes[t.id]) - folga) for t in turnos}
        nova = _resolver(pernas, turnos, deposito, alvos, restante / (3 - tentativa), minimos,
                         parar=(limite, len(melhor[2])))
        if nova is not None and len(nova[1]) >= len(melhor[2]):
            d = desequilibrio(nova[0], turnos)
            if d < melhor[0]:
                melhor = (d, nova[0], nova[1])
        folga = max(5, folga - 10)
    _, rotas, visitadas = melhor

    por_atribuir = [(p.id, _motivo(p, turnos)) for k, p in enumerate(pernas) if k not in visitadas]
    d = desequilibrio(rotas, turnos)
    return ResultadoDistribuicao(rotas, por_atribuir, d, d <= limite)


def ordenar_rota(pernas, turno, deposito=None, tempo_s=2) -> ResultadoDistribuicao:
    """US07/US10 — reordena uma única rota (ex.: depois de a centralista trocar um serviço)."""
    return distribuir(pernas, [turno], deposito, limite=DIA, tempo_s=tempo_s)

# Análise de robustez da distribuição (dados fictícios)

Gerado por `ferramentas/analise_robustez.py`: dias fictícios com consultas entre as 08:00 e as 16:00, 70% com regresso, 8% em maca (2 lugares), viaturas de 4 lugares, motoristas em turnos de 8 h (07–15, 08–16, 09–17, 12–20). Tempo máximo por distribuição: 20 s (pára antes se já estiver equilibrado).

| Serviços | Viagens | Motoristas | Tempo de distribuição | Viagens atribuídas | Desequilíbrio | Dentro do limite (45 min) | km (estimados) |
|---:|---:|---:|---:|---:|---:|:---:|---:|
| 25 | 42 | 4 | 9.5 s | 41 (98%) | 43 min | Sim | 457 |
| 50 | 83 | 6 | 9.9 s | 76 (92%) | 40 min | Sim | 701 |
| 100 | 171 | 8 | 6.5 s | 118 (69%) | 25 min | Sim | 1247 |
| 100 | 171 | 10 | 13.9 s | 132 (77%) | 45 min | Sim | 1366 |
| 100 | 171 | 12 | 13.6 s | 155 (91%) | 29 min | Sim | 1436 |
| 150 | 257 | 14 | 10.4 s | 178 (69%) | 45 min | Sim | 2366 |

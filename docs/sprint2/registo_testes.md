# Registo de testes — RotaCerta (Sprint 2)

Executado em 23/11/2026 14:34 · 59 passaram · 0 falharam

| ID | US | Teste | Tempo | Resultado |
|---|---|---|---|---|
| T01 | INT01 | `test_INT01_dia_completo_da_importacao_ao_motorista` | 4.09 s | Passou |
| T02 | INT02 | `test_INT02_interface_web_e_documentacao_disponiveis` | 0.03 s | Passou |
| T03 | US01 | `test_US01_importa_ficheiro_sgtd_valido` | 0.00 s | Passou |
| T04 | US02 | `test_US02_importa_ficheiro_decimal_no_mesmo_formato_interno` | 0.00 s | Passou |
| T05 | US01 | `test_US01_ficheiro_invalido_indica_linha_e_campo` | 0.00 s | Passou |
| T06 | US01 | `test_US01_coluna_em_falta_e_rejeitada` | 0.00 s | Passou |
| T07 | US01 | `test_US01_ficheiro_invalido_nao_importa_nada` | 0.02 s | Passou |
| T08 | US01 | `test_US01_importar_duas_vezes_nao_duplica` | 0.03 s | Passou |
| T09 | US02 | `test_US02_pdf_le_a_listagem_de_transportados` | 0.15 s | Passou |
| T10 | US02 | `test_US02_pdf_regresso_em_linha_propria_e_uma_so_perna` | 0.00 s | Passou |
| T11 | US02 | `test_US02_pdf_regresso_sem_hora_marcada_gera_aviso` | 0.00 s | Passou |
| T12 | US02 | `test_US02_pdf_importado_pela_api_fica_pronto_a_distribuir` | 2.11 s | Passou |
| T13 | US02 | `test_US02_pdf_acompanhante_ocupa_um_lugar` | 0.16 s | Passou |
| T14 | US02 | `test_US02_ficheiro_que_nao_e_pdf_e_recusado` | 0.02 s | Passou |
| T15 | US02 | `test_US02_pdf_danificado_e_recusado` | 0.00 s | Passou |
| T16 | US12 | `test_US12_pdf_nomes_e_telefones_nunca_sao_guardados` | 0.13 s | Passou |
| T17 | US03 | `test_US03_ida_com_retorno_gera_duas_pernas` | 0.00 s | Passou |
| T18 | US03 | `test_US03_ida_sem_retorno_gera_uma_perna` | 0.00 s | Passou |
| T19 | US03 | `test_US03_origem_hospital_e_o_proprio_retorno` | 0.00 s | Passou |
| T20 | US03 | `test_US03_retorno_igual_a_ida_e_ruido_ignorado` | 0.00 s | Passou |
| T21 | US03 | `test_US03_exemplo_gera_pernas_esperadas` | 0.02 s | Passou |
| T22 | US04 | `test_US04_registar_turno` | 0.02 s | Passou |
| T23 | US04 | `test_US04_horario_invalido_e_recusado` | 0.01 s | Passou |
| T24 | US04 | `test_US04_importar_turnos_do_dia` | 0.02 s | Passou |
| T25 | US04 | `test_US04_sem_turnos_nao_distribui` | 0.02 s | Passou |
| T26 | US05 | `test_US05_todos_os_servicos_localizados_sao_atribuidos` | 6.05 s | Passou |
| T27 | US05 | `test_US05_nenhum_servico_fora_do_horario_do_motorista` | 0.01 s | Passou |
| T28 | US05 | `test_US05_capacidade_da_viatura_nunca_excedida` | 0.01 s | Passou |
| T29 | US05 | `test_US05_desequilibrio_dentro_do_limite` | 0.00 s | Passou |
| T30 | US05 | `test_US05_servico_impossivel_fica_por_atribuir_com_motivo` | 0.34 s | Passou |
| T31 | US06 | `test_US06_ponto_fixo_tem_confianca_alta` | 0.00 s | Passou |
| T32 | US06 | `test_US06_morada_ja_confirmada_tem_confianca_alta` | 0.00 s | Passou |
| T33 | US06 | `test_US06_morada_so_com_freguesia_tem_confianca_baixa` | 0.00 s | Passou |
| T34 | US06 | `test_US06_morada_sem_freguesia_fica_sem_localizacao` | 0.00 s | Passou |
| T35 | US06 | `test_US06_confirmar_morada_no_mapa` | 0.03 s | Passou |
| T36 | US06 | `test_US06_morada_confirmada_nao_volta_a_ser_pedida` | 0.02 s | Passou |
| T37 | US06 | `test_US06_coordenadas_fora_de_portugal_sao_recusadas` | 0.02 s | Passou |
| T38 | US07 | `test_US07_recolha_sempre_antes_da_entrega` | 0.34 s | Passou |
| T39 | US07 | `test_US07_chega_ao_hospital_ate_a_hora_da_consulta` | 0.34 s | Passou |
| T40 | US07 | `test_US07_nao_e_pior_do_que_forca_bruta_em_casos_pequenos` | 0.67 s | Passou |
| T41 | US08 | `test_US08_ligacao_leva_so_coordenadas` | 0.00 s | Passou |
| T42 | US08 | `test_US08_rota_longa_e_partida_em_trocos` | 0.00 s | Passou |
| T43 | US11 | `test_US11_rota_por_aprovar_nao_pode_ser_enviada` | 6.05 s | Passou |
| T44 | US11 | `test_US11_enviar_ligacao_apos_aprovacao` | 0.01 s | Passou |
| T45 | US08 | `test_US08_motorista_ve_apenas_a_sua_rota` | 0.01 s | Passou |
| T46 | US08 | `test_US08_sem_rota_aprovada_devolve_404` | 0.00 s | Passou |
| T47 | US09 | `test_US09_modo_so_lista_fica_memorizado` | 0.01 s | Passou |
| T48 | US10 | `test_US10_entrega_antes_da_recolha_e_recusada` | 6.05 s | Passou |
| T49 | US10 | `test_US10_mudar_ordem_valida_recalcula_km_e_horas` | 6.05 s | Passou |
| T50 | US10 | `test_US10_trocar_servico_para_outro_motorista` | 7.40 s | Passou |
| T51 | US10 | `test_US10_troca_que_nao_cabe_no_horario_e_recusada` | 4.73 s | Passou |
| T52 | US12 | `test_US12_nomes_dos_utentes_nunca_sao_guardados` | 0.02 s | Passou |
| T53 | US12 | `test_US12_pseudonimo_estavel_e_distinto` | 0.00 s | Passou |
| T54 | US13 | `test_US13_resumo_diario_por_motorista` | 6.05 s | Passou |
| T55 | US13 | `test_US13_dia_sem_distribuicao_devolve_404` | 0.02 s | Passou |
| T56 | NF01 | `test_NF01_distribuicao_de_um_dia_em_menos_de_60_segundos` | 4.04 s | Passou |
| T57 | - | `test_OSRM_indisponivel_usa_calculo_local` | 0.01 s | Passou |
| T58 | NF10 | `test_NF10_matriz_de_distancias_fica_em_cache` | 0.00 s | Passou |
| T59 | - | `test_haversine_porto_lisboa` | 0.00 s | Passou |

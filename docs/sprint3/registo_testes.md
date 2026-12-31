# Registo de testes — RotaCerta (Sprint 3)

Executado em 31/12/2026 13:35 · 144 passaram · 0 falharam

| ID | US | Teste | Tempo | Resultado |
|---|---|---|---|---|
| T01 | Implantação | `test_sal_secreto_e_criado_ao_lado_da_base_de_dados_e_mantem_se` | 0.00 s | Passou |
| T02 | Implantação | `test_pseudonimos_dependem_do_sal` | 0.00 s | Passou |
| T03 | Implantação | `test_arranque_com_ficheiro_usa_o_sal_do_servidor` | 0.02 s | Passou |
| T04 | Implantação | `test_copia_de_seguranca_leva_tambem_o_sal` | 0.02 s | Passou |
| T05 | Implantação | `test_endereco_do_servidor_para_as_ligacoes_dos_motoristas` | 0.02 s | Passou |
| T06 | INT01 | `test_INT01_dia_completo_da_importacao_ao_motorista` | 4.44 s | Passou |
| T07 | INT02 | `test_INT02_interface_web_e_documentacao_disponiveis` | 0.09 s | Passou |
| T08 | US12 | `test_US12_motorista_ve_o_nome_do_utente_na_rota` | 15.53 s | Passou |
| T09 | US12 | `test_US12_resumo_da_direcao_nao_tem_nomes` | 0.01 s | Passou |
| T10 | US12 | `test_US12_nome_fica_no_dia_seguinte_e_e_apagado_depois` | 0.09 s | Passou |
| T11 | US12 | `test_US12_copia_de_seguranca_nao_leva_os_nomes` | 0.10 s | Passou |
| T12 | US02 | `test_US02_pdf_le_a_listagem_de_transportados` | 0.18 s | Passou |
| T13 | US02 | `test_US02_pdf_regresso_em_linha_propria_e_uma_so_perna` | 0.00 s | Passou |
| T14 | US02 | `test_US02_pdf_regresso_sem_hora_marcada_gera_aviso` | 0.00 s | Passou |
| T15 | US02 | `test_US02_pdf_importado_pela_api_fica_pronto_a_distribuir` | 3.63 s | Passou |
| T16 | US02 | `test_US02_pdf_acompanhante_ocupa_um_lugar` | 0.19 s | Passou |
| T17 | US02 | `test_US02_ficheiro_de_formato_desconhecido_e_recusado` | 0.07 s | Passou |
| T18 | US02 | `test_US02_pdf_danificado_e_recusado` | 0.00 s | Passou |
| T19 | US12 | `test_US12_pdf_telefones_nunca_sao_guardados_e_o_nome_so_no_servico_do_dia` | 0.24 s | Passou |
| T20 | US02 | `test_US02_pdf_guarda_o_processo_e_a_hora_marcada_de_recolha` | 0.00 s | Passou |
| T21 | US02 | `test_US02_rota_mostra_o_processo_e_a_hora_marcada` | 3.65 s | Passou |
| T22 | US02 | `test_US02_importar_de_novo_mantem_as_moradas_confirmadas` | 0.28 s | Passou |
| T23 | US03 | `test_US03_ida_com_retorno_gera_duas_pernas` | 0.00 s | Passou |
| T24 | US03 | `test_US03_ida_sem_retorno_gera_uma_perna` | 0.00 s | Passou |
| T25 | US03 | `test_US03_origem_hospital_e_o_proprio_retorno` | 0.00 s | Passou |
| T26 | US03 | `test_US03_retorno_igual_a_ida_e_ruido_ignorado` | 0.00 s | Passou |
| T27 | US03 | `test_US03_exemplo_gera_pernas_esperadas` | 0.09 s | Passou |
| T28 | US04 | `test_US04_registar_turno` | 0.09 s | Passou |
| T29 | US04 | `test_US04_horario_invalido_e_recusado` | 0.09 s | Passou |
| T30 | US04 | `test_US04_importar_turnos_do_dia` | 0.10 s | Passou |
| T31 | US04 | `test_US04_sem_turnos_nao_distribui` | 0.09 s | Passou |
| T32 | US05 | `test_US05_todos_os_servicos_localizados_sao_atribuidos` | 15.56 s | Passou |
| T33 | US05 | `test_US05_nenhum_servico_fora_do_horario_do_motorista` | 0.03 s | Passou |
| T34 | US05 | `test_US05_capacidade_da_viatura_nunca_excedida` | 0.03 s | Passou |
| T35 | US05 | `test_US05_desequilibrio_dentro_do_limite` | 0.00 s | Passou |
| T36 | US05 | `test_US05_servico_impossivel_fica_por_atribuir_com_motivo` | 0.25 s | Passou |
| T37 | US05 | `test_US05_turnos_diferentes_todos_recebem_trabalho` | 0.00 s | Passou |
| T38 | US05 | `test_US05_parte_justa_proporcional_as_horas_de_turno` | 0.00 s | Passou |
| T39 | US06 | `test_US06_ponto_fixo_tem_confianca_alta` | 0.00 s | Passou |
| T40 | US06 | `test_US06_morada_ja_confirmada_tem_confianca_alta` | 0.00 s | Passou |
| T41 | US06 | `test_US06_morada_so_com_freguesia_tem_confianca_baixa` | 0.00 s | Passou |
| T42 | US06 | `test_US06_morada_sem_freguesia_fica_sem_localizacao` | 0.00 s | Passou |
| T43 | US06 | `test_US06_confirmar_morada_no_mapa` | 0.11 s | Passou |
| T44 | US06 | `test_US06_morada_confirmada_nao_volta_a_ser_pedida` | 0.11 s | Passou |
| T45 | US06 | `test_US06_coordenadas_fora_de_portugal_sao_recusadas` | 0.10 s | Passou |
| T46 | US06 | `test_US06_instituicoes_da_listagem_real_sao_pontos_fixos` | 0.00 s | Passou |
| T47 | US06 | `test_US06_clinica_acrescentada_a_tabela_deixa_de_estar_por_confirmar` | 0.00 s | Passou |
| T48 | US06 | `test_US06_confirmar_sem_mover_o_pino_e_recusado` | 0.10 s | Passou |
| T49 | US06 | `test_US06_confirmacoes_na_posicao_aproximada_sao_desfeitas` | 0.00 s | Passou |
| T50 | US07 | `test_US07_recolha_sempre_antes_da_entrega` | 0.25 s | Passou |
| T51 | US07 | `test_US07_chega_ao_hospital_ate_a_hora_da_consulta` | 0.25 s | Passou |
| T52 | US07 | `test_US07_nao_e_pior_do_que_forca_bruta_em_casos_pequenos` | 0.50 s | Passou |
| T53 | US08 | `test_US08_ligacao_leva_so_coordenadas` | 0.00 s | Passou |
| T54 | US08 | `test_US08_rota_longa_e_partida_em_trocos` | 0.00 s | Passou |
| T55 | US11 | `test_US11_rota_por_aprovar_nao_pode_ser_enviada` | 15.95 s | Passou |
| T56 | US11 | `test_US11_enviar_ligacao_apos_aprovacao` | 0.02 s | Passou |
| T57 | US08 | `test_US08_motorista_ve_apenas_a_sua_rota` | 0.01 s | Passou |
| T58 | US08 | `test_US08_sem_rota_aprovada_devolve_404` | 0.01 s | Passou |
| T59 | US09 | `test_US09_modo_so_lista_fica_memorizado` | 0.01 s | Passou |
| T60 | US10 | `test_US10_entrega_antes_da_recolha_e_recusada` | 15.70 s | Passou |
| T61 | US10 | `test_US10_mudar_ordem_valida_recalcula_km_e_horas` | 15.54 s | Passou |
| T62 | US10 | `test_US10_trocar_servico_para_outro_motorista` | 17.45 s | Passou |
| T63 | US10 | `test_US10_troca_que_nao_cabe_no_horario_e_recusada` | 16.91 s | Passou |
| T64 | US04 | `test_US04_apagar_turno_registado_por_engano` | 0.10 s | Passou |
| T65 | US04 | `test_US04_turno_com_rota_aprovada_nao_pode_ser_apagado` | 3.63 s | Passou |
| T66 | US12 | `test_US12_sem_sessao_a_api_esta_fechada` | 0.04 s | Passou |
| T67 | US12 | `test_US12_primeira_vez_cria_o_administrador_e_so_uma_vez` | 0.10 s | Passou |
| T68 | NF03 | `test_NF03_palavra_passe_nunca_e_guardada` | 0.07 s | Passou |
| T69 | US12 | `test_US12_cada_perfil_so_ve_a_sua_parte[central-/api/listagens-200]` | 0.25 s | Passou |
| T70 | US12 | `test_US12_cada_perfil_so_ve_a_sua_parte[central-/api/relatorios/diario?data=2026-01-01-404]` | 0.25 s | Passou |
| T71 | US12 | `test_US12_cada_perfil_so_ve_a_sua_parte[central-/api/contas-403]` | 0.24 s | Passou |
| T72 | US12 | `test_US12_cada_perfil_so_ve_a_sua_parte[direcao-/api/relatorios/diario?data=2026-01-01-404]` | 0.22 s | Passou |
| T73 | US12 | `test_US12_cada_perfil_so_ve_a_sua_parte[direcao-/api/listagens-403]` | 0.24 s | Passou |
| T74 | US12 | `test_US12_cada_perfil_so_ve_a_sua_parte[direcao-/api/viaturas-403]` | 0.23 s | Passou |
| T75 | US12 | `test_US12_motorista_entra_com_nome_e_pin_e_so_ve_a_sua_rota` | 0.30 s | Passou |
| T76 | NF03 | `test_NF03_bloqueia_depois_de_varias_tentativas_erradas` | 0.42 s | Passou |
| T77 | NF03 | `test_NF03_conta_inexistente_da_a_mesma_mensagem` | 0.27 s | Passou |
| T78 | NF03 | `test_NF03_segredos_fracos_sao_recusados[motorista-12a4-4 a 6 algarismos]` | 0.09 s | Passou |
| T79 | NF03 | `test_NF03_segredos_fracos_sao_recusados[motorista-1111-f\xe1cil]` | 0.09 s | Passou |
| T80 | NF03 | `test_NF03_segredos_fracos_sao_recusados[motorista-1234-f\xe1cil]` | 0.09 s | Passou |
| T81 | NF03 | `test_NF03_segredos_fracos_sao_recusados[central-curta-8 caracteres]` | 0.08 s | Passou |
| T82 | US12 | `test_US12_desativar_conta_fecha_a_sessao_e_nao_deixa_ficar_sem_administrador` | 0.33 s | Passou |
| T83 | US12 | `test_US12_administrador_repoe_o_pin_e_o_utilizador_muda_a_sua_palavra_passe` | 0.51 s | Passou |
| T84 | US12 | `test_US12_conta_de_motorista_liga_ao_motorista_do_horario` | 0.13 s | Passou |
| T85 | NF03 | `test_NF03_sessao_expirada_deixa_de_valer` | 0.09 s | Passou |
| T86 | NF03 | `test_NF03_hash_verifica_e_recusa` | 0.13 s | Passou |
| T87 | US12 | `test_US12_o_nome_do_utente_so_fica_no_servico_do_dia` | 0.09 s | Passou |
| T88 | US12 | `test_US12_pseudonimo_estavel_e_distinto` | 0.00 s | Passou |
| T89 | US13 | `test_US13_resumo_diario_por_motorista` | 15.56 s | Passou |
| T90 | US13 | `test_US13_dia_sem_distribuicao_devolve_404` | 0.07 s | Passou |
| T91 | NF01 | `test_NF01_distribuicao_de_um_dia_em_menos_de_60_segundos` | 20.10 s | Passou |
| T92 | - | `test_OSRM_indisponivel_usa_calculo_local` | 0.02 s | Passou |
| T93 | NF10 | `test_NF10_matriz_de_distancias_fica_em_cache` | 0.00 s | Passou |
| T94 | - | `test_haversine_porto_lisboa` | 0.00 s | Passou |
| T95 | NF01 | `test_NF01_equilibrio_nao_depende_da_velocidade_do_pc` | 5.76 s | Passou |
| T96 | US19 | `test_US19_guardar_e_ler_aceita_varias_formas_de_escrever_as_horas` | 0.10 s | Passou |
| T97 | US19 | `test_US19_horario_invalido_nao_grava_nada[bla]` | 0.10 s | Passou |
| T98 | US19 | `test_US19_horario_invalido_nao_grava_nada[15-07]` | 0.11 s | Passou |
| T99 | US19 | `test_US19_horario_invalido_nao_grava_nada[25-26]` | 0.10 s | Passou |
| T100 | US19 | `test_US19_horario_invalido_nao_grava_nada[08:00-]` | 0.10 s | Passou |
| T101 | US19 | `test_US19_motorista_repetido_e_recusado` | 0.10 s | Passou |
| T102 | US19 | `test_US19_viatura_habitual_e_opcional_e_o_dia_recebe_uma_viatura_livre` | 0.11 s | Passou |
| T103 | US19 | `test_US19_horario_partido` | 0.10 s | Passou |
| T104 | US19 | `test_US19_cada_dia_recebe_os_motoristas_desse_dia_da_semana` | 0.10 s | Passou |
| T105 | US19 | `test_US19_mudar_um_dia_nao_muda_o_horario_semanal` | 0.15 s | Passou |
| T106 | US19 | `test_US19_folga_num_dia_e_repor` | 0.13 s | Passou |
| T107 | US19 | `test_US19_repor_desfaz_a_alteracao_do_dia` | 0.10 s | Passou |
| T108 | US19 | `test_US19_mudanca_no_semanal_chega_aos_dias_futuros_mas_respeita_o_que_foi_mudado_so_num_dia` | 0.11 s | Passou |
| T109 | US19 | `test_US19_dias_passados_nao_mudam` | 0.11 s | Passou |
| T110 | US19 | `test_US19_sair_do_horario_semanal_tira_o_motorista_dos_dias_futuros` | 0.11 s | Passou |
| T111 | US19 | `test_US19_distribui_so_com_o_horario_semanal_e_protege_rotas_aprovadas` | 15.83 s | Passou |
| T112 | US19 | `test_US19_importar_e_exportar_csv` | 0.11 s | Passou |
| T113 | US19 | `test_US19_base_de_dados_antiga_recebe_as_colunas_novas` | 0.02 s | Passou |
| T114 | US19 | `test_US19_lista_de_viaturas_guarda_valida_e_guarda_historico` | 0.11 s | Passou |
| T115 | US19 | `test_US19_sem_viatura_livre_nao_distribui_e_diz_quem_falta` | 0.11 s | Passou |
| T116 | US19 | `test_US19_mudar_so_um_periodo_de_um_horario_partido` | 0.12 s | Passou |
| T117 | US19 | `test_US19_motorista_com_dois_periodos_abre_a_rota_de_cada_um` | 20.18 s | Passou |
| T118 | US19 | `test_US19_base_de_dados_da_primeira_versao_do_horario_semanal_e_migrada` | 0.03 s | Passou |
| T119 | US19 | `test_US19_copia_de_seguranca_diaria_da_base_de_dados` | 0.03 s | Passou |
| T120 | US20 | `test_US20_morada_separada_em_campos[Rua de Barroco N\xba59 1\xbaDRT, Vilar do Para\xedso-rua barroco-59-1\xbaDRT--Vilar do Para\xedso]` | 0.00 s | Passou |
| T121 | US20 | `test_US20_morada_separada_em_campos[R. Barroco, 59-rua barroco-59---]` | 0.00 s | Passou |
| T122 | US20 | `test_US20_morada_separada_em_campos[Rua do Exemplo 12, 4410-123 Canelas-rua exemplo-12--4410-123-Canelas]` | 0.00 s | Passou |
| T123 | US20 | `test_US20_morada_separada_em_campos[Tv. do Rio,34, Vilar do Para\xedso-travessa rio-34---Vilar do Para\xedso]` | 0.00 s | Passou |
| T124 | US20 | `test_US20_morada_separada_em_campos[Rua dos Republicanos, 71 1\xba Drt Frt, Canelas-rua republicanos-71-1\xba Drt Frt--Canelas]` | 0.00 s | Passou |
| T125 | US20 | `test_US20_morada_separada_em_campos[Travessa dos Loureiros, 11, Hab. 2.1, Gulpilhares-travessa loureiros-11-Hab. 2.1--Gulpilhares]` | 0.00 s | Passou |
| T126 | US20 | `test_US20_morada_separada_em_campos[Avenida da Rep\xfablica 819, R/C Esq, 4430-201 Vila Nova de Gaia-avenida republica-819-R/C Esq-4430-201-]` | 0.00 s | Passou |
| T127 | US20 | `test_US20_morada_separada_em_campos[Rua 5 de Outubro 120, Canelas-rua 5 outubro-120---Canelas]` | 0.00 s | Passou |
| T128 | US20 | `test_US20_mesma_casa_escrita_de_outra_forma_e_reconhecida` | 0.11 s | Passou |
| T129 | US20 | `test_US20_codigo_postal_e_porta_identificam_a_casa` | 0.12 s | Passou |
| T130 | US20 | `test_US20_memoria_do_utente_reconhece_a_casa` | 0.11 s | Passou |
| T131 | US20 | `test_US20_porta_diferente_e_outra_casa` | 0.10 s | Passou |
| T132 | US20 | `test_US20_parecida_pede_confirmacao_com_um_clique` | 0.13 s | Passou |
| T133 | US20 | `test_US20_casas_antigas_recebem_campos_estruturados` | 0.00 s | Passou |
| T134 | US20 | `test_US20_base_de_dados_antiga_e_migrada_sem_perder_dados` | 0.02 s | Passou |
| T135 | US21 | `test_US21_le_o_formato_rotacerta_csv` | 0.00 s | Passou |
| T136 | US21 | `test_US21_json_e_csv_dao_o_mesmo_resultado` | 0.00 s | Passou |
| T137 | US21 | `test_US21_formato_reconhecido_sozinho` | 0.11 s | Passou |
| T138 | US21 | `test_US21_linha_invalida_indica_linha_e_campo` | 0.00 s | Passou |
| T139 | US21 | `test_US21_casa_sem_rua_ou_sem_freguesia_e_rejeitada` | 0.00 s | Passou |
| T140 | US21 | `test_US21_coluna_em_falta_e_rejeitada` | 0.00 s | Passou |
| T141 | US21 | `test_US21_regresso_em_linha_propria_e_regresso_sem_hora` | 0.00 s | Passou |
| T142 | US01 | `test_US01_ficheiro_invalido_nao_importa_nada` | 0.10 s | Passou |
| T143 | US01 | `test_US01_importar_duas_vezes_nao_duplica` | 0.11 s | Passou |
| T144 | US21 | `test_US21_entrada_json_pela_api_e_modelo_disponivel` | 0.10 s | Passou |

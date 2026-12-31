# Sprint 3 — Implantação

| Ficheiro | O que é |
|---|---|
| `Sprint3_Implantacao_RotaCerta.docx` / `.pdf` | Documento do Sprint 3 (modelo do professor preenchido; a amarelo o que falta depois dos testes com utilizadores) |
| `RotaCerta_Checklist_RGPD.docx` / `.pdf` | Checklist de proteção de dados (rascunho de Ernelson Barros, verificada e completada; a amarelo as decisões em aberto) |
| `RotaCerta_Manual_de_Utilizador.docx` / `.pdf` | Manual de utilizador por perfil (central, motorista, direção, administrador), com capturas de dados fictícios em `imagens/manual/` |
| `RotaCerta_Kit_Testes_Utilizadores.docx` / `.pdf` | Kit dos testes com utilizadores: guião, tarefas P1–P5, folhas de registo com o SUS e folha de resumo |
| `Sprint3_Artigo_RotaCerta.docx` / `.pdf` | Artigo curto no modelo ShortPaper do ISLA (3 páginas; a amarelo os resultados dos testes com utilizadores) |
| `Sprint3_Poster_RotaCerta.pptx` / `.pdf` | Poster A1 no modelo do ISLA (a amarelo o SUS e o nome do docente) |
| `registo_testes.md` · `resultados-testes.xml` | Registo dos 140 testes automáticos (`testes.bat`) |
| `analise_robustez.md` | Robustez da distribuição com dias fictícios de 25 a 150 serviços (`python ferramentas/analise_robustez.py`) |
| `imagens/diagrama_implantacao.png` · `imagens/modelo_dados.png` | Diagramas (fontes `.dot` ao lado; `dot -Tpng ficheiro.dot -o ficheiro.png`) |

| Imagem | O que mostra |
|---|---|
| `imagens/implantacao_1_servidor.png` | `iniciar_servidor.bat` a correr no PC servidor, com o endereço para os outros aparelhos (29/12/2026) |
| `imagens/implantacao_2_telemovel_saude.png` | iPhone no mesmo Wi-Fi: `/api/saude` responde `{"estado":"ok"}` |
| `imagens/implantacao_3_telemovel_entrar.png` | iPhone no mesmo Wi-Fi: ecrã de entrada do RotaCerta |
| `imagens/central_rota_enviada.png` | Central: rota do Motorista A aprovada e ligação gerada (dados fictícios) |

Guia de implantação: [`../implantacao.md`](../implantacao.md).

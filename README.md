# RotaCerta

**Rotas otimizadas para o transporte não urgente de doentes.**

Projeto da UC **Laboratório de Programação [22356]** — Licenciatura em Engenharia Informática, ISLA Gaia, 2026/2027.

A central de uma corporação de bombeiros importa a listagem do dia (SGTD ou sistema da Decimal, em CSV ou na **"Listagem de Transportados" em PDF**), regista os horários dos motoristas, confirma no mapa as moradas duvidosas e a aplicação **distribui os serviços pelos motoristas de forma equilibrada**, ordena cada rota respeitando as horas de consulta e envia a cada motorista a sua rota — em modo **navegação** ou **só lista**.

## Equipa

| Nome | Papel |
|---|---|
| Francisco Rocha (a22401621) | Developer · Scrum Master (Sprint 0) |
| João Mouta (a22409272) | Developer · Scrum Master (Sprint 2) |
| Ernelson Barros (a22511572) | Developer · Scrum Master (Sprint 1) |

Product Owner: docente da UC. O papel de Scrum Master roda a cada sprint.

## Instalar e correr

Requisitos: **Python 3.10 a 3.13** e ligação à internet na primeira instalação (e para ver o fundo do mapa).

### Windows (forma mais rápida)
Duplo clique em **`iniciar.bat`**. Na primeira vez cria o ambiente e instala as dependências; depois abre o browser em `http://localhost:8000`.

### Qualquer sistema (manual)
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn backend.app.main:app --reload
```

| Endereço | Para quem |
|---|---|
| http://localhost:8000 | Central (importar, horários, moradas, distribuir, aprovar, enviar) |
| http://localhost:8000/motorista.html | Motorista (a minha rota: navegar ou só lista) |
| http://localhost:8000/direcao.html | Direção (resumo diário) |
| http://localhost:8000/docs | Documentação da API (OpenAPI/Swagger) |

### Demonstração em 1 minuto
1. Central → escolher a fonte (SGTD, Decimal ou **Listagem de Transportados (PDF)**) → **Usar o ficheiro de exemplo** → **Turnos de exemplo**.
2. Confirmar as 3 moradas (clicar, arrastar o pino, **Confirmar**).
3. **Distribuir pelos motoristas** → abrir uma rota → **Aprovar** → **Enviar ao motorista**.
4. Abrir a ligação do motorista; experimentar **Navegar** e **Só lista**. Ver o **Resumo diário** da direção.

A base de dados (`rotacerta.db`) é criada automaticamente. Para recomeçar a demo, apague esse ficheiro.

### Importar a listagem real em PDF
Escolha **Listagem de Transportados (PDF)** e selecione o PDF exportado do software da Decimal. O nome e o telefone dos utentes **não são guardados** (só um pseudónimo).
Na primeira vez, as clínicas que a aplicação ainda não conhece aparecem em "moradas por confirmar" (ordenadas pelo número de viagens): confirme-as uma vez no mapa e ficam memorizadas.
**Nunca coloque PDFs reais dentro da pasta do projeto** — o `.gitignore` bloqueia-os, mas o mais seguro é guardá-los fora.

## Testes

```bash
python -m pytest -v
```
No Windows: **`testes.bat`** corre os testes e gera o registo em `docs/sprint2/registo_testes.md`.

Os nomes dos testes começam pela User Story que verificam (ex.: `test_US05_nenhum_servico_fora_do_horario_do_motorista`). Há testes **unitários** (regras isoladas: leitura de ficheiros, pernas, moradas, otimização, ligações) e de **integração** (API e percurso completo do dia). O GitHub Actions corre-os a cada push.

## Estrutura (três camadas da arquitetura do Sprint 1)

```
rotacerta/
├── backend/app/
│   ├── api/rotas_api.py        # INTERFACE: endpoints REST (FastAPI)
│   ├── servicos.py             # LÓGICA: casos de uso (junta domínio e dados)
│   ├── dominio/                # LÓGICA: regras puras, testáveis isoladamente
│   │   ├── leitores.py         #   US01/US02 ficheiros CSV do SGTD e da Decimal -> formato interno
│   │   ├── leitor_pdf.py       #   US01/US02 "Listagem de Transportados" em PDF -> formato interno
│   │   ├── pernas.py           #   US03 regras de ida e retorno
│   │   ├── geocodificacao.py   #   US06 pontos fixos, cache de moradas, freguesias
│   │   ├── distancias.py       #   matriz de distâncias/tempos (local ou OSRM) com cache
│   │   ├── distribuicao.py     #   US05/US07 OR-Tools: várias viaturas, janelas, capacidade, equilíbrio
│   │   ├── ligacoes.py         #   US08/US11 ligações de navegação (só coordenadas)
│   │   └── pseudonimizacao.py  #   US12 o nome do utente nunca é guardado
│   ├── dados/bd.py             # DADOS: esquema SQLite
│   ├── config.py               # parâmetros (quartel, velocidade média, limite de desequilíbrio…)
│   └── main.py                 # arranque da aplicação
├── frontend/                   # INTERFACE web: central, motorista, direção (Leaflet incluído)
├── dados_exemplo/              # ficheiros FICTÍCIOS do SGTD, Decimal, turnos e moradas confirmadas
├── tests/                      # testes por User Story + integração
├── ferramentas/                # gerar dados de exemplo; gerar registo de testes
├── prototipo/                  # protótipo descartável do Sprint 1
└── docs/                       # documentos dos sprints
```

## Forma de trabalhar

- **Branches:** uma por funcionalidade (`feature/us05-distribuicao`, `fix/...`), integradas na `main` com merge frequente.
- **Commits:** Conventional Commits — `feat:`, `fix:`, `test:`, `docs:`, `chore:`.
- **Quadro:** GitHub Projects (A Fazer → Em Curso → Em Revisão → Concluído).
- **Dados:** só fictícios ou pseudonimizados. O `.gitignore` bloqueia `*.db`, Excel e `*_real.csv` (RGPD).

## Estado

| Sprint | Foco | Estado |
|---|---|---|
| 0 | Descoberta e proposta | ✔ |
| 1 | Análise e planeamento | ✔ |
| 2 | Codificação e testes | ← em curso (demo a 4 de dezembro) |
| 3 | Implantação na central | — |

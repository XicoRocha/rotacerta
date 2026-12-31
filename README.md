# RotaCerta

**Rotas otimizadas para o transporte não urgente de doentes.**

Projeto da UC **Laboratório de Programação [22356]** — Licenciatura em Engenharia Informática, ISLA Gaia, 2026/2027.

A central de uma corporação de bombeiros importa a listagem do dia (a **"Listagem de Transportados" em PDF** da Decimal, ou qualquer outra fonte convertida para o **formato RotaCerta**), regista os horários dos motoristas, confirma no mapa as moradas duvidosas e a aplicação **distribui os serviços pelos motoristas de forma equilibrada**, ordena cada rota respeitando as horas de consulta e envia a cada motorista a sua rota — em modo **navegação** ou **só lista**.

## Equipa

| Nome | Papel |
|---|---|
| Francisco Rocha (a22401621) | Developer · Scrum Master (Sprint 0 e Sprint 3) |
| João Mouta (a22409272) | Developer · Scrum Master (Sprint 2) |
| Ernelson Barros (a22511572) | Developer · Scrum Master (Sprint 1) |

Product Owner: docente da UC. O papel de Scrum Master roda a cada sprint.

## Instalar e correr

Requisitos: **Python 3.10 a 3.13** e ligação à internet na primeira instalação (e para ver o fundo do mapa).

### Windows (forma mais rápida)
Duplo clique em **`iniciar.bat`**. Na primeira vez cria o ambiente e instala as dependências; depois abre o browser em `http://localhost:8000`.

### Na central (servidor para os PCs e telemóveis da rede)
Duplo clique em **`iniciar_servidor.bat`**: mostra o endereço a abrir nos outros aparelhos (ex.: `http://192.168.1.50:8000`) e as ligações enviadas aos motoristas passam a levar esse endereço. Firewall, endereço fixo, arranque automático, cópias e atualização: **[docs/implantacao.md](docs/implantacao.md)**.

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
| http://localhost:8000/contas.html | Contas (só administrador) |
| http://localhost:8000/docs | Documentação da API (OpenAPI/Swagger) |

### Entrar (US12/NF03)
Na **primeira vez** que abre o RotaCerta aparece **"Criar o administrador"**: essa conta cria depois, em **Contas**, as contas da central, da direção e dos motoristas.

| Perfil | Entra com | Vê / faz |
|---|---|---|
| Administrador | utilizador + palavra-passe | tudo, e gere as contas |
| Central | utilizador + palavra-passe | importar, horários, viaturas, moradas, distribuir, aprovar, enviar |
| Direção | utilizador + palavra-passe | só o resumo diário |
| Motorista | o seu nome + PIN (4 a 6 algarismos) | só a sua rota; a sessão fica aberta no telemóvel 30 dias |

As palavras-passe e os PIN nunca são guardados (só o hash *scrypt* com sal); 5 tentativas erradas bloqueiam a conta 5 minutos. Se o administrador se esquecer da palavra-passe, no PC do servidor: `python ferramentas/repor_administrador.py <utilizador>`.

### Demonstração em 1 minuto
0. Criar o administrador (primeira vez) e entrar.
1. Central → aba **Horários semanais** → **Horário de exemplo** (traz também as viaturas VDTD 01 a 05). Volte à aba **Distribuição do dia** → **Exemplo: PDF da Decimal** (ou **Exemplo: formato RotaCerta**): os motoristas do dia aparecem sozinhos.
2. Confirmar as 3 moradas (clicar, arrastar o pino, **Confirmar**).
3. **Distribuir pelos motoristas** → abrir uma rota → **Aprovar** → **Enviar ao motorista**.
4. Abrir a ligação do motorista; experimentar **Navegar** e **Só lista**. Ver o **Resumo diário** da direção.

A base de dados (`rotacerta.db`) é criada automaticamente. Para recomeçar a demo, apague esse ficheiro.

### Importar a listagem do dia
Selecione o ficheiro e carregue em **Importar**: o formato é reconhecido sozinho. O nome e o telefone dos utentes **não são guardados** (só um pseudónimo).
Na primeira vez, as clínicas que a aplicação ainda não conhece aparecem em "moradas por confirmar" (ordenadas pelo número de viagens): confirme-as uma vez no mapa e ficam memorizadas.
**Nunca coloque PDFs reais dentro da pasta do projeto** — o `.gitignore` bloqueia-os, mas o mais seguro é guardá-los fora.

## Formato RotaCerta (US21)

Todas as fontes são convertidas para um **formato único**; o resto da aplicação só conhece esse formato. Para acrescentar uma fonte nova basta um conversor em `backend/app/conversores/`.

| Fonte | Como entra |
|---|---|
| "Listagem de Transportados" da Decimal (PDF) | Conversor `decimal_pdf.py` (validado com listagens reais) |
| Qualquer outra (Excel, outra exportação…) | Guardar no **formato RotaCerta** (CSV com `;` ou JSON) e importar |
| Outro sistema, automaticamente | `POST /api/listagens/json` com o formato RotaCerta em JSON |

Colunas (modelo em `dados_exemplo/modelo_rotacerta.csv` ou em `http://localhost:8000/api/formato/modelo.csv`):

| Coluna | Exemplo | Notas |
|---|---|---|
| `data` | 04/12/2026 | |
| `processo` | 2430 | opcional; é o que a central vê em vez do nome |
| `utente` | Nome | só para o pseudónimo e para lembrar a casa — **nunca é guardado** |
| `rua`, `porta`, `andar`, `codigo_postal`, `freguesia` | Rua do Exemplo · 12 · 1.º Dto · 4410-123 · Canelas | a morada da casa **já separada** (US20) |
| `origem`, `destino` | `casa` / Hospital Santos Silva | `casa` = a morada acima |
| `hora_recolha` | 08:15 | hora marcada para ir buscar o utente |
| `hora_consulta` | 09:00 | a entrega na ida é até esta hora |
| `regresso`, `hora_regresso` | Sim · 11:30 | junta a viagem de regresso |
| `mobilidade` | sentado / cadeira / maca | |
| `acompanhante` | Sim / Não | ocupa um lugar |

### Viaturas e horário semanal dos motoristas (US19)
- **Aba Viaturas**: a lista de viaturas da corporação (matrícula, tipo, lugares, disponível). Fica guardada; tire o visto de *Disponível* quando a viatura vai à oficina.
- **Aba Horários semanais**: preenche-se uma vez o horário de cada motorista para cada dia da semana (`07:00-15:00`, `7-15`; vazio = folga). **Horário partido**: `12:00-18:00 + 21:30-23:00`. A **viatura habitual é opcional**: quem não tem recebe, em cada dia, uma viatura disponível que esteja livre a essa hora (a mesma nos dois períodos, se possível).
- Cada dia da listagem já aparece com os motoristas desse dia da semana. O que muda só num dia (folga, troca de viatura, horas diferentes, mais um período) faz-se no passo 2 da **Distribuição do dia** (✎ mudar, ✕ folga, ↺ voltar ao semanal) e **não altera o horário semanal**. Quando o horário semanal muda, os dias de hoje em diante acompanham, exceto o que foi mudado só para um dia; os dias passados e as rotas aprovadas ou enviadas nunca mudam.
- Com horário partido há uma rota por período; no ecrã do motorista aparecem os botões de cada período.
- O horário pode ser importado/exportado em CSV (`Motorista;Viatura;Capacidade;Seg;…;Dom`) para trabalhar no Excel. O que se escreve na aba fica guardado no browser como rascunho até carregar em **Guardar**.

### Cópias de segurança automáticas
Sempre que o servidor arranca, guarda uma cópia da base de dados do dia em `copias_bd/auto_AAAA-MM-DD_rotacerta.db` (ficam as últimas 14; as cópias feitas à mão nessa pasta nunca são apagadas). Para voltar atrás: parar o servidor, copiar a cópia escolhida para `rotacerta.db` e arrancar de novo.

### Sal secreto dos pseudónimos
No primeiro arranque é criado ao acaso o ficheiro `rotacerta.sal` ao lado da base de dados (fora do Git; também copiado para `copias_bd/`). É com ele que se calculam os códigos dos utentes, por isso quem tiver só a lista de nomes não consegue chegar aos códigos. Os testes e os exemplos usam o sal de demonstração. Também pode ser definido com a variável `ROTACERTA_SAL`.

### Reconhecer a mesma casa (US20)
A morada é separada em rua, porta, andar, código postal e freguesia. A mesma casa é reconhecida, por ordem: pelo **mesmo utente com a mesma porta**, pelo **código postal + porta**, ou pela **rua + porta + freguesia** (ignorando "Nº", andar, pontuação e abreviaturas como "R." e "Tv."). Se for só parecida, a central vê **"É a mesma que…?"** e confirma com um clique; essa escrita passa a ser reconhecida sozinha.

### Windows bloqueia o OR-Tools ("zlib1.dll não foi concebido para ser executado no Windows", erro 0xc0e90002)
É o **Smart App Control** do Windows 11 a bloquear uma biblioteca do OR-Tools que não tem assinatura digital. Há duas saídas:
1. **Correr o RotaCerta dentro do WSL (Linux no Windows)**, sem mexer na segurança do Windows: `wsl --install`, depois, no Ubuntu, `python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt && python -m uvicorn backend.app.main:app --port 8000`; o browser do Windows abre `http://localhost:8000` normalmente.
2. **Desligar o Smart App Control** (Segurança do Windows → Controlo de aplicações e browser → Smart App Control). Atenção: depois de desligado, o Windows só o deixa voltar a ligar reinstalando o sistema.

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
│   ├── api/rotas_api.py        # INTERFACE: endpoints REST (FastAPI), todos com verificação de perfil
│   ├── api/rotas_auth.py       # INTERFACE: entrar, sair, contas e quem pode o quê (US12/NF03)
│   ├── autenticacao.py         # LÓGICA: contas, hash das palavras-passe/PIN, sessões, bloqueio
│   ├── servicos.py             # LÓGICA: casos de uso (junta domínio e dados)
│   ├── dominio/                # LÓGICA: regras puras, testáveis isoladamente
│   │   ├── morada.py           #   US20 morada separada em rua, porta, andar, código postal, freguesia
│   │   ├── pernas.py           #   US03 regras de ida e retorno
│   │   ├── geocodificacao.py   #   US06 pontos fixos, cache de moradas, freguesias
│   │   ├── distancias.py       #   matriz de distâncias/tempos (local ou OSRM) com cache
│   │   ├── distribuicao.py     #   US05/US07 OR-Tools: várias viaturas, janelas, capacidade, equilíbrio
│   │   ├── ligacoes.py         #   US08/US11 ligações de navegação (só coordenadas)
│   │   └── pseudonimizacao.py  #   US12 pseudónimo do utente (o nome só fica no dia do serviço)
│   ├── conversores/            # US21 cada fonte -> formato RotaCerta (reconhecimento automático)
│   │   ├── decimal_pdf.py      #   "Listagem de Transportados" da Decimal em PDF
│   │   └── rotacerta.py        #   formato RotaCerta em CSV ou JSON
│   ├── dados/bd.py             # DADOS: esquema SQLite (com migração das bases de dados antigas)
│   ├── config.py               # parâmetros (quartel, velocidade média, limite de desequilíbrio…)
│   └── main.py                 # arranque da aplicação
├── frontend/                   # INTERFACE web: entrar, central, motorista, direção, contas (Leaflet incluído)
├── dados_exemplo/              # ficheiros FICTÍCIOS: PDF da Decimal, formato RotaCerta (e modelo), turnos, horário semanal, moradas
├── tests/                      # testes por User Story + integração
├── ferramentas/                # gerar dados de exemplo, registo de testes, repor a palavra-passe do administrador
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
| 2 | Codificação e testes | ✔ |
| 3 | Formato único, moradas, horários, login e implantação na central | ← em curso |

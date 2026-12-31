# Guia de implantação — RotaCerta na central da AHBVV

Sprint 3 · opção escolhida: **servidor local na rede do quartel** (Opção B do guia do Sprint 3).

Um único PC da central corre o RotaCerta. Os outros PCs e os telemóveis dos motoristas abrem-no no browser, sem instalar nada. Os dados (base de dados, cópias e sal secreto) ficam só nesse PC.

```
  Telemóvel do motorista ──┐
  PC da central (2.º) ─────┼── Wi-Fi / rede do quartel ──► PC servidor (RotaCerta + rotacerta.db)
  Direção ─────────────────┘                                  http://<IP do servidor>:8000
```

## 1. Requisitos

| | Mínimo |
|---|---|
| PC servidor | Windows 10/11, 4 GB de RAM, ligado à rede do quartel (de preferência por cabo), sempre ligado no horário da central |
| Software | Python 3.10 a 3.13 ([python.org](https://www.python.org/downloads/), marcar "Add python.exe to PATH") e Git |
| Clientes | Qualquer browser atual (Chrome, Edge, Safari, Firefox), no mesmo Wi-Fi/rede |
| Internet | Só para o mapa (OpenStreetMap), o botão "Procurar" morada e a navegação do motorista (Google Maps) |

## 2. Instalação (uma vez)

1. Abrir uma linha de comandos na pasta onde vai ficar o programa e descarregar o código:
   ```
   git clone https://github.com/XicoRocha/rotacerta.git
   cd rotacerta
   ```
2. Fazer duplo clique em **`iniciar_servidor.bat`**. Da primeira vez cria o ambiente Python e instala as bibliotecas (alguns minutos).
3. Se o Windows mostrar o aviso "O Windows bloqueou o OR-Tools", é o *Smart App Control* (ver README, secção "Windows bloqueia o OR-Tools").
4. A janela mostra o endereço a usar nos outros aparelhos, por exemplo `http://192.168.1.50:8000`, e abre o browser.
5. No browser aparece **"Primeira vez: criar o administrador"**. Criar a conta do responsável de informática.
6. Em **Contas**, criar as contas da central, da direção e dos motoristas (nome do motorista igual ao do horário semanal; PIN de 4 a 6 algarismos).
7. Na **Central**: aba **Viaturas** (viaturas da corporação) e aba **Horários semanais** (horário de cada motorista).

## 3. Rede (uma vez, pelo administrador do PC)

### 3.1 Firewall do Windows
Sem esta regra os telemóveis não conseguem entrar. Abrir **Linha de comandos como administrador** e escrever:
```
netsh advfirewall firewall add rule name="RotaCerta" dir=in action=allow protocol=TCP localport=8000 profile=private
```
A regra só vale em **rede privada**. Confirmar em *Definições → Rede e Internet → (Wi-Fi ou Ethernet) → Tipo de perfil de rede → Privada*. Se o Windows perguntar se deixa o Python comunicar na rede, permitir **só em redes privadas**.

### 3.2 Endereço fixo
O endereço do servidor não pode mudar, senão as ligações dos motoristas deixam de funcionar. Duas formas:
- **Recomendado:** no router do quartel, reservar o endereço para o PC servidor (*DHCP reservation*, pelo endereço MAC).
- Ou indicar o endereço antes de arrancar: na linha de comandos `set ROTACERTA_IP=192.168.1.50` e depois `iniciar_servidor.bat`.

### 3.3 Arranque automático (opcional)
Para o RotaCerta arrancar sozinho quando alguém entra no PC servidor:
```
schtasks /create /tn "RotaCerta" /sc onlogon /tr "\"C:\caminho\para\rotacerta\iniciar_servidor.bat\""
```
Para desfazer: `schtasks /delete /tn "RotaCerta"`.

## 4. Uso no dia a dia

| Quem | Abre | Entra com |
|---|---|---|
| Central | `http://<IP>:8000` | utilizador + palavra-passe |
| Direção | `http://<IP>:8000` (vai direta ao resumo) | utilizador + palavra-passe |
| Motorista | a ligação enviada pela central, ou `http://<IP>:8000/motorista.html` | o seu nome + PIN (fica com sessão 30 dias) |
| Administrador | `http://<IP>:8000/contas.html` | utilizador + palavra-passe |

Dica para os motoristas: no telemóvel, abrir o endereço e escolher **"Adicionar ao ecrã principal"**, para ficar como uma aplicação.

A ligação que a central envia já leva o endereço do servidor (o `iniciar_servidor.bat` indica-o ao programa). Se a central estiver a usar o `iniciar.bat` (só neste PC), a aplicação avisa que a ligação não abre no telemóvel.

## 5. Dados, cópias e segurança

| Ficheiro / pasta (na pasta do programa) | O que é | Cuidados |
|---|---|---|
| `rotacerta.db` | Base de dados (serviços, moradas, horários, contas) | Nunca vai para o GitHub (`.gitignore`). Contém dados pessoais |
| `rotacerta.sal` | Sal secreto dos pseudónimos dos utentes, criado ao acaso no primeiro arranque | Nunca vai para o GitHub. Sem ele os códigos dos utentes não podem ser recalculados a partir de nomes |
| `copias_bd\` | Cópia automática diária (`auto_AAAA-MM-DD_rotacerta.db`, ficam as últimas 14) e cópia do sal | Restringir o acesso à pasta. Copiar periodicamente para um disco externo guardado à chave |

**Restaurar uma cópia:** parar o servidor (Ctrl+C), copiar `copias_bd\auto_…_rotacerta.db` para `rotacerta.db` (e `copias_bd\rotacerta.sal` para `rotacerta.sal`, se este se perdeu) e arrancar de novo.

**Esqueceu-se da palavra-passe do administrador:** no PC servidor, `python ferramentas\repor_administrador.py <utilizador>`.

**Medidas já ativas:** palavras-passe e PIN só em hash *scrypt*; bloqueio de 5 minutos depois de 5 tentativas erradas; cookie de sessão `HttpOnly` e `SameSite=Strict`; perfis separados (o motorista só vê a sua rota); telefone do utente nunca guardado e nome só no dia do serviço (apagado no dia seguinte e fora das cópias de segurança; `ROTACERTA_DIAS_NOME` muda o prazo); sal secreto por instalação.

## 6. Atualizar para uma versão nova

1. Parar o servidor (Ctrl+C na janela).
2. Na pasta do programa: `git pull`
3. Arrancar de novo com `iniciar_servidor.bat`. A base de dados é migrada sozinha e, antes disso, fica a cópia do dia em `copias_bd\`.

## 7. Verificação depois de implantar

- [ ] `http://<IP>:8000/api/saude` abre num telemóvel ligado ao Wi-Fi do quartel e mostra `{"estado":"ok"}`
- [ ] A central entra, importa a listagem do dia e distribui
- [ ] Um motorista entra com o PIN no seu telemóvel e vê a sua rota; não consegue abrir a de outro
- [ ] A direção entra e só vê o resumo diário
- [ ] Existe `copias_bd\auto_<hoje>_rotacerta.db`
- [ ] `rotacerta.db` e `rotacerta.sal` não aparecem no `git status`

## 8. Limitações conhecidas e trabalho futuro

- **Só dentro da rede do quartel.** Fora do Wi-Fi o motorista vê a última rota que abriu (fica guardada no telemóvel), mas não recebe alterações. Para usar com dados móveis seria preciso publicar o servidor com **HTTPS** (e ativar `ROTACERTA_COOKIE_SEGURO=1`) ou uma VPN. Fica como trabalho futuro, por envolver dados de saúde fora da rede da corporação.
- **Serviços externos:** o mapa (OpenStreetMap), o "Procurar" morada (Nominatim) e a navegação (Google Maps) usam a internet e recebem a zona do mapa ou as coordenadas das paragens (sem nomes). Alternativa futura: OSRM e Nominatim instalados no próprio servidor.
- **Um único servidor:** se o PC servidor avariar, restaura-se noutro PC a partir de `copias_bd\` (passo 5).

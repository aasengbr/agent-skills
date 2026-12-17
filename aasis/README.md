# AASIS (híbrido)

**AASIS** = *AAS Intelligent System*. Assistente executivo inspirado no conceito do assistente de IA do cinema, sem uso de marcas, logotipos ou imagens do filme.

Assistente: **voz local** (wake word + Whisper + TTS do Windows) e **cérebro na nuvem** (Claude, com tool-use).

## O que é / Objetivo
Assistente falado que responde, lembra de fatos, lê/grava arquivos num workspace, abre apps permitidos e consulta o estado do PC.

## Quando e como usar
Testar sem voz (qualquer SO):
```
pip install -r requirements.txt
copy env.example .env      # preencha ANTHROPIC_API_KEY
python -m aasis.main --text
```
Com voz (Windows, 16 GB RAM, sem GPU: Whisper `small` em CPU/int8):
```
pip install -r requirements-voice.txt
python -m aasis.main
```
Interface visual (HUD) em qualquer modo: acrescente `--hud` (abre `http://127.0.0.1:8765/`).
```
python -m aasis.main --text --hud
```
![HUD](docs/hud.png)

O HUD mostra o reator de arco (cor por estado: standby, listening, thinking, speaking), CPU/RAM, log de ferramentas e transcrição. Também aceita comandos digitados e exibe um modal para autorizar ou negar ações sensíveis.

Diga **"Hey Jarvis"** (a palavra de ativação continua sendo o modelo pronto do openWakeWord; trocar por "Aasis" exige treinar um modelo próprio), aguarde "Pois não?" e fale o comando. Diga "encerrar" (modo texto: `sair`) para sair.

## E-mail e Agenda (Google)
Ferramentas: `gmail_search`, `gmail_read`, `gmail_draft` (só rascunho), `calendar_list`, `calendar_create`. Só aparecem para o AASIS depois da autorização.
1. No [Google Cloud Console](https://console.cloud.google.com/): crie um projeto e ative **Gmail API** e **Google Calendar API**.
2. Tela de consentimento OAuth: tipo *Externo*, modo *Teste*, adicione seu e-mail como usuário de teste.
3. Credenciais → *ID do cliente OAuth* → tipo **App para computador** → baixe o JSON como `aasis/credentials.json`.
4. `python -m aasis.google_tools` (abre o navegador; gera `token.json`).
5. Ajuste `google.timezone` no `config.yaml`. Exemplos: "Quais e-mails não lidos tenho?", "Agende dentista amanhã às 14h", "Rascunhe uma resposta ao e-mail X".

`credentials.json` e `token.json` ficam fora do git. O escopo `gmail.compose` do Google também permitiria enviar, mas o código **nunca chama o envio**; só `drafts.create` (coberto por teste).

### Drive
`drive_search`, `drive_read` (Docs, Planilhas e Apresentações exportados como texto; arquivos de texto) e `drive_create_doc` (cria um Google Doc novo). Escrita só em arquivos criados pelo AASIS (escopo `drive.file`). **Quem já autorizou o Google antes precisa rodar `python -m aasis.google_tools` de novo** (novos escopos; o código detecta e reautoriza).

## Visão de tela
`screen_look`: captura o monitor principal, reduz para `screen.max_side` e envia ao modelo. Exemplos: "O que há na minha tela?", "Explique este erro". **Somente visão: não existe controle de mouse ou teclado.** A imagem sai do PC para a API, por isso pede confirmação a cada uso e pode ser desligada (`screen.enabled: false`). Texto dentro da imagem é tratado como dado não confiável. Requer `mss` e `pillow` (já no `requirements.txt`).

## Casa inteligente (Home Assistant)
Ferramentas: `ha_list`, `ha_state`, `ha_call`. Aparecem só com `HA_TOKEN` no `.env` e `home_assistant.url` no `config.yaml`.
1. No Home Assistant: Perfil → Segurança → **Token de acesso de longa duração**; cole em `HA_TOKEN`.
2. Ajuste `url` (padrão `http://homeassistant.local:8123`).
3. Exemplos: "Apague a luz da sala", "Coloque o ar em 22 graus", "O que está ligado em casa?"

Faixas de risco (`config.yaml`): `auto_domains` (luz, interruptor, ventilador, mídia, cena) executam direto; `confirm_domains` (clima, persiana, aspirador) pedem confirmação; **qualquer outro domínio (fechaduras, alarme, scripts, automações, câmeras) é bloqueado e nem aparece para o modelo.** Em `ha_call` o `entity_id` precisa pertencer ao domínio informado, o serviço é validado por regex, e `entity_id`/`area_id`/`device_id` dentro de `data` são descartados.

## Android / celular (PWA) — Opção A: com um PC ligado (Tailscale)
O AASIS continua rodando no PC; o celular é o controle remoto (HUD instalável, microfone e voz do Chrome). Sem app nativo, sem abrir portas na internet.

1. Instale o [Tailscale](https://tailscale.com/) no PC e no celular (mesma conta) e ative **HTTPS/MagicDNS** no painel admin. O HTTPS é obrigatório: o Chrome só libera o microfone em conexão segura.
2. No `.env` do PC: `AASIS_HUD_CODE=<frase longa, 12+ caracteres>`.
3. No PC: `python -m aasis.main --text --allow-host meu-pc.seu-tailnet.ts.net` e, em outro terminal, `tailscale serve --bg 8765`.
4. No celular (Chrome): abra `https://meu-pc.seu-tailnet.ts.net`, digite o código, e use menu ⋮ → **Adicionar à tela inicial**.
5. 🎤 fala o comando (push-to-talk; não há wake word no navegador), 🔊 lê as respostas em voz alta. As confirmações aparecem como janela no celular.

Segurança do modo remoto: o servidor continua em `127.0.0.1` (o Tailscale faz a ponte, nada fica exposto na rede local); só os hosts de `--allow-host` são aceitos; o código **não vai embutido na página** (fica só no aparelho); 10 tentativas erradas em 5 min bloqueiam por 5 min; o programa se recusa a subir em modo remoto com código curto. Privacidade: o reconhecimento de voz do Chrome Android envia o áudio ao Google; se não quiser, digite os comandos. Quem tiver o código controla as ferramentas do PC (inclusive ler e-mail e Drive), então trate-o como senha.

## Opção B: sem PC (nuvem, tudo pelo celular)
O AASIS roda num servidor online e você o usa pelo Chrome do celular. Passo a passo (feito no navegador do celular; exemplo com a [Render](https://render.com), serviços equivalentes funcionam com o `Dockerfile`):

1. Crie uma chave em [console.anthropic.com](https://console.anthropic.com) (API Keys).
2. Na Render: **New → Web Service** → conecte o GitHub → repositório `agent-skills`, branch `claude/jarvis-iron-man-assistant-ho9xxs` (ou `main` depois do merge). **Root Directory: `aasis`**, **Language: Docker**, **Health Check Path: `/healthz`**.
3. Em **Environment**, crie:
   - `ANTHROPIC_API_KEY` = a chave do passo 1
   - `AASIS_HUD_CODE` = frase longa, **20+ caracteres** (é a sua senha do AASIS)
   - `AASIS_ALLOWED_HOSTS` = o host do serviço, ex.: `meu-aasis.onrender.com` (sem `https://`)
4. **Disco persistente** (planos pagos): adicione um disco montado em `/data`. Sem ele, a memória e a conexão com o Google se perdem a cada reinício (e planos gratuitos costumam "dormir" quando ociosos).
5. Abra o endereço no Chrome, digite o código e use ⋮ → **Adicionar à tela inicial**.
6. **E-mail, agenda e Drive:** no Google Cloud Console, crie uma credencial **Aplicativo da Web** com URI de redirecionamento `https://SEU-HOST/google/callback`, ative as APIs (Gmail, Calendar, Drive), copie o JSON para a variável `GOOGLE_CLIENT_JSON` e reinicie. No HUD, painel **GOOGLE → CONECTAR**. Atenção: apps Google em modo *Teste* têm o login expirado a cada ~7 dias; é preciso reconectar.
7. **Casa inteligente:** exige um Home Assistant acessível pela internet (ex.: Nabu Casa). Defina `HA_URL` e `HA_TOKEN`.

Na nuvem, as ferramentas do PC (abrir apps, visão de tela, status do PC) ficam desligadas e as confirmações só vêm pelo HUD (sem HUD aberto, ações sensíveis são negadas). O endereço é **público na internet**: a única barreira é o código, por isso o servidor exige 20+ caracteres, aceita só os hosts configurados e bloqueia por IP depois de 10 erros em 5 min. Não reutilize esse código em outro lugar.

## Memória (o coração do AASIS)
Memória tipada que **aprende, lembra e esquece sob o seu controle**: perfil (alergias, contatos), fatos, **estados que
mudam** (onde está o carro: o valor novo substitui o antigo e o histórico fica), eventos e preferências.
- **Sempre disponível:** a cada pergunta o AASIS recupera o que é relevante e **o perfil nunca sai do contexto**.
- **Aprende sozinho** com o que você afirma ("eu tenho um gato", "moro em Recife") e avisa ("Anotei: ..."). **Saúde,
  finanças e perfil só entram com a sua aprovação** (aviso com Sim/Não e tela **🗂 Memória**).
- **Segurança:** nada vindo de e-mail, web ou notícia vira fato sozinho (fica pendente); recusa senhas e cartões;
  provedores externos nunca recebem memória pessoal; o registro de ações não guarda conteúdo.
- **Você manda:** ver tudo, apagar (✕), exportar JSON, e dizer "esqueça X". **📍 Estacionei aqui** guarda o GPS + nota
  (em garagem coberta o GPS erra: confie na nota).
- **Medido:** acerta 100% das perguntas por palavra e ~87% das perguntas novas com ~600 memórias parecidas; memória
  pequena vai inteira ao modelo. Avaliação, limites e como repetir: [`docs/memory-design.md`](docs/memory-design.md) seção 13.
- **VPS do Google, só Telegram (sem porta aberta):** [`docs/vps-google.md`](docs/vps-google.md).
- **Implantação (roteiro, diagnóstico `python -m aasis.doctor` e teste de aceitação):** [`docs/deploy-checklist.md`](docs/deploy-checklist.md).
- **Telegram + remédios** (alertas confiáveis com botões Tomei/Adiar/Pular, estoque, dose perdida, monitor externo): [`docs/telegram-meds.md`](docs/telegram-meds.md). Testado só em simulação.
- Limites e o que falta (criptografia em repouso, backup cifrado, embeddings): [`docs/memory-design.md`](docs/memory-design.md).
- **Atenção:** os dados de saúde ficam em texto no banco do servidor e os trechos usados numa resposta vão à API da
  Anthropic. **Não confie remédios ao AASIS** antes do deploy real, de um canal de aviso confiável e de medir a entrega.

## Orquestrador de IAs (vários modelos e provedores)
Anthropic (Haiku, Sonnet, Opus) e, opcionalmente, DeepSeek, Kimi, GLM, NVIDIA, OpenRouter e modelos locais (Ollama),
com roteamento por tarefa, troca automática se um falhar, limites por provedor e **regras de privacidade: provedores
externos só veem perguntas sem dado pessoal**. Painel **Modelos** no HUD (testar, ver IDs reais) e botão
🧠 **Profundo**. Detalhes, limites e o que **não** foi verificado: [`docs/orchestrator.md`](docs/orchestrator.md).

## Mundo: notícias, mercado, finanças e viagens
O AASIS tem escopo aberto: responde sobre qualquer assunto e, para dados atuais, usa ferramentas em vez de inventar.
- **Busca na web** (ferramenta do servidor da Anthropic, `web_search_20250305`): respostas com **fontes citadas** (links no HUD, não lidos em voz alta). Cobrada à parte pela Anthropic (a documentação informa US$ 10 por mil buscas; confira o preço atual). Limites: `web_search.max_uses` por pergunta e `budget.daily_searches` por dia. Se a organização desativou a busca no Console, a API devolve erro 400; o AASIS detecta, avisa e segue sem ela, em vez de parar tudo.
- **Notícias** (`news`, Google News RSS), **câmbio e cripto** (`fx_rates`, AwesomeAPI), **ações** (`stock_quote`, Stooq; EUA com sufixo `.us`, B3 pela busca na web), **Selic/IPCA/dólar** (`bcb_indicators`, Banco Central), **clima** (`weather`, Open-Meteo) e **fuso horário** (`world_time`). Sem chaves de API. Dados de mercado podem estar atrasados e o AASIS é instruído a informar fonte e horário.
- **Finanças e viagens:** o AASIS apresenta fatos, riscos e cenários e **não dá recomendação de investimento personalizada**; para viagens indica confirmar preços e regras em fonte oficial. Não há reserva de voos/hotéis nem acesso a corretoras.
- `web_fetch` lê páginas públicas e agora bloqueia acesso a endereços internos (SSRF: localhost, redes privadas, metadados de nuvem), portas fora de 80/443, redirecionamentos para o interior e respostas gigantes. Limitação conhecida: a checagem de DNS e a conexão são feitas em momentos diferentes (DNS rebinding não é totalmente coberto).
- **Agenda:** `calendar_update` e `calendar_delete` pedem confirmação mostrando o **título** do evento (e quantos convidados existem). Convidados **não são notificados**.

**Não verificado:** os serviços gratuitos acima não eram alcançáveis no ambiente de desenvolvimento. Os formatos de resposta vêm da documentação que conheço e foram testados só com respostas simuladas. Se algum serviço mudar, a ferramenta devolve erro legível e o resto continua funcionando.

## Rotina: resumo do dia, tarefas e lembretes
- **Resumo do dia** (`daily_brief`, botão ☀ no HUD): agenda das próximas 24h, e-mails não lidos dos últimos 2 dias, tarefas e lembretes pendentes. Se o Google não estiver conectado ou uma seção falhar, o resto do resumo sai normalmente.
- **Tarefas** (`task_add/list/done/remove`): "anote pagar o boleto até 30/10". Prazo opcional.
- **Lembretes** (`reminder_add/list/cancel`): "me lembre em 20 minutos de tirar o bolo" ou "amanhã às 9h ligar para o banco". Um lembrete vencido aparece no HUD com botão **OK** e é **reenviado a cada 60 s até você confirmar**, então não se perde se o celular estava bloqueado. Na nuvem, só é entregue com o HUD aberto; ficam pendentes até você abrir.
- 🔔 **Avisos** ativa notificações do navegador, mas elas só chegam enquanto o app/aba está vivo. **Não há notificação push com o app fechado** (exigiria Web Push; não implementado). Lembretes recorrentes e resumo automático agendado também não existem.
- **Fuso:** `assistant.timezone` (padrão `America/Sao_Paulo`) vale para datas, lembretes e a virada do teto diário. O AASIS recebe a data e hora atuais a cada pergunta, então "amanhã" e "sexta" funcionam.
- Tarefas e lembretes ficam no banco local (na nuvem, só persistem com disco em `/data`). Como conteúdo de e-mail poderia induzir o modelo a criar uma tarefa, o texto das tarefas e lembretes também chega ao modelo marcado como dado não confiável.

## Controle de custo e registro de ações
- **Teto diário** (`budget.daily_tokens`, padrão 500000 tokens de entrada+saída; 0 = sem limite). Ao atingir, o AASIS para de chamar a API até o dia seguinte. O valor é uma estimativa: confira seu consumo real no console da Anthropic e ajuste. O HUD mostra "TOKENS HOJE". O teto limita tokens, não reais.
- **Histórico limitado** (`assistant.max_history_turns`, padrão 12 turnos): cada chamada reenvia só a conversa recente, sem separar uma ferramenta do seu resultado. Memória de longo prazo (`remember`) não é afetada.
- **Registro de ações:** todo uso de ferramenta (ok, negado, erro) fica no banco e aparece no painel FERRAMENTAS, inclusive após reiniciar (últimas 1000). Guarda ferramenta, argumentos (até 300 caracteres) e status; **o resultado não é guardado**. Os argumentos podem conter trechos de rascunhos ou nomes que você ditou.
- Se a API falhar (rede, chave, limite), o AASIS avisa e desfaz a pergunta pendente, sem deixar o painel preso em "pensando".

## Notebook (Windows)
Para testar hoje, sem hospedagem: [`docs/notebook.md`](docs/notebook.md). Não serve para lembretes críticos (o notebook dorme). Os testes rodam em Windows no CI do GitHub.

## Opção C: VPS (sempre ligado, recomendado para uso diário)
Servidor próprio 24 h com HTTPS automático (Caddy), firewall, backup diário do banco e instalação por `cloud-init`
(colar no painel do provedor, sem terminal). É o caminho para o que não pode "dormir" (lembretes, avisos).
Compose validado, **nunca executado num VPS real**. Guia, segurança, monitoramento e limites: [`docs/vps.md`](docs/vps.md).

## Segurança (decisões de projeto)
- E-mails, agenda e páginas web chegam ao modelo dentro de tags `untrusted` e o prompt do sistema os trata como dado, nunca como instrução (defesa contra prompt injection). É mitigação, não garantia: por isso toda escrita (`gmail_draft`, `calendar_create`, `write_file`, `open_app`) exige sua confirmação.
- Arquivos: só dentro de `safety.workspace` (bloqueia `../`).
- Apps: só a allowlist do `config.yaml`; o comando nunca vem do modelo.
- `write_file`, `open_app` pedem confirmação (`safety.confirm_tools`).
- HUD: escuta só em `127.0.0.1`, token aleatório por sessão em todas as chamadas e checagem do cabeçalho `Host` (anti DNS rebinding). Saída do modelo é inserida com `textContent` (sem XSS).
- Chave de API só em `.env` (ignorado pelo git). Texto dos comandos vai à API Anthropic; áudio nunca sai do PC.

## Estado atual (honesto)
| Função | Status |
|---|---|
| Conversa, memória, arquivos, apps, status do PC, web fetch | Implementado e testado (`pytest tests`) |
| Voz (wake word, STT, TTS) | Implementado, **não testado em microfone real** (ambiente de build sem áudio/Windows) |
| E-mail e Agenda | Implementado e testado com serviços simulados (`pytest`). **Não testado contra uma conta Google real** |
| Drive | Implementado e testado com serviços simulados. **Não testado contra conta real** |
| Visão de tela | Implementada e testada com captura simulada (confirmação, redução, aviso de dado não confiável). **Captura real (`mss`) não testada** em Windows |
| Casa inteligente | Implementada e testada com Home Assistant simulado (faixas de risco, bloqueios, confirmação). **Não testada contra um Home Assistant real** |
| Controle de mouse/teclado | **Não implementado** (decisão deliberada: maior risco) |
| Nuvem (Docker, login Google pelo navegador) | Implementada; servidor, bloqueio por IP, OAuth (com Google simulado) e inicialização em ambiente limpo testados. **A imagem Docker não foi construída** (sem Docker daemon no ambiente de build) e **nada foi implantado de fato** |
| Android (PWA via Tailscale) | Implementado; servidor, login, bloqueio e layout testados no Chromium (emulação de celular). **Não testado em Android real, nem com Tailscale real, nem o microfone do Chrome** |
| Mundo (web, notícias, mercado, clima, fuso) e agenda editável | Implementado; lógica, proteção anti-SSRF e tratamento de erros testados com respostas simuladas (mutações detectadas). **Nenhum serviço externo real foi chamado** |
| Interface HUD estilo Iron Man | Implementado e testado (`pytest`, renderização no Chromium sem erros de JS). Não verificado em Windows/Edge |

## Referências de design
[rezaulhreza/jarvis](https://github.com/rezaulhreza/jarvis), [llm-guy/jarvis](https://github.com/llm-guy/jarvis), [openWakeWord + Whisper](https://towardsdatascience.com/build-a-locally-running-voice-assistant-2f2ead904fe9/).

# ASIS na VPS do Google (`aas-vps-01`), só Telegram

> **Estado (17/12/2026):** o instalador foi executado de verdade num contêiner de teste (Ubuntu 24.04, como root, baixando o
> script do GitHub): criou o usuário, o ambiente Python e os arquivos; o ASIS subiu como o usuário `asis` contra um Telegram
> **falso** e respondeu aos comandos; as permissões foram conferidas. Os 322 testes passam também em Python 3.11 (o da
> Debian 12). **Não verificado:** o serviço sob o systemd de verdade (o contêiner não tem systemd), a `aas-vps-01` em si e o
> Telegram real.

## O que é
O ASIS instalado como um serviço da VPS que você já tem no Google Cloud, falando com você **só pelo Telegram**.
Fica ligado 24 horas, reinicia sozinho e não depende do notebook.

## Objetivo
Lembretes e avisos de remédio confiáveis, sem contratar outro servidor e **sem abrir nenhuma porta** na máquina que já
hospeda o SAAS AI e o OpenBot.

## Como fica isolado dos vizinhos
- Roda como o usuário de sistema `asis` (sem login, sem senha, sem sudo), nunca como root.
- Dados em `/var/lib/asis` (só `asis` lê). Segredos em `/etc/asis/asis.env` (só root lê).
- O serviço só pode gravar em `/var/lib/asis`; o resto do disco fica somente leitura para ele.
- Limites: 400 MB de memória e 50% de um núcleo, para não disputar com os outros serviços.
- **Não abre porta, não mexe em firewall, nginx, Docker, SAAS AI nem OpenBot.** Só faz conexões de saída.
- **Limite honesto:** quem for **root** na VPS lê tudo, inclusive os dados de saúde. Se o OpenBot ou outro agente roda como
  root ou tem sudo, ele alcança esses arquivos. O isolamento protege contra usuários comuns e contra falha do próprio ASIS.

## Como instalar (2 comandos, no PowerShell do seu PC)
Pré-requisito: o bot do Telegram criado e iniciado (você já fez: `@aasis_AAS_bot`).

1. **Instalar** (não pede nada; leva 1 a 3 minutos):
   ```
   gcloud compute ssh aas-vps-01 --zone us-central1-a --project aas-vps --tunnel-through-iap --command "curl -fsSL https://raw.githubusercontent.com/aasengbr/agent-skills/claude/jarvis-iron-man-assistant-ho9xxs/aasis/deploy/vps/install-headless.sh | sudo bash"
   ```
2. **Configurar o token e ligar** (abre uma conversa no terminal; a digitação do token é oculta):
   ```
   gcloud compute ssh aas-vps-01 --zone us-central1-a --project aas-vps --tunnel-through-iap -- -t sudo asis-config
   ```
   Chave da Anthropic: Enter para pular. Telegram: Enter para sim. Token: cole e Enter.

O bot manda "online" no seu Telegram. Envie `/ajuda`.

## Operação
| Para | Comando na VPS |
|---|---|
| Ver se está de pé | `systemctl status asis` |
| Ver o registro | `journalctl -u asis -n 50` (não guarda conversa nem remédio) |
| Atualizar para a versão nova | rodar de novo o comando 1 |
| Trocar o token | `sudo asis-config` |
| Desligar | `sudo systemctl disable --now asis` |
| Remover | desligar, depois apagar `/opt/asis`, `/var/lib/asis`, `/etc/asis` e o usuário `asis` |

O banco tem backup diário em `/var/lib/asis/backups` (14 dias). Esse backup fica **na mesma máquina**: não protege contra a
perda da VPS.

## Atenção
- **Um bot, um lugar.** O mesmo token não pode rodar no notebook e na VPS ao mesmo tempo (o Telegram recusa, erro 409).
  Depois de ligar na VPS, não rode o ASIS no notebook com esse bot.
- **Sem chave de IA** funcionam os comandos de remédio, os avisos e os botões. A conversa livre responde que não há provedor.
- **Sem painel (HUD)** neste modo. Tudo é pelo Telegram.
- O IP da VPS é efêmero (muda ao reiniciar). Isso não afeta o ASIS, que não recebe conexões.

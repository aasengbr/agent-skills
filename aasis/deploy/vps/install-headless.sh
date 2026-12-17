#!/usr/bin/env bash
# Instala o ASIS como serviço "só Telegram" numa VPS que JÁ hospeda outras coisas (ex.: aas-vps-01).
#
# O que faz:   cria o usuário de sistema "asis", baixa o código, cria um ambiente Python próprio e um serviço systemd.
# O que NÃO faz: não abre porta, não mexe em firewall, nginx, Docker nem em nenhum outro serviço da máquina.
#
# Como root:   bash install-headless.sh        (pode repetir: atualiza o código e reinicia o serviço)
# Depois:      asis-config                     (pergunta o token do bot com a digitação oculta e liga o serviço)
set -euo pipefail

REPO_URL="${ASIS_REPO_URL:-https://github.com/aasengbr/agent-skills.git}"
BRANCH="${ASIS_BRANCH:-claude/jarvis-iron-man-assistant-ho9xxs}"
APP_DIR="${ASIS_APP_DIR:-/opt/asis}"
DATA_DIR="${ASIS_DATA_DIR:-/var/lib/asis}"
ETC_DIR="${ASIS_ETC_DIR:-/etc/asis}"
UNIT_DIR="${ASIS_UNIT_DIR:-/etc/systemd/system}"
BIN_DIR="${ASIS_BIN_DIR:-/usr/local/bin}"
SVC_USER="${ASIS_USER:-asis}"
DRY="${ASIS_DRY_RUN:-0}"     # 1 = só mostra os comandos de sistema (usado nos testes); os arquivos ainda são gerados

say() { echo "[asis] $*"; }
run() { if [ "$DRY" = 1 ]; then echo "+ $*"; else "$@"; fi; }

if [ "$DRY" != 1 ] && [ "$(id -u)" != 0 ]; then
  say "Execute como root (sudo bash install-headless.sh)."; exit 1
fi

# 1. Pacotes mínimos (só instala o que faltar)
need=""
for pkg in git python3-venv ca-certificates; do
  if [ "$DRY" = 1 ] || ! dpkg -s "$pkg" >/dev/null 2>&1; then need="$need $pkg"; fi
done
if [ -n "$need" ]; then
  run apt-get update -y
  # shellcheck disable=SC2086
  run env DEBIAN_FRONTEND=noninteractive apt-get install -y $need
fi

# 2. Usuário de sistema sem login e sem senha: o ASIS não roda como root nem como o seu usuário
if [ "$DRY" = 1 ] || ! id "$SVC_USER" >/dev/null 2>&1; then
  run useradd --system --home-dir "$DATA_DIR" --shell /usr/sbin/nologin "$SVC_USER"
fi

# 3. Código (dono root: o serviço só lê)
if [ -d "$APP_DIR/.git" ]; then
  run git -C "$APP_DIR" fetch origin "$BRANCH"
  run git -C "$APP_DIR" checkout "$BRANCH"
  run git -C "$APP_DIR" pull --ff-only origin "$BRANCH"
else
  run git clone --branch "$BRANCH" "$REPO_URL" "$APP_DIR"
fi

# 4. Ambiente Python próprio (não usa nem altera o Python do sistema)
[ -x "$APP_DIR/venv/bin/python" ] || run python3 -m venv "$APP_DIR/venv"
run "$APP_DIR/venv/bin/python" -m pip install --quiet --default-timeout=120 --retries 10 -r "$APP_DIR/aasis/requirements-cloud.txt"

# 5. Dados (só o usuário asis lê) e segredos (só root lê; o systemd entrega ao serviço)
mkdir -p "$DATA_DIR" "$ETC_DIR" "$UNIT_DIR" "$BIN_DIR"
run chown "$SVC_USER:$SVC_USER" "$DATA_DIR"
chmod 700 "$DATA_DIR" "$ETC_DIR"
ENV_FILE="$ETC_DIR/asis.env"
if [ ! -f "$ENV_FILE" ]; then
  ( umask 077; printf '# Segredos do ASIS. Preencha com: asis-config\n' > "$ENV_FILE" )
fi
chmod 600 "$ENV_FILE"

# 6. Serviço: reinicia sozinho, com limites de memória e CPU para não disputar com os vizinhos
cat > "$UNIT_DIR/asis.service" <<UNIT
[Unit]
Description=ASIS (Agnaldo Santana Intelligent System) - assistente pessoal, so Telegram
After=network-online.target
Wants=network-online.target

[Service]
User=$SVC_USER
Group=$SVC_USER
WorkingDirectory=$APP_DIR/aasis
EnvironmentFile=$ENV_FILE
Environment=AASIS_DATA_DIR=$DATA_DIR
Environment=PYTHONUNBUFFERED=1
Environment=PYTHONDONTWRITEBYTECODE=1
ExecStart=$APP_DIR/venv/bin/python -m aasis.main --headless
Restart=always
RestartSec=15
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectKernelTunables=yes
ProtectControlGroups=yes
RestrictSUIDSGID=yes
ReadWritePaths=$DATA_DIR
MemoryMax=400M
CPUQuota=50%

[Install]
WantedBy=multi-user.target
UNIT

# 7. Comando de configuração: token com digitação oculta, grava em $ENV_FILE e liga o serviço
cat > "$BIN_DIR/asis-config" <<CFG
#!/usr/bin/env bash
# Configura (ou reconfigura) o ASIS: pergunta o token do bot sem mostrar na tela e (re)inicia o servico.
set -euo pipefail
[ "\$(id -u)" = 0 ] || { echo "Execute com sudo: sudo asis-config"; exit 1; }
cd "$APP_DIR/aasis"
AASIS_DATA_DIR="$DATA_DIR" "$APP_DIR/venv/bin/python" -m aasis.wizard --env-file "$ENV_FILE" --server || true
chmod 600 "$ENV_FILE"
if grep -q '^TELEGRAM_BOT_TOKEN=..' "$ENV_FILE" && grep -q '^TELEGRAM_CHAT_ID=..' "$ENV_FILE"; then
  systemctl enable asis >/dev/null 2>&1 || true
  systemctl restart asis
  sleep 3
  systemctl --no-pager --lines=0 status asis || true
  echo "[asis] Servico ligado. O bot deve mandar 'online' no seu Telegram."
else
  echo "[asis] Telegram ainda nao configurado: o servico NAO foi ligado. Rode asis-config de novo."
fi
CFG
chmod 755 "$BIN_DIR/asis-config"

run systemctl daemon-reload
if grep -q '^TELEGRAM_BOT_TOKEN=..' "$ENV_FILE" && grep -q '^TELEGRAM_CHAT_ID=..' "$ENV_FILE"; then
  run systemctl enable asis
  run systemctl restart asis
  say "Codigo atualizado e servico reiniciado."
else
  say "Instalado, ainda DESLIGADO. Falta o token do bot: rode  sudo asis-config"
fi
say "Nenhuma porta foi aberta e nenhum outro servico foi alterado."
say "Ver se esta de pe:  systemctl status asis    |  Registro:  journalctl -u asis -n 50"

"""Instalador do ASIS como serviço só-Telegram numa VPS compartilhada (deploy/vps/install-headless.sh), em modo simulado."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="script bash: só faz sentido em Linux")

SCRIPT = Path(__file__).resolve().parent.parent / "deploy" / "vps" / "install-headless.sh"
TOKEN = "123456789:AAH-token_secreto_0123456789abcdef"


def run(tmp, **extra):
    t = Path(tmp)
    env = {**os.environ, "ASIS_DRY_RUN": "1", "ASIS_APP_DIR": str(t / "opt"), "ASIS_DATA_DIR": str(t / "data"),
           "ASIS_ETC_DIR": str(t / "etc"), "ASIS_UNIT_DIR": str(t / "unit"), "ASIS_BIN_DIR": str(t / "bin"), **extra}
    r = subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True, env=env, timeout=30)
    return r, t


def test_syntax_and_executable():
    assert subprocess.run(["bash", "-n", str(SCRIPT)]).returncode == 0
    assert os.access(SCRIPT, os.X_OK)


def test_first_install_plan_order_and_stays_off_until_configured():
    with tempfile.TemporaryDirectory() as tmp:
        r, t = run(tmp)
        out = r.stdout
        assert r.returncode == 0, r.stderr
        idx = out.index
        assert idx("useradd --system") < idx("git clone") < idx("-m venv") < idx("pip install") < idx("systemctl daemon-reload")
        assert "--shell /usr/sbin/nologin" in out                                 # usuário de serviço sem login
        assert "requirements-cloud.txt" in out
        assert "systemctl restart asis" not in out and "systemctl enable asis" not in out   # sem token: fica desligado
        assert "sudo asis-config" in out and "Nenhuma porta foi aberta" in out


def test_never_touches_firewall_ports_or_other_services():
    with tempfile.TemporaryDirectory() as tmp:
        r, t = run(tmp)
        text = (r.stdout + SCRIPT.read_text(encoding="utf-8")).lower()
        code = "\n".join(l for l in SCRIPT.read_text(encoding="utf-8").splitlines() if not l.strip().startswith("#")).lower()
        for forbidden in ("ufw ", "iptables", "nft ", "firewall-cmd", "gcloud ", "docker ", "nginx", "caddy", "certbot",
                          "openbot", "saas", "aasis.main --serve", "0.0.0.0", "systemctl stop", "systemctl disable", "rm -rf"):
            assert forbidden not in code, forbidden
        assert "--headless" in text


def test_unit_is_hardened_and_headless():
    with tempfile.TemporaryDirectory() as tmp:
        _, t = run(tmp)
        unit = (t / "unit" / "asis.service").read_text(encoding="utf-8")
        for line in ("User=asis", "Group=asis", "-m aasis.main --headless", "Restart=always", "NoNewPrivileges=yes",
                     "ProtectSystem=strict", "ProtectHome=yes", "PrivateTmp=yes", f"ReadWritePaths={t / 'data'}",
                     "MemoryMax=400M", "CPUQuota=50%", f"EnvironmentFile={t / 'etc' / 'asis.env'}",
                     f"Environment=AASIS_DATA_DIR={t / 'data'}", "WantedBy=multi-user.target"):
            assert line in unit, line
        assert "User=root" not in unit and "ExecStartPre" not in unit


def test_secret_file_and_data_dir_are_private():
    with tempfile.TemporaryDirectory() as tmp:
        _, t = run(tmp)
        assert oct((t / "etc" / "asis.env").stat().st_mode & 0o777) == "0o600"
        assert oct((t / "etc").stat().st_mode & 0o777) == "0o700"
        assert oct((t / "data").stat().st_mode & 0o777) == "0o700"
        cfg = (t / "bin" / "asis-config")
        assert os.access(cfg, os.X_OK)
        body = cfg.read_text(encoding="utf-8")
        assert "aasis.wizard --env-file" in body and "--server" in body and "systemctl restart asis" in body
        assert subprocess.run(["bash", "-n", str(cfg)]).returncode == 0


def test_rerun_keeps_secrets_restarts_service_and_never_prints_the_token():
    with tempfile.TemporaryDirectory() as tmp:
        _, t = run(tmp)
        envf = t / "etc" / "asis.env"
        envf.write_text(f"TELEGRAM_BOT_TOKEN={TOKEN}\nTELEGRAM_CHAT_ID=777\n", encoding="utf-8")
        (t / "opt" / ".git").mkdir(parents=True)                                  # simula instalação já feita
        r, _ = run(tmp)
        assert r.returncode == 0, r.stderr
        assert envf.read_text(encoding="utf-8") == f"TELEGRAM_BOT_TOKEN={TOKEN}\nTELEGRAM_CHAT_ID=777\n"   # não sobrescreve
        assert TOKEN not in r.stdout and TOKEN not in r.stderr
        assert "pull --ff-only" in r.stdout and "git clone" not in r.stdout       # atualiza em vez de clonar de novo
        assert "systemctl enable asis" in r.stdout and "systemctl restart asis" in r.stdout
        assert oct(envf.stat().st_mode & 0o777) == "0o600"


def test_half_configured_does_not_start():
    with tempfile.TemporaryDirectory() as tmp:
        _, t = run(tmp)
        (t / "etc" / "asis.env").write_text(f"TELEGRAM_BOT_TOKEN={TOKEN}\n", encoding="utf-8")   # falta o chat_id
        r, _ = run(tmp)
        assert "systemctl restart asis" not in r.stdout and "DESLIGADO" in r.stdout

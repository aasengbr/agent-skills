"""Ponta a ponta do modo --headless (servidor só com Telegram): processo real, Telegram FALSO, nenhuma IA.
Prova: sobe sem painel e SEM NENHUMA PORTA ABERTA, recusa subir sem Telegram, cadastra por comando, avisa a dose.
Uso: python tests/e2e_headless.py   (leva ~2 min)"""
import datetime as dt
import os
import subprocess
import sys
import tempfile
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo

import psutil
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_serve as base  # noqa: E402
from e2e_telegram import OWNER, ST, TOKEN, FakeTelegram, buttons, db, inject, wait  # noqa: E402

NO_KEYS = {k: "" for k in ("ANTHROPIC_API_KEY", "DEEPSEEK_API_KEY", "MOONSHOT_API_KEY", "ZAI_API_KEY", "NVIDIA_API_KEY",
                           "OPENROUTER_API_KEY", "NVIDIA_MODEL", "OPENROUTER_MODEL", "OLLAMA_MODEL", "AASIS_HUD_CODE",
                           "AASIS_ALLOWED_HOSTS", "HEALTHCHECK_URL")}
ok, bad = 0, []


def check(name, cond, detail=""):
    global ok
    print(("  OK   " if cond else "  FALHA") + f" {name}" + (f"  [{detail}]" if detail and not cond else ""))
    ok += bool(cond)
    if not cond:
        bad.append(name)


def listening(pid):
    out = []
    for p in [psutil.Process(pid)] + psutil.Process(pid).children(recursive=True):
        try:
            out += [c for c in p.net_connections(kind="inet") if c.status == psutil.CONN_LISTEN]
        except (psutil.Error, AttributeError):
            out += [c for c in p.connections(kind="inet") if c.status == psutil.CONN_LISTEN]
    return out


def main():
    tgs = ThreadingHTTPServer(("127.0.0.1", 0), FakeTelegram)
    threading.Thread(target=tgs.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory() as tmp:
        data = Path(tmp) / "data"
        data.mkdir()
        c = yaml.safe_load((base.ROOT / "config.yaml").read_text(encoding="utf-8"))
        c["meds"] = {"resend_s": 20, "missed_after_min": 180, "max_attempts": 6, "low_stock_days": 1}
        (Path(tmp) / "h.yaml").write_text(yaml.safe_dump(c, allow_unicode=True), encoding="utf-8")
        env = {**os.environ, **NO_KEYS, "AASIS_CONFIG": str(Path(tmp) / "h.yaml"), "AASIS_DATA_DIR": str(data)}
        cmd = [sys.executable, "-m", "aasis.main", "--headless"]

        print("1) Recusa subir sem Telegram e com opções de painel")
        r = subprocess.run(cmd, cwd=base.ROOT, env={**env, "TELEGRAM_BOT_TOKEN": "", "TELEGRAM_CHAT_ID": ""},
                           capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        check("sem Telegram: sai com erro claro", r.returncode != 0 and "TELEGRAM_BOT_TOKEN" in (r.stderr + r.stdout), r.stderr[-200:])
        r = subprocess.run(cmd + ["--hud"], cwd=base.ROOT, env=env, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        check("--headless com --hud é recusado", r.returncode != 0 and "não abre painel" in (r.stderr + r.stdout), r.stderr[-200:])

        print("2) Sobe só com Telegram, sem terminal")
        env.update({"TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_CHAT_ID": str(OWNER),
                    "TELEGRAM_API_BASE": f"http://127.0.0.1:{tgs.server_address[1]}"})
        log = open(Path(tmp) / "h.log", "w")
        proc = subprocess.Popen(cmd, cwd=base.ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        try:
            check("avisou 'online' ao dono", bool(wait(lambda m: "online" in m["text"] and m["chat_id"] == OWNER, 20)))
            time.sleep(2)
            check("processo segue de pé sem terminal (stdin fechado)", proc.poll() is None)
            ls = listening(proc.pid)
            check("NENHUMA porta aberta (nem local)", ls == [], [f"{c.laddr.ip}:{c.laddr.port}" for c in ls])

            print("3) Comando sem IA, com confirmação, e dose no horário (até ~90 s)")
            inject("/ajuda")
            check("/ajuda responde", bool(wait(lambda m: "/remedio" in m["text"] and "não usam IA" in m["text"], 10)))
            nxt = (dt.datetime.now(ZoneInfo("America/Sao_Paulo")) + dt.timedelta(minutes=1)).strftime("%H:%M")
            inject(f"/remedio Losartana 50mg {nxt} estoque=5")
            conf = wait(lambda m: "Cadastrar este remédio?" in m["text"], 15)
            check("pediu confirmação", bool(conf))
            inject(cb=next(b for b in buttons(conf) if b.startswith("c:y:")), mid=conf["message_id"], msg_text=conf["text"])
            check("cadastrou", bool(wait(lambda m: "✅ Cadastrado" in m["text"], 15)) and db(data, "SELECT name FROM meds") == [("Losartana",)])
            dose = wait(lambda m: "Hora do remédio" in m["text"] and "Losartana 50mg" in m["text"], 100)
            check("aviso da dose chegou com botões", bool(dose) and any(b.startswith("d:t:") for b in buttons(dose)))
            if dose:
                inject(cb=next(b for b in buttons(dose) if b.startswith("d:t:")), mid=dose["message_id"], msg_text=dose["text"])
                time.sleep(3)
                check("botão Tomei baixou o estoque (5 -> 4)", db(data, "SELECT stock FROM meds")[0][0] == 4)

            print("4) Conversa sem IA, backup e registro")
            inject("bom dia")
            check("conversa sem provedor responde com aviso (não trava)",
                  bool(wait(lambda m: m["chat_id"] == OWNER and ("provedor" in m["text"].lower() or "chave" in m["text"].lower()
                                                                  or "indispon" in m["text"].lower() or "falha" in m["text"].lower()), 20)))
            check("um backup do dia (não dois)", len(list((data / "backups").glob("aasis-*.db"))) == 1, list((data / "backups").glob("*")))
            check("continua sem porta aberta", listening(proc.pid) == [])
        finally:
            proc.terminate()
            try:
                proc.wait(5)
            except subprocess.TimeoutExpired:
                proc.kill()
            log.close()
        text = (Path(tmp) / "h.log").read_text()
        check("sem Traceback no log", "Traceback" not in text, text[-300:])
        check("log não guarda nome, dose, conversa nem token", all(x not in text for x in ("Losartana", "50mg", "bom dia", TOKEN)), text[-200:])
    print(f"\n{ok} verificações ok, {len(bad)} falharam" + (": " + "; ".join(bad) if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

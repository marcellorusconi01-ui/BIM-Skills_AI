"""Query the local Codex app-server skills/list. No model request."""
import json
import os
import subprocess
import shutil
import threading
from pathlib import Path
from installa import NAMES


def call(method, params, n):
    proc.stdin.write(json.dumps(dict(id=n,method=method,params=params))+"\n")
    proc.stdin.flush()
    for line in proc.stdout:
        msg = json.loads(line)
        if msg.get("id") == n:
            if "error" in msg:
                raise RuntimeError(msg["error"])
            return msg["result"]
    raise RuntimeError("app-server terminato")


if __name__ == "__main__":
    proc = subprocess.Popen([shutil.which("codex"),"app-server"], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
    timer = threading.Timer(45, proc.terminate)
    timer.start()
    try:
        call("initialize",dict(clientInfo=dict(name="bim_check",version="1")),1)
        proc.stdin.write('{"method":"initialized"}\n')
        rows = call("skills/list",dict(cwds=[os.getcwd()],forceReload=True),2)["data"]
        for row in rows:
            found = [s for s in row["skills"] if s["name"] in NAMES]
            for s in found:
                print(s["name"],s.get("scope"),s.get("enabled"),s.get("path"))
            if len(found)!=3 or {s["name"] for s in found}!=set(NAMES) or not all(
                s.get("enabled") and s.get("scope")=="user" and
                Path(s["path"]).resolve()==(Path.home()/".agents"/"skills"/s["name"]/"SKILL.md").resolve()
                for s in found):
                raise SystemExit("Catalogo inatteso")
        if not rows:
            raise SystemExit("Catalogo vuoto")
    finally:
        timer.cancel()
        proc.terminate()
        proc.wait(timeout=10)

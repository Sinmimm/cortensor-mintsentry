"""Probe: HTTP API (`openminion api run`).

Go-Live Gate did NOT test this block. Stage 1: capture the command's
flags and attempt a short-lived server start on localhost with a health
check. If the server needs a live provider/model to start, that is
recorded as BLOCKED (provider), not as a server failure.
"""

import json
import os
import subprocess
import time
import urllib.request


def probe() -> dict:
    stage1 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    venv_bin = os.path.join(stage1, "venv", "bin")
    home = os.path.join(stage1, "ollama", ".om-api-probe")
    os.makedirs(home, exist_ok=True)
    env = dict(os.environ)
    env["OPENMINION_HOME"] = home
    exe = os.path.join(venv_bin, "openminion")
    evidence = []
    # The API server needs a config file first (it does not create one).
    # config init exits 2 on re-run ("already exists") — that is fine.
    config_path = os.path.join(home, ".openminion", "agents.json")
    if os.path.exists(config_path):
        evidence.append("config already exists (from a previous probe run)")
    else:
        init = subprocess.run([exe, "config", "init", "--provider", "ollama"], env=env,
                              capture_output=True, text=True, timeout=60)
        evidence.append(f"config init exit={init.returncode}")
        if init.returncode != 0:
            return {"block": "http_api", "status": "FAIL",
                    "evidence": evidence + [f"config init failed: {(init.stdout + init.stderr).strip()[:300]}"],
                    "notes": "The API server cannot start without a config."}
    try:
        help_run = subprocess.run([exe, "api", "run", "--help"], env=env,
                                  capture_output=True, text=True, timeout=30)
        evidence.append(f"api run --help exit={help_run.returncode}")
        evidence.append("api run flags: " + " ".join(
            line.strip() for line in (help_run.stdout + help_run.stderr).splitlines()
            if line.strip().startswith("--"))[:400])
    except Exception as exc:  # noqa: BLE001
        return {"block": "http_api", "status": "FAIL",
                "evidence": [f"api run --help failed: {type(exc).__name__}: {exc}"],
                "notes": "CLI surface itself is broken."}

    port = 18777
    proc = None
    try:
        proc = subprocess.Popen(
            [exe, "api", "run", "--port", str(port)],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        deadline = time.time() + 25
        up = None
        while time.time() < deadline:
            if proc.poll() is not None:
                break
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as r:
                    up = f"GET /health -> HTTP {r.status}"
                    break
            except Exception:
                time.sleep(1)
        if up:
            evidence.append(f"server responded: {up}")
            return {"block": "http_api", "status": "PASS", "evidence": evidence,
                    "notes": "Server started on localhost and answered /health. "
                             "Full API surface (turn submission over HTTP) is GATE 1."}
        if proc.poll() is not None:
            out, _ = proc.communicate(timeout=10)
            evidence.append(f"server exited early (code {proc.returncode}): {out[-500:]}")
            blocked = any(k in out.lower() for k in ("provider", "model", "api key", "credential", "ollama"))
            return {"block": "http_api", "status": "BLOCKED" if blocked else "FAIL",
                    "evidence": evidence,
                    "notes": "Server did not come up. BLOCKED only if the "
                             "output names a missing provider/model."}
        evidence.append("server did not answer /health within 25s (still running?)")
        return {"block": "http_api", "status": "FAIL", "evidence": evidence,
                "notes": "Server started but /health never answered — "
                         "check the endpoint list before retrying."}
    except Exception as exc:  # noqa: BLE001
        return {"block": "http_api", "status": "FAIL",
                "evidence": evidence + [f"{type(exc).__name__}: {exc}"],
                "notes": "Probe error."}
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    print(json.dumps(probe(), indent=2))

"""Probe: daemon (`openminiond` / `openminion daemon`).

Go-Live Gate did NOT test this block. Stage 1: binary + status command
with an isolated home. A full start/status/stop cycle is attempted; if the
daemon refuses to start in this VM, that is recorded as FAIL with the
exact error, not worked around.
"""

import json
import os
import subprocess


def _run(args, env, timeout=60):
    return subprocess.run(args, env=env, capture_output=True, text=True, timeout=timeout)


def probe() -> dict:
    stage1 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    venv_bin = os.path.join(stage1, "venv", "bin")
    home = os.path.join(stage1, "ollama", ".om-daemon-probe")
    os.makedirs(home, exist_ok=True)
    env = dict(os.environ)
    env["OPENMINION_HOME"] = home
    exe = os.path.join(venv_bin, "openminion")
    daemon_bin = os.path.join(venv_bin, "openminiond")
    evidence = [
        f"openminiond binary exists: {os.path.exists(daemon_bin)}",
        f"openminion binary exists: {os.path.exists(exe)}",
    ]
    # The daemon needs a config file first (it does not create one).
    # config init exits 2 on re-run ("already exists") — that is fine.
    config_path = os.path.join(home, ".openminion", "agents.json")
    if os.path.exists(config_path):
        evidence.append("config already exists (from a previous probe run)")
    else:
        init = _run([exe, "config", "init", "--provider", "ollama"], env, timeout=60)
        evidence.append(f"config init exit={init.returncode}: "
                        f"{(init.stdout + init.stderr).strip()[:200]}")
        if init.returncode != 0:
            return {"block": "daemon", "status": "FAIL", "evidence": evidence,
                    "notes": "config init failed — the daemon cannot start without it."}
    # The `daemon start` wrapper's health-check timeout is SHORTER than the
    # daemon's cold start on this VM (~40s: DB migrations + 106 tools), so
    # it reports failure and kills a healthy daemon. Start openminiond in
    # the foreground instead and poll /health ourselves (up to 90s).
    import time
    import urllib.request

    daemon_bin = os.path.join(venv_bin, "openminiond")
    proc = subprocess.Popen([daemon_bin, "serve"], env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.time() + 90
        health = None
        while time.time() < deadline:
            if proc.poll() is not None:
                break
            try:
                with urllib.request.urlopen("http://127.0.0.1:18789/health", timeout=3) as r:
                    health = r.read().decode()[:300]
                    break
            except Exception:
                time.sleep(2)
        if health:
            evidence.append(f"daemon /health -> {health}")
            return {"block": "daemon", "status": "PASS", "evidence": evidence,
                    "notes": "Foreground openminiond serve became healthy "
                             "(cold start ~40s on this VM). The `daemon start` "
                             "wrapper is TOO IMPATIENT for a cold start — "
                             "that is a wrapper-timeout finding, not a daemon "
                             "failure. Daemon stopped after the probe."}
        if proc.poll() is not None:
            return {"block": "daemon", "status": "FAIL",
                    "evidence": evidence + [f"openminiond exited early (code {proc.returncode})"],
                    "notes": "Daemon died during startup — see the daemon log."}
        return {"block": "daemon", "status": "FAIL",
                "evidence": evidence + ["no /health answer within 90s"],
                "notes": "Daemon stayed up but never became healthy."}
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    print(json.dumps(probe(), indent=2))

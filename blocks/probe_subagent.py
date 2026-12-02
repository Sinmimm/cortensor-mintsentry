"""Probe: `subagent` — can a parent Agent spawn a Fetcher subagent?

Go-Live Gate did NOT test this block. MintSentry's Fetcher is a subagent
of the coordinator (plan §6.1).
"""

import json


def probe() -> dict:
    import os
    import subprocess

    from openminion import Agent, subagent

    # subagent() resolves the parent's config, so the probe needs an
    # isolated home with a config file first (plain Agent() is lazy and
    # does not touch the config — that is why the handoff probe passed
    # without one).
    stage1 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    home = os.path.join(stage1, "ollama", ".om-subagent-probe")
    os.makedirs(home, exist_ok=True)
    env = dict(os.environ)
    env["OPENMINION_HOME"] = home
    os.environ["OPENMINION_HOME"] = home
    exe = os.path.join(stage1, "venv", "bin", "openminion")
    config_path = os.path.join(home, ".openminion", "agents.json")
    evidence = []
    if os.path.exists(config_path):
        evidence.append("config already exists (from a previous probe run)")
    else:
        init = subprocess.run([exe, "config", "init", "--provider", "ollama"],
                              env=env, capture_output=True, text=True, timeout=60)
        evidence.append(f"config init exit={init.returncode}")
        if init.returncode != 0:
            return {"block": "subagent", "status": "FAIL", "evidence": evidence,
                    "notes": "config init failed — subagent() cannot resolve the parent."}

    parent = Agent(instructions="coordinator", name="probe-parent")
    child = subagent(
        parent,
        instructions="fetch facts",
        tools=[],
        name="probe-fetcher",
        timeout_seconds=120,
    )
    evidence += [
        f"parent agent constructed: name={parent.name}",
        f"subagent constructed: type={type(child).__name__} name={getattr(child, 'name', None)}",
        f"subagent is an Agent: {isinstance(child, Agent)}",
        f"timeout_seconds accepted: 120",
    ]
    return {"block": "subagent", "status": "PASS", "evidence": evidence,
            "notes": "Construction only (no model run). A live run of the "
                     "subagent is exercised in GATE 1 with the ollama provider."}


if __name__ == "__main__":
    print(json.dumps(probe(), indent=2))

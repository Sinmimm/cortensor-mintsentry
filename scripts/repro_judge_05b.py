"""Reproduce the exact Judge request the SDK sends, via direct ollama API.

Purpose: see what qwen2.5:0.5b actually outputs for the Judge prompt —
is the JSON valid? how many tokens? does num_predict 300 truncate it?
This bypasses the SDK so the model's raw behavior is visible.
"""

import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests

from mintsentry.agents import JUDGE_INSTRUCTIONS
from mintsentry.facts import load_facts
from mintsentry.models import AuditVerdict

STAGE1 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main() -> int:
    facts = load_facts(os.path.join(STAGE1, "fixtures", "wbnb.json"))
    schema = AuditVerdict.model_json_schema()
    message = (
        "Audit the BSC contract in the facts below and return an AuditVerdict.\n\n"
        "Keep the output SHORT: at most 3 reasons, at most 2 evidence URLs "
        "(the Sourcify URL and the explorer URL only), "
        "at most 2 next steps, one line each. Do not repeat the facts back.\n\n"
        "Output schema (return JSON matching this schema):\n"
        f"{json.dumps(schema, indent=1)}\n\n"
        "facts.json:\n"
        f"{json.dumps(facts, indent=1)}"
    )
    payload = {
        "model": "qwen2.5:0.5b",
        "messages": [
            {"role": "system", "content": JUDGE_INSTRUCTIONS},
            {"role": "user", "content": message},
        ],
        "format": schema,
        "stream": False,
        "options": {"temperature": 0.2, "num_predict": 300},
    }
    started = time.time()
    resp = requests.post(
        "http://127.0.0.1:11434/api/chat", json=payload, timeout=1200
    )
    elapsed = time.time() - started
    data = resp.json()
    content = data.get("message", {}).get("content", "")
    out_path = os.path.join(STAGE1, "runs", "judge-repro-05b-output.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "elapsed_seconds": round(elapsed, 1),
                "eval_count": data.get("eval_count"),
                "eval_duration_s": (data.get("eval_duration") or 0) / 1e9,
                "prompt_eval_count": data.get("prompt_eval_count"),
                "done_reason": data.get("done_reason"),
                "content": content,
            },
            fh,
            indent=2,
        )
    print(f"elapsed: {elapsed:.1f}s")
    print(f"eval_count (output tokens): {data.get('eval_count')}")
    print(f"prompt_eval_count (input tokens): {data.get('prompt_eval_count')}")
    print(f"done_reason: {data.get('done_reason')}")
    print("--- raw content ---")
    print(content)
    try:
        parsed = json.loads(content)
        print("--- parsed OK ---")
        print(f"verdict={parsed.get('verdict')} score={parsed.get('score')}")
    except ValueError as exc:
        print(f"--- JSON INVALID: {exc} ---")
    print(f"saved to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

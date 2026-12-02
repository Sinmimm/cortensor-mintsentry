"""Probe: tool policy — @tool(min_scope=..., dangerous=True).

Go-Live Gate finding #1 was "tool policy is READ_ONLY unless declared
otherwise". This probe re-verifies that in 0.1.24 and records what the
Publisher's dangerous write tool actually carries, so the approval story
rests on observed SDK behaviour, not on the docs.
"""

import json


def probe() -> dict:
    from openminion import tool

    @tool(name="probe_read", description="read-only probe",
          min_scope="READ_ONLY", dangerous=False, idempotent=True)
    def probe_read(x: str) -> str:
        return x

    @tool(name="probe_write", description="dangerous write probe",
          min_scope="WRITE_SAFE", dangerous=True, idempotent=False)
    def probe_write(x: str) -> str:
        return x

    def _attrs(t):
        # The @tool decorator returns the plain function; the declaration
        # lives on .tool_decl (a ToolDecl). That is the observed 0.1.24 API.
        decl = getattr(t, "tool_decl", None)
        if decl is None:
            return {}
        return {k: getattr(decl, k, None) for k in
                ("name", "dangerous", "min_scope", "idempotent", "description", "tags")}

    read_attrs = _attrs(probe_read)
    write_attrs = _attrs(probe_write)
    evidence = [
        f"read-only tool attrs: {read_attrs}",
        f"dangerous tool attrs: {write_attrs}",
        f"dangerous flag distinguishes the two: "
        f"{write_attrs.get('dangerous') is True and read_attrs.get('dangerous') is False}",
    ]
    status = "PASS" if write_attrs.get("dangerous") is True else "FAIL"
    return {"block": "tool_policy", "status": status, "evidence": evidence,
            "notes": "The dangerous flag is carried on the tool object. "
                     "Whether the runtime actually PROMPTS before running it "
                     "is verified live in GATE 1 (approval_callback path). "
                     "If the flag is not visible here, the probe reports FAIL "
                     "and the Publisher must not be trusted on this alone."}


if __name__ == "__main__":
    print(json.dumps(probe(), indent=2))

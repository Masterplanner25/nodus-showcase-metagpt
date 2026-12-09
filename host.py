"""
host.py — embedding harness for metagpt_flow.nd.

Registers the five roles as NATIVE Nodus agents (register_agent), each with a
deterministic mock-LLM "Action" so the demo runs with no API key. The Nodus flow
owns the orchestration (round-loop, message board, concurrent review fan-out);
the host owns the role Actions — the same split MetaGPT draws between
Team/Environment (orchestration) and Roles' Actions (the model work).

Run:
    pip install -r requirements.txt
    python host.py

Env knobs:
    METAGPT_IDEA   = the product idea (default: a CLI expense tracker)
    METAGPT_MOCK=1 = force the deterministic mock (ignore any provider key)
"""

import os
import sys

from nodus.runtime.embedding import NodusRuntime
from nodus.services.agent_runtime import register_agent, unregister_agent

HERE = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(HERE, "output")
IDEA = os.environ.get("METAGPT_IDEA", "A command-line expense tracker.")


# ---------------------------------------------------------------------------
# Role Actions — mock LLM. Each returns {"role", "content"}; content references
# its input so the data flow (idea -> PRD -> design -> code) is visible.
# ---------------------------------------------------------------------------
def product_manager(payload: dict) -> dict:
    idea = payload.get("idea", "")
    return {"role": "ProductManager", "content": (
        f"PRD for: {idea}\n- Goal: ship an MVP\n"
        "- User stories: add item, list items, total\n- Success: runs from CLI"
    )}


def architect(payload: dict) -> dict:
    return {"role": "Architect", "content": (
        "DESIGN\n- main.py: CLI entrypoint (argparse)\n"
        "- store.py: in-memory list + total()\n- data flow: CLI -> store -> stdout"
    )}


def engineer(payload: dict) -> dict:
    return {"role": "Engineer", "content": (
        "```python\nitems = []\n\n"
        "def add(name, amount):\n    items.append((name, float(amount)))\n\n"
        "def total():\n    return sum(a for _, a in items)\n\n"
        "if __name__ == '__main__':\n    add('coffee', 4.5)\n    print('total', total())\n```"
    )}


def qa(payload: dict) -> dict:
    return {"role": "QA", "content": "QA: total() summed correctly; add tests for empty + negative amounts."}


def security(payload: dict) -> dict:
    return {"role": "Security", "content": "SECURITY: no secrets in code; validate/parse amount before float()."}


ROLES = {
    "ProductManager": product_manager,
    "Architect": architect,
    "Engineer": engineer,
    "QA": qa,
    "Security": security,
}

# Real role Actions (nodus-llm) — used when a provider is configured; else the
# mock handlers above. Each role gets a role-specific system prompt.
ROLE_SYSTEM = {
    "ProductManager": "You are a product manager. Produce a concise PRD (goal, user stories, success criteria).",
    "Architect": "You are a software architect. Produce a short module design and data flow.",
    "Engineer": "You are an engineer. Output runnable code for the design in ONE fenced ```code block.",
    "QA": "You are QA. Review the code; list concrete test gaps in 1-2 sentences.",
    "Security": "You are application security. Review the code for input/secret risks in 1-2 sentences.",
}


def make_role(name, chat):
    def handler(payload):
        user = f"idea: {payload.get('idea','')}\nincoming:\n{payload.get('incoming','')}"
        return {"role": name, "content": chat(ROLE_SYSTEM[name], user)}
    return handler


# ---------------------------------------------------------------------------
# Host helpers the flow calls.
# ---------------------------------------------------------------------------
def headline(content: str) -> str:
    lines = [ln for ln in content.strip().splitlines() if ln.strip() and not ln.strip().startswith("```")]
    first = lines[0] if lines else ""
    return (first[:70] + "…") if len(first) > 70 else first


def write_artifact(workdir: str, role: str, content: str) -> int:
    os.makedirs(workdir, exist_ok=True)
    name = "main.py" if role == "Engineer" else f"{role}.md"
    body = content
    if role == "Engineer" and "```" in content:
        body = content.split("```", 2)[1].split("\n", 1)[1].rsplit("```", 1)[0]
    with open(os.path.join(workdir, name), "w", encoding="utf-8") as fh:
        fh.write(body)
    return 1


def main() -> int:
    import llm_provider
    chat, label = (None, None) if os.environ.get("METAGPT_MOCK") == "1" else llm_provider.get_chat()
    print(f"[mode] {'REAL ' + label if chat else 'MOCK (no API key)'}")

    for name, mock_handler in ROLES.items():
        handler = make_role(name, chat) if chat else mock_handler
        register_agent(name, handler, description=f"{name} role")

    rt = NodusRuntime(timeout_ms=None, max_steps=None, allowed_paths=[OUTPUT_DIR])
    rt.register_function("company_idea", lambda: IDEA, arity=0)
    rt.register_function("workdir", lambda: OUTPUT_DIR, arity=0)
    rt.register_function("headline", headline, arity=1)
    rt.register_function("write_artifact", write_artifact, arity=3)

    try:
        result = rt.run_file(os.path.join(HERE, "metagpt_flow.nd"))
    finally:
        rt.shutdown()
        for name in ROLES:
            unregister_agent(name)

    sys.stdout.write(result.get("stdout", ""))
    if result.get("stderr"):
        sys.stderr.write(result["stderr"])
    # The flow runs in a spawned coroutine, and a failure there leaves `ok` true.
    if not result.get("ok", False) or result.get("spawned_errors"):
        errors = [result["error"]] if result.get("error") else result.get("spawned_errors", [])
        print("FLOW ERROR:", "; ".join(e["message"] for e in errors), file=sys.stderr)
        return 1
    print(f"\nOK. Artifacts in: {OUTPUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

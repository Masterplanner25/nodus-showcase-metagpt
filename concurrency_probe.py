"""
concurrency_probe.py — does the review fan-out actually run concurrently?

With an instant mock you can't tell overlap from serial, so this gives the two
reviewers real latency and measures. It runs the flow twice: as written, with
`agent_call_async`, and with that swapped for the synchronous `agent_call`, which
holds Nodus's single scheduler thread until the model answers.

    python concurrency_probe.py
"""

import os
import time

from nodus.runtime.embedding import NodusRuntime
from nodus.services.agent_runtime import register_agent, unregister_agent

import host

HERE = os.path.dirname(os.path.abspath(__file__))
LATENCY = 0.6      # seconds each reviewer takes


def run_flow(source: str, reviewers: dict) -> dict:
    """Run the flow with these reviewers in place of the host's."""
    roles = {**host.ROLES, **reviewers}
    for name, handler in roles.items():
        register_agent(name, handler, description=name)
    rt = NodusRuntime(timeout_ms=None, max_steps=None, allowed_paths=[host.OUTPUT_DIR])
    rt.register_function("company_idea", lambda: "A CLI expense tracker.", arity=0)
    rt.register_function("workdir", lambda: host.OUTPUT_DIR, arity=0)
    rt.register_function("headline", host.headline, arity=1)
    rt.register_function("write_artifact", host.write_artifact, arity=3)
    try:
        return rt.run_source(source)
    finally:
        rt.shutdown()
        for name in roles:
            unregister_agent(name)


def sources() -> dict:
    """The flow as written, and the same flow with the synchronous call."""
    with open(os.path.join(HERE, "metagpt_flow.nd"), encoding="utf-8") as fh:
        flow = fh.read()
    if flow.count("agent_call_async(who") != 1:
        raise RuntimeError("metagpt_flow.nd no longer calls agent_call_async(who ...) once")
    return {"agent_call_async": flow, "agent_call": flow.replace("agent_call_async(who", "agent_call(who")}


def measure(source: str) -> float:
    """How long both reviews took, start of the first to end of the last."""
    spans = []

    def reviewer(name):
        def handler(payload):
            start = time.perf_counter()
            time.sleep(LATENCY)
            spans.append((start, time.perf_counter()))
            return {"role": name, "content": f"{name}: reviewed"}
        return handler

    result = run_flow(source, {n: reviewer(n) for n in ("QA", "Security")})
    if not result["ok"] or result.get("spawned_errors") or len(spans) != 2:
        raise RuntimeError(f"the flow failed: {result.get('error') or result.get('spawned_errors')}")
    return max(e for _, e in spans) - min(s for s, _ in spans)


def main() -> int:
    print(f"Two reviewers, {LATENCY}s each: concurrent ~{LATENCY:.1f}s, serial ~{2 * LATENCY:.1f}s")
    for call, source in sources().items():
        span = measure(source)
        verdict = "CONCURRENT" if span < 1.5 * LATENCY else "SERIAL"
        note = "  (the flow as written)" if call == "agent_call_async" else ""
        print(f"  {call:17} {span:.2f}s  {verdict}{note}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

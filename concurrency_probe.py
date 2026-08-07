"""
concurrency_probe.py — does the "concurrent review fan-out" actually run concurrently?

The showcase fans QA + Security out with `spawn(coroutine(...))` + a fan-in channel.
With an instant mock you can't tell overlap from serial, so this gives the reviewers
real latency and measures.

Finding: Nodus's scheduler is single-threaded cooperative, and `agent_call` is
synchronous with no async variant ([#294]), so a blocking handler holds the scheduler
thread until it returns. The spawn+channel fan-out therefore gives the *structure* of
concurrency but the reviews run **serially**. Real overlap in Nodus today needs an
async transport (`subprocess.run_async` / `http.post_async`), shown as the contrast.

`metagpt_flow.nd` is unchanged.

    PYTHONPATH="C:/dev/Coding Language/src" python concurrency_probe.py

[#294]: https://github.com/Masterplanner25/Nodus/issues/294
"""

import os
import sys
import time

sys.path.insert(0, "C:/dev/Coding Language/src")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from nodus.runtime.embedding import NodusRuntime  # noqa: E402
from nodus.services.agent_runtime import register_agent, unregister_agent  # noqa: E402
import host as mg  # noqa: E402

OUT = os.path.join(HERE, "output")
AGENT_SLEEP = 0.6      # per-reviewer latency for the agent_call path
SUBP_SLEEP = 1.5       # per-job latency for the async-subprocess path (dominates startup)


def probe_agent_call() -> None:
    """The real flow, with agent_call reviewers that each block AGENT_SLEEP seconds."""
    timeline: list = []

    def sleepy(name):
        def handler(payload):
            timeline.append((name, "start", time.perf_counter()))
            time.sleep(AGENT_SLEEP)
            timeline.append((name, "end", time.perf_counter()))
            return {"role": name, "content": f"{name}: reviewed"}
        return handler

    roles = {
        "ProductManager": mg.product_manager, "Architect": mg.architect,
        "Engineer": mg.engineer, "QA": sleepy("QA"), "Security": sleepy("Security"),
    }
    for n, h in roles.items():
        register_agent(n, h, description=n)

    rt = NodusRuntime(timeout_ms=None, max_steps=None, allowed_paths=[OUT])
    rt.register_function("company_idea", lambda: "A CLI expense tracker.", arity=0)
    rt.register_function("workdir", lambda: OUT, arity=0)
    rt.register_function("headline", mg.headline, arity=1)
    rt.register_function("write_artifact", mg.write_artifact, arity=3)
    rt.run_file(os.path.join(HERE, "metagpt_flow.nd"))
    rt.shutdown()
    for n in roles:
        unregister_agent(n)

    s = {n: t for (n, k, t) in timeline if k == "start"}
    e = {n: t for (n, k, t) in timeline if k == "end"}
    overlap = max(0.0, min(e["QA"], e["Security"]) - max(s["QA"], s["Security"]))
    span = max(e.values()) - min(s.values())
    base = min(s.values())
    print(f"  QA:       {s['QA']-base:.2f} -> {e['QA']-base:.2f}s")
    print(f"  Security: {s['Security']-base:.2f} -> {e['Security']-base:.2f}s")
    print(f"  review-phase span={span:.2f}s  overlap={overlap:.2f}s  "
          f"(concurrent~{AGENT_SLEEP:.2f}s, serial~{2*AGENT_SLEEP:.2f}s)")
    print(f"  VERDICT: {'CONCURRENT' if overlap > AGENT_SLEEP*0.5 else 'SERIAL - agent_call holds the scheduler thread (#294)'}")


ASYNC_SRC = f'''import "std:subprocess" as subprocess
let job = coroutine(fn() {{
    let outs = channel(2i)
    let i = 0i
    while (i < 2i) {{
        spawn(coroutine(fn() {{
            let r = subprocess.run_async(["python", "-c", "import time; time.sleep({SUBP_SLEEP}); print(1)"], {{}})
            send(outs, r.exit_code)
        }}))
        i = i + 1i
    }}
    let got = 0i
    while (got < 2i) {{ recv(outs); got = got + 1i }}
    close(outs)
}})
spawn(job)
run_loop()
'''


def probe_async_transport() -> None:
    """Same spawn+fan-in shape, but the blocking work is an ASYNC subprocess."""
    rt = NodusRuntime(timeout_ms=None, max_steps=None, allow_subprocess=True)
    t0 = time.perf_counter()
    r = rt.run_source(ASYNC_SRC)
    dt = time.perf_counter() - t0
    rt.shutdown()
    ok = r.get("ok")
    print(f"  2 x subprocess.run_async({SUBP_SLEEP}s): wall-clock={dt:.2f}s  "
          f"(concurrent~{SUBP_SLEEP:.2f}s, serial~{2*SUBP_SLEEP:.2f}s)  ok={ok}")
    print(f"  VERDICT: {'OVERLAPS - thread+channel async path yields (EMBED-004)' if dt < SUBP_SLEEP*1.6 else 'serial'}")


def main() -> int:
    print("=" * 72)
    print("A. agent_call fan-out (what metagpt_flow.nd's review uses)")
    print("=" * 72)
    probe_agent_call()
    print()
    print("=" * 72)
    print("B. async-transport fan-out (subprocess.run_async) - real overlap path")
    print("=" * 72)
    probe_async_transport()
    print()
    print("=" * 72)
    print("Bottom line: `spawn` + a fan-in channel express concurrency STRUCTURE, but")
    print("native `agent_call` is synchronous (no async variant, #294), so on the single-")
    print("threaded cooperative scheduler the reviews SERIALIZE. Genuine overlap today")
    print("requires routing the model call through an async transport (subprocess.run_async")
    print("or http.post_async) - or workflow-step workers with a host dispatcher. See EVALUATION.md.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# Evaluation: is the "concurrent review fan-out" actually concurrent?

The showcase fans QA + Security out with `spawn(coroutine(...))` + a fan-in channel
and originally claimed they "genuinely run concurrently on the scheduler." With an
instant mock you can't tell overlap from serial — so this measures with real latency.

**Finding: the review agents run SERIALLY, not concurrently.** The `spawn` + fan-in
channel give the *structure* of concurrency, but native `agent_call` is synchronous
and Nodus's scheduler is single-threaded cooperative, so a blocking handler holds the
scheduler thread until it returns. This is a known, tracked limitation
([Nodus #294](https://github.com/Masterplanner25/Nodus/issues/294)).

Run the measurement:

```powershell
PYTHONPATH="C:/dev/Coding Language/src" "C:/dev/Coding Language/.venv/Scripts/python.exe" concurrency_probe.py
```

```
A. agent_call fan-out (what metagpt_flow.nd's review uses)
  QA:       0.00 -> 0.60s
  Security: 0.60 -> 1.20s
  review-phase span=1.20s  overlap=0.00s  (concurrent~0.60s, serial~1.20s)
  VERDICT: SERIAL - agent_call holds the scheduler thread (#294)

B. async-transport fan-out (subprocess.run_async) - real overlap path
  2 x subprocess.run_async(1.5s): wall-clock=1.67s  (concurrent~1.50s, serial~3.00s)
  VERDICT: OVERLAPS - thread+channel async path yields (EMBED-004)
```

Two reviewers that each block 0.6s take 1.20s with **zero overlap** — Security starts
only when QA finishes. The identical `spawn` + fan-in shape, with the blocking work
routed through `subprocess.run_async`, overlaps (1.67s vs 3.0s serial).

---

## Why

Nodus's scheduler is a **single-threaded, cooperative** event loop
(`src/nodus/runtime/scheduler.py`): it resumes one coroutine and only moves to the
next after that resume *returns*. A coroutine yields only at explicit points — channel
send/recv, `sleep`, or an async builtin's suspension. A synchronous host function
(`agent_call`, or any `register_function` handler) returns a plain value that is pushed
straight onto the stack (`vm.py`), so it **never yields** — it runs to completion
holding the single scheduler thread. Two `agent_call`s in two coroutines therefore
serialize.

- `agent_call` → `call_agent` invokes the Python handler inline
  (`src/nodus/services/agent_runtime.py`): no thread, no executor, no suspension.
- There is **no** `agent_call_async` / `llm_async`, and no generic "run this blocking
  callable on a thread and yield" primitive. Tracked as
  [#294](https://github.com/Masterplanner25/Nodus/issues/294) (ASYNC-MOD-002, open).
- Documented design property: *"All coroutines run cooperatively in a single thread —
  the GIL is never released during Nodus execution"* (`docs/governance/AUDIT_LIMITS.md`).

## What DOES overlap (the three real routes)

The async path is real — it's just not wired to `agent_call`. `subprocess_run_async`
and `http_*_async` run the blocking work on a **daemon thread** and suspend the
coroutine via a thread-backed channel (`_io_channels` + a `ChannelRecvRequest` yield),
so the scheduler runs other coroutines meanwhile (EMBED-004; verified above). To make
model calls actually overlap in Nodus today:

1. Route each call through **`http.post_async`** to the model's REST endpoint (instead
   of an in-process SDK handler).
2. Route it through **`subprocess.run_async`** (shell out to a model CLI).
3. Model each review as a **workflow step** with `with { worker: … }` and supply a
   host `worker_dispatcher` — real thread/process parallelism, but only for task-graph
   steps, not `spawn`ed coroutines, and only when a dispatcher is installed.

All three trade the native `agent_call` abstraction for concurrency until an async
agent builtin ([#294]) lands.

---

## What this means for the showcase

The MetaGPT mapping still holds for **structure**: a round-loop, a channel message
board, native agents, and a fan-out/fan-in shape are all real Nodus primitives, and
the sequential build pipeline and the channel plumbing work exactly as shown. What was
**overstated** is *parallelism*: the reviews do not overlap when the role work blocks
(as real model calls do). MetaGPT's roles run concurrently under asyncio; Nodus's
`spawn` fan-out is cooperative and serializes synchronous agent work.

| Claim | Status |
|---|---|
| Round-loop / message board as channel / native agents | ✅ accurate |
| Fan-out/fan-in *structure* via `spawn` + channel | ✅ accurate |
| Reviewers "genuinely run concurrently" | ❌ **serial** for blocking work (#294) — corrected |
| Real overlap achievable | ✅ but only via async transport / workers, not `agent_call` |

No new issue filed — this is exactly [#294](https://github.com/Masterplanner25/Nodus/issues/294).

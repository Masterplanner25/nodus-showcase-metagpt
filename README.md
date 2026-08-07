# Showcase: MetaGPT's multi-role "software company", as a Nodus flow

A small, **runnable** demonstration that MetaGPT's core — a round-loop of Role
agents talking through a shared message board — is *native* in Nodus:
agents (`agent_call`), a message board (a `channel`), a round-loop, and a
**review fan-out** (`spawn` + a fan-in channel — concurrent in *structure*; see
the measured caveat below). A showcase, not a product.

> The architecture audit (`C:\codev\MetaGPT research\MetaGPT_Architectural_Audit.md`)
> concluded MetaGPT's `Role` loop, message board, and round scheduler are the
> orchestration a runtime should own, while `ActionNode`/personas "stay
> application-level." This makes that split concrete: Nodus owns the
> Team/Environment loop; the host owns the Role Actions.

---

## The point in one screen

MetaGPT's orchestration core — `team.py` + `environment/base_env.py` +
`roles/role.py` (~977 LOC: round-loop, message routing, role observe/act
machinery) — becomes **`metagpt_flow.nd` (71 lines)**:

```
Team.run(n_round)        →  while n_round > 0i && idx < len(pipeline) { ... }
env.publish_message(...) →  send(bus, msg)        (a channel as the message board)
Role observe + act       →  agent_call(role, {idea, incoming})   (native agents, #19)
review fan-out (spawn)   →  spawn(coroutine(fn(){ ... send(reviews, ...) }))  // structure; serial for blocking work (#294)
```

The role **Actions** (the model work) live in the host (`host.py`) as five
registered agents with a deterministic mock LLM — the same Team/Environment
(orchestration) vs Role-Action (content) split MetaGPT itself draws.

### Run it (no API key needed)

```powershell
cd C:\codev\nodus-showcase-metagpt
PYTHONPATH="C:/dev/Coding Language/src" "C:/dev/Coding Language/.venv/Scripts/python.exe" host.py
```

```
[ProductManager] PRD for: A command-line expense tracker.
[Architect] DESIGN
[Engineer] items = []
[review] QA: total() summed correctly; add tests for empty + negative amounts.
[review] SECURITY: no secrets in code; validate/parse amount before float().
software company: 3 build round(s), 2 concurrent review(s)
```

Artifacts land in `output/`: `ProductManager.md`, `Architect.md`, and a real,
runnable `main.py` (extracted from the Engineer agent's output). Set
`METAGPT_IDEA="..."` to change the product.

**Real model (wired):** set a provider env var and the five roles call a real
model via `nodus-llm` (each with a role-specific system prompt); the flow is
unchanged. `pip install anthropic; $env:ANTHROPIC_API_KEY="..."; python host.py`
→ `[mode] REAL (anthropic:...)`. `METAGPT_MOCK=1` forces the mock.

---

## Side-by-side mapping

| MetaGPT (Python) | Nodus (`metagpt_flow.nd`) | What it showcases |
|---|---|---|
| `Team.run`: `while n_round > 0 and not env.is_idle: env.run()` (`team.py:123`) | `while (n_round > 0i && idx < len(pipeline)) { ... }` | The round-loop is a plain `while`, not a framework class |
| `env.publish_message(Message(...))` routes by address (`base_env.py:175`) | `send(bus, msg)` / `recv(bus)` on a `channel` | The message board is a **first-class channel** |
| `Role.run()` observe → think → act → publish | `agent_call(role, {idea, incoming})` | **Native multi-agent dispatch** (#19) — roles are registered agents |
| `env.run()` runs roles (concurrently in asyncio) (`base_env.py:197`) | `spawn(coroutine(fn() { ... }))` + fan-in `channel` | Fan-out *structure* — but `agent_call` is sync, so it serializes on the cooperative scheduler (#294; EVALUATION.md) |
| `env.history` (accumulated messages) | the `bus` channel + `std:memory.put(role, ...)` | Shared history through channel + memory |
| `Role`'s `ActionNode` / personas / prompts | the five host agent handlers (`host.py`) | App-level **content** — correctly host-provided |
| `Team.invest()` / `CostManager` budget (`team.py:92`) | (not modeled) | See caveat — Nodus has cost *accounting*, not enforcement (#25) |

---

## What this proves (and what it doesn't)

**Proves:**
- A multi-agent "company" is small in Nodus: a round-loop, agents, a channel
  board, and a fan-out/fan-in — all language primitives.
- **Channels carry real weight here**: the sequential bus *and* the QA/Security
  review fan-in both use them; the plumbing (round-loop, message board, fan-in)
  is genuinely native.

**Measured, not assumed — the fan-out is *structurally* concurrent but runs serially.**
The `spawn` + fan-in channel express concurrency, but native `agent_call` is
synchronous and Nodus's scheduler is single-threaded cooperative, so the two reviews
do **not** overlap when the role work blocks (as real model calls do). `concurrency_probe.py`
measures it (two 0.6s reviewers → 1.20s, **zero overlap**), and shows the real overlap
path (`subprocess.run_async` fan-out *does* overlap). This is tracked as
[Nodus #294](https://github.com/Masterplanner25/Nodus/issues/294); full analysis with
the three genuine-overlap routes is in **[EVALUATION.md](EVALUATION.md)**.
- The orchestration/content boundary matches MetaGPT's own: Team/Environment →
  Nodus, Role Actions → host.

**Honest caveats (per `Nodus_Strict_Ecosystem_Coverage.md`):**
- **Native agents are in-process** (#19): `agent_call` dispatches to registered
  handlers in the same process — not cross-process A2A. Multi-process delegation
  would use `nodus-a2a` (currently bifurcated, #20).
- **Channels require a coroutine + `run_loop()` in embedded mode.** `recv` at top
  level errors; the whole flow is wrapped in `spawn(coroutine(...))` + `run_loop()`.
  This is the documented embedded async pattern.
- **The review fan-out is cooperative, not parallel.** `spawn` + a fan-in channel
  give concurrency *structure*, but `agent_call` is synchronous and the scheduler is
  single-threaded cooperative, so blocking role work serializes (measured: zero
  overlap — `concurrency_probe.py`, [#294], EVALUATION.md). MetaGPT's roles overlap
  under asyncio; genuine overlap in Nodus needs an async transport
  (`subprocess.run_async` / `http.post_async`) or workflow-step workers.
- **No budget governor.** MetaGPT's `CostManager`/`invest()` enforces a spend cap
  (`NoMoneyException`); Nodus has token *accounting* only (`nodus-observability-framework`),
  no enforcement (#25). Not modeled here.
- **Mock LLM by default** so it runs with no key — see next steps.

[#294]: https://github.com/Masterplanner25/Nodus/issues/294

---

## Next step (planned): real roles

Mirror the GPT Engineer showcase's `NEXT_STEPS.md`:
1. Swap the mock agent handlers for real model calls via **`nodus-llm`**
   (`FailoverClient`), keyed per role with role-specific system prompts.
2. Optionally port MetaGPT's real `ActionNode` (schema → prompt → validated parse)
   as the host Action layer — the audit flags `ActionNode` as the one idea worth
   absorbing into a Nodus LLM library.
3. `metagpt_flow.nd` does **not** change — only the host's Action layer does. That
   is the deliverable: the orchestration is already complete in Nodus.

## Files

| File | What |
|---|---|
| `metagpt_flow.nd` | The Nodus flow — round-loop + channel board + agents + review fan-out. The artifact (unchanged). |
| `host.py` | Embedding harness: registers 5 role agents (mock or real LLM), runs the flow. |
| `concurrency_probe.py` | Measures the review fan-out: `agent_call` serial vs `subprocess.run_async` overlapping. |
| `EVALUATION.md` | The concurrency finding — cooperative scheduler, why `agent_call` serializes, the real overlap routes (#294). |
| `output/` | Generated artifacts (created on run). |

See `C:\codev\Nodus_Strict_Ecosystem_Coverage.md` (Tier B) for why MetaGPT was
chosen to showcase native multi-agent + channels.

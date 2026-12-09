# Showcase: MetaGPT's multi-role "software company", as a Nodus flow

A small, **runnable** demonstration that MetaGPT's core — a round-loop of Role
agents talking through a shared message board — is *native* in Nodus:
agents (`agent_call`), a message board (a `channel`), a round-loop, and a
**concurrent review fan-out** (`spawn` + `agent_call_async` + a fan-in channel).
A showcase, not a product.

> An architecture audit of MetaGPT's source
> concluded MetaGPT's `Role` loop, message board, and round scheduler are the
> orchestration a runtime should own, while `ActionNode`/personas "stay
> application-level." This makes that split concrete: Nodus owns the
> Team/Environment loop; the host owns the Role Actions.

---

## The point in one screen

MetaGPT's orchestration core — `team.py` + `environment/base_env.py` +
`roles/role.py` (~977 LOC: round-loop, message routing, role observe/act
machinery) — becomes **`metagpt_flow.nd` (about 80 lines)**:

```
Team.run(n_round)        →  while n_round > 0i && idx < len(pipeline) { ... }
env.publish_message(...) →  send(bus, msg)        (a channel as the message board)
Role observe + act       →  agent_call(role, {idea, incoming})   (native agents)
review fan-out (spawn)   →  spawn(coroutine(fn(){ ... agent_call_async(who, ...) }))
```

The role **Actions** (the model work) live in the host (`host.py`) as five
registered agents with a deterministic mock LLM — the same Team/Environment
(orchestration) vs Role-Action (content) split MetaGPT itself draws.

### Run it (no API key needed)

Python 3.10 or newer.

```bash
git clone https://github.com/Masterplanner25/nodus-showcase-metagpt.git
cd nodus-showcase-metagpt
pip install -r requirements.txt
python host.py
```

```
[mode] MOCK (no API key)
[ProductManager] PRD for: A command-line expense tracker.
[Architect] DESIGN
[Engineer] items = []
[review] QA: total() summed correctly; add tests for empty + negative amounts.
[review] SECURITY: no secrets in code; validate/parse amount before float().
software company: 3 build round(s), 2 concurrent review(s)
```

The two reviews run at once, so they can print in either order.

Artifacts land in `output/`: `ProductManager.md`, `Architect.md`, and a real,
runnable `main.py` (extracted from the Engineer agent's output). Set
`METAGPT_IDEA="..."` to change the product.

**Real model (wired):** set `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, or `LLM_BASE_URL`
for an OpenAI-compatible endpoint, and the five roles call a real model through
`nodus-llm`, each with a role-specific system prompt; the flow is unchanged. Install
the matching provider first (Python 3.11 or newer; 0.3.0 or newer for Claude):

```bash
pip install "nodus-llm[anthropic]>=0.3.0"   # or "nodus-llm[openai]"
```

`METAGPT_MOCK=1` forces the mock.

---

## Side-by-side mapping

| MetaGPT (Python) | Nodus (`metagpt_flow.nd`) | What it showcases |
|---|---|---|
| `Team.run`: `while n_round > 0 and not env.is_idle: env.run()` (`team.py:123`) | `while (n_round > 0i && idx < len(pipeline)) { ... }` | The round-loop is a plain `while`, not a framework class |
| `env.publish_message(Message(...))` routes by address (`base_env.py:175`) | `send(bus, msg)` / `recv(bus)` on a `channel` | The message board is a **first-class channel** |
| `Role.run()` observe → think → act → publish | `agent_call(role, {idea, incoming})` | **Native multi-agent dispatch** — roles are registered agents |
| `env.run()` runs roles (concurrently in asyncio) (`base_env.py:197`) | `spawn(coroutine(fn() { agent_call_async(...) }))` + fan-in `channel` | Real overlap, measured (EVALUATION.md) |
| `env.history` (accumulated messages) | the `bus` channel + `std:memory.put(role, ...)` | Shared history through channel + memory |
| `Role`'s `ActionNode` / personas / prompts | the five host agent handlers (`host.py`) | App-level **content** — correctly host-provided |
| `Team.invest()` / `CostManager` budget (`team.py:92`) | (not modeled) | See the caveat below |

---

## What this proves (and what it doesn't)

**Proves:**
- A multi-agent "company" is small in Nodus: a round-loop, agents, a channel
  board, and a fan-out/fan-in — all language primitives.
- **Channels carry real weight here**: the sequential bus *and* the QA/Security
  review fan-in both use them; the plumbing (round-loop, message board, fan-in)
  is genuinely native.
- **The reviews really overlap.** `concurrency_probe.py` measures it: two 0.6s
  reviewers take about 0.6s, not 1.2s ([EVALUATION.md](EVALUATION.md)).
- The orchestration/content boundary matches MetaGPT's own: Team/Environment →
  Nodus, Role Actions → host.

**Honest caveats:**
- **Native agents are in-process.** `agent_call` dispatches to registered handlers in
  the same process. Cross-process delegation is what
  [nodus-showcase-crewai](https://github.com/Masterplanner25/nodus-showcase-crewai) shows.
- **Channels require a coroutine + `run_loop()` in embedded mode.** `recv` at top
  level errors; the whole flow is wrapped in `spawn(coroutine(...))` + `run_loop()`.
  This is the documented embedded async pattern.
- **Only the waiting overlaps.** Nodus's scheduler runs one coroutine at a time;
  `agent_call_async` runs the handler on a thread and yields until it answers. That is
  the right shape for model calls, and no speed-up for CPU work in a `.nd` file.
- **No spend cap here.** MetaGPT's `CostManager`/`invest()` stops at a budget
  (`NoMoneyException`). Nodus can bound a *goal* by a meter the host registers
  (`budget { limits: ... }`); this flow is not a goal and does not use it.
- **Mock LLM by default** so it runs with no key.

---

## Files

| File | What |
|---|---|
| `metagpt_flow.nd` | The Nodus flow — round-loop + channel board + agents + review fan-out. The artifact. |
| `host.py` | Embedding harness: registers 5 role agents (mock or real LLM), runs the flow. |
| `concurrency_probe.py` | Measures the review fan-out: `agent_call_async` against `agent_call`. |
| `EVALUATION.md` | The concurrency claim: measured false at first, and how it became true. |
| `test_showcase.py` | Runs the demo and checks what it prints. CI runs it. |
| `output/` | Generated artifacts (created on run). |

## Contributing and license

See [CONTRIBUTING.md](CONTRIBUTING.md), and [SECURITY.md](SECURITY.md) to report a
vulnerability. MIT, see [LICENSE](LICENSE).

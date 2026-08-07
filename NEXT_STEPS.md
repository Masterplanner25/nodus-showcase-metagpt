# Next steps (tracked): real roles for the MetaGPT showcase

**Status:** Step 1 DONE (real `nodus-llm` roles, auto-selected when a provider env
var is set, else mock). Step 3 DONE — concurrency measured and the overstated
"reviewers run concurrently" claim corrected: the `agent_call` fan-out serializes on
the single-threaded cooperative scheduler ([#294]); see `concurrency_probe.py` +
`EVALUATION.md`. `metagpt_flow.nd` is unchanged. Step 2 (ActionNode) remains optional.

[#294]: https://github.com/Masterplanner25/Nodus/issues/294

## 1. Real model per role via `nodus-llm` — DONE

Implemented as `make_role(name, chat)` over a role-specific system prompt. The
reference implementation:

```python
from nodus_llm.failover import FailoverClient
from nodus_llm.profile import CredentialProfile

client = FailoverClient(profiles=[CredentialProfile(
    provider="anthropic", model="claude-opus-4-8", api_key=os.environ["ANTHROPIC_API_KEY"])])

ROLE_SYSTEM = {
    "ProductManager": "You are a PM. Produce a concise PRD...",
    "Architect": "You are a software architect. Produce a module design...",
    "Engineer": "You are an engineer. Output runnable code in one fenced block...",
    "QA": "You are QA. Review the code; list concrete test gaps...",
    "Security": "You are AppSec. Review the code for input/secret risks...",
}

def make_role(name):
    def handler(payload):
        user = f"idea: {payload.get('idea','')}\nincoming:\n{payload.get('incoming','')}"
        return {"role": name, "content": client.chat(system=ROLE_SYSTEM[name], user=user)}
    return handler
```

Register with `register_agent(name, make_role(name))`. Keep a `METAGPT_MOCK=1`
fallback so the no-key demo still works.

## 2. Absorb MetaGPT's `ActionNode` (the one idea worth taking)

The audit flags `ActionNode` (schema → prompt → validated parse) as the strongest
reusable idea. Port it as the host Action layer: define a per-role output schema,
have the model fill it, validate before publishing to the bus. This turns the
mock's free-text content into validated, typed artifacts without touching the
flow. Candidate home: a small Nodus LLM helper library.

## 3. Concurrency — ✅ MEASURED (and the claim corrected)

Measured with `concurrency_probe.py`: the QA/Security review fan-out does **not**
overlap. `agent_call` is synchronous and the scheduler is single-threaded
cooperative, so two 0.6s reviewers take 1.20s with zero overlap. The earlier claim
that "the two reviewers genuinely overlap" was wrong and has been corrected in the
README; full analysis in `EVALUATION.md`. This matches the tracked, open
[Nodus #294](https://github.com/Masterplanner25/Nodus/issues/294) (no async agent
builtin), so no new issue was filed. The probe also confirms the real overlap path
(`subprocess.run_async` fan-out *does* overlap ~2x) — genuine parallelism needs an
async transport or workflow-step workers, not native `agent_call`.

## 4. Honest scope to preserve

- `metagpt_flow.nd` must not change — only the host Action layer.
- Do **not** claim budget enforcement; if you add cost tracking, use
  `nodus-observability-framework`'s `CostTracker` (accounting only, #25) and say
  so. MetaGPT's `NoMoneyException` spend-cap has no Nodus equivalent.
- Agents stay in-process (#19); cross-process is the CrewAI showcase's A2A story.

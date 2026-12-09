# Next steps

Done: a real model per role through `nodus-llm`, and a review fan-out that really
overlaps (`EVALUATION.md`).

- **A live run against a paid provider.** Nobody has recorded a run with a key.
- **Absorb MetaGPT's `ActionNode`.** Schema, prompt, validated parse: define an output
  schema per role, have the model fill it, and validate it before it goes on the bus. The
  free-text content becomes typed artifacts without touching the flow.
- **A spend cap.** Run the pipeline as a Nodus goal with a `budget { limits: ... }` and a
  meter the host registers, to match MetaGPT's `NoMoneyException`.

## Scope to preserve

`metagpt_flow.nd` is the deliverable: Nodus owns the round-loop, the message board and the
fan-out, and the host owns the roles' Actions. A change that moves one into the other
loses the point.

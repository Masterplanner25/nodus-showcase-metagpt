# Security Policy

## Supported versions

Only the current `master`. This is a demo with no releases.

## Before reporting: what is by design

- **The demo writes `output/main.py`, and with a real model that is code a model just
  wrote.** Nothing runs it: read it before you do.
- **Prompts go to the model provider you configure.**

Model output making the demo write outside `output/`, or run anything, is a
vulnerability: please report it.

## Reporting a vulnerability

Please **do not** open a public GitHub issue. Use
[private vulnerability reporting](https://github.com/Masterplanner25/nodus-showcase-metagpt/security/advisories/new).

Include a description, steps to reproduce, and the potential impact.

A vulnerability in [Nodus](https://github.com/Masterplanner25/Nodus) or
[nodus-llm](https://github.com/Masterplanner25/nodus-llm) belongs to that repository.

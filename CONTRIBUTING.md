# Contributing to nodus-showcase-metagpt

This is a demo, not a package: nothing is released, so there is no version and no
changelog.

## Setup

Python 3.10 or newer.

```bash
git clone https://github.com/Masterplanner25/nodus-showcase-metagpt.git
cd nodus-showcase-metagpt
pip install -r requirements.txt pytest ruff==0.17.6
```

## Testing

```bash
pytest -q
ruff check --select E4,E7,E9,F .
```

`test_showcase.py` runs the demo for real with the mock roles and checks the output the
README shows. It needs no API key.

## Rules worth knowing first

- **Nodus owns the orchestration, the host owns the Actions.** That split is the point of
  the demo; see "Scope to preserve" in `NEXT_STEPS.md`.
- **A claim about concurrency needs a measurement.** This repo once claimed overlap that
  was not there (`EVALUATION.md`).
- **Check `spawned_errors`, not only `ok`.** The flow runs in a spawned coroutine, and
  Nodus reports a run as `ok` when one of those fails.
- **Import from PyPI.** Never put a local checkout on `sys.path`: the demo once did, and
  it ran on one machine only. A test checks this.
- **Do not cap nodus-lang.** CI finds a release that breaks the demo.
- **If you change what the demo prints, change the README too**, then the test.

## Submitting changes

`master` is protected: every change, the maintainer's included, goes through a pull
request, and nothing merges until the `test` check passes on a branch up to date with
`master`.

1. Create a branch from `master` (or from a fork).
2. Add a test for any new behaviour.
3. Run the tests and ruff.
4. Open a pull request saying what changes and why.

## Security

Report vulnerabilities privately; see [SECURITY.md](SECURITY.md).

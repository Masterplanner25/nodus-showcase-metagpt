"""The README's claims, checked by running the demo. Needs no API key."""

import os
import pathlib
import shutil
import subprocess
import sys
import threading

import pytest

import concurrency_probe
import host

HERE = pathlib.Path(__file__).resolve().parent
KEYS = ("METAGPT_MOCK", "METAGPT_IDEA", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "LLM_BASE_URL")


def start(tmp_path, script, **env):
    """Run a script from a copy, so what it writes is this run's and not a leftover."""
    for src in [*HERE.glob("*.py"), *HERE.glob("*.nd")]:
        shutil.copy(src, tmp_path)
    clean = {k: v for k, v in os.environ.items() if k not in KEYS}
    return subprocess.run(
        [sys.executable, script], cwd=tmp_path, timeout=120, capture_output=True,
        text=True, encoding="utf-8", env={**clean, "PYTHONIOENCODING": "utf-8", **env},
    )


def test_the_company_prints_what_the_readme_shows(tmp_path):
    proc = start(tmp_path, "host.py")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    for line in (
        "[mode] MOCK (no API key)",
        "[ProductManager] PRD for: A command-line expense tracker.",
        "[Architect] DESIGN",
        "[Engineer] items = []",
        "[review] QA: total() summed correctly",        # the two reviews come back
        "[review] SECURITY: no secrets in code",        # in either order
        "software company: 3 build round(s), 2 concurrent review(s)",
    ):
        assert line in proc.stdout
    out = tmp_path / "output"
    assert sorted(p.name for p in out.iterdir()) == ["Architect.md", "ProductManager.md", "main.py"]
    app = subprocess.run([sys.executable, out / "main.py"], capture_output=True, text=True, timeout=60)
    assert app.stdout == "total 4.5\n"


@pytest.fixture
def in_tmp(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)     # keeps .nodus/ and output/ out of the checkout
    monkeypatch.setattr(host, "OUTPUT_DIR", str(tmp_path / "output"))


@pytest.mark.parametrize("call, met", [("agent_call_async", True), ("agent_call", False)])
def test_the_reviews_overlap(in_tmp, call, met):
    # Each reviewer waits for the other, which works only if both run at once.
    # No clock is compared. The synchronous call is here to show that they can fail.
    both, seen = threading.Barrier(2), []

    def reviewer(payload):
        try:
            both.wait(5 if met else 1)
            seen.append(True)
        except threading.BrokenBarrierError:
            seen.append(False)
        return {"content": "reviewed"}

    result = concurrency_probe.run_flow(concurrency_probe.sources()[call],
                                        {"QA": reviewer, "Security": reviewer})
    assert result["ok"], result["error"]
    assert seen == [met, met]


@pytest.mark.parametrize("role", ["Architect", "Security"])
def test_a_failing_role_is_named_and_fails_the_run(tmp_path, role):
    # One build role and one reviewer. The run used to end in a "Deadlock".
    (tmp_path / "broken.py").write_text(
        "import host\n"
        "def boom(payload):\n"
        "    raise RuntimeError('model is down')\n"
        f"host.ROLES[{role!r}] = boom\n"
        "raise SystemExit(host.main())\n"
    )
    proc = start(tmp_path, "broken.py")
    assert proc.returncode == 1
    assert f"FLOW ERROR: {role} failed: model is down" in proc.stderr
    assert "OK. Artifacts" not in proc.stdout


def test_a_key_without_nodus_llm_means_the_mock(tmp_path):
    (tmp_path / "nodus_llm.py").write_text("raise ImportError('nodus_llm')")
    proc = start(tmp_path, "host.py", ANTHROPIC_API_KEY="x")
    assert proc.returncode == 0, proc.stderr
    assert "[mode] MOCK (no API key)" in proc.stdout
    assert "using mock" in proc.stderr


@pytest.mark.parametrize("src", sorted(p for p in HERE.glob("*.py") if not p.name.startswith("test_")),
                         ids=lambda p: p.name)
def test_imports_do_not_depend_on_one_machine(src):
    # The demo once put C:/dev checkouts on sys.path, so it ran on one machine only.
    assert "sys.path" not in src.read_text(encoding="utf-8")

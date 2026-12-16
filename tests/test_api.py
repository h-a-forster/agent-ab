"""The public API: agent_ab.claude with the fake CLI of agent_ab.testing, and the paired stats."""

from __future__ import annotations

import math
import os
from statistics import fmean

import pytest

from agent_ab import claude, stats
from agent_ab.testing import FakeClaude

pytest_plugins = ["agent_ab.pytest_plugin"]

AUTH = {"ANTHROPIC_API_KEY": "test"}


def test_run_isolated_trial_end_to_end(fake_claude, tmp_path):
    fake = fake_claude(result="42", edits={"a.txt": "x"}, tool_uses=[{"name": "Bash"}])
    r = claude.run("six times seven?", executable=fake.argv, env=AUTH, model="m1",
                   artifacts=tmp_path / "art")  # fmt: skip
    assert r.failure is None and r.usage.final_message == "42"
    assert r.usage.models == ["m1"] and r.usage.leak_check == "clean"
    events = list(claude.iter_events(r.transcript))
    assert [t["name"] for t in claude.tool_uses(events)] == ["Bash"]
    assert claude.assistant_texts(events) == ["42"]
    [call] = fake.calls()
    assert call["stdin"] == "six times seven?" and call["config_dir_empty"] is True
    assert "ANTHROPIC_MODEL" not in call["env_names"]
    assert not os.path.exists(call["config_dir"]) and not os.path.exists(call["cwd"])


def test_run_launcher_executable(fake_claude):
    fake = fake_claude(result="ok")
    assert claude.run("p", executable=fake.executable, env=AUTH).usage.final_message == "ok"


@pytest.mark.parametrize(
    "scenario, failure",
    [
        ({"subtype": "error_max_turns", "is_error": True, "exit_code": 1}, "agent_error"),
        ({"is_error": True, "api_error_status": 429, "result": "x", "exit_code": 1}, "infra_error"),
        ({"memory_paths": {"auto": os.path.expanduser("~/.claude/memory")}}, "isolation_breach"),
        ({"delay_s": 30}, "timeout"),
    ],
)
def test_run_failure_classes(fake_claude, scenario, failure):
    fake = fake_claude(**scenario)
    r = claude.run("p", executable=fake.argv, env=AUTH, timeout_s=3)
    assert r.failure == failure


def test_run_refuses_before_starting(fake_claude, tmp_path):
    fake = fake_claude()
    with pytest.raises(claude.SetupError, match="credential"):
        claude.run("p", executable=fake.argv, base_env={"PATH": os.environ.get("PATH", "")})
    with pytest.raises(claude.SetupError, match="effort"):
        claude.run("p", executable=fake.argv, env=AUTH, effort="extreme")
    with pytest.raises(claude.SetupError, match="not a directory"):
        claude.run("p", workspace=tmp_path / "missing", executable=fake.argv, env=AUTH)
    assert fake.calls() == []


def test_fake_claude_rejects_unknown_keys(tmp_path):
    with pytest.raises(TypeError, match="colour"):
        FakeClaude(tmp_path, colour="red")


def test_paired_swap_test_matches_sign_flip_and_handles_ratios():
    a = [0.2, 0.5, 0.1, 0.9, 0.4, 0.3]
    b = [0.6, 0.7, 0.1, 1.0, 0.8, 0.2]
    diffs = [y - x for x, y in zip(a, b, strict=True)]
    assert stats.paired_swap_test(a, b) == pytest.approx(stats.sign_flip_test(diffs))
    ratio = stats.paired_swap_test(a, b, lambda u, v: math.log(fmean(v) / fmean(u)))
    assert 0 < ratio <= 1
    assert math.isnan(stats.paired_swap_test([], []))
    assert stats.paired_swap_test([1, 2], [1, 2]) == 1.0


def test_pair_by_task_and_summary():
    p = stats.pair_by_task(
        {"t1": [1, 0], "t2": [1], "t3": [0]}, {"t1": [1, 1], "t2": [0], "t4": [1]}
    )
    assert p.tasks == ["t1", "t2"] and p.a == [0.5, 1.0] and p.b == [1.0, 0.0]
    assert (p.only_a, p.only_b) == (["t3"], ["t4"])
    s = stats.paired_summary(p.a, p.b, rng=1)
    assert (s.n, s.better, s.worse, s.tied) == (2, 1, 1, 0)
    assert s.diff.estimate == pytest.approx(-0.25)
    assert stats.paired_summary(p.a, p.b, rng=1) == s


@pytest.mark.parametrize(
    "call",
    [
        lambda: stats.bootstrap_mean_ci([1.0, math.nan]),
        lambda: stats.sign_flip_test([math.inf]),
        lambda: stats.paired_bootstrap_diff([1.0], [math.nan]),
        lambda: stats.paired_summary([1.0], [math.nan]),
    ],
)
def test_stats_reject_non_finite_input(call):
    with pytest.raises(ValueError, match="finite"):
        call()


def test_empty_env_credential_override_is_rejected(fake_claude):
    fake = fake_claude()
    base = {"PATH": os.environ.get("PATH", ""), "ANTHROPIC_API_KEY": "real-token"}
    with pytest.raises(claude.SetupError, match="credential"):
        claude.run(
            "p",
            executable=fake.argv,
            base_env=base,
            env={"ANTHROPIC_API_KEY": ""},
        )
    assert fake.calls() == []


def test_fake_claude_validates_sequence_entries(tmp_path):
    with pytest.raises(TypeError, match=r"sequence\[0\]"):
        FakeClaude(tmp_path / "a", sequence=[{"cost": 0.5}])
    with pytest.raises(TypeError, match=r"sequence\[0\]"):
        FakeClaude(tmp_path / "b", sequence=[{"sequence": []}])
    with pytest.raises(TypeError, match="list of scenario dicts"):
        FakeClaude(tmp_path / "c", sequence="bad")
    with pytest.raises(TypeError, match=r"sequence\[0\]"):
        FakeClaude(tmp_path / "d", sequence=["not-a-dict"])


def test_run_instructions_loaded_hook_end_to_end(fake_claude, tmp_path):
    # Clean: workspace CLAUDE.md loaded through the real InstructionsLoaded hook.
    clean_fake = fake_claude(
        instructions_loaded=[{"file_path": "CLAUDE.md", "memory_type": "Project"}],
        memory_paths={},
    )
    r_clean = claude.run(
        "hi", artifacts=tmp_path / "art-clean", executable=clean_fake.argv, env=AUTH
    )
    assert r_clean.failure is None
    assert r_clean.usage.leak_check == "clean"
    assert r_clean.usage.agent_init["config_leaks"] == []

    # Leaked: user-level CLAUDE.md loaded through the hook triggers isolation_breach even when
    # init's memory_paths is clean.
    leaked_path = os.path.expanduser("~/.claude/CLAUDE.md")
    leak_fake = fake_claude(
        instructions_loaded=[{"file_path": leaked_path, "memory_type": "User"}],
        memory_paths={},
    )
    r_leak = claude.run("hi", artifacts=tmp_path / "art-leak", executable=leak_fake.argv, env=AUTH)
    assert r_leak.failure == "isolation_breach"
    assert r_leak.usage.leak_check == "leaked"
    assert r_leak.usage.agent_init["config_leaks"] == ["instructions_loaded.user: ~/.../CLAUDE.md"]

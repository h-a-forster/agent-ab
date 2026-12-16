"""Tests for the agent adapters: argv construction, option validation and output parsing."""

from __future__ import annotations

import itertools
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from agent_ab.adapters import ADAPTER_NAMES, base, get_adapter
from agent_ab.adapters import command as command_mod
from agent_ab.adapters.claude_code import (
    _AUTH_ENV,
    INIT_FILE,
    INSTRUCTIONS_LOG_FILE,
    INSTRUCTIONS_SETTINGS_FILE,
    SYSTEM_PROMPT_FILE,
    ClaudeCodeAdapter,
    config_dir,
    find_init,
    instruction_files_above,
    instruction_leaks,
    parse_result_text,
    read_instructions_loaded,
    scrub_init,
    summarise_init,
)
from agent_ab.adapters.codex import (
    _AUTH_ENV as _CODEX_AUTH_ENV,
)
from agent_ab.adapters.codex import (
    CodexAdapter,
    codex_home_dir,
    codex_instruction_files_above,
    parse_events,
)
from agent_ab.adapters.command import CommandAdapter, _expand, _read_usage_file
from agent_ab.adapters.mock import MockAdapter
from agent_ab.errors import AdapterError, ConfigError
from agent_ab.model import AgentSpec, Arm, ProcResult, Task, TrialContext

FIXTURES = Path(__file__).parent / "fixtures" / "adapters"


def make_ctx(tmp_path: Path, spec: AgentSpec, *, prompt: str = "Fix it.", solution=None):
    ws = tmp_path / "ws"
    art = tmp_path / "art"
    ws.mkdir(exist_ok=True)
    art.mkdir(exist_ok=True)
    task = Task(id="t1", path=tmp_path, prompt=prompt, check=("x",), solution=solution)
    return TrialContext(
        spec=spec,
        task=task,
        arm=Arm(name="a", agent=spec),
        repeat=0,
        attempt=0,
        prompt=prompt,
        workspace=ws,
        artifacts=art,
        seed=42,
    )


def proc_result(tmp_path: Path, stdout: str | bytes = "", stderr: str = "", code=0, **kw):
    out, err = tmp_path / "agent.stdout", tmp_path / "agent.stderr"
    if isinstance(stdout, bytes):
        out.write_bytes(stdout)
    else:
        out.write_text(stdout, encoding="utf-8")
    err.write_text(stderr, encoding="utf-8")
    return ProcResult(
        exit_code=code,
        timed_out=kw.get("timed_out", False),
        duration_s=1.0,
        stdout_path=out,
        stderr_path=err,
        start_error=kw.get("start_error"),
    )


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8", errors="replace")


# --------------------------------------------------------------------------- registry


def test_registry_classes():
    expected = {
        "claude-code": ClaudeCodeAdapter,
        "codex": CodexAdapter,
        "command": CommandAdapter,
        "mock": MockAdapter,
    }
    for name in ADAPTER_NAMES:
        adapter = get_adapter(name)
        assert isinstance(adapter, expected[name])
        assert adapter.name == name


# --------------------------------------------------------------------------- claude-code

CLAUDE_BASE = ["-p", "--output-format", "stream-json", "--verbose", "--no-session-persistence"]
CLAUDE_JSON_BASE = ["-p", "--output-format", "json", "--no-session-persistence"]


def claude_argv(tmp_path, **kw):
    options = kw.pop("options", {"executable": "definitely-not-a-real-claude"})
    spec = AgentSpec(adapter="claude-code", options=options, **kw)
    assert ClaudeCodeAdapter().validate(spec) == []
    inv = ClaudeCodeAdapter().build(make_ctx(tmp_path, spec, prompt="Do the thing"))
    assert inv.stdin == "Do the thing"
    assert inv.cwd == tmp_path / "ws"
    for path in inv.temp_dirs:  # as the runner does after the agent exits
        path.rmdir()
    return inv.argv


def test_claude_minimal_argv(tmp_path):
    argv = claude_argv(tmp_path)
    assert argv == [
        "definitely-not-a-real-claude",
        *CLAUDE_BASE,
        "--permission-mode",
        "bypassPermissions",
        "--strict-mcp-config",
        "--settings",
        str(tmp_path / "art" / INSTRUCTIONS_SETTINGS_FILE),
    ]
    settings = json.loads((tmp_path / "art" / INSTRUCTIONS_SETTINGS_FILE).read_text("utf-8"))
    assert "InstructionsLoaded" in settings["hooks"]


def test_claude_settings_not_injected_when_user_passes_settings_or_unisolated(tmp_path):
    argv_custom = claude_argv(tmp_path, args=("--settings", "custom.json"))
    assert argv_custom.count("--settings") == 1
    assert "custom.json" in argv_custom
    argv_unisolated = claude_argv(
        tmp_path, options={"executable": "definitely-not-a-real-claude", "isolation": False}
    )
    assert "--settings" not in argv_unisolated


def test_claude_all_options_argv(tmp_path):
    argv = claude_argv(
        tmp_path,
        model="opus",
        effort="xhigh",
        args=("--debug",),
        env={"A": "1"},
        options={
            "executable": "nope-claude",
            "permission_mode": "acceptEdits",
            "max_budget_usd": 2.5,
            "max_turns": 30,
            "safe_mode": True,
            "bare": True,
            "setting_sources": "project,local",
            "append_system_prompt": "Be brief.",
        },
    )
    assert argv == [
        "nope-claude",
        *CLAUDE_BASE,
        "--permission-mode",
        "acceptEdits",
        "--model",
        "opus",
        "--effort",
        "xhigh",
        "--max-budget-usd",
        "2.5",
        "--max-turns",
        "30",
        "--safe-mode",
        "--bare",
        "--setting-sources",
        "project,local",
        "--strict-mcp-config",
        "--append-system-prompt-file",
        str(tmp_path / "art" / SYSTEM_PROMPT_FILE),
        "--settings",
        str(tmp_path / "art" / INSTRUCTIONS_SETTINGS_FILE),
        "--debug",
    ]
    assert (tmp_path / "art" / SYSTEM_PROMPT_FILE).read_text(encoding="utf-8") == "Be brief."


FLAG_OPTIONS = {
    "max_budget_usd": (1, ["--max-budget-usd", "1"]),
    "max_turns": (5, ["--max-turns", "5"]),
    "safe_mode": (True, ["--safe-mode"]),
    "bare": (True, ["--bare"]),
    "setting_sources": ("", ["--setting-sources", ""]),
    "strict_mcp_config": (True, ["--strict-mcp-config"]),
    "append_system_prompt": ("x y", ["--append-system-prompt-file", SYSTEM_PROMPT_FILE]),
}


@pytest.mark.parametrize("r", range(len(FLAG_OPTIONS) + 1))
def test_claude_option_combinations(tmp_path, r):
    for combo in itertools.combinations(FLAG_OPTIONS, r):
        options = {
            "executable": "nope-claude",
            "capture_init": False,
            "isolation": False,  # needs capture_init
            "strict_mcp_config": False,  # on by default; listed in FLAG_OPTIONS to test it
            **{k: FLAG_OPTIONS[k][0] for k in combo},
        }
        argv = claude_argv(tmp_path, options=options)
        expected = ["nope-claude", *CLAUDE_JSON_BASE, "--permission-mode", "bypassPermissions"]
        for k in FLAG_OPTIONS:  # flags are emitted in a fixed order
            if k in combo:
                expected += [
                    str(tmp_path / "art" / x) if x == SYSTEM_PROMPT_FILE else x
                    for x in FLAG_OPTIONS[k][1]
                ]
        assert argv == expected


def test_claude_false_flags_omitted(tmp_path):
    argv = claude_argv(
        tmp_path, options={"executable": "x-claude", "safe_mode": False, "bare": False}
    )
    assert "--safe-mode" not in argv and "--bare" not in argv


def test_claude_capture_init_and_strict_mcp_can_be_disabled(tmp_path):
    options = {
        "executable": "x-claude",
        "capture_init": False,
        "strict_mcp_config": False,
        "isolation": False,
    }
    argv = claude_argv(tmp_path, options=options)
    assert argv == [
        "x-claude",
        *CLAUDE_JSON_BASE,
        "--permission-mode",
        "bypassPermissions",
    ]
    assert "stream-json" not in argv and "--verbose" not in argv


def test_claude_resolves_executable(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "test-token")  # isolation needs a credential
    spec = AgentSpec(adapter="claude-code", options={"executable": sys.executable})
    argv = ClaudeCodeAdapter().build(make_ctx(tmp_path, spec)).argv
    assert Path(argv[0]).resolve() == Path(sys.executable).resolve()
    assert ClaudeCodeAdapter().check_available(spec) is None
    missing = AgentSpec(adapter="claude-code", options={"executable": "no-such-claude-xyz"})
    assert "not found" in ClaudeCodeAdapter().check_available(missing)


@pytest.mark.parametrize(
    "kw, fragment",
    [
        ({"effort": "extreme"}, "effort"),
        ({"options": {"permission_mode": "yolo"}}, "permission_mode"),
        ({"options": {"max_budget_usd": 0}}, "max_budget_usd"),
        ({"options": {"max_budget_usd": "5"}}, "max_budget_usd"),
        ({"options": {"max_turns": 2.5}}, "max_turns"),
        ({"options": {"max_turns": True}}, "max_turns"),
        ({"options": {"safe_mode": "yes"}}, "safe_mode"),
        ({"options": {"bare": 1}}, "bare"),
        ({"options": {"setting_sources": "user,global"}}, "setting_sources"),
        ({"options": {"setting_sources": ["user"]}}, "setting_sources"),
        ({"options": {"append_system_prompt": 3}}, "append_system_prompt"),
        ({"options": {"capture_init": "yes"}}, "capture_init"),
        ({"options": {"strict_mcp_config": 0}}, "strict_mcp_config"),
        ({"options": {"isolation": "yes"}}, "isolation"),
        ({"options": {"pass_env": "FOO"}}, "pass_env"),
        ({"options": {"pass_env": ["A=1"]}}, "pass_env"),
        ({"options": {"pass_env": ["FOO"], "isolation": False}}, "only applies"),
        ({"options": {"capture_init": False}}, "needs capture_init"),
        ({"env": {"claude_config_dir": "/x"}}, "CLAUDE_CONFIG_DIR"),
        ({"options": {"executable": ""}}, "executable"),
        ({"options": {"sandbox": "x"}}, "unknown option"),
    ],
)
def test_claude_validate_errors(kw, fragment):
    problems = ClaudeCodeAdapter().validate(AgentSpec(adapter="claude-code", **kw))
    assert any(fragment in p for p in problems), problems


@pytest.mark.parametrize("effort", ["low", "medium", "high", "xhigh", "max"])
def test_claude_valid_efforts(effort):
    assert ClaudeCodeAdapter().validate(AgentSpec(adapter="claude-code", effort=effort)) == []


def claude_parse(tmp_path, stdout, stderr="", code=0, **kw):
    spec = AgentSpec(adapter="claude-code")
    return ClaudeCodeAdapter().parse(
        make_ctx(tmp_path, spec), proc_result(tmp_path, stdout, stderr, code, **kw)
    )


def test_claude_parse_success(tmp_path):
    u = claude_parse(tmp_path, fixture("claude_success.json"))
    assert u.cost_usd == pytest.approx(0.18342)
    assert (u.input_tokens, u.output_tokens) == (23, 1873)
    assert (u.cache_read_tokens, u.cache_write_tokens) == (96410, 11024)
    assert u.turns == 7
    assert u.final_message.startswith("Fixed `slugify()`")
    assert u.infra_error is None


def test_claude_parse_noisy_prefers_result(tmp_path):
    u = claude_parse(tmp_path, fixture("claude_noisy.txt"))
    assert u.turns == 3 and u.cost_usd == pytest.approx(0.042) and u.final_message == "Done."


def test_claude_parse_pretty_printed(tmp_path):
    u = claude_parse(tmp_path, "log line\n" + fixture("claude_pretty.json"))
    assert u.final_message == "ok" and u.output_tokens == 2


@pytest.mark.parametrize(
    "name, subtype",
    [
        ("claude_max_turns.json", "error_max_turns"),
        ("claude_max_budget.json", "error_max_budget_usd"),
    ],
)
def test_claude_limits_are_agent_failures(tmp_path, name, subtype):
    u = claude_parse(tmp_path, fixture(name), code=1)
    assert u.infra_error is None
    assert u.final_message == subtype
    assert u.cost_usd is not None and u.turns is not None


def test_claude_error_without_a_status_is_not_counted_against_the_agent(tmp_path):
    u = claude_parse(tmp_path, fixture("claude_agent_error.json"), code=1)
    assert u.infra_error is not None
    assert u.final_message == "error_during_execution" and u.cost_usd is not None


def test_claude_error_classification_ignores_the_wording(tmp_path):
    def result(message, **kw):
        obj = {"type": "result", "subtype": "success", "is_error": True, "result": message}
        return json.dumps({**obj, **kw})

    for wording in ("fetch failed", "getaddrinfo EAI_AGAIN", "you exceeded your quota"):
        assert claude_parse(tmp_path, result(wording), code=1).infra_error is not None
    # Out of credit or over a spend limit: the API answers 400 or 402, and it is not the agent.
    for message, status in (
        ("Your credit balance is too low to access the Anthropic API.", 400),
        ("You have reached your specified API usage limits.", 400),
        ("Your credit balance is too low", 402),
    ):
        u = claude_parse(tmp_path, result(message, api_error_status=status), code=1)
        assert u.infra_error is not None, message
    # A request the agent's work made invalid is its own outcome, however it is worded.
    for message, status in (
        ("Prompt is too long: 210000 tokens > 200000 maximum", 400),
        ("input length and `max_tokens` exceed context limit: 193125 + 21333 > 200000", 400),
        ("This model's maximum context length is 200000 tokens.", 400),
        ("image exceeds 5 MB maximum", 400),
        ("Request exceeds the maximum allowed number of bytes", 413),
    ):
        u = claude_parse(
            tmp_path, result(message, api_error_status=status, total_cost_usd=0.5), code=1
        )
        assert u.infra_error is None, message
    # Refused before any work, an unfamiliar wording cannot be the agent's doing either.
    u = claude_parse(tmp_path, result("new words", api_error_status=400, total_cost_usd=0), code=1)
    assert u.infra_error is not None


def test_claude_dying_mid_stream_is_infra_whatever_it_says(tmp_path):
    events = [
        {"type": "system", "subtype": "init"},
        {"type": "assistant", "message": {"content": []}},
    ]
    stdout = "".join(json.dumps(e) + "\n" for e in events)
    assert claude_parse(tmp_path, stdout, "fetch failed", code=1).infra_error is not None
    assert claude_parse(tmp_path, stdout, "", code=None, timed_out=True).infra_error is None


def test_claude_finished_result_with_odd_exit_is_graded(tmp_path):
    obj = {"type": "result", "subtype": "success", "is_error": False, "result": "ok"}
    assert claude_parse(tmp_path, json.dumps(obj), "quota", code=1).infra_error is None


def test_claude_leak_check_outcomes(tmp_path):
    outside = str(Path.home() / ".claude" / "projects" / "p" / "memory")
    clean = claude_parse(tmp_path, stream_with_init(memory_paths={}))
    leaked = claude_parse(tmp_path, stream_with_init(memory_paths={"auto": outside}))
    missing = claude_parse(tmp_path, fixture("claude_success.json"))
    assert (clean.leak_check, leaked.leak_check, missing.leak_check) == (
        "clean",
        "leaked",
        "unverified",
    )


@pytest.mark.parametrize(
    "extra",
    [
        {},  # the field is gone
        {"memory_dirs": {"auto": "/home/x/.claude/projects/y/memory"}},  # or renamed
        {"memory_paths": "see settings"},  # or no longer a mapping
    ],
)
def test_claude_init_event_with_nothing_to_check_is_unverified(tmp_path, extra):
    stdout = json.dumps({"type": "system", "subtype": "init", **extra}) + "\n"
    assert claude_parse(tmp_path, stdout).leak_check == "unverified"


def test_claude_leak_check_that_crashes_is_unverified(tmp_path, monkeypatch):
    from agent_ab.adapters import claude_code

    def boom(*a):
        raise RuntimeError("boom")

    monkeypatch.setattr(claude_code, "config_leaks", boom)
    assert claude_parse(tmp_path, stream_with_init(memory_paths={})).leak_check == "unverified"


@pytest.mark.parametrize(
    "name, needle",
    [("claude_auth_error.json", "Invalid API key"), ("claude_rate_limited.json", "429")],
)
def test_claude_infra_errors_in_result(tmp_path, name, needle):
    u = claude_parse(tmp_path, fixture(name), code=1)
    assert u.infra_error is not None and needle in u.infra_error
    assert len(u.infra_error) <= 500


def test_claude_success_mentioning_429_is_not_infra(tmp_path):
    obj = {
        "type": "result",
        "subtype": "success",
        "is_error": False,
        "result": "Fixed the off-by-one on line 429; rate limit logic untouched.",
    }
    assert claude_parse(tmp_path, json.dumps(obj)).infra_error is None


def test_claude_garbage_nonzero_exit_is_infra(tmp_path):
    stderr = "x" * 2000 + "Error: connect ECONNRESET 1.2.3.4:443"
    u = claude_parse(tmp_path, (FIXTURES / "claude_garbage.txt").read_bytes(), stderr, code=1)
    assert u.infra_error is not None
    assert "code 1" in u.infra_error and "ECONNRESET" in u.infra_error
    assert len(u.infra_error) < 600


def test_claude_garbage_exit_zero_never_raises(tmp_path):
    u = claude_parse(tmp_path, (FIXTURES / "claude_garbage.txt").read_bytes())
    assert u.infra_error is None and u.cost_usd is None


def test_claude_stderr_auth_without_json(tmp_path):
    u = claude_parse(tmp_path, "", "Error: Authentication failed (401)", code=1)
    assert "Authentication failed" in u.infra_error


def test_claude_timeout_and_start_error(tmp_path):
    assert claude_parse(tmp_path, "", "", code=None, timed_out=True).infra_error is None
    u = claude_parse(tmp_path, "", "", code=None, start_error="WinError 2")
    assert "WinError 2" in u.infra_error


def result_with_usage(model_usage) -> str:
    obj = json.loads(fixture("claude_success.json"))
    obj.pop("modelUsage", None)
    if model_usage is not None:
        obj["modelUsage"] = model_usage
    return json.dumps(obj)


def test_claude_models_single_multiple_and_missing(tmp_path):
    assert claude_parse(tmp_path, result_with_usage({"claude-haiku-5-5": {}})).models == [
        "claude-haiku-5-5"
    ]
    two = {"claude-sonnet-5-5": {}, "claude-haiku-5-5": {}}
    assert claude_parse(tmp_path, result_with_usage(two)).models == [
        "claude-haiku-5-5",
        "claude-sonnet-5-5",
    ]
    for bad in (None, {}, [], "x", {"": {}, "3": 1}):
        u = claude_parse(tmp_path, result_with_usage(bad))
        assert u.models in (None, ["3"]) and u.cost_usd is not None
    assert claude_parse(tmp_path, result_with_usage(None)).models is None


def real_stream(tmp_path: Path) -> str:
    """The captured stream, run in the workspace of ``make_ctx(tmp_path, ...)``."""
    stream = fixture("claude_real_stream.jsonl")
    return stream.replace('"/tmp/agent-ab/workspace"', json.dumps(str(tmp_path / "ws")))


def test_claude_real_stream_fixture(tmp_path):
    # Captured from claude 2.1.296 (haiku-5-5, --output-format stream-json --verbose);
    # ids and paths replaced.
    u = claude_parse(tmp_path, real_stream(tmp_path))
    assert u.infra_error is None and u.final_message == "OK"
    assert u.models == ["claude-haiku-5-5"]
    assert u.agent_version == "2.1.296"
    init = u.agent_init
    assert init["model"] == "claude-haiku-5-5" and init["mcp_servers"] == []
    assert init["permission_mode"] == "bypassPermissions" and init["api_key_source"] == "none"
    assert "Bash" in init["tools"] and init["tools"] == sorted(init["tools"])
    assert init["plugins"] and init["skills"] and init["agents"]
    saved = json.loads((tmp_path / "art" / INIT_FILE).read_text(encoding="utf-8"))
    assert saved["subtype"] == "init" and saved["tools"]


def test_claude_init_file_has_no_paths_or_ids(tmp_path):
    claude_parse(tmp_path, real_stream(tmp_path))
    text = (tmp_path / "art" / INIT_FILE).read_text(encoding="utf-8")
    data = json.loads(text)
    for key in ("cwd", "session_id", "uuid", "scratchpad_path", "messaging_socket_path"):
        assert key not in data
    assert "startup_timing" not in data
    assert "/tmp/" not in text and "agent-ab/workspace" not in text


def test_scrub_init_drops_absolute_paths_anywhere():
    event = {
        "type": "system",
        "cwd": "/home/me/x",
        "plugins": [{"name": "p", "path": "/home/me/.claude/p", "source": "p@market"}],
        "extra": {"dir": "C:\\Users\\me", "home": "~/cfg", "unc": "\\\\host\\share", "n": 1},
        "dirs": ["/a/b", "rel", "https://example.com/x"],
    }
    assert scrub_init(event) == {
        "type": "system",
        "plugins": [{"name": "p", "source": "p@market"}],
        "extra": {"n": 1},
        "dirs": ["rel", "https://example.com/x"],
    }


def test_summarise_init_handles_odd_shapes():
    assert summarise_init({}) == {
        "tools": [],
        "mcp_servers": [],
        "plugins": [],
        "skills": [],
        "agents": [],
    }
    s = summarise_init(
        {
            "model": "m",
            "tools": ["b", "a", 3, ""],
            "mcp_servers": [{"name": "z", "status": "connected"}, {"name": "y"}, "junk"],
            "plugins": [{"name": "p"}, {"x": 1}, "q"],
        }
    )
    assert s["tools"] == ["a", "b"] and s["plugins"] == ["p", "q"]
    assert s["mcp_servers"] == [{"name": "y"}, {"name": "z", "status": "connected"}]


def test_claude_init_found_in_head_of_large_stdout(tmp_path):
    lines = real_stream(tmp_path).splitlines()
    init_at = next(i for i, ln in enumerate(lines) if '"subtype":"init"' in ln)
    chatter = json.dumps({"type": "assistant", "message": {"content": "x" * 100_000}})
    # More than the 16 MB tail limit, so the init event is outside the part read for the result.
    middle = "\n".join([chatter] * 180)
    stdout = "\n".join([*lines[: init_at + 1], middle, *lines[init_at + 1 :]]) + "\n"
    assert len(stdout) > 16 * 1024 * 1024
    u = claude_parse(tmp_path, stdout)
    assert u.final_message == "OK" and u.models == ["claude-haiku-5-5"]
    assert u.agent_init["model"] == "claude-haiku-5-5"
    assert (tmp_path / "art" / INIT_FILE).exists()


def test_claude_capture_init_disabled_or_absent(tmp_path):
    stdout = real_stream(tmp_path)
    spec = AgentSpec(adapter="claude-code", options={"capture_init": False})
    u = ClaudeCodeAdapter().parse(make_ctx(tmp_path, spec), proc_result(tmp_path, stdout))
    assert u.agent_init is None and u.agent_version is None and u.models
    assert not (tmp_path / "art" / INIT_FILE).exists()
    u = claude_parse(tmp_path, fixture("claude_real_success.json"))  # json format: no init
    assert u.agent_init is None and u.models == ["claude-haiku-4-5-20251001"]
    assert find_init('not json\n{"type": "system", "subtype": "other"}') is None


# --------------------------------------------------------------------------- claude-code isolation


def test_claude_isolation_env_and_config_dir(tmp_path, monkeypatch):
    venv = tmp_path / "venv"
    venv_bin = venv / ("Scripts" if os.name == "nt" else "bin")
    other = tmp_path / "tools"
    monkeypatch.setenv("PATH", os.pathsep.join([str(venv_bin), str(other)]))
    monkeypatch.setenv("VIRTUAL_ENV", str(venv))
    for name in ("CLAUDECODE", "CLAUDE_CODE_GIT_BASH_PATH", "PYTHONHOME", "ANTHROPIC_MODEL"):
        monkeypatch.setenv(name, "parent-session")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "user-config"))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("LC_ALL", "C")
    monkeypatch.setenv("MY_TOOL_HOME", "kept")
    monkeypatch.setenv("ANTHROPIC_AWS_WORKSPACE_ID", "provider")
    monkeypatch.setenv("CLAUDE_CODE_USE_MANTLE", "1")
    spec = AgentSpec(
        adapter="claude-code",
        env={"EXTRA": "1"},
        options={"executable": "x-claude", "pass_env": ["my_tool_home"]},
    )
    assert ClaudeCodeAdapter().validate(spec) == []
    ctx = make_ctx(tmp_path, spec)
    inv = ClaudeCodeAdapter().build(ctx)

    base = {k.upper(): v for k, v in inv.base_env.items()}
    for name in ("CLAUDECODE", "CLAUDE_CODE_GIT_BASH_PATH", "PYTHONHOME", "ANTHROPIC_MODEL"):
        assert name not in base
    assert "VIRTUAL_ENV" not in base and "CLAUDE_CONFIG_DIR" not in base
    assert base["PATH"] == str(other)  # the venv's bin directory is gone
    assert base["ANTHROPIC_API_KEY"] == "test-key" and base["LC_ALL"] == "C"
    assert base["MY_TOOL_HOME"] == "kept"
    assert (
        base["ANTHROPIC_AWS_WORKSPACE_ID"] == "provider" and base["CLAUDE_CODE_USE_MANTLE"] == "1"
    )
    config = config_dir(ctx.workspace)
    assert inv.env == {"EXTRA": "1", "CLAUDE_CONFIG_DIR": str(config)}
    assert inv.temp_dirs == [config] and config.is_dir() and not any(config.iterdir())
    assert config.parent == ctx.workspace.parent  # outside the workspace the agent edits


def test_claude_isolation_off_inherits_environment(tmp_path):
    spec = AgentSpec(adapter="claude-code", options={"executable": "x", "isolation": False})
    inv = ClaudeCodeAdapter().build(make_ctx(tmp_path, spec))
    assert inv.base_env is None and inv.temp_dirs == [] and "CLAUDE_CONFIG_DIR" not in inv.env


def _make_fake_python(bindir: Path, body_win: str, body_posix: str) -> None:
    bindir.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        (bindir / "python.cmd").write_text(f"@echo off\r\n{body_win}\r\n", encoding="utf-8")
    else:
        shim = bindir / "python"
        shim.write_text(f"#!/bin/sh\n{body_posix}\n", encoding="utf-8")
        shim.chmod(0o755)


def test_claude_isolated_python_warnings(tmp_path, monkeypatch):
    adapter = ClaudeCodeAdapter()
    venv = tmp_path / "venv"
    venv_bin = venv / ("Scripts" if os.name == "nt" else "bin")
    _make_fake_python(venv_bin, "echo Python 3.13.0", "echo 'Python 3.13.0'")
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv("VIRTUAL_ENV", str(venv))
    monkeypatch.setenv("PATH", os.pathsep.join([str(venv_bin), str(empty)]))

    # Stripping VIRTUAL_ENV leaves no python on the isolated PATH -> warn.
    spec = AgentSpec(adapter="claude-code")
    warns = adapter.check_warnings(spec)
    assert len(warns) == 1 and "no 'python'" in warns[0]

    # Passing VIRTUAL_ENV through keeps the venv python -> no warning.
    assert (
        adapter.check_warnings(
            AgentSpec(adapter="claude-code", options={"pass_env": ["VIRTUAL_ENV"]})
        )
        == []
    )

    # isolation = false is not isolated -> no warning.
    assert (
        adapter.check_warnings(AgentSpec(adapter="claude-code", options={"isolation": False})) == []
    )

    # Different major version (e.g. Python 2.7 on stderr, as Python 2 prints) -> warn.
    py2_dir = tmp_path / "py2"
    _make_fake_python(py2_dir, "echo Python 2.7.18 1>&2", "echo 'Python 2.7.18' >&2")
    monkeypatch.setenv("PATH", str(py2_dir))
    warns = adapter.check_warnings(spec)
    assert len(warns) == 1 and "Python 2.7" in warns[0] and "different major version" in warns[0]

    # Broken / stub python (e.g. Windows Store stub exiting non-zero) -> warn.
    stub_dir = tmp_path / "stub"
    _make_fake_python(stub_dir, "exit /b 49", "exit 49")
    monkeypatch.setenv("PATH", str(stub_dir))
    warns = adapter.check_warnings(spec)
    assert len(warns) == 1 and "not a working Python" in warns[0]

    # Same major version (via PATH or [agent.env].PATH) -> no warning.
    py3_dir = tmp_path / "py3"
    cur_major = sys.version_info.major
    _make_fake_python(py3_dir, f"echo Python {cur_major}.12.0", f"echo 'Python {cur_major}.12.0'")
    assert (
        adapter.check_warnings(AgentSpec(adapter="claude-code", env={"PATH": str(py3_dir)})) == []
    )
    monkeypatch.setenv("PATH", str(py3_dir))
    assert adapter.check_warnings(spec) == []


def test_claude_isolation_needs_a_credential(monkeypatch):
    for name in _AUTH_ENV:
        monkeypatch.delenv(name, raising=False)
    adapter = ClaudeCodeAdapter()

    def problem(**kw):
        options = {"executable": sys.executable, **kw.pop("options", {})}
        return adapter.check_available(AgentSpec(adapter="claude-code", options=options, **kw))

    assert "saved login" in problem()
    assert problem(options={"isolation": False}) is None
    assert problem(env={"ANTHROPIC_API_KEY": "test-key"}) is None
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "test-token")
    assert problem() is None
    assert "saved login" in problem(options={"bare": True})  # --bare ignores the OAuth token
    monkeypatch.delenv("CLAUDE_CODE_OAUTH_TOKEN")
    for provider in ("CLAUDE_CODE_USE_MANTLE", "CLAUDE_CODE_USE_ANTHROPIC_AWS"):
        assert problem(env={provider: "1"}) is None


def test_claude_isolation_refuses_instruction_files_above_workspaces(tmp_path):
    adapter = ClaudeCodeAdapter()
    spec = AgentSpec(adapter="claude-code")
    root = tmp_path / "a" / "b"
    above = set(instruction_files_above(tmp_path))  # whatever this machine has further up
    assert set(instruction_files_above(root)) == above
    dot_claude = tmp_path / "a" / ".claude"
    expected = {dot_claude / name for name in ("rules", "skills", "agents", "commands")}
    for path in expected:
        path.mkdir(parents=True)
    (tmp_path / "a" / "CLAUDE.md").write_text("x", encoding="utf-8")
    found = set(instruction_files_above(root)) - above
    assert found == expected | {tmp_path / "a" / "CLAUDE.md"}
    message = adapter.check_workspace_root(spec, root)
    assert str(tmp_path / "a" / "CLAUDE.md") in message and "workspace_root" in message
    off = AgentSpec(adapter="claude-code", options={"isolation": False})
    assert adapter.check_workspace_root(off, root) is None


def stream_with_init(**init) -> str:
    event = {"type": "system", "subtype": "init", "model": "m", "tools": ["Bash"], **init}
    result = {"type": "result", "subtype": "success", "is_error": False, "result": "OK"}
    return json.dumps(event) + "\n" + json.dumps(result) + "\n"


def test_claude_detects_memory_loaded_from_outside(tmp_path):
    home = Path.home()
    user_memory = str(home / ".claude" / "projects" / "C--Users-someone-x" / "memory")
    stdout = stream_with_init(
        memory_paths={"auto": user_memory, "user": [str(home / ".claude" / "CLAUDE.md")]},
        extra={"loaded": str(tmp_path / "ws" / "CLAUDE.md")},  # inside the workspace: fine
    )
    u = claude_parse(tmp_path, stdout)
    leaks = ["memory_paths.auto: ~/.../memory", "memory_paths.user: ~/.../CLAUDE.md"]
    assert u.agent_init["config_leaks"] == leaks
    assert u.infra_error.startswith("isolation breach") and "memory_paths.auto" in u.infra_error
    assert u.isolation_breach
    assert str(home) not in json.dumps(u.agent_init) and str(home) not in u.infra_error
    assert u.final_message == "OK"

    spec = AgentSpec(adapter="claude-code", options={"isolation": False})
    u = ClaudeCodeAdapter().parse(make_ctx(tmp_path, spec), proc_result(tmp_path, stdout))
    assert u.agent_init["config_leaks"] == leaks and u.infra_error is None  # recorded only
    assert not u.isolation_breach


def test_claude_private_config_dir_is_not_a_leak(tmp_path):
    config = config_dir(tmp_path / "ws")
    stdout = stream_with_init(
        memory_paths={"auto": str(config / "projects" / "p" / "memory")},
        cwd=str(tmp_path / "ws"),
        rules=str(tmp_path / "elsewhere" / ".claude" / "rules" / "r.md"),
    )
    u = claude_parse(tmp_path, stdout)
    [leak] = u.agent_init["config_leaks"]  # only the rule file outside the workspace
    assert leak.startswith("rules: ") and leak.endswith(".../r.md")
    stdout = stream_with_init(memory_paths={"auto": str(config / "projects" / "p" / "memory")})
    u = claude_parse(tmp_path, stdout)
    assert u.agent_init["config_leaks"] == [] and u.infra_error is None


def test_claude_transcript_of_another_workspace_is_not_a_breach(tmp_path):
    # Two sessions sharing an artifacts directory: this attempt reads the other's init event,
    # whose memory lies in the other trial's private config directory.
    other = tmp_path / "other-ws"
    memory = str(config_dir(other) / "projects" / "p" / "memory")
    stdout = stream_with_init(cwd=str(other), memory_paths={"auto": memory})
    u = claude_parse(tmp_path, stdout)
    assert not u.isolation_breach and u.leak_check == "unverified"
    assert "another process" in u.infra_error and str(tmp_path) not in u.infra_error
    # The same event in this attempt's own workspace is clean.
    ws = tmp_path / "ws"
    stdout = stream_with_init(cwd=str(ws), memory_paths={"auto": memory.replace("other-ws", "ws")})
    u = claude_parse(tmp_path, stdout)
    assert u.leak_check == "clean" and u.infra_error is None


def test_claude_instructions_loaded_hook_detects_leaks_and_clean(tmp_path):
    ws = tmp_path / "ws"
    art = tmp_path / "art"
    ws.mkdir(exist_ok=True)
    art.mkdir(exist_ok=True)
    outside = str(Path.home() / ".claude" / "CLAUDE.md")
    inside = str(ws / "CLAUDE.md")
    log = art / INSTRUCTIONS_LOG_FILE

    # Workspace-only instruction file with empty memory_paths -> clean.
    log.write_text(
        json.dumps({"file_path": inside, "memory_type": "Project"}) + "\n", encoding="utf-8"
    )
    assert read_instructions_loaded(log) == [{"file_path": inside, "memory_type": "Project"}]
    assert instruction_leaks(read_instructions_loaded(log), [ws]) == []
    # Even without memory_paths in init, a clean hook log verifies isolation.
    no_mem_init = json.dumps({"type": "system", "subtype": "init", "model": "m"}) + "\n"
    u = claude_parse(tmp_path, no_mem_init)
    assert u.leak_check == "clean" and u.infra_error is None

    # A parent/user CLAUDE.md reported by the hook is caught even when init memory_paths is clean.
    log.write_text(
        json.dumps({"file_path": inside, "memory_type": "Project"})
        + "\n"
        + json.dumps({"file_path": outside, "memory_type": "User"})
        + "\n",
        encoding="utf-8",
    )
    u = claude_parse(tmp_path, stream_with_init(memory_paths={}))
    assert u.leak_check == "leaked"
    assert u.isolation_breach
    assert u.agent_init["config_leaks"] == ["instructions_loaded.user: ~/.../CLAUDE.md"]
    assert "isolation breach" in u.infra_error and str(Path.home()) not in u.infra_error

    # With isolation = false, the leak is recorded without failing the trial.
    spec_off = AgentSpec(adapter="claude-code", options={"isolation": False})
    u_off = ClaudeCodeAdapter().parse(
        make_ctx(tmp_path, spec_off), proc_result(tmp_path, stream_with_init(memory_paths={}))
    )
    assert u_off.leak_check == "leaked" and not u_off.isolation_breach and u_off.infra_error is None
    assert u_off.agent_init["config_leaks"] == ["instructions_loaded.user: ~/.../CLAUDE.md"]

    # Even when init event is absent, a hook leak still triggers isolation_breach.
    u_no_init = claude_parse(tmp_path, fixture("claude_success.json"))
    assert u_no_init.leak_check == "leaked" and u_no_init.isolation_breach


def test_instructions_hook_script_handles_valid_and_malformed_stdin(tmp_path):
    from agent_ab.adapters.claude_code import _HOOK_SCRIPT

    log = tmp_path / "sub" / "loaded.jsonl"
    payload = json.dumps(
        {
            "file_path": str(tmp_path / "CLAUDE.md"),
            "memory_type": "Project",
            "load_reason": "session_start",
            "cwd": str(tmp_path),
            "ignored": 123,
        }
    )
    r = subprocess.run(
        [sys.executable, "-I", str(_HOOK_SCRIPT), str(log)],
        input=payload,
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode == 0 and r.stdout == "" and r.stderr == ""
    records = read_instructions_loaded(log)
    assert records == [
        {
            "file_path": str(tmp_path / "CLAUDE.md"),
            "memory_type": "Project",
            "load_reason": "session_start",
            "cwd": str(tmp_path),
        }
    ]
    # Malformed stdin never crashes or prints anything.
    r_bad = subprocess.run(
        [sys.executable, "-I", str(_HOOK_SCRIPT), str(log)],
        input="not json",
        capture_output=True,
        text=True,
        check=False,
    )
    assert r_bad.returncode == 0 and r_bad.stdout == "" and r_bad.stderr == ""
    assert len(read_instructions_loaded(log)) == 1


def fake_cli(tmp_path, body: str) -> str:
    path = tmp_path / "fake-cli"
    path.write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8")
    path.chmod(0o755)
    return str(path)


posix_only = pytest.mark.skipif(os.name == "nt", reason="uses a shell script as the CLI")


@posix_only
@pytest.mark.parametrize(
    "adapter, cls, output, expected",
    [
        ("claude-code", ClaudeCodeAdapter, "2.1.296 (Claude Code)", "2.1.296"),
        ("codex", CodexAdapter, "codex-cli 0.46.0", "0.46.0"),
        ("claude-code", ClaudeCodeAdapter, "weird build", "weird build"),
    ],
)
def test_version_hook(tmp_path, adapter, cls, output, expected):
    exe = fake_cli(tmp_path, f'[ "$1" = "--version" ] && echo "{output}"')
    spec = AgentSpec(adapter=adapter, options={"executable": exe})
    assert cls().version(spec) == expected


@posix_only
def test_version_hook_failures_return_none(tmp_path, monkeypatch):
    claude = ClaudeCodeAdapter()
    missing = AgentSpec(adapter="claude-code", options={"executable": str(tmp_path / "nope")})
    assert claude.version(missing) is None
    failing = AgentSpec(
        adapter="claude-code", options={"executable": fake_cli(tmp_path, "echo 1.2.3; exit 1")}
    )
    assert claude.version(failing) is None
    silent = AgentSpec(adapter="claude-code", options={"executable": fake_cli(tmp_path, "true")})
    assert claude.version(silent) is None
    monkeypatch.setattr(base, "_VERSION_TIMEOUT_S", 0.2)
    slow = AgentSpec(adapter="claude-code", options={"executable": fake_cli(tmp_path, "sleep 5")})
    assert claude.version(slow) is None
    assert MockAdapter().version(AgentSpec(adapter="mock")) is None


def test_claude_parse_real_success(tmp_path):
    # Captured from claude 2.1.287 (haiku, effort low); ids replaced.
    u = claude_parse(tmp_path, fixture("claude_real_success.json"))
    assert u.cost_usd == pytest.approx(0.0224563)
    assert (u.input_tokens, u.output_tokens) == (9, 55)
    assert (u.cache_read_tokens, u.cache_write_tokens) == (26523, 9760)
    assert u.turns == 1 and u.final_message == "OK" and u.infra_error is None


def test_claude_real_unknown_model_is_infra(tmp_path):
    # Real output for an unknown --model: is_error with api_error_status 404, zero cost.
    u = claude_parse(tmp_path, fixture("claude_real_unknown_model.json"), code=1)
    assert u.infra_error is not None and u.infra_error.startswith("API error 404")
    assert "selected model" in u.infra_error


@pytest.mark.parametrize(
    "status, infra",
    [
        (400, False),
        (401, True),
        (402, True),
        (404, True),
        (413, False),
        (429, True),
        (529, True),
        (None, True),
    ],
)
def test_claude_api_error_status(status, infra):
    obj = {
        "type": "result",
        "subtype": "success",
        "is_error": True,
        "result": "something went wrong",
        "api_error_status": status,
    }
    assert (parse_result_text(json.dumps(obj), "", 1).infra_error is not None) is infra


def test_claude_parse_wrong_types_ignored():
    obj = {
        "type": "result",
        "total_cost_usd": "1.0",
        "num_turns": True,
        "usage": {"input_tokens": "12", "output_tokens": -1},
        "result": 5,
    }
    u = parse_result_text(json.dumps(obj), "", 0)
    assert (u.cost_usd, u.turns, u.input_tokens, u.output_tokens, u.final_message) == (
        None,
        None,
        None,
        None,
        None,
    )


def test_claude_last_object_fallback():
    u = parse_result_text('{"a": 1}\n{"num_turns": 4}\n', "", 0)
    assert u.turns == 4


# --------------------------------------------------------------------------- codex


def codex_build(tmp_path, **kw):
    options = kw.pop("options", {})
    options.setdefault("executable", "nope-codex")
    spec = AgentSpec(adapter="codex", options=options, **kw)
    assert CodexAdapter().validate(spec) == []
    inv = CodexAdapter().build(make_ctx(tmp_path, spec, prompt="P"))
    assert inv.stdin == "P"
    for path in inv.temp_dirs:  # as the runner does after the agent exits
        path.rmdir()
    return inv.argv


def test_codex_minimal_argv(tmp_path):
    ws = str(tmp_path / "ws")
    assert codex_build(tmp_path) == [
        "nope-codex",
        "exec",
        "--json",
        "--skip-git-repo-check",
        "--ephemeral",
        "-C",
        ws,
        "--sandbox",
        "workspace-write",
        "-",
    ]


@pytest.mark.parametrize(
    "bypass, sandbox, model, effort, ignore, args",
    [
        c
        for c in itertools.product(
            [False, True],
            [None, "read-only"],
            [None, "gpt-5"],
            [None, "high"],
            [False, True],
            [(), ("--oss",)],
        )
        if not (c[0] and c[1])
    ],
)  # bypass + sandbox: see validate test
def test_codex_argv_combinations(tmp_path, bypass, sandbox, model, effort, ignore, args):
    options = {"bypass_sandbox": bypass, "ignore_user_config": ignore}
    if sandbox:
        options["sandbox"] = sandbox
    argv = codex_build(tmp_path, model=model, effort=effort, args=args, options=options)
    expected = [
        "nope-codex",
        "exec",
        "--json",
        "--skip-git-repo-check",
        "--ephemeral",
        "-C",
        str(tmp_path / "ws"),
    ]
    if bypass:
        expected.append("--dangerously-bypass-approvals-and-sandbox")
    else:
        expected += ["--sandbox", sandbox or "workspace-write"]
    if model:
        expected += ["-m", model]
    if effort:
        expected += ["-c", f"model_reasoning_effort={effort}"]
    if ignore:
        expected.append("--ignore-user-config")
    expected += [*args, "-"]
    assert argv == expected


@pytest.mark.parametrize(
    "kw, fragment",
    [
        ({"effort": "bogus"}, "effort"),
        ({"options": {"sandbox": "full"}}, "sandbox"),
        ({"options": {"bypass_sandbox": True, "sandbox": "read-only"}}, "mutually exclusive"),
        ({"options": {"ignore_user_config": "true"}}, "ignore_user_config"),
        ({"options": {"isolation": "yes"}}, "isolation"),
        ({"options": {"pass_env": "FOO"}}, "pass_env"),
        ({"options": {"pass_env": ["A=1"]}}, "pass_env"),
        ({"options": {"pass_env": ["FOO"], "isolation": False}}, "only applies"),
        ({"env": {"codex_home": "/x"}}, "CODEX_HOME"),
        ({"options": {"price_input_per_mtok": -1}}, "price_input_per_mtok"),
        ({"options": {"price_output_per_mtok": "2"}}, "price_output_per_mtok"),
        ({"options": {"permission_mode": "plan"}}, "unknown option"),
    ],
)
def test_codex_validate_errors(kw, fragment):
    problems = CodexAdapter().validate(AgentSpec(adapter="codex", **kw))
    assert any(fragment in p for p in problems), problems


PRICES = {
    "price_input_per_mtok": 1.25,
    "price_cached_input_per_mtok": 0.125,
    "price_output_per_mtok": 10.0,
}


def test_codex_parse_success_with_cost():
    u = parse_events(fixture("codex_success.jsonl"), "", 0, PRICES)
    assert u.turns == 1
    assert u.final_message == "Fixed slugify to collapse separators."
    assert (u.input_tokens, u.cache_read_tokens, u.output_tokens) == (315, 24448, 122)
    expected = (315 * 1.25 + 24448 * 0.125 + 122 * 10.0) / 1e6
    assert u.cost_usd == pytest.approx(expected)
    assert u.infra_error is None


def test_codex_cost_needs_prices():
    assert parse_events(fixture("codex_success.jsonl"), "", 0, {}).cost_usd is None
    partial = {k: v for k, v in PRICES.items() if k != "price_cached_input_per_mtok"}
    # Cached tokens present but no cached price: refuse to guess.
    assert parse_events(fixture("codex_success.jsonl"), "", 0, partial).cost_usd is None


def test_codex_multi_turn_and_malformed_lines():
    u = parse_events(fixture("codex_multi_turn.jsonl"), "", 0, PRICES)
    assert u.turns == 2
    assert (u.input_tokens, u.cache_read_tokens, u.output_tokens) == (2000, 2000, 400)
    assert u.final_message == "second"


def test_codex_turn_failed_rate_limit_is_infra():
    u = parse_events(fixture("codex_turn_failed.jsonl"), "", 1, {})
    assert u.infra_error is not None and "429" in u.infra_error
    assert u.turns == 0


def test_codex_turn_failed_other_is_agent_failure():
    u = parse_events(fixture("codex_agent_failed.jsonl"), "", 1, {})
    assert u.infra_error is None
    assert u.final_message == "model produced an invalid tool call"


def test_codex_recovered_error_is_not_infra():
    u = parse_events(fixture("codex_recovered.jsonl"), "", 0, PRICES)
    assert u.infra_error is None and u.final_message == "done" and u.turns == 1


def test_codex_parse_real_success():
    # Captured from codex-cli 0.162.0; adds cache_write_input_tokens and reasoning_output_tokens.
    u = parse_events(fixture("codex_real_success.jsonl"), "", 0, PRICES)
    assert u.turns == 1 and u.final_message == "OK" and u.infra_error is None
    assert (u.input_tokens, u.cache_read_tokens, u.output_tokens) == (4766, 9984, 5)
    assert u.cache_write_tokens == 0


def test_codex_real_unsupported_model_is_infra():
    # The leading "Model metadata ... not found" item is only a warning and is ignored.
    u = parse_events(fixture("codex_real_unsupported_model.jsonl"), "", 1, {})
    assert u.infra_error is not None and "not supported" in u.infra_error
    assert u.turns == 0


def test_codex_real_sandbox_failure_is_infra():
    # Every command was rejected by the Windows sandbox; the turn itself "completed".
    stderr = fixture("codex_real_sandbox_failed.stderr")
    u = parse_events(fixture("codex_real_sandbox_failed.jsonl"), stderr, 0, {})
    assert u.infra_error is not None and "setup refresh had errors" in u.infra_error
    assert u.infra_error.startswith("codex sandbox could not run commands")
    assert u.turns == 1 and u.output_tokens == 1183


def test_codex_sandbox_noise_after_working_commands_is_not_infra():
    events = fixture("codex_success.jsonl").replace('"exit_code":null', '"exit_code":0')
    stderr = fixture("codex_real_sandbox_failed.stderr")
    assert parse_events(events, stderr, 0, {}).infra_error is None


@pytest.mark.parametrize("effort", ["low", "max", "ultra"])
def test_codex_valid_efforts(effort):
    assert CodexAdapter().validate(AgentSpec(adapter="codex", effort=effort)) == []


def test_codex_no_events_nonzero_exit_is_infra(tmp_path):
    spec = AgentSpec(adapter="codex")
    res = proc_result(
        tmp_path,
        (FIXTURES / "claude_garbage.txt").read_bytes(),
        "Error: unexpected argument",
        code=2,
    )
    u = CodexAdapter().parse(make_ctx(tmp_path, spec), res)
    assert "code 2" in u.infra_error and "unexpected argument" in u.infra_error


def test_codex_empty_output_exit_zero():
    u = parse_events("", "", 0, {})
    assert u.infra_error is None and u.turns is None and u.cost_usd is None


# --------------------------------------------------------------------------- codex isolation


def test_codex_isolation_env_and_home_dir(tmp_path, monkeypatch):
    venv = tmp_path / "venv"
    venv_bin = venv / ("Scripts" if os.name == "nt" else "bin")
    other = tmp_path / "tools"
    monkeypatch.setenv("PATH", os.pathsep.join([str(venv_bin), str(other)]))
    monkeypatch.setenv("VIRTUAL_ENV", str(venv))
    for name in (
        "CODEX_HOME",
        "CODEX_SQLITE_HOME",
        "ANTHROPIC_API_KEY",
        "CLAUDECODE",
        "PYTHONHOME",
    ):
        monkeypatch.setenv(name, "leaked")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("OPENAI_CUSTOM_HEADER", "ok")
    monkeypatch.setenv("LC_ALL", "C")
    monkeypatch.setenv("MY_TOOL_HOME", "kept")
    spec = AgentSpec(
        adapter="codex",
        env={"EXTRA": "1"},
        options={"executable": "x-codex", "pass_env": ["my_tool_home"]},
    )
    assert CodexAdapter().validate(spec) == []
    ctx = make_ctx(tmp_path, spec)
    inv = CodexAdapter().build(ctx)

    base_env = {k.upper(): v for k, v in inv.base_env.items()}
    for name in (
        "CODEX_HOME",
        "CODEX_SQLITE_HOME",
        "ANTHROPIC_API_KEY",
        "CLAUDECODE",
        "PYTHONHOME",
    ):
        assert name not in base_env
    assert "VIRTUAL_ENV" not in base_env
    assert base_env["PATH"] == str(other)
    assert base_env["OPENAI_API_KEY"] == "sk-test"
    assert base_env["OPENAI_CUSTOM_HEADER"] == "ok"
    assert base_env["LC_ALL"] == "C"
    assert base_env["MY_TOOL_HOME"] == "kept"
    home = codex_home_dir(ctx.workspace)
    assert inv.env == {"EXTRA": "1", "CODEX_HOME": str(home)}
    assert inv.temp_dirs == [home] and home.is_dir() and not any(home.iterdir())
    assert home.parent == ctx.workspace.parent


def test_codex_isolation_off_inherits_environment(tmp_path):
    spec = AgentSpec(adapter="codex", options={"executable": "x-codex", "isolation": False})
    inv = CodexAdapter().build(make_ctx(tmp_path, spec))
    assert inv.base_env is None and inv.temp_dirs == [] and "CODEX_HOME" not in inv.env


def test_codex_isolation_needs_a_credential(monkeypatch):
    for name in _CODEX_AUTH_ENV:
        monkeypatch.delenv(name, raising=False)
    adapter = CodexAdapter()

    def problem(**kw):
        options = {"executable": sys.executable, **kw.pop("options", {})}
        return adapter.check_available(AgentSpec(adapter="codex", options=options, **kw))

    assert "saved login" in problem()
    assert problem(options={"isolation": False}) is None
    assert problem(env={"OPENAI_API_KEY": "sk-test"}) is None
    monkeypatch.setenv("CODEX_API_KEY", "sk-codex")
    assert problem() is None
    monkeypatch.delenv("CODEX_API_KEY")
    assert problem(env={"AZURE_OPENAI_API_KEY": "az-key"}) is None


def test_codex_isolation_refuses_instruction_files_above_workspaces(tmp_path):
    adapter = CodexAdapter()
    spec = AgentSpec(adapter="codex")
    root = tmp_path / "a" / "b"
    above = set(codex_instruction_files_above(tmp_path))
    assert set(codex_instruction_files_above(root)) == above
    dot_codex = tmp_path / "a" / ".codex"
    dot_codex.mkdir(parents=True)
    (tmp_path / "a" / "AGENTS.md").write_text("x", encoding="utf-8")
    (dot_codex / "config.toml").write_text("", encoding="utf-8")
    found = set(codex_instruction_files_above(root)) - above
    assert found == {tmp_path / "a" / "AGENTS.md", dot_codex / "config.toml"}
    message = adapter.check_workspace_root(spec, root)
    assert str(tmp_path / "a" / "AGENTS.md") in message and "workspace_root" in message
    off = AgentSpec(adapter="codex", options={"isolation": False})
    assert adapter.check_workspace_root(off, root) is None


def test_codex_isolated_python_warnings(tmp_path, monkeypatch):
    adapter = CodexAdapter()
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.delenv("VIRTUAL_ENV", raising=False)
    monkeypatch.setenv("PATH", str(empty))
    warns = adapter.check_warnings(AgentSpec(adapter="codex"))
    assert len(warns) == 1 and "no 'python'" in warns[0]
    assert adapter.check_warnings(AgentSpec(adapter="codex", options={"isolation": False})) == []


# --------------------------------------------------------------------------- command


def test_expand_placeholders():
    vals = {"a": "1", "b": "two"}
    assert _expand("x{a}-{b}", vals) == "x1-two"
    assert _expand("{{a}} {{{a}}}", vals) == "{a} {1}"
    with pytest.raises(ConfigError, match="unknown placeholder"):
        _expand("{nope}", vals)
    with pytest.raises(ConfigError, match="unbalanced"):
        _expand("{a", vals)


def test_command_build_expands_and_writes_prompt(tmp_path):
    spec = AgentSpec(
        adapter="command",
        model="m1",
        effort="e1",
        command=(
            "{python}",
            "-c",
            "pass",
            "{prompt_file}",
            "{prompt}",
            "{workspace}",
            "{artifacts}",
            "{model}",
            "{effort}",
            "{seed}",
            "{{lit}}",
        ),
    )
    assert CommandAdapter().validate(spec) == []
    ctx = make_ctx(tmp_path, spec, prompt="hello\nworld")
    inv = CommandAdapter().build(ctx)
    prompt_file = ctx.artifacts / "prompt.md"
    assert prompt_file.read_bytes() == b"hello\nworld\n"
    assert Path(inv.argv[0]).resolve() == Path(sys.executable).resolve()
    assert inv.argv[1:] == [
        "-c",
        "pass",
        str(prompt_file),
        "hello\nworld",
        str(ctx.workspace),
        str(ctx.artifacts),
        "m1",
        "e1",
        "42",
        "{lit}",
    ]
    assert inv.stdin is None


def test_command_stdin_option(tmp_path):
    spec = AgentSpec(adapter="command", command=("tool",), options={"stdin": True})
    assert CommandAdapter().build(make_ctx(tmp_path, spec, prompt="p")).stdin == "p"


def test_command_shell_option_runs(tmp_path):
    spec = AgentSpec(
        adapter="command",
        options={"shell": True},
        command=("{python}", "-c", '"print(1+1)"', ">", "{artifacts}/out.txt"),
    )
    inv = CommandAdapter().build(make_ctx(tmp_path, spec))
    assert inv.argv[0] != "{python}"
    subprocess.run(inv.argv, cwd=inv.cwd, check=True, timeout=30)
    assert (tmp_path / "art" / "out.txt").read_text().strip() == "2"


@pytest.mark.parametrize(
    "kw, fragment",
    [
        ({}, "requires a non-empty"),
        ({"command": ()}, "requires a non-empty"),
        ({"command": ("x", "{bogus}")}, "unknown placeholder"),
        ({"command": ("x", "{")}, "unbalanced"),
        ({"command": ("x",), "options": {"stdin": "yes"}}, "stdin"),
        ({"command": ("x",), "options": {"shell": 1}}, "shell"),
        ({"command": ("x",), "options": {"timeout": 1}}, "unknown option"),
    ],
)
def test_command_validate_errors(kw, fragment):
    problems = CommandAdapter().validate(AgentSpec(adapter="command", **kw))
    assert any(fragment in p for p in problems), problems


def test_command_check_available():
    a = CommandAdapter()
    assert a.check_available(AgentSpec(adapter="command", command=("{python}",))) is None
    assert a.check_available(AgentSpec(adapter="command", command=(sys.executable,))) is None
    assert "not found" in a.check_available(AgentSpec(adapter="command", command=("nope-xyz",)))


def test_usage_json_contract(tmp_path):
    path = tmp_path / "usage.json"
    path.write_text(
        json.dumps(
            {
                "cost_usd": 0.5,
                "input_tokens": 10,
                "output_tokens": "20",
                "cache_read_tokens": 1.5,
                "cache_write_tokens": True,
                "turns": 3,
                "final_message": "hi",
                "infra_error": 7,
                "extra": "ignored",
            }
        ),
        encoding="utf-8",
    )
    u = _read_usage_file(path)
    assert (u.cost_usd, u.input_tokens, u.turns, u.final_message) == (0.5, 10, 3, "hi")
    assert u.output_tokens is None and u.cache_read_tokens is None
    assert u.cache_write_tokens is None and u.infra_error is None


@pytest.mark.parametrize(
    "content", ["", "not json", "[1, 2]", '{"cost_usd": "NaN"}', '{"cost_usd": -1}']
)
def test_usage_json_garbage(tmp_path, content):
    path = tmp_path / "usage.json"
    path.write_text(content, encoding="utf-8")
    u = _read_usage_file(path)
    assert u.cost_usd is None and u.infra_error is None


def test_command_parse(tmp_path):
    spec = AgentSpec(adapter="command", command=("x",))
    ctx = make_ctx(tmp_path, spec)
    res = proc_result(tmp_path, code=5)
    assert CommandAdapter().parse(ctx, res).infra_error is None  # non-zero exit is not infra
    (ctx.artifacts / "usage.json").write_text('{"infra_error": "quota"}', encoding="utf-8")
    assert CommandAdapter().parse(ctx, res).infra_error == "quota"


def test_command_end_to_end(tmp_path):
    script = (
        "import json,pathlib,sys; a=pathlib.Path(sys.argv[1]);"
        "p=(a/'prompt.md').read_text(encoding='utf-8');"
        "(a/'usage.json').write_text(json.dumps(dict(cost_usd=0.25,final_message=p)))"
    )
    spec = AgentSpec(adapter="command", command=("{python}", "-c", script, "{artifacts}"))
    ctx = make_ctx(tmp_path, spec, prompt="say hi")
    inv = CommandAdapter().build(ctx)
    cp = subprocess.run(inv.argv, cwd=inv.cwd, timeout=30)
    u = CommandAdapter().parse(ctx, proc_result(tmp_path, code=cp.returncode))
    assert (u.cost_usd, u.final_message) == (0.25, "say hi\n")


# --------------------------------------------------------------------------- mock


@pytest.mark.parametrize(
    "options, fragment",
    [
        ({"solve_rate": 1.5}, "solve_rate"),
        ({"crash_rate": -0.1}, "crash_rate"),
        ({"infra_error_rate": "0"}, "infra_error_rate"),
        ({"cost_usd": [0.5, 0.1]}, "cost_usd"),
        ({"cost_usd": [0.1]}, "cost_usd"),
        ({"duration_s": -1}, "duration_s"),
        ({"tokens": 1.5}, "tokens"),
        ({"fail_mode": "explode"}, "fail_mode"),
        ({"task_rates": {"t1": 2}}, "task_rates"),
        ({"task_rates": [0.5]}, "task_rates"),
        ({"bogus": 1}, "unknown option"),
    ],
)
def test_mock_validate_errors(options, fragment):
    problems = MockAdapter().validate(AgentSpec(adapter="mock", options=options))
    assert any(fragment in p for p in problems), problems


def test_mock_validate_ok():
    spec = AgentSpec(
        adapter="mock",
        options={
            "solve_rate": 0.3,
            "cost_usd": [0.01, 0.05],
            "duration_s": 0,
            "tokens": 500,
            "fail_mode": "break",
            "task_rates": {"t1": 1.0},
            "crash_rate": 0.1,
            "infra_error_rate": 0.05,
        },
    )
    assert MockAdapter().validate(spec) == []


def test_mock_adapter_end_to_end(tmp_path):
    solution = tmp_path / "solution"
    solution.mkdir()
    (solution / "fixed.py").write_text("VALUE = 1\n", encoding="utf-8")
    spec = AgentSpec(adapter="mock", options={"solve_rate": 1.0, "cost_usd": 0.02})
    ctx = make_ctx(tmp_path, spec, solution=solution)
    inv = MockAdapter().build(ctx)
    assert inv.argv[:3] == [sys.executable, "-m", "agent_ab.mock_agent"]
    env = {**os.environ, **inv.env}
    cp = subprocess.run(inv.argv, cwd=inv.cwd, env=env, timeout=60, capture_output=True)
    assert cp.returncode == 0, cp.stderr
    assert (ctx.workspace / "fixed.py").read_text(encoding="utf-8") == "VALUE = 1\n"
    u = MockAdapter().parse(ctx, proc_result(tmp_path, code=0))
    assert u.cost_usd == pytest.approx(0.02) and u.infra_error is None and u.input_tokens


def test_mock_check_available():
    assert MockAdapter().check_available(AgentSpec(adapter="mock")) is None


def test_mock_rejects_args():
    problems = MockAdapter().validate(AgentSpec(adapter="mock", args=("--verbose",)))
    assert any("does not accept 'args'" in p for p in problems), problems
    assert MockAdapter().validate(AgentSpec(adapter="mock", args=())) == []


# --------------------------------------------------------------------------- command prompt file


def test_command_keeps_existing_identical_prompt_file(tmp_path):
    spec = AgentSpec(adapter="command", command=("tool", "{prompt_file}"))
    ctx = make_ctx(tmp_path, spec, prompt="same")
    path = ctx.artifacts / "prompt.md"
    path.write_bytes(b"same\n")  # what the runner writes
    os.utime(path, ns=(1_000_000_000, 1_000_000_000))
    CommandAdapter().build(ctx)
    assert path.stat().st_mtime_ns == 1_000_000_000
    assert path.read_bytes() == b"same\n"


def test_command_rewrites_different_prompt_file(tmp_path):
    spec = AgentSpec(adapter="command", command=("tool", "{prompt_file}"))
    ctx = make_ctx(tmp_path, spec, prompt="new")
    (ctx.artifacts / "prompt.md").write_bytes(b"stale")
    CommandAdapter().build(ctx)
    assert (ctx.artifacts / "prompt.md").read_bytes() == b"new\n"


# --------------------------------------------------------------------------- command shell mode


@pytest.mark.parametrize("item", ["{prompt}", "--msg={prompt}", "x{prompt}y"])
def test_command_shell_rejects_prompt_placeholder(item):
    spec = AgentSpec(adapter="command", command=("tool", item), options={"shell": True})
    problems = CommandAdapter().validate(spec)
    assert any("{prompt} cannot be used with shell = true" in p for p in problems), problems
    assert any("{prompt_file}" in p for p in problems)


def test_command_shell_allows_prompt_file_and_literal_braces():
    for command in (("tool", "{prompt_file}"), ("tool", "{{prompt}}")):
        spec = AgentSpec(adapter="command", command=command, options={"shell": True})
        assert CommandAdapter().validate(spec) == []
    # Without shell mode {prompt} stays allowed.
    assert CommandAdapter().validate(AgentSpec(adapter="command", command=("t", "{prompt}"))) == []


def test_command_shell_rejects_newline_in_value(tmp_path):
    spec = AgentSpec(
        adapter="command", model="a\nb", command=("tool", "{model}"), options={"shell": True}
    )
    with pytest.raises(AdapterError, match="newline"):
        CommandAdapter().build(make_ctx(tmp_path, spec))
    # Unused placeholders are not checked.
    ok = AgentSpec(adapter="command", model="a\nb", command=("tool",), options={"shell": True})
    CommandAdapter().build(make_ctx(tmp_path, ok))


@pytest.mark.parametrize("value", ["100%", "%USERNAME%", "hi!", 'say "x"'])
def test_command_shell_rejects_cmd_expansion_on_windows(tmp_path, monkeypatch, value):
    monkeypatch.setattr(command_mod, "IS_WINDOWS", True)
    spec = AgentSpec(
        adapter="command", model=value, command=("tool", "{model}"), options={"shell": True}
    )
    with pytest.raises(AdapterError, match="cmd.exe"):
        CommandAdapter().build(make_ctx(tmp_path, spec))
    monkeypatch.setattr(command_mod, "IS_WINDOWS", False)
    CommandAdapter().build(make_ctx(tmp_path, spec))


def test_command_shell_keeps_metacharacters_literal(tmp_path):
    out = tmp_path / "out.txt"
    marker = tmp_path / "pwned.txt"
    value = f"a&b|c^d<e>f & echo x>{marker}"
    script = "import sys; open(sys.argv[1], 'w', encoding='utf-8').write(sys.argv[2])"
    spec = AgentSpec(
        adapter="command",
        model=value,
        options={"shell": True},
        command=("{python}", "-c", f'"{script}"', str(out), "{model}"),
    )
    inv = CommandAdapter().build(make_ctx(tmp_path, spec))
    subprocess.run(inv.argv, cwd=inv.cwd, check=True, timeout=30)
    assert out.read_text(encoding="utf-8") == value
    assert not marker.exists()


# --------------------------------------------------------------------------- Windows batch shims


@pytest.mark.parametrize("ch", list('&|<>^%!"\r\n'))
def test_batch_argv_problems_flags_each_character(ch):
    problems = base.batch_argv_problems(["C:/bin/claude.CMD", "-p", f"a{ch}b"])
    assert len(problems) == 1
    assert "batch file" in problems[0] and "native executable" in problems[0]


def test_batch_argv_problems_ignores_safe_and_non_batch():
    assert base.batch_argv_problems(["x.cmd", "-p", "C:/Program Files/a b", "k=v", "(x)"]) == []
    assert base.batch_argv_problems(["claude.exe", "a&b", "100%"]) == []
    assert base.batch_argv_problems(["claude", "a&b"]) == []
    assert base.batch_argv_problems([]) == []
    assert base.batch_argv_problems(["run.bat", "a&b"])
    # The executable path itself is not re-parsed as an argument.
    assert base.batch_argv_problems(["C:/odd&dir/run.cmd", "ok"]) == []


def test_check_batch_argv_only_on_windows(monkeypatch):
    monkeypatch.setattr(base, "IS_WINDOWS", True)
    with pytest.raises(AdapterError, match="batch file"):
        base.check_batch_argv(["claude.cmd", "%USERNAME%"])
    base.check_batch_argv(["claude.cmd", "plain"])
    monkeypatch.setattr(base, "IS_WINDOWS", False)
    base.check_batch_argv(["claude.cmd", "%USERNAME%"])
    assert base.batch_argv_issue(["claude.cmd", "%USERNAME%"]) is None


def fake_shim(tmp_path: Path, name: str) -> Path:
    """A ``.cmd`` that records its argv as JSON, like an npm shim forwarding ``%*``."""
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    (bindir / "dump.py").write_text(
        "import json, os, sys\n"
        "with open(os.path.join(os.path.dirname(__file__), 'argv.json'), 'w') as f:\n"
        "    json.dump(sys.argv[1:], f)\n"
        "sys.stdin.read()\n",
        encoding="utf-8",
    )
    shim = bindir / name
    shim.write_text(f'@"{sys.executable}" "%~dp0dump.py" %*\r\n', encoding="utf-8", newline="")
    shim.chmod(0o755)
    return shim


@pytest.fixture
def windows(monkeypatch):
    monkeypatch.setattr(base, "IS_WINDOWS", True)
    monkeypatch.setattr(command_mod, "IS_WINDOWS", True)


def test_claude_batch_shim_checked_up_front(tmp_path, windows, monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "test-token")  # isolation needs a credential
    shim = str(fake_shim(tmp_path, "claude.cmd"))
    a = ClaudeCodeAdapter()
    ok = AgentSpec(
        adapter="claude-code",
        model="sonnet",
        options={"executable": shim, "append_system_prompt": "a & b\n100%"},
    )
    assert a.check_available(ok) is None  # the system prompt goes through a file
    for spec in (
        AgentSpec(adapter="claude-code", model="x&y", options={"executable": shim}),
        AgentSpec(adapter="claude-code", args=("--foo=%PATH%",), options={"executable": shim}),
    ):
        msg = a.check_available(spec)
        assert msg and msg.startswith("claude-code:") and "batch file" in msg, msg


def test_claude_batch_shim_rejects_unsafe_artifacts_path(tmp_path, windows):
    shim = str(fake_shim(tmp_path, "claude.cmd"))
    spec = AgentSpec(
        adapter="claude-code", options={"executable": shim, "append_system_prompt": "hi"}
    )
    (tmp_path / "100%").mkdir()
    ctx = make_ctx(tmp_path / "100%", spec)
    with pytest.raises(AdapterError, match="batch file"):
        ClaudeCodeAdapter().build(ctx)


def test_codex_batch_shim_checked(tmp_path, windows, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")  # isolation needs a credential
    shim = str(fake_shim(tmp_path, "codex.cmd"))
    a = CodexAdapter()
    assert a.check_available(AgentSpec(adapter="codex", options={"executable": shim})) is None
    bad = AgentSpec(adapter="codex", args=("-c", "x=a|b"), options={"executable": shim})
    assert "batch file" in a.check_available(bad)
    spec = AgentSpec(adapter="codex", options={"executable": shim})
    (tmp_path / "a&b").mkdir()
    (tmp_path / "plain").mkdir()
    with pytest.raises(AdapterError, match="batch file"):
        a.build(make_ctx(tmp_path / "a&b", spec))
    a.build(make_ctx(tmp_path / "plain", spec))


def test_command_batch_shim_checked(tmp_path, windows):
    shim = str(fake_shim(tmp_path, "tool.cmd"))
    a = CommandAdapter()
    msg = a.check_available(AgentSpec(adapter="command", command=(shim, "{prompt}")))
    assert msg and "{prompt} cannot be passed safely" in msg
    assert "batch file" in a.check_available(AgentSpec(adapter="command", command=(shim, "a&b")))
    assert a.check_available(AgentSpec(adapter="command", command=(shim, "{prompt_file}"))) is None
    spec = AgentSpec(adapter="command", command=(shim, "{model}"), model="x^y")
    with pytest.raises(AdapterError, match="batch file"):
        a.build(make_ctx(tmp_path, spec))


@pytest.mark.skipif(os.name != "nt", reason="needs cmd.exe")
def test_claude_batch_shim_end_to_end(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "test-token")  # isolation needs a credential
    shim = fake_shim(tmp_path, "claude.cmd")
    marker = tmp_path / "pwned.txt"
    text = f'Line one.\nUse %USERNAME% & echo INJECTED>{marker}\n"quoted" ^ !x!'
    spec = AgentSpec(
        adapter="claude-code",
        model="sonnet",
        options={"executable": str(shim), "append_system_prompt": text},
    )
    assert ClaudeCodeAdapter().check_available(spec) is None
    ctx = make_ctx(tmp_path, spec)
    inv = ClaudeCodeAdapter().build(ctx)
    assert text not in inv.argv
    subprocess.run(inv.argv, cwd=inv.cwd, input=inv.stdin, text=True, check=True, timeout=30)
    got = json.loads((shim.parent / "argv.json").read_text(encoding="utf-8"))
    assert got == inv.argv[1:]
    path = got[got.index("--append-system-prompt-file") + 1]
    assert Path(path).read_bytes().decode("utf-8") == text
    assert not marker.exists()


@pytest.mark.skipif(os.name != "nt", reason="needs cmd.exe")
def test_real_windows_flag_matches_platform():
    assert base.IS_WINDOWS is True and command_mod.IS_WINDOWS is True


def test_claude_reports_its_system_prompt_file_as_an_instruction_file(tmp_path):
    spec = AgentSpec(
        adapter="claude-code",
        options={"executable": "definitely-not-a-real-claude", "append_system_prompt": "Hi."},
    )
    inv = ClaudeCodeAdapter().build(make_ctx(tmp_path, spec, prompt="x"))
    assert [p.name for p in inv.instruction_files] == [SYSTEM_PROMPT_FILE]
    plain = AgentSpec(adapter="claude-code", options={"executable": "definitely-not-a-real-claude"})
    (tmp_path / "plain").mkdir()
    ctx = make_ctx(tmp_path / "plain", plain, prompt="x")
    assert ClaudeCodeAdapter().build(ctx).instruction_files == []

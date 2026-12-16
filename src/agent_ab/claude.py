"""Run one isolated Claude Code trial outside an experiment: a stable public API.

Studies that need ``claude -p`` but not agent-ab's experiment runner (their own task loop,
grading or analysis) call :func:`run` instead of copying the isolation, process handling and
output parsing. It is the code path every ``claude-code`` trial of ``agent-ab run`` takes, so
fixes reach both. What is stable and how versions change is in ``docs/api.md``.

Example::

    from agent_ab import claude

    result = claude.run("Fix the failing test.", workspace="ws", artifacts="logs/t1",
                        model="claude-haiku-5-5", max_budget_usd=1.0, timeout_s=900)
    if result.failure in (None, "agent_error"):
        print(result.usage.cost_usd, result.usage.final_message)

Isolation (on by default) gives the agent an empty config directory beside its workspace, an
allow-listed environment and a check of its init event for memory loaded from elsewhere; it
refuses to start when instruction files sit in a parent of the workspace or no credential is
set. See ``docs/adapters.md#isolation``.
"""

from __future__ import annotations

import contextlib
import json
import os
import tempfile
import threading
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from agent_ab.adapters.base import read_text
from agent_ab.adapters.claude_code import (
    _AUTH_ENV,
    _BARE_UNREAD,
    ClaudeCodeAdapter,
    config_leaks,
    find_init,
    instruction_files_above,
    instruction_leaks,
    isolated_env,
    scrub_init,
    summarise_init,
)
from agent_ab.adapters.claude_code import (
    parse_result_text as _parse_result_text,
)
from agent_ab.errors import AgentABError
from agent_ab.model import AgentSpec, AgentUsage, Arm, Task, TrialContext
from agent_ab.proc import build_env, run_process
from agent_ab.workspace import Workspace, default_workspace_root, destroy_workspace

__all__ = [
    "FAILURES",
    "AgentUsage",
    "SetupError",
    "TrialResult",
    "assistant_texts",
    "config_leaks",
    "find_init",
    "instruction_files_above",
    "instruction_leaks",
    "isolated_env",
    "iter_events",
    "parse_output",
    "run",
    "scrub_init",
    "summarise_init",
    "tool_uses",
]

#: Values of :attr:`TrialResult.failure`, from the machine's side to the agent's.
FAILURES = ("start_error", "isolation_breach", "infra_error", "timeout", "agent_error")

_ADAPTER = ClaudeCodeAdapter()
_STDOUT_LIMIT = 16 * 1024 * 1024
_HEAD_LIMIT = 1024 * 1024
TRANSCRIPT = "agent.stdout"
STDERR = "agent.stderr"


class SetupError(AgentABError):
    """The trial was refused before the agent started: invalid options, no executable, no
    credential for an isolated agent, or instruction files above the workspace. Nothing ran."""


@dataclass(frozen=True)
class TrialResult:
    """What one ``claude -p`` run did. Unknown values are None."""

    exit_code: int | None  # None when the process did not start or was killed on timeout
    timed_out: bool
    duration_s: float
    usage: AgentUsage  # cost, tokens, turns, final message, models, init summary, leak check
    start_error: str | None = None  # the executable could not be launched
    transcript: Path | None = None  # stream-json stdout; None when artifacts were not kept
    stderr: Path | None = None
    # The CLI's own final ``result`` event, as printed (its schema is Claude Code's, not
    # agent-ab's): ``subtype``, ``is_error``, ``api_error_status``, ``session_id``,
    # ``permission_denials``, ``structured_output``, ...
    result_event: dict[str, Any] | None = field(default=None, repr=False)

    @property
    def failure(self) -> str | None:
        """None for a run that finished without error, else one of :data:`FAILURES`.

        ``start_error``, ``isolation_breach`` and ``infra_error`` are the machine's, the
        account's or the provider's: retry or exclude them. ``timeout`` and ``agent_error``
        (out of turns or budget, a request the agent's work made invalid, any other error the
        CLI reported without blaming the infrastructure) belong to the agent: count them.
        """
        if self.start_error is not None:
            return "start_error"
        if self.usage.isolation_breach:
            return "isolation_breach"
        if self.usage.infra_error is not None:
            return "infra_error"
        if self.timed_out:
            return "timeout"
        event = self.result_event or {}
        if self.exit_code != 0 or event.get("is_error") is True:
            return "agent_error"
        return None


def _spec(
    *,
    model: str | None,
    effort: str | None,
    executable: str,
    permission_mode: str,
    max_budget_usd: float | None,
    max_turns: int | None,
    setting_sources: str | None,
    append_system_prompt: str | None,
    strict_mcp_config: bool,
    bare: bool,
    safe_mode: bool,
    isolation: bool,
    pass_env: Sequence[str],
    env: Mapping[str, str],
    extra_args: Sequence[str],
) -> AgentSpec:
    options: dict[str, Any] = {
        "executable": executable,
        "permission_mode": permission_mode,
        "strict_mcp_config": strict_mcp_config,
        "bare": bare,
        "safe_mode": safe_mode,
        "isolation": isolation,
        "capture_init": True,
    }
    if max_budget_usd is not None:
        options["max_budget_usd"] = max_budget_usd
    if max_turns is not None:
        options["max_turns"] = max_turns
    if setting_sources is not None:
        options["setting_sources"] = setting_sources
    if append_system_prompt is not None:
        options["append_system_prompt"] = append_system_prompt
    if pass_env:
        options["pass_env"] = list(pass_env)
    return AgentSpec(
        adapter="claude-code",
        model=model,
        effort=effort,
        args=tuple(extra_args),
        env={str(k): str(v) for k, v in env.items()},
        options=options,
    )


def run(
    prompt: str,
    *,
    workspace: str | os.PathLike[str] | None = None,
    artifacts: str | os.PathLike[str] | None = None,
    model: str | None = None,
    effort: str | None = None,
    executable: str | Sequence[str] = "claude",
    timeout_s: float | None = 1800.0,
    permission_mode: str = "bypassPermissions",
    max_budget_usd: float | None = None,
    max_turns: int | None = None,
    setting_sources: str | None = None,
    append_system_prompt: str | None = None,
    strict_mcp_config: bool = True,
    bare: bool = False,
    safe_mode: bool = False,
    isolation: bool = True,
    pass_env: Sequence[str] = (),
    env: Mapping[str, str] | None = None,
    base_env: Mapping[str, str] | None = None,
    extra_args: Sequence[str] = (),
    cancel: threading.Event | None = None,
) -> TrialResult:
    """Run ``claude -p`` once with ``prompt`` on stdin and return what it did.

    ``workspace`` is the agent's working directory (it must exist); None runs it in a fresh
    empty directory outside the home directory, deleted afterwards. ``artifacts`` receives
    ``agent.stdout`` (the stream-json transcript), ``agent.stderr`` and ``init.json``; None keeps
    them only until the result is parsed. ``executable`` is a command name or path, or an argv
    prefix such as ``[sys.executable, "fake_claude.py"]``. ``extra_args`` are passed through
    unchanged (``--tools``, ``--settings``, ``--json-schema``, ...).

    With ``isolation`` (default) the agent's environment is the allow-listed part of
    ``base_env`` (default ``os.environ``) plus ``pass_env`` names, and its ``CLAUDE_CONFIG_DIR``
    is an empty directory beside the workspace, removed after it exits. Without isolation the
    environment is ``base_env`` as is. ``env`` is applied on top in both cases.

    Raises :class:`SetupError` before starting anything if the options are invalid, the
    executable is missing, or (isolated) no credential is set or a parent of the workspace holds
    files Claude Code would load. Never raises for what happens after the start: launch
    failures, timeouts and CLI errors are described by the result (see ``TrialResult.failure``).
    """
    if not isinstance(prompt, str):
        raise TypeError("prompt must be a string")
    prefix = [executable] if isinstance(executable, str) else [str(p) for p in executable]
    if not prefix or not prefix[0]:
        raise SetupError("executable must be a command name, a path or a non-empty argv prefix")
    spec = _spec(
        model=model, effort=effort, executable=prefix[0], permission_mode=permission_mode,
        max_budget_usd=max_budget_usd, max_turns=max_turns, setting_sources=setting_sources,
        append_system_prompt=append_system_prompt, strict_mcp_config=strict_mcp_config,
        bare=bare, safe_mode=safe_mode, isolation=isolation, pass_env=pass_env,
        env=env or {}, extra_args=extra_args,
    )  # fmt: skip
    problems = _ADAPTER.validate(spec)
    if problems:
        raise SetupError("; ".join(problems))
    if base_env is None:
        problem = _ADAPTER.check_available(spec)
    else:
        # The adapter's credential check reads os.environ; a caller-built base replaces it.
        unchecked = replace(spec, options={**spec.options, "isolation": False})
        problem = _ADAPTER.check_available(unchecked)
        if problem is None and isolation:
            problem = _auth_problem(spec, base_env, pass_env)
    if problem:
        raise SetupError(problem)

    own_workspace = workspace is None
    if own_workspace:
        root = default_workspace_root()
        root.mkdir(parents=True, exist_ok=True)
        ws = Path(tempfile.mkdtemp(prefix="agent-ab-trial-", dir=root))
    else:
        ws = Path(workspace).resolve()
        if not ws.is_dir():
            raise SetupError(f"workspace is not a directory: {ws}")
    own_artifacts = artifacts is None
    art = (
        Path(tempfile.mkdtemp(prefix="agent-ab-artifacts-"))
        if own_artifacts
        else Path(artifacts).resolve()
    )
    try:
        problem = _ADAPTER.check_workspace_root(spec, ws.parent)
        if problem:
            raise SetupError(problem)
        art.mkdir(parents=True, exist_ok=True)
        argv0 = None if isinstance(executable, str) else prefix
        return _run(spec, prompt, ws, art, argv0, timeout_s, base_env, cancel, own_artifacts)
    finally:
        if own_artifacts:
            destroy_workspace(Workspace(path=art))
        if own_workspace:
            destroy_workspace(Workspace(path=ws))


def _auth_problem(
    spec: AgentSpec, base_env: Mapping[str, str], pass_env: Sequence[str]
) -> str | None:
    env = {k.upper(): v for k, v in isolated_env(base_env, pass_env).items()}
    env.update({k.upper(): v for k, v in spec.env.items()})
    if any(env.get(n) for n in _usable_auth(spec)):
        return None
    return (
        "isolation gives the agent an empty config directory, so it needs a credential in "
        f"base_env or env: one of {', '.join(_usable_auth(spec))}"
    )


def _usable_auth(spec: AgentSpec) -> list[str]:
    return [n for n in _AUTH_ENV if not (spec.options.get("bare") and n in _BARE_UNREAD)]


def _run(
    spec: AgentSpec,
    prompt: str,
    ws: Path,
    art: Path,
    prefix: list[str] | None,
    timeout_s: float | None,
    base_env: Mapping[str, str] | None,
    cancel: threading.Event | None,
    transient: bool,
) -> TrialResult:
    task = Task(id="trial", path=ws, prompt=prompt, check=("",))
    ctx = TrialContext(
        spec=spec, task=task, arm=Arm(name="trial", agent=spec), repeat=0, attempt=0,
        prompt=prompt, workspace=ws, artifacts=art, seed=0,
    )  # fmt: skip
    try:
        inv = _ADAPTER.build(ctx)
    except (AgentABError, OSError) as e:  # an unsafe argv, a leftover config directory
        raise SetupError(str(e)) from e
    try:
        if base_env is not None and spec.options.get("isolation", True):
            inv.base_env = isolated_env(base_env, spec.options.get("pass_env", ()))
        elif base_env is not None:
            inv.base_env = dict(base_env)
        argv = inv.argv if prefix is None else [*prefix, *inv.argv[1:]]
        proc = run_process(
            argv,
            cwd=inv.cwd or ws,
            env=build_env({**spec.env, **inv.env}, base=inv.base_env),
            timeout_s=timeout_s,
            stdout_path=art / TRANSCRIPT,
            stderr_path=art / STDERR,
            stdin_text=inv.stdin,
            cancel=cancel,
        )
    finally:
        for path in inv.temp_dirs:
            destroy_workspace(Workspace(path=path))
    if proc.start_error:
        usage = AgentUsage(infra_error=f"could not start claude: {proc.start_error}")
        event = None
    else:
        try:
            usage = _ADAPTER.parse(ctx, proc)
        except Exception as e:  # hostile or unexpected output: the agent did run
            usage = AgentUsage(leak_check="unverified")
            _note(art, f"usage could not be parsed: {type(e).__name__}: {e}")
        event = _result_event(read_text(proc.stdout_path, _STDOUT_LIMIT))
    return TrialResult(
        exit_code=proc.exit_code,
        timed_out=proc.timed_out,
        duration_s=round(proc.duration_s, 3),
        usage=usage,
        start_error=proc.start_error,
        transcript=None if transient else proc.stdout_path,
        stderr=None if transient else proc.stderr_path,
        result_event=event,
    )


def _note(art: Path, text: str) -> None:
    with contextlib.suppress(OSError):
        (art / "usage-warning.txt").write_text(text + "\n", encoding="utf-8")


def _result_event(text: str) -> dict[str, Any] | None:
    found = None
    for event in _events_in(text):
        if event.get("type") == "result":
            found = event
    return found


def _events_in(text: str) -> Iterator[dict[str, Any]]:
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            yield event


def iter_events(transcript: str | os.PathLike[str]) -> Iterator[dict[str, Any]]:
    """The JSON events of a stream-json transcript file, in order; other lines are skipped."""
    with open(transcript, encoding="utf-8", errors="replace") as f:
        for line in f:
            yield from _events_in(line)


def _content(event: Mapping[str, Any]) -> list[Any]:
    message = event.get("message")
    content = message.get("content") if isinstance(message, Mapping) else None
    return content if isinstance(content, list) else []


def assistant_texts(events: Iterable[Mapping[str, Any]]) -> list[str]:
    """The text blocks of the agent's own (top-level) assistant messages, in order."""
    out = []
    for event in events:
        if event.get("type") != "assistant" or event.get("parent_tool_use_id"):
            continue
        for block in _content(event):
            if isinstance(block, Mapping) and block.get("type") == "text":
                text = block.get("text")
                if isinstance(text, str):
                    out.append(text)
    return out


def tool_uses(events: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Every tool call in the transcript, subagents' included, in order, as
    ``{"id", "name", "input", "parent"}`` (``parent`` is the calling tool use for a subagent's
    call, else None)."""
    out = []
    for event in events:
        if event.get("type") != "assistant":
            continue
        parent = event.get("parent_tool_use_id") or None
        for block in _content(event):
            if isinstance(block, Mapping) and block.get("type") == "tool_use":
                out.append(
                    {
                        "id": block.get("id"),
                        "name": block.get("name"),
                        "input": block.get("input"),
                        "parent": parent,
                    }
                )
    return out


def parse_output(stdout: str, stderr: str = "", exit_code: int | None = 0) -> AgentUsage:
    """Usage and error classification from the text of a finished run's stdout and stderr.

    The same parser :func:`run` uses, for transcripts saved elsewhere. It does not check the
    init event for leaks (that needs the workspace): ``leak_check`` stays None. ``exit_code``
    None means the process was killed (a timeout).
    """
    usage = _parse_result_text(stdout, stderr, exit_code)
    event = find_init(stdout[:_HEAD_LIMIT])
    if event is not None:
        usage.agent_init = summarise_init(scrub_init(event))
        usage.agent_version = usage.agent_init.get("claude_code_version")
    return usage

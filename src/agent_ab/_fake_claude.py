"""A stand-in for the ``claude`` CLI, for tests only. Standard library only; no agent_ab imports.

Run as ``python -I _fake_claude.py SCENARIO.json [claude arguments...]``; build it with
``agent_ab.testing.FakeClaude``, which documents the scenario keys. Each call appends one line
to ``calls.jsonl`` beside the scenario file, then prints a stream-json transcript shaped like
Claude Code's: an init event, assistant events, a final result event.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

# Scenario keys and their defaults (``agent_ab.testing.SCENARIO_KEYS``).
DEFAULTS = {
    "version": "9.9.9 (Claude Code)",  # printed for --version; its first word is the init version
    "model": "claude-fake-1",  # reported model when no --model is passed
    "result": "Done.",  # final message
    "cost_usd": 0.01,
    "turns": 2,
    "input_tokens": 100,
    "output_tokens": 20,
    "cache_read_tokens": 0,
    "cache_write_tokens": 0,
    "subtype": "success",  # e.g. "error_max_turns", "error_during_execution"
    "is_error": False,
    "api_error_status": None,  # e.g. 401, 429, 529
    "exit_code": 0,
    "stderr": "",
    "delay_s": 0.0,  # sleep before any output (timeouts)
    "edits": {},  # {relative path: text} written into the working directory
    "tool_uses": [],  # [{"name": "Bash", "input": {...}, "parent": None}] before the reply
    "memory_paths": None,  # init's memory_paths; default: inside CLAUDE_CONFIG_DIR (clean)
    "instructions_loaded": [],  # paths or dicts fired through --settings InstructionsLoaded hooks
    "init": {},  # extra or replaced fields of the init event
    "skip_init": False,  # print no init event
    "raw_stdout": None,  # print this instead of a transcript (garbage, truncated JSON, ...)
    # Overrides, one per call in order (the last repeats), for retries and multi-call studies.
    "sequence": [],
}


def _arg(argv: list[str], name: str) -> str | None:
    for i, a in enumerate(argv[:-1]):
        if a == name:
            return argv[i + 1]
    return None


def _emit(event: dict) -> None:
    sys.stdout.write(json.dumps(event) + "\n")
    sys.stdout.flush()


def _fire_instructions_hooks(settings_path: str | None, items: list) -> None:
    if not settings_path or not items:
        return
    try:
        data = json.loads(Path(settings_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    entries = (data.get("hooks") or {}).get("InstructionsLoaded") or []
    commands: list[str] = []
    for entry in entries:
        if isinstance(entry, dict):
            for hook in entry.get("hooks") or []:
                if isinstance(hook, dict) and hook.get("type") == "command":
                    cmd = hook.get("command")
                    if isinstance(cmd, str) and cmd.strip():
                        commands.append(cmd)
    if not commands:
        return
    for item in items:
        payload = (
            {"file_path": item, "memory_type": "Project"} if isinstance(item, str) else dict(item)
        )
        fp = payload.get("file_path")
        if (
            isinstance(fp, str)
            and fp
            and not os.path.isabs(fp)
            and not fp.startswith(("~/", "~\\"))
        ):
            payload["file_path"] = str(Path(os.getcwd(), fp))
        payload.setdefault("hook_event_name", "InstructionsLoaded")
        payload.setdefault("cwd", os.getcwd())
        raw = json.dumps(payload)
        for cmd in commands:
            subprocess.run(cmd, shell=True, input=raw, text=True, check=False)


def main(argv: list[str]) -> int:
    scenario_path = Path(argv[0])
    args = argv[1:]
    base = {**DEFAULTS, **json.loads(scenario_path.read_text(encoding="utf-8"))}
    calls = scenario_path.with_name("calls.jsonl")
    if "--version" in args:
        sys.stdout.write(base["version"] + "\n")
        return 0
    index = 0
    if calls.exists():
        index = sum(1 for line in calls.read_text(encoding="utf-8").splitlines() if line.strip())
    sequence = base.pop("sequence") or []
    s = {**base, **(sequence[min(index, len(sequence) - 1)] if sequence else {})}

    stdin = sys.stdin.read() if not sys.stdin.isatty() else ""
    config = os.environ.get("CLAUDE_CONFIG_DIR")
    config_empty = None
    if config is not None:
        config_empty = Path(config).is_dir() and not any(Path(config).iterdir())
    record = {
        "argv": args,
        "stdin": stdin,
        "cwd": os.getcwd(),
        "env_names": sorted(os.environ),
        "config_dir": config,
        "config_dir_empty": config_empty,
    }
    with calls.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")

    if s["delay_s"]:
        time.sleep(float(s["delay_s"]))
    _fire_instructions_hooks(_arg(args, "--settings"), s["instructions_loaded"])
    for rel, content in s["edits"].items():
        path = Path(os.getcwd(), rel)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="")
    if s["stderr"]:
        sys.stderr.write(s["stderr"])
    if s["raw_stdout"] is not None:
        sys.stdout.write(s["raw_stdout"])
        return int(s["exit_code"])

    model = _arg(args, "--model") or s["model"]
    session = "00000000-0000-0000-0000-000000000000"
    if not s["skip_init"]:
        home = config or str(Path.home() / ".claude")
        memory = s["memory_paths"]
        if memory is None:
            memory = {"auto": str(Path(home, "projects", "fake", "memory"))}
        init = {
            "type": "system",
            "subtype": "init",
            "cwd": os.getcwd(),
            "session_id": session,
            "tools": ["Bash", "Edit", "Read", "Write"],
            "mcp_servers": [],
            "model": model,
            "permissionMode": _arg(args, "--permission-mode") or "default",
            "apiKeySource": "none",
            "claude_code_version": s["version"].split()[0],
            "memory_paths": memory,
            "plugins": [],
            "skills": [],
            "agents": [],
            **s["init"],
        }
        _emit(init)
    for i, use in enumerate(s["tool_uses"]):
        block = {"type": "tool_use", "id": f"toolu_{i}", "name": use["name"]}
        block["input"] = use.get("input", {})
        _emit(
            {
                "type": "assistant",
                "message": {"model": model, "role": "assistant", "content": [block]},
                "parent_tool_use_id": use.get("parent"),
                "session_id": session,
            }
        )
    _emit(
        {
            "type": "assistant",
            "message": {
                "model": model,
                "role": "assistant",
                "content": [{"type": "text", "text": s["result"]}],
            },
            "parent_tool_use_id": None,
            "session_id": session,
        }
    )
    result = {
        "type": "result",
        "subtype": s["subtype"],
        "is_error": s["is_error"],
        "num_turns": s["turns"],
        "result": s["result"],
        "session_id": session,
        "total_cost_usd": s["cost_usd"],
        "usage": {
            "input_tokens": s["input_tokens"],
            "output_tokens": s["output_tokens"],
            "cache_read_input_tokens": s["cache_read_tokens"],
            "cache_creation_input_tokens": s["cache_write_tokens"],
        },
        "modelUsage": {model: {"costUSD": s["cost_usd"]}},
    }
    if s["api_error_status"] is not None:
        result["api_error_status"] = s["api_error_status"]
    _emit(result)
    return int(s["exit_code"])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

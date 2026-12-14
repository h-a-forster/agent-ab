"""Test helpers: a fake ``claude`` CLI that runs offline, costs nothing and records its calls.

For tests only: it imitates the shape of Claude Code's stream-json output, not its behaviour,
so a passing test says nothing about a real agent. Stable API; see ``docs/api.md``.

Example::

    from agent_ab import claude
    from agent_ab.testing import FakeClaude

    def test_my_study(tmp_path):
        fake = FakeClaude(tmp_path / "fake", result="42", cost_usd=0.02,
                          edits={"answer.txt": "42\\n"})
        r = claude.run("What is 6 x 7?", workspace=ws, executable=fake.argv,
                       env={"ANTHROPIC_API_KEY": "test"})
        assert r.usage.final_message == "42"
        assert fake.calls()[0]["stdin"] == "What is 6 x 7?"

With pytest, ``pytest_plugins = ["agent_ab.pytest_plugin"]`` in a ``conftest.py`` provides a
``fake_claude`` fixture that builds one in a temporary directory.
"""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType
from typing import Any

from agent_ab._fake_claude import DEFAULTS as _DEFAULTS

__all__ = ["SCENARIO_KEYS", "FakeClaude"]

_PROGRAM = Path(__file__).with_name("_fake_claude.py")

#: Scenario keys and their defaults; the comments in ``_fake_claude.DEFAULTS`` describe them.
SCENARIO_KEYS: Mapping[str, Any] = MappingProxyType(dict(_DEFAULTS))


def _validate_scenario(scenario: Mapping[str, Any]) -> None:
    unknown = sorted(set(scenario) - set(SCENARIO_KEYS))
    if unknown:
        raise TypeError(f"unknown scenario keys: {', '.join(unknown)}")
    if "sequence" in scenario and scenario["sequence"] is not None:
        seq = scenario["sequence"]
        if isinstance(seq, (str, bytes)) or not isinstance(seq, list):
            raise TypeError("scenario 'sequence' must be a list of scenario dicts")
        allowed = set(SCENARIO_KEYS) - {"sequence"}
        for i, item in enumerate(seq):
            if not isinstance(item, Mapping):
                raise TypeError(f"scenario sequence[{i}] must be a mapping")
            bad = sorted(set(item) - allowed)
            if bad:
                raise TypeError(f"unknown scenario keys in sequence[{i}]: {', '.join(bad)}")


class FakeClaude:
    """A fake ``claude`` executable in ``directory`` (created if missing).

    ``argv`` is an argv prefix for :func:`agent_ab.claude.run` (``executable=fake.argv``).
    ``executable`` is a single launcher path for places that take one string, such as an
    experiment's ``[agent.options].executable``. Scenario keyword arguments are listed in
    :data:`SCENARIO_KEYS`; unknown keys raise ``TypeError``.
    """

    def __init__(self, directory: str | os.PathLike[str], **scenario: Any) -> None:
        _validate_scenario(scenario)
        self.directory = Path(directory).resolve()
        self.directory.mkdir(parents=True, exist_ok=True)
        self.scenario_path = self.directory / "scenario.json"
        self.calls_path = self.directory / "calls.jsonl"
        self.configure(**scenario)
        self.argv: list[str] = [sys.executable, "-I", str(_PROGRAM), str(self.scenario_path)]
        self.executable: str = str(self._write_launcher())

    def configure(self, **scenario: Any) -> None:
        """Replace the scenario for later calls (the call log is kept)."""
        _validate_scenario(scenario)
        self.scenario_path.write_text(json.dumps(scenario, indent=2), encoding="utf-8")

    def calls(self) -> list[dict[str, Any]]:
        """One record per call, in order: ``argv`` (after the program), ``stdin``, ``cwd``,
        ``env_names``, ``config_dir`` (CLAUDE_CONFIG_DIR or None) and ``config_dir_empty``.
        ``--version`` probes are not recorded."""
        if not self.calls_path.exists():
            return []
        lines = self.calls_path.read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines if line.strip()]

    def _write_launcher(self) -> Path:
        python, program, scenario = sys.executable, str(_PROGRAM), str(self.scenario_path)
        if os.name == "nt":
            path = self.directory / "claude.cmd"
            path.write_text(
                f'@"{python}" -I "{program}" "{scenario}" %*\r\n', encoding="utf-8", newline=""
            )
        else:
            path = self.directory / "claude"
            path.write_text(
                f'#!/bin/sh\nexec "{python}" -I "{program}" "{scenario}" "$@"\n', encoding="utf-8"
            )
            path.chmod(0o755)
        return path

"""pytest fixtures for studies built on agent-ab. Opt in from a ``conftest.py``::

    pytest_plugins = ["agent_ab.pytest_plugin"]

Needs pytest (not a runtime dependency of agent-ab). Stable API; see ``docs/api.md``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from agent_ab.testing import FakeClaude

__all__ = ["fake_claude"]


@pytest.fixture
def fake_claude(tmp_path_factory: pytest.TempPathFactory) -> Callable[..., FakeClaude]:
    """A factory: ``fake_claude(**scenario)`` returns a new :class:`FakeClaude` in its own
    temporary directory."""

    def make(**scenario: Any) -> FakeClaude:
        return FakeClaude(tmp_path_factory.mktemp("fake-claude"), **scenario)

    return make

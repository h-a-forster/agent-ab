"""Quill stack language. See the task description for the specification."""
from __future__ import annotations


class QuillError(Exception):
    def __init__(self, kind: str, output: list[str] | None = None) -> None:
        super().__init__(kind)
        self.kind = kind
        self.output = list(output or [])


def run(source: str, max_steps: int = 100000) -> tuple[list[int], list[str]]:
    raise NotImplementedError

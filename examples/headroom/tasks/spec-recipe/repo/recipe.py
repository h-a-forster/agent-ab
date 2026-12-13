"""Recipe scaling and unit conversion. See the task description for the specification."""
from __future__ import annotations


class RecipeError(ValueError):
    """Invalid recipe line, factor or system."""


def scale(text: str, factor: str, system: str) -> str:
    raise NotImplementedError

"""Scale a recipe's ingredient list and convert units.

See the task description for the rules. Public API: `IngredientError`, `scale`.
"""
from __future__ import annotations


class IngredientError(ValueError):
    pass


def scale(text, factor, mode="original"):
    raise NotImplementedError

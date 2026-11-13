"""Deciding whether a path is ignored, and why."""

from typing import NamedTuple, Optional

from .paths import ancestors, join, normalize_path
from .rules import Rule, parse_line, parse_rules


class Decision(NamedTuple):
    ignored: bool
    rule: Optional[Rule]
    via: Optional[str]


class Matcher:
    def __init__(self, patterns=(), tree=None, rule_file=".syncignore"):
        self.global_rules = []
        for position, text in enumerate(patterns, 1):
            rule = parse_line(text, None, position)
            if rule is not None:
                self.global_rules.append(("", rule))
        self.tree = tree
        self.rule_file = rule_file
        self._file_rules = {}

    def _rules_of(self, directory):
        if self.tree is None or self.rule_file is None:
            return []
        if directory not in self._file_rules:
            path = join(directory, self.rule_file)
            rules = []
            if self.tree.is_file(path):
                rules = [(directory, r) for r in parse_rules(self.tree.read_text(path), path)]
            self._file_rules[directory] = rules
        return self._file_rules[directory]

    def _decide(self, path, is_dir):
        candidates = list(self.global_rules) + self._rules_of("")
        for directory in ancestors(path):
            candidates += self._rules_of(directory)
        # a rule that matches a directory also covers everything below it
        targets = [(path, is_dir)] + [(a, True) for a in reversed(ancestors(path))]
        for base, rule in reversed(candidates):
            for target, target_is_dir in targets:
                if base and not target.startswith(base + "/"):
                    continue
                rel = target[len(base) + 1:] if base else target
                if rule.matches(rel, target_is_dir):
                    via = None if target == path else target
                    return Decision(not rule.negated, rule, via)
        return Decision(False, None, None)

    def explain(self, path, is_dir=False):
        return self._decide(normalize_path(path), is_dir)

    def is_ignored(self, path, is_dir=False):
        return self.explain(path, is_dir).ignored

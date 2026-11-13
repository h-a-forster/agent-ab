"""Query parsing."""

from dataclasses import dataclass

from .analysis import TOKEN_RE, tokenize


@dataclass(frozen=True)
class Clause:
    kind: str            # "term", "phrase" or "prefix"
    terms: tuple         # for term/phrase: ((term, relative_position), ...); prefix: (prefix,)
    negated: bool = False


def _split(query):
    """Split a query into (text, quoted, negated) words."""
    out = []
    i = 0
    n = len(query)
    while i < n:
        if query[i].isspace():
            i += 1
            continue
        negated = False
        if query[i] == "-" and i + 1 < n and not query[i + 1].isspace():
            negated = True
            i += 1
        if query[i] == '"':
            end = query.find('"', i + 1)
            if end == -1:
                end = n
            out.append((query[i + 1:end], True, negated))
            i = end + 1
        else:
            j = i
            while j < n and not query[j].isspace():
                j += 1
            out.append((query[i:j], False, negated))
            i = j
    return out


def _text_clause(text, negated):
    toks = tokenize(text)
    if not toks:
        return None
    base = toks[0][1]
    rel = tuple((term, pos - base) for term, pos in toks)
    if len(rel) == 1:
        return Clause("term", rel, negated)
    return Clause("phrase", rel, negated)


def parse_query(query):
    clauses = []
    for text, quoted, negated in _split(query):
        if not quoted and text.endswith("*"):
            raw = text.rstrip("*")
            toks = TOKEN_RE.findall(raw.lower())
            if not toks:
                continue
            clauses.append(Clause("prefix", (toks[0],), negated))
            continue
        clause = _text_clause(text, negated)
        if clause is not None:
            clauses.append(clause)
    return clauses

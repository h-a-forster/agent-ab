"""Loading and saving documents as JSON Lines.

Each line is an object {"id": ..., "fields": {...}}. Blank lines are ignored.
"""

import json

from .index import Index


def load_jsonl(text, fields):
    """A new Index with the given `fields` holding the documents of `text`, in line order.

    A malformed line raises ValueError naming the (1-based) line number.
    """
    index = Index(fields)
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
            index.add(record["id"], record["fields"])
        except (ValueError, KeyError, TypeError) as exc:
            raise ValueError(f"line {number}: {exc}") from None
    return index


def dump_jsonl(index):
    """The documents of `index` as JSON Lines, in id order, each line ending with "\\n".

    Every field of the index is written, in the index's field order.
    """
    lines = []
    for doc_id in index.ids():
        record = {"id": doc_id, "fields": index.get(doc_id)}
        lines.append(json.dumps(record, sort_keys=False, ensure_ascii=False) + "\n")
    return "".join(lines)

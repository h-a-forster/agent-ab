"""Case-insensitive, order-preserving HTTP header collection."""


def _check_field(name, value):
    if not isinstance(name, str) or not name:
        raise ValueError("header name must be a non-empty string")
    if not isinstance(value, str):
        raise ValueError(f"header value for {name!r} must be a string")
    for text in (name, value):
        if "\r" in text or "\n" in text:
            raise ValueError("header fields must not contain CR or LF")
    if ":" in name or name != name.strip():
        raise ValueError(f"invalid header name {name!r}")


class Headers:
    """An ordered list of (name, value) fields with case-insensitive lookup.

    The same name may occur several times; the order of fields is kept exactly as
    added. Names keep the spelling they were added with, but every lookup ignores
    case.
    """

    def __init__(self, items=None):
        self._fields = []
        if items is None:
            return
        if isinstance(items, Headers):
            items = items.items()
        elif isinstance(items, dict):
            items = items.items()
        for name, value in items:
            self.add(name, value)

    # -- reading -----------------------------------------------------------------------

    def get(self, name, default=None):
        """The first value of `name`, or `default` if the header is absent."""
        wanted = name.lower()
        for field_name, value in self._fields:
            if field_name.lower() == wanted:
                return value
        return default

    def get_all(self, name):
        """Every value of `name`, in order (an empty list if absent)."""
        wanted = name.lower()
        return [value for field_name, value in self._fields if field_name.lower() == wanted]

    def items(self):
        return list(self._fields)

    def names(self):
        """Distinct header names (lower-cased) in order of first appearance."""
        seen = []
        for field_name, _ in self._fields:
            lowered = field_name.lower()
            if lowered not in seen:
                seen.append(lowered)
        return seen

    def __contains__(self, name):
        wanted = name.lower()
        return any(field_name.lower() == wanted for field_name, _ in self._fields)

    def __len__(self):
        return len(self._fields)

    def __iter__(self):
        return iter(self.items())

    def __eq__(self, other):
        if not isinstance(other, Headers):
            return NotImplemented
        if len(self._fields) != len(other._fields):
            return False
        return all(a.lower() == b.lower() and va == vb
                   for (a, va), (b, vb) in zip(self._fields, other._fields))

    def __repr__(self):
        return f"Headers({self._fields!r})"

    # -- writing -----------------------------------------------------------------------

    def add(self, name, value):
        """Append a field, keeping any existing fields of the same name."""
        _check_field(name, value)
        self._fields.append((name, value))

    def set(self, name, value):
        """Replace every field named `name` by one field with `value`.

        The new field takes the position of the first old one; if there was none it
        is appended.
        """
        _check_field(name, value)
        wanted = name.lower()
        result = []
        placed = False
        for field_name, old in self._fields:
            if field_name.lower() == wanted:
                if not placed:
                    result.append((name, value))
                    placed = True
            else:
                result.append((field_name, old))
        if not placed:
            result.append((name, value))
        self._fields = result

    def remove(self, name):
        """Remove every field named `name`; return how many were removed."""
        wanted = name.lower()
        kept = [(n, v) for n, v in self._fields if n.lower() != wanted]
        removed = len(self._fields) - len(kept)
        self._fields = kept
        return removed

    def copy(self):
        return Headers(self._fields)


def split_list(values):
    """Split comma-separated header values into stripped, non-empty members.

    Commas inside double-quoted strings do not split. `values` is an iterable of
    field values (for example `headers.get_all("Cache-Control")`).
    """
    members = []
    for value in values:
        current = []
        in_quotes = False
        escaped = False
        for ch in value:
            if escaped:
                current.append(ch)
                escaped = False
            elif in_quotes and ch == "\\":
                current.append(ch)
                escaped = True
            elif ch == '"':
                current.append(ch)
                in_quotes = not in_quotes
            elif ch == "," and not in_quotes:
                members.append("".join(current).strip())
                current = []
            else:
                current.append(ch)
        members.append("".join(current).strip())
    return [m for m in members if m]

"""Claude Code ``InstructionsLoaded`` hook recorder. Standard library only; no agent_ab imports.

Invoked as ``python -I _instructions_hook.py <log_path>`` with the hook JSON payload on stdin.
Appends one JSON line with the loaded file path and metadata to ``<log_path>``. Never writes to
stdout or stderr and always exits 0 so it cannot interfere with the agent session.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main(argv: list[str]) -> int:
    if len(argv) < 1:
        return 0
    log_path = Path(argv[0])
    try:
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else None
        if not isinstance(data, dict):
            return 0
        record: dict[str, str] = {}
        for key in ("file_path", "memory_type", "load_reason", "cwd"):
            val = data.get(key)
            if isinstance(val, str) and val:
                record[key] = val
        if not record:
            return 0
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

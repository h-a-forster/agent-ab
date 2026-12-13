Implement `merge(sources, min_level="TRACE")` and `render(records)` in `logmerge.py`. They
merge log files written in three formats into one UTC timeline. Keep the `Source` and `Record`
dataclasses as they are. Standard library only.

## Input

`sources` is a list of `Source(name, text, utc_offset=timedelta(0), year=2024)`. Two sources
with the same `name` raise `ValueError`. `text` is split into lines on `\r\n`, `\n` or a lone
`\r`; lines are numbered from 1 per source. A line that is empty or contains only whitespace is
skipped (it counts for numbering but has no other effect, in particular it does not end a
multi-line record).

Each other line is classified by its first character:

- space or tab: a **continuation line** (see below);
- `{`: format **C** (JSON);
- `<`: format **B** (syslog);
- an ASCII digit: format **A** (application log);
- anything else: an error line.

A line that does not match its format exactly is an error line.

## Levels

Valid levels are `TRACE`, `DEBUG`, `INFO`, `WARN`, `ERROR`, `FATAL` (in that order, lowest to
highest). Level names are case-insensitive, and the aliases `WARNING` -> `WARN`, `ERR` ->
`ERROR`, `CRITICAL` -> `FATAL` are accepted; `Record.level` is always the canonical upper-case
name. Any other level makes the line an error line.

## Format A

`YYYY-MM-DD HH:MM:SS[<sep><fraction>] <level> [<component>] <message>`

- The date and time are exactly as shown (4-2-2 digits, 2:2:2 digits); the separator between
  date and time is a single space or a single `T`. An impossible date or time (month 13,
  February 30, hour 24, ...) makes the line an error line.
- The optional fraction is `,` or `.` followed by 1 to 6 digits, read as a decimal fraction of a
  second (`,5` is 500 ms, `.000250` is 250 microseconds).
- Then one or more spaces, the level, one or more spaces, `[`, the component (one or more
  characters, none of them `]`), `]`.
- Then either the end of the line (message `""`) or a single space followed by the message
  (the rest of the line). Trailing whitespace is removed from the message.
- The time is local time of the source: UTC = local time - `Source.utc_offset`.

## Format B

`<PRI>Mmm DD HH:MM:SS host tag[pid]: message`

- `PRI` is 1 to 3 digits with a value from 0 to 191. The level comes from `PRI % 8`: 0, 1, 2 ->
  `FATAL`; 3 -> `ERROR`; 4 -> `WARN`; 5, 6 -> `INFO`; 7 -> `DEBUG`.
- `Mmm` is an English month abbreviation written exactly as `Jan`, `Feb`, ... `Dec`. `DD` is two
  characters: a space or digit followed by a digit (` 5`, `05` and `15` are all valid). Then one
  space, `HH:MM:SS`, one space, the host (one or more non-space characters, ignored), one space.
- The tag (one or more characters, none of them whitespace, `[` or `:`) is the component. It is
  optionally followed by `[` one or more digits `]`. Then `:`, then either the end of the line
  (message `""`) or a single space and the message. Trailing whitespace is removed from the
  message.
- There is no year. Each source keeps a current year that starts at `Source.year`. When a
  format-B record's month is smaller than the month of the previous valid format-B record of the
  same source, the current year increases by one before the record is dated. Error lines and
  records of other formats do not affect this. The date must exist in the year so obtained,
  otherwise the line is an error line.
- The time is local time of the source, like format A.

## Format C

A JSON object on one line. `t` (required) is an integer number of milliseconds since the Unix
epoch, UTC (not a bool; negative is allowed). `lvl` (required) is a level string. `msg`
(required) is a string, used as the message unchanged. `src` (optional) is a string used as the
component; it defaults to `"-"`. Other keys are ignored. Invalid JSON, a value that is not an
object, a missing required key or a value of the wrong type makes the line an error line.
`utc_offset` does not apply.

## Continuation lines

A continuation line belongs to the most recent record of the same source: its message becomes
`message + "\n" + line` with the line's trailing whitespace removed (its leading whitespace is
kept). If the most recent non-blank line of the source was an error line, or there is no earlier
record in the source, the continuation line is itself an error line.

## Result

`merge` returns `(records, errors)`.

- `records`: a list of `Record(ts, level, source, component, message, line)` where `ts` is an
  aware `datetime` in UTC, `source` is the source name and `line` the line number of the record's
  first line. Records are sorted by `ts`, then by the source's position in `sources`, then by
  line number.
- Cross-source duplicates: walking the sorted list, a record is dropped when an earlier record
  that was kept has the same `ts`, `level`, `component` and `message` and comes from a
  different source. Records from the same source are never dropped as duplicates of each
  other.
- `min_level` (any accepted level name or alias, case-insensitive; anything else raises
  `ValueError`, also when there are no sources) removes records below that level. It is applied
  after duplicate removal.
- `errors`: a list of `(source_name, line_number)` for every error line, ordered by the source's
  position in `sources`, then by line number. `min_level` does not affect it.

## `render(records)`

Returns one line per record, `<ts> <level> <source>/<component>: <first message line>`, where
`<ts>` is `YYYY-MM-DDTHH:MM:SS.mmmZ` (milliseconds truncated, not rounded) and `<level>` is
left-aligned and padded with spaces to 5 characters. Each further line of the message (the
message split on `\n`) follows on its own line as four spaces, `| `, and the text. Every
output line ends with `\n`; no records gives `""`.

Implement an interpreter for Quill, the small stack language below, in `quill.py` (a stub now).
Follow the specification exactly; everything in it is checked. Standard library only.

## Interface

```python
class QuillError(Exception):
    kind: str            # one of the kinds listed under Errors
    output: list[str]    # everything printed before the error

def run(source: str, max_steps: int = 100000) -> tuple[list[int], list[str]]: ...
```

`run` returns `(stack, output)`: the data stack from bottom to top, and the list of printed
strings in order. Values are Python ints (unbounded).

## Tokens

The source is split into lines on `\n`; on each line, the token `\` and everything after it on
that line is a comment. The rest is split into tokens on runs of whitespace (so `\r` and tabs
separate tokens too). The token `(` starts a comment that ends at the next token `)` (comments do
not nest and may span lines). A token is a **number** if it matches `-?[0-9]+` or
`-?0[xX][0-9a-fA-F]+` (hexadecimal); otherwise it is a **word**. Words are case-sensitive.

**Reserved words**: `:` `;` `if` `else` `then` `begin` `until` `do` `loop` `recurse` `(` `)`.

## Structure (checked before anything runs)

The whole program is checked first; any violation raises `QuillError` with kind `"syntax"` and
nothing is executed (so `output` is empty):

- `: <name> <body> ;` defines a word. `<name>` must be present and be neither a number nor a
  reserved word. Definitions occur only at top level (not inside another definition and not
  inside an `if`/`begin`/`do` block). `;` must close a definition.
- `if ... then` and `if ... else ... then`, `begin ... until`, `do ... loop` must nest properly
  inside the same definition body, or inside the same top-level code. `else` at most once per
  `if`.
- `recurse` is allowed only inside a definition body.
- An unterminated `(` comment or a `)` outside a comment is a syntax error.

## Execution

Top-level code and definitions are processed in source order. Reaching a definition compiles it:
every word in its body (other than reserved words) is resolved **now** to the definition (or
built-in) that the name has at this moment; a name with no meaning yet raises kind
`"undefined"` at that point. A word's own name inside its body therefore means its previous
definition (or the built-in); `recurse` calls the word being defined. Redefining a name (also a
built-in) affects only code compiled or run afterwards. Top-level words are resolved when they
are reached during execution; a name not defined yet raises `"undefined"` then.

Numbers push their value. Built-ins (`a b` means `b` is on top; the result is pushed):

| word | effect |
|---|---|
| `+ - *` | `a b` -> `a+b`, `a-b`, `a*b` |
| `/` | `a b` -> quotient of `a / b` truncated toward zero |
| `mod` | `a b` -> `a - b * (a / b)` with the truncated quotient (sign of `a`) |
| `= < >` | `a b` -> `-1` if `a = b` / `a < b` / `a > b`, else `0` |
| `and or` | bitwise and / or of `a b` (Python `&`, `\|` on ints) |
| `not` | `a` -> `-1` if `a == 0`, else `0` |
| `dup drop swap over` | `a`->`a a`; `a`->; `a b`->`b a`; `a b`->`a b a` |
| `rot` | `a b c` -> `b c a` |
| `pick` | pops `n`, then pushes a copy of the item `n` places below the top (`0 pick` = `dup`); `n < 0` is `"range"`; too few items is `"underflow"` |
| `.` | pops `a`, prints `str(a)` |
| `emit` | pops `a`, prints `chr(a)`; `a` must be 32..126 inclusive, else `"range"` |
| `i` `j` | push the index of the innermost / second innermost running `do` loop (dynamic: also inside a word called from the loop); without such a loop: `"noloop"` |

Control: `if` pops a flag and runs the first branch when it is non-zero, else the `else` branch
(if any). `begin ... until`: `until` pops a flag; when it is zero, execution jumps back to just
after `begin`. `limit start do ... loop`: `do` pops `start` (top) and `limit`; if
`start >= limit` the body is skipped entirely; otherwise the body runs with index `start`, then
`loop` adds 1 and runs the body again while the index is `< limit`.

## Errors and the step limit

All errors are `QuillError` with `kind` one of: `"syntax"`, `"undefined"`, `"underflow"`
(not enough stack items for a word), `"div0"` (`/` or `mod` by zero), `"range"`, `"noloop"`,
`"limit"`. `output` holds what was printed before the error.

Steps: each number pushed, each built-in word executed, and each call of a user-defined word
(including `recurse`) counts one step; the words inside a called definition count separately;
reserved words and comments count nothing. Before a step would make the count exceed
`max_steps`, `run` raises kind `"limit"` (so a program of exactly `max_steps` steps succeeds).
`max_steps` must be an int `>= 0` (not `bool`), and `source` a `str`; otherwise raise
`TypeError` or `ValueError` (either is accepted).

Example: `run(": sq dup * ; 3 sq . 1 2")` returns `([1, 2], ["9"])`.

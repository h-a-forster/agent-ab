# petal

A small scripting language: `lexer.py` -> `parser.py` -> `interp.py`.

```python
from petal import run

run('''
fn square(x) { return x * x }
let i = 1
while i <= 3 {
    print square(i)
    i = i + 1
}
''')   # -> ["1", "4", "9"]
```

* `tokens.py`  `Token(kind, value, line, col)`, keywords and operators
* `lexer.py`   `tokenize(source)` -> list of tokens
* `ast.py`     syntax tree nodes
* `parser.py`  `parse(source)` -> `ast.Program` (recursive descent)
* `interp.py`  `run(source, max_steps=100000)` -> list of printed lines
* `errors.py`  `PetalError` (`LexError`, `ParseError`, `PetalRuntimeError`), `format_error`

## Language

- Values: ints, strings (`"..."` with escapes `\n \t \\ \"`, no line breaks inside),
  `true`, `false`, `nil`, lists (`[1, 2]`), functions.
- Statements: `let name = expr`, `name = expr`, `list[i] = expr`, `print expr`,
  `if cond { ... } elif cond { ... } else { ... }`, `while cond { ... }`,
  `fn name(a, b) { ... }`, `return [expr]`, and expression statements (calls).
- Operators, loosest first: `or`, `and`, `not`, comparisons (`== != < <= > >=`, not
  chainable), `+ -`, `* / %` (integer floor division and modulo), unary `-`, calls and
  indexing. Builtins: `len`, `push`, `str`.
- Every block (`{ ... }`) is a new scope; `let` declares in the current scope; functions
  close over the scope they were defined in.

## Lexical rules (invariants)

- Line breaks are `\n`, `\r\n` or a lone `\r`; line and column numbers are 1-based and
  count physical lines.
- `#` starts a comment that runs to the end of the line.
- Statements are separated by line breaks or `;`. Inside `( )` and `[ ]` line breaks are
  ignored (an expression may span lines); inside `{ }` they separate statements.
- Leading whitespace (spaces and tabs) is not significant.
- `elif` and `else` must follow the closing `}` on the same line.
- The whole source is tokenized before parsing starts, so a `LexError` anywhere wins over
  a `ParseError`. Every error carries the `line` (and usually `col`) where it was detected.

Run the tests with `python -m unittest discover -s tests -t .`.

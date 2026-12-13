`petal` (read README.md) only has brace blocks. Add an indentation-based block syntax that
works alongside braces. The change threads through `tokens.py`, `lexer.py`, `parser.py`,
`errors.py` and the package `__init__.py`; the evaluator should not need changes. Everything
in README.md stays true except the rule "Leading whitespace is not significant", which the
rules below replace. Brace programs whose top-level lines start in column 1 keep working
unchanged, including free-form indentation inside braces.

**Errors.** Add `IndentError`, a subclass of `LexError`, exported from `petal`. Every
indentation problem below raises it, with `.line` set to the 1-based physical line number
named for that case (message text is up to you). As before, the whole source is tokenized
before parsing, so an `IndentError` anywhere wins over a `ParseError`.

**Which lines are measured.** Bracket depth is the number of currently open `(`, `[` and
`{`. A physical line's indentation is *measured* only if the line starts at bracket depth 0
and does not continue the previous line through a backslash (see below). Lines that start
inside brackets or braces keep the old free-form behaviour: their indentation is ignored and
no `INDENT`/`DEDENT` is ever produced inside brackets or braces.

**Blank and comment-only lines** (only spaces and tabs, optionally followed by a `#`
comment) are ignored completely at bracket depth 0: they produce no tokens (not even
`NEWLINE`), their indentation is never measured or checked, and they never end a block.

**Indentation characters.** A measured line's indentation is its leading run of spaces and
tabs, and its *level* is the number of characters in that run.
- A run containing both spaces and tabs raises `IndentError` (that line).
- The first measured line with a non-empty run fixes the indentation character for the whole
  source; a later measured line indented with the other character raises `IndentError`
  (that line). Unmeasured lines are exempt.

**Indentation stack.** The lexer keeps a stack of levels, initially `[0]`. A *header* is a
line whose last token (comments aside) is `:` and that ends at bracket depth 0; for example
`while x > 0:` or `} else:` closing a brace block. For each measured line:
- If the previous non-blank line was a header, the level must be greater than the top of the
  stack: push it and emit `INDENT`. Otherwise raise `IndentError` (this line).
- Else, a level greater than the top raises `IndentError` (this line, "unexpected indent").
- Else, while the top is greater than the level, pop it and emit one `DEDENT`; if the top is
  then not equal to the level, raise `IndentError` (this line, "inconsistent dedent").
- At end of input: if the last non-blank line was a header, raise `IndentError` with the
  line number of that header's `:`. Otherwise emit one `DEDENT` per level above 0 still on
  the stack, then `EOF`.

**Token stream.** `:` is a new token kind `":"`; `INDENT` and `DEDENT` tokens have kind
`"INDENT"` / `"DEDENT"` and value `None`. At bracket depth 0 every non-blank logical line
ends with exactly one `NEWLINE` (the last line gets one even without a final line break).
`INDENT` comes right after the header's `NEWLINE`; the `DEDENT`s of a measured line come
right before that line's first token; at end of input the order is the last line's
`NEWLINE`, the `DEDENT`s, then `EOF`. An empty or comment-only program is just `EOF`.
Inside braces, `NEWLINE` tokens are produced exactly as before.

**Backslash continuation.** A `\` outside strings and comments that is immediately followed
by a line break joins the next physical line to the current logical line: no `NEWLINE` is
produced and the next line's indentation is not measured. A `\` outside strings and comments
followed by anything else (a space, other text, or the end of input) raises `LexError` on
its line. In a comment, `\` is plain comment text; string escapes are unchanged.

**Syntax.** `if`, `elif`, `else`, `while` and `fn` can each take an indented block instead
of a brace block: the header ends with `:` and the block is the `INDENT ... DEDENT` that
follows (`if cond:`, `elif cond:`, `else:`, `while cond:`, `fn name(a, b):`).
- `:` must be the last token on its line (a comment may follow); anything else after it is a
  `ParseError`. A `:` header inside braces is a `ParseError` too (no `INDENT` exists there).
- Brace and indented blocks mix freely. In one `if`/`elif`/`else` chain each branch uses
  either form independently. After an indented block, `elif`/`else` (in either form) starts
  its own line at the `if`'s indentation. After a brace block the existing rule stays:
  `elif`/`else` must follow the `}` on the same line. An indented block may contain brace
  statements, whose contents are free-form.
- A statement that ends with an indented block needs no `;` or line break after it: the next
  statement follows its `DEDENT`. Inside an indented block, `;` still separates statements on
  one line.
- An indented block is a scope exactly like a brace block and runs identically.

Note the breaking change: any measured line that is indented without following a header now
raises `IndentError`, including indented top-level lines that used to be accepted.

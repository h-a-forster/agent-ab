Implement `normalize(text)`, `format_address(addr)` and `dedupe(texts)` in `addrnorm.py`. They
clean up free-form postal addresses of a (fictional) country with four regions. Keep the
`Address` dataclass and `AddressError` as they are. Standard library only. Any input that breaks
a rule below raises `AddressError`.

## Parts and tokens

Split `text` into parts at every `,`, `\n` and `\r`. In each part, replace every run of
whitespace by one space and strip it; drop parts that are then empty. There must be 2 or 3
parts: the street line, an optional unit line, and the locality line (always the last part).
"Words"/"tokens" below are the space-separated pieces of a part. Matching of keywords, codes and
names is case-insensitive.

## Units

A unit expression is either a marker word (`apt`, `apt.`, `unit`, `flat`, `suite`) followed by
the next token as identifier, or a single token `#` + identifier (`#4b`). The identifier must
match `[A-Za-z0-9]+` and is stored upper-cased in `Address.unit` (`None` when there is no unit).

- A unit line (the middle part of three) must consist of exactly one unit expression.
- In the street line, the first marker word or `#...` token (scanning left to right) and its
  identifier are taken out before anything else is parsed. A marker word that is the last token
  or whose identifier is invalid, or a `#` token with an invalid identifier, is an error.
- More than one unit in total (a unit line plus a unit in the street line, or a second unit
  expression left in the street line) is an error.

## House number

After the unit is removed, the house number is at the start or the end of the street line.
A *number token* is one of:

- `N`, `NL` or `N-L`, where `N` is `[1-9][0-9]*` and `L` a single ASCII letter; the number is
  stored as `N` followed by `L` upper-cased (`12`, `12B`; `12-b` also gives `12B`);
- a range `N-M` of two such numbers with `M > N`, stored as `N-M` (`M <= N` is an error).

If the first token is a number token, the number is at the start; otherwise the last token must
be a number token, or the last token must be a single letter preceded by a token that is a plain
`N` (then they form `NL`: `Main St 12 b` gives `12B`). If both the first and the last token are
number tokens, or no number is found, that is an error. The remaining tokens form the street
name; there must be at least one, and at least one of them must contain a letter.

## Street name

- If the last word without one trailing `.` is one of these abbreviations it is replaced:
  `st` Street, `rd` Road, `ave` Avenue, `av` Avenue, `ln` Lane, `blvd` Boulevard, `sq` Square,
  `ct` Court.
- If the street name has at least two words and the first word is `st` or `st.`, it is replaced
  by `Saint`.
- Then every word is cased: words `de`, `van`, `der`, `op` are lower case unless they are the
  first word; every other word is split at `-` and each piece gets its first character
  upper-cased and the rest lower-cased (`saint-ANNE` gives `Saint-Anne`, `5TH` gives `5th`).
  `Address.street` is the words joined by single spaces.

## Locality line

- The postcode is found with the regular expression
  `(?<![0-9A-Za-z])([1-9][0-9]{3}) ?([A-Za-z]{2})(?![0-9A-Za-z])`; there must be exactly one
  match in the line. The letters are upper-cased and must not be `SA`, `SD` or `SS`.
  `Address.postcode` is the four digits, one space and the two letters (`1234 AB`).
- Remove the matched text, collapse whitespace and strip. If what remains has at least two words
  and its last word is a region code or region name (table below), that word is the given
  region and is removed.
- The region follows from the postcode's first digit. A given region that differs from it is an
  error. `Address.region` is the region's name as in the table.

  | code | name | first digit |
  |---|---|---|
  | `NM` | Northmark | 1, 2 |
  | `SV` | Southvale | 3, 4, 5 |
  | `WB` | Westerby | 6, 7 |
  | `EH` | Eastholm | 8, 9 |

- The rest is the city; it must not be empty. It is cased with the word rule of the street name
  (no abbreviation or `Saint` replacement).

## `format_address(addr)`

Returns `"<street> <number>"`, plus `", Unit <unit>"` when there is a unit, then `"\n"`,
`"<postcode> <city>"`, `"\n"`, and the region name. No trailing newline.

## `dedupe(texts)`

Normalises every text; texts that raise `AddressError` are ignored. Texts whose `Address` values
are equal form a group. Returns the groups with at least two members as lists of indices into
`texts` (ascending), ordered by their first index.

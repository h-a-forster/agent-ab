# citekit

Author-date bibliographies and in-text citations (an APA-like house style).

```python
from citekit import Bibliography, Entry

bib = Bibliography([
    Entry(["Vincent van Gogh"], 1888, "Letters to Theo", "Arles Press", "2", "321-28"),
    Entry(["Smith, Jane", "Jones, Karl"], 2020, "On things"),
])
bib.format()
# ['van Gogh, V. (1888). Letters to Theo. Arles Press, 2, 321–328.',
#  'Smith, J., & Jones, K. (2020). On things.']
bib.cite("smith2020", "12")          # '(Smith & Jones, 2020, p. 12)'
```

All behaviour below is the documented behaviour of the library. `CitationError` (a
`ValueError`) is raised for bad input.

## Names (`citekit.names`)

`parse_name(text) -> Name(given, particle, family, suffix)`; absent parts are `""`. Runs of
whitespace inside a part collapse to one space; parts are stripped. The text is split on commas:

* **No comma** - `Given [particle ...] Family [Suffix]`. The last word is the family name. If
  there are at least three words and the last one is a suffix, it is the suffix and the word
  before it is the family name. The particle is the longest run of words starting with a
  lowercase letter directly before the family name, but the first word always belongs to the
  given name. A single word is a family name only.
  `"Ludwig van Beethoven"` -> `("Ludwig", "van", "Beethoven", "")`,
  `"Jean de la Fontaine"` -> `("Jean", "de la", "Fontaine", "")`.
* **One comma** - if the part after the comma is a suffix, the form is
  `Given [particle ...] Family, Suffix` (the first part is parsed like the no-comma form, and
  it must not carry a suffix of its own). Otherwise the form is `[particle ...] Family, Given`:
  leading lowercase words of the first part are the particle (at least one word stays in the
  family name), the rest is the family name (which may have several words), and the second
  part is the given name. `"van Gogh, Vincent"` -> `("Vincent", "van", "Gogh", "")`,
  `"García Márquez, Gabriel"` -> `("Gabriel", "", "García Márquez", "")`,
  `"Martin Luther King, Jr."` -> `("Martin Luther", "", "King", "Jr.")`.
* **Two commas** - `[particle ...] Family, Suffix, Given`:
  `"King, Jr., Martin Luther"` -> `("Martin Luther", "", "King", "Jr.")`.
* An empty part (e.g. `"Smith,"`), more than two commas, or a non-string is a `CitationError`.

Suffixes are `Jr`, `Sr`, `II`, `III`, `IV`, each with or without one trailing period
(case-sensitive). The suffix is kept as written.

`initials(given)`: the first letter of each space-separated word, upper-cased, followed by a
period, words separated by one space; a hyphenated word keeps its hyphen:
`"Martin Luther"` -> `"M. L."`, `"Jean-Paul"` -> `"J.-P."`, `""` -> `""`.

`reference_name(name)`: `particle family`, then `, ` + initials if there is a given name, then
`, ` + suffix if any: `"King, M. L., Jr."`, `"van Gogh, V."`, `"Plato"`.
`intext_name(name)`: `particle family` only: `"van Gogh"`, `"King"`.

## Folding (`citekit.folding`)

`fold(text)`: Unicode NFD decomposition, combining marks (category `Mn`) removed, then
`str.casefold()`. `fold("Émile") == "emile"`, `fold("Weiß") == "weiss"`, `fold("Øre") == "øre"`.
Folding is used for every comparison below (sorting, author identity, titles, keys).

`title_key(title)`: the folded title split on whitespace and rejoined with single spaces, with
one leading article `a`, `an` or `the` removed when another word follows it.

## Author lists (`citekit.authors`)

* `reference_authors(names)`: the `reference_name`s. One author: as is. Two or more: joined
  with `", "`, the last one preceded by `", & "`: `"Smith, J., & Jones, K."`,
  `"Ames, B., Bell, C., & Cole, D."`. With **more than seven** authors only the first six are listed,
  joined with `", "` and followed by `", et al."` (no `&`). Exactly seven are all listed.
* `intext_authors(names)`: the `intext_name`s. One: `"Smith"`; two: `"Smith & Jones"`;
  **more than two**: the first followed by `" et al."`: `"Smith et al."`.

## Page ranges (`citekit.pages`)

A page string is one part or two parts separated by `-`, `--` or an en dash (`–`, U+2013),
with optional whitespace around the separator. Anything else (empty, three parts, an empty
side) is a `CitationError`. A part made only of digits is numeric.

* When both parts are numeric and the second has fewer digits than the first, it is an
  abbreviation: the last page is the smallest number **greater than or equal to** the first
  page whose final digits equal the second part (`321-28` -> 321-328, `1499-501` ->
  1499-1501, `1999-03` -> 1999-2003, `195-4` -> 195-204). Otherwise the second part is read as
  written. A last page below the first page is a `CitationError`.
* `format_pages(text, style="full")`: numeric ranges are written `first–last` with an en dash
  and without leading zeros; a range whose first and last page are equal, and a single numeric
  page, are written as one number. `style="compact"` writes the last page with only its
  trailing digits that differ from the first page's, but at least two digits; it is written in
  full when the first page is below 100, when it is a multiple of 100, or when the two numbers
  have different lengths (`321–28`, `1496–504`, `1536–38`, `71–78`, `100–104`, `998–1002`).
  Non-numeric pages (`e101-e110`, `xii`) are returned as written, the two parts joined with an
  en dash. Any other style is a `CitationError`.
* `page_count(text)`: number of pages of a numeric range or single page, both ends inclusive;
  `None` for non-numeric pages.

## Bibliography (`citekit.bibliography`)

`Entry(authors, year, title, container="", volume="", pages="", key=None)`: `authors` is a
non-empty list of name strings (empty is a `CitationError` when the bibliography is built);
`year` is an `int` or `None` (no date).

**Keys.** An entry without a key gets one: the `fold`ed family name (without particle) of its
first author reduced to the characters `a-z0-9`, followed by the year (or `nd`):
`"Émile Zola"`, 1880 -> `zola1880`; `"Écrivain, Anne"`, 2020 -> `ecrivain2020`. If that key
is already taken (by an explicit key or an earlier entry, in input order), `-2`, `-3`, ... is
appended. Duplicate explicit keys are a `CitationError`.

**Order.** `keys()` / `format()` list entries sorted by:
1. the authors, compared author by author (a list that is a prefix of another sorts first);
   each author by folded family name, then folded given name, then folded particle, then
   folded suffix without a trailing period. So particles are ignored for sorting:
   `van Gogh` sorts under G;
2. the year, entries without a year first;
3. `title_key`;
4. input order.

**Disambiguation.** Entries whose author lists are identical and whose years are equal (two
`None` years are equal) get letters `a`, `b`, `c`, ... in order of `title_key`, then input
order. Two author lists are identical when they have the same length and each pair of authors
has equal folded family name, particle, initials and suffix (trailing period ignored); a list
that only shares its first author is a different list. The year label is the year followed by
the letter (`2020a`), or `n.d.` / `n.d.-a` without a year. `year_label(key)` returns it.

**References.** `reference(key)`:
`{reference_authors} ({year label}). {title}.` - the period after the title is omitted when
the title already ends with `.`, `?` or `!`. If there is a container: ` {container}`, then
`, {volume}` if any, then `, {pages}` (pages in `full` style) if any, then `.`.

**Citations.** `label(key)` is `intext_authors` of the entry. `cite(key, locator=None)`:
`({label}, {year label})`; with a locator, `, p. {locator}` for a single page (stripped, as
written) or `, pp. {pages}` (full style) for a range: `(Smith & Jones, 2020a, pp. 5–9)`.
`cite_many(keys)`: the distinct keys in bibliography order; adjacent works with the same label
are merged as `label, year, year`; groups are separated by `; `:
`(Smith, 2019, 2020a; Zola, 1880)`. An empty list is a `CitationError`. Unknown keys are a
`CitationError` everywhere.

Run the tests with `python -m unittest discover -s tests -t .`.

Implement `normalize(raw, default_area=None)` and `dedupe(raws, default_area=None)` in
`phonenorm.py`. They clean up phone numbers typed by hand for the (fictional) numbering plan of a
country with calling code `293`. Keep `Phone` and `PhoneError` as they are. Standard library
only. A number that breaks any rule below raises `PhoneError`.

## The numbering plan

A national significant number (NSN) is a string of digits. Valid NSNs:

| kind | NSN | area code | national format |
|---|---|---|---|
| `mobile` | `7` then 8 digits, or `8` then a digit `1`-`9` then 7 digits | | `0` + NSN[0:2], space, NSN[2:5], space, NSN[5:] |
| `geographic` | `2`, then 7 digits | `2` | `0` + area, space, 3 digits, space, 4 digits |
| `geographic` | `3`, `4` or `5`, then 1 digit, then 6 digits | first 2 digits | `0` + area, space, 3 digits, space, 3 digits |
| `geographic` | `6`, then 2 digits, then 5 digits | first 3 digits | `0` + area, space, 2 digits, space, 3 digits |
| `tollfree` | `800`, then 6 digits | | `0800`, space, 3 digits, space, 3 digits |
| `premium` | `900`, then 6 digits | | `0900`, space, 3 digits, space, 3 digits |

The subscriber part of a geographic number (the digits after the area code) must not start with
`0` or `1`. Mobile examples: NSN `712345678` is `071 234 5678`. Anything that fits no row is
invalid.

A **short code** is exactly three digits starting with `1` (such as `112`), written with no
prefix of any kind.

## Reading `raw`

1. Strip leading and trailing whitespace.
2. **Extension.** If the string ends with `;ext=` followed by 1 to 6 digits, or with whitespace,
   then `ext`, `ext.`, `x` or `#` (case-insensitive), optional whitespace and 1 to 6 digits, that
   part is removed and the digits are the extension. Otherwise the extension is `None`.
3. **Characters.** What remains may contain only digits, ASCII letters, spaces, `-`, `.`, `/`,
   `(`, `)` and a `+` that must be the first character and be followed directly by a digit.
   There is at most one `(` ... `)` pair; it must contain only 1 to 4 digits.
4. **Letters** are vanity letters and map to keypad digits, case-insensitively: ABC 2, DEF 3, GHI
   4, JKL 5, MNO 6, PQRS 7, TUV 8, WXYZ 9.
5. **Prefix.** Remove the separators (spaces, `-`, `.`, `/`, parentheses) and look at the digit
   string:
   - `+293...` or `00293...`: international form; the NSN is the rest. If the NSN starts with a
     `0` that was written as `(0)` directly after the country code (separators in between are
     allowed: `+293 (0)2 ...`), that `0` is dropped. Any other `+` or `00` prefix is an error.
   - otherwise `0...`: national form; the NSN is the rest after the `0`.
   - otherwise, a string of exactly three digits starting with `1`, with no letters, is a short
     code.
   - otherwise it is a local number: `default_area` is required (else error) and the NSN is
     `default_area` followed by the digits. The local digits must be exactly as long as the
     subscriber part of that area (7, 6 or 5 digits), else error.
6. **Vanity rules.** Letters are only allowed when the result is `tollfree` or `premium`. Such a
   number may be written with more letters than needed: if its NSN is longer than 9 digits and
   every digit after the 9th came from a letter, the extra digits are dropped.
7. The NSN must then be valid per the table. A short code cannot have an extension.

`default_area` (when not `None`) must be a string that is a valid area code (`2`, `30`-`59`,
`600`-`699`); otherwise `normalize` raises `ValueError`, even if it is not needed.

## Result

`Phone(e164, kind, national, extension)`: `e164` is `"+293" + NSN` (`None` for a short code),
`kind` one of `mobile`, `geographic`, `tollfree`, `premium`, `short`, `national` the national
format from the table (for a short code its three digits), `extension` a string or `None`.

## `dedupe(raws, default_area=None)`

Returns `(groups, invalid)`. `invalid` lists the indices of the raws that raise `PhoneError`, in
ascending order. Among the others, raws whose `Phone` results have equal `e164`, `national` and
`extension` form a group; `groups` lists the groups with at least two members, each as an
ascending list of indices, ordered by first index. A `ValueError` for a bad `default_area`
propagates.

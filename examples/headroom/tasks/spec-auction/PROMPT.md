Implement `clear(text, units, reserve="0")` in `auction.py` (a stub now): it clears a sealed-bid,
uniform-price, multi-unit auction. Follow the specification exactly; everything in it is
checked. Standard library only.

## Interface

```python
class AuctionError(ValueError): ...

@dataclass(frozen=True)
class Result:
    allocations: list[tuple[str, int]]    # (bidder, units)
    clearing_price: Decimal | None
    unsold: int
    payments: dict[str, Decimal]

def clear(text: str, units: int, reserve: str = "0") -> Result: ...
```

Keep `AuctionError` and `Result` as defined in the stub.

## Input

`units` (the supply) must be an `int` >= 0 (`bool` is rejected). `reserve` is a **price**
string. A **price** is one or more ASCII digits, optionally followed by `.` and one or two ASCII
digits (`7`, `7.5`, `07.25`; not `.5`, `7.`, `7.125`, `-1`, `1e3`). Prices are compared as
decimal numbers (`7.5` equals `7.50`).

`text` holds one bid per line. Lines are separated by `\n` or `\r\n`; each line is stripped,
empty lines and lines starting with `#` are ignored, and the rest are split on runs of
whitespace into tokens:

```
<bidder> <qty>@<price> [min=<n>]
```

`<bidder>` is one or more lowercase ASCII letters; `<qty>` and `<n>` are ASCII digit strings
with value >= 1, and `<n>` must not exceed `<qty>` (default `min` is 1). The bids' submission
order is their order in the text. A bidder may place several bids, but two bids of the same
bidder at equal prices are an error. Every violation is an `AuctionError`.

## Clearing

1. Bids with a price below `reserve` are ignored (a price equal to `reserve` takes part).
2. The remaining bids are grouped into **price levels** (equal prices), processed from the
   highest price down, with `R` the supply not yet allocated (initially `units`). Processing
   stops when `R` is 0 or the levels run out.
3. At a level, let `D` be the total `qty` of its bids still in play. If `D <= R`, every bid in
   play gets its full `qty`, `R -= D`, and processing moves to the next level.
4. Otherwise the level is **rationed**: each bid in play gets a share of `R` pro rata to its
   `qty`: first `floor(R * qty / D)`, then the units still left over go one each to the bids with
   the largest remainder `(R * qty) mod D`, ties going to the bid submitted earlier.
5. If any bid's share is greater than 0 but less than its `min`, all such bids are taken out of
   play at this level (they get nothing) and step 3 is repeated for this level with the bids
   still in play (same `R`). A bid whose share is 0 stays in play. When no bid is taken out, the
   shares are final and `R` becomes 0.

## Result

- `allocations`: one entry per bidder who received at least one unit, with their units summed
  over all their bids, sorted by units descending, then bidder name ascending.
- `clearing_price`: the lowest price among bids that received at least one unit, as a
  `Decimal` parsed from that bid's price text; `None` if nothing was allocated.
- `unsold`: `units` minus the units allocated.
- `payments`: for every bidder in `allocations`, their units times `clearing_price` (exact
  `Decimal` arithmetic); `{}` when nothing was allocated.

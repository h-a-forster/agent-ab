`geoping.match_pings(pings, radius, window)` (in `geoping/match.py`) compares every ping with
every earlier ping, so it is quadratic. Our nightly batches have 100,000 pings and it never
finishes.

Make it handle 100,000 pings in under 15 seconds. The timing input is realistic: timestamps
rise by 0-2 per ping, coordinates are spread over a 10,000 x 10,000 square (negative values
included), about 2,000 devices, `radius=150`, `window=4000`.

The result must be identical to what the current implementation returns, for every input,
including every rule documented in `README.md`:

- inclusive radius (exact integer squared distance) and inclusive time window;
- pings from the same device never match;
- a ping chosen as a match cannot be chosen again;
- ties: smallest squared distance, then the larger `t`, then the later position in the input;
- `radius` and `window` validation (`ValueError` for negative or non-`int` values, `bool`
  included) and `ValueError` for pings out of time order;
- coordinates can be negative; `radius` can be 0; `pings` can be any iterable.

Keep the signature and return format unchanged. Standard library only.

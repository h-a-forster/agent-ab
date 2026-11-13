# parcelrates

Parcel shipping rate calculator: billable weight, zones, surcharges, multi-piece quotes.
This file is the specification; the code must behave exactly as described here.

Money is always an `int` number of cents. Measurements may be given as `int`, `float`
(converted through `str`), `str` or `Decimal`, and are handled as `Decimal`.

## Errors

`RateError` is the base class. `InvalidInput` (also a `ValueError`) for malformed input,
`UnknownZone` (also a `LookupError`) when a destination has no zone or a rate card has no
price for a zone, `NotShippable` when a piece is over the hard limits.

## Pieces

`Piece(weight, length, width, height, units="imperial")`: `units` is `"imperial"` (pounds,
inches) or `"metric"` (kilograms, centimetres). All four values must be > 0.

- `actual_weight_lb(piece)`: the weight in pounds, unrounded (kg x 2.20462).
- `rated_actual_weight(piece)`: `actual_weight_lb` rounded **up** to a whole pound (`int`).
  Metric weights are converted first and then rounded: 2.3 kg = 5.070626 lb -> 6.
- `dimensions_in(piece)`: the three sides converted to inches (cm / 2.54) and each rounded
  **up** to a whole inch, as a tuple of ints sorted longest first. A side that is already a
  whole number of inches is unchanged (20 stays 20, 20.1 becomes 21). Every size rule below
  uses these rounded sides.
- `length_plus_girth(piece)`: `longest + 2 * (second + third)`.
- `dim_weight(piece)`: with `volume = longest * second * third` (rounded sides), 0 when
  `volume <= 1728`; otherwise `ceil(volume / 139)`.
- `is_oversize(piece)`: `length_plus_girth > 130`.
- `billable_weight(piece)`: `max(rated_actual_weight, dim_weight)`, and at least 90 when the
  piece is oversize. It first checks the hard limits and raises `NotShippable` when the
  longest side is > 108, `length_plus_girth` is > 165, or `actual_weight_lb` is > 150.

## Zones

`ZoneChart(rows, remote=())`: `rows` are `(first_prefix, last_prefix, zone)` with 3-digit
prefix strings and a positive int zone; `remote` are `(first_prefix, last_prefix)` ranges.
Ranges are **inclusive at both ends** (`("300", "349", 5)` covers prefixes 300 to 349).
Overlapping or reversed ranges raise `InvalidInput`.

- `postal_prefix(postal)`: the first three digits of a 5-digit string (surrounding whitespace
  ignored) as an int; anything else raises `InvalidInput`.
- `chart.zone_for(postal)`: the zone whose range contains the prefix, else `UnknownZone`.
- `chart.is_remote(postal)`: whether a remote range contains the prefix.

## Rate cards

`RateCard(name, rates, extra_per_lb, minimum=0, fuel_percent=0)`. `rates[zone]` lists the
prices (cents) for 1 lb, 2 lb, ..., N lb; `extra_per_lb` must have the same zones.
`card.base_rate(zone, weight)` (whole pounds >= 1) is `rates[zone][weight - 1]` up to N, and
`rates[zone][-1] + (weight - N) * extra_per_lb[zone]` above N. A zone the card does not list
raises `UnknownZone`.

## Surcharges

`SURCHARGES`: `AHS` additional handling 1850, `OVS` oversize 9500 (both per piece), `RES`
residential 525 and `RAS` remote area 1200 (both once per shipment, however many pieces).

- `needs_additional_handling(piece)`: longest side > 48, or second-longest side > 30, or
  `actual_weight_lb` > 50.
- `surcharges_for(piece)`: `[("OVS", 9500)]` for an oversize piece (oversize **replaces**
  additional handling, so an oversize piece never also gets AHS); otherwise `[("AHS", 1850)]`
  when it needs additional handling; otherwise `[]`.

## Quotes

`Shipment(pieces, destination, residential=False)` needs at least one `Piece`.

`quote(shipment, card, chart)` returns a frozen `Quote(service, zone, weights, lines,
transport, surcharges, fuel, total)`:

- `zone = chart.zone_for(destination)`; `weights` are the pieces' billable weights.
- `lines` (a tuple of `(code, cents)`), in this order: for each piece `i` (1-based, in
  shipment order) `("BASE#i", base_rate)` followed by its piece surcharge, if any, as
  `("OVS#i", ...)` or `("AHS#i", ...)`; then `("RES", 525)` if residential; then
  `("RAS", 1200)` if the destination is remote; then `("FUEL", fuel)` (always present); then
  `("MIN", adjustment)` only when the minimum applies.
- `transport` is the sum of the BASE lines; `surcharges` the sum of OVS, AHS, RES and RAS.
- `fuel` is computed **once for the whole shipment**:
  `fuel_percent / 100 * (transport + surcharges)`, rounded to a whole cent, half up.
- `total = transport + surcharges + fuel`; if that is below `card.minimum`, a `MIN` line of
  `minimum - total` is added and `total` becomes `minimum`.

`compare(shipment, cards, chart)` quotes the shipment with each card and returns
`[(service, total), ...]` sorted by total ascending, ties by service name ascending. Cards
without a price for the zone are left out; a destination without a zone raises `UnknownZone`.

## Tests

`python -m unittest discover -s tests -t .`

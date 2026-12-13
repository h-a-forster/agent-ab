Implement `decode(report, received)` in `metar.py`. It decodes one aviation weather report
(a simplified METAR) into an `Observation`. Keep `MetarError`, `Wind`, `Layer` and `Observation`
as they are. Standard library only. Any rule violation raises `MetarError`. Wherever a value is
rounded below, it is rounded to the nearest integer with ties away from zero, computed exactly
with `decimal.Decimal` (`ROUND_HALF_UP`).

## Tokens

Strip `report`; if it ends with `=`, remove that one `=` and strip again. Split on runs of
whitespace. The groups below must appear in this order; every group is optional unless stated
otherwise. Each token must be consumed by the next group that accepts it; a token that no
remaining group accepts is an error.

1. `METAR` or `SPECI` (ignored).
2. **Station** (required): 4 letters `A`-`Z`.
3. **Time** (required): `DDHHMMZ`. Hours `00`-`23`, minutes `00`-`59`. The date is day `DD` of
   the month of `received` (a `datetime.date`) if `DD <= received.day`, else of the month
   before. If that day does not exist in that month, error. `Observation.time` is a naive
   `datetime`.
4. `AUTO` (sets `auto`) or `COR` (sets `corrected`).
5. **Wind**: `dddffKT`, `dddffGggKT` or the same with `MPS` instead of `KT`. `ddd` is three
   digits (a multiple of 10 from `010` to `360`, or `000` only together with speed 0) or `VRB`
   (direction `None`); `ff` and `gg` are two or three digits. A gust must be greater than the
   speed (compared as written). `MPS` values are converted to knots: value * 1.943844, rounded.
6. **Variable direction**: `dddVddd`, both multiples of 10 from `010` to `360` and different.
   Only allowed directly after a wind group; stored in `Wind.variable`.
7. **Visibility**, one of:
   - `CAVOK`: visibility 10000 m, and no weather or cloud groups may follow;
   - four digits: metres; `9999` means 10000;
   - statute miles: `NSM`, `N/DSM`, or a token `N` followed by a token `N/DSM` (whole plus
     fraction, e.g. `1 1/2SM`), each optionally prefixed by `M` (the `M` goes on the first
     token). `N` is one or two digits, `D` one or two digits, a fraction needs `0 < N < D`.
     Metres = miles * 1609.344, rounded.
8. **Weather**: up to 3 groups. A group is an optional intensity `+`, `-` or `VC`, an optional
   descriptor (`MI BC PR DR BL SH TS FZ`), then 1 to 3 phenomena (`DZ RA SN SG PL GR GS UP BR FG
   FU VA DU SA HZ PO SQ FC SS DS`). The descriptor `TS` may stand without phenomena; otherwise at
   least one phenomenon is needed. Stored as the tokens as written.
9. **Clouds**: either one of `SKC NSC CLR NCD` (no layers), or 1 to 4 layers `FEWhhh`, `SCThhh`,
   `BKNhhh`, `OVChhh` (each optionally followed directly by `CB` or `TCU`), or a single `VVhhh`
   (vertical visibility, cover `VV`, which must be the only layer). `hhh` is three digits,
   hundreds of feet. Layer heights must be strictly increasing.
10. **Temperature**: `TT/DD` or `TT/`, each a two-digit number in degrees C with prefix `M` for
    negative (`M05` is -5, `M00` is 0). The dew point may not be above the temperature.
11. **Pressure**: `Qpppp` (hPa) or `Apppp` (hundredths of inHg, converted: inHg * 33.8639,
    rounded to hPa).
12. **Remarks**: a token `RMK`, `NOSIG`, `BECMG` or `TEMPO` and everything after it, whatever
    it contains; `remarks` is those tokens joined with single spaces (`None` if absent).

## Derived values

- **Ceiling**: the height in feet (`hhh * 100`) of the lowest `BKN`, `OVC` or `VV` layer; `None`
  if there is none.
- **Category**, with a missing visibility or ceiling counting as unlimited:
  - `LIFR` if ceiling < 500 ft or visibility < 1600 m;
  - else `IFR` if ceiling < 1000 ft or visibility < 4800 m;
  - else `MVFR` if ceiling <= 3000 ft or visibility <= 8000 m;
  - else `VFR`.

## Result

`Observation(station, time, auto, corrected, wind, visibility, weather, clouds, ceiling,
temperature, dew_point, pressure, category, remarks)`: `wind` is
`Wind(direction, speed, gust, variable)` (knots, `gust` `None` when absent, `variable` a tuple
`(from, to)` or `None`) or `None`; `visibility` metres (`int`) or `None`; `weather` a tuple of
strings; `clouds` a tuple of `Layer(cover, height, type)` (`height` in feet, `type` `"CB"`,
`"TCU"` or `None`); `ceiling` feet or `None`; `temperature`, `dew_point`, `pressure` (hPa)
integers or `None`.

Implement `parse_track(text)` in `gpstrack.py`. It turns a GPS receiver log (two NMEA-style
sentence types) into cleaned track points and segments. Keep `Point`, `Segment` and `Track` as
they are. Standard library only. Coordinates and distances are `float`; the hidden tests compare
latitudes and longitudes with a tolerance of 1e-7 degrees and distances with a tolerance of
0.1 m, everything else exactly.

## Sentences

`text` is split with `str.splitlines()`; lines are numbered from 1; each line is stripped and
empty lines are ignored. A sentence is `$`, a body, `*` and two hexadecimal digits (either case).
The checksum is the XOR of the character codes of every body character; if it differs from the
hex value the line gets error `"checksum"`. A line that is not of this shape gets `"syntax"`.
The body is split at `,` into fields. A first field other than `GPRMC` or `GPGGA` means the
sentence is ignored (no error). Field errors in a known sentence give `"syntax"`.

**`GPRMC`**: exactly 10 fields: `GPRMC, time, status, lat, N|S, lon, E|W, speed, course, date`.
**`GPGGA`**: exactly 10 fields: `GPGGA, time, lat, N|S, lon, E|W, fix, sats, hdop, alt`.

- `time`: `hhmmss` optionally followed by `.` and 1 to 3 digits (fraction of a second); a real
  time of day.
- `status`: `A` (valid) or `V` (void).
- `lat`: `ddmm.m...` (2 digits degrees, 2 digits minutes, `.`, one or more digits); `lon`:
  `dddmm.m...` (3 digits degrees). Minutes must be below 60; latitude at most 90 degrees and
  longitude at most 180 degrees in total. Value = degrees + minutes / 60, negative for `S`/`W`.
- `speed` (knots) and `course` (degrees): empty (`None`) or a decimal number `[0-9]+(\.[0-9]+)?`,
  stored as `float`.
- `date`: `ddmmyy`, year `2000 + yy`; a real date.
- `fix`: one digit `0`-`8`; `sats`: one or two digits; `hdop`: decimal number as for `speed`;
  `alt` (metres): `-?[0-9]+(\.[0-9]+)?`. All four are required.

## Accepted sentences

- A `GPRMC` with status `V` is ignored entirely (after its checks). With status `A` it gives a fix
  at `date + time` (UTC) and becomes the *current RMC*.
- A `GPGGA` with fix `0` is ignored entirely. Otherwise it gets error `"quality"` if `sats < 4` or
  `hdop > 5.0`. Then it needs a current RMC (else error `"nodate"`): its date is the current RMC's
  date, plus one day if the GGA time of day is earlier than the current RMC's time of day.

Checks happen in the order: shape (`syntax`), `checksum`, field `syntax`, `quality`, `nodate`; a
line gets only the first error and a line with an error is ignored afterwards.

## Points

Accepted fixes are turned into points in line order. A fix whose timestamp equals that of an
existing point (from any earlier line) is merged into it: the point keeps its position, and
fields it does not have yet are filled from the fix (`speed`/`course` from an RMC, `alt`, `sats`
and `hdop` from a GGA). Otherwise the fix creates a new point, remembering its line number.

Then the points are cleaned, in creation order, against the last *kept* point:

1. error `"order"` (with the point's line number) if its timestamp is not later than the last kept
   point's;
2. error `"jump"` if the speed needed to get there from the last kept point is above 250 km/h
   (distance / elapsed time; exactly 250 is fine).

A point with an error is dropped. Distances use the haversine formula with Earth radius 6371000 m:
`2 * R * asin(sqrt(sin(dlat / 2)**2 + cos(lat1) * cos(lat2) * sin(dlon / 2)**2))` with angles
in radians.

## Segments

Kept points are split into segments: a new segment starts when the time since the previous kept
point is more than 60 seconds (exactly 60 stays in the segment). `Segment(start, end, points,
distance)`: first and last timestamp, number of points, and the sum of the distances between
consecutive points of the segment, in metres.

## Result

`parse_track(text)` returns `Track(points, segments, errors)`: `points` the kept points in time
order as `Point(time, lat, lon, speed, course, alt, sats, hdop)` (`time` a naive `datetime` in
UTC, missing fields `None`, `sats` an `int`, the others `float`), `segments` in time order, and
`errors` a list of `(line_number, code)` sorted by line number.

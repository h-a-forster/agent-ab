Implement `parse(text)`, `departures(tt, stop, day, holidays=frozenset())` and
`connections(tt, origin, dest, day, holidays=frozenset())` in `timetable.py`. They read a
printed bus timetable and answer questions about it. Keep `TimetableError`, `Departure` and
`Connection` as they are; the `Timetable` object returned by `parse` is yours to design (it is
only passed back to the other two functions). Standard library only. Any rule violation in
`parse` raises `TimetableError`.

## File format

`text` is split with `str.splitlines()`. Everything from a `#` to the end of a line is a
comment; lines that are then blank are ignored. Tokens are separated by runs of whitespace.
Lines come in this order: any number of `NOTE` lines, exactly one `TRIPS` line, then one or more
stop rows. Anything else (a `NOTE` after `TRIPS`, a second `TRIPS`, no `TRIPS`, no stop rows) is
an error.

```
NOTE a Mo-Fr except Hol
NOTE b Sa,Su,Hol
TRIPS 101a 103b 105 107ab
Central Station  06:10        07:15  23:40  08:00
Market           06:18/06:20  -      23:52  -
Harbour          06:30        -      00:05  08:20
```

**NOTE lines**: `NOTE <letter> <spec>` where `<letter>` is one lower-case ASCII letter, defined at
most once, and `<spec>` is one or three tokens: `<list>` or `<list> except <list>`. A `<list>`
is comma-separated items (no spaces): a day `Mo Tu We Th Fr Sa Su`, a range of two days
`Fr-Mo` (inclusive, wrapping past Sunday, so `Fr-Mo` is Fr, Sa, Su, Mo; `Mo-Mo` is just Mo), `Hol`,
or `daily` (all seven days).

**TRIPS line**: `TRIPS` followed by one or more trip codes `<digits><letters>`: one or more
ASCII digits, the trip number (an `int`; `0105` is 105), then zero or more distinct lower-case
letters, each of which must be defined by a NOTE. Two trips with the same number are an error.

**Stop rows**: if the timetable has N trips, the last N tokens of a row are its cells (one per
trip, in TRIPS order) and the tokens before them, joined with single spaces, are the stop name.
A row with fewer than N + 1 tokens is an error; so is a stop name used twice. A cell is `-` (the
trip does not serve the stop), a time `HH:MM`, or `HH:MM/HH:MM` (arrival/departure). A single
time is both the arrival and the departure. `HH` is `00` to `47`, `MM` is `00` to `59`; the
value is minutes from the start of the service day.

Every trip must serve at least two stops.

## Times within a trip

In a `HH:MM/HH:MM` cell the departure must not be less than the arrival as written (write
`23:58/24:02`, not `23:58/00:02`); otherwise it is an error. Then walk a trip's served stops in
order: when a stop's arrival is less than the previous served stop's departure, 24 hours are
added to both the arrival and the departure of that stop, repeatedly, until the arrival is not
less. So `23:40` followed by `00:05` gives 23:40 and 24:05 (the next calendar day). Equal
consecutive times are fine.

## Which days a trip runs

A trip's service date is the date its first time belongs to; later times count from the same
service date (minute 1445 is 00:05 the next day).

A date `d` *matches* a `<list>` if `d`'s weekday is in it or if `d` is in `holidays` and the list
contains `Hol`. A note allows `d` if `d` matches its first list and does not match its `except`
list. A trip runs on service date `d` if every one of its notes allows `d` (no notes: every
date).

## `departures(tt, stop, day, holidays=frozenset())`

Every departure from `stop` whose datetime falls on calendar date `day`, by trips running on
their service date (which can be `day` or the day before, for times past midnight). The last
stop a trip serves has no departure. Returns `Departure(time, trip, destination)` items: `time`
is a naive `datetime`, `trip` the trip number, `destination` the name of the last stop the trip
serves. Sorted by `time`, then `trip`. An unknown stop raises `KeyError`.

## `connections(tt, origin, dest, day, holidays=frozenset())`

Direct trips with service date `day` that serve `origin` and, at a later stop of the trip,
`dest`. Returns `Connection(trip, depart, arrive)` items: `depart` is the departure datetime at
`origin`, `arrive` the arrival datetime at `dest`. Sorted by `arrive` ascending, then `depart`
descending (the later departure first), then `trip` ascending. An unknown stop raises
`KeyError`.

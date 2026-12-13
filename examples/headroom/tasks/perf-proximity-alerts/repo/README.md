# geoping

Finds, for each location ping, the closest earlier ping from a different device that was
recorded close by and recently enough: the raw material for contact alerts.

```python
from geoping import match_pings

pings = [
    ("p1", "dev-a", 100, 0, 0),
    ("p2", "dev-b", 104, 3, 4),
]
match_pings(pings, radius=5, window=10)
# [("p1", None, None), ("p2", "p1", 25)]
```

## Rules

- A ping is `(ping_id, device, t, x, y)`; `t`, `x`, `y` are ints (coordinates may be
  negative). `pings` is any iterable; the pings must be in non-decreasing `t` order, otherwise
  `ValueError` is raised (before any result is produced).
- `radius` and `window` must be non-negative `int`s (`bool` is not accepted), otherwise
  `ValueError`.
- Ping `i` may match an earlier ping `j` (earlier position in the input) when all hold:
  - the devices differ (`!=`);
  - `t_i - t_j <= window` (inclusive);
  - the squared distance `(x_i - x_j)**2 + (y_i - y_j)**2 <= radius**2` (inclusive, exact
    integer arithmetic);
  - `j` has not already been chosen as the match of another ping. Each ping can be chosen as
    a match at most once; being chosen does not stop it from getting a match of its own (it
    already has one or not), and a ping that found a match can still be chosen later.
- Among the candidates, the match is the one with the smallest squared distance; ties go to
  the larger `t_j`, then to the later position in the input.
- The result has one `(ping_id, match_id, dist2)` per ping, in input order, where `dist2` is
  the squared distance; `(ping_id, None, None)` when there is no candidate.

Run the tests with `python -m unittest discover -s tests -t .`.

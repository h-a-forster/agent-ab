# counterq

Simulates a service counter (tellers, a priority queue, impatient customers) to size the
staffing plan.

```python
from counterq import simulate

customers = [
    ("c1", 0, 5, 0, None),  # (id, arrival, service, priority, patience)
    ("c2", 1, 3, 0, 2),
    ("c3", 2, 4, 1, None),
]
simulate(customers, tellers=1)
# [("c1", 0, 0), ("c2", None, 3), ("c3", 0, 5)]
```

## Rules

- A customer is `(customer_id, arrival, service, priority, patience)`: `arrival` an
  `int >= 0`, `service` an `int >= 1`, `priority` an `int` (higher is served first),
  `patience` `None` (waits forever) or an `int >= 0`. `tellers` is an `int >= 1`. Anything
  else (`bool` included) raises `ValueError` before the simulation starts. Customers may be
  listed in any order of arrival.
- Tellers are numbered `0 .. tellers - 1`; all are free at the start and count as free since
  time 0.
- The simulation jumps from event time to event time (an arrival, the end of a service, or
  the deadline `arrival + patience` of a waiting customer). At each such time `T`, in this
  order:
  1. every service ending at `T` frees its teller, which counts as free since `T`;
  2. every customer arriving at `T` starts waiting;
  3. while a teller is free and a customer is waiting, the waiting customer with the highest
     priority (then the earliest arrival, then the earliest position in the input) starts
     service at `T` with the free teller that has been free the longest (smallest
     free-since time, then lowest number); that teller is busy until `T + service`;
  4. every customer still waiting whose deadline is `T` leaves at `T`.

  So a customer with patience 0 is served only if a teller is free for them at their
  arrival time, and a teller freed exactly at a customer's deadline still serves them.
- The result has one tuple per customer, in input order: `(customer_id, teller, start)` if
  served, `(customer_id, None, time_left)` if they left.

Run the tests with `python -m unittest discover -s tests -t .`.

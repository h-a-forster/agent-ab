"""Discrete-event simulation of a service counter with priorities and impatient customers.

See README.md for the rules.
"""


def _is_int(value):
    return type(value) is int


def _validate(customers, tellers):
    if not _is_int(tellers) or tellers < 1:
        raise ValueError("tellers must be an int >= 1")
    for index, (_, arrival, service, priority, patience) in enumerate(customers):
        if not _is_int(arrival) or arrival < 0:
            raise ValueError(f"customer {index}: bad arrival")
        if not _is_int(service) or service < 1:
            raise ValueError(f"customer {index}: bad service time")
        if not _is_int(priority):
            raise ValueError(f"customer {index}: bad priority")
        if patience is not None and (not _is_int(patience) or patience < 0):
            raise ValueError(f"customer {index}: bad patience")


def simulate(customers, tellers):
    """Simulate the counter.

    `customers` is an iterable of (customer_id, arrival, service, priority, patience).
    Returns one (customer_id, teller, time) per customer in input order: the teller number
    and start time if served, or (customer_id, None, time_left) if the customer gave up.
    """
    customers = list(customers)
    _validate(customers, tellers)
    n = len(customers)
    state = ["pending"] * n  # pending -> waiting -> served | left
    result = [None] * n
    busy_until = [None] * tellers  # None: free
    free_since = [0] * tellers
    active = list(range(n))  # customers not yet served or gone, in input order
    while True:
        active = [i for i in active if state[i] in ("pending", "waiting")]
        # The next event: an arrival, the end of a service, or a waiting customer's deadline.
        times = []
        for i in active:
            _, arrival, _, _, patience = customers[i]
            if state[i] == "pending":
                times.append(arrival)
            elif patience is not None:
                times.append(arrival + patience)
        times.extend(t for t in busy_until if t is not None)
        if not times:
            break
        now = min(times)
        # 1. Services ending now free their tellers.
        for teller in range(tellers):
            if busy_until[teller] == now:
                busy_until[teller] = None
                free_since[teller] = now
        # 2. Customers arriving now join the queue.
        for i in active:
            if state[i] == "pending" and customers[i][1] == now:
                state[i] = "waiting"
        # 3. Free tellers take waiting customers: highest priority, then earliest arrival,
        #    then input order; the teller free the longest, then the lowest number.
        while True:
            free = [t for t in range(tellers) if busy_until[t] is None]
            waiting = [i for i in active if state[i] == "waiting"]
            if not free or not waiting:
                break
            waiting.sort(key=lambda i: (-customers[i][3], customers[i][1], i))
            free.sort(key=lambda t: (free_since[t], t))
            i = waiting[0]
            teller = free[0]
            state[i] = "served"
            result[i] = (customers[i][0], teller, now)
            busy_until[teller] = now + customers[i][2]
        # 4. Customers whose patience runs out now and who were not served leave.
        for i in active:
            cid, arrival, _, _, patience = customers[i]
            if state[i] == "waiting" and patience is not None and arrival + patience == now:
                state[i] = "left"
                result[i] = (cid, None, now)
    return result

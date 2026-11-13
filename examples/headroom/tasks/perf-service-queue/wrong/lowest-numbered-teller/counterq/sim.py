"""Discrete-event simulation of a service counter with priorities and impatient customers.

See README.md for the rules.
"""

import heapq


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
    result = [None] * n
    arrivals = sorted(range(n), key=lambda i: customers[i][1])  # stable: input order on ties
    next_arrival = 0
    busy = []                                  # (end time, teller)
    free = list(range(tellers))                # free tellers, lowest number first
    heapq.heapify(free)
    waiting = []                               # (-priority, arrival, index)
    deadlines = []                             # (deadline, index) of waiting customers
    done = [False] * n
    INF = float("inf")
    while True:
        now = INF
        if next_arrival < n:
            now = customers[arrivals[next_arrival]][1]
        if busy and busy[0][0] < now:
            now = busy[0][0]
        while deadlines and done[deadlines[0][1]]:
            heapq.heappop(deadlines)
        if deadlines and deadlines[0][0] < now:
            now = deadlines[0][0]
        if now == INF:
            break
        while busy and busy[0][0] == now:
            _, teller = heapq.heappop(busy)
            heapq.heappush(free, teller)
        while next_arrival < n and customers[arrivals[next_arrival]][1] == now:
            i = arrivals[next_arrival]
            next_arrival += 1
            _, arrival, _, priority, patience = customers[i]
            heapq.heappush(waiting, (-priority, arrival, i))
            if patience is not None:
                heapq.heappush(deadlines, (arrival + patience, i))
        while free:
            while waiting and done[waiting[0][2]]:
                heapq.heappop(waiting)
            if not waiting:
                break
            _, _, i = heapq.heappop(waiting)
            teller = heapq.heappop(free)
            done[i] = True
            result[i] = (customers[i][0], teller, now)
            heapq.heappush(busy, (now + customers[i][2], teller))
        while deadlines and deadlines[0][0] == now:
            _, i = heapq.heappop(deadlines)
            if not done[i]:
                done[i] = True
                result[i] = (customers[i][0], None, now)
    return result

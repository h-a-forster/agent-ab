`counterq.simulate(customers, tellers)` (in `counterq/sim.py`) finds every next event by
scanning all customers and re-sorts the queue for every assignment, so it is quadratic. The
staffing study simulates a month: 200,000 customers (arrivals spread over 400,000 time
units and listed in random order, services of 20-160, priorities 0-2, 30% with unlimited
patience and the rest with patience up to 3,000) at 44 tellers, and it does not finish.

Make that simulation run in under 10 seconds.

The output must stay identical to what the current implementation returns, for every input.
All rules in `README.md` still hold, in particular:

- the order of the four steps at each event time (frees, arrivals, assignments, departures
  of customers whose deadline is now), so a teller freed at a customer's deadline still
  serves them and a patience-0 customer only gets a teller that is free at their arrival;
- queue order: highest priority, then earliest arrival, then input position;
- teller choice: free the longest (smallest free-since time), then the lowest number; all
  tellers count as free since time 0;
- customers may be listed in any arrival order; `customers` may be any iterable;
- validation of everything (`ValueError`, `bool` never accepted) before the simulation
  starts;
- one `(customer_id, teller, start)` or `(customer_id, None, time_left)` per customer, in
  input order.

Keep the signature and return format. Standard library only.

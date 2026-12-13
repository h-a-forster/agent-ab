"""Rate cards: base price per zone and billable weight."""

from .errors import InvalidInput, UnknownZone
from .units import to_decimal


def _cents(value, what):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise InvalidInput(f"{what} must be a non-negative int of cents")
    return value


class RateCard:
    """Prices for one service.

    ``rates[zone]`` lists the price in cents for 1 lb, 2 lb, ... up to the table's last weight;
    each extra pound above that costs ``extra_per_lb[zone]`` cents.
    """

    def __init__(self, name, rates, extra_per_lb, minimum=0, fuel_percent=0):
        if not isinstance(name, str) or not name:
            raise InvalidInput("name must be a non-empty string")
        if set(rates) != set(extra_per_lb):
            raise InvalidInput("rates and extra_per_lb must cover the same zones")
        table = {}
        for zone, prices in rates.items():
            prices = [_cents(p, "rate") for p in prices]
            if not prices:
                raise InvalidInput(f"zone {zone} has no prices")
            table[zone] = prices
        self.name = name
        self._rates = table
        self._extra = {zone: _cents(c, "extra_per_lb") for zone, c in extra_per_lb.items()}
        self.minimum = _cents(minimum, "minimum")
        self.fuel_percent = to_decimal(fuel_percent, "fuel_percent")
        if self.fuel_percent < 0:
            raise InvalidInput("fuel_percent must not be negative")

    @property
    def zones(self):
        return sorted(self._rates)

    def base_rate(self, zone, weight):
        """Price in cents for ``weight`` whole billable pounds in ``zone``."""
        if isinstance(weight, bool) or not isinstance(weight, int) or weight < 1:
            raise InvalidInput("weight must be an int >= 1")
        try:
            prices = self._rates[zone]
        except KeyError:
            raise UnknownZone(zone) from None
        if weight <= len(prices):
            return prices[weight - 1]
        return prices[-1] + (weight - len(prices)) * self._extra[zone]

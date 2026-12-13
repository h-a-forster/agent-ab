"""Quotes for whole shipments."""

from dataclasses import dataclass

from .errors import InvalidInput, UnknownZone
from .pieces import Piece, billable_weight
from .surcharges import SURCHARGES, surcharges_for
from .units import round_cents


@dataclass(frozen=True)
class Shipment:
    pieces: tuple
    destination: str
    residential: bool = False

    def __post_init__(self):
        pieces = tuple(self.pieces)
        if not pieces:
            raise InvalidInput("a shipment needs at least one piece")
        if not all(isinstance(p, Piece) for p in pieces):
            raise InvalidInput("pieces must be Piece objects")
        object.__setattr__(self, "pieces", pieces)


@dataclass(frozen=True)
class Quote:
    service: str
    zone: int
    weights: tuple
    lines: tuple
    transport: int
    surcharges: int
    fuel: int
    total: int


def _fuel(card, cents):
    return round_cents(card.fuel_percent * cents / 100)


def quote(shipment, card, chart):
    zone = chart.zone_for(shipment.destination)
    lines = []
    weights = []
    transport = surcharges = 0
    for i, piece in enumerate(shipment.pieces, 1):
        weight = billable_weight(piece)
        weights.append(weight)
        base = card.base_rate(zone, weight)
        lines.append((f"BASE#{i}", base))
        transport += base
        piece_extra = 0
        found = surcharges_for(piece)
        if any(code == "OVS" for code, _ in found):
            found = [item for item in found if item[0] != "AHS"]
        for code, cents in found:
            lines.append((f"{code}#{i}", cents))
            piece_extra += cents
        surcharges += piece_extra
    shipment_extra = 0
    if shipment.residential:
        lines.append(("RES", SURCHARGES["RES"]))
        shipment_extra += SURCHARGES["RES"]
    if chart.is_remote(shipment.destination):
        lines.append(("RAS", SURCHARGES["RAS"]))
        shipment_extra += SURCHARGES["RAS"]
    surcharges += shipment_extra
    fuel = _fuel(card, transport + surcharges)
    lines.append(("FUEL", fuel))
    total = transport + surcharges + fuel
    if total < card.minimum:
        lines.append(("MIN", card.minimum - total))
        total = card.minimum
    return Quote(card.name, zone, tuple(weights), tuple(lines), transport, surcharges, fuel, total)


def compare(shipment, cards, chart):
    """``[(service, total), ...]`` cheapest first; services without a price for the zone are left out."""
    chart.zone_for(shipment.destination)
    results = []
    for card in cards:
        try:
            q = quote(shipment, card, chart)
        except UnknownZone:
            continue
        results.append((q.service, q.total))
    results.sort(key=lambda item: (item[1], item[0]))
    return results

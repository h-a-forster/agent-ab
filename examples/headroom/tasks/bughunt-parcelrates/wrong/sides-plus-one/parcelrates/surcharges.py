"""Per-piece and per-shipment surcharges."""

from .pieces import actual_weight_lb, dimensions_in, is_oversize

SURCHARGES = {
    "AHS": 1850,   # additional handling, per piece
    "OVS": 9500,   # oversize, per piece
    "RES": 525,    # residential delivery, once per shipment
    "RAS": 1200,   # remote area, once per shipment
}

AHS_LONGEST = 48
AHS_SECOND = 30
AHS_WEIGHT_LB = 50


def needs_additional_handling(piece):
    longest, second, _ = dimensions_in(piece)
    return (longest > AHS_LONGEST or second > AHS_SECOND
            or actual_weight_lb(piece) > AHS_WEIGHT_LB)


def surcharges_for(piece):
    """The piece-level surcharges as ``[(code, cents), ...]``."""
    found = []
    if is_oversize(piece):
        found.append(("OVS", SURCHARGES["OVS"]))
    elif needs_additional_handling(piece):
        found.append(("AHS", SURCHARGES["AHS"]))
    return found

"""A single package: its weight and size rules."""

from dataclasses import dataclass

from .errors import InvalidInput, NotShippable
from .units import ceil_whole, cm_to_in, kg_to_lb, to_decimal, whole_inches

UNITS = ("imperial", "metric")
DIM_DIVISOR = 139
DIM_THRESHOLD = 1728          # cubic inches; dimensional weight applies only above this
OVERSIZE_LENGTH_GIRTH = 130
OVERSIZE_MIN_BILLABLE = 90
MAX_LENGTH = 108
MAX_LENGTH_GIRTH = 165
MAX_ACTUAL_LB = 150


@dataclass(frozen=True)
class Piece:
    weight: object
    length: object
    width: object
    height: object
    units: str = "imperial"

    def __post_init__(self):
        if self.units not in UNITS:
            raise InvalidInput(f"units must be one of {UNITS}")
        for name in ("weight", "length", "width", "height"):
            value = to_decimal(getattr(self, name), name)
            if value <= 0:
                raise InvalidInput(f"{name} must be positive")
            object.__setattr__(self, name, value)


def actual_weight_lb(piece):
    """The actual weight in pounds, unrounded."""
    if piece.units == "metric":
        return kg_to_lb(piece.weight)
    return piece.weight


def rated_actual_weight(piece):
    """The actual weight rounded up to a whole pound."""
    if piece.units == "metric":
        return ceil_whole(kg_to_lb(ceil_whole(piece.weight)))
    return ceil_whole(piece.weight)


def dimensions_in(piece):
    """The three sides in whole inches, longest first."""
    sides = (piece.length, piece.width, piece.height)
    if piece.units == "metric":
        sides = tuple(cm_to_in(s) for s in sides)
    return tuple(sorted((whole_inches(s) for s in sides), reverse=True))


def length_plus_girth(piece):
    length, width, height = dimensions_in(piece)
    return length + 2 * (width + height)


def check_shippable(piece):
    length, _, _ = dimensions_in(piece)
    if length > MAX_LENGTH:
        raise NotShippable("longest side over the limit")
    if length_plus_girth(piece) > MAX_LENGTH_GIRTH:
        raise NotShippable("length plus girth over the limit")
    if actual_weight_lb(piece) > MAX_ACTUAL_LB:
        raise NotShippable("actual weight over the limit")


def is_oversize(piece):
    return length_plus_girth(piece) > OVERSIZE_LENGTH_GIRTH


def dim_weight(piece):
    """Dimensional weight in whole pounds; 0 when the box is one cubic foot or smaller."""
    length, width, height = dimensions_in(piece)
    volume = length * width * height
    if volume <= DIM_THRESHOLD:
        return 0
    return -(-volume // DIM_DIVISOR)


def billable_weight(piece):
    check_shippable(piece)
    weight = max(rated_actual_weight(piece), dim_weight(piece))
    if is_oversize(piece):
        weight = max(weight, OVERSIZE_MIN_BILLABLE)
    return weight

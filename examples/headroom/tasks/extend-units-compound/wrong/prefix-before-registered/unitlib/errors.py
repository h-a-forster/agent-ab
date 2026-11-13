"""Exception types raised by unitlib."""


class UnitError(ValueError):
    """Base class for every error unitlib raises on bad units or quantities."""


class UnknownUnitError(UnitError):
    """A unit symbol is not defined in the registry."""


class IncompatibleUnitsError(UnitError):
    """An operation needs two quantities of the same dimension and got different ones."""


class UnitParseError(UnitError):
    """Unit text is malformed."""


class OffsetUnitError(UnitError):
    """An operation is not allowed on an absolute temperature (a unit with an offset)."""

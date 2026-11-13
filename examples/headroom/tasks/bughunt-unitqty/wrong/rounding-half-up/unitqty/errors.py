"""Exception types raised by unitqty."""


class UnitError(ValueError):
    """Base class for every unitqty error."""


class ParseError(UnitError):
    """Malformed quantity or unit text, or an unknown unit symbol."""


class DimensionError(UnitError):
    """Two quantities or units have incompatible dimensions."""


class OffsetUnitError(UnitError):
    """Arithmetic was attempted on a bare offset unit (degC, degF)."""

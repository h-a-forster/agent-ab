"""Exceptions raised by parcelrates."""


class RateError(Exception):
    """Base class for every parcelrates error."""


class InvalidInput(RateError, ValueError):
    """A piece, shipment, chart or rate card is malformed."""


class UnknownZone(RateError, LookupError):
    """No zone (or no price for a zone) covers the destination."""


class NotShippable(RateError):
    """A piece exceeds the hard size or weight limits."""

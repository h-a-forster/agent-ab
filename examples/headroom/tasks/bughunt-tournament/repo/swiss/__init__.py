"""Swiss-system chess tournaments: pairings, byes, results and tiebreak standings."""

from .errors import PairingError, TournamentError
from .pairing import Entrant, allocate_colours, choose_bye, colour_difference, last_colour, pair, pairing_order
from .tiebreaks import RESULTS
from .tournament import Round, Standing, Tournament

__all__ = [
    "Entrant", "PairingError", "RESULTS", "Round", "Standing", "Tournament", "TournamentError",
    "allocate_colours", "choose_bye", "colour_difference", "last_colour", "pair", "pairing_order",
]

"""A member account: purchases, refunds, bonuses, redemptions and point lots."""

from dataclasses import dataclass
from datetime import timedelta

from . import tiers
from .dates import day_before, expiry_for
from .errors import InsufficientPoints, LoyaltyError
from .rules import check_lines, line_points, multiplier, qualifying_cents, quote

MIN_REDEMPTION = 500
REDEMPTION_STEP = 100


@dataclass
class Lot:
    seq: int
    earned: object      # date
    expires: object     # date, last day the points can be used
    points: int
    remaining: int
    source: str         # purchase ref, "bonus" or "reversal"


def usable(lot, d):
    """A lot can be used on ``d`` from its earn date up to and including its expiry date."""
    return lot.remaining > 0 and lot.earned <= d <= lot.expires


class Account:
    def __init__(self, member_id):
        self.member_id = member_id
        self._lots = []
        self._spend = []          # (date, cents), refunds negative
        self._purchases = {}      # ref -> {"lines": totals by category, "mult": Fraction, "refunded": {}}
        self._redemptions = {}    # id -> {"date", "points", "taken": [(lot, n)], "reversed"}
        self._last = None

    # -- helpers ---------------------------------------------------------------
    def _check_date(self, d):
        if self._last is not None and d < self._last:
            raise LoyaltyError("operations must be applied in date order")

    def _touch(self, d):
        self._last = d

    def _new_lot(self, earned, expires, points, source):
        lot = Lot(len(self._lots) + 1, earned, expires, points, points, source)
        self._lots.append(lot)
        return lot

    def _fifo(self, d):
        """Usable lots in the order they are consumed: by expiry date, then by creation."""
        return sorted((lot for lot in self._lots if usable(lot, d)), key=lambda lot: (lot.expires, lot.seq))

    def _consume(self, d, amount):
        taken = []
        for lot in self._fifo(d):
            if amount <= 0:
                break
            n = min(lot.remaining, amount)
            lot.remaining -= n
            amount -= n
            taken.append((lot, n))
        return taken

    # -- tier ------------------------------------------------------------------
    def qualifying_spend(self, as_of):
        return tiers.qualifying_spend(self._spend, as_of)

    def tier_on(self, as_of):
        return tiers.tier_on(self._spend, as_of)

    def next_tier_gap(self, as_of):
        return tiers.next_tier_gap(self._spend, as_of)

    # -- earning ---------------------------------------------------------------
    def preview(self, d, lines):
        """Points ``purchase(d, lines, ...)`` would earn now, without recording anything."""
        return quote(lines, self.tier_on(day_before(d)))

    def purchase(self, d, lines, ref):
        lines = check_lines(lines)
        if not isinstance(ref, str) or not ref or ref in self._purchases:
            raise LoyaltyError("purchase ref must be a new non-empty string")
        self._check_date(d)
        tier = self.tier_on(day_before(d))
        points = quote(lines, tier)
        totals = {}
        for category, cents in lines:
            totals[category] = totals.get(category, 0) + cents
        self._purchases[ref] = {"lines": totals, "mult": multiplier(tier), "refunded": {}}
        self._spend.append((d, qualifying_cents(lines)))
        if points > 0:
            self._new_lot(d, expiry_for(d), points, ref)
        self._touch(d)
        return points

    def refund(self, d, ref, lines):
        lines = check_lines(lines)
        if ref not in self._purchases:
            raise LoyaltyError(f"unknown purchase {ref!r}")
        self._check_date(d)
        record = self._purchases[ref]
        wanted = dict(record["refunded"])
        for category, cents in lines:
            wanted[category] = wanted.get(category, 0) + cents
            if wanted[category] > record["lines"].get(category, 0):
                raise LoyaltyError("refund exceeds the purchased amount")
        points = sum(line_points(category, -cents, record["mult"]) for category, cents in lines)
        record["refunded"] = wanted
        self._spend.append((d, -qualifying_cents(lines)))
        self._consume(d, -points)
        self._touch(d)
        return points

    def award_bonus(self, d, points, valid_days):
        if not isinstance(points, int) or points <= 0 or not isinstance(valid_days, int) or valid_days < 1:
            raise LoyaltyError("bonus points and valid_days must be positive integers")
        self._check_date(d)
        self._new_lot(d, d + timedelta(days=valid_days - 1), points, "bonus")
        self._touch(d)

    # -- spending --------------------------------------------------------------
    def balance(self, as_of):
        self._check_date(as_of)
        return sum(lot.remaining for lot in self._lots if usable(lot, as_of))

    def redeem(self, d, points):
        if not isinstance(points, int) or points < MIN_REDEMPTION or points % REDEMPTION_STEP:
            raise LoyaltyError("redemptions are multiples of 100 points, at least 500")
        self._check_date(d)
        if self.balance(d) < points:
            raise InsufficientPoints(f"{points} points requested")
        taken = self._consume(d, points)
        rid = f"R{len(self._redemptions) + 1}"
        self._redemptions[rid] = {"date": d, "points": points, "taken": taken, "reversed": False}
        self._touch(d)
        return rid

    def reverse_redemption(self, d, rid):
        record = self._redemptions.get(rid)
        if record is None:
            raise LoyaltyError(f"unknown redemption {rid!r}")
        if record["reversed"]:
            raise LoyaltyError("redemption already reversed")
        self._check_date(d)
        restored = sum(n for _, n in record["taken"])
        self._new_lot(d, expiry_for(d), restored, "reversal")
        record["reversed"] = True
        self._touch(d)
        return record["points"]

    # -- reporting -------------------------------------------------------------
    def expiring(self, as_of, days=30):
        """``[(expiry date, points), ...]`` for usable points expiring within ``days`` days."""
        self._check_date(as_of)
        if not isinstance(days, int) or days < 0:
            raise LoyaltyError("days must be a non-negative integer")
        last = as_of + timedelta(days=days)
        totals = {}
        for lot in self._lots:
            if usable(lot, as_of) and lot.expires <= last:
                totals[lot.expires] = totals.get(lot.expires, 0) + lot.remaining
        return sorted(totals.items())

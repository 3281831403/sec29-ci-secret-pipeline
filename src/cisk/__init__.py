"""Credential exposure ledger.

Stages exchange plain dicts; these shapes are the frozen contract:

    Record = {"id": int, "job": str, "var": str, "exposure": int,
              "outcome": str}
    Row    = {"var": str, "hits": int, "peak": int, "share": int}
    Spec   = {"job": str, "outcome": str, "floor": int, "limit": int}

One line is a finding the log scrubber wrote: which job's log it came from,
which variable raised it, how exposed the matched snippet is (one to nine), and
whether the scrubber called it a leak, a masked hit or harmless.

Every stage charges abstract work units for what it touches.  A caller may hand
in a :class:`Ledger`; without one the stage keeps a throw-away counter, so two
passes over one batch read the same.
"""

from __future__ import annotations

__all__ = ["Ledger", "SLOT", "GRADES", "__version__"]

__version__ = "1"

GRADES = (("leak", "mask", "clean"))

SLOT = {name: position for position, name in enumerate(GRADES)}


class Ledger:
    """Counts abstract work units charged by the stages that touch a line."""

    __slots__ = ("units",)

    def __init__(self):
        self.units = 0

    def charge(self, amount=1):
        amount = int(amount)
        if amount > 0:
            self.units += amount

    def reset(self):
        self.units = 0

    def __repr__(self):  # pragma: no cover - debugging aid
        return "Ledger(units=%d)" % self.units

"""Intake for the continuous integration credential exposure export.

One line is four ``|`` separated facts: which job it belongs to, which variable raised it,
its weight and its grade.  A line is taken whole or refused under the first rule it
broke, and a refused line never reaches the ledger.
"""

from __future__ import annotations

import re

from . import Ledger, GRADES

_SCOPE = re.compile(r"^job-[0-9]{2}-[a-z0-9]{6}$")
_SIGNAL = re.compile(r"^[A-Z][A-Z0-9_]{4,24}$")


def read(lines, ledger=None):
    """Split raw lines into records; returns ``(records, refused)``."""
    ledger = Ledger() if ledger is None else ledger
    records = []
    refused = {}

    def refuse(code):
        refused[code] = refused.get(code, 0) + 1

    for line in lines:
        ledger.charge(1)
        parts = line.strip().split("|")
        if len(parts) != 4:
            refuse("bad_shape")
            continue
        scope, signal, weight_text, grade = parts
        if not _SCOPE.match(scope):
            refuse("bad_job")
            continue
        if not weight_text.isdigit():
            refuse("bad_exposure")
            continue
        weight = int(weight_text)
        if grade not in GRADES:
            refuse("bad_outcome")
            continue
        ledger.charge(2)
        records.append(
            {
                "id": len(records),
                "job": scope,
                "var": signal,
                "exposure": weight,
                "outcome": grade,
            }
        )
    return records, refused

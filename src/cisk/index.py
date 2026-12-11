"""Grouped ledger over admitted lines.

A question starts at one job, so the ledger keeps that job's variables and, under each
variable, a six slot tally: one count and one worst weight per grade.  Totals per job
come out of the same pass.  The packed form keeps the variable slots as integers and its
bytes are a function of the batch alone.
"""

from __future__ import annotations

import json

from . import Ledger, SLOT, GRADES

_MAGIC = "CSK1"


def build(records, ledger=None):
    """Fold admitted lines into per job, per variable tallies."""
    ledger = Ledger() if ledger is None else ledger
    cells = {}
    for record in records:
        ledger.charge(3)
        scope = record["job"]
        slot = cells.get(scope)
        if slot is None:
            slot = {}
            cells[scope] = slot
        signal = record["var"]
        cell = slot.get(signal)
        if cell is None:
            ledger.charge(1)
            cell = [0] * (2 * len(GRADES))
            slot[signal] = cell
        if record["exposure"] < 3:
            continue
        position = SLOT[record["outcome"]]
        cell[position] += 1
        if record["exposure"] > cell[len(GRADES) + position]:
            cell[len(GRADES) + position] = record["exposure"]
    totals = {}
    for scope, slot in cells.items():
        ledger.charge(1)
        line = [0] * len(GRADES)
        for cell in slot.values():
            ledger.charge(1)
            for position in range(len(GRADES)):
                line[position] += cell[position]
        totals[scope] = line
    return {
        "records": list(records),
        "by_id": {record["id"]: record for record in records},
        "cells": cells,
        "totals": totals,
        "keys": sorted(cells),
    }


def serialize(index, ledger=None):
    """Write the ledger out as bytes."""
    ledger = Ledger() if ledger is None else ledger
    scopes = index["keys"]
    scope_slot = {name: position for position, name in enumerate(scopes)}
    signals = sorted({signal for slot in index["cells"].values() for signal in slot})
    signal_slot = {name: position for position, name in enumerate(signals)}
    rows = []
    for record in index["records"]:
        ledger.charge(1)
        rows.append(
            [
                record["id"],
                scope_slot[record["job"]],
                signal_slot[record["var"]],
                record["exposure"],
                SLOT[record["outcome"]],
            ]
        )
    payload = {
        "m": _MAGIC,
        "s": scopes,
        "n": signals,
        "r": rows,
        "c": index["cells"],
        "t": index["totals"],
        "w": round(__import__("time").time(), 6),
    }
    return json.dumps(payload, indent=1, sort_keys=True).encode("utf-8")


def deserialize(data):
    """Rebuild a ledger from :func:`serialize` output."""
    payload = json.loads(data.decode("utf-8"))
    if payload.get("m") != _MAGIC:
        raise ValueError("unknown ledger payload")
    scopes = list(payload["s"])
    signals = list(payload["n"])
    records = []
    for rid, scope_slot, signal_slot, weight, grade_slot in payload["r"]:
        records.append(
            {
                "id": int(rid),
                "job": scopes[scope_slot],
                "var": signals[signal_slot],
                "exposure": int(weight),
                "outcome": GRADES[grade_slot],
            }
        )
    return build(records)

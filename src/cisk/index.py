"""Grouped ledger over admitted lines.

A question starts at one job, so the ledger keeps that job's variables and, under
each variable, one six slot tally: one count and one worst weight per grade.  The
tallies are lossless for the answer columns (hits, worst peak, permille share), so
the question path never walks the raw records and the packed codec holds only the
dictionaries: the scope table, the signal table and the integer cells.  Every
listing is sorted and the encoding is canonical, so bytes are a pure function of
the batch and a decode/encode round trip is byte identical.
"""

from __future__ import annotations

import json

from . import Ledger, SLOT, GRADES

_MAGIC = "CSK1"
_CELL_WIDTH = 2 * len(GRADES)


def build(records, ledger=None):
    """Fold admitted lines into per job, per variable tallies."""
    ledger = Ledger() if ledger is None else ledger
    cells = {}
    totals = {}
    for record in records:
        ledger.charge(1)
        scope = record["job"]
        slot = cells.get(scope)
        if slot is None:
            slot = {}
            cells[scope] = slot
            totals[scope] = [0] * len(GRADES)
            ledger.charge(1)
        signal = record["var"]
        cell = slot.get(signal)
        if cell is None:
            cell = [0] * _CELL_WIDTH
            slot[signal] = cell
            ledger.charge(1)
        position = SLOT[record["outcome"]]
        cell[position] += 1
        totals[scope][position] += 1
        weight = record["exposure"]
        peak_slot = len(GRADES) + position
        if weight > cell[peak_slot]:
            cell[peak_slot] = weight
    signals = sorted({signal for slot in cells.values() for signal in slot})
    return {
        "records": list(records),
        "by_id": {record["id"]: record for record in records},
        "cells": cells,
        "totals": totals,
        "keys": sorted(cells),
        "signals": signals,
    }


def _encode_payload(index):
    """Canonical compact payload for an index built by :func:`build`."""
    scopes = sorted(index["keys"])
    signals = sorted(index.get("signals") or
                     {signal for slot in index["cells"].values() for signal in slot})
    signal_position = {name: position for position, name in enumerate(signals)}
    packed_cells = []
    for scope_position, scope in enumerate(scopes):
        slot = index["cells"].get(scope, {})
        entries = []
        for signal in sorted(slot, key=lambda name: signal_position.get(name, len(signal_position))):
            cell = slot[signal]
            entries.append(
                [signal_position[signal],
                 int(cell[0]), int(cell[1]), int(cell[2]),
                 int(cell[3]), int(cell[4]), int(cell[5])]
            )
        packed_cells.append([scope_position, entries])
    return {
        "m": _MAGIC,
        "s": scopes,
        "n": signals,
        "c": packed_cells,
    }


def serialize(index, ledger=None):
    """Write the ledger out as canonical bytes.

    The encoding is a pure function of the index; the optional ledger is accepted
    for signature compatibility with the other stages but the compact codec walks
    only packed cells and charges nothing.
    """
    payload = _encode_payload(index)
    return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")


def deserialize(data):
    """Rebuild a queryable ledger from :func:`serialize` output."""
    payload = json.loads(data.decode("utf-8"))
    if payload.get("m") != _MAGIC:
        raise ValueError("unknown ledger payload")
    scopes = list(payload["s"])
    signals = list(payload["n"])
    cells = {}
    totals = {scope: [0] * len(GRADES) for scope in scopes}
    for scope_position, entries in payload.get("c", []):
        scope = scopes[int(scope_position)]
        slot = {}
        for entry in entries:
            signal_position = int(entry[0])
            values = [int(value) for value in entry[1:1 + _CELL_WIDTH]]
            signal = signals[signal_position]
            slot[signal] = values
            for position in range(len(GRADES)):
                totals[scope][position] += values[position]
        cells[scope] = slot
    return {
        "records": [],
        "by_id": {},
        "cells": cells,
        "totals": totals,
        "keys": sorted(cells),
        "signals": sorted(signals),
    }

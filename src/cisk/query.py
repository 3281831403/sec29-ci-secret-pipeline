"""Question screening and row assembly.

A question names one job, one grade, a floor on hits and a cap on rows.  Screening is
strict: exactly those four keys, the job shaped like the grammar, a known grade, a
floor inside the documented span and a cap inside its own.  A refused question is not
a hunt and moves nothing: it is rejected before the shelf or the ledger are touched.

Only lines of the named grade count.  The hits column is how many of them a variable
carries, the peak column is the largest weight among them, the share column is the
same count in permille of that job's lines of that grade, rows below the floor are
dropped, and the rest come out by hits, then peak, then name.  Answers are folded from
the index's per variable cells, so a question costs one counted cell per variable the
job carries instead of walking every raw record.
"""

from __future__ import annotations

import re

from . import Ledger, SLOT, GRADES

_SCOPE = re.compile(r"^job-[0-9]{2}-[a-z0-9]{6}$")

_MIN_FLOOR = 0
_MAX_FLOOR = 12
_MIN_LIMIT = 1
_MAX_LIMIT = 16

_SPEC_KEYS = frozenset(("job", "outcome", "floor", "limit"))


def _is_count(value):
    return isinstance(value, int) and not isinstance(value, bool)


def valid(spec):
    """Return ``(ok, reason)`` for a question."""
    if not isinstance(spec, dict):
        return False, "spec_shape"
    if frozenset(spec) != _SPEC_KEYS:
        return False, "spec_keys"
    scope = spec["job"]
    if not isinstance(scope, str) or not _SCOPE.match(scope):
        return False, "spec_job"
    grade = spec["outcome"]
    if not isinstance(grade, str) or grade not in GRADES:
        return False, "spec_outcome"
    floor = spec["floor"]
    if not _is_count(floor) or not _MIN_FLOOR <= floor <= _MAX_FLOOR:
        return False, "spec_floor"
    limit = spec["limit"]
    if not _is_count(limit) or not _MIN_LIMIT <= limit <= _MAX_LIMIT:
        return False, "spec_limit"
    return True, ""


def run(index, shelf, spec, ledger=None):
    """Assemble the rows for an already screened question."""
    ledger = Ledger() if ledger is None else ledger
    scope = spec["job"]
    grade = spec["outcome"]
    floor = spec["floor"]
    limit = spec["limit"]
    # The floor participates in the answer, so it belongs to the cache key.
    key = (scope, grade, floor, limit)
    ready = shelf.fetch(key)
    if ready is not None:
        return ready
    position = SLOT[grade]
    peak_position = len(GRADES) + position
    job_slot = index.get("cells", {}).get(scope, {})

    total = 0
    candidates = []
    for signal, cell in job_slot.items():
        ledger.charge(1)
        hits = int(cell[position])
        if hits <= 0:
            # The variable exists under other grades only; it has no line of the
            # requested grade and therefore never becomes a row.
            continue
        total += hits
        if hits >= floor:
            candidates.append((signal, hits, int(cell[peak_position])))

    rows = [
        {
            "var": signal,
            "hits": hits,
            "peak": peak,
            "share": 0 if total == 0 else hits * 1000 // total,
        }
        for signal, hits, peak in candidates
    ]
    rows.sort(key=lambda row: (-row["hits"], -row["peak"], row["var"]))
    rows = rows[:limit]
    shelf.keep(key, rows)
    return rows

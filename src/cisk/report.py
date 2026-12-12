"""Batch summary.

Thirteen fixed keys and nothing else: what was taken, what was refused and why, how
many jobs and variables the batch covers, the request and served row counters, the two
store counters, the grade split, the busiest jobs and a version.  The text form is the
same document with sorted keys and contains no wall clock or elapsed measurement, so
two passes over one batch render the same line byte for byte.
"""

from __future__ import annotations

import json

from . import GRADES


def _busiest(index):
    counts = {}
    for record in index["records"]:
        if record["outcome"] != "leak":
            continue
        key = record["job"]
        counts[key] = counts.get(key, 0) + 1
    return sorted(counts, key=lambda key: (-counts[key], key))[:3]


def build(state):
    """Collect the counters for a batch."""
    stats = state["stats"]
    store = state["shelf"].stats()
    index = state["index"]
    split = {grade: 0 for grade in GRADES}
    for record in index["records"]:
        split[record["outcome"]] += 1
    variables = index.get("signals")
    if variables is None:
        variables = {signal for slot in index["cells"].values() for signal in slot}
    return {
        "accepted": int(stats.get("accepted", 0)),
        "rejected": int(stats.get("rejected", 0)),
        "reject_reasons": dict(sorted(stats.get("reject_reasons", {}).items())),
        "records": int(stats.get("accepted", 0)),
        "jobs": len(index["keys"]),
        "vars": len(variables),
        "requests": int(stats.get("requests", 0)),
        "served": int(stats.get("served", 0)),
        "memo_hits": int(store["hits"]),
        "memo_misses": int(store["misses"]),
        "grade_split": split,
        "top_jobs": _busiest(index),
        "version": "1",
    }


def render(report):
    """Render a summary as text."""
    return json.dumps(report, indent=1, sort_keys=True)

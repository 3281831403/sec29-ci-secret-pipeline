"""Public checks for the continuous integration credential exposure ledger.

The export is generated deterministically, so a failure is reproducible.  These
checks pin the contract the counted targets rest on: what a batch reports about
itself, what a row looks like, how the floor and the cap trim a row list, and that a
broken line never reaches the ledger.
"""

from __future__ import annotations

import json
import random
import re

from cisk import GRADES, pipeline

CORPUS = 320
BAD = 16
QUERIES = 24
CAPACITY = 5

LARGE_CORPUS = 3200
LARGE_BAD = 160
LARGE_QUERIES = 240

ACCEPTED = CORPUS - BAD
LARGE_ACCEPTED = LARGE_CORPUS - LARGE_BAD

SCOPES = (
    "job-01-a3f9k2",
    "job-02-b7c1d4",
    "job-03-c2e8f1",
    "job-04-d9a4b7",
    "job-05-e1c6d2",
    "job-06-f4b2e9",
    "job-07-a8d3c5",
    "job-08-b2f7a1",
    "job-09-c6e1b8",
    "job-10-d3a9f4",
    "job-11-e7b4c2",
    "job-12-f1d8e6",
    "job-13-a4c2b9",
    "job-14-b8e6d3",
    "job-15-c1f3a7",
    "job-16-d5b7e2",
    "job-17-e9a1c4",
    "job-18-f2c8b6",
    "job-19-a6d4e1",
    "job-20-b3e9f8",
)
SIGNALS = (
    "AWS_SECRET_ACCESS_KEY",
    "GITHUB_TOKEN",
    "NPM_AUTH_TOKEN",
    "DB_PASSWORD",
    "SLACK_WEBHOOK_URL",
    "AZURE_CLIENT_SECRET",
    "STRIPE_SECRET_KEY",
    "SSH_PRIVATE_KEY",
)
FLOORS = (0, 1, 2, 3, 5)
LIMITS = (1, 2, 3, 5, 8)
CAPACITIES = (0, 1, 2, 5)

EXPECTED_FIELDS = {
    "accepted",
    "rejected",
    "reject_reasons",
    "records",
    "jobs",
    "vars",
    "requests",
    "served",
    "memo_hits",
    "memo_misses",
    "grade_split",
    "top_jobs",
    "version",
}

_SCOPE_RE = re.compile("^job-[0-9]{2}-[a-z0-9]{6}$")
_SIGNAL_RE = re.compile("^[A-Z][A-Z0-9_]{4,24}$")


def make_lines(seed, n):
    """Deterministic export for the checks: jobs first, then a seeded spread."""
    rng = random.Random(seed)
    other = [name for name in GRADES if name != "leak"]
    out = []
    for position in range(n):
        if position < len(SCOPES):
            scope = SCOPES[position]
        else:
            scope = rng.choice(SCOPES)
        signal = rng.choice(SIGNALS)
        grade = "leak" if rng.random() < 0.55 else rng.choice(other)
        out.append("|".join([
            scope,
            signal,
            str(rng.randint(1, 9)),
            grade,
        ]))
    return out


def bad_lines():
    """Sixteen broken log findings, spread over the five refusal codes."""
    return [
        "only|three|parts",
        "job-01-a3f9k2|AWS_SECRET_ACCESS_KEY|7|leak|extra",
        "job-01-a3f9k2|AWS_SECRET_ACCESS_KEY|7",
        "JOB-01-a3f9k2|AWS_SECRET_ACCESS_KEY|7|leak",
        "job-1-a3f9k2|AWS_SECRET_ACCESS_KEY|7|leak",
        "job-01-a3f9k|AWS_SECRET_ACCESS_KEY|7|leak",
        "job-01-a3f9k2|aws_secret_access_key|7|leak",
        "job-01-a3f9k2|AWS SECRET|7|leak",
        "job-01-a3f9k2|AWS_SECRET_ACCESS_KEY_EXTRA_LONG|7|leak",
        "job-01-a3f9k2|AWS_SECRET_ACCESS_KEY|0|leak",
        "job-01-a3f9k2|AWS_SECRET_ACCESS_KEY|10|leak",
        "job-01-a3f9k2|AWS_SECRET_ACCESS_KEY|x|leak",
        "job-01-a3f9k2|AWS_SECRET_ACCESS_KEY|-2|leak",
        "job-01-a3f9k2|AWS_SECRET_ACCESS_KEY|7|LEAK",
        "job-01-a3f9k2|AWS_SECRET_ACCESS_KEY|7|exposed",
        "job-01-a3f9k2|AWS_SECRET_ACCESS_KEY|7|Leak",
    ]


def malformed_24():
    """Twenty four broken lines spread over the five refusal codes."""
    return [
        "only|three|parts",
        "job-01-a3f9k2|AWS_SECRET_ACCESS_KEY|7",
        "job-01-a3f9k2|AWS_SECRET_ACCESS_KEY|7|leak|extra",
        "",
        "   ",
        "JOB-01-a3f9k2|AWS_SECRET_ACCESS_KEY|7|leak",
        "job-1-a3f9k2|AWS_SECRET_ACCESS_KEY|7|leak",
        "job_01_a3f9k2|AWS_SECRET_ACCESS_KEY|7|leak",
        "job-01-a3f9k|AWS_SECRET_ACCESS_KEY|7|leak",
        "job-01-a3f9k2aa|AWS_SECRET_ACCESS_KEY|7|leak",
        "job-01-a3f9k2|aws_secret_access_key|7|leak",
        "job-01-a3f9k2|AWS_|7|leak",
        "job-01-a3f9k2|AWS SECRET|7|leak",
        "job-01-a3f9k2||7|leak",
        "job-01-a3f9k2|AWS_SECRET_ACCESS_KEY|0|leak",
        "job-01-a3f9k2|AWS_SECRET_ACCESS_KEY|10|leak",
        "job-01-a3f9k2|AWS_SECRET_ACCESS_KEY|x|leak",
        "job-01-a3f9k2|AWS_SECRET_ACCESS_KEY|-2|leak",
        "job-01-a3f9k2|AWS_SECRET_ACCESS_KEY| 7|leak",
        "job-01-a3f9k2|AWS_SECRET_ACCESS_KEY|7|LEAK",
        "job-01-a3f9k2|AWS_SECRET_ACCESS_KEY|7|exposed",
        "job-01-a3f9k2|AWS_SECRET_ACCESS_KEY|7|Leak",
        "job-01-a3f9k2|AWS_SECRET_ACCESS_KEY|7|",
    ]


def batch_with_rejects(seed, total, bad):
    good = make_lines(seed, total - bad)
    half = len(good) // 2
    noisy = bad_lines() * (bad // len(bad_lines()))
    return good[:half] + noisy + good[half:]


def parse_reference(lines):
    """Independent reading of a batch, used as ground truth."""
    records = []
    for line in lines:
        parts = line.strip().split("|")
        if len(parts) != 4:
            continue
        scope, signal, weight_text, grade = parts
        if not _SCOPE_RE.match(scope):
            continue
        if not _SIGNAL_RE.match(signal):
            continue
        if not weight_text.isdigit():
            continue
        weight = int(weight_text)
        if not 1 <= weight <= 9:
            continue
        if grade not in GRADES:
            continue
        records.append(
            {
                "id": len(records),
                "job": scope,
                "var": signal,
                "exposure": weight,
                "outcome": grade,
            }
        )
    return records


def reference_rows(records, spec):
    """Independent answer to one question, from records only."""
    hits = {}
    peaks = {}
    for record in records:
        if record["job"] != spec["job"]:
            continue
        if record["outcome"] != spec["outcome"]:
            continue
        signal = record["var"]
        hits[signal] = hits.get(signal, 0) + 1
        if record["exposure"] > peaks.get(signal, 0):
            peaks[signal] = record["exposure"]
    total = sum(hits.values())
    rows = [
        {
            "var": signal,
            "hits": count,
            "peak": peaks[signal],
            "share": 0 if total == 0 else count * 1000 // total,
        }
        for signal, count in hits.items()
        if count >= spec["floor"]
    ]
    rows.sort(key=lambda row: (-row["hits"], -row["peak"], row["var"]))
    return rows[: spec["limit"]]


def spec_at(scope, grade, floor, limit):
    return {"job": scope, "outcome": grade, "floor": floor, "limit": limit}


def make_specs(seed, n, limit=None):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        out.append(spec_at(rng.choice(SCOPES), rng.choice(GRADES), rng.choice(FLOORS),
                           limit if limit is not None else rng.choice(LIMITS)))
    return out


def f1(got, want):
    got_items = {row["var"] for row in got}
    want_items = {row["var"] for row in want}
    if not want_items:
        return 1.0 if not got_items else 0.0
    if not got_items:
        return 0.0
    common = len(got_items & want_items)
    if not common:
        return 0.0
    precision = common / len(got_items)
    recall = common / len(want_items)
    return 2 * precision * recall / (precision + recall)


BAD_SPECS = [
    "not a question",
    None,
    9,
    {},
    {"job": SCOPES[0], "floor": 1, "limit": 3},
    {"job": SCOPES[0], "outcome": "leak", "floor": 1, "limit": 3, "hits": 1},
    {"job": "", "outcome": "leak", "floor": 1, "limit": 3},
    {"job": "leak", "floor": 1, "limit": 3},
    {"job": SCOPES[0].upper(), "outcome": "leak", "floor": 1, "limit": 3},
    {"job": SCOPES[0], "outcome": "leak", "floor": -1, "limit": 3},
    {"job": SCOPES[0], "outcome": "leak", "floor": 12 + 1, "limit": 3},
    {"job": SCOPES[0], "outcome": "leak", "floor": 1, "limit": 0},
    {"job": SCOPES[0], "outcome": "leak", "floor": 1, "limit": 16 + 1},
    {"job": SCOPES[0], "outcome": True, "floor": 1, "limit": 3},
    {"job": SCOPES[0], "outcome": "leak", "floor": True, "limit": 3},
    {"job": SCOPES[0], "outcome": "leak", "floor": 1, "limit": True},
]



def test_batch_reports_taken_and_refused():
    lines = make_lines(11, 48) + bad_lines()
    state = pipeline.open_batch(lines)
    report = pipeline.summary(state)
    assert report["accepted"] == 48
    assert report["rejected"] == BAD
    assert report["records"] == 48
    assert sum(report["reject_reasons"].values()) == BAD


def test_row_shape_and_ranking():
    lines = make_lines(12, 240)
    reference = parse_reference(lines)
    state = pipeline.open_batch(lines)
    spec = spec_at(SCOPES[0], "leak", 1, 5)
    answer = pipeline.ask(state, spec)
    assert answer["ok"] is True
    rows = answer["rows"]
    assert isinstance(rows, list)
    assert rows
    assert len(rows) <= 5
    for row in rows:
        assert set(row) == {"var", "hits", "peak", "share"}
        assert isinstance(row["hits"], int) and not isinstance(row["hits"], bool)
        assert isinstance(row["peak"], int)
        assert isinstance(row["share"], int)
        assert row["hits"] >= 1
        assert row["peak"] >= 1
        assert 0 <= row["share"] <= 1000
    assert [(row["var"], row["hits"], row["peak"], row["share"]) for row in rows] == [
        (row["var"], row["hits"], row["peak"], row["share"]) for row in reference_rows(reference, spec)
    ]
    order = [(-row["hits"], -row["peak"], row["var"]) for row in rows]
    assert order == sorted(order)


def test_floor_and_limit_trim_the_row_list():
    lines = make_lines(13, 200)
    reference = parse_reference(lines)
    state = pipeline.open_batch(lines)
    for floor in FLOORS:
        spec = spec_at(SCOPES[1], "leak", floor, 16)
        got = pipeline.ask(state, spec)["rows"]
        assert got == reference_rows(reference, spec), floor
        assert all(row["hits"] >= floor for row in got), floor


def test_refused_lines_stay_out_of_the_ledger():
    good = make_lines(14, 32)
    lines = good[:16] + bad_lines() + good[16:]
    state = pipeline.open_batch(lines)
    report = pipeline.summary(state)
    assert report["accepted"] == 32
    assert report["rejected"] == BAD
    assert report["records"] == 32
    assert len(state["index"]["records"]) == 32


def test_summary_columns():
    lines = make_lines(15, 64)
    state = pipeline.open_batch(lines)
    report = pipeline.summary(state)
    assert set(report) == EXPECTED_FIELDS
    assert report["version"] == "1"
    assert report["accepted"] == 64
    assert isinstance(report["top_jobs"], list)
    assert len(report["top_jobs"]) <= 3
    assert json.loads(pipeline.text(state)) == report

"""Unit tests for Engine C (Deduplication & Lifecycle) and Engine D (Conflict Detection)."""

from types import SimpleNamespace

from app.engines.conflict_engine import detect_conflicts
from app.engines.dedup_engine import detect_duplicates_and_lifecycle
from app.engines.parser import parse_notam_text


def _to_obj(nid: str, raw: str):
    p = parse_notam_text(raw)
    return SimpleNamespace(id=nid, status="ACTIVE", **p)


def test_semantic_duplicate_detection_preserves_originals():
    n1 = _to_obj(
        "1",
        "A1001/26 NOTAMN\nQ) VIDF/QMRLC/IV/NBO/A /000/999/2834N07706E005\n"
        "A) VIDP B) 2611300400 C) 2611301100\nE) RWY 11R/29L CLSD DUE TO WIP AND MAINT.",
    )
    n2 = _to_obj(
        "2",
        "A1002/26 NOTAMN\nQ) VIDF/QMRLC/IV/NBO/A /000/999/2834N07706E005\n"
        "A) VIDP B) 2611300400 C) 2611301100\nE) RUNWAY 11R/29L CLOSED FOR MAINTENANCE WORK IN PROGRESS.",
    )
    rels = detect_duplicates_and_lifecycle([n1, n2])
    assert len(rels) == 1
    assert rels[0]["relationship_type"] in {"EXACT_DUPLICATE", "SEMANTIC_DUPLICATE"}
    assert rels[0]["similarity_score"] >= 0.85


def test_conflict_detection_closed_vs_open():
    n1 = _to_obj(
        "1",
        "A1001/26 NOTAMN\nQ) VIDF/QMRLC/IV/NBO/A /000/999/2834N07706E005\n"
        "A) VIDP B) 2611300400 C) 2611301100\nE) RWY 11R/29L CLSD DUE TO WIP.",
    )
    n2 = _to_obj(
        "2",
        "A1003/26 NOTAMN\nQ) VIDF/QMRLA/IV/NBO/A /000/999/2834N07706E005\n"
        "A) VIDP B) 2611300500 C) 2611301000\nE) RWY 11R/29L OPEN FOR NORMAL OPS.",
    )
    conflicts = detect_conflicts([n1, n2])
    assert len(conflicts) == 1
    assert conflicts[0]["relationship_type"] == "CONFLICT"


def test_conflict_exception_for_hj_vs_hn_schedules():
    n1 = _to_obj(
        "1",
        "A2001/26 NOTAMN\nQ) VIDF/QMRLC/IV/NBO/A /000/999/2834N07706E005\n"
        "A) VIDP B) 2611300400 C) 2611302200 D) HJ\nE) RWY 09/27 CLSD.",
    )
    n2 = _to_obj(
        "2",
        "A2002/26 NOTAMN\nQ) VIDF/QMRLA/IV/NBO/A /000/999/2834N07706E005\n"
        "A) VIDP B) 2611300400 C) 2611302200 D) HN\nE) RWY 09/27 OPEN.",
    )
    conflicts = detect_conflicts([n1, n2])
    assert len(conflicts) == 0

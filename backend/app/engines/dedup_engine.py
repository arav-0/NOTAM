"""Engine C: Two-Stage Intelligent NOTAM Deduplication & Lifecycle Linking."""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any

from app.engines.embeddings import cosine_similarity, embed_text

_IDENT_RE = re.compile(
    r"\b(?:RWY|RUNWAY|TWY|TAXIWAY|TRA|TSA|ZONE|SECTOR|BATCH|CASE|OBJ|LGT|ITEM|CH|FREQ|D\d+)\s*[-:]?\s*([A-Z0-9./]+)",
    re.IGNORECASE,
)


def _extract_identifiers(notam: Any) -> set[str]:
    """Extract specific numeric/named identifiers (runways, zones, sectors, frequencies, batches)."""
    text = f"{notam.affected_facility or ''} {notam.description or notam.raw_text or ''}".upper()
    ids: set[str] = set()
    for m in _IDENT_RE.finditer(text):
        token = m.group(0).strip()
        # Normalize runway/facility formatting
        token = re.sub(r"\bRUNWAY\b", "RWY", token)
        token = re.sub(r"\bTAXIWAY\b", "TWY", token)
        token = re.sub(r"[\s\-]+", "_", token)
        if any(ch.isdigit() for ch in token):
            ids.add(token)
    return ids


def _utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _periods_compatible(a: Any, b: Any) -> bool:
    if a.is_permanent or b.is_permanent:
        return True
    s1, e1 = _utc(a.effective_start), _utc(a.effective_end)
    s2, e2 = _utc(b.effective_start), _utc(b.effective_end)
    if not s1 or not s2 or not e1 or not e2:
        return True
    return s1 <= e2 and e1 >= s2


def detect_duplicates_and_lifecycle(
    notams: list[Any],
    embeddings_map: dict[str, list[float]] | None = None,
    strong_threshold: float = 0.95,
    possible_threshold: float = 0.85,
    related_threshold: float = 0.70,
) -> list[dict[str, Any]]:
    """Detect exact duplicates, semantic duplicates, related notices, and R/C lifecycle links.

    Original NOTAM records are never merged or deleted; relationships are returned explicitly.
    """
    embeddings_map = embeddings_map or {}
    # Ensure every NOTAM has an embedding vector
    vectors: dict[str, list[float]] = {}
    for n in notams:
        if n.id in embeddings_map:
            vectors[n.id] = embeddings_map[n.id]
        else:
            vec, _ = embed_text(f"{n.location_code} {n.affected_facility or ''} {n.description or n.raw_text}")
            vectors[n.id] = vec

    number_index = {n.notam_number.upper(): n for n in notams if n.notam_number}
    relationships: list[dict[str, Any]] = []
    seen_pairs: set[tuple[str, str]] = set()

    # Lifecycle pass: NOTAMR / NOTAMC explicit links
    for n in notams:
        if n.notam_type in {"R", "C"} and n.referenced_notam_number:
            target = number_index.get(n.referenced_notam_number.upper())
            if target and target.id != n.id:
                pair = tuple(sorted([n.id, target.id]))
                if pair not in seen_pairs:
                    seen_pairs.add(pair)
                    rel_type = "REPLACEMENT" if n.notam_type == "R" else "CANCELLATION"
                    relationships.append(
                        {
                            "notam_a_id": n.id,
                            "notam_a_number": n.notam_number,
                            "notam_b_id": target.id,
                            "notam_b_number": target.notam_number,
                            "relationship_type": rel_type,
                            "similarity_score": 1.0,
                            "confidence": 1.0,
                            "explanation": f"{n.notam_number} ({n.notam_type}) explicitly references {target.notam_number}.",
                        }
                    )

    # Pairwise Stage 1 (rules) + Stage 2 (embeddings)
    for i in range(len(notams)):
        for j in range(i + 1, len(notams)):
            a = notams[i]
            b = notams[j]
            pair = tuple(sorted([a.id, b.id]))
            if pair in seen_pairs:
                continue

            # Stage 1: Rule-based gating
            same_location = (a.location_code or "").upper() == (b.location_code or "").upper()
            same_fir = (a.fir_code and b.fir_code and a.fir_code == b.fir_code)
            if not (same_location or same_fir):
                continue

            compatible_period = _periods_compatible(a, b)
            same_category = a.restriction_type == b.restriction_type
            same_facility = (
                (a.affected_facility or "GENERAL") == (b.affected_facility or "GENERAL")
            )
            ids_a = _extract_identifiers(a)
            ids_b = _extract_identifiers(b)
            if ids_a and ids_b and ids_a != ids_b:
                continue

            # Stage 2: Semantic cosine similarity
            sim = cosine_similarity(vectors[a.id], vectors[b.id])
            raw_norm_a = " ".join((a.description or a.raw_text).upper().split())
            raw_norm_b = " ".join((b.description or b.raw_text).upper().split())

            rel_type: str | None = None
            confidence = sim
            if raw_norm_a == raw_norm_b and same_location and compatible_period:
                rel_type = "EXACT_DUPLICATE"
                sim = 1.0
                confidence = 0.99
            elif sim >= strong_threshold and same_location and compatible_period and same_facility:
                rel_type = "EXACT_DUPLICATE"
                confidence = min(0.99, sim)
            elif sim >= possible_threshold and same_location and compatible_period:
                rel_type = "SEMANTIC_DUPLICATE"
                confidence = sim
            elif (
                sim >= related_threshold
                and same_location
                and compatible_period
                and (same_category or same_facility)
            ):
                rel_type = "RELATED"
                confidence = sim

            if rel_type:
                seen_pairs.add(pair)
                relationships.append(
                    {
                        "notam_a_id": a.id,
                        "notam_a_number": a.notam_number,
                        "notam_b_id": b.id,
                        "notam_b_number": b.notam_number,
                        "relationship_type": rel_type,
                        "similarity_score": round(sim, 4),
                        "confidence": round(confidence, 4),
                        "explanation": (
                            f"{rel_type.replace('_', ' ').title()} at {a.location_code} "
                            f"({a.affected_facility} vs {b.affected_facility}); "
                            f"cosine similarity {sim:.2f}."
                        ),
                    }
                )

    return relationships

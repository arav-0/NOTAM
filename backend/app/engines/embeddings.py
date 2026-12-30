"""Pluggable semantic embedding engine (offline aviation-normalized Hashing TF-IDF + optional SentenceTransformers)."""

from __future__ import annotations

import math
import re
from typing import Sequence

import numpy as np
from sklearn.feature_extraction.text import HashingVectorizer

from app.config import settings
from app.data.abbreviations import expand_abbreviations

EMBEDDING_DIM = 384

_STOPWORDS = {
    "a", "an", "the", "and", "or", "to", "for", "of", "in", "on", "at", "by",
    "from", "with", "due", "between", "all", "is", "are", "be", "was", "were",
    "as", "into", "through", "during", "operations", "work", "scheduled", "area",
}

_SYNONYM_GROUPS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(closed|clsd|closure|shut)\b", re.I), "closed"),
    (re.compile(r"\b(unserviceable|u/s|unsvc|out of service|inoperative|outage)\b", re.I), "unserviceable"),
    (re.compile(r"\b(not available|unavbl|unavailable|withdrawn)\b", re.I), "unavailable"),
    (re.compile(r"\b(work in progress|wip|maintenance|maint|repair|resurfacing|construction)\b", re.I), "maintenance"),
    (re.compile(r"\b(restricted|restriction|limited|prohibited|reserved)\b", re.I), "restricted"),
    (re.compile(r"\b(temporary|tempo)\b", re.I), "temporary"),
    (re.compile(r"\b(active|activated|act)\b", re.I), "active"),
    (re.compile(r"\b(exercise|exer)\b", re.I), "exercise"),
    (re.compile(r"\b(runway|rwy)\b", re.I), "runway"),
    (re.compile(r"\b(taxiway|twy)\b", re.I), "taxiway"),
    (re.compile(r"\b(aerodrome|airport|ad)\b", re.I), "aerodrome"),
    (re.compile(r"\b(instrument landing system|ils)\b", re.I), "ils"),
    (re.compile(r"\b(vhf omnidirectional range|vor)\b", re.I), "vor"),
    (re.compile(r"\b(distance measuring equipment|dme)\b", re.I), "dme"),
    (re.compile(r"\b(glide path|gp)\b", re.I), "glidepath"),
    (re.compile(r"\b(localizer|loc)\b", re.I), "localizer"),
    (re.compile(r"\b(crane|tower|mast|obstacle|obst)\b", re.I), "obstacle"),
    (re.compile(r"\b(military|mil)\b", re.I), "military"),
    (re.compile(r"\b(airspace|tra|tsa|danger|restricted area)\b", re.I), "airspace"),
    (re.compile(r"\b(lighting|lights|lgt|papi|als|edge lights|centre line)\b", re.I), "lighting"),
]

_VECTORIZER = HashingVectorizer(
    n_features=EMBEDDING_DIM,
    ngram_range=(1, 1),
    alternate_sign=False,
    norm="l2",
)

_ST_MODEL = None


def canonicalize_aviation_text(text: str) -> str:
    """Normalize abbreviations, domain synonyms, and stopwords for robust semantic similarity."""
    expanded = expand_abbreviations(text or "").lower()
    # Normalize runway/airspace identifiers like "09/27", "tra-100"
    expanded = re.sub(r"\b(\d{2}[lrc]?)[/-](\d{2}[lrc]?)\b", r"id_\1_\2", expanded)
    expanded = re.sub(r"\b([a-z]{2,5})-(\d{1,4})\b", r"\1_\2", expanded)
    for pattern, canonical in _SYNONYM_GROUPS:
        expanded = pattern.sub(canonical, expanded)
    expanded = re.sub(r"[^a-z0-9_\s]", " ", expanded)
    tokens: list[str] = []
    seen: set[str] = set()
    for tok in expanded.split():
        if tok in _STOPWORDS:
            continue
        # Deduplicate repeated synonyms while preserving multi-occurrence identifiers
        if tok not in seen or "_" in tok or any(ch.isdigit() for ch in tok):
            tokens.append(tok)
            seen.add(tok)
    return " ".join(tokens)


def _get_sentence_transformer():
    global _ST_MODEL
    if _ST_MODEL is None:
        from sentence_transformers import SentenceTransformer

        _ST_MODEL = SentenceTransformer(settings.sentence_transformer_model)
    return _ST_MODEL


def embed_text(text: str) -> tuple[list[float], str]:
    """Generate a normalized embedding vector and return (vector, model_name)."""
    provider = settings.embedding_provider.lower().strip()
    if provider == "sentence_transformers":
        try:
            model = _get_sentence_transformer()
            vec = model.encode([text], normalize_embeddings=True)[0]
            return [float(x) for x in vec.tolist()], settings.sentence_transformer_model
        except Exception:
            pass

    canonical = canonicalize_aviation_text(text)
    if not canonical:
        return [0.0] * EMBEDDING_DIM, "aviation-hashing-tfidf-384"

    matrix = _VECTORIZER.transform([canonical])
    dense = matrix.toarray()[0].astype(np.float64)
    norm = float(np.linalg.norm(dense))
    if norm > 0:
        dense = dense / norm
    return [float(x) for x in dense.tolist()], "aviation-hashing-tfidf-384"


def cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    """Compute cosine similarity between two equal-length vectors."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    sim = dot / (norm_a * norm_b)
    return max(0.0, min(1.0, float(sim)))

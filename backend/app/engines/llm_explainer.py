"""Pluggable grounded natural-language NOTAM explainer (offline template + optional LLM API)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import httpx

from app.config import settings
from app.data.abbreviations import expand_abbreviations


def _fmt_time(dt: datetime | None, is_permanent: bool = False) -> str:
    if is_permanent:
        return "PERMANENT"
    if dt is None:
        return "unspecified"
    return dt.strftime("%Y-%m-%d %H:%M UTC")


def build_grounded_template_explanation(parsed: dict[str, Any]) -> str:
    """Create a factual, grounded plain-English explanation from parsed NOTAM fields."""
    location = parsed.get("location_code") or "Unknown location"
    notam_num = parsed.get("notam_number") or "Notice"
    notam_type = parsed.get("notam_type", "N")
    ref_num = parsed.get("referenced_notam_number")
    q_meaning = parsed.get("q_code_meaning")
    description = parsed.get("description") or parsed.get("raw_text", "")
    expanded_desc = expand_abbreviations(description)

    parts: list[str] = []
    if notam_type == "C" and ref_num:
        parts.append(f"NOTAM {notam_num} cancels {ref_num} at {location}.")
    elif notam_type == "R" and ref_num:
        parts.append(f"NOTAM {notam_num} replaces {ref_num} at {location}.")
    else:
        parts.append(f"NOTAM {notam_num} at {location}:")

    if q_meaning and "No Q-code" not in q_meaning and "Unrecognized" not in q_meaning:
        parts.append(f"[{q_meaning}]")

    parts.append(expanded_desc.rstrip(".") + ".")

    start_str = _fmt_time(parsed.get("effective_start"))
    end_str = _fmt_time(parsed.get("effective_end"), bool(parsed.get("is_permanent")))
    parts.append(f"Effective from {start_str} to {end_str}.")

    low = parsed.get("lower_altitude_ft")
    high = parsed.get("upper_altitude_ft")
    vref = parsed.get("vertical_reference", "AMSL")
    if low is not None or high is not None:
        low_txt = f"{low} ft" if low is not None else "unspecified"
        high_txt = f"{high} ft" if high is not None else "unspecified"
        parts.append(f"Vertical limits: {low_txt} to {high_txt} ({vref}).")

    if parsed.get("schedule"):
        parts.append(f"Schedule: {parsed['schedule']}.")

    return " ".join(parts)


def generate_explanation(parsed: dict[str, Any]) -> str:
    """Generate a grounded NOTAM explanation using configured provider with safe fallback."""
    provider = settings.llm_provider.lower().strip()
    fallback = build_grounded_template_explanation(parsed)

    if provider == "openai" and settings.openai_api_key:
        try:
            prompt = (
                "Rewrite the following parsed NOTAM in clear, concise plain English for a flight dispatcher. "
                "Only state facts explicitly present in the data; do not invent details.\n\n"
                f"Location: {parsed.get('location_code')}\n"
                f"Q-Code Meaning: {parsed.get('q_code_meaning')}\n"
                f"Category: {parsed.get('restriction_type')}\n"
                f"Raw E-field: {parsed.get('description')}\n"
                f"Validity: {parsed.get('effective_start')} to {parsed.get('effective_end')}\n"
                f"Altitude: {parsed.get('lower_altitude_ft')} to {parsed.get('upper_altitude_ft')} ft ({parsed.get('vertical_reference')})"
            )
            resp = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                json={
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.1,
                    "max_tokens": 180,
                },
                timeout=8.0,
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"].strip()
            if content:
                return content
        except Exception:
            return fallback

    if provider == "gemini" and settings.gemini_api_key:
        try:
            prompt = (
                "Summarize this aviation NOTAM accurately in 2 concise sentences without inventing facts:\n"
                f"{fallback}"
            )
            resp = httpx.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={settings.gemini_api_key}",
                json={"contents": [{"parts": [{"text": prompt}]}]},
                timeout=8.0,
            )
            resp.raise_for_status()
            candidates = resp.json().get("candidates", [])
            if candidates:
                text = candidates[0]["content"]["parts"][0]["text"].strip()
                if text:
                    return text
        except Exception:
            return fallback

    return fallback

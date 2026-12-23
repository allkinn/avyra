from __future__ import annotations

import re
from datetime import date
from typing import Any

from .config import RELEVANCE_WEIGHTS


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]{3,}", (text or "").lower())}


def _phrase_hits(text: str, phrases: list[str]) -> tuple[int, list[str]]:
    lowered = (text or "").lower()
    hits = [p for p in phrases if p and p.lower() in lowered]
    return len(hits), hits


def _term_coverage(text: str, terms: list[str]) -> tuple[float, list[str]]:
    terms = [x.strip() for x in terms if x and x.strip()]
    if not terms:
        return 0.0, []
    hits = [term for term in terms if term.lower() in (text or "").lower()]
    return min(1.0, len(hits) / max(1, min(len(terms), 8))), hits


def score_relevance(paper: dict[str, Any], profile: dict[str, Any], today: date | None = None) -> dict[str, Any]:
    text = f"{paper.get('title', '')} {paper.get('abstract', '')} {paper.get('venue', '')}".lower()
    title = (paper.get("title") or "").lower()
    clusters = profile.get("clusters") or []
    keywords = profile.get("keywords") or []
    methods = profile.get("methods") or []
    obj = profile.get("object") or ""
    variables = profile.get("variables") or []

    topic_terms = list(dict.fromkeys(keywords + [k for c in clusters for k in c.get("keywords", [])]))
    topic_score, topic_hits = _term_coverage(text, topic_terms)
    method_terms = list(dict.fromkeys(methods + [m for c in clusters for m in c.get("methods", [])]))
    method_score, method_hits = _term_coverage(text, method_terms)
    object_terms = [x.strip() for x in re.split(r"[,;\n]", obj) if len(x.strip()) > 2]
    if not object_terms:
        object_terms = [k for c in clusters for k in c.get("keywords", []) if any(w in k.lower() for w in ["microgrid", "battery", "relay", "sensor", "power system", "dc bus", "electrical"])][:10]
    object_score, object_hits = _term_coverage(text, object_terms)
    variable_score, variable_hits = _term_coverage(text, variables)
    year = paper.get("year")
    end = today or date.today()
    if year:
        age = max(0, end.year - int(year))
        recency_score = max(0.0, 1.0 - age / 6.0)
    else:
        recency_score = 0.0

    # Boost exact method/object signals in title, but cap each component at 1.
    if any(hit.lower() in title for hit in method_hits):
        method_score = min(1.0, method_score + 0.12)
    if any(hit.lower() in title for hit in object_hits):
        object_score = min(1.0, object_score + 0.12)

    components = {
        "topic": topic_score,
        "method": method_score,
        "object": object_score,
        "variables": variable_score,
        "recency": recency_score,
    }
    total = sum(components[k] * RELEVANCE_WEIGHTS[k] for k in components) * 100
    explanations = {
        "topic": topic_hits[:8],
        "method": method_hits[:8],
        "object": object_hits[:8],
        "variables": variable_hits[:8],
        "recency": f"Tahun {year}" if year else "Tahun publikasi tidak tersedia",
    }
    return {
        "relevance_score": round(total, 1),
        "relevance_components": {k: round(v * 100, 1) for k, v in components.items()},
        "relevance_explanations": explanations,
        "relevance_note": "Skor otomatis berbasis metadata/abstrak dan istilah profil TA; bukan penilaian ahli atas isi paper.",
    }


def verify_evidence_quotes(analysis: dict[str, Any], pages: list[dict[str, Any]]) -> dict[str, Any]:
    page_map = {int(p["page"]): re.sub(r"\s+", " ", str(p["text"])).casefold() for p in pages}
    verified_dimensions = []
    dimensions = analysis.get("dimensions", [])
    for item in dimensions:
        evidence = item.get("evidence", []) if isinstance(item, dict) else []
        verified = []
        for ev in evidence:
            try:
                page = int(ev.get("page"))
                quote = re.sub(r"\s+", " ", str(ev.get("quote", ""))).strip().casefold()
                if len(quote) >= 18 and page in page_map and quote in page_map[page]:
                    verified.append({"page": page, "quote": ev.get("quote", "").strip()})
            except (TypeError, ValueError):
                continue
        item = dict(item)
        item["verified_evidence"] = verified
        item["evidence_verified"] = bool(verified)
        verified_dimensions.append(item)
    analysis = dict(analysis)
    analysis["dimensions"] = verified_dimensions
    return analysis


def calculate_evidence_score(analysis: dict[str, Any]) -> float | None:
    # Only score dimensions supported by at least one exact, page-verified quote.
    weights = {
        "experimental_design": 0.25,
        "experimental_validation": 0.25,
        "method_clarity": 0.20,
        "reproducibility": 0.15,
        "publication_traceability": 0.15,
    }
    available = {}
    for item in analysis.get("dimensions", []):
        key = item.get("key")
        if key in weights and item.get("evidence_verified"):
            try:
                available[key] = max(0, min(100, float(item.get("score"))))
            except (TypeError, ValueError):
                pass
    if len(available) < 3:
        return None
    denominator = sum(weights[k] for k in available)
    return round(sum(available[k] * weights[k] for k in available) / denominator, 1)

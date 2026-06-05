"""Optional relevance scoring. With no key, this does nothing and says so.

Scoring is advisory metadata only — it sorts papers into tiers, it never drops
one (rank-don't-filter). The abstract written next to every score is the ground
truth the reader can check the model against.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from . import config
from .fetch import Paper
from .llm import call_llm, have_key


@dataclass
class ScoringResult:
    """Outcome of a scoring pass. When `scored` is False, `reason` says why and
    the papers come back untouched (no score/tier/note). `unscored` counts papers
    the model left out of an otherwise-valid response (e.g. a truncated reply)."""

    scored: bool
    reason: str = ""
    unscored: int = 0


def tier_for(score: float) -> str:
    if score >= config.HIGH_TIER_MIN:
        return "high"
    if score >= config.MEDIUM_TIER_MIN:
        return "medium"
    return "low"


_PROMPT_HEADER = """You are ranking arxiv papers for a post-quantum-cryptography researcher.

High-signal papers advance quantum computing, post-quantum / quantum-resistant
cryptography, cryptanalysis, or the underlying math (lattices, LWE, NTRU, coding
theory). Of particular interest: {keywords}.

Score each paper 0.0-1.0 for relevance to that researcher:
- 0.8-1.0: directly on a core PQC/quantum-crypto topic, or a result that changes
  how a practitioner thinks about one (new attack, new scheme, key analysis).
- 0.4-0.8: adjacent or partially relevant (general crypto, a quantum-algorithm
  result with crypto implications, solid but incremental work).
- 0.0-0.4: tangential to PQC/quantum cryptography.

Return ONLY a JSON object, no markdown, mapping each paper id to its score and a
one-line reason (<= 15 words):
{{
  "2606.01234": {{"score": 0.86, "note": "new lattice attack lowering Kyber security margin"}},
  "2606.04321": {{"score": 0.20, "note": "quantum optics, no cryptographic relevance"}}
}}

Papers:

{papers}"""


def _build_prompt(papers: list[Paper]) -> str:
    blocks = []
    for p in papers:
        cats = ", ".join(p.categories)
        blocks.append(f"id: {p.base_id}\nTitle: {p.title}\nCategories: {cats}\nAbstract: {p.abstract}")
    return _PROMPT_HEADER.format(
        keywords=", ".join(config.KEYWORDS),
        papers="\n\n".join(blocks),
    )


def _parse_scores(raw: str) -> dict:
    """Parse the model's JSON reply, tolerating a ```json code fence."""
    text = raw.strip()
    if text.startswith("```"):
        # drop the opening fence (``` or ```json) and the closing fence
        text = text.split("```", 2)[1]
        if text.startswith("json"):
            text = text[4:]
        text = text.strip()
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def score_papers(papers: list[Paper]) -> ScoringResult:
    """Attach score/tier/note to each paper in place. Returns whether it ran.

    Never raises: any failure path returns scored=False and leaves papers intact.
    """
    if not papers:
        return ScoringResult(False, "no papers to score")
    if not have_key():
        return ScoringResult(False, "no API key found")

    raw = call_llm(_build_prompt(papers))
    if raw is None:
        return ScoringResult(False, "scoring unavailable (no key or anthropic package missing)")

    scores = _parse_scores(raw)
    if not scores:
        return ScoringResult(False, "could not parse a score from the model response")

    for p in papers:
        entry = scores.get(p.base_id)
        if not isinstance(entry, dict):
            continue
        score = entry.get("score")
        if isinstance(score, (int, float)):
            p.score = float(score)
            p.tier = tier_for(p.score)
            p.note = entry.get("note")

    unscored = sum(1 for p in papers if p.score is None)
    return ScoringResult(True, unscored=unscored)

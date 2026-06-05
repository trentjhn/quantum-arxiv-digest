"""Scoring is optional: no key -> no scores, no crash. With a key -> scores attach."""

import pytest

from src import score as score_mod
from src.fetch import Paper
from src.score import ScoringResult, score_papers, tier_for


def make_paper(n: int) -> Paper:
    return Paper(
        id=f"2606.{n:05d}v1",
        title=f"Paper {n}",
        abstract="abstract",
        authors=[],
        published="2026-06-01T00:00:00Z",
        categories=["quant-ph"],
        primary_category="quant-ph",
        url=f"https://arxiv.org/abs/2606.{n:05d}",
        pdf_url=f"https://arxiv.org/pdf/2606.{n:05d}",
    )


def test_tier_boundaries():
    assert tier_for(0.9) == "high"
    assert tier_for(0.7) == "high"     # at the HIGH_TIER_MIN boundary
    assert tier_for(0.5) == "medium"
    assert tier_for(0.4) == "medium"   # at the MEDIUM_TIER_MIN boundary
    assert tier_for(0.39) == "low"


def test_no_key_returns_unscored_and_leaves_papers_intact(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    papers = [make_paper(1), make_paper(2)]

    result = score_papers(papers)

    assert isinstance(result, ScoringResult)
    assert result.scored is False
    assert "key" in result.reason.lower()
    assert all(p.score is None and p.tier is None for p in papers)  # untouched


def test_with_key_attaches_scores(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    # Stub the single LLM seam so no real network/API call happens.
    fake = '{"2606.00001": {"score": 0.86, "note": "on topic"}, ' \
           '"2606.00002": {"score": 0.1, "note": "off topic"}}'
    monkeypatch.setattr(score_mod, "call_llm", lambda prompt: fake)

    papers = [make_paper(1), make_paper(2)]
    result = score_papers(papers)

    assert result.scored is True
    assert papers[0].score == 0.86 and papers[0].tier == "high"
    assert papers[0].note == "on topic"
    assert papers[1].score == 0.1 and papers[1].tier == "low"


def test_unparseable_response_degrades(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(score_mod, "call_llm", lambda prompt: "sorry, I can't do that")

    papers = [make_paper(1)]
    result = score_papers(papers)

    assert result.scored is False
    assert papers[0].score is None  # nothing attached on a bad response

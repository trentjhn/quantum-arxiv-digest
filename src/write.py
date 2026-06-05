"""Write papers to a browsable folder tree. Every fetched paper is written.

Layout (see design.md):
    papers/<date>/
      by-category/<cat>/<id>.md     always
      by-score/<tier>/<id>.md       only when scored
      index.md                      the run digest

Rank-don't-filter: scoring decides *where* a paper is filed, never *whether*.
A seen-id cache skips papers already written in a previous run.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import config
from .fetch import Paper
from .score import ScoringResult


@dataclass
class RunSummary:
    fetched: int
    written: int
    skipped: int  # already in the seen cache
    scored: bool
    out_dir: Path


# --- seen-id cache (dedup across runs) ---------------------------------------

def load_seen(cache_path: Path) -> set[str]:
    """Return the set of base ids written in prior runs (empty if no cache)."""
    try:
        return set(json.loads(cache_path.read_text()))
    except (FileNotFoundError, json.JSONDecodeError):
        return set()


def partition_unseen(papers: list[Paper], cache_path: Path) -> tuple[list[Paper], list[Paper]]:
    """Split papers into (new, already-seen) by base id against the cache."""
    seen = load_seen(cache_path)
    new = [p for p in papers if p.base_id not in seen]
    skipped = [p for p in papers if p.base_id in seen]
    return new, skipped


def record_seen(papers: list[Paper], cache_path: Path) -> None:
    """Add these papers' base ids to the seen cache."""
    seen = load_seen(cache_path)
    seen.update(p.base_id for p in papers)
    cache_path.write_text(json.dumps(sorted(seen), indent=2))


# --- per-paper markdown ------------------------------------------------------

def paper_markdown(paper: Paper) -> str:
    lines = [
        f"# {paper.title}",
        "",
        f"- **arXiv:** [{paper.id}]({paper.url})",
        f"- **Authors:** {', '.join(paper.authors) if paper.authors else 'n/a'}",
        f"- **Categories:** {', '.join(paper.categories)}",
        f"- **Published:** {paper.published or 'n/a'}",
        f"- **PDF:** {paper.pdf_url}",
    ]
    if paper.score is not None:
        lines.append(f"- **Score:** {paper.score:.2f} ({paper.tier})")
        if paper.note:
            lines.append(f"- **Why:** {paper.note}  _(model-generated)_")
    lines += ["", "## Abstract", "", paper.abstract, ""]
    return "\n".join(lines)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _configured_matches(paper: Paper, categories: list[str]) -> list[str]:
    """The paper's categories that we organize by. Falls back to the primary
    category so a paper is never dropped (rank-don't-filter)."""
    matches = [c for c in paper.categories if c in categories]
    return matches or [paper.primary_category or (paper.categories[0] if paper.categories else "uncategorized")]


# --- the run -----------------------------------------------------------------

def write_run(
    papers: list[Paper],
    scoring: ScoringResult,
    out_root: str | Path = config.OUTPUT_DIR,
    *,
    categories: list[str] | None = None,
    skipped: int = 0,
    run_date: str | None = None,
) -> RunSummary:
    """Write every paper under by-category (and by-score when scored) + index.md."""
    categories = categories if categories is not None else config.CATEGORIES
    run_date = run_date or datetime.now().strftime("%Y-%m-%d")
    out_dir = Path(out_root) / run_date

    for paper in papers:
        body = paper_markdown(paper)
        filename = f"{paper.base_id}.md"
        for cat in _configured_matches(paper, categories):
            _write(out_dir / "by-category" / cat / filename, body)
        if scoring.scored:
            # A scored run files every paper under by-score too; ones the model
            # skipped land in by-score/unscored so the tree is never silently short.
            _write(out_dir / "by-score" / (paper.tier or "unscored") / filename, body)

    _write(out_dir / "index.md", _index_markdown(papers, scoring, run_date, skipped, categories))

    return RunSummary(
        fetched=len(papers) + skipped,
        written=len(papers),
        skipped=skipped,
        scored=scoring.scored,
        out_dir=out_dir,
    )


def _index_markdown(papers: list[Paper], scoring: ScoringResult, run_date: str,
                    skipped: int, categories: list[str]) -> str:
    lines = [f"# Quantum / PQC arXiv digest — {run_date}", ""]
    if scoring.scored:
        note = f" {scoring.unscored} not scored by the model" if scoring.unscored else ""
        lines.append(f"{len(papers)} papers, ranked by relevance.{note} {skipped} already-seen skipped.")
    else:
        lines.append(f"{len(papers)} papers (no-score mode: {scoring.reason}). {skipped} already-seen skipped.")
    lines.append("")

    # Ranked when scored; otherwise newest-first.
    ordered = (
        sorted(papers, key=lambda p: (p.score if p.score is not None else -1), reverse=True)
        if scoring.scored
        else sorted(papers, key=lambda p: p.published, reverse=True)
    )

    for p in ordered:
        rel = f"by-category/{_configured_matches(p, categories)[0]}/{p.base_id}.md"
        prefix = f"`{p.score:.2f}` " if p.score is not None else ""
        lines.append(f"- {prefix}[{p.title}]({rel}) — [{p.id}]({p.url})")
        if p.note:
            lines.append(f"  - {p.note}")
    lines.append("")
    return "\n".join(lines)

"""The core contract: every fetched paper is written, none discarded."""

from pathlib import Path

from src.fetch import Paper
from src.score import ScoringResult, tier_for
from src.write import write_run


def make_paper(n: int, categories: list[str], score: float | None = None) -> Paper:
    p = Paper(
        id=f"2606.{n:05d}v1",
        title=f"Paper {n}",
        abstract="abstract",
        authors=["Author"],
        published="2026-06-01T00:00:00Z",
        categories=categories,
        primary_category=categories[0],
        url=f"https://arxiv.org/abs/2606.{n:05d}",
        pdf_url=f"https://arxiv.org/pdf/2606.{n:05d}",
    )
    if score is not None:
        p.score, p.tier = score, tier_for(score)
    return p


def _written_base_ids(out_dir: Path) -> set[str]:
    return {p.stem for p in (out_dir / "by-category").rglob("*.md")}


def test_no_paper_is_dropped_unscored(tmp_path):
    papers = [
        make_paper(1, ["quant-ph"]),
        make_paper(2, ["cs.CR", "quant-ph"]),       # multi-category
        make_paper(3, ["cond-mat.mes-hall"]),       # outside configured set -> fallback
    ]
    summary = write_run(papers, ScoringResult(False, "no key"), tmp_path)

    assert summary.written == len(papers)            # written count == fetched count
    assert _written_base_ids(summary.out_dir) == {"2606.00001", "2606.00002", "2606.00003"}
    assert not (summary.out_dir / "by-score").exists()  # no tiers without a key


def test_index_links_resolve_under_custom_categories(tmp_path):
    # With --categories, the index must link to the folders write_run actually used,
    # not the config default (regression guard for the hardcoded-CATEGORIES bug).
    import re

    papers = [make_paper(1, ["cs.IT", "quant-ph"])]  # cs.IT first in config, quant-ph first in override
    summary = write_run(papers, ScoringResult(False, "no key"), tmp_path,
                        categories=["quant-ph", "cs.CR"])

    index = (summary.out_dir / "index.md").read_text()
    for link in re.findall(r"\]\((by-category/[^)]+\.md)\)", index):
        assert (summary.out_dir / link).exists(), f"dangling index link: {link}"


def test_unscored_paper_in_scored_run_is_still_filed(tmp_path):
    # A scored run where the model skipped a paper: it must still appear under
    # by-score (as 'unscored'), never silently absent.
    scored = make_paper(1, ["quant-ph"], score=0.9)
    skipped_by_model = make_paper(2, ["quant-ph"])  # tier stays None
    summary = write_run([scored, skipped_by_model], ScoringResult(True), tmp_path)

    assert (summary.out_dir / "by-score" / "high" / "2606.00001.md").exists()
    assert (summary.out_dir / "by-score" / "unscored" / "2606.00002.md").exists()


def test_scored_papers_also_tiered_but_none_dropped(tmp_path):
    papers = [
        make_paper(1, ["quant-ph"], score=0.9),   # high
        make_paper(2, ["cs.CR"], score=0.5),      # medium
        make_paper(3, ["math.NT"], score=0.1),    # low
    ]
    summary = write_run(papers, ScoringResult(True), tmp_path)

    # every paper still under by-category (rank-don't-filter)
    assert _written_base_ids(summary.out_dir) == {"2606.00001", "2606.00002", "2606.00003"}
    # and additionally tiered
    assert (summary.out_dir / "by-score" / "high" / "2606.00001.md").exists()
    assert (summary.out_dir / "by-score" / "medium" / "2606.00002.md").exists()
    assert (summary.out_dir / "by-score" / "low" / "2606.00003.md").exists()
    assert (summary.out_dir / "index.md").exists()

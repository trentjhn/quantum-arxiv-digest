"""A paper written in a prior run is not re-written on the next run."""

from src.fetch import Paper
from src.write import partition_unseen, record_seen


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


def test_first_run_everything_is_new(tmp_path):
    cache = tmp_path / ".seen-cache.json"
    papers = [make_paper(1), make_paper(2)]
    new, skipped = partition_unseen(papers, cache)
    assert len(new) == 2 and skipped == []


def test_second_run_skips_seen(tmp_path):
    cache = tmp_path / ".seen-cache.json"
    first = [make_paper(1), make_paper(2)]
    record_seen(first, cache)

    # next run sees paper 1 again plus a new paper 3
    next_run = [make_paper(1), make_paper(3)]
    new, skipped = partition_unseen(next_run, cache)

    assert {p.base_id for p in new} == {"2606.00003"}
    assert {p.base_id for p in skipped} == {"2606.00001"}


def test_dedup_keys_on_base_id_ignoring_version(tmp_path):
    cache = tmp_path / ".seen-cache.json"
    record_seen([make_paper(1)], cache)  # stores base id 2606.00001

    # same paper, new version suffix -> still considered seen
    v2 = make_paper(1)
    v2.id = "2606.00001v2"
    new, skipped = partition_unseen([v2], cache)
    assert new == [] and len(skipped) == 1

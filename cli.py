"""Quantum / PQC arXiv digest — command-line entrypoint.

    python -m cli --since 7d        # fetch + organize (no key needed)
    python -m cli --since 7d        # with ANTHROPIC_API_KEY set, also ranks by score

Pipeline: fetch -> drop already-seen -> optional score -> write folders.
Runs with no API key out of the box; scoring is an optional enhancement.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src import config
from src.download import download_pdfs
from src.fetch import fetch_all
from src.llm import have_key
from src.score import ScoringResult, score_papers
from src.write import partition_unseen, record_seen, write_run


def _parse_since(value: str) -> int:
    """Accept '7d', '7', or '7 days' and return an int number of days."""
    digits = "".join(ch for ch in value if ch.isdigit())
    if not digits:
        raise argparse.ArgumentTypeError(f"--since: expected a number of days, got {value!r}")
    return int(digits)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="cli",
        description="Pull recent quantum/PQC/crypto papers from arxiv into browsable folders.",
    )
    p.add_argument("--since", type=_parse_since, default=config.DEFAULT_SINCE_DAYS,
                   metavar="DAYS", help="how many days back to fetch (e.g. 7 or 7d)")
    p.add_argument("--categories", type=lambda s: [c.strip() for c in s.split(",") if c.strip()],
                   default=None, metavar="LIST",
                   help="comma-separated arxiv categories (default: from config)")
    p.add_argument("--max", type=int, default=config.MAX_RESULTS_PER_CATEGORY,
                   dest="max_per_category", metavar="N", help="max papers per category")
    p.add_argument("--out", default=config.OUTPUT_DIR, metavar="DIR", help="output directory")
    p.add_argument("--download-pdfs", action="store_true", help="also download each paper's PDF")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    print("Fetching from arxiv...", file=sys.stderr)
    papers = fetch_all(
        since_days=args.since,
        categories=args.categories,
        max_per_category=args.max_per_category,
    )
    if not papers:
        print("No papers fetched (network error, or nothing in the window). Nothing written.",
              file=sys.stderr)
        return 1

    cache_path = Path(args.out) / config.SEEN_CACHE_FILE
    new_papers, seen = partition_unseen(papers, cache_path)

    if not new_papers:
        print(f"All {len(papers)} fetched papers were already written in a prior run. Nothing new.",
              file=sys.stderr)
        return 0

    if have_key():
        result = score_papers(new_papers)
        if not result.scored:
            print(f"Running in no-score mode: {result.reason}", file=sys.stderr)
        elif result.unscored:
            print(f"  note: {result.unscored} papers not scored by the model "
                  "(filed under by-score/unscored)", file=sys.stderr)
    else:
        result = ScoringResult(False, "no API key found")
        print("Running in no-score mode (no ANTHROPIC_API_KEY found). "
              "Papers are organized by category; add a key to also rank by relevance.",
              file=sys.stderr)

    summary = write_run(new_papers, result, args.out, categories=args.categories,
                        skipped=len(seen))
    record_seen(new_papers, cache_path)

    if args.download_pdfs:
        print("Downloading PDFs...", file=sys.stderr)
        n = download_pdfs(new_papers, summary.out_dir)
        print(f"  saved {n} PDFs to {summary.out_dir / 'pdfs'}", file=sys.stderr)

    mode = "scored" if summary.scored else "no-score"
    print(
        f"Done ({mode}): {summary.written} written, {summary.skipped} skipped "
        f"(already seen), {summary.fetched} fetched. -> {summary.out_dir}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

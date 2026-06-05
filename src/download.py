"""Optional PDF download for --download-pdfs. One PDF per paper under pdfs/."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import requests

from . import config
from .fetch import Paper


def download_pdfs(papers: list[Paper], out_dir: Path) -> int:
    """Fetch each paper's PDF into <out_dir>/pdfs/. Returns how many were saved.

    Skips PDFs already on disk; a single failed download never sinks the run.
    """
    pdf_dir = out_dir / "pdfs"
    pdf_dir.mkdir(parents=True, exist_ok=True)
    headers = {"User-Agent": config.USER_AGENT}
    saved = 0
    for i, paper in enumerate(papers):
        dest = pdf_dir / f"{paper.base_id}.pdf"
        if dest.exists():
            continue
        try:
            resp = requests.get(paper.pdf_url, headers=headers, timeout=config.REQUEST_TIMEOUT_SECONDS)
            resp.raise_for_status()
            dest.write_bytes(resp.content)
            saved += 1
        except requests.RequestException as exc:
            print(f"  pdf download failed for {paper.id} ({exc})", file=sys.stderr)
        if i < len(papers) - 1:
            time.sleep(config.REQUEST_DELAY_SECONDS)
    return saved

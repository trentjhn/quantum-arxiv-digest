"""Fetch papers from the arxiv API and parse them into Paper objects.

Adapted from TJ's KB arxiv scraper: same query construction and rate-limit
handling, but parsed with the stdlib XML parser instead of regex (the arxiv
feed is well-formed Atom, so this is both shorter and more robust) and
repointed at the quantum / PQC categories.
"""

from __future__ import annotations

import time
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from xml.etree import ElementTree as ET  # navigation API + ParseError type

# arxiv is served over plain http, so a MITM could inject a malicious entity
# bomb; defusedxml refuses external entities and entity expansion. Parsing the
# feed safely matters here because the gift recipient builds PQC security tools.
from defusedxml.ElementTree import fromstring as _safe_fromstring
from defusedxml.common import DefusedXmlException

import requests

from . import config

# Atom + arxiv XML namespaces used in the API response.
_NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
}


@dataclass
class Paper:
    """One arxiv paper. `id` keeps the version (2606.06490v1); `base_id` drops
    it (2606.06490) and is what the seen-cache and scoring key on."""

    id: str
    title: str
    abstract: str
    authors: list[str]
    published: str
    categories: list[str]
    primary_category: str
    url: str
    pdf_url: str
    # Set by the optional scoring pass; None means "not scored".
    score: float | None = None
    tier: str | None = None
    note: str | None = field(default=None)

    @property
    def base_id(self) -> str:
        # rsplit anchors to the version suffix at the end (2606.06490v1 -> 2606.06490)
        return self.id.rsplit("v", 1)[0]


def _date_window(since_days: int) -> tuple[str, str]:
    # arxiv's submittedDate filter is in UTC; use UTC so the day boundary matches.
    today = datetime.now(timezone.utc)
    start = today - timedelta(days=since_days)
    return start.strftime("%Y%m%d0000"), today.strftime("%Y%m%d2359")


def build_query(category: str, keywords: list[str], from_date: str, to_date: str) -> str:
    """One category at a time keeps each query small and the rate-limiting simple.

    Result: `cat:<category> AND submittedDate:[from TO to] AND (all:"kw" OR ...)`.
    The keyword group is omitted when keyword filtering is off.
    """
    parts = [f"cat:{category}", f"submittedDate:[{from_date} TO {to_date}]"]
    if keywords:
        kw_group = " OR ".join(f'all:"{kw}"' for kw in keywords)
        parts.append(f"({kw_group})")
    return " AND ".join(parts)


def _fetch_raw(query: str, max_results: int) -> str | None:
    """GET one query from arxiv, retrying once on a 429. Returns XML text or None."""
    params = {
        "search_query": query,
        "start": 0,
        "max_results": max_results,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }
    headers = {"User-Agent": config.USER_AGENT}
    for attempt in range(2):
        try:
            resp = requests.get(
                config.ARXIV_API,
                params=params,
                headers=headers,
                timeout=config.REQUEST_TIMEOUT_SECONDS,
            )
            resp.raise_for_status()
            return resp.text
        except requests.exceptions.HTTPError as exc:
            if exc.response is not None and exc.response.status_code == 429:
                wait = (2 ** attempt) * 5
                print(f"  rate limited, waiting {wait}s...", file=sys.stderr)
                time.sleep(wait)
                continue
            return None
        except requests.RequestException:
            return None
    return None


def parse_arxiv_response(xml_text: str) -> list[Paper]:
    """Parse an arxiv Atom feed into Paper objects. Malformed entries are skipped."""
    try:
        root = _safe_fromstring(xml_text)
    except (ET.ParseError, DefusedXmlException, ValueError):
        return []

    papers: list[Paper] = []
    for entry in root.findall("atom:entry", _NS):
        try:
            raw_id = entry.findtext("atom:id", default="", namespaces=_NS)
            # raw_id looks like http://arxiv.org/abs/2606.06490v1
            arxiv_id = raw_id.rsplit("/abs/", 1)[-1].strip()
            title = _clean(entry.findtext("atom:title", default="", namespaces=_NS))
            abstract = _clean(entry.findtext("atom:summary", default="", namespaces=_NS))
            if not (arxiv_id and title and abstract):
                continue

            published = entry.findtext("atom:published", default="", namespaces=_NS).strip()
            authors = [
                _clean(a.findtext("atom:name", default="", namespaces=_NS))
                for a in entry.findall("atom:author", _NS)
            ]
            categories = [
                c.attrib["term"]
                for c in entry.findall("atom:category", _NS)
                if "term" in c.attrib
            ]
            primary_el = entry.find("arxiv:primary_category", _NS)
            primary = (
                primary_el.attrib.get("term")
                if primary_el is not None
                else (categories[0] if categories else "")
            )
            pdf_url = ""
            for link in entry.findall("atom:link", _NS):
                if link.attrib.get("title") == "pdf":
                    pdf_url = link.attrib.get("href", "")
                    break

            papers.append(
                Paper(
                    id=arxiv_id,
                    title=title,
                    abstract=abstract,
                    authors=[a for a in authors if a],
                    published=published,
                    categories=categories,
                    primary_category=primary,
                    url=f"https://arxiv.org/abs/{arxiv_id}",
                    pdf_url=pdf_url or f"https://arxiv.org/pdf/{arxiv_id}",
                )
            )
        except Exception:
            # One bad entry never sinks the whole feed.
            continue
    return papers


def _clean(text: str | None) -> str:
    return " ".join((text or "").split())


def fetch_all(since_days: int | None = None, *, categories=None, keywords=None,
              max_per_category: int | None = None) -> list[Paper]:
    """Fetch across all configured categories for the date window, de-duplicated.

    A paper that appears under two categories is returned once, with both
    categories merged onto it.
    """
    categories = categories if categories is not None else config.CATEGORIES
    keywords = (
        keywords if keywords is not None
        else (config.KEYWORDS if config.USE_KEYWORD_FILTER else [])
    )
    since_days = since_days if since_days is not None else config.DEFAULT_SINCE_DAYS
    max_per_category = max_per_category or config.MAX_RESULTS_PER_CATEGORY

    from_date, to_date = _date_window(since_days)
    by_id: dict[str, Paper] = {}

    for i, category in enumerate(categories):
        query = build_query(category, keywords, from_date, to_date)
        print(f"  [{i + 1}/{len(categories)}] fetching {category}...", file=sys.stderr)
        xml_text = _fetch_raw(query, max_per_category)
        for paper in parse_arxiv_response(xml_text or ""):
            existing = by_id.get(paper.base_id)
            if existing is None:
                by_id[paper.base_id] = paper
            else:
                # Merge categories so by-category placement is complete.
                for cat in paper.categories:
                    if cat not in existing.categories:
                        existing.categories.append(cat)
        if i < len(categories) - 1:
            time.sleep(config.REQUEST_DELAY_SECONDS)

    return list(by_id.values())

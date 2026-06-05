# Sample output

A real run from 2026-06-05 in no-score mode (no API key). This is exactly what the
tool writes under `papers/` when you run `python -m cli --since 7d`.

- `2026-06-05/index.md` — the run digest: every paper, newest first, with links.
- `2026-06-05/by-category/<cat>/<id>.md` — one file per paper (title, authors, arxiv link, abstract).

With an Anthropic key set, you also get a `by-score/` tree ranking papers by relevance.

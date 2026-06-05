# Quantum / PQC arXiv Digest

Pulls recent quantum, post-quantum-cryptography, and cryptography papers from
arxiv and writes them into browsable folders you can read or point your own
tools at. Raw markdown, no database, no service to run.

It runs with **no API key**. Fetching and organizing work on a fresh clone with
zero setup. Add an Anthropic key only if you want the papers ranked by relevance.

## Quickstart

```bash
pip install -r requirements.txt
python -m cli --since 7d
```

That writes the last 7 days of papers to `papers/<date>/by-category/`. Done.

```
papers/2026-06-05/
  by-category/
    quant-ph/   2606.06316.md
    cs.CR/      2606.04669.md
  index.md            # the run digest: every paper, newest first, with links
```

Each `<id>.md` has the title, authors, arxiv link, categories, and abstract.

## Optional: rank by relevance

Set an Anthropic API key and the same command additionally scores every paper
and files it under a relevance tier. Nothing is dropped: scoring decides *where*
a paper goes, never *whether* it is written.

```bash
cp .env.example .env          # then put your Anthropic key in it
export $(grep -v '^#' .env | xargs)
python -m cli --since 7d
```

(Or just `export ANTHROPIC_API_KEY=...` in your shell. The key is read from the
environment and never written to output.)

Now you also get:

```
papers/2026-06-05/
  by-score/
    high/    2606.05834.md      # score >= 0.7
    medium/  2606.04669.md      # score >= 0.4
    low/     ...
```

Each scored paper's markdown gains a score, a tier, and a one-line "why". The
abstract sits right next to it so you can check the model against the source.

With no key you get a clear `no-score mode` notice and the by-category folders
only. Scoring never crashes the run; if the key or the call fails, it falls back
to no-score mode and tells you why.

## Flags

```
--since DAYS         how far back to fetch (default 7; accepts 7 or 7d)
--categories LIST    comma-separated arxiv categories (overrides config)
--max N              max papers per category (default 50)
--out DIR            output directory (default papers/)
--download-pdfs      also save each paper's PDF under <date>/pdfs/
```

A small `.seen-cache.json` in the output directory remembers what was written,
so re-running does not duplicate papers across runs.

## Retuning

Everything you would change lives in `src/config.py`:

- `CATEGORIES` — the arxiv categories to pull (default `quant-ph`, `cs.CR`,
  `cs.IT`, `math.NT`).
- `KEYWORDS` + `USE_KEYWORD_FILTER` — the topic focus. Filtering keeps a broad
  category like `cs.CR` to PQC-relevant papers. Turn it off to fetch everything
  recent in the categories.
- `SCORE_MODEL` — any Claude model id; swap it to match your key.
- `HIGH_TIER_MIN` / `MEDIUM_TIER_MIN` — the score-to-tier cutoffs.

## How it is built

A lean pipeline, one module per stage:

```
cli.py            argument parsing, wires the stages together
src/config.py     all tuning in one place
src/fetch.py      arxiv query + safe XML parse -> Paper objects
src/llm.py        the one place a model is called (call_llm)
src/score.py      optional relevance scoring, degrades without a key
src/write.py      rank-don't-filter folder output + dedup cache
src/download.py   optional --download-pdfs
```

Every model call routes through `src/llm.py` so retry, timeouts, and model
choice live in one spot. The arxiv feed is parsed with `defusedxml` (the API is
served over plain http, so the parser refuses external entities).

Run the tests:

```bash
python -m pytest
```

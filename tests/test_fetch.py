"""Parse a canned arxiv Atom feed into Paper objects — no network."""

from src.fetch import parse_arxiv_response

# A trimmed but real-shaped arxiv API response: two entries, the first carrying
# multiple categories and a version suffix on its id.
SAMPLE_FEED = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
  <entry>
    <id>http://arxiv.org/abs/2606.06490v1</id>
    <title>A lattice attack on
      ML-KEM</title>
    <summary>  We present a new   attack on lattice-based KEMs.
    </summary>
    <published>2026-06-01T00:00:00Z</published>
    <author><name>Ada Lovelace</name></author>
    <author><name>Alan Turing</name></author>
    <arxiv:primary_category term="cs.CR"/>
    <category term="cs.CR"/>
    <category term="quant-ph"/>
    <link title="pdf" href="http://arxiv.org/pdf/2606.06490v1"/>
  </entry>
  <entry>
    <id>http://arxiv.org/abs/2606.00001v2</id>
    <title>Quantum optics note</title>
    <summary>Unrelated optics result.</summary>
    <published>2026-06-02T00:00:00Z</published>
    <author><name>Grace Hopper</name></author>
    <arxiv:primary_category term="quant-ph"/>
    <category term="quant-ph"/>
  </entry>
</feed>"""


def test_parses_all_entries():
    papers = parse_arxiv_response(SAMPLE_FEED)
    assert len(papers) == 2


def test_base_id_strips_version():
    paper = parse_arxiv_response(SAMPLE_FEED)[0]
    assert paper.id == "2606.06490v1"
    assert paper.base_id == "2606.06490"


def test_fields_extracted_and_cleaned():
    paper = parse_arxiv_response(SAMPLE_FEED)[0]
    # title/abstract whitespace is normalized (newlines + runs of spaces collapsed)
    assert paper.title == "A lattice attack on ML-KEM"
    assert paper.abstract == "We present a new attack on lattice-based KEMs."
    assert paper.authors == ["Ada Lovelace", "Alan Turing"]
    assert paper.categories == ["cs.CR", "quant-ph"]
    assert paper.primary_category == "cs.CR"
    assert paper.url == "https://arxiv.org/abs/2606.06490v1"
    assert paper.pdf_url == "http://arxiv.org/pdf/2606.06490v1"


def test_malformed_feed_returns_empty():
    assert parse_arxiv_response("not xml at all") == []

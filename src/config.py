"""All tuning lives here. This is the one file to edit to retune the digest.

Change the categories, the keyword focus, the scoring model, or the tier
thresholds below and nothing else in the codebase needs to move.
"""

# --- What to fetch -----------------------------------------------------------

# ArXiv categories to pull from. These are the quantum / post-quantum-crypto
# corners of arxiv. Add or remove freely.
CATEGORIES = ["quant-ph", "cs.CR", "cs.IT", "math.NT"]

# Topic keywords. Used two ways:
#   1. To focus the fetch query (so cs.CR returns PQC papers, not web-app CVEs).
#   2. As relevance signal for the optional LLM scoring.
# Set USE_KEYWORD_FILTER = False to fetch every recent paper in CATEGORIES.
KEYWORDS = [
    "post-quantum",
    "quantum-resistant",
    "lattice-based",
    "ML-KEM",
    "Kyber",
    "ML-DSA",
    "Dilithium",
    "cryptanalysis",
    "key exchange",
    "signature scheme",
    "LWE",
    "NTRU",
    "quantum algorithm",
]
USE_KEYWORD_FILTER = True

# How far back to look, and how many papers to pull per category. The cap keeps
# a no-key run bounded; rank-don't-filter still writes every paper that is
# fetched (the cap limits the fetch, it never discards a fetched paper).
DEFAULT_SINCE_DAYS = 7
MAX_RESULTS_PER_CATEGORY = 50

# --- ArXiv API ---------------------------------------------------------------

ARXIV_API = "http://export.arxiv.org/api/query?"
# arxiv asks for a descriptive User-Agent and <= 1 request per 3 seconds.
USER_AGENT = "quantum-arxiv-digest/1.0 (https://arxiv.org; polite single-user CLI)"
REQUEST_DELAY_SECONDS = 3.0
REQUEST_TIMEOUT_SECONDS = 20

# --- Optional LLM scoring ----------------------------------------------------

# Only used when an ANTHROPIC_API_KEY is present. With no key the tool runs in
# no-score mode and never touches this. Any Claude model id works — verified
# against claude-api 2026-06-05; swap freely if your key targets another model.
SCORE_MODEL = "claude-opus-4-8"
SCORE_MAX_TOKENS = 4000

# Score -> tier. A paper at or above HIGH_TIER_MIN lands in by-score/high,
# at or above MEDIUM_TIER_MIN in by-score/medium, otherwise by-score/low.
HIGH_TIER_MIN = 0.7
MEDIUM_TIER_MIN = 0.4

# --- Output ------------------------------------------------------------------

OUTPUT_DIR = "papers"
SEEN_CACHE_FILE = ".seen-cache.json"

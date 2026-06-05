"""The one place this tool talks to a language model.

Every model call routes through `call_llm`, so retry/timeout/key-detection/model
choice live here instead of drifting across call sites. Today only scoring uses
it; if a summary path is added later it goes through the same seam.

Contract: `call_llm` returns text on success and `None` on any reason it can't
run (no key, anthropic package absent, API error). It never raises. That is what
lets the rest of the tool degrade to no-score mode instead of crashing — the #1
locked decision.
"""

from __future__ import annotations

import os
import sys

from . import config


def have_key() -> bool:
    """True when an Anthropic API key is present in the environment."""
    return bool(os.getenv("ANTHROPIC_API_KEY"))


def call_llm(prompt: str, *, model: str | None = None, max_tokens: int | None = None) -> str | None:
    """Send one prompt to Claude, return the text reply, or None if it can't run.

    None (not an exception) on: no key, anthropic not installed, or any API error.
    The anthropic SDK already retries 429/5xx with backoff, so we don't re-add it.
    """
    if not have_key():
        return None
    try:
        import anthropic
    except ImportError:
        print("  anthropic package not installed; running in no-score mode", file=sys.stderr)
        return None

    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from env
    try:
        resp = client.messages.create(
            model=model or config.SCORE_MODEL,
            max_tokens=max_tokens or config.SCORE_MAX_TOKENS,
            messages=[{"role": "user", "content": prompt}],
        )
    except Exception as exc:  # degrade, don't crash — the locked no-key/no-crash contract
        print(f"  scoring call failed ({exc}); continuing in no-score mode", file=sys.stderr)
        return None

    return "".join(block.text for block in resp.content if block.type == "text")

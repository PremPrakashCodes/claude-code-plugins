"""Rank past exchanges by how well they match the search terms."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from .transcripts import Exchange, Session

_PROMPT_WEIGHT = 2.0  # a term in the question or title says more than one in a long reply
_MAX_PER_SESSION = 3


@dataclass
class Match:
    session: Session
    exchange: Exchange
    terms: list[str]  # the ones found, rarest first
    score: float = 0.0


def pattern(term: str) -> re.Pattern[str]:
    """Matches the start of words, so ``auth`` finds "authentication" but not "oauth"."""
    words = r"\s+".join(re.escape(w) for w in term.split())
    # Scripts such as Chinese have no spaces, so a word can start anywhere.
    start = r"(?<![^\W_])" if term.isascii() and term[:1].isalnum() else ""
    return re.compile(start + words, re.I)


def search(sessions: list[Session], terms: list[str]) -> list[Match]:
    """All matches, best first. Rare terms count more than common ones."""
    patterns = {t: pattern(t) for t in terms if t.strip()}
    found = []
    total = 0
    frequency = dict.fromkeys(patterns, 0)
    for session in sessions:
        for exchange in session.exchanges:
            total += 1
            question, reply = f"{session.title}\n{exchange.prompt}", exchange.reply
            weights = {}
            for term, regex in patterns.items():
                weight = _PROMPT_WEIGHT * bool(regex.search(question)) + bool(regex.search(reply))
                if weight:
                    weights[term] = weight
                    frequency[term] += 1
            if weights:
                found.append((session, exchange, weights))
    rarity = {t: math.log(1 + total / n) for t, n in frequency.items() if n}
    matches = [
        Match(
            session,
            exchange,
            sorted(weights, key=lambda t: -rarity[t]),
            sum(rarity[t] * w for t, w in weights.items()),
        )
        for session, exchange, weights in found
    ]
    return sorted(matches, key=lambda m: (-m.score, -m.exchange.at))


def best(matches: list[Match], limit: int) -> list[Match]:
    """The top matches, without letting one long session fill the list."""
    per_session: dict[str, int] = {}
    chosen = []
    for match in matches:
        count = per_session.get(match.session.id, 0)
        if count < _MAX_PER_SESSION and len(chosen) < limit:
            per_session[match.session.id] = count + 1
            chosen.append(match)
    return chosen


def excerpt(text: str, terms: list[str], size: int) -> str:
    """The part of the text around the first of the terms that occurs in it, on one line."""
    text = " ".join(text.split())
    hits = (pattern(t).search(text) for t in terms)
    hit = next((h for h in hits if h), None)
    start = max(0, hit.start() - size // 3) if hit else 0
    start = min(start, max(0, len(text) - size))
    cut = text[start : start + size].strip()
    return ("..." if start else "") + cut + ("..." if start + size < len(text) else "")

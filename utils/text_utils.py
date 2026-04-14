from __future__ import annotations

import math
import re
from typing import Iterable, List

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def approx_token_count(text: str) -> int:
    text = text or ""
    return max(1, math.ceil(len(text) / 4))


def split_sentences(text: str) -> List[str]:
    text = normalize_whitespace(text)
    if not text:
        return []
    parts = _SENTENCE_SPLIT_RE.split(text)
    return [p.strip() for p in parts if p.strip()]


def truncate_to_token_budget(text: str, budget: int) -> str:
    text = normalize_whitespace(text)
    if approx_token_count(text) <= budget:
        return text
    sentences = split_sentences(text)
    kept: List[str] = []
    running = 0
    for sentence in sentences:
        cost = approx_token_count(sentence)
        if kept and running + cost > budget:
            break
        if not kept and cost > budget:
            words = sentence.split()
            accum: List[str] = []
            for word in words:
                if approx_token_count(" ".join(accum + [word])) > budget:
                    break
                accum.append(word)
            return " ".join(accum).strip()
        kept.append(sentence)
        running += cost
    return " ".join(kept).strip()


def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    num = sum(a * b for a, b in zip(vec_a, vec_b))
    da = math.sqrt(sum(a * a for a in vec_a))
    db = math.sqrt(sum(b * b for b in vec_b))
    if da == 0 or db == 0:
        return 0.0
    return num / (da * db)


def bullet_list(items: Iterable[str]) -> str:
    return "\n".join(f"- {normalize_whitespace(item)}" for item in items if normalize_whitespace(item))

from __future__ import annotations

from difflib import SequenceMatcher
from typing import Iterable


def normalize_text(value: str) -> str:
    return " ".join(value.lower().strip().replace("_", " ").split())


def fuzzy_name_score(left: str, right: str) -> float:
    left_normalized = normalize_text(left)
    right_normalized = normalize_text(right)
    if not left_normalized or not right_normalized:
        return 0.0

    ratio = SequenceMatcher(None, left_normalized, right_normalized).ratio()
    left_tokens = set(left_normalized.split())
    right_tokens = set(right_normalized.split())
    overlap = len(left_tokens & right_tokens) / max(len(right_tokens), 1)
    return round(min(1.0, (ratio * 0.7) + (overlap * 0.3)), 4)


def interviewer_match_score(display_name: str, interviewer_names: Iterable[str]) -> float:
    if not display_name:
        return 0.0
    return max((fuzzy_name_score(display_name, name) for name in interviewer_names), default=0.0)


def email_match_score(email: str | None, candidate_email: str | None) -> float:
    if not email or not candidate_email:
        return 0.0
    email_normalized = email.strip().lower()
    candidate_normalized = candidate_email.strip().lower()
    if email_normalized == candidate_normalized:
        return 1.0

    email_user, _, email_domain = email_normalized.partition("@")
    candidate_user, _, candidate_domain = candidate_normalized.partition("@")
    username_score = SequenceMatcher(None, email_user, candidate_user).ratio()
    domain_score = 1.0 if email_domain and email_domain == candidate_domain else 0.0
    return round(min(1.0, username_score * 0.75 + domain_score * 0.25), 4)

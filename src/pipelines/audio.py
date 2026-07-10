from __future__ import annotations

from typing import Optional

from src.llm import helper as llm_helper


QUESTION_PREFIXES = (
    "tell me",
    "walk me through",
    "can you",
    "could you",
    "why",
    "what",
    "how",
    "when",
    "where",
)


def classify_utterance(transcript: Optional[str]) -> str:
    if not transcript:
        return "unknown"

    llm_label = llm_helper.classify_utterance(transcript)
    if llm_label in {"question", "answer", "unknown"}:
        return llm_label

    text = transcript.strip().lower()
    if text.endswith("?") or any(text.startswith(prefix) for prefix in QUESTION_PREFIXES):
        return "question"
    return "answer"


def answer_ratio(answer_count: int, question_count: int) -> float:
    total = answer_count + question_count
    if total == 0:
        return 0.5
    return answer_count / total


def question_ratio(answer_count: int, question_count: int) -> float:
    total = answer_count + question_count
    if total == 0:
        return 0.5
    return question_count / total

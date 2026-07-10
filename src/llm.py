from __future__ import annotations

import json
import os
from typing import Any, Optional


class OpenAIHelper:
    def __init__(self) -> None:
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self._client: Any = None

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    def _get_client(self) -> Any:
        if not self.enabled:
            return None
        if self._client is None:
            try:
                from openai import OpenAI
            except Exception:
                return None

            self._client = OpenAI(api_key=self.api_key)
        return self._client

    def classify_utterance(self, transcript: str) -> Optional[str]:
        client = self._get_client()
        if client is None or not transcript.strip():
            return None

        try:
            response = client.responses.create(
                model=self.model,
                input=[
                    {
                        "role": "system",
                        "content": (
                            "Classify this interview utterance as exactly one of "
                            "question, answer, or unknown. "
                            "Return strict JSON like {\"label\":\"question\"}."
                        ),
                    },
                    {"role": "user", "content": transcript},
                ],
                temperature=0,
            )
            raw_text = getattr(response, "output_text", "").strip()
            if not raw_text:
                return None
            payload = json.loads(raw_text)
            label = payload.get("label")
            if label in {"question", "answer", "unknown"}:
                return label
        except Exception:
            return None
        return None

    def explain_decision(self, payload: dict) -> Optional[str]:
        client = self._get_client()
        if client is None:
            return None

        try:
            response = client.responses.create(
                model=self.model,
                input=[
                    {
                        "role": "system",
                        "content": (
                            "Explain why an interview participant was selected as the candidate. "
                            "Write 2 concise sentences. Mention uncertainty if present. Avoid markdown."
                        ),
                    },
                    {"role": "user", "content": json.dumps(payload)},
                ],
                temperature=0.2,
            )
            text = getattr(response, "output_text", "").strip()
            return text or None
        except Exception:
            return None


helper = OpenAIHelper()

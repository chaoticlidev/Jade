"""Ollama local LLM client (OpenAI-compatible API)."""
from __future__ import annotations

import json
import os
from typing import Optional


class OllamaClient:
    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "qwen2.5:1.5b",
        session=None,
    ):
        """
        Parameters
        ----------
        session:
            An ``AuditedSession`` (or ``requests.Session``) to route HTTP
            traffic through so it appears in the audit log.
        """
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._session = session

    def _post(self, payload: dict, endpoint: str = "/api/chat") -> dict:
        url = self.base_url + endpoint
        if self._session is not None:
            resp = self._session.post(url, json=payload, timeout=120)
        else:
            import requests
            resp = requests.post(url, json=payload, timeout=120)
        resp.raise_for_status()
        return resp.json()

    def complete(self, prompt: str, system: str | None = None) -> str:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        data = self._post({"model": self.model, "messages": messages, "stream": False})
        return data.get("message", {}).get("content", "").strip()

    def classify(self, text: str) -> Optional[str]:
        prompt = (
            "Classify the following expense description into a single short "
            "category name (Food, Transport, Utilities, Entertainment, Shopping, "
            "Health, Other). Reply with only the category word.\n\n" + text
        )
        result = self.complete(prompt)
        return result.split()[0] if result else None

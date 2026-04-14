"""Azure OpenAI client wrapper with JSON parsing and optional embeddings."""
from __future__ import annotations

import json
import os
import re
import time
from typing import Any, Dict, List, Optional

try:
    from openai import AzureOpenAI  # type: ignore
except Exception:  # pragma: no cover
    AzureOpenAI = None  # type: ignore

import config

_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*(\{.*?\}|\[.*?\])\s*```", re.DOTALL)
_JSON_OBJ_RE = re.compile(r"(\{.*\}|\[.*\])", re.DOTALL)


class AIClient:
    def __init__(self) -> None:
        self.client: Optional[AzureOpenAI] = None
        self.deployment = config.AZURE_OPENAI_DEPLOYMENT
        self.embedding_deployment = config.AZURE_OPENAI_EMBEDDING_DEPLOYMENT or None

        if AzureOpenAI is not None and config.AZURE_OPENAI_ENDPOINT and config.AZURE_OPENAI_KEY:
            original_env = {}
            proxy_vars = [
                "HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"
            ]
            for var in proxy_vars:
                if var in os.environ:
                    original_env[var] = os.environ[var]
                    del os.environ[var]
            try:
                self.client = AzureOpenAI(
                    api_version=config.AZURE_API_VERSION,
                    azure_endpoint=config.AZURE_OPENAI_ENDPOINT,
                    api_key=config.AZURE_OPENAI_KEY,
                )
            finally:
                for var, value in original_env.items():
                    os.environ[var] = value

    def ensure_client(self) -> AzureOpenAI:
        if self.client is None:
            raise RuntimeError(
                "Azure OpenAI is not configured. Set AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_KEY first."
            )
        return self.client

    def chat_completion(
        self,
        messages: List[Dict[str, str]],
        *,
        deployment: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        response_format: Optional[Dict[str, str]] = None,
        max_retries: int = 3,
    ) -> str:
        client = self.ensure_client()
        model = deployment or self.deployment

        for attempt in range(max_retries):
            try:
                kwargs: Dict[str, Any] = {
                    "model": model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                }
                if response_format:
                    kwargs["response_format"] = response_format
                response = client.chat.completions.create(**kwargs)
                content = response.choices[0].message.content
                if content is None:
                    raise RuntimeError("Empty response content")
                return content
            except Exception:
                if attempt == max_retries - 1:
                    raise
                time.sleep(min(2 ** attempt, 8))
        raise RuntimeError("Unreachable")

    def _extract_json_string(self, text: str) -> str:
        text = text.strip()
        match = _JSON_BLOCK_RE.search(text)
        if match:
            return match.group(1)
        match = _JSON_OBJ_RE.search(text)
        if match:
            return match.group(1)
        raise ValueError(f"No JSON object found in response: {text[:200]}")

    def chat_completion_json(
        self,
        messages: List[Dict[str, str]],
        *,
        deployment: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        max_retries: int = 3,
    ) -> Dict[str, Any]:
        last_error: Optional[Exception] = None
        for attempt in range(max_retries):
            try:
                text = self.chat_completion(
                    messages,
                    deployment=deployment,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    response_format={"type": "json_object"},
                    max_retries=max_retries,
                )
                return json.loads(self._extract_json_string(text))
            except Exception as exc:
                last_error = exc
                if attempt == max_retries - 1:
                    break
                time.sleep(min(2 ** attempt, 8))
        raise RuntimeError(f"Failed to parse JSON response: {last_error}")

    def embedding(self, text: str) -> Optional[List[float]]:
        if not self.embedding_deployment:
            return None
        client = self.ensure_client()
        response = client.embeddings.create(model=self.embedding_deployment, input=text)
        return response.data[0].embedding


ai_client = AIClient()

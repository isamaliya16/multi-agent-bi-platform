"""The only module that knows how to talk to a model server."""
import json
import re
import time
from dataclasses import dataclass
from typing import Protocol, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import get_settings

T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    pass


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    calls: int = 0
    latency_ms: int = 0


class Provider(Protocol):
    model: str

    def chat(self, messages: list[dict], schema: dict) -> tuple[str, int, int]:
        """Return (text, input_tokens, output_tokens)."""


class OpenAICompatible:
    """Works with Ollama (/v1), vLLM, LM Studio, OpenAI and other compatible servers."""

    def __init__(self, transport: httpx.BaseTransport | None = None, backoff: float = 1.0):
        s = get_settings()
        self.model, self.s, self.backoff = s.llm_model, s, backoff
        headers = {"Authorization": f"Bearer {s.llm_api_key}"} if s.llm_api_key else {}
        self.client = httpx.Client(base_url=s.llm_base_url.rstrip("/") + "/", headers=headers,
                                   timeout=s.llm_timeout, transport=transport)

    def chat(self, messages, schema):
        body = {"model": self.model, "messages": messages, "temperature": self.s.llm_temperature,
                "max_tokens": self.s.llm_max_tokens,
                "response_format": {"type": "json_schema", "json_schema": {"name": "output", "schema": schema}}}
        if self.s.llm_reasoning_effort:
            body["reasoning_effort"] = self.s.llm_reasoning_effort
        problem = "no attempt made"
        for attempt in range(self.s.llm_retries + 1):
            try:
                r = self.client.post("chat/completions", json=body)
                if r.status_code == 400 and body["response_format"]["type"] == "json_schema":
                    body["response_format"] = {"type": "json_object"}  # server lacks schema support
                    r = self.client.post("chat/completions", json=body)
                if r.status_code == 429 or r.status_code >= 500:
                    problem = f"server returned {r.status_code}"
                elif r.status_code >= 400:
                    raise LLMError(f"Model server rejected the request ({r.status_code}); check model name and key")
                else:
                    data = r.json()
                    usage = data.get("usage") or {}
                    return (data["choices"][0]["message"]["content"] or "",
                            usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0))
            except httpx.TimeoutException:
                problem = "request timed out"
            except httpx.HTTPError as exc:
                problem = f"cannot reach the model server ({type(exc).__name__})"
            except (KeyError, IndexError, ValueError) as exc:
                if isinstance(exc, LLMError):
                    raise
                problem = "unreadable response"
            if attempt < self.s.llm_retries:
                time.sleep(self.backoff * 2 ** attempt)
        raise LLMError(f"Model unavailable: {problem}")


def _extract_json(text: str) -> str:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    start, end = text.find("{"), text.rfind("}")
    return text[start:end + 1] if start >= 0 and end > start else text


def structured(provider: Provider, system: str, user: str, model: type[T], usage: Usage) -> T:
    """Ask for JSON, validate it, and allow exactly one repair attempt."""
    schema = model.model_json_schema()
    messages = [{"role": "system", "content": f"{system}\n\n## Output schema (reply with this JSON only)\n{json.dumps(schema)}"},
                {"role": "user", "content": user}]
    for attempt in (1, 2):
        started = time.monotonic()
        text, tokens_in, tokens_out = provider.chat(messages, schema)
        usage.calls += 1
        usage.input_tokens += tokens_in
        usage.output_tokens += tokens_out
        usage.latency_ms += int((time.monotonic() - started) * 1000)
        try:
            return model.model_validate_json(_extract_json(text))
        except ValidationError as exc:
            errors = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()[:5])
            if attempt == 2:
                raise LLMError(f"Model output failed validation: {errors}")
            messages += [{"role": "assistant", "content": text[:4000]},
                         {"role": "user", "content": f"That was invalid: {errors}. Reply with corrected JSON only."}]


def default_provider() -> Provider:
    return OpenAICompatible()

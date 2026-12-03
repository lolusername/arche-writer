"""Generate a source document from a prompt using the recipient's provider account."""

import re
from typing import Literal
from uuid import UUID

import httpx
from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator

from .core import MAX_TEXT, Secrets, compact, digest

MODELS = {
    "openai": ("gpt-6-luna", "gpt-6.2-sol"),
    "anthropic": ("claude-haiku-5-5", "claude-sonnet-5-5"),
}
PROVIDER_NAMES = {"openai": "OpenAI", "anthropic": "Anthropic"}
INSTRUCTIONS = "Write the requested draft. Return only the draft itself, using Markdown where appropriate."


class DraftInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: Literal["openai", "anthropic"]
    api_key: SecretStr
    prompt: str = Field(min_length=1, max_length=16_000)
    model: str = Field(max_length=100)
    request_id: UUID
    title: str = Field(default="", max_length=180)
    max_output_tokens: int = Field(default=2048, ge=128, le=4096)

    @model_validator(mode="after")
    def check_generation(self):
        self.prompt = self.prompt.strip()
        key = self.api_key.get_secret_value()
        if not self.prompt or not key:
            raise ValueError("Enter a prompt and provider API key.")
        Secrets.validate(key)
        if not key.isascii():
            raise ValueError("The provider key must contain ASCII characters.")
        if self.model not in MODELS[self.provider]:
            raise ValueError("Choose a supported model for the selected provider.")
        if key.startswith("sk-ant-") and self.provider == "openai":
            raise ValueError("An Anthropic key belongs in the Anthropic field.")
        if key.startswith("sk-") and not key.startswith("sk-ant-") and self.provider == "anthropic":
            raise ValueError("An OpenAI key belongs in the OpenAI field.")
        return self

    def fingerprint(self):
        public = self.model_dump(exclude={"api_key", "request_id"})
        return digest(compact(public))


class DraftProviderError(ValueError):
    """Only local, non-sensitive user-facing messages may be raised here."""


def _text_blocks(blocks, kind):
    if not isinstance(blocks, list):
        raise ValueError()
    return [b["text"] for b in blocks if b["type"] == kind]


def generate_draft(request: DraftInput, client: httpx.Client):
    """Exactly one upstream POST. Caller owns reservation and idempotent persistence."""
    text, provenance = request_provider_text(
        request.provider,
        request.model,
        request.api_key.get_secret_value(),
        INSTRUCTIONS,
        request.prompt,
        request.max_output_tokens,
        client,
    )
    provenance.update(origin="provider_generated", prompt_sha256=digest(request.prompt))
    return text, provenance


def request_provider_text(provider_id, model, key, instructions, prompt, max_output_tokens, client, *, schema=None):
    """Send one stateless text request to a fixed provider endpoint without redirects or retries."""
    if provider_id == "openai":
        url = "https://api.openai.com/v1/responses"
        headers = {"Authorization": "Bearer " + key}
        body = {
            "model": model,
            "input": prompt,
            "instructions": instructions,
            "max_output_tokens": max_output_tokens,
            "store": False,
        }
    else:
        url = "https://api.anthropic.com/v1/messages"
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
        body = {
            "model": model,
            "system": instructions,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_output_tokens,
        }
    if schema is not None:
        fmt = {"type": "json_schema", "schema": schema}
        if provider_id == "openai":
            body["text"] = {"format": {**fmt, "name": "source_review", "strict": True}}
            body["reasoning"] = {"effort": "low"}
        else:
            body["output_config"] = {"format": fmt}
    provider = PROVIDER_NAMES[provider_id]
    try:
        response = client.post(url, json=body, headers=headers, follow_redirects=False)
    except httpx.RequestError:
        raise DraftProviderError(
            f"Lost contact with {provider}. Check the provider's usage before starting another paid request."
        ) from None
    if response.status_code in (401, 403):
        raise DraftProviderError(
            f"{provider} rejected the API key or its model access. Check the selected account and model."
        )
    if response.status_code in (402, 429):
        raise DraftProviderError(
            f"{provider} reported a billing or usage limit. Check this account's billing and limits."
        )
    if not response.is_success:
        raise DraftProviderError(
            f"{provider} returned HTTP {response.status_code}. Check its usage before trying again."
        )
    try:
        data = response.json()
        if provider_id == "openai":
            complete = data["status"] == "completed" and not data.get("error")
            messages = [m for m in data["output"] if m["type"] == "message" and m.get("role") == "assistant"]
            complete = complete and not any(
                block["type"] == "refusal" for message in messages for block in message["content"]
            )
            pieces = [text for message in messages for text in _text_blocks(message["content"], "output_text")]
        else:
            complete = data["stop_reason"] in {"end_turn", "stop_sequence"} and data["role"] == "assistant"
            pieces = _text_blocks(data["content"], "text")
        text = "\n\n".join(pieces).strip()
        if not complete or not text or len(text) > MAX_TEXT or key in text:
            raise ValueError()
        provenance = {"provider": provider_id, "model": model, "max_output_tokens": max_output_tokens}
        actual = data.get("model")
        if isinstance(actual, str) and re.fullmatch(r"[a-zA-Z0-9_.-]{1,100}", actual) and key not in actual:
            provenance["returned_model"] = actual
        usage = data.get("usage")
        if isinstance(usage, dict):
            provenance["usage"] = {
                name: usage[name]
                for name in ("input_tokens", "output_tokens", "total_tokens")
                if type(usage.get(name)) is int and usage[name] >= 0
            }
        return text, provenance
    except (ValueError, KeyError, TypeError, AttributeError):
        raise DraftProviderError(
            f"{provider} did not return a complete, usable response. Check the output limit and provider usage before another request."
        ) from None

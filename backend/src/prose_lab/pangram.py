from __future__ import annotations

import math
import re
import threading
import time

import httpx

from .core import normalized

BASE_URL = "https://text.external-api.pangram.com"


class UncertainScan(Exception):
    """The request may have incurred a charge. Never retry its POST automatically."""


class PendingScan(Exception):
    """A persisted remote task can be polled again safely."""

    def __init__(self, message, response=None):
        super().__init__(message)
        self.response = response


def price(word_count: int, selector: str) -> int:
    # Explicit numbered Pangram 4 series only; 'default' has no frozen price mapping.
    if selector != "pangram-4":
        raise ValueError(
            "No verified list-price mapping exists for this model selector. Select a discovered Pangram 4 model."
        )
    return max(1, math.ceil(word_count / 100)) * 5


def reserve_for(cents: int) -> int:
    return (cents * 110 + 99) // 100


class Pangram:
    def __init__(self, key: str, client: httpx.Client | None = None):
        self.key = key
        self.client = client or httpx.Client(
            base_url=BASE_URL, timeout=httpx.Timeout(30, connect=10), follow_redirects=False
        )

    def close(self):
        self.client.close()

    def _headers(self):
        return {"x-api-key": self.key}

    def account(self):
        responses = []
        for endpoint in ("/models", "/balance"):
            try:
                response = self.client.get(endpoint, headers=self._headers())
                response.raise_for_status()
                responses.append(response.json())
            except Exception as exc:
                raise ValueError(
                    "Pangram account verification failed. Check the key, connection, and account status; no paid scan was sent."
                ) from exc
        models = responses[0].get("models")
        if not isinstance(models, list) or not all(isinstance(x, str) for x in models):
            raise ValueError("Pangram returned an unexpected model list; no paid scan was sent.")
        return models, responses[1]

    def submit(self, text: str, selector: str) -> str:
        try:
            response = self.client.post(
                "/task", headers=self._headers(), json={"text": text, "model": selector, "public_dashboard_link": False}
            )
            # Even an HTTP error can be ambiguous; retain reservation rather than guessing billing.
            response.raise_for_status()
            tid = response.json().get("task_id")
            if not isinstance(tid, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,256}", tid):
                raise ValueError("Missing or invalid task ID")
            return tid
        except Exception as exc:
            raise UncertainScan(
                "Pangram submission has an uncertain outcome. Its reservation is retained; no automatic resubmission will occur. Check your Pangram account before taking another paid action."
            ) from exc

    def poll(self, task_id: str, original: str, cancel: threading.Event, timeout: float = 300) -> dict:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if cancel.is_set():
                raise PendingScan(
                    "Polling stopped. The submitted task may still be charged; its ID and reservation are retained."
                )
            try:
                response = self.client.get("/task/" + task_id, headers=self._headers())
                response.raise_for_status()
                result = response.json()
            except Exception as exc:
                raise PendingScan(
                    "Pangram polling was interrupted. Resume this saved task to make only GET requests; no new paid submission is needed."
                ) from exc
            if not isinstance(result, dict):
                raise PendingScan("Pangram returned an unreadable task result. Its task ID is saved for recovery.")
            if result.get("stage") == "STAGE_FAILED":
                raise PendingScan(
                    "Pangram reported task failure. Its reservation and response remain unresolved; no Human classification was recorded.",
                    result,
                )
            if result.get("stage") == "STAGE_SUCCESS":
                if result.get("prediction_short") not in ("Human", "Mixed", "AI"):
                    raise PendingScan("Pangram returned an unknown classification; no successful scan was recorded.")
                if not isinstance(result.get("version"), str) or not result["version"].strip():
                    raise PendingScan("Pangram omitted its detector version; inspect the saved task in your account.")
                if not isinstance(result.get("text"), str) or normalized(result["text"]) != normalized(original):
                    raise PendingScan(
                        "Pangram returned text that does not match the submitted version. No score was attached to it."
                    )
                for field in ("fraction_ai", "fraction_human", "fraction_ai_assisted"):
                    value = result.get(field)
                    if isinstance(value, bool) or not isinstance(value, (float, int)) or not 0 <= value <= 1:
                        raise PendingScan(
                            "Pangram returned invalid classification fractions; no successful scan was recorded."
                        )
                return result
            cancel.wait(1)
        raise PendingScan(
            "Pangram is still processing. The task ID is saved; resume polling without a new paid submission."
        )

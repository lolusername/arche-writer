#!/usr/bin/env python3
"""Exercise an isolated local service. No credentials or detector requests are used."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import uuid
import zipfile


SOURCE = """# A recovery check that tells us something

A database backup is useful only if we can restore it and check what came back. In this exercise, ticket 1001 should have the status open. A row count tells us how many records exist, but it does not tell us whether this particular field is correct. A restored collection can have the expected number of records while still holding the wrong status for one ticket.

Start by keeping a copy of the current records. Then run the recovery operation and inspect ticket 1001 directly. Compare its status with the expected value in the fixture. Record the result of that comparison, including any mismatch, before making another change. We want a check that can reveal a mistake, rather than a message that declares success simply because the command ran.

## What to record

The notebook should show the count, the selected ticket, and the comparison. Keep the [reference link](https://example.org/recovery-notes) with your explanation. If the expected value is missing, stop and investigate the fixture instead of changing the expected answer to match the output. Run the repair a second time to check that repeating it does not create another change. Explain what you observed in a short paragraph; do not claim that this classroom simulation proves a production system can recover from every failure.

```python
expected_ticket_id = 1001
expected_status = "open"
```
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", type=Path, required=True)
    parser.add_argument("--model-path", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    state = json.loads(args.session.read_text())
    headers = {"X-Prose-Token": state["token"]}
    checks = []

    def request(path, data=None, method=None, extra=None, raw=False):
        hs = dict(headers)
        if isinstance(data, dict):
            data = json.dumps(data).encode()
            hs["Content-Type"] = "application/json"
        hs.update(extra or {})
        with urlopen(
            Request(state["base_url"] + path, data=data, headers=hs, method=method),
            timeout=20,
        ) as response:
            body = response.read()
            return body if raw else json.loads(body)

    def rejected(req, expected):
        try:
            urlopen(req, timeout=10)
        except HTTPError as exc:
            assert exc.code == expected, (exc.code, expected)
        else:
            raise AssertionError("Request should have been rejected")

    rejected(Request(state["base_url"] + "/api/documents"), 401)
    rejected(
        Request(
            state["base_url"] + "/api/documents",
            headers={**headers, "Origin": "https://example.org"},
        ),
        403,
    )
    checks.append("loopback API rejects unauthenticated and foreign-origin access")
    assert request("/api/bootstrap")["pangram"]["configured"] is False

    boundary = "arche-writing-" + uuid.uuid4().hex
    body = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="Recovery notes.md"\r\nContent-Type: text/markdown\r\n\r\n'.encode()
        + SOURCE.encode()
        + f"\r\n--{boundary}--\r\n".encode()
    )
    doc = request(
        "/api/imports",
        body,
        "POST",
        {"Content-Type": "multipart/form-data; boundary=" + boundary},
    )
    original = doc["versions"][0]
    assert request(f"/api/documents/{doc['id']}/original", raw=True) == SOURCE.encode()
    checks.append("Markdown original download is byte-for-byte identical")

    edit = request(
        f"/api/documents/{doc['id']}/versions",
        {
            "html": original["html"]
            + "<script>window.BAD=true</script><p>Review copy.</p>"
        },
        "POST",
    )
    assert "<script" not in edit["html"] and "window.BAD" not in edit["text"]
    refreshed = request(f"/api/documents/{doc['id']}")
    assert refreshed["versions"][0]["text_sha256"] == original["text_sha256"]
    assert len(refreshed["versions"]) == 2 and not edit["scans"]
    checks.append(
        "sanitized edits create new unscanned versions and preserve original hash"
    )

    boot = request("/api/bootstrap")
    settings = boot["settings"] | {
        "model_path": str(Path(args.model_path).resolve()),
        "python_path": "",
        "provider": "mlx",
    }
    boot = request("/api/settings", settings, "PUT")
    assert boot["writer"]["available"], boot["writer"]
    job_request = {
        "document_id": doc["id"],
        "version_id": original["id"],
        "action": "rewrite",
        "scan_original": False,
        "max_attempts": 1,
        "budget_cents": 0,
        "model_selector": "",
        "style": "natural",
        "instructions": "Keep this as a teaching explanation. Do not turn the proposed exercise into a claim that it was already completed.",
        "seed": 41,
    }
    preview = request("/api/jobs/preview", job_request, "POST")
    assert preview["reserve_cents"] == 0 and preview["max_scans"] == 0
    payload = job_request | {
        "preview_id": preview["preview_id"],
        "approved_cents": 0,
        "idempotency_key": uuid.uuid4().hex,
    }
    started = time.monotonic()
    job = request("/api/jobs", payload, "POST")
    assert request("/api/jobs", payload, "POST")["id"] == job["id"]
    last = ""
    while job["status"] in {"queued", "running"} and time.monotonic() - started < 600:
        message = job["phase"] + ": " + job["message"]
        if message != last:
            print(message, flush=True)
            last = message
        time.sleep(1)
        job = request("/api/jobs/" + job["id"])
    assert job["status"] == "completed", job
    assert job["spent_cents"] == job["reserved_cents"] == 0
    assert len(job["result_version_ids"]) == 1
    doc = request("/api/documents/" + doc["id"])
    candidate = next(
        v for v in doc["versions"] if v["id"] == job["result_version_ids"][0]
    )
    assert (
        candidate["text"].strip()
        and candidate["text_sha256"] != original["text_sha256"]
    )
    assert not candidate["scans"]
    assert doc["versions"][0]["text_sha256"] == original["text_sha256"]
    checks.append(
        "actual local model generated a distinct saved candidate with no detector credentials or credits"
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    original_docx = request(
        f"/api/versions/{original['id']}/export?format=docx", raw=True
    )
    with zipfile.ZipFile(io.BytesIO(original_docx)) as archive:
        assert b"https://example.org/recovery-notes" in archive.read(
            "word/_rels/document.xml.rels"
        )
    for fmt in ["txt", "md", "docx"]:
        exported = request(
            f"/api/versions/{candidate['id']}/export?format={fmt}", raw=True
        )
        assert len(exported) > 0
        (args.output.parent / ("candidate." + fmt)).write_bytes(exported)
        if fmt == "docx":
            with zipfile.ZipFile(io.BytesIO(exported)) as archive:
                assert "word/document.xml" in archive.namelist()
                if "https://example.org/recovery-notes" in candidate["text"]:
                    assert b"https://example.org/recovery-notes" in archive.read(
                        "word/_rels/document.xml.rels"
                    )
                else:
                    assert (
                        "https://example.org/recovery-notes"
                        in candidate["quality"]["missing_literals"]
                    )
    checks.append(
        "exports retain available hyperlink targets; missing model content is reported separately"
    )
    report = {
        "checks": checks,
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "document_id": doc["id"],
        "job_id": job["id"],
        "original_sha256": original["text_sha256"],
        "candidate_sha256": candidate["text_sha256"],
        "source_words": original["word_count"],
        "candidate_words": candidate["word_count"],
        "quality": candidate["quality"],
        "provenance": candidate["provenance"],
        "paid_requests": 0,
        "detector_result": "Not scanned",
        "source_bytes_sha256": hashlib.sha256(SOURCE.encode()).hexdigest(),
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(
        json.dumps(
            {
                "checks": len(checks),
                "seconds": report["elapsed_seconds"],
                "quality_blockers": candidate["quality"].get("blockers"),
                "paid_requests": 0,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()

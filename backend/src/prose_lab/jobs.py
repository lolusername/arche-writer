from __future__ import annotations

import hmac
import math
import secrets
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

from .compact_prose import editorial_scope_preserved
from .core import HEMMINGWAY_API, MAX_INPUT_WORDS, JobRequest, compact, digest, quality_check, words
from .documents import plain_generated_text, plain_html
from .editorial_review import review_editorial_candidate
from .feedback import RewritePlan, plan_rewrite, rank
from .fidelity import MeaningDifference, restore_cited_passages, review_candidate
from .frontier import MAX_REVIEW_OUTPUT_TOKENS, REVIEW_MODELS, review_text
from .grounding import max_grounding_calls
from .pangram import Pangram, PendingScan, UncertainScan, price, reserve_for
from .writer import Cancelled, status


class Jobs:
    def __init__(self, store, config, writer, provider_factory=Pangram):
        self.store, self.config, self.writer = store, config, writer
        self.provider_factory = provider_factory
        self.approval_key_salt = secrets.token_bytes(32)
        # Serial inference avoids simultaneous 15GB model loads. API requests remain nonblocking.
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="prose-job")
        self.controls = {}
        self.lock = threading.RLock()

    def shutdown(self):
        with self.lock:
            for event in self.controls.values():
                event.set()
        self.writer.stop()
        self.pool.shutdown(wait=False, cancel_futures=True)

    def _require_scannable(self, version):
        if version.get("quality", {}).get("blockers") or self.store.known_blocked_quality(
            version["document_id"], version["text"]
        ):
            raise ValueError(
                "This exact text has known quality blockers. Fix the draft and save a changed version before paying to scan it; unchanged editor copies retain those blockers."
            )

    def _check_source_scan(self, request, version):
        if request.action == "scan" or (request.action == "rewrite_scan" and request.scan_original):
            self._require_scannable(version)

    def _preview_settings(self, request):
        credentials = {}
        if request.action == "review_scan":
            settings = {}
            key = self.config.secrets.get("review_" + request.review_provider)
            if not key:
                raise ValueError("Connect a key for the selected factual review provider.")
            if request.review_model not in REVIEW_MODELS[request.review_provider]:
                raise ValueError("Choose an available review model from the selected provider.")
            credentials["review_account"] = key
        else:
            settings = self.config.snapshot()
            if request.action in {"rewrite", "rewrite_scan"} and settings["provider"] == "openai_compatible":
                credentials["writer_account"] = self.config.secrets.writer_for(settings["base_url"])
        if request.action in {"scan", "rewrite_scan", "review_scan"}:
            credentials["pangram_account"] = self.config.secrets.get("pangram")
        # Bind approval to the credentials in use without storing keys in the preview.
        for name, key in credentials.items():
            if key:
                settings[name] = hmac.digest(self.approval_key_salt, key.encode(), "sha256").hex()
        return settings

    def _review_preview(self, request, selected):
        settings = self._preview_settings(request)
        original = self.store.working_version(self.store.original_version(request.document_id))
        if max(original["word_count"], selected["word_count"]) > MAX_INPUT_WORDS:
            raise ValueError(
                f"The original and selected draft must each be within {MAX_INPUT_WORDS:,} words for review."
            )
        selector = request.model_selector
        if selector not in self.config.models or not self.config.secrets.get("pangram"):
            raise ValueError("Connect the Pangram account for the selected result.")
        previous = next((s for s in reversed(selected["scans"]) if s["model_selector"] == selector), None)
        if previous is None:
            previous = self.store.cached_scan(selected["text_sha256"], selector)
        if previous is None:
            raise ValueError("Run Check on the plain-text version first, then select its result to review the facts.")
        maximum = max(selected["word_count"] + 100, math.ceil(selected["word_count"] * 1.25))
        cost = price(maximum, selector)
        details = {
            "source_words": selected["word_count"],
            "original_words": original["word_count"],
            "estimated_cents": cost,
            "reserve_cents": reserve_for(cost),
            "max_scans": 1,
            "max_attempts": 1,
            "max_review_calls": 2,
            "max_review_output_tokens_per_call": MAX_REVIEW_OUTPUT_TOKENS,
            "budget_limited": False,
            "cached": False,
            "model_selector": selector,
            "max_candidate_words": maximum,
            "review_provider": request.review_provider,
            "review_model": request.review_model,
            "original_version_id": original["id"],
            "original_sha256": original["text_sha256"],
            "previous_scan_id": previous["id"],
            "previous_label": previous["label"],
            "notes": [
                "Approval sends the original and the selected draft to the chosen reviewer. An edited draft gets a separate verification against the original.",
                "Only changed, verified text is eligible for a Pangram scan. Unchanged text keeps its exact previous result; an available exact-text scan can also be reused.",
                "Providers bill for review separately. Unresolved factual questions are recorded for human review.",
            ],
            "writer_cost_note": f"{request.review_model} is billed to your {request.review_provider} account for up to two requests with up to {MAX_REVIEW_OUTPUT_TOKENS:,} output tokens each. The displayed cent limit applies to Pangram only.",
        }
        details["preview_id"] = self.store.save_preview(
            request.model_dump(exclude_none=True), selected["text_sha256"], settings, details
        )
        return details

    def preview(self, request: JobRequest):
        version = self.store.version(request.version_id)
        if version["document_id"] != request.document_id:
            raise ValueError("The version does not belong to this document.")
        version = self.store.working_version(version)
        normalized_source = version["id"] != request.version_id
        request = request.model_copy(update={"version_id": version["id"]})
        if request.action == "review_scan":
            details = self._review_preview(request, version)
            return {**details, "working_version_id": version["id"], "source_normalized": normalized_source}
        self._check_source_scan(request, version)
        rewriting = request.action != "scan"
        if rewriting and version["word_count"] > MAX_INPUT_WORDS:
            raise ValueError(f"Rewrite at most {MAX_INPUT_WORDS:,} words per job. Split the document into sections.")
        settings = self._preview_settings(request)
        attempts = request.max_attempts if request.action == "rewrite_scan" else 1
        scanning = request.action in {"scan", "rewrite_scan"}
        if scanning:
            if not request.model_selector or request.model_selector not in self.config.models:
                raise ValueError(
                    "Connect a Pangram key and choose a model returned for that account before previewing a scan."
                )
            price(version["word_count"], request.model_selector)
        cached = self.store.cached_scan(version["text_sha256"], request.model_selector) if scanning else None
        baseline = scanning and (request.action == "scan" or request.scan_original)
        expansion = 2 if request.action == "rewrite_scan" else 1.6
        maximum = max(version["word_count"] + 100, math.ceil(version["word_count"] * expansion))
        costs = [price(version["word_count"], request.model_selector)] if baseline and not cached else []
        budget_limited = False
        candidate_checks = 0
        if request.action == "rewrite_scan":
            if cached and cached["label"] == "Human":
                attempts = 0
            else:
                remaining = request.budget_cents - sum(reserve_for(c) for c in costs)
                per_scan = price(maximum, request.model_selector)
                # The estimate rounds up by 100 words. Dropping a small fraction of the
                # draft allowance can sometimes fund an entire additional full-text scan.
                lower_band = (maximum - 1) // 100 * 100
                if lower_band >= max(version["word_count"], math.ceil(maximum * 0.9)):
                    lower_price = price(lower_band, request.model_selector)
                    if min(attempts, remaining // reserve_for(lower_price)) > min(
                        attempts, remaining // reserve_for(per_scan)
                    ):
                        maximum, per_scan = lower_band, lower_price
                # Only ask for a shorter draft if a source-length scan is unaffordable.
                # Keep at least 85% of the source length available to the writer.
                minimum_words = math.ceil(version["word_count"] * 85 / 100)
                if remaining < reserve_for(per_scan):
                    for word_limit in range(lower_band, minimum_words - 1, -100):
                        compact_cost = price(word_limit, request.model_selector)
                        if reserve_for(compact_cost) <= remaining:
                            maximum, per_scan = word_limit, compact_cost
                            break
                affordable = max(0, remaining) // reserve_for(per_scan)
                budget_limited = affordable < attempts
                candidate_checks = min(attempts, affordable)
                # A rejected on-device draft costs nothing and uses no paid scan.
                if settings["provider"] != "mlx" or not candidate_checks:
                    attempts = candidate_checks
                if not candidate_checks and not baseline:
                    raise ValueError(
                        "The spending limit cannot cover one rewrite scan. Increase it to at least "
                        f"${reserve_for(price(minimum_words, request.model_selector)) / 100:.2f} "
                        "to check a complete rewrite of this text."
                    )
                costs.extend([per_scan] * candidate_checks)
        if rewriting and attempts:
            writer_status = status(settings, has_writer_key=bool(self.config.secrets.writer_for(settings["base_url"])))
            if not writer_status["available"]:
                raise ValueError(writer_status["status"])
        review_calls = 2 + max_grounding_calls(maximum) if rewriting and attempts else 0
        details = {
            "working_version_id": version["id"],
            "source_normalized": normalized_source,
            "max_writer_review_calls_per_attempt": review_calls,
            "source_words": version["word_count"],
            "estimated_cents": sum(costs),
            "reserve_cents": sum(reserve_for(c) for c in costs),
            "max_scans": len(costs),
            "max_candidate_checks": candidate_checks,
            "max_attempts": attempts,
            "budget_limited": budget_limited,
            "cached": bool(cached and (baseline or (request.action == "rewrite_scan" and cached["label"] == "Human"))),
            "model_selector": request.model_selector,
            "max_candidate_words": maximum,
            "notes": [
                "No paid request has been sent.",
                "Pangram 4 scans are previewed at $0.05 per started 100 words with a 10% reserve. The spending limit determines how many complete drafts can be checked. Actual provider billing may differ.",
                "Cached results are historical exact-text results; their original detector version remains visible.",
                "Raw candidates are retained. Missing literals, truncation, oversize, or major shortening blocks paid scoring. These checks do not establish factual equivalence.",
                "A Human result is a detector classification, not proof of authorship; success is not guaranteed.",
            ],
            "writer_cost_note": "Local MLX generation uses this computer with no writing API fee."
            if settings["provider"] == "mlx"
            else (
                f"The online writer can charge for each section it rewrites and up to {review_calls} source comparisons "
                "per writing attempt. The Pangram budget covers detector scans only."
            ),
        }
        if request.action == "rewrite_scan" and attempts and maximum < version["word_count"]:
            details["notes"].append(
                f"To fit this budget, the writer will revise the whole passage in at most {maximum:,} words. "
                "A longer draft will be saved without sending it to Pangram."
            )
        details["preview_id"] = self.store.save_preview(
            request.model_dump(exclude_none=True), version["text_sha256"], settings, details
        )
        return details

    def start(self, request):
        with self.lock:
            return self._start(request)

    def _start(self, request):
        replay = self.store.replay(request.idempotency_key, digest(compact(request.model_dump(exclude_none=True))))
        if replay:
            return replay
        base = JobRequest(
            **{k: v for k, v in request.model_dump(exclude_none=True).items() if k in JobRequest.model_fields}
        )
        preview = self.store.preview(request.preview_id)
        selected = self.store.version(base.version_id)
        if selected["document_id"] != base.document_id:
            raise ValueError("The version does not belong to this document.")
        version = self.store.working_version(selected)
        base = base.model_copy(update={"version_id": version["id"]})
        self._check_source_scan(base, version)
        expected_settings = self._preview_settings(base)
        if (
            preview["request"] != base.model_dump(exclude_none=True)
            or preview["source_hash"] != version["text_sha256"]
            or preview["settings"] != expected_settings
        ):
            raise ValueError(
                "The document, settings, connected account, or request changed. Create and approve a fresh preview."
            )
        if (datetime.now(UTC) - datetime.fromisoformat(preview["created_at"])).total_seconds() > 1800:
            raise ValueError("This preview expired after 30 minutes. Create and approve a fresh preview.")
        writer_settings = preview["settings"]
        if (
            base.action in {"rewrite", "rewrite_scan"}
            and preview["details"]["max_attempts"]
            and writer_settings["provider"] == "openai_compatible"
            and writer_settings["base_url"] == HEMMINGWAY_API
            and not self.config.secrets.writer_for(HEMMINGWAY_API)
        ):
            raise ValueError("Enter your Hemmingway API key before starting a rewrite.")
        need = preview["details"]["reserve_cents"]
        if request.approved_cents < need or base.budget_cents < need:
            raise ValueError(f"This preview requires a full reservation of {need} cents. No request was submitted.")
        if need and not self.config.secrets.get("pangram"):
            raise ValueError("Connect your Pangram key before running the approved scans.")
        job, new = self.store.create_job(
            base.model_dump(exclude_none=True),
            request.idempotency_key,
            digest(compact(request.model_dump(exclude_none=True))),
            request.preview_id,
        )
        if new:
            event = threading.Event()
            self.controls[job["id"]] = event
            self.pool.submit(self._run, job["id"], base, preview, min(request.approved_cents, base.budget_cents), event)
        return job

    def cancel(self, jid):
        with self.lock:
            job = self.store.job(jid)
            if job["status"] not in {"queued", "running"}:
                return job
            control = self.controls.get(jid)
            if control is not None:
                control.set()
            return self.store.update_job(
                jid,
                status="cancelled",
                phase="cancelled",
                message="Cancellation requested. A Pangram submission already in progress may still be charged; its reservation is retained.",
            )

    def _scan(self, jid, version, selector, cap, event):
        self._require_scannable(version)
        cached = self.store.cached_scan(version["text_sha256"], selector)
        if cached:
            return self.store.add_scan(version, selector, cached["raw_response"], 0, True)
        if event.is_set():
            raise Cancelled("Stopped before scan submission.")
        estimated = price(version["word_count"], selector)
        provider = self.provider_factory(self.config.secrets.get("pangram"))
        try:
            # Prepare the client first. Under the same lock as Stop, commit to a
            # submission only if the job is still active. Network I/O stays outside.
            with self.lock:
                if event.is_set():
                    raise Cancelled("Stopped before scan submission.")
                sid = self.store.reserve(jid, version, selector, estimated, reserve_for(estimated), cap)
                if sid is None:
                    cached = self.store.cached_scan(version["text_sha256"], selector)
                    return self.store.add_scan(version, selector, cached["raw_response"], 0, True)
                self.store.update_job(
                    jid,
                    phase="scanning",
                    message=f"Reserved {reserve_for(estimated)} cents before submitting the exact saved version.",
                )
            tid = provider.submit(version["text"], selector)
            self.store.submission(sid, task_id=tid, state="queued")
            self.store.update_job(
                jid, message="Pangram task ID saved. Waiting for its result; subsequent recovery uses GET only."
            )
            result = provider.poll(tid, version["text"], event)
            self.store.complete_submission(sid, result)
            return self.store.cached_scan(version["text_sha256"], selector)
        except UncertainScan:
            self.store.submission(sid, state="uncertain")
            raise
        except PendingScan as exc:
            if exc.response:
                self.store.submission(sid, raw_response=exc.response)
            raise
        finally:
            provider.close()

    def _run_review(self, jid, request, selected, details, cap, event):
        original = self.store.version(details["original_version_id"])
        previous = self.store.scan_by_id(details["previous_scan_id"])
        if original["text_sha256"] != details["original_sha256"] or previous["text_sha256"] != selected["text_sha256"]:
            raise ValueError("The saved original or previous Pangram receipt no longer matches the selected draft.")
        if previous["version_id"] != selected["id"]:
            previous = self.store.add_scan(selected, request.model_selector, previous["raw_response"], 0, True)
        metadata = {
            "status": "reviewing",
            "provider": request.review_provider,
            "model": request.review_model,
            "original_version_id": original["id"],
            "original_sha256": original["text_sha256"],
            "source_version_id": selected["id"],
            "selected_sha256": selected["text_sha256"],
            "previous_label": previous["label"],
            "previous_scan_id": previous["id"],
            "calls": [],
        }

        def progress(update):
            if "receipt" in update:
                metadata["calls"].append(update["receipt"])
            self.store.update_job(
                jid, phase=update.get("phase", "frontier_review"), message=update["message"], frontier_review=metadata
            )

        self.store.update_job(
            jid,
            attempt=1,
            phase="frontier_review",
            frontier_review=metadata,
            best_version_id=selected["id"],
            message="Reviewing the selected text against the original with the chosen provider.",
        )
        if event.is_set():
            raise Cancelled("Stopped before sending the factual review.")
        try:
            response = review_text(
                provider=request.review_provider,
                model=request.review_model,
                key=self.config.secrets.get("review_" + request.review_provider),
                source=original["text"],
                draft=selected["text"],
                cancel=event,
                progress=progress,
            )
        except (ValueError, Cancelled):
            self.store.update_job(jid, frontier_review={**metadata, "status": "incomplete"})
            raise
        text = response["text"]
        changed = text != selected["text"]
        metadata.update(
            edits=response["edits"],
            issues=response["issues"],
            calls=response["calls"],
            verified=response["verified"],
            changed=changed,
            reviewed_sha256=digest(text),
        )
        quality = quality_check(original["text"], text, "stop", details["max_candidate_words"])
        blocked = quality.get("blockers") or []
        needs_attention = bool(blocked or response["issues"] or not response["verified"])
        metadata["provider_verified"] = response["verified"]
        metadata["verified"] = not needs_attention
        metadata["status"] = "needs_attention" if needs_attention else "reviewed"
        metadata["quality_blockers"] = blocked
        reviewed = selected
        if changed:
            if needs_attention:
                quality["warnings"].append(
                    "The frontier review needs attention; this run will leave the correction unscanned."
                )
            provenance = {
                "strategy": "frontier_review",
                "text_format": "plain",
                "source_sha256": original["text_sha256"],
                "parent_sha256": selected["text_sha256"],
                "frontier_review": metadata,
            }
            reviewed = self.store.add_version(
                request.document_id,
                "rewrite",
                selected["id"],
                plain_html(text, selected["html"]),
                text,
                provenance,
                quality,
            )
        self.store.update_job(
            jid,
            reviewed_version_id=reviewed["id"],
            frontier_review=metadata,
            result_version_ids=[reviewed["id"]] if changed else [],
        )
        if event.is_set():
            raise Cancelled("The factual review was saved. The follow-up scan was cancelled.")
        if needs_attention:
            self.store.update_job(
                jid,
                status="completed",
                phase="completed",
                stop_reason="review_needs_attention",
                message="The factual review found unresolved issues. See the review details. No new Pangram scan was submitted.",
            )
            return
        if not changed:
            metadata.update(status="unchanged", corrected_label=previous["label"], corrected_scan_id=previous["id"])
            self.store.update_job(
                jid,
                status="completed",
                phase="completed",
                stop_reason="review_unchanged",
                frontier_review=metadata,
                message=f"The reviewer proposed no changes. The same text keeps its {previous['label']} Pangram result; no additional scan was needed.",
            )
            return
        scan = self._scan(jid, reviewed, request.model_selector, cap, event)
        self._finish_review_score(jid, reviewed["id"], previous, scan, metadata)

    def _finish_review_score(self, jid, reviewed_id, previous, scan, metadata):
        best = reviewed_id if rank(scan) >= rank(previous) else previous["version_id"]
        metadata = {**metadata, "status": "scored", "corrected_label": scan["label"], "corrected_scan_id": scan["id"]}
        self.store.update_job(
            jid,
            status="completed",
            phase="completed",
            stop_reason="review_scored",
            best_version_id=best,
            reviewed_version_id=reviewed_id,
            frontier_review=metadata,
            message=f"The corrected text received {scan['label']} from Pangram. The earlier version and its {previous['label']} result remain saved.",
        )

    def _run(self, jid, request, preview, cap, event):
        try:
            if event.is_set():
                raise Cancelled("Job cancelled before starting.")
            self.store.update_job(jid, status="running", phase="starting", message="Started the approved workflow.")
            source = self.store.version(request.version_id)
            if request.action == "review_scan":
                self._run_review(jid, request, source, preview["details"], cap, event)
                return
            results = []
            automatic = request.action == "rewrite_scan"
            reference = self.store.working_version(self.store.authored_source(source)) if automatic else source
            best_version, best_scan = source, None
            if request.action == "scan" or (automatic and request.scan_original):
                best_scan = self._scan(jid, source, request.model_selector, cap, event)
            elif automatic:
                best_scan = self.store.cached_scan(source["text_sha256"], request.model_selector)
                if best_scan and best_scan["version_id"] != source["id"]:
                    best_scan = self.store.add_scan(source, request.model_selector, best_scan["raw_response"], 0, True)
            if best_scan:
                self.store.update_job(jid, best_version_id=source["id"])
                if request.action == "scan" or best_scan["label"] == "Human":
                    self.store.update_job(
                        jid,
                        status="completed",
                        phase="completed",
                        stop_reason="human" if best_scan["label"] == "Human" else "checked",
                        message=f"Exact source scan: {best_scan['label']}. The result is saved with the original.",
                    )
                    return

            seen = {source["text_sha256"]}
            attempts = preview["details"]["max_attempts"]
            if not attempts:
                label = best_scan["label"] if best_scan else "unscanned"
                self.store.update_job(
                    jid,
                    status="completed",
                    phase="completed",
                    stop_reason="budget_limit",
                    message=f"The source result is {label}. The approved budget covers no additional rewrite scans.",
                )
                return
            maximum = preview["details"]["max_candidate_words"]
            settings = preview["settings"]
            writer_key = self.config.secrets.writer_for(settings["base_url"])
            remaining_checks = preview["details"].get("max_candidate_checks", attempts)
            trials_from_best = 0
            after_rejection = False
            pending_repair = None
            for attempt in range(1, attempts + 1):
                if event.is_set():
                    raise Cancelled("Job cancelled.")
                repair = pending_repair
                pending_repair = None
                parent = repair[0] if repair else best_version
                plan = RewritePlan("full", request.style, 0, len(parent["text"]))
                seed, instructions = request.seed, request.instructions
                if automatic:
                    plan = plan_rewrite(
                        parent["text"],
                        best_scan,
                        attempt,
                        trials_from_best,
                        after_rejection,
                        local_editorial=settings["provider"] == "mlx" and (attempt > 1 or parent["kind"] != "original"),
                    )
                    instructions = ""
                    if not repair:
                        seed = self.store.next_automatic_seed(request.document_id, source["text_sha256"])
                    if attempt > 1 or plan.editorial_spans:
                        trials_from_best += 1
                if repair:
                    plan = RewritePlan("source_repair", "", 0, len(parent["text"]))
                elif automatic and maximum < source["word_count"]:
                    plan = RewritePlan("concise", "concise", 0, len(parent["text"]))
                    instructions = (
                        f"Fit the complete rewrite within {maximum} words while keeping the claims, "
                        "supporting evidence and qualifications."
                    )
                start, end = plan.start, plan.end
                passage = parent["text"][start:end]
                self.store.update_job(
                    jid,
                    attempt=attempt,
                    phase="generating",
                    message=(
                        f"Editing the passages flagged by Pangram on attempt {attempt}."
                        if plan.editorial_spans
                        else f"Revising a paragraph flagged by Pangram on attempt {attempt}."
                        if plan.strategy == "flagged_paragraph"
                        else f"Restoring cited source passages in the previous draft on attempt {attempt}."
                        if repair
                        else f"Rewriting the full passage on attempt {attempt}."
                    ),
                )

                def progress(update):
                    if update.get("message"):
                        self.store.update_job(jid, message=update["message"])

                if repair:
                    generated = repair[1]
                else:
                    writer_options = {"maximum_words": maximum} if plan.style == "concise" else {}
                    if plan.editorial_spans:
                        writer_options.update(editorial_spans=plan.editorial_spans, reference_text=reference["text"])
                    generated = self.writer.generate(
                        passage, settings, plan.style, instructions, seed, event, progress, writer_key, **writer_options
                    )
                raw_replacement = generated["text"]
                replacement = plain_generated_text(raw_replacement, passage)
                prefix, suffix = parent["text"][:start], parent["text"][end:]
                text = prefix + replacement + suffix
                finish = generated.get("finish_reason")
                quality = quality_check(reference["text"], text, finish, maximum)
                provenance = {
                    **generated.get("provenance", {}),
                    "source_sha256": source["text_sha256"],
                    "parent_sha256": parent["text_sha256"],
                    "text_format": "plain",
                    "attempt": attempt,
                    "finish_reason": finish,
                    "strategy": plan.strategy,
                    "workflow": "feedback-guided candidate search; no weight training",
                }
                if replacement != raw_replacement:
                    provenance["writer_output_before_plain_text"] = raw_replacement
                if automatic and not repair:
                    provenance["automatic_seed"] = seed
                if best_scan:
                    provenance["feedback_scan_id"] = best_scan["id"]
                    provenance["feedback_label"] = best_scan["label"]
                    provenance["feedback_fraction_human"] = best_scan["raw_response"]["fraction_human"]
                if plan.focused:
                    provenance["edited_span"] = {"start": start, "end": end}
                provenance["review_source_sha256"] = reference["text_sha256"]
                next_draft = None
                fundamental_failure = not replacement.strip() or finish != "stop" or words(text) > maximum
                if not fundamental_failure and digest(text) not in seen:
                    if event.is_set():
                        raise Cancelled("Stopped before factual review.")
                    self.store.update_job(
                        jid, phase="reviewing", message="Checking the rewrite against the starting passage."
                    )
                    try:
                        review_args = (self.writer, reference["text"], text, settings, event, progress, writer_key)
                        if plan.editorial_spans:
                            reviewed = review_editorial_candidate(
                                *review_args,
                                parent=parent["text"],
                                approved_spans=plan.editorial_spans,
                                details=provenance,
                            )
                        else:
                            reviewed = review_candidate(*review_args, best_effort=automatic)
                        provenance["raw_candidate"] = text
                        provenance["review"] = reviewed["provenance"]
                        text = reviewed["text"]
                        quality = quality_check(reference["text"], text, reviewed["finish_reason"], maximum)
                        quality["warnings"].extend(reviewed["provenance"].get("warnings", []))
                        quality["blockers"].extend(reviewed.get("blockers", []))
                    except MeaningDifference as exc:
                        provenance["raw_candidate"] = text
                        text = exc.checked_text or text
                        quality = quality_check(reference["text"], text, finish, maximum)
                        quality["blockers"].append(str(exc))
                        provenance["review"] = {"decision": "reject", "findings": exc.findings}
                        if automatic and not plan.focused and not plan.editorial_spans and attempt < attempts:
                            next_draft = restore_cited_passages(reference["text"], text, exc.findings)
                    except ValueError as exc:
                        quality["blockers"].append(str(exc))
                        if plan.editorial_spans:
                            provenance["raw_candidate"] = text
                            provenance["review"] = {"decision": "reject", "reason": str(exc)}
                if plan.focused:
                    boundaries_intact = (
                        text.startswith(prefix) and text.endswith(suffix) and len(text) >= len(prefix) + len(suffix)
                    )
                    if boundaries_intact:
                        reviewed_passage = text[len(prefix) : len(text) - len(suffix)]
                        partial = quality_check(passage, reviewed_passage, finish, maximum)
                        quality["blockers"] = list(dict.fromkeys(quality["blockers"] + partial["blockers"]))
                    else:
                        quality["blockers"].append("The focused revision changed text outside the selected passage.")
                if plan.editorial_spans and text != parent["text"]:
                    edited_spans = provenance.get("edited_spans", [])
                    allowed_spans = [list(span) for span in plan.editorial_spans]
                    if not all(span in allowed_spans for span in edited_spans) or not editorial_scope_preserved(
                        parent["text"], text, edited_spans, provenance.get("paragraph_order", [])
                    ):
                        quality["blockers"].append(
                            "The editorial revision changed text outside the selected paragraphs."
                        )
                if generated.get("provenance", {}).get("preservation_note"):
                    quality["warnings"].append(generated["provenance"]["preservation_note"])
                if automatic and not quality["blockers"]:
                    prior_failure = self.store.known_blocked_quality(request.document_id, text)
                    if prior_failure:
                        quality["blockers"] = prior_failure["blockers"]
                        quality["inherited_from_version"] = prior_failure["inherited_from_version"]
                candidate = self.store.add_version(
                    request.document_id,
                    "rewrite",
                    parent["id"],
                    plain_html(text, parent["html"]),
                    text,
                    provenance,
                    quality,
                )
                if next_draft and digest(next_draft["text"]) not in seen:
                    pending_repair = (candidate, next_draft)
                results.append(candidate["id"])
                self.store.update_job(jid, result_version_ids=results)
                if event.is_set():
                    raise Cancelled("Candidate retained; scoring cancelled.")
                if quality["blockers"]:
                    after_rejection = True
                    self.store.update_job(
                        jid, message="Candidate retained for review; its quality checks blocked a paid scan."
                    )
                elif request.action == "rewrite":
                    self.store.update_job(
                        jid,
                        status="completed",
                        phase="completed",
                        stop_reason="rewrite_saved",
                        message="Rewrite saved. Review the changes alongside the source.",
                    )
                    return
                elif candidate["text_sha256"] in seen:
                    self.store.update_job(jid, message="Skipped the repeated text. No additional scan was submitted.")
                else:
                    scan = self._scan(jid, candidate, request.model_selector, cap, event)
                    if not scan["cached"]:
                        remaining_checks -= 1
                    self.store.update_job(
                        jid, message=f"Attempt {attempt}: Pangram classified the exact candidate as {scan['label']}."
                    )
                    after_rejection = False
                    if best_scan is None or rank(scan) > rank(best_scan):
                        best_version, best_scan = candidate, scan
                        trials_from_best = 0
                        self.store.update_job(jid, best_version_id=candidate["id"])
                    if scan["label"] == "Human":
                        self.store.update_job(
                            jid,
                            status="completed",
                            phase="completed",
                            stop_reason="human",
                            message="Pangram returned Human for the saved candidate. Review it alongside the original.",
                        )
                        return
                    if not remaining_checks:
                        break
                seen.add(candidate["text_sha256"])
            budget_limited = preview["details"].get("budget_limited", False) and remaining_checks == 0
            self.store.update_job(
                jid,
                status="completed",
                phase="completed",
                stop_reason="budget_limit"
                if budget_limited
                else ("quality_blocked" if quality["blockers"] else "attempt_limit"),
                message=(
                    "Completed the checks covered by the approved budget. The best available result and all drafts are saved."
                    if budget_limited
                    else "Reached the attempt limit with a draft that failed preservation checks. It was saved for review and was not sent for a paid scan."
                    if quality["blockers"]
                    else f"Stopped at the limit of {attempts} attempts without a Human result. All candidates and Pangram results are saved."
                ),
            )
        except Cancelled as exc:
            self.store.update_job(jid, status="cancelled", phase="cancelled", message=str(exc))
        except (UncertainScan, PendingScan) as exc:
            self.store.update_job(
                jid, status="uncertain", phase="awaiting_resolution", message=str(exc), error=str(exc)
            )
        except Exception as exc:
            # Never expose transport exceptions, headers, or model provider payloads.
            message = (
                str(exc)
                if isinstance(exc, ValueError)
                else "The workflow failed locally. Saved originals and completed candidates remain available."
            )
            for name in ("pangram", "writer", "review_openai", "review_anthropic"):
                key = self.config.secrets.get(name)
                if key:
                    message = message.replace(key, "[redacted]")
            self.store.update_job(jid, status="failed", phase="failed", message=message, error=message)
        finally:
            self._release_control(jid, event)

    def _release_control(self, jid, event):
        with self.lock:
            if self.controls.get(jid) is event:
                del self.controls[jid]

    def resume(self, jid):
        with self.lock:
            return self._resume_start(jid)

    def _resume_start(self, jid):
        job = self.store.job(jid)
        # An uncertain result is already visible while the preceding worker finishes cleanup.
        if jid in self.controls and job["status"] != "uncertain":
            return job
        pending = self.store.pending(jid)
        if not pending or any(not row["task_id"] for row in pending):
            raise ValueError(
                "No safely resumable task ID exists. An uncertain POST must be resolved in your Pangram account; it will not be resubmitted."
            )
        if not self.config.secrets.get("pangram"):
            raise ValueError("Connect the same Pangram account to resume saved task polling.")
        event = threading.Event()
        self.controls[jid] = event
        self.store.update_job(
            jid,
            status="queued",
            phase="resuming",
            message="Resuming saved task IDs using GET only. No new paid task will be submitted.",
        )
        self.pool.submit(self._resume, jid, pending, event)
        return self.store.job(jid)

    def _resume(self, jid, pending, event):
        provider = self.provider_factory(self.config.secrets.get("pangram"))
        try:
            job = self.store.update_job(jid, status="running", phase="polling")
            best_id = job.get("best_version_id")
            best = None
            if best_id:
                prior = self.store.version(best_id)
                best = self.store.cached_scan(prior["text_sha256"], pending[0]["model_selector"])
            for row in pending:
                version = self.store.version(row["version_id"])
                result = provider.poll(row["task_id"], version["text"], event)
                self.store.complete_submission(row["id"], result)
                if job["action"] == "review_scan":
                    metadata = job["frontier_review"]
                    previous = self.store.scan_by_id(metadata["previous_scan_id"])
                    scan = self.store.cached_scan(version["text_sha256"], row["model_selector"])
                    self._finish_review_score(jid, version["id"], previous, scan, metadata)
                    return
                recovered = {"label": result["prediction_short"], "raw_response": result}
                if best is None or rank(recovered) > rank(best):
                    best_id, best = version["id"], recovered
                    self.store.update_job(jid, best_version_id=best_id)
            human = best["label"] == "Human"
            self.store.update_job(
                jid,
                status="completed",
                phase="completed",
                stop_reason="human" if human else "scan_recovered",
                message=(
                    "Pangram returned Human for the saved text. Its result was recovered using the existing task ID."
                    if human
                    else "Recovered the saved Pangram result and kept the best scored version. Recovery used the existing task ID and ended the job."
                ),
            )
        except Exception:
            self.store.update_job(
                jid,
                status="uncertain",
                phase="awaiting_resolution",
                message="Saved tasks remain unresolved. Their IDs and reservations are retained; no paid POST was repeated.",
            )
        finally:
            provider.close()
            self._release_control(jid, event)

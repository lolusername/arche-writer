from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from pathlib import Path

from .core import compact, digest, now, words
from .documents import markdown_document


PENDING_SCAN_STATES = ("queued", "polling", "uncertain")


class DraftRequestConflict(Exception):
    pass


class Store:
    def __init__(self, directory: Path):
        self.directory = directory
        self.path = directory / "prose-lab.sqlite"
        self.files = directory / "originals"
        self.files.mkdir(mode=0o700, exist_ok=True)
        self._lock = threading.RLock()
        with self.connect() as db:
            db.executescript("""
              PRAGMA journal_mode=WAL;
              CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY,title TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL,filename TEXT,original_path TEXT,warnings TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS versions(id TEXT PRIMARY KEY,document_id TEXT NOT NULL REFERENCES documents(id),kind TEXT NOT NULL,parent_id TEXT,html TEXT NOT NULL,text TEXT NOT NULL,text_sha256 TEXT NOT NULL,word_count INTEGER NOT NULL,created_at TEXT NOT NULL,provenance TEXT NOT NULL,quality TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS scans(id TEXT PRIMARY KEY,version_id TEXT NOT NULL REFERENCES versions(id),text_sha256 TEXT NOT NULL,model_selector TEXT NOT NULL,provider_version TEXT,label TEXT NOT NULL,ai_fraction REAL,word_count INTEGER NOT NULL,estimated_cents INTEGER NOT NULL,cached INTEGER NOT NULL,created_at TEXT NOT NULL,raw_response TEXT NOT NULL);
              CREATE INDEX IF NOT EXISTS scan_cache ON scans(text_sha256,model_selector);
              CREATE TABLE IF NOT EXISTS draft_requests(id TEXT PRIMARY KEY, request_hash TEXT NOT NULL, document_id TEXT REFERENCES documents(id), state TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS previews(id TEXT PRIMARY KEY,request_json TEXT NOT NULL,source_hash TEXT NOT NULL,settings_json TEXT NOT NULL,details TEXT NOT NULL,created_at TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS approvals(preview_id TEXT PRIMARY KEY,job_id TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,idempotency_key TEXT UNIQUE NOT NULL,request_hash TEXT NOT NULL,data TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS submissions(id TEXT PRIMARY KEY,job_id TEXT NOT NULL,version_id TEXT NOT NULL,text_sha256 TEXT NOT NULL,model_selector TEXT NOT NULL,reserved_cents INTEGER NOT NULL,estimated_cents INTEGER NOT NULL,task_id TEXT,state TEXT NOT NULL,created_at TEXT NOT NULL);
              CREATE UNIQUE INDEX IF NOT EXISTS active_submission ON submissions(text_sha256,model_selector) WHERE state IN ('submitting','queued','polling','uncertain');
            """)
            if "raw_response" not in [r[1] for r in db.execute("PRAGMA table_info(submissions)")]:
                db.execute("ALTER TABLE submissions ADD COLUMN raw_response TEXT")
        self.path.chmod(0o600)
        self.reconcile()

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def reconcile(self):
        with self.connect() as db:
            for row in db.execute("SELECT id,data FROM jobs"):
                data = json.loads(row["data"])
                if data["status"] in {"queued", "running"}:
                    data.update(
                        status="interrupted",
                        phase="interrupted",
                        message="The local service restarted. No scan was resubmitted.",
                        updated_at=now(),
                    )
                    db.execute("UPDATE jobs SET data=? WHERE id=?", (compact(data), row["id"]))
            db.execute("UPDATE submissions SET state='uncertain' WHERE state='submitting'")

    def reserve_draft_request(self, request_id, request_hash):
        with self.connect() as db:
            inserted = db.execute(
                "INSERT INTO draft_requests(id,request_hash,state) VALUES(?,?,'submitted') ON CONFLICT(id) DO NOTHING",
                (request_id, request_hash),
            )
            if inserted.rowcount:
                return None
            row = db.execute("SELECT * FROM draft_requests WHERE id=?", (request_id,)).fetchone()
            if row["request_hash"] != request_hash:
                raise DraftRequestConflict("That request ID was already used for a different draft.")
            if row["document_id"]:
                return row["document_id"]
            raise DraftRequestConflict(
                "This generation was already submitted. Check your documents and provider usage before starting another."
            )

    def close_failed_draft(self, request_id):
        with self.connect() as db:
            db.execute("UPDATE draft_requests SET state='unfulfilled' WHERE id=? AND state='submitted'", (request_id,))

    def create_document(
        self,
        title: str,
        markup: str,
        text: str,
        warnings=None,
        filename=None,
        data=None,
        *,
        provenance=None,
        draft_request_id=None,
    ):
        did, vid, timestamp = uuid.uuid4().hex, uuid.uuid4().hex, now()
        path = None
        if data is not None:
            path = self.files / did
            path.write_bytes(data)
            path.chmod(0o600)
        with self.connect() as db:
            db.execute(
                "INSERT INTO documents VALUES(?,?,?,?,?,?,?)",
                (
                    did,
                    title.strip()[:180] or "Untitled document",
                    timestamp,
                    timestamp,
                    filename,
                    str(path) if path else None,
                    compact(warnings or []),
                ),
            )
            self._insert_version(
                db,
                vid,
                did,
                "original",
                None,
                markup,
                text,
                provenance or ({"original_filename": filename} if filename else {}),
                {"warnings": warnings or [], "missing_literals": []},
            )
            if draft_request_id:
                updated = db.execute(
                    "UPDATE draft_requests SET state='saved', document_id=? WHERE id=? AND state='submitted'",
                    (did, draft_request_id),
                )
                if updated.rowcount != 1:
                    raise DraftRequestConflict("This draft could not be matched to its original generation request.")
        return self.document(did)

    def _insert_version(self, db, vid, did, kind, parent, markup, text, provenance, quality):
        db.execute(
            "INSERT INTO versions VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                vid,
                did,
                kind,
                parent,
                markup,
                text,
                digest(text),
                words(text),
                now(),
                compact(provenance),
                compact(quality),
            ),
        )
        db.execute("UPDATE documents SET updated_at=? WHERE id=?", (now(), did))

    def add_version(self, did, kind, parent, markup, text, provenance=None, quality=None):
        if kind == "edit" and not quality:
            quality = self.known_blocked_quality(did, text)
        vid = uuid.uuid4().hex
        with self.connect() as db:
            if not db.execute("SELECT 1 FROM documents WHERE id=?", (did,)).fetchone():
                raise KeyError("Unknown document")
            self._insert_version(
                db,
                vid,
                did,
                kind,
                parent,
                markup,
                text,
                provenance or {},
                quality or {"warnings": [], "missing_literals": []},
            )
        return self.version(vid)

    def working_version(self, version):
        """Keep historical submissions immutable and reuse the same clean child on concurrent previews."""
        if version["provenance"].get("text_format") == "plain":
            return version
        markup, text = markdown_document(version["text"])
        if text == version["text"]:
            return version
        fingerprint = digest(text)
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM versions WHERE parent_id=? AND kind='plain' AND text_sha256=?",
                (version["id"], fingerprint),
            ).fetchone()
            if row is None:
                vid = uuid.uuid4().hex
                self._insert_version(
                    db,
                    vid,
                    version["document_id"],
                    "plain",
                    version["id"],
                    markup,
                    text,
                    {"strategy": "remove_markdown", "text_format": "plain", "parent_sha256": version["text_sha256"]},
                    version["quality"],
                )
                row = db.execute("SELECT * FROM versions WHERE id=?", (vid,)).fetchone()
            return self._version(row, db)

    def known_blocked_quality(self, document_id, text):
        """An unchanged copy cannot discard a previously observed quality failure."""
        with self.connect() as db:
            for row in db.execute(
                "SELECT id,quality FROM versions WHERE document_id=? AND text_sha256=? ORDER BY created_at DESC",
                (document_id, digest(text)),
            ):
                quality = json.loads(row["quality"])
                if quality.get("blockers"):
                    quality["inherited_from_version"] = row["id"]
                    return quality
        return None

    def _version(self, row, db):
        data = dict(row)
        for key in ("provenance", "quality"):
            data[key] = json.loads(data[key])
        data["scans"] = [
            self._scan(r)
            for r in db.execute("SELECT * FROM scans WHERE version_id=? ORDER BY created_at", (data["id"],))
        ]
        return data

    def version(self, vid):
        with self.connect() as db:
            row = db.execute("SELECT * FROM versions WHERE id=?", (vid,)).fetchone()
            if row is None:
                raise KeyError("Unknown version")
            return self._version(row, db)

    def document(self, did):
        with self.connect() as db:
            row = db.execute("SELECT * FROM documents WHERE id=?", (did,)).fetchone()
            if row is None:
                raise KeyError("Unknown document")
            data = dict(row)
            data["warnings"] = json.loads(data["warnings"])
            data["original_filename"] = data.pop("filename")
            data.pop("original_path")
            data["original_download_url"] = f"/api/documents/{did}/original"
            data["versions"] = [
                self._version(r, db)
                for r in db.execute("SELECT * FROM versions WHERE document_id=? ORDER BY created_at", (did,))
            ]
            return data

    def authored_source(self, version):
        """Compare automatic revisions with the most recent user-authored version on this branch."""
        if version["kind"] in {"original", "edit"}:
            return version
        with self.connect() as db:
            row = db.execute(
                """WITH RECURSIVE ancestors(id, parent_id, kind) AS (
                    SELECT id, parent_id, kind FROM versions WHERE id = ?
                    UNION
                    SELECT v.id, v.parent_id, v.kind FROM versions v JOIN ancestors a ON v.id = a.parent_id
                    WHERE a.kind NOT IN ('original', 'edit') AND v.document_id = ?
                )
                SELECT v.* FROM ancestors a JOIN versions v ON v.id = a.id
                WHERE a.kind IN ('original', 'edit') LIMIT 1""",
                (version["id"], version["document_id"]),
            ).fetchone()
            return self._version(row, db) if row is not None else version

    def original_version(self, did):
        with self.connect() as db:
            row = db.execute(
                "SELECT * FROM versions WHERE document_id=? AND kind='original' ORDER BY created_at LIMIT 1", (did,)
            ).fetchone()
            if row is None:
                raise KeyError("Unknown original version")
            return self._version(row, db)

    def original(self, did):
        with self.connect() as db:
            row = db.execute("SELECT original_path,filename FROM documents WHERE id=?", (did,)).fetchone()
            if row is None:
                raise KeyError("Unknown document")
            if row["original_path"]:
                # The recorded absolute path may predate a profile move. The
                # file is always named for the document in this profile.
                return (self.files / did).read_bytes(), row["filename"] or "original.txt"
            text = db.execute("SELECT text FROM versions WHERE document_id=? AND kind='original'", (did,)).fetchone()[0]
            return text.encode(), "original.txt"

    def documents(self):
        with self.connect() as db:
            return [
                dict(r)
                for r in db.execute("""SELECT d.id,d.title,d.created_at,d.updated_at,COUNT(v.id) AS version_count,
              (SELECT word_count FROM versions WHERE document_id=d.id ORDER BY created_at DESC LIMIT 1) AS word_count
              FROM documents d JOIN versions v ON v.document_id=d.id GROUP BY d.id ORDER BY d.updated_at DESC""")
            ]

    def _scan(self, row):
        data = dict(row)
        data["raw_response"] = json.loads(data["raw_response"])
        data["cached"] = bool(data["cached"])
        return data

    def scan_by_id(self, scan_id):
        with self.connect() as db:
            row = db.execute("SELECT * FROM scans WHERE id=?", (scan_id,)).fetchone()
            if not row:
                raise KeyError("Unknown Pangram result")
            return self._scan(row)

    def next_automatic_seed(self, did, source_hash):
        # Generation is serialized by the job worker. Manual edits, repairs and
        # drafts from before this seed sequence have no automatic_seed field.
        with self.connect() as db:
            last = db.execute(
                """SELECT MAX(json_extract(provenance, '$.automatic_seed')) FROM versions
                   WHERE document_id=? AND kind='rewrite'
                     AND json_extract(provenance, '$.source_sha256')=?
                     AND json_type(provenance, '$.automatic_seed')='integer'""",
                (did, source_hash),
            ).fetchone()[0]
        return 418 if last is None else last + 1

    def cached_scan(self, text_hash, selector):
        with self.connect() as db:
            row = db.execute(
                "SELECT * FROM scans WHERE text_sha256=? AND model_selector=? ORDER BY created_at DESC LIMIT 1",
                (text_hash, selector),
            ).fetchone()
            return self._scan(row) if row else None

    def add_scan(self, version, selector, result, cost, cached=False):
        sid = uuid.uuid4().hex
        with self.connect() as db:
            db.execute(
                "INSERT INTO scans VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    sid,
                    version["id"],
                    version["text_sha256"],
                    selector,
                    str(result.get("version", "")),
                    result["prediction_short"],
                    result.get("fraction_ai"),
                    version["word_count"],
                    cost,
                    int(cached),
                    now(),
                    compact(result),
                ),
            )
            return self._scan(db.execute("SELECT * FROM scans WHERE id=?", (sid,)).fetchone())

    def save_preview(self, request, source_hash, settings, details):
        pid = digest(
            compact(
                {
                    "request": request,
                    "source_hash": source_hash,
                    "settings": settings,
                    "details": details,
                    "nonce": uuid.uuid4().hex,
                }
            )
        )
        with self.connect() as db:
            db.execute(
                "INSERT OR IGNORE INTO previews VALUES(?,?,?,?,?,?)",
                (pid, compact(request), source_hash, compact(settings), compact(details), now()),
            )
        return pid

    def preview(self, pid):
        with self.connect() as db:
            row = db.execute("SELECT * FROM previews WHERE id=?", (pid,)).fetchone()
            if row is None:
                raise KeyError("Unknown preview. Create a new cost preview.")
            return {
                "id": row["id"],
                "request": json.loads(row["request_json"]),
                "source_hash": row["source_hash"],
                "settings": json.loads(row["settings_json"]),
                "details": json.loads(row["details"]),
                "created_at": row["created_at"],
            }

    def replay(self, idempotency_key, request_hash):
        with self.connect() as db:
            row = db.execute(
                "SELECT request_hash,data FROM jobs WHERE idempotency_key=?", (idempotency_key,)
            ).fetchone()
            if not row:
                return None
            if row["request_hash"] != request_hash:
                raise ValueError("That idempotency key was used for a different request.")
            return json.loads(row["data"])

    def create_job(self, request, idempotency_key, request_hash, preview_id):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT request_hash,data FROM jobs WHERE idempotency_key=?", (idempotency_key,)
            ).fetchone()
            if row:
                if row["request_hash"] != request_hash:
                    raise ValueError("That idempotency key was used for a different request.")
                return json.loads(row["data"]), False
            if db.execute("SELECT 1 FROM approvals WHERE preview_id=?", (preview_id,)).fetchone():
                raise ValueError(
                    "This preview already authorized a job. Open that job instead of approving another submission."
                )
            jid = uuid.uuid4().hex
            t = now()
            value = {
                "id": jid,
                "document_id": request["document_id"],
                "source_version_id": request["version_id"],
                "action": request["action"],
                "status": "queued",
                "phase": "queued",
                "message": "Queued locally.",
                "created_at": t,
                "updated_at": t,
                "attempt": 0,
                "max_attempts": request["max_attempts"],
                "spent_cents": 0,
                "reserved_cents": 0,
                "result_version_ids": [],
                "events": [{"time": t, "message": "Job queued."}],
            }
            db.execute("INSERT INTO jobs VALUES(?,?,?,?)", (jid, idempotency_key, request_hash, compact(value)))
            db.execute("INSERT INTO approvals VALUES(?,?)", (preview_id, jid))
            return value, True

    def job(self, jid):
        with self.connect() as db:
            row = db.execute("SELECT data FROM jobs WHERE id=?", (jid,)).fetchone()
            if row is None:
                raise KeyError("Unknown job")
            data = json.loads(row[0])
            data["pending_scans"] = [
                dict(r)
                for r in db.execute(
                    "SELECT id,task_id,state,reserved_cents,raw_response FROM submissions WHERE job_id=? AND state!='complete'",
                    (jid,),
                )
            ]
            for entry in data["pending_scans"]:
                if entry["raw_response"]:
                    entry["raw_response"] = json.loads(entry["raw_response"])
            self._mark_retrievable(db, [data])
            return data

    @staticmethod
    def _mark_retrievable(db, jobs):
        unresolved = {job["id"]: job for job in jobs if job["status"] in {"uncertain", "interrupted"}}
        if not unresolved:
            return
        for job in unresolved.values():
            job["can_retrieve_result"] = False
        placeholders = ",".join("?" for _ in unresolved)
        # Recovery polls every pending scan. One missing provider task ID prevents recovery.
        for row in db.execute(
            f"SELECT job_id FROM submissions WHERE job_id IN ({placeholders}) AND state IN (?,?,?) "
            "GROUP BY job_id HAVING MIN(COALESCE(task_id, '') != '')",
            (*unresolved, *PENDING_SCAN_STATES),
        ):
            unresolved[row["job_id"]]["can_retrieve_result"] = True

    def jobs(self):
        with self.connect() as db:
            jobs = [json.loads(r[0]) for r in db.execute("SELECT data FROM jobs ORDER BY rowid DESC LIMIT 100")]
            self._mark_retrievable(db, jobs)
            return jobs

    def update_job(self, jid, **updates):
        with self._lock, self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT data FROM jobs WHERE id=?", (jid,)).fetchone()
            if not row:
                raise KeyError("Unknown job")
            data = json.loads(row[0])
            data.update(updates)
            data["updated_at"] = now()
            if "message" in updates:
                data["events"].append({"time": data["updated_at"], "message": updates["message"]})
            db.execute("UPDATE jobs SET data=? WHERE id=?", (compact(data), jid))
            return data

    def reserve(self, jid, version, selector, estimated, reserved, cap):
        with self._lock, self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute(
                "SELECT 1 FROM submissions WHERE text_sha256=? AND model_selector=? AND state IN ('submitting','queued','polling','uncertain')",
                (version["text_sha256"], selector),
            ).fetchone():
                raise ValueError(
                    "This text already has a pending or uncertain paid request. It will not be submitted again."
                )
            if db.execute(
                "SELECT 1 FROM scans WHERE text_sha256=? AND model_selector=?", (version["text_sha256"], selector)
            ).fetchone():
                return None
            job = json.loads(db.execute("SELECT data FROM jobs WHERE id=?", (jid,)).fetchone()[0])
            if job["reserved_cents"] + reserved > cap:
                raise ValueError("The approved scan budget would be exceeded. No scan was submitted.")
            sid = uuid.uuid4().hex
            db.execute(
                "INSERT INTO submissions(id,job_id,version_id,text_sha256,model_selector,reserved_cents,estimated_cents,task_id,state,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (
                    sid,
                    jid,
                    version["id"],
                    version["text_sha256"],
                    selector,
                    reserved,
                    estimated,
                    None,
                    "submitting",
                    now(),
                ),
            )
            job["reserved_cents"] += reserved
            job["updated_at"] = now()
            db.execute("UPDATE jobs SET data=? WHERE id=?", (compact(job), jid))
            return sid

    def submission(self, sid, **updates):
        allowed = {"task_id", "state", "raw_response"}
        if isinstance(updates.get("raw_response"), dict):
            updates["raw_response"] = compact(updates["raw_response"])
        if not updates or not set(updates) <= allowed:
            raise ValueError("Invalid submission update")
        with self.connect() as db:
            db.execute(
                "UPDATE submissions SET " + ",".join(f"{k}=?" for k in updates) + " WHERE id=?",
                (*updates.values(), sid),
            )

    def pending(self, jid):
        with self.connect() as db:
            return [
                dict(r)
                for r in db.execute(
                    "SELECT * FROM submissions WHERE job_id=? AND state IN (?,?,?)", (jid, *PENDING_SCAN_STATES)
                )
            ]

    def complete_submission(self, sid, result):
        with self._lock, self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM submissions WHERE id=?", (sid,)).fetchone()
            if row is None:
                raise KeyError("Unknown submission")
            if row["state"] == "complete":
                return
            version = db.execute("SELECT * FROM versions WHERE id=?", (row["version_id"],)).fetchone()
            scan_id = uuid.uuid4().hex
            db.execute(
                "INSERT INTO scans VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    scan_id,
                    version["id"],
                    version["text_sha256"],
                    row["model_selector"],
                    str(result.get("version", "")),
                    result["prediction_short"],
                    result.get("fraction_ai"),
                    version["word_count"],
                    row["estimated_cents"],
                    0,
                    now(),
                    compact(result),
                ),
            )
            db.execute("UPDATE submissions SET state='complete' WHERE id=?", (sid,))
            job = json.loads(db.execute("SELECT data FROM jobs WHERE id=?", (row["job_id"],)).fetchone()[0])
            job["spent_cents"] += row["estimated_cents"]
            job["updated_at"] = now()
            db.execute("UPDATE jobs SET data=? WHERE id=?", (compact(job), row["job_id"]))

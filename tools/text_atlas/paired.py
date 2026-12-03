# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#   "numpy==2.2.6", "scipy==1.15.3", "scikit-learn==1.6.1", "umap-learn==0.5.7",
#   "numba==0.61.2", "pynndescent==0.5.13", "threadpoolctl==3.6.0",
#   "onnxruntime==1.22.0", "tokenizers==0.21.4"
# ]
# ///
"""Rebuild the semantic maps, paragraph alignments, and paired transport analysis."""

import hashlib
import json
import shutil
import tempfile
import urllib.request
from pathlib import Path

import analyze
import numpy as np
import onnxruntime as ort
from scipy import sparse
from scipy.optimize import linear_sum_assignment, linprog
from scipy.spatial.distance import cdist
from sklearn.feature_extraction.text import TfidfVectorizer
from threadpoolctl import threadpool_limits
from tokenizers import Tokenizer

ROOT = analyze.ROOT
OUT = ROOT / "docs/text-atlas"
MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
ASSETS = {
    "onnx/model.onnx": "6fd5d72fe4589f189f8ebc006442dbb529bb7ce38f8082112682524616046452",
    "tokenizer.json": "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
}
REPEATS = 200
SEED = 971


def model_file(remote):
    """Download immutable public model assets once; inference reads only local files."""
    cache = ROOT / "build" / "text-atlas-model" / REVISION
    cache.mkdir(parents=True, exist_ok=True)
    dest = cache / Path(remote).name
    digest = ASSETS[remote]

    def verify(path):
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest() == digest

    if dest.exists() and verify(dest):
        return dest
    url = f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{remote}"
    with tempfile.NamedTemporaryFile(dir=cache, delete=False) as output:
        partial = Path(output.name)
        try:
            with urllib.request.urlopen(url, timeout=90) as response:
                shutil.copyfileobj(response, output)
            output.flush()
            if not verify(partial):
                raise ValueError(f"Invalid SHA-256 for {remote}")
            partial.replace(dest)
        finally:
            partial.unlink(missing_ok=True)
    return dest


def encode(texts):
    tokenizer = Tokenizer.from_file(str(model_file("tokenizer.json")))
    tokenizer.no_truncation()
    tokenizer.no_padding()
    encodings = tokenizer.encode_batch(texts)
    longest = max(len(entry.ids) for entry in encodings)
    if longest > 256:
        raise ValueError(f"Input exceeds the model's 256 word-piece limit ({longest}).")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    model = ort.InferenceSession(
        str(model_file("onnx/model.onnx")),
        sess_options=options,
        providers=["CPUExecutionProvider"],
    )
    batches = []
    for start in range(0, len(texts), 12):
        group = encodings[start : start + 12]
        width = max(len(item.ids) for item in group)
        ids = np.zeros((len(group), width), dtype=np.int64)
        mask = np.zeros_like(ids)
        for i, item in enumerate(group):
            ids[i, : len(item.ids)] = item.ids
            mask[i, : len(item.ids)] = 1
        inputs = {
            "input_ids": ids,
            "attention_mask": mask,
            "token_type_ids": np.zeros_like(ids),
        }
        tokens = model.run(["last_hidden_state"], inputs)[0]
        pooled = (tokens * mask[:, :, None]).sum(axis=1) / mask.sum(
            axis=1, keepdims=True
        )
        batches.append(pooled / np.linalg.norm(pooled, axis=1, keepdims=True))
    result = np.vstack(batches)
    if result.shape != (len(texts), 384) or not np.allclose(
        np.linalg.norm(result, axis=1), 1
    ):
        raise ValueError("Unexpected model output shape or normalization")
    return result, longest


def exact_transport(left, right):
    """Wasserstein-2 squared for two equally weighted empirical measures."""
    n, m = len(left), len(right)
    costs = cdist(left, right, metric="sqeuclidean")
    rows = sparse.kron(sparse.eye(n), np.ones((1, m)))
    cols = sparse.kron(np.ones((1, n)), sparse.eye(m))
    target = np.r_[np.full(n, 1 / n), np.full(m, 1 / m)]
    solution = linprog(
        costs.ravel(),
        A_eq=sparse.vstack([rows, cols]),
        b_eq=target,
        bounds=(0, None),
        method="highs",
    )
    if not solution.success:
        raise RuntimeError(solution.message)
    plan = solution.x.reshape(n, m)
    if not (
        np.allclose(plan.sum(axis=1), 1 / n) and np.allclose(plan.sum(axis=0), 1 / m)
    ):
        raise ValueError("Transport marginals failed validation")
    return float(solution.fun)


def matched_distance(costs):
    rows, cols = linear_sum_assignment(costs)
    return float(np.sqrt(costs[rows, cols].mean()))


def split_reference(left, right, rng):
    # Draw two disjoint halves per version to keep the within-version reference honest.
    size = min(len(left), len(right)) // 2
    within_a = cdist(left, left, "sqeuclidean")
    within_b = cdist(right, right, "sqeuclidean")
    between = cdist(left, right, "sqeuclidean")
    runs = []
    for _ in range(REPEATS):
        a1, a2 = np.split(rng.choice(len(left), size=2 * size, replace=False), 2)
        b1, b2 = np.split(rng.choice(len(right), size=2 * size, replace=False), 2)
        runs.append(
            [
                matched_distance(within_a[np.ix_(a1, a2)]),
                matched_distance(within_b[np.ix_(b1, b2)]),
                matched_distance(between[np.ix_(a1, b1)]),
            ]
        )
    quantiles = np.quantile(runs, [0.1, 0.5, 0.9], axis=0).T
    return {
        "size": size,
        "draws": REPEATS,
        **dict(
            zip(
                ("original", "rewrite", "between"),
                quantiles.round(6).tolist(),
                strict=True,
            )
        ),
    }


def describe_transport(left, right):
    full = exact_transport(left, right)
    location = float(np.square(left.mean(axis=0) - right.mean(axis=0)).sum())
    centered = exact_transport(left - left.mean(axis=0), right - right.mean(axis=0))
    if not np.isclose(location + centered, full, atol=1e-7):
        raise ValueError("Centered transport identity failed")
    return {
        "w2": np.sqrt(full),
        "totalSquared": full,
        "centerSquared": location,
        "shapeSquared": centered,
        "locationShare": location / full,
        "reference": split_reference(left, right, np.random.default_rng(SEED)),
    }


def cosine(left, right):
    norm = np.linalg.norm(left) * np.linalg.norm(right)
    return float(left @ right / norm) if norm else None


def main():
    atlas = json.loads(
        (OUT / "data.js").read_text().split("=", 1)[1].strip().removesuffix(";")
    )
    documents, sentences = atlas["documents"], atlas["sentences"]
    # Fail on a stale corpus build before combining it with a new semantic result.
    for doc in documents:
        if (
            hashlib.sha256((ROOT / doc["path"]).read_bytes()).hexdigest()
            != doc["sha256"]
        ):
            raise ValueError("Example file changed. Rebuild analyze.py first.")
    paragraphs = [p for doc in documents for p in doc["paragraphTexts"]]
    texts = [s["text"] for s in sentences]
    embeddings, longest = encode(texts + paragraphs)
    semantic = embeddings[: len(texts)]
    with threadpool_limits(limits=1):
        layouts, projections = analyze.project_vectors(semantic)
    fields = atlas["features"]
    raw = np.array([[s["values"][f["key"]] for f in fields] for s in sentences])
    structure = (raw - [f["mean"] for f in fields]) / [f["scale"] for f in fields]
    vectors_by_par = {}
    start = len(texts)
    for doc in documents:
        end = start + len(doc["paragraphTexts"])
        vectors_by_par[doc["id"]] = embeddings[start:end]
        start = end
    topics, changes = {}, []
    for topic, title, _ in analyze.TOPICS:
        left, right = [
            next(d for d in documents if d["id"] == f"{topic}-{v}")
            for v in ("original", "rewrite")
        ]
        a, b = [[s["docId"] == doc["id"] for s in sentences] for doc in (left, right)]
        delta = structure[b].mean(axis=0) - structure[a].mean(axis=0)
        changes.append(delta)
        texts_left, texts_right = left["paragraphTexts"], right["paragraphTexts"]
        lexical = TfidfVectorizer(
            stop_words="english", sublinear_tf=True
        ).fit_transform(texts_left + texts_right)
        cut = len(texts_left)
        topics[topic] = {
            "title": title,
            "originalId": left["id"],
            "rewriteId": right["id"],
            "delta": delta.round(6).tolist(),
            "transport": {
                key: describe_transport(space[a], space[b])
                for key, space in (("structure", structure), ("meaning", semantic))
            },
            "alignment": {
                "meaning": (vectors_by_par[left["id"]] @ vectors_by_par[right["id"]].T)
                .round(6)
                .tolist(),
                "lexical": (lexical[:cut] @ lexical[cut:].T)
                .toarray()
                .round(6)
                .tolist(),
            },
        }
    drop = [
        cosine(np.delete(changes[0], k), np.delete(changes[1], k))
        for k in range(len(fields))
    ]
    out = {
        "semantic": {
            "model": MODEL,
            "revision": REVISION,
            "dimension": semantic.shape[1],
            "maxInputTokens": longest,
            "projections": projections,
            "coords": {
                s["id"]: {
                    key: layout[i].round(6).tolist() for key, layout in layouts.items()
                }
                for i, s in enumerate(sentences)
            },
        },
        "topics": topics,
        "changeCosine": cosine(*changes),
        "leaveOneOutCosine": drop,
    }
    payload = json.dumps(
        out, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    )
    np.savez_compressed(
        OUT / "sentence-vectors.npz",
        sentence_id=[s["id"] for s in sentences],
        feature=[f["key"] for f in fields],
        structure=structure,
        meaning=semantic,
    )
    (OUT / "paired-data.js").write_text(
        "window.ATLAS_PAIR = " + payload + ";\n", encoding="utf-8"
    )
    print(
        f"Encoded {len(texts)} sentences and {len(paragraphs)} paragraphs; longest input {longest} tokens."
    )


if __name__ == "__main__":
    main()

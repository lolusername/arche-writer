# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#   "numpy==2.2.6", "scipy==1.15.3", "scikit-learn==1.6.1", "umap-learn==0.5.7",
#   "numba==0.61.2", "pynndescent==0.5.13", "threadpoolctl==3.6.0",
#   "onnxruntime==1.22.0", "tokenizers==0.21.4"
# ]
# ///
"""Separate a rate change into changes within paragraph groups and changes in their sizes."""

import json

import numpy as np
import pair_shapes as shapes
from paired import OUT


def read_dataset(name):
    value = (OUT / name).read_text().split("=", 1)[1].strip().removesuffix(";")
    return json.loads(value)


def grouped_profile(paragraphs, source_at_rewrite, number):
    totals = np.zeros((number, len(shapes.KEYS)))
    words = np.zeros(number)
    for word_rows, source in zip(paragraphs, source_at_rewrite, strict=True):
        totals[source - 1] += word_rows.sum(axis=0)
        words[source - 1] += len(word_rows)
    if np.any(words == 0):
        raise ValueError(
            "At least one original paragraph has no corresponding rewrite group"
        )
    return words / words.sum(), totals / words[:, None]


def decompose(original, rewrite, assigned):
    n = len(original)
    w0, x0 = grouped_profile(original, range(1, n + 1), n)
    w1, x1 = grouped_profile(rewrite, assigned, n)
    within = (w0 + w1) / 2 @ (x1 - x0)
    composition = (w1 - w0) @ ((x1 + x0) / 2)
    before, after = w0 @ x0, w1 @ x1
    # Verify both the exact decomposition and coverage against the ungrouped text.
    np.testing.assert_allclose(before, np.vstack(original).mean(axis=0), atol=1e-10)
    np.testing.assert_allclose(after, np.vstack(rewrite).mean(axis=0), atol=1e-10)
    np.testing.assert_allclose(within + composition, after - before, atol=1e-10)
    fields = zip(shapes.KEYS, before, after, within, composition, strict=True)
    return {
        k: {"original": a, "rewrite": b, "within": u, "composition": v, "change": b - a}
        for k, a, b, u, v in fields
    }


def main():
    corpus = read_dataset("data.js")
    inputs = {}
    for doc in corpus["documents"]:
        info, _, _, rows = shapes.read_document(doc)
        inputs[doc["id"]] = np.split(rows, np.cumsum(info["paragraphWords"])[:-1])
    results = {}
    for topic, pair in read_dataset("order-topology-data.js")["topics"].items():
        order = pair["order"]
        original, rewrite = [
            inputs[f"{topic}-{suffix}"] for suffix in ("original", "rewrite")
        ]
        output = {}
        for metric in ("meaning", "lexical"):
            match = order[metric]
            mappings = (
                {
                    "best": match["sourceAtRewrite"],
                    "identity": list(range(1, len(original) + 1)),
                }
                if order["kind"] == "permutation"
                else {k: match[k]["sourceAtRewrite"] for k in ("monotone", "free")}
            )
            output[metric] = {
                k: decompose(original, rewrite, arr) for k, arr in mappings.items()
            }
        results[topic] = output
    payload = json.dumps(results, separators=(",", ":"), allow_nan=False)
    (OUT / "paragraph-change-data.js").write_text(
        "window.PARAGRAPH_CHANGE = " + payload + ";\n"
    )
    print("Verified all whole-document rate decompositions.")


if __name__ == "__main__":
    main()

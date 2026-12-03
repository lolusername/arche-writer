# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#   "numpy==2.2.6", "scipy==1.15.3", "scikit-learn==1.6.1", "umap-learn==0.5.7",
#   "numba==0.61.2", "pynndescent==0.5.13", "threadpoolctl==3.6.0",
#   "onnxruntime==1.22.0", "tokenizers==0.21.4"
# ]
# ///
"""Analyze each complete original–rewrite pair independently in normalized reading order."""

import hashlib
import itertools
import json

import analyze
import numpy as np
import paired
from scipy.cluster.hierarchy import linkage
from scipy.optimize import linprog
from scipy.spatial.distance import cdist
from sklearn.decomposition import PCA
from sklearn.manifold import trustworthiness
from threadpoolctl import threadpool_limits
from tokenizers import Tokenizer

RESOLUTIONS = (4, 8, 12)
VERSIONS = ("original", "rewrite")
FEATURES = [
    {
        "key": "unitLength",
        "label": "Length of containing unit",
        "unit": "words",
        "description": "Choose a word uniformly. Count all words in its source sentence, heading, or list introduction, then average those counts.",
    },
    {
        "key": "wordLength",
        "label": "Mean word length",
        "unit": "letters/digits per word",
        "description": "Letters and digits per word. Internal apostrophes, hyphens and periods contribute no characters.",
    },
    {
        "key": "commas",
        "label": "Commas",
        "unit": "per 100 words",
        "description": "Number of commas per 100 words.",
    },
    {
        "key": "internalStops",
        "label": "Colons and semicolons",
        "unit": "per 100 words",
        "description": "Number of colons and semicolons per 100 words.",
    },
    *[f for f in analyze.FEATURES if f["key"] in analyze.LEXICONS],
    {
        "key": "questions",
        "label": "Question marks",
        "unit": "per 100 words",
        "description": "Number of question marks per 100 words.",
    },
]
KEYS = [f["key"] for f in FEATURES]
ROUND = analyze.rounded


def profile(values):
    return dict(zip(KEYS, ROUND(values), strict=True))


def read_document(doc):
    """Preserve punctuation, order, and every word of the cleaned body."""
    raw = (analyze.ROOT / doc["path"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != doc["sha256"]:
        raise ValueError("Source changed. Rebuild analyze.py first.")
    paragraphs = analyze.paragraphs(raw.decode("utf-8"))
    text = "\n\n".join(paragraphs)
    tokens = list(analyze.TOKEN.finditer(text))
    para_words = [len(analyze.TOKEN.findall(p)) for p in paragraphs]
    lengths = [
        size
        for p in paragraphs
        for unit in analyze.sentences_in(p)
        for size in [len(analyze.TOKEN.findall(unit))]
        for _ in range(size)
    ]
    offsets = [0, *[t.start() for t in tokens[1:]], len(text)]
    rows = []
    for i, (match, size) in enumerate(zip(tokens, lengths, strict=True)):
        word = match[0].lower().replace("’", "'")
        span = text[offsets[i] : offsets[i + 1]]
        row = {
            "unitLength": size,
            "wordLength": sum(c.isalnum() for c in word),
            "commas": 100 * span.count(","),
            "internalStops": 100 * (span.count(":") + span.count(";")),
            "questions": 100 * span.count("?"),
        }
        for key, members in analyze.WORD_SETS.items():
            form = word.split("'")[0] if key == "participants" else word
            row[key] = 100 * (form in members)
        rows.append([row[k] for k in KEYS])
    values = np.asarray(rows)
    info = {
        "id": doc["id"],
        "path": doc["path"],
        "words": len(tokens),
        "paragraphs": len(paragraphs),
        "paragraphWords": para_words,
        "profile": profile(values.mean(axis=0)),
    }
    return info, text, offsets, values


def partition(info, text, offsets, values, count):
    edges = [k * info["words"] // count for k in range(count + 1)]
    return [
        {
            "number": k,
            "startWord": a + 1,
            "endWord": b,
            "words": b - a,
            "text": text[offsets[a] : offsets[b]].strip(),
            "values": dict(zip(KEYS, values[a:b].mean(axis=0).tolist(), strict=True)),
        }
        for k, (a, b) in enumerate(itertools.pairwise(edges), start=1)
    ]


def split_for_encoder(text, tokenizer):
    """Keep every word. Long inputs become contiguous chunks with word-mass weights."""
    words = list(analyze.TOKEN.finditer(text))
    if len(tokenizer.encode(text).ids) <= 256:
        return [(text, len(words))]
    if len(words) < 2:
        raise ValueError("A single word exceeds the encoder's token limit.")
    middle = words[len(words) // 2].start()
    return split_for_encoder(text[:middle].strip(), tokenizer) + split_for_encoder(
        text[middle:].strip(), tokenizer
    )


def embed(spans):
    tokenizer = Tokenizer.from_file(str(paired.model_file("tokenizer.json")))
    tokenizer.no_truncation()
    tokenizer.no_padding()
    partitions = {text: split_for_encoder(text, tokenizer) for text in spans}
    pieces = list(
        dict.fromkeys(chunk for groups in partitions.values() for chunk, _ in groups)
    )
    vectors, longest = paired.encode(pieces)
    lookup = dict(zip(pieces, vectors, strict=True))
    out = {}
    for text, groups in partitions.items():
        mean = np.average(
            [lookup[chunk] for chunk, _ in groups],
            axis=0,
            weights=[n for _, n in groups],
        )
        out[text] = (mean / np.linalg.norm(mean), len(groups))
    return out, longest


def maps(vectors):
    n = len(vectors)
    # Fit only the two paths, with parameters scaled to their small node count.
    k = min(3, (n - 1) // 2)
    umap_neighbors = min(8, max(3, n // 3))
    perplexity = max(2, n // 4)
    pca = PCA(n_components=2, svd_solver="full")
    pca_coords = pca.fit_transform(vectors)
    axes = [f"PC{i} ({v:.1%})" for i, v in enumerate(pca.explained_variance_ratio_, 1)]
    layouts = {
        "pca": pca_coords,
        "umap": analyze.projection("umap", vectors, 42, umap_neighbors),
        "tsne": analyze.projection("tsne", vectors, 42, perplexity),
    }
    details = {
        "pca": ("PCA", axes, "Two components, full SVD."),
        "umap": (
            "UMAP",
            ["UMAP 1", "UMAP 2"],
            f"{umap_neighbors} neighbors, minimum distance 0.2, 500 epochs, seed 42.",
        ),
        "tsne": (
            "t-SNE",
            ["t-SNE 1", "t-SNE 2"],
            f"Perplexity {perplexity}, exact t-SNE, random initialization, 1,000 iterations, seed 42.",
        ),
    }

    def nearest(points):
        distances = cdist(points, points)
        np.fill_diagonal(distances, np.inf)
        return np.argsort(distances, axis=1, kind="stable")[:, :k]

    original = nearest(vectors)
    metadata = {}
    for name, coords in layouts.items():
        label, axes, settings = details[name]
        overlap = np.mean(
            [
                len(set(a) & set(b)) / k
                for a, b in zip(original, nearest(coords), strict=True)
            ]
        )
        metadata[name] = {
            "name": label,
            "axes": axes,
            "settings": settings,
            "neighborsScored": k,
            "trustworthiness": float(trustworthiness(vectors, coords, n_neighbors=k)),
            "neighborOverlap": float(overlap),
        }
    metadata["pca"]["explainedVariance"] = ROUND(pca.explained_variance_ratio_)
    return layouts, metadata


def path_shape(vectors, weight):
    center = weight @ vectors
    centered = vectors - center
    distances = cdist(vectors, vectors)
    singular = np.linalg.svd(np.sqrt(weight[:, None]) * centered, compute_uv=False)
    eigenvalues = singular**2
    total = eigenvalues.sum()
    lengths = np.diag(distances, k=1)
    return {
        "profile": ROUND(center),
        "distances": ROUND(distances),
        "spread": float(weight @ distances @ weight / (1 - weight @ weight)),
        "effectiveRank": float(total**2 / (eigenvalues @ eigenvalues))
        if total
        else 0.0,
        "adjacentDistance": float(lengths.mean()),
        "pathLength": float(lengths.sum()),
        "h0Deaths": ROUND(linkage(vectors, method="single")[:, 2]),
    }


def progress_coupling(a, b):
    ends_a, ends_b = np.cumsum(a), np.cumsum(b)
    starts_a, starts_b = np.r_[0, ends_a[:-1]], np.r_[0, ends_b[:-1]]
    plan = np.maximum(
        0, np.minimum(ends_a[:, None], ends_b) - np.maximum(starts_a[:, None], starts_b)
    )
    if not np.allclose(plan.sum(0), b) or not np.allclose(plan.sum(1), a):
        raise ValueError("Incomplete coverage of reading progress.")
    return plan


def comparison(left, right, a, b):
    plan = progress_coupling(a, b)
    costs = cdist(left, right, "sqeuclidean")
    n = len(a)
    constraints = np.vstack(
        [np.kron(np.eye(n), np.ones((1, n))), np.kron(np.ones((1, n)), np.eye(n))]
    )
    optimal = linprog(
        costs.ravel(),
        A_eq=constraints,
        b_eq=np.r_[a, b],
        bounds=(0, None),
        method="highs",
    )
    if not optimal.success:
        raise ValueError(optimal.message)
    p, q = a @ left, b @ right
    center = np.sum((p - q) ** 2)
    aligned = np.sum(plan * costs)
    if optimal.fun + 1e-7 < center or aligned + 1e-7 < optimal.fun:
        raise ValueError("Ordered and unordered distance decomposition failed.")
    # Each nonempty cell in this monotone plan is one interval in the common
    # normalized-progress partition. Compare both distance matrices there.
    i, j = np.where(plan > 1e-12)
    weights = plan[i, j]
    diffs = cdist(left[i], left[i]) - cdist(right[j], right[j])
    return {
        "centerDistance": float(np.sqrt(center)),
        "alignedRms": float(np.sqrt(aligned)),
        "centeredRms": float(np.sqrt(max(0, aligned - center))),
        "recurrenceRms": float(np.sqrt(weights @ (diffs**2) @ weights)),
        "w2": float(np.sqrt(optimal.fun)),
        "centeredW2": float(np.sqrt(max(0, optimal.fun - center))),
        "profileCosine": paired.cosine(p, q) if left.shape[1] == 384 else None,
    }


def analyze_space(vectors, weights):
    left, right = vectors
    layouts, meta = maps(np.vstack(vectors))
    versions = {}
    for idx, (version, v, w) in enumerate(zip(VERSIONS, vectors, weights, strict=True)):
        shape = path_shape(v, w)
        shape["coords"] = {
            k: ROUND(layout[idx * len(v) : (idx + 1) * len(v)])
            for k, layout in layouts.items()
        }
        versions[version] = shape
    return {
        "dimension": left.shape[1],
        "versions": versions,
        "projections": meta,
        "comparison": comparison(left, right, *weights),
        "maxDistance": max(np.max(cdist(v, v)) for v in vectors),
    }


def main():
    atlas = json.loads(
        (paired.OUT / "data.js").read_text().split("=", 1)[1].strip().removesuffix(";")
    )
    docs = {doc["id"]: read_document(doc) for doc in atlas["documents"]}
    spans = set()
    result = {}
    for topic, title, _ in analyze.TOPICS:
        originals = {v: docs[f"{topic}-{v}"] for v in VERSIONS}
        versions = {v: doc[0] for v, doc in originals.items()}
        item = {
            "title": title,
            "originalId": versions["original"]["id"],
            "rewriteId": versions["rewrite"]["id"],
            "versions": versions,
            "resolutions": {},
        }
        for _, text, _, _ in originals.values():
            spans.add(text)
        for count in RESOLUTIONS:
            bins = {v: partition(*doc, count) for v, doc in originals.items()}
            spans.update(b["text"] for chain in bins.values() for b in chain)
            item["resolutions"][str(count)] = {"bins": bins}
        result[topic] = item
    semantic, longest = embed(sorted(spans))
    for topic, item in result.items():
        for v in VERSIONS:
            vector, parts = semantic[docs[f"{topic}-{v}"][1]]
            item["versions"][v]["semanticProfile"] = ROUND(vector)
            item["versions"][v]["semanticParts"] = parts
        item["wholeSemanticCosine"] = float(
            semantic[docs[f"{topic}-original"][1]][0]
            @ semantic[docs[f"{topic}-rewrite"][1]][0]
        )
        for row in item["resolutions"].values():
            blocks = [row["bins"][v] for v in VERSIONS]
            raw = [
                np.array([[b["values"][f] for f in KEYS] for b in bins])
                for bins in blocks
            ]
            weights = [
                np.array([b["words"] for b in bins]) / sum(b["words"] for b in bins)
                for bins in blocks
            ]
            merged = np.vstack(raw)
            pooled = np.concatenate(weights) / 2
            mean = pooled @ merged
            scale = np.sqrt(pooled @ (merged - mean) ** 2)
            active = scale > 1e-12
            row["scaling"] = [
                {"key": f, "mean": float(m), "scale": float(s), "active": bool(use)}
                for f, m, s, use in zip(KEYS, mean, scale, active, strict=True)
            ]
            structural = [(v[:, active] - mean[active]) / scale[active] for v in raw]
            meaning = []
            for bins in blocks:
                chain = []
                for b in bins:
                    vec, b["semanticParts"] = semantic[b["text"]]
                    chain.append(vec)
                    b["values"] = {
                        key: round(value, 6) for key, value in b["values"].items()
                    }
                meaning.append(np.array(chain))
            row["spaces"] = {
                key: analyze_space(vectors, weights)
                for key, vectors in (("structure", structural), ("meaning", meaning))
            }
    method = {
        "unit": "Each topic compares two whole documents. Bins mark successive intervals of reading progress inside each document.",
        "progress": "At B intervals, internal boundaries follow floor(k × body words / B). Each word belongs to exactly one interval. All prose, headings and list introductions are included; linked citations and Markdown controls are removed. Distances and centroids weight bins by their actual share of words.",
        "structure": "For each topic and resolution, structural coordinates use the two documents' equally weighted means and variances across bins (word-mass weights inside each document). Constant features are omitted. Document profiles report raw features without dependence on resolution.",
        "meaning": "Direct all-MiniLM-L6-v2 encodings use each complete progress bin. Overlong inputs split recursively at word boundaries, then pool normalized chunk vectors by word count and normalize. The same procedure yields one semantic profile per whole document, independent of the displayed resolution. Distances use Euclidean chord lengths between unit bin embeddings.",
        "geometry": "The two trajectories use joint maps fitted only to this topic's bins. Times on the path follow word progress. Neighbor diagnostics compare three nearest bins in the input and displayed spaces. The recurrence matrices give full-dimensional Euclidean distances between sections in one document.",
        "metrics": "Spread is the mean distance between two word-mass-weighted bins conditional on different bins. Effective rank is the participation ratio of the weighted centered covariance, bounded by B−1. Path length sums consecutive-bin distances. H0 merge distances use single linkage within each document.",
        "comparison": "Aligned RMS compares corresponding progress in the two full-dimensional paths using the exact overlap of their word-mass intervals. Centered RMS removes each path's weighted mean before comparison. W₂ minimizes movement with the same word weights while ignoring order. Recurrence RMS compares both documents' internal progress-by-progress distance matrices over the same normalized reading coordinates.",
        "resolutions": list(RESOLUTIONS),
        "maxInputTokens": longest,
        "seed": 42,
    }
    output = {"features": FEATURES, "topics": result, "method": method}
    path = paired.OUT / "pair-shapes-data.js"
    path.write_text(
        "window.PAIR_SHAPES = "
        + json.dumps(output, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        + ";\n"
    )
    print(
        f"Wrote {len(result)} document pairs at {RESOLUTIONS} intervals to {path.name}."
    )


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()

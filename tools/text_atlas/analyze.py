# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#   "numpy==2.2.6",
#   "scipy==1.15.3",
#   "scikit-learn==1.6.1",
#   "umap-learn==0.5.7",
#   "numba==0.61.2",
#   "pynndescent==0.5.13",
#   "threadpoolctl==3.6.0",
# ]
# ///
"""Rebuild the static atlas data with uv run --python 3.12 tools/text_atlas/analyze.py."""

import hashlib
import json
import re
from pathlib import Path

import numpy as np
from scipy.cluster.hierarchy import linkage
from scipy.spatial.distance import cdist, pdist
from sklearn.decomposition import PCA
from sklearn.manifold import TSNE, trustworthiness
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from umap import UMAP

ROOT = Path(__file__).resolve().parents[2]
SEED = 42
K = 5
TRIALS = 200
TOPICS = [
    ("sql", "SQL and NoSQL", "sql-and-nosql"),
    ("science", "Secularism, science, and philosophy", "secularism-and-science"),
]
# One word may contain an internal apostrophe or hyphen. Abbreviations such as
# “e.g.” count once. Slashes in compounds such as “key/value” separate words.
TOKEN = re.compile(r"(?:[A-Za-z]\.){2,}|[^\W_]+(?:[-’'][^\W_]+)*", re.UNICODE)
CITATION = re.compile(r"\[[^\]\n]+\]\(https?://[^)\n]+\)")
FIRST_SECOND = (
    "i me my mine myself we us our ours ourselves you your yours yourself yourselves"
)
LEXICONS = {
    "articles": ("Articles", "a an the"),
    "participants": ("First and second person", FIRST_SECOND),
    "coordinators": ("Coordinating words", "and or but nor yet so"),
    "subordinators": (
        "Subordinating words",
        "although because if since though unless until when whereas whether while",
    ),
    "relationWords": ("Common relation words", "at by for from in of on to with"),
}
FEATURES = [
    {
        "key": "words",
        "label": "Sentence length",
        "unit": "words",
        "description": "Number of word tokens in this sentence.",
    },
    {
        "key": "wordLength",
        "label": "Mean word length",
        "unit": "characters per word",
        "description": "Mean number of letters or digits per word. Internal punctuation adds no characters.",
    },
    {
        "key": "commas",
        "label": "Commas",
        "unit": "per 100 words",
        "description": "Comma marks per 100 words in this sentence.",
    },
    {
        "key": "internalStops",
        "label": "Colons and semicolons",
        "unit": "per 100 words",
        "description": "Colon and semicolon marks per 100 words in this sentence.",
    },
    *[
        {
            "key": key,
            "label": label,
            "unit": "per 100 words",
            "description": f"Occurrences per 100 words from this fixed list: {members}. "
            "The matching is lexical and case-insensitive.",
        }
        for key, (label, members) in LEXICONS.items()
    ],
    {
        "key": "question",
        "label": "Question ending",
        "unit": "0 or 1",
        "description": "One for a sentence ending in a question mark, otherwise zero.",
    },
]
WORD_SETS = {key: frozenset(members.split()) for key, (_, members) in LEXICONS.items()}
CLEANING = (
    "Sentence analysis uses the four example files identified by their SHA-256 hashes. "
    "It strips linked citations, Markdown bold markers and line-ending escapes, and removes the "
    "documented stray '(sec' prefix on the philosophy original. Paragraph numbers follow the source. "
    "Sentence boundaries follow terminal punctuation and protect dotted abbreviations such as e.g. "
    "The SQL rewrite contains a standalone heading and a list introduction without sentence-final "
    "punctuation. Both remain in the paragraph text but are excluded from sentence counts and maps. "
    "Word counts use letters/digits with internal apostrophes or hyphens. A dotted abbreviation "
    "counts as one word and a slash separates words."
)


def rounded(values):
    return np.asarray(values, dtype=float).round(6).tolist()


def paragraphs(raw):
    # Only backslashes that escape known markup are removed.
    clean = re.sub(r"\\(?=[.:()\n]|$)", "", raw)
    if clean.startswith("(secSecularism"):
        clean = clean.removeprefix("(sec")
    clean = CITATION.sub("", clean).replace("**", "")
    return [" ".join(p.split()) for p in re.split(r"\n\s*\n", clean) if p.strip()]


def sentences_in(paragraph):
    # These example texts end full sentences in .?! and use e.g. mid-sentence.
    protected = re.sub(
        r"\b(?:[A-Za-z]\.){2,}", lambda m: m[0].replace(".", "\x1f"), paragraph
    )
    # Use an explicit whitespace set. Python treats the placeholder above as whitespace.
    return [s.replace("\x1f", ".") for s in re.split(r"(?<=[.!?]) +", protected)]


def measure(sentence):
    tokens = TOKEN.findall(sentence)
    size = len(tokens)
    words = [token.lower().replace("’", "'") for token in tokens]
    # Count the pronoun in “I'd” or “they’ve” via the token before the apostrophe.
    bases = [word.split("'")[0] for word in words]
    values = {
        "words": size,
        "wordLength": sum(char.isalnum() for token in tokens for char in token) / size,
        "commas": 100 * sentence.count(",") / size,
        "internalStops": 100 * (sentence.count(":") + sentence.count(";")) / size,
        "question": int(sentence.endswith("?")),
    }
    for key, members in WORD_SETS.items():
        compared = bases if key == "participants" else words
        values[key] = 100 * sum(word in members for word in compared) / size
    return values


def read_corpus():
    documents = []
    sentences = []
    for topic, title, stem in TOPICS:
        for version in ("original", "rewrite"):
            path = Path("examples") / f"{stem}-{version}.txt"
            data = (ROOT / path).read_bytes()
            raw = data.decode("utf-8")
            doc_id = f"{topic}-{version}"
            blocks = paragraphs(raw)
            units, excluded = [], []
            for paragraph, block in enumerate(blocks, start=1):
                for text in sentences_in(block):
                    if not re.search(r"[.!?]$", text):
                        excluded.append({"paragraph": paragraph, "text": text})
                        continue
                    values = measure(text)
                    number = len(units) + 1
                    units.append(
                        {
                            "id": f"{doc_id}-{number}",
                            "docId": doc_id,
                            "number": number,
                            "paragraph": paragraph,
                            "text": text,
                            "words": values["words"],
                            "values": values,
                            "coords": {},
                        }
                    )
            lengths = np.array([s["words"] for s in units])
            count = int(lengths.sum())
            doc = {
                "id": doc_id,
                "topic": topic,
                "title": title,
                "version": version,
                "path": path.as_posix(),
                "sha256": hashlib.sha256(data).hexdigest(),
                "rawWhitespaceWords": len(raw.split()),
                "paragraphTexts": blocks,
                "paragraphs": len(blocks),
                "excludedFragments": excluded,
                "allBodyWords": sum(len(TOKEN.findall(s)) for s in blocks),
                "words": count,
                "sentenceCount": len(units),
                "medianWords": float(np.median(lengths)),
                "meanWords": float(lengths.mean()),
                "meanWordLength": sum(
                    s["values"]["wordLength"] * s["words"] for s in units
                )
                / count,
                "questionRate": 100
                * sum(s["values"]["question"] for s in units)
                / len(units),
                "commaRate": 100 * sum(s["text"].count(",") for s in units) / count,
                "metrics": {
                    f["key"]: float(np.mean([s["values"][f["key"]] for s in units]))
                    for f in FEATURES
                },
            }
            documents.append(doc)
            sentences.extend(units)
    return documents, sentences


def neighbors(vectors):
    distances = cdist(vectors, vectors)
    np.fill_diagonal(distances, np.inf)
    return np.argsort(distances, kind="stable", axis=1)[:, :K]


def agreement(left, right):
    return float(
        np.mean(
            [len(set(a).intersection(b)) / K for a, b in zip(left, right, strict=True)]
        )
    )


def projection(method, vectors, seed, parameter):
    if method == "umap":
        return UMAP(
            n_neighbors=parameter,
            n_components=2,
            min_dist=0.2,
            n_epochs=500,
            metric="euclidean",
            random_state=seed,
            n_jobs=1,
        ).fit_transform(vectors)
    return TSNE(
        perplexity=parameter,
        n_components=2,
        init="random",
        max_iter=1000,
        method="exact",
        learning_rate="auto",
        metric="euclidean",
        random_state=seed,
        n_jobs=1,
    ).fit_transform(vectors)


def project_vectors(vectors, feature_keys=None):
    """Project one matrix jointly and return 2D arrays and per-method diagnostics."""
    layouts = {}
    original = neighbors(vectors)
    pca = PCA(n_components=2, svd_solver="full")
    linear = pca.fit_transform(vectors)
    base_parameters = {"umap": 15, "tsne": 20}
    labels = {"pca": "PCA", "umap": "UMAP", "tsne": "t-SNE"}
    descriptions = {
        "pca": "Two components, full SVD.",
        "umap": "15 neighbors, minimum distance 0.2, Euclidean metric, 500 epochs, seed 42.",
        "tsne": "Perplexity 20, exact t-SNE, random initialization, automatic learning rate, 1,000 iterations, seed 42.",
    }
    out = {}
    for key, name in labels.items():
        layout = (
            linear
            if key == "pca"
            else projection(key, vectors, SEED, base_parameters[key])
        )
        axes = [f"{name} 1", f"{name} 2"]
        if key == "pca":
            axes = [
                f"PC{i} ({p:.1%})"
                for i, p in enumerate(pca.explained_variance_ratio_, start=1)
            ]
        layouts[key] = layout
        mapped = neighbors(layout)
        out[key] = {
            "name": name,
            "axes": axes,
            "settings": descriptions[key],
            "trustworthiness": round(
                float(trustworthiness(vectors, layout, n_neighbors=K)), 6
            ),
            "neighborOverlap": round(agreement(original, mapped), 6),
            "sensitivity": [],
        }
        if key == "pca":
            out[key]["explainedVariance"] = rounded(pca.explained_variance_ratio_)
            if feature_keys is not None:
                out[key]["componentWeights"] = {
                    feature: rounded(pca.components_[:, i])
                    for i, feature in enumerate(feature_keys)
                }
            continue
        parameter_name = "neighbors" if key == "umap" else "perplexity"
        smaller, larger = (8, 30) if key == "umap" else (10, 35)
        for seed, parameter in [
            (7, base_parameters[key]),
            (SEED, smaller),
            (SEED, larger),
        ]:
            alternate = projection(key, vectors, seed, parameter)
            changed = neighbors(alternate)
            out[key]["sensitivity"].append(
                {
                    "setting": f"{parameter} {parameter_name}, seed {seed}",
                    "trustworthiness": round(
                        float(trustworthiness(vectors, alternate, n_neighbors=K)), 6
                    ),
                    "neighborOverlap": round(agreement(original, changed), 6),
                    "agreement": round(agreement(mapped, changed), 6),
                }
            )
    return layouts, out


def topology(documents, sentences, vectors):
    rng = np.random.default_rng(SEED)
    smallest = min(d["sentenceCount"] for d in documents)
    deaths = {}
    for doc in documents:
        group = vectors[[s["docId"] == doc["id"] for s in sentences]]
        doc["spread"] = round(float(pdist(group).mean()), 6)
        # The merge heights in single linkage are the finite H0 death times,
        # including any zero-distance merges. One component survives forever.
        trials = []
        for _ in range(TRIALS):
            sample = group[rng.choice(len(group), size=smallest, replace=False)]
            trials.append(linkage(sample, method="single", metric="euclidean")[:, 2])
        deaths[doc["id"]] = trials
    upper_bound = np.ceil(max(np.max(values) for values in deaths.values()) * 10) / 10
    radii = np.linspace(0, upper_bound, 121)
    curves = {}
    for key, samples in deaths.items():
        counts = [
            smallest - np.searchsorted(sample, radii, side="right")
            for sample in samples
        ]
        low, mid, high = np.percentile(counts, [10, 50, 90], axis=0)
        curves[key] = {
            "lower": rounded(low),
            "median": rounded(mid),
            "upper": rounded(high),
        }
    return {
        "sampleSize": smallest,
        "trials": TRIALS,
        "radii": rounded(radii),
        "curves": curves,
        "description": (
            f"Connect sentences within each document at increasing Euclidean distance in pooled "
            f"standardized feature space. Each merge removes one connected component (H0). "
            f"Each of {TRIALS} draws samples {smallest} sentences without replacement per document. "
            f"The lines show the median count, with pointwise 10th to 90th percentile bands. "
            f"The smallest document supplies all its sentences on every draw. Bands describe "
            f"subsampling variation within these fixed texts."
        ),
    }


def main():
    documents, sentences = read_corpus()
    raw = np.array([[s["values"][f["key"]] for f in FEATURES] for s in sentences])
    scaler = StandardScaler()
    vectors = scaler.fit_transform(raw)
    if np.any(scaler.var_ == 0):
        raise ValueError("A structural feature is constant throughout the corpus.")
    features = [
        {**f, "mean": float(scaler.mean_[i]), "scale": float(scaler.scale_[i])}
        for i, f in enumerate(FEATURES)
    ]
    with threadpool_limits(limits=1):
        layouts, maps = project_vectors(vectors, [f["key"] for f in features])
        for key, layout in layouts.items():
            for sentence, coord in zip(sentences, layout, strict=True):
                sentence["coords"][key] = rounded(coord)
        h0 = topology(documents, sentences, vectors)
    full_graph = neighbors(vectors)
    sensitivity = [
        {
            "omitted": feature["key"],
            "agreement": round(
                agreement(full_graph, neighbors(np.delete(vectors, i, axis=1))), 6
            ),
        }
        for i, feature in enumerate(features)
    ]
    atlas = {
        "documents": documents,
        "sentences": sentences,
        "features": features,
        "projections": maps,
        "topology": h0,
        "method": {
            "seed": SEED,
            "neighborsScored": K,
            "cleaning": CLEANING,
            "features": (
                "Ten sentence descriptors are standardized across all observed sentences using the "
                "pooled mean and population standard deviation. Each sentence and standardized feature "
                "has equal fitting weight. Longer documents contribute more observations. Distances use "
                "the Euclidean metric. Fixed word lists measure surface forms without a grammatical parser."
            ),
            "quality": (
                "Trustworthiness penalizes distant original points that appear as neighbors on the map. "
                "Five-neighbor overlap is the fraction of the five nearest sentences in original space "
                "recovered in 2D, averaged across sentences. Alternate fits change one seed or one "
                "neighborhood setting at a time. Their agreement measures five-neighbor retention "
                "between the alternate and displayed maps."
            ),
            "featureSensitivity": sensitivity,
            "featureSensitivityDescription": (
                "Each value compares five-neighbor sets in the original 10D space with the sets "
                "after removing just the named feature. Remaining columns keep their original scaling."
            ),
        },
    }
    path = ROOT / "docs/text-atlas/data.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(
        atlas, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    )
    path.write_text("window.TEXT_ATLAS = " + payload + ";\n", encoding="utf-8")
    print(
        f"Wrote {len(sentences)} sentences across {len(documents)} documents to {path.relative_to(ROOT)}"
    )


if __name__ == "__main__":
    main()

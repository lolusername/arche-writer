# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["gudhi==3.11.0", "numpy==2.2.6", "scipy==1.15.3"]
# ///
"""Compute complete paragraph alignments and Vietoris–Rips H1 for both document pairs."""

import hashlib
import json
from itertools import combinations
from math import comb, factorial, lcm
from pathlib import Path

import gudhi
import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.sparse.csgraph import connected_components

OUT = Path(__file__).resolve().parents[2] / "docs" / "text-atlas"


def read_data(filename):
    raw = (OUT / filename).read_bytes()
    data = json.loads(raw.decode().split("=", 1)[1].strip().removesuffix(";"))
    return data, hashlib.sha256(raw).hexdigest()


def cycles_of(mapping):
    seen, cycles = set(), []
    for start in range(len(mapping)):
        if start in seen:
            continue
        cycle, i = [], start
        while i not in seen:
            seen.add(i)
            cycle.append(i + 1)
            i = int(mapping[i])
        cycles.append(cycle)
    return cycles


def permutation_fit(matrix):
    n = len(matrix)
    rows, perm = linear_sum_assignment(matrix, maximize=True)
    best = float(matrix[rows, perm].mean())
    # Every distinct competitor omits at least one chosen edge. Taking the best of
    # the n constrained optima therefore recovers the exact second-ranked score.
    runners = []
    for i, j in enumerate(perm):
        restricted = matrix.copy()
        restricted[i, j] = -np.inf
        a, b = linear_sum_assignment(restricted, maximize=True)
        runners.append(float(matrix[a, b].mean()))
    runner = max(runners)
    rotations = []
    for shift in range(n):
        score = float(matrix[rows, (rows + shift) % n].mean())
        rotations.append({"shift": shift, "score": score})
    for r in rotations:
        r["rank"] = 1 + sum(other["score"] > r["score"] + 1e-12 for other in rotations)
    top = max(rotations, key=lambda r: r["score"])
    fixed = rotations[0]["score"]
    inverse = np.argsort(perm)
    cycles = cycles_of(perm)
    matches = []
    for j, i in enumerate(inverse):
        score = float(matrix[i, j])
        alt = np.delete(matrix[:, j], i)
        matches.append(
            {
                "original": int(i + 1),
                "rewrite": j + 1,
                "score": score,
                "margin": score - float(alt.max()),
            }
        )
    return {
        "mapping": (perm + 1).tolist(),
        "sourceAtRewrite": (inverse + 1).tolist(),
        "freeSourceAtRewrite": (matrix.argmax(axis=0) + 1).tolist(),
        "cycles": cycles,
        "cycleNotation": "".join("(" + " ".join(map(str, c)) + ")" for c in cycles),
        "groupSize": factorial(n),
        "permutationOrder": lcm(*(len(c) for c in cycles)),
        "fixedScore": fixed,
        "bestScore": best,
        "secondBestScore": runner,
        "margin": best - runner,
        "fixedRotationRank": rotations[0]["rank"],
        "bestRotation": {**top, "gainOverFixed": top["score"] - fixed},
        "rotationScores": rotations,
        "matches": matches,
    }


def expansion_fit(matrix):
    n, m = matrix.shape
    columns = np.arange(m)

    def describe(mapping):
        return {
            "sourceAtRewrite": (mapping + 1).tolist(),
            "counts": np.bincount(mapping, minlength=n).tolist(),
            "score": float(matrix[mapping, columns].mean()),
            "inversions": sum(int(a > b) for a, b in combinations(mapping, 2)),
        }

    nearest = matrix.argmax(axis=0)
    # A nondecreasing surjection from m ordered targets onto n sources is
    # specified by n-1 cuts among the m-1 interior gaps. For SQL this is 120 fits.
    best_score, monotone = -np.inf, None
    for cuts in combinations(range(1, m), n - 1):
        boundaries = (0, *cuts, m)
        mapping = np.repeat(np.arange(n), np.diff(boundaries))
        score = float(matrix[mapping, columns].mean())
        if score > best_score:
            best_score, monotone = score, mapping
    free, ordered = describe(nearest), describe(monotone)
    return {
        "free": free,
        "monotone": ordered,
        "candidateCount": comb(m - 1, n - 1),
        "orderCost": free["score"] - ordered["score"],
        "changedAssignments": int(np.count_nonzero(nearest != monotone)),
        "matches": [
            {
                "original": int(i + 1),
                "rewrite": j + 1,
                "score": float(matrix[i, j]),
                "freeOriginal": int(nearest[j] + 1),
                "freeScore": float(matrix[nearest[j], j]),
            }
            for j, i in enumerate(monotone)
        ],
    }


def verify_betti_one(distances, bars):
    """Cross-check all Betti numbers via graph cycles minus the F₂ triangle-boundary rank."""
    n = len(distances)
    edges = list(combinations(range(n), 2))
    for radius in np.unique(distances):
        present = {edge: i for i, edge in enumerate(edges) if distances[edge] <= radius}
        components = connected_components(
            distances <= radius, directed=False, return_labels=False
        )
        pivots = {}
        for tri in combinations(range(n), 3):
            faces = list(combinations(tri, 2))
            if not all(edge in present for edge in faces):
                continue
            col = sum(1 << present[edge] for edge in faces)
            while col:
                pivot = col.bit_length() - 1
                if pivot not in pivots:
                    pivots[pivot] = col
                    break
                col ^= pivots[pivot]
        expected = len(present) - n + components - len(pivots)
        observed = sum(b <= radius < d for b, d in bars)
        if expected != observed:
            raise ValueError(
                f"H1 mismatch at distance {radius}: {observed} vs {expected}"
            )


def h1_profile(distances, scale):
    if not np.allclose(distances, distances.T) or not np.allclose(
        np.diag(distances), 0
    ):
        raise ValueError("Expected a symmetric, hollow distance matrix")
    filt = gudhi.RipsComplex(distance_matrix=distances.tolist())
    tree = filt.create_simplex_tree(max_dimension=2)
    tree.compute_persistence(homology_coeff_field=2, min_persistence=0.0)
    intervals = tree.persistence_intervals_in_dimension(1)
    if not np.isfinite(intervals).all():
        raise ValueError("A complete finite Rips filtration must kill each H1 class")
    verify_betti_one(distances, intervals)
    bars = []
    for birth, death in sorted(intervals, key=lambda p: (p[0], p[1])):
        length = float(death - birth)
        bars.append(
            {
                "birth": float(birth),
                "death": float(death),
                "persistence": length,
                "normalizedBirth": float(birth / scale),
                "normalizedDeath": float(death / scale),
                "normalizedPersistence": length / scale,
            }
        )
    longest = max((b["persistence"] for b in bars), default=0.0)
    return {
        "bars": bars,
        "longest": longest,
        "normalizedLongest": longest / scale,
        "totalPersistence": sum(b["persistence"] for b in bars),
    }


def main():
    paired, paired_sha = read_data("paired-data.js")
    shapes, shapes_sha = read_data("pair-shapes-data.js")
    topics = {}
    for topic, contents in paired["topics"].items():
        matrices = {
            key: np.asarray(value) for key, value in contents["alignment"].items()
        }
        n, m = matrices["meaning"].shape
        if matrices["lexical"].shape != (n, m):
            raise ValueError("Shape mismatch between paragraph representations")
        exact = n == m
        order = {
            "kind": "permutation" if exact else "expansion",
            "originalCount": n,
            "rewriteCount": m,
        }
        for key, matrix in matrices.items():
            order[key] = permutation_fit(matrix) if exact else expansion_fit(matrix)
        topology = {}
        for resolution, parts in shapes["topics"][topic]["resolutions"].items():
            topology[resolution] = {}
            for name, space in parts["spaces"].items():
                distances = {
                    v: np.asarray(space["versions"][v]["distances"])
                    for v in ("original", "rewrite")
                }
                scale = max(float(d.max()) for d in distances.values())
                if scale <= 0:
                    raise ValueError(
                        "A positive shared diameter is required for normalized persistence"
                    )
                topology[resolution][name] = {
                    "scale": scale,
                    **{
                        version: h1_profile(matrix, scale)
                        for version, matrix in distances.items()
                    },
                }
        topics[topic] = {"order": order, "topology": topology}
    method = {
        "inputs": {"paired-data.js": paired_sha, "pair-shapes-data.js": shapes_sha},
        "paragraphScores": "A score averages paragraph cosine similarities, weighting every rewrite paragraph equally. Semantic values compare MiniLM embeddings of complete paragraphs. Lexical values compare TF–IDF vectors fitted to both versions of that topic. Both analyses use the stored six-decimal matrices.",
        "permutation": "Each original and rewrite paragraph gets exactly one counterpart. A mapping gives the target rewrite positions for successive originals. A shift of +1 sends the last original paragraph to the first rewrite position. The global runner-up is the best assignment after forbidding each optimum edge in turn. A match margin compares its score with the strongest other original for the same rewrite.",
        "expansion": "Every rewritten paragraph gets one source. The free fit selects its nearest source independently. The ordered fit maximizes mean similarity over all nondecreasing surjections, with at least one rewrite for every original and flexible group sizes. All of its monotonicity comes from this constraint. The loss from the free fit measures the cost of imposing it.",
        "unmatched": "These complete fits assign every rewrite paragraph, including headings and short list items. No unmatched category or minimum similarity threshold is used. Associations with low scores can be weak.",
        "topology": "A bin is a vertex. At distance r, edges at most r long and triangles whose three edges exist enter the Vietoris–Rips complex. H1 over F₂ records one-dimensional cycles until they fill. GUDHI reduces the full filtration through triangles. An independent F₂ boundary-rank calculation checks each Betti number at every critical distance. Only finite, positive-length intervals are retained.",
        "scaling": "Intervals use unprojected distances from the stored matrices. Each normalized birth, death and duration divides by the largest within-document diameter of the two versions for that topic, representation and bin count. A zero longest duration means no positive-length H1 bar appeared.",
        "limits": "Persistence ignores the sequence labels of the bins. It can change across representations and bin counts. Paragraph scores, ranks and margins describe these texts and are not significance tests.",
        "sources": {
            "rips": "https://gudhi.inria.fr/python/latest/rips_complex_user.html",
            "assignment": "https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.linear_sum_assignment.html",
        },
    }
    payload = json.dumps(
        {"topics": topics, "method": method},
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    (OUT / "order-topology-data.js").write_text(
        "window.ORDER_TOPOLOGY = " + payload + ";\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()

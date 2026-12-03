# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#   "numpy==2.2.6", "scipy==1.15.3", "scikit-learn==1.6.1", "umap-learn==0.5.7",
#   "numba==0.61.2", "pynndescent==0.5.13", "threadpoolctl==3.6.0",
#   "onnxruntime==1.22.0", "tokenizers==0.21.4"
# ]
# ///
"""Rebuild the word-mass Haar analysis; this script makes no network calls."""

import json
import math

import numpy as np
import pair_shapes

RESOLUTIONS = (4, 8, 16, 32)
KEYS = pair_shapes.KEYS
VERSIONS = pair_shapes.VERSIONS


def rounded(values):
    return np.asarray(values, dtype=np.float64).round(9).tolist()


def bin_means(words, count):
    """Integrate the document step function at exact dyadic positions."""
    n = len(words)
    prefix = np.vstack([np.zeros(words.shape[1]), np.cumsum(words, axis=0)])
    index, numerator = np.divmod(np.arange(count + 1, dtype=np.int64) * n, count)
    partial = words[np.minimum(index, n - 1)] * (numerator / count)[:, None]
    integral = (prefix[index] + partial) / n
    return count * np.diff(integral, axis=0)


def grid_for_pair(a, b, count):
    """Exact integer boundaries for both token grids and the B display bins."""
    na, nb = len(a), len(b)
    denominator = math.lcm(na, nb, count)
    edges = np.unique(
        np.concatenate(
            [
                np.arange(n + 1, dtype=np.int64) * (denominator // n)
                for n in (na, nb, count)
            ]
        )
    )
    start = edges[:-1]
    return (
        np.diff(edges) / denominator,
        a[start // (denominator // na)],
        b[start // (denominator // nb)],
        start // (denominator // count),
    )


def haar(centered):
    """Each coefficient is the L2[0,1] inner product with a unit-norm Haar wavelet."""
    count, dim = centered.shape
    levels = []
    peaks = []
    bins = 2
    while bins <= count:
        children = centered.reshape(bins, count // bins, dim).mean(axis=1)
        # A parent has width 2/bins; its two halves enter with opposite signs.
        coeff = np.sqrt(2 / bins) * (children[::2] - children[1::2]) / 2
        square = np.square(coeff)
        j, f = np.unravel_index(np.argmax(square), square.shape)
        peaks.append(
            {
                "partitions": bins,
                "block": int(j + 1),
                "start": 2 * j / bins,
                "end": 2 * (j + 1) / bins,
                "featureKey": KEYS[f],
                "coefficient": float(coeff[j, f]),
                "energy": float(square[j, f]),
            }
        )
        levels.append(
            {
                "partitions": bins,
                "energy": float(square.sum()),
                "byFeature": rounded(square.sum(axis=0)),
            }
        )
        bins *= 2
    return levels, peaks


def describe(centered_bins, full, weights, indices):
    levels, peaks = haar(centered_bins)
    captured = float(sum(level["energy"] for level in levels))
    total = float(weights @ np.square(full).sum(axis=1))
    remainder = float(weights @ np.square(full - centered_bins[indices]).sum(axis=1))
    if not np.allclose(centered_bins.mean(axis=0), 0, atol=2e-11):
        raise ValueError("The document mean was not fully removed.")
    # Compute each term independently, in coefficient, bin, and full-word space.
    if not np.isclose(
        captured, np.square(centered_bins).sum(axis=1).mean(), atol=1e-10
    ) or not np.isclose(total, captured + remainder, atol=1e-10):
        raise ValueError(
            "Haar energy and the directly integrated sub-bin remainder must satisfy Parseval."
        )
    for peak in peaks:
        peak["share"] = peak["energy"] / captured if captured else 0.0
    broad = sum(level["energy"] for level in levels[:2])
    return {
        "z": rounded(centered_bins),
        "levels": levels,
        "wordEnergy": total,
        "resolvedEnergy": captured,
        "remainderEnergy": remainder,
        "broadEnergy": broad,
        "broadShare": broad / captured if captured else 0.0,
        "peak": max(peaks, key=lambda p: p["energy"]),
        "finePeak": peaks[-1],
    }


def scale_check(a, b, word_scales):
    """Hold bin boundaries, weights, features and metrics fixed; vary only the units."""
    count = 8
    raw, weights = [], []
    for signal in (a, b):
        edges = np.arange(count + 1) * len(signal) // count
        starts = edges[:-1]
        lengths = np.diff(edges)
        raw.append(np.add.reduceat(signal, starts, axis=0) / lengths[:, None])
        weights.append(lengths / len(signal))
    both = np.vstack(raw)
    common_weight = np.concatenate(weights) / 2
    pooled_center = common_weight @ both
    bin_scales = np.sqrt(common_weight @ (both - pooled_center) ** 2)
    schemes = {}
    for key, scales in (("binSD", bin_scales), ("wordSD", word_scales)):
        results = {}
        for name, bins, w in zip(VERSIONS, raw, weights, strict=True):
            # Pairwise distances and deviations from each document mean are translation invariant.
            z = (bins - w @ bins) / np.where(scales > 1e-12, scales, 1.0)
            z[:, scales <= 1e-12] = 0
            dist = np.linalg.norm(z[:, None, :] - z[None, :, :], axis=2)
            weighted_variance = w @ (z**2)
            results[name] = {
                "spread": float(w @ dist @ w / (1 - w @ w)),
                "variance": float(weighted_variance.sum()),
                "byFeature": dict(zip(KEYS, rounded(weighted_variance), strict=True)),
            }
        original, rewrite = (results[name] for name in VERSIONS)
        results["spreadChange"] = rewrite["spread"] - original["spread"]
        results["varianceChange"] = rewrite["variance"] - original["variance"]
        results["featureChanges"] = sorted(
            (
                {"key": f, "delta": rewrite["byFeature"][f] - original["byFeature"][f]}
                for f in KEYS
            ),
            key=lambda entry: abs(entry["delta"]),
            reverse=True,
        )
        schemes[key] = results
    return {
        "bins": count,
        "schemes": schemes,
        "description": "Both schemes use the same eight integer word bins as the trajectory maps, the same ten structural features, and the same word-mass weights. Only the standard deviations change. Bin SD uses pair-pooled bin variation; word SD uses pair-pooled word variation. Spread is the weighted mean pairwise bin distance conditional on distinct bins. Variance sums the weighted squared distances from the document's bin centroid.",
    }


def analyze_pair(a, b):
    means = np.vstack([a.mean(axis=0), b.mean(axis=0)])
    center = means.mean(axis=0)
    variance = (
        np.mean((a - center) ** 2, axis=0) + np.mean((b - center) ** 2, axis=0)
    ) / 2
    scales = np.sqrt(variance)
    active = scales > 1e-12
    denom = np.where(active, scales, 1.0)
    signal_a = (a - means[0]) / denom
    signal_b = (b - means[1]) / denom
    profile_delta = (means[1] - means[0]) / denom
    scale_records = [
        {"key": key, "mean": float(m), "scale": float(s), "active": bool(use)}
        for key, m, s, use in zip(KEYS, center, scales, active, strict=True)
    ]
    resolutions = {}
    for count in RESOLUTIONS:
        weights, full_a, full_b, indices = grid_for_pair(signal_a, signal_b, count)
        az, bz = bin_means(signal_a, count), bin_means(signal_b, count)
        originals = describe(az, full_a, weights, indices)
        rewrites = describe(bz, full_b, weights, indices)
        for out, raw, mean in zip((originals, rewrites), (a, b), means, strict=True):
            out.update({"mean": rounded(mean), "raw": rounded(bin_means(raw, count))})
        difference = describe(bz - az, full_b - full_a, weights, indices)
        difference["meanShift"] = rounded(profile_delta)
        difference["meanShiftEnergy"] = float(profile_delta @ profile_delta)
        total_difference = float(
            weights @ np.square((full_b - full_a) + profile_delta).sum(axis=1)
        )
        difference["totalWordMismatch"] = total_difference
        if not np.isclose(
            total_difference,
            difference["wordEnergy"] + difference["meanShiftEnergy"],
            atol=1e-10,
        ):
            raise ValueError(
                "Overall mismatch failed the mean-shift and centered-difference identity."
            )
        resolutions[str(count)] = {
            "versions": {"original": originals, "rewrite": rewrites},
            "difference": difference,
        }
    return {
        "scaling": scale_records,
        "scaleCheck": scale_check(a, b, scales),
        "resolutions": resolutions,
        "words": {"original": len(a), "rewrite": len(b)},
    }


def main():
    site = pair_shapes.paired.OUT
    atlas = json.loads(
        (site / "data.js").read_text().split("=", 1)[1].strip().removesuffix(";")
    )
    corpus = {d["id"]: pair_shapes.read_document(d)[3] for d in atlas["documents"]}
    topics = {}
    for topic, title, _ in pair_shapes.analyze.TOPICS:
        topics[topic] = analyze_pair(*(corpus[f"{topic}-{v}"] for v in VERSIONS))
        topics[topic]["title"] = title
    method = {
        "signal": "The cleaned body runs from zero to one in word order. Each word occupies 1/N of that interval and carries the ten structural measures. A boundary word contributes to both neighboring bins in proportion to overlap. This produces exactly equal progress mass in every bin and includes the full body.",
        "scale": "Each topic supplies its own fixed mean and population SD for each feature. The two whole documents have equal weight, words within each document are uniform, and the scales are unchanged at all resolutions. Constant coordinates contribute zero. Each document's mean is then removed before comparing ordered variation.",
        "transform": "An orthonormal Haar transform divides the document into halves, quarters, eighths and finer dyadic sections. At each parent interval its coefficient is the left-half mean minus the right-half mean, times half the square root of the parent width. Squared coefficients sum across features and intervals. The broad component comprises half- and quarter-scale contrasts.",
        "energy": "Units are squared standardized feature units integrated over whole-document progress. Resolved energy plus the directly integrated sub-bin remainder equals the full word-level centered energy. Broad share uses resolved energy as denominator. Sparse per-word punctuation and word-list indicators can leave most full-signal energy inside the displayed bins.",
        "difference": "The paired strip subtracts the original's centered trajectory from the rewrite's at matched progress. Its scale energy sums squared differences of the two versions' Haar coefficients. Separately, meanShiftEnergy measures the whole-document profile shift. The sum of meanShiftEnergy, resolved difference energy and unresolved difference energy gives the full aligned word-level mismatch.",
        "peak": "Peak denotes the largest squared coefficient of a single feature at any displayed scale. Fine peak restricts that search to the finest displayed scale. The indicated span is the wavelet's entire parent interval. Its signed coefficient is positive when the first half exceeds the second. Each peak share is relative to resolved energy.",
        "interpretation": "All partitions and derived coefficients describe the same two fixed documents. The comparison assumes shared reading progress; rearranging material moves it to another position. Bin resolution changes which variation is visible. The remainder includes local variation down to individual word positions. Values do not establish differences between authorship populations.",
        "resolutions": list(RESOLUTIONS),
    }
    payload = {"topics": topics, "features": pair_shapes.FEATURES, "method": method}
    path = site / "multiscale-data.js"
    path.write_text(
        "window.MULTISCALE = "
        + json.dumps(
            payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        )
        + ";\n"
    )
    print(
        f"Wrote exact Haar decompositions for {len(topics)} pairs at {RESOLUTIONS} bins."
    )


if __name__ == "__main__":
    main()

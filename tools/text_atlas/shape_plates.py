# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["matplotlib==3.11.2"]
# ///
"""Render paired document trajectories, semantic H1 barcodes and paragraph-order findings."""

from itertools import pairwise

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from figures import (
    INK,
    MUTED,
    PAPER,
    RULE,
    STYLE,
    caption,
    read_dataset,
    rule,
    save,
    setup_axis,
)
from matplotlib.ticker import PercentFormatter

VERSIONS = ("original", "rewrite")
COLORS = {"original": "#176484", "rewrite": "#aa4c29"}
LABELS = {"original": "Original · labeled AI", "rewrite": "Rewrite · labeled Human"}
LEFT, RIGHT = 0.056, 0.546


def draw_paths(fig, pair, space):
    routes = [space["versions"][v]["coords"]["umap"] for v in VERSIONS]
    points = [p for route in routes for p in route]
    x, y = zip(*points, strict=True)
    bounds = [(min(values), max(values)) for values in (x, y)]
    width, height = 0.401, 0.275
    inches = (fig.get_figwidth() * width, fig.get_figheight() * height)
    scale = 1.24 * max(
        (hi - lo) / side for (lo, hi), side in zip(bounds, inches, strict=True)
    )
    limits = [
        ((lo + hi - scale * side) / 2, (lo + hi + scale * side) / 2)
        for (lo, hi), side in zip(bounds, inches, strict=True)
    ]
    axes = [fig.add_axes([start, 0.475, width, height]) for start in (LEFT, RIGHT)]
    for ax, version, route in zip(axes, VERSIONS, routes, strict=True):
        color = COLORS[version]
        ax.set_title(
            f"{LABELS[version]}   ·   {pair['versions'][version]['words']:,} words",
            loc="left",
            color=color,
            fontweight="bold",
            fontsize=11,
            pad=8,
        )
        ax.set(xlim=limits[0], ylim=limits[1], aspect="equal", adjustable="box")
        setup_axis(ax)
        for i, ((x0, y0), (x1, y1)) in enumerate(pairwise(route), start=1):
            alpha = 0.4 + 0.6 * i / (len(route) - 1)
            ax.plot(
                [x0, x1], [y0, y1], c=color, lw=2.0, alpha=alpha, solid_capstyle="round"
            )
        ax.scatter(*route[0], s=34, ec=color, fc=PAPER, lw=1.6, zorder=4)
        ax.annotate(
            "",
            xy=route[-1],
            xytext=route[-2],
            arrowprops={
                "arrowstyle": "-|>",
                "facecolor": color,
                "edgecolor": color,
                "linewidth": 1.8,
                "shrinkA": 0,
                "shrinkB": 0,
                "mutation_scale": 15,
            },
        )
    caption(
        fig,
        LEFT,
        0.427,
        "Both paths share one UMAP fit. The open ring marks the opening and the arrow marks the ending.",
        fontsize=9,
        color=MUTED,
    )


def loop_panel(fig, topology):
    caption(
        fig, LEFT, 0.339, "Loops among sections", fontfamily="DejaVu Serif", fontsize=17
    )
    caption(
        fig,
        LEFT,
        0.298,
        "A bar spans the distances for which a loop exists.",
        fontsize=9.4,
        color=MUTED,
    )
    ax = fig.add_axes([0.122, 0.160, 0.351, 0.102])
    ax.set(
        xlim=(0, 1),
        ylim=(-0.55, 1.55),
        yticks=[1, 0],
        yticklabels=["Original", "Rewrite"],
    )
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1])
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.grid(axis="x", color=RULE, lw=0.65)
    ax.spines["left"].set_visible(False)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, labelsize=8, pad=4)
    for row, version in zip((1, 0), VERSIONS, strict=True):
        bars = topology[version]["bars"]
        for bar in bars:
            ax.plot(
                [bar["normalizedBirth"], bar["normalizedDeath"]],
                [row, row],
                lw=4,
                color=COLORS[version],
                solid_capstyle="butt",
            )
        duration = topology[version]["normalizedLongest"]
        label = f"{duration:.1%} lifetime" if bars else "No loop"
        ax.text(0.018, row, label, va="center", fontsize=8.5, color=MUTED)
    ax.set_xlabel("Connection distance / pair diameter", fontsize=8.7, labelpad=3)


def group_panel(fig, fit):
    caption(
        fig,
        RIGHT,
        0.339,
        "How the paragraphs moved",
        fontfamily="DejaVu Serif",
        fontsize=17,
    )
    order = fit["meaning"]
    if fit["kind"] == "permutation":
        source = order["sourceAtRewrite"][0]
        lines = [
            f"Original paragraph {source} becomes the opening. The other ten",
            "follow in order. Meaning and vocabulary matching recover",
            "this one-step rotation. Average semantic similarity rises",
            f"from {order['fixedScore']:.3f} at fixed positions to {order['bestScore']:.3f} after rotation.",
        ]
    else:
        a, b, c = order["monotone"]["counts"]
        lines = [
            "Both meaning and vocabulary divide the rewrite into groups",
            f"of {a}, {b}, and {c} paragraphs, among {order['candidateCount']} possible ordered splits.",
            f"Removing the order constraint changes {order['changedAssignments']} semantic matches.",
            f"Mean similarity rises from {order['monotone']['score']:.3f} to {order['free']['score']:.3f}.",
        ]
    for index, text in enumerate(lines):
        caption(fig, RIGHT, 0.293 - 0.039 * index, text, fontsize=9.7, color=INK)


def main():
    pairs = read_dataset("pair-shapes-data.js")["topics"]
    studies = read_dataset("order-topology-data.js")["topics"]
    with plt.rc_context(STYLE):
        for key, pair in pairs.items():
            fig = plt.figure(figsize=(12.0, 7.55))
            space = pair["resolutions"]["8"]["spaces"]["meaning"]
            study = studies[key]
            original, rewrite = [
                space["versions"][v]["adjacentDistance"] for v in VERSIONS
            ]
            change = rewrite / original - 1
            direction = "closer together" if change < 0 else "farther apart"
            title = (
                "SQL and NoSQL"
                if key == "sql"
                else "Secularism, science and philosophy"
            )
            caption(fig, LEFT, 0.944, title, fontfamily="DejaVu Serif", fontsize=26)
            caption(
                fig,
                LEFT,
                0.890,
                f"Consecutive sections are {abs(change):.1%} {direction} in the rewrite on average "
                f"({original:.3f} → {rewrite:.3f} in the 384-dimensional semantic space).",
                fontsize=11,
            )
            rule(fig, 0.851)
            caption(
                fig,
                LEFT,
                0.808,
                "Semantic reading paths",
                fontfamily="DejaVu Serif",
                fontsize=17,
            )
            draw_paths(fig, pair, space)
            rule(fig, 0.394)
            loop_panel(fig, study["topology"]["8"]["meaning"])
            group_panel(fig, study["order"])
            rule(fig, 0.097)
            caption(
                fig,
                LEFT,
                0.056,
                "Every word contributes to one of eight consecutive sections per version. Loop lifetimes use their full-space MiniLM distances and can change with section count.",
                color=MUTED,
                fontsize=8.9,
            )
            save(
                fig,
                f"{key}-shape",
                title + " · Whole-document semantic shape",
                "Paired UMAP reading paths, semantic H1 persistence bars, and paragraph movement. "
                f"Mean consecutive-section distance changes from {original:.3f} to {rewrite:.3f}.",
            )


if __name__ == "__main__":
    main()

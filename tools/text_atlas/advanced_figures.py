# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["matplotlib==3.11.2"]
# ///
"""Render the pair-specific paragraph flow and multiscale figures."""

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from figures import MUTED, PAPER, RULE, STYLE, caption, read_dataset, rule, save
from matplotlib.patches import PathPatch, Rectangle
from matplotlib.path import Path
from matplotlib.ticker import MaxNLocator

BLUE, RUST = "#176484", "#aa4c29"
FLOW = ("#829b9a", "#b0bfaf", "#8d9da9")


def flow_ribbon(ax, y0, y1, size0, size1, fill):
    # Start at the source's upper edge; both cubic boundaries have horizontal tangents.
    xs = (0.07, 0.43, 0.57, 0.93)
    vertices = [
        (xs[0], y0),
        (xs[1], y0),
        (xs[2], y1),
        (xs[3], y1),
        (xs[3], y1 + size1),
        (xs[2], y1 + size1),
        (xs[1], y0 + size0),
        (xs[0], y0 + size0),
        (xs[0], y0),
    ]
    codes = [
        Path.MOVETO,
        *[Path.CURVE4] * 3,
        Path.LINETO,
        *[Path.CURVE4] * 3,
        Path.CLOSEPOLY,
    ]
    ax.add_patch(
        PathPatch(Path(vertices, codes), fc=fill, ec=PAPER, lw=0.6, alpha=0.94)
    )


def paragraph_flow(fig, topic, order):
    caption(
        fig, 0.057, 0.802, "Paragraph movement", fontfamily="DejaVu Serif", fontsize=16
    )
    mapping = (
        order["meaning"]["sourceAtRewrite"]
        if topic == "science"
        else order["meaning"]["monotone"]["sourceAtRewrite"]
    )
    if topic == "science":
        description = "The closing surveillance example moves to the opening."
    else:
        counts = order["meaning"]["monotone"]["counts"]
        description = f"Three original paragraphs expand into groups of {counts[0]}, {counts[1]}, and {counts[2]}."
    caption(fig, 0.057, 0.76, description, fontsize=9.8)
    caption(
        fig,
        0.072,
        0.705,
        "Original · labeled AI",
        color=BLUE,
        fontweight="bold",
        fontsize=10,
    )
    caption(
        fig,
        0.459,
        0.705,
        "Rewrite · labeled Human",
        ha="right",
        color=RUST,
        fontweight="bold",
        fontsize=10,
    )
    ax = fig.add_axes([0.071, 0.18, 0.389, 0.498])
    ax.set(xlim=(-0.10, 1.11), ylim=(1, 0))
    ax.set_axis_off()
    n, m = order["originalCount"], order["rewriteCount"]
    # Each paragraph occupies an equal slot *within its version*. Split a source slot
    # evenly among its assigned targets. Ribbon width encodes no word count.
    slot0, slot1 = 1 / n, 1 / m
    h0, h1 = slot0 * 0.80, slot1 * 0.80
    order_to_draw = sorted(range(n), key=lambda i: i == n - 1)
    for i in order_to_draw:
        ys = i * slot0 + (slot0 - h0) / 2
        children = [j for j, source in enumerate(mapping) if source == i + 1]
        color = RUST if topic == "science" and i == n - 1 else FLOW[i % len(FLOW)]
        for index, j in enumerate(children):
            yt = j * slot1 + (slot1 - h1) / 2
            flow_ribbon(
                ax, ys + (index / len(children)) * h0, yt, h0 / len(children), h1, color
            )
            ax.add_patch(Rectangle((0.93, yt), 0.018, h1, fc=RUST, ec="none"))
            ax.text(
                0.976, yt + h1 / 2, f"P{j + 1}", ha="left", va="center", fontsize=8.2
            )
        ax.add_patch(Rectangle((0.052, ys), 0.018, h0, fc=BLUE, ec="none"))
        ax.text(0.029, ys + h0 / 2, f"P{i + 1}", ha="right", va="center", fontsize=8.2)
    if topic == "science":
        fit = order["meaning"]
        line1 = f"Paragraph cosine    {fit['bestScore']:.3f} after rotation  ·  {fit['fixedScore']:.3f} in fixed order"
        line2 = "Semantic and lexical one-to-one assignments recover the same cycle."
    else:
        fit = order["meaning"]
        line1 = f"Paragraph cosine    {fit['monotone']['score']:.3f} in order  ·  {fit['free']['score']:.3f} when unconstrained"
        line2 = "Semantic and lexical fits choose the same ordered paragraph groups."
    caption(fig, 0.057, 0.132, line1, fontweight="bold", fontsize=9.2)
    caption(fig, 0.057, 0.097, line2, fontsize=8.9, color=MUTED)


def multiscale(fig, pair):
    caption(
        fig,
        0.548,
        0.802,
        "Structural variation by reading scale",
        fontfamily="DejaVu Serif",
        fontsize=16,
    )
    caption(
        fig,
        0.548,
        0.76,
        "Bars show the variation added at each finer division of the document.",
        fontsize=9.7,
    )
    original, rewrite = [
        pair["resolutions"]["16"]["versions"][key] for key in ("original", "rewrite")
    ]
    levels = original["levels"]
    ax = fig.add_axes([0.59, 0.512, 0.36, 0.176])
    handles = []
    for version, vals, off, color in (
        ("Original", original, -0.19, BLUE),
        ("Rewrite", rewrite, 0.19, RUST),
    ):
        x = [i + off for i in range(len(levels))]
        handles.append(
            ax.bar(
                x,
                [entry["energy"] for entry in vals["levels"]],
                width=0.34,
                color=color,
                label=version,
            )
        )
    ax.legend(
        handles=handles,
        loc="lower left",
        bbox_to_anchor=(-0.016, 1.01),
        ncol=2,
        columnspacing=1.3,
        handlelength=0.85,
        handletextpad=0.4,
        borderaxespad=0,
    )
    ax.set_xticks(range(len(levels)), [str(entry["partitions"]) for entry in levels])
    ax.set(
        xlabel="Equal-word parts",
        ylabel="Haar energy",
        ylim=(0, ax.get_ylim()[1] * 1.05),
    )
    ax.yaxis.set_major_locator(MaxNLocator(4))
    ax.grid(axis="y", color=RULE, lw=0.65)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, pad=4, labelsize=8)
    cap0 = original["resolvedEnergy"] / original["wordEnergy"]
    cap1 = rewrite["resolvedEnergy"] / rewrite["wordEnergy"]
    caption(
        fig,
        0.548,
        0.437,
        f"At 16 parts, the bands capture {cap0:.1%} of original and {cap1:.1%} of rewrite",
        fontsize=9.1,
    )
    caption(
        fig,
        0.548,
        0.408,
        "word-level variation. The remainder occurs within these parts.",
        fontsize=9.1,
    )


def rates(fig, features, values):
    caption(
        fig,
        0.548,
        0.342,
        "Largest changes in rates",
        fontfamily="DejaVu Serif",
        fontsize=15,
    )
    caption(
        fig,
        0.548,
        0.305,
        "Change per 100 words, separated by paragraph group.",
        fontsize=9.3,
    )
    xs = (0.548, 0.791, 0.869, 0.951)
    for i, (x, name) in enumerate(
        zip(xs, ("Feature", "Within", "Mix", "Total"), strict=True)
    ):
        caption(
            fig,
            x,
            0.257,
            name,
            fontweight="bold",
            fontsize=8.6,
            ha="left" if i == 0 else "right",
        )
    rates = [f for f in features if f["unit"] == "per 100 words"]
    ranked = sorted(rates, key=lambda f: abs(values[f["key"]]["change"]), reverse=True)[
        :3
    ]
    for y, feat in zip((0.221, 0.19, 0.159), ranked, strict=True):
        v = values[feat["key"]]
        caption(fig, xs[0], y, feat["label"], fontsize=8.9)
        for x, k in zip(xs[1:], ("within", "composition", "change"), strict=True):
            caption(fig, x, y, f"{v[k]:+.2f}", ha="right", fontsize=8.9)
    caption(
        fig,
        0.548,
        0.113,
        "Within measures rate changes inside matched groups. Mix measures",
        fontsize=8.7,
        color=MUTED,
    )
    caption(
        fig,
        0.548,
        0.087,
        "changes in the groups’ shares of document words.",
        fontsize=8.7,
        color=MUTED,
    )


def main():
    topology = read_dataset("order-topology-data.js")
    bands = read_dataset("multiscale-data.js")
    changes = read_dataset("paragraph-change-data.js")
    with plt.rc_context(STYLE):
        for topic, pair in bands["topics"].items():
            fig = plt.figure(figsize=(13.4, 8.5))
            caption(
                fig, 0.057, 0.938, pair["title"], fontfamily="DejaVu Serif", fontsize=25
            )
            caption(
                fig,
                0.057,
                0.882,
                "Paragraph order and the scale of structural change",
                fontsize=13,
                color=MUTED,
            )
            rule(fig, 0.846)
            order = topology["topics"][topic]["order"]
            paragraph_flow(fig, topic, order)
            multiscale(fig, pair)
            fit = "monotone" if order["kind"] == "expansion" else "best"
            rates(fig, bands["features"], changes[topic]["meaning"][fit])
            rule(fig, 0.06)
            caption(
                fig,
                0.057,
                0.034,
                "Ribbons connect whole paragraphs in reading order. Endpoints have equal size within each version. Haar energy measures squared changes in ten standardized structural features.",
                fontsize=8.4,
                color=MUTED,
            )
            save(
                fig,
                f"{topic}-advanced",
                pair["title"] + " · Paragraph order and structural change",
                "Whole-document original-to-rewrite paragraph flow, Haar energy at four reading scales, and a decomposition of the three largest rate changes.",
            )


if __name__ == "__main__":
    main()

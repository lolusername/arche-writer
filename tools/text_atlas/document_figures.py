# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["matplotlib==3.11.2"]
# ///
"""Render the pair-specific whole-document plates with uv run tools/text_atlas/document_figures.py."""

from itertools import pairwise

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from figures import (
    MUTED,
    PAPER,
    STYLE,
    caption,
    read_dataset,
    rule,
    save,
    setup_axis,
)
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, to_rgb
from matplotlib.ticker import MaxNLocator

VERSION = {
    "original": ("Original · labeled AI", "#176484"),
    "rewrite": ("Rewrite · labeled Human", "#aa4c29"),
}
REPRESENTATIONS = {"structure": "Structure", "meaning": "Meaning"}
TOPICS = {"sql": "SQL and NoSQL", "science": "Secularism, science, and philosophy"}
RESOLUTION = 8
DISTANCE_COLORS = LinearSegmentedColormap.from_list(
    "within-document-distance",
    ["#123e38", "#416d64", "#7ea597", "#c2d5c4", "#eff0d8", "#faf7ec"],
)


def title(fig, topic, name, method):
    caption(fig, 0.057, 0.952, TOPICS[topic], fontfamily="DejaVu Serif", fontsize=25)
    caption(fig, 0.057, 0.91, name, fontsize=13, fontweight="bold")
    caption(fig, 0.057, 0.874, method, fontsize=9.5, color=MUTED)
    rule(fig, 0.846)


def headers(fig, pair, positions, y):
    for (version, (label, color)), x in zip(VERSION.items(), positions, strict=True):
        caption(fig, x, y, label, color=color, fontsize=12, fontweight="bold")
        doc = pair["versions"][version]
        caption(
            fig,
            x,
            y - 0.027,
            f"{doc['words']:,} body words   ·   {doc['paragraphs']} paragraphs",
            color=MUTED,
            fontsize=9,
        )


def plot_trajectory(ax, points, color):
    """Read one whole document in order; endpoints encode its first and final bin."""
    segments = list(pairwise(points))
    fade_from = to_rgb(PAPER)
    fade_to = to_rgb(color)
    opacities = [0.45 + 0.55 * i / (len(segments) - 1) for i in range(len(segments))]
    colors = [
        tuple(
            start + alpha * (end - start)
            for start, end in zip(fade_from, fade_to, strict=True)
        )
        for alpha in opacities
    ]
    ax.add_collection(
        LineCollection(
            segments,
            colors=colors,
            linewidths=2.25,
            capstyle="round",
            joinstyle="round",
            zorder=3,
        )
    )
    ax.scatter(
        *points[0], s=46, marker="o", facecolor=PAPER, edgecolor=color, lw=1.6, zorder=5
    )
    ax.scatter(
        *points[-1],
        s=36,
        marker="s",
        facecolor=color,
        edgecolor=PAPER,
        lw=0.7,
        zorder=6,
    )


def trajectories(topic, pair, resolution, space_key):
    representation = REPRESENTATIONS[space_key]
    space = resolution["spaces"][space_key]
    fig = plt.figure(figsize=(11.5, 11.6))
    subtitle = f"Whole-document trajectory · {representation.lower()}"
    title(
        fig,
        topic,
        subtitle,
        f"Each line follows {RESOLUTION} consecutive sections of nearly equal word count from the opening (○) to the ending (■). Later sections appear darker.",
    )
    lefts = (0.151, 0.59)
    panel_width, panel_height = 0.348, 0.177
    headers(fig, pair, lefts, 0.811)
    for key, bottom in zip(("pca", "umap", "tsne"), (0.571, 0.337, 0.103), strict=True):
        method = space["projections"][key]
        versions = space["versions"]
        coords = [pt for version in VERSION for pt in versions[version]["coords"][key]]
        xx, yy = zip(*coords, strict=True)
        dx, dy = max(xx) - min(xx), max(yy) - min(yy)
        physical_aspect = (
            fig.get_figwidth() * panel_width / (fig.get_figheight() * panel_height)
        )
        # Make both axes occupy the same physical rectangle with the same units per centimeter.
        height = max(dy, dx / physical_aspect, 1e-10) * 1.15
        width = height * physical_aspect
        center_x, center_y = (min(xx) + max(xx)) / 2, (min(yy) + max(yy)) / 2
        caption(
            fig,
            0.057,
            bottom + panel_height - 0.004,
            method["name"],
            fontsize=12,
            fontweight="bold",
        )
        for (version, (_, color)), left in zip(VERSION.items(), lefts, strict=True):
            ax = fig.add_axes([left, bottom, panel_width, panel_height])
            setup_axis(ax)
            ax.set(
                xlim=(center_x - width / 2, center_x + width / 2),
                ylim=(center_y - height / 2, center_y + height / 2),
                xlabel=method["axes"][0],
                ylabel=method["axes"][1],
                aspect="equal",
            )
            plot_trajectory(ax, versions[version]["coords"][key], color)
    rule(fig, 0.052)
    caption(
        fig,
        0.057,
        0.032,
        f"Each row fits both complete texts jointly using {space['dimension']} input dimensions and shares axes across the two versions. Lines connect adjacent sections.",
        fontsize=8.5,
        color=MUTED,
    )
    caption(
        fig,
        0.057,
        0.014,
        "The nonlinear projections emphasize local neighborhoods. Rotation and distances can differ across rows.",
        fontsize=8.5,
        color=MUTED,
    )
    save(
        fig,
        f"{topic}-{space_key}",
        f"{TOPICS[topic]} · {subtitle}",
        f"The complete original and rewrite drawn as separate trajectories through eight sequential word-progress sections in three shared {representation.lower()} projections.",
    )


def recurrence(topic, pair, resolution):
    fig = plt.figure(figsize=(11.8, 10.1))
    title(
        fig,
        topic,
        "Whole-document recurrence",
        "Both axes follow reading order. Dark off-diagonal blocks show where one part of a document resembles another.",
    )
    lefts, width = (0.163, 0.548), 0.248
    height = width * fig.get_figwidth() / fig.get_figheight()
    headers(fig, pair, lefts, 0.813)
    for (space_key, label), bottom in zip(
        REPRESENTATIONS.items(), (0.465, 0.093), strict=True
    ):
        space = resolution["spaces"][space_key]
        caption(
            fig, 0.057, bottom + height - 0.004, label, fontsize=12, fontweight="bold"
        )
        for version, x in zip(VERSION, lefts, strict=True):
            ax = fig.add_axes([x, bottom, width, height])
            distance = space["versions"][version]["distances"]
            doc_words = pair["versions"][version]["words"]
            edges = [
                0,
                *[100 * b["endWord"] / doc_words for b in resolution["bins"][version]],
            ]
            mesh = ax.pcolormesh(
                edges,
                edges,
                distance,
                vmin=0,
                vmax=space["maxDistance"],
                cmap=DISTANCE_COLORS,
                shading="flat",
                linewidths=0.7,
                edgecolors=PAPER,
            )
            ticks = [0, 25, 50, 75, 100]
            ax.set(
                xticks=ticks, yticks=ticks, xlim=(0, 100), ylim=(100, 0), aspect="equal"
            )
            ax.set_xlabel("Progress through text (%)")
            if version == "original":
                ax.set_ylabel("Progress through text (%)")
            ax.tick_params(length=0, pad=4, labelsize=8)
            for spine in ax.spines.values():
                spine.set_visible(False)
        caption(
            fig,
            0.842,
            bottom + height * 0.81,
            "Distance",
            fontsize=9.5,
            fontweight="bold",
        )
        cax = fig.add_axes([0.846, bottom + height * 0.2, 0.013, height * 0.52])
        cbar = fig.colorbar(mesh, cax=cax, orientation="vertical")
        cbar.locator = MaxNLocator(nbins=4)
        cbar.update_ticks()
        cbar.ax.tick_params(length=0, labelsize=8, pad=3)
        cbar.outline.set_visible(False)
        caption(
            fig, 0.842, bottom + height * 0.13, "0 = identical", fontsize=8, color=MUTED
        )
        caption(
            fig,
            0.842,
            bottom + height * 0.012,
            f"Grid change   {space['comparison']['recurrenceRms']:.2f}",
            fontsize=9,
            fontweight="bold",
        )
    rule(fig, 0.047)
    caption(
        fig,
        0.057,
        0.024,
        f"Each cell compares two of {RESOLUTION} consecutive sections spanning the entire text. The distance scale within each row applies to both versions.",
        color=MUTED,
        fontsize=8.5,
    )
    caption(
        fig,
        0.057,
        0.009,
        "Grid change is the root-mean-square difference between corresponding distances in the original and rewrite matrices.",
        fontsize=8.5,
        color=MUTED,
    )
    save(
        fig,
        f"{topic}-order",
        f"{TOPICS[topic]} · Whole-document recurrence",
        "Two matrices per version compare structural and semantic distances between equal-word sections from the opening through the ending of each document.",
    )


def main():
    data = read_dataset("pair-shapes-data.js")
    with plt.rc_context(STYLE):
        for topic, pair in data["topics"].items():
            resolution = pair["resolutions"][str(RESOLUTION)]
            recurrence(topic, pair, resolution)
            for key in REPRESENTATIONS:
                trajectories(topic, pair, resolution, key)


if __name__ == "__main__":
    main()

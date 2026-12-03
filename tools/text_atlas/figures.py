# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["matplotlib==3.11.2"]
# ///
"""Render the static atlas plates. Run with uv run tools/text_atlas/figures.py."""

import json
from pathlib import Path
from statistics import pstdev

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from matplotlib.ticker import MaxNLocator

ATLAS = Path(__file__).resolve().parents[2] / "docs" / "text-atlas"
TOPICS = {
    "sql": ("SQL and NoSQL", "#176484"),
    "science": ("Secularism and science", "#aa4c29"),
}
VERSIONS = ("original", "rewrite")
INK, MUTED, RULE, PAPER = "#202828", "#515e60", "#d8dcd8", "#fffefb"
STYLE = {
    "figure.facecolor": PAPER,
    "axes.facecolor": PAPER,
    "axes.edgecolor": RULE,
    "axes.labelcolor": MUTED,
    "text.color": INK,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "legend.frameon": False,
    "axes.spines.right": False,
    "axes.spines.top": False,
    "svg.fonttype": "none",
    "svg.hashsalt": "arche-text-atlas",
}


def rule(fig, y):
    fig.add_artist(
        Line2D([0.055, 0.956], [y, y], lw=0.7, color=RULE, transform=fig.transFigure)
    )


def caption(fig, x, y, value, **kwargs):
    fig.text(x, y, value, va="center", **kwargs)


def header(fig, title, subtitle):
    caption(fig, 0.055, 0.94, title, fontfamily="DejaVu Serif", fontsize=26)
    caption(fig, 0.055, 0.893, subtitle, fontsize=10, color=MUTED)
    legend_handles = [
        Line2D([], [], linestyle="none", marker="o", ms=5.8, color=INK),
        Line2D(
            [], [], linestyle="none", marker="D", ms=5.4, mec=INK, mfc="none", mew=1.2
        ),
    ]
    fig.legend(
        legend_handles,
        ["Original · labeled AI", "Rewrite · labeled Human"],
        loc="center left",
        bbox_to_anchor=(0.051, 0.85),
        borderaxespad=0,
        ncol=2,
        columnspacing=1.8,
        handlelength=1.3,
        handletextpad=0.45,
    )
    rule(fig, 0.819)


def setup_axis(ax):
    ax.grid(visible=True, color=RULE, alpha=0.66, linewidth=0.55)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, pad=4, labelsize=8)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=4))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4))


def save(fig, filename, title, description):
    folder = ATLAS / "figures"
    folder.mkdir(exist_ok=True)
    svg = folder / f"{filename}.svg"
    fig.savefig(
        svg,
        metadata={
            "Title": title,
            "Description": description,
            "Date": None,
        },
    )
    lines = svg.read_text(encoding="utf-8").splitlines()
    svg.write_text("\n".join(line.rstrip() for line in lines) + "\n", encoding="utf-8")
    fig.savefig(
        folder / f"{filename}.png",
        dpi=200,
        metadata={
            "Title": title,
            "Description": description,
        },
    )
    plt.close(fig)


def projections(atlas, by_doc, semantic=None):
    fig = plt.figure(figsize=(12.8, 8.6))
    total = len(atlas["sentences"])
    if semantic:
        title = "Where sentences land by meaning"
        representation = "384-dimensional, length-normalized MiniLM embeddings"
        methods = semantic["projections"]
        coordinates = semantic["coords"]
        filename = "meaning"
    else:
        title = "Where sentences land by structure"
        representation = f"{len(atlas['features'])} standardized structural features"
        methods = atlas["projections"]
        coordinates = {s["id"]: s["coords"] for s in atlas["sentences"]}
        filename = "projections"
    header(
        fig,
        title,
        f"Three views of {total} sentences using {representation}. Each mark represents one sentence.",
    )
    cols = ("pca", "umap", "tsne")
    grid = fig.add_gridspec(
        2, 3, left=0.075, right=0.956, bottom=0.168, top=0.697, hspace=0.53, wspace=0.32
    )

    for col, key in enumerate(cols):
        method = methods[key]
        x_axis, y_axis = method["axes"]
        vals = [point[key] for point in coordinates.values()]
        xs, ys = zip(*vals)
        for row, (topic, (label, color)) in enumerate(TOPICS.items()):
            ax = fig.add_subplot(grid[row, col])
            setup_axis(ax)
            # Share identical limits and a unit aspect ratio between the two topic panels.
            # Using the full range prevents the row split from hiding subject differences.
            ax.update_datalim(((min(xs), min(ys)), (max(xs), max(ys))))
            ax.margins(x=0.06, y=0.09)
            ax.autoscale_view()
            ax.set_aspect("equal", adjustable="datalim")
            for version in VERSIONS:
                points = [
                    coordinates[s["id"]][key] for s in by_doc[f"{topic}-{version}"]
                ]
                xx, yy = zip(*points)
                if version == "original":
                    ax.scatter(
                        xx, yy, c=color, marker="o", s=24, linewidths=0, alpha=0.82
                    )
                else:
                    ax.scatter(
                        xx,
                        yy,
                        facecolors="none",
                        edgecolors=color,
                        marker="D",
                        s=32,
                        linewidths=1.05,
                        alpha=0.94,
                    )
            ax.set(xlabel=x_axis, ylabel=y_axis)
            box = ax.get_position()
            if row == 0:
                caption(
                    fig, box.x0, 0.779, method["name"], fontweight="bold", fontsize=13
                )
                overlap = method["neighborOverlap"]
                caption(
                    fig,
                    box.x0,
                    0.75,
                    f"Nearest neighbors retained   {overlap:.0%}",
                    fontsize=8.8,
                    color=MUTED,
                )
            if col == 0:
                name = f"{label}     {len(by_doc[f'{topic}-original'])} original  /  {len(by_doc[f'{topic}-rewrite'])} rewrite"
                caption(
                    fig,
                    0.055,
                    box.y1 + 0.021,
                    name,
                    fontsize=9,
                    fontweight="bold",
                    color=color,
                )
    rule(fig, 0.097)
    caption(
        fig,
        0.055,
        0.066,
        "Each column uses one fit across all four passages. The percentage measures how many of each sentence’s five nearest neighbors survive the projection.",
        fontsize=9,
        color=MUTED,
    )
    caption(
        fig,
        0.055,
        0.036,
        "Pangram 4.1 labeled each whole passage. Sentences from a passage share that label and are dependent observations.",
        fontsize=9,
        color=MUTED,
    )
    save(
        fig,
        filename,
        title,
        f"PCA, UMAP and t-SNE of {representation}. Separate rows show the SQL and secularism pairs in shared coordinates for each projection.",
    )


def rhythm_panel(ax, observations, number_limit, word_limit, version, color):
    setup_axis(ax)
    orig = version == "original"
    ax.plot(
        [s["number"] for s in observations],
        [s["words"] for s in observations],
        color=color,
        alpha=0.9,
        lw=1.15,
        marker="o" if orig else "D",
        markersize=3.2,
        markerfacecolor=color if orig else PAPER,
        markeredgewidth=0.85,
    )
    ax.set(xlim=(0.5, number_limit + 0.8), ylim=(0, word_limit * 1.12), ylabel="Words")
    ax.xaxis.set_major_locator(MaxNLocator(5, integer=True))
    ax.yaxis.set_major_locator(MaxNLocator(3, integer=True))
    if orig:
        ax.tick_params(labelbottom=False)
    else:
        ax.set_xlabel("Sentence in reading order")


def topology_panel(ax, topic, color, topology):
    setup_axis(ax)
    radii = topology["radii"]
    for version in VERSIONS:
        profile = topology["curves"][f"{topic}-{version}"]
        orig = version == "original"
        if orig:
            ax.fill_between(
                radii,
                profile["lower"],
                profile["upper"],
                step="post",
                color=color,
                alpha=0.14,
                lw=0,
            )
        else:
            ax.fill_between(
                radii,
                profile["lower"],
                profile["upper"],
                step="post",
                facecolor="none",
                edgecolor=color,
                linewidth=0,
                hatch="////",
                alpha=0.26,
            )
        ax.step(
            radii,
            profile["median"],
            where="post",
            color=color,
            lw=1.65,
            linestyle="-" if orig else (0, (4, 2)),
            marker="o" if orig else "D",
            markerfacecolor=color if orig else PAPER,
            markersize=3.8,
            markeredgewidth=0.9,
            markevery=(0 if orig else 3, max(6, len(radii) // 8)),
        )
    ax.set(
        xlim=(0, radii[-1]),
        ylim=(0, topology["sampleSize"] + 1),
        xlabel="Link distance in standardized feature space",
        ylabel="Connected groups",
    )
    ax.yaxis.set_major_locator(MaxNLocator(4, integer=True))


def structure(atlas, by_doc):
    fig = plt.figure(figsize=(12.8, 9.4))
    header(
        fig,
        "Rhythm and connectivity",
        "The traces follow sentences in reading order. SD is the standard deviation of sentence length within each passage.",
    )
    docs = {doc["id"]: doc for doc in atlas["documents"]}
    topology = atlas["topology"]
    longest = max(s["words"] for s in atlas["sentences"])
    lefts = (0.076, 0.567)
    width = 0.385
    for x, (topic, (name, color)) in zip(lefts, TOPICS.items()):
        caption(fig, x, 0.78, name, fontfamily="DejaVu Serif", fontsize=18, color=color)
        lengths = [len(by_doc[f"{topic}-{v}"]) for v in VERSIONS]
        for y, version in zip((0.632, 0.497), VERSIONS):
            doc_id = f"{topic}-{version}"
            doc = docs[doc_id]
            word_sd = pstdev(s["words"] for s in by_doc[doc_id])
            detail = (
                f"{version.capitalize()}    {doc['sentenceCount']} sentences  ·  "
                f"Mean {doc['meanWords']:.1f} words  ·  SD {word_sd:.1f}"
            )
            caption(fig, x, y + 0.098, detail, fontsize=9.4)
            ax = fig.add_axes([x, y, width, 0.076])
            rhythm_panel(ax, by_doc[doc_id], max(lengths), longest, version, color)
        ax = fig.add_axes([x, 0.152, width, 0.158])
        topology_panel(ax, topic, color, topology)
    rule(fig, 0.426)
    caption(
        fig,
        0.076,
        0.39,
        "How quickly do the sentence groups merge?",
        fontfamily="DejaVu Serif",
        fontsize=16,
    )
    caption(
        fig,
        0.076,
        0.355,
        f"Zero-dimensional persistence (H₀)  ·  {topology['sampleSize']} sentences per draw  ·  {topology['trials']} draws per passage",
        color=MUTED,
        fontsize=9.5,
    )
    rule(fig, 0.088)
    caption(
        fig,
        0.055,
        0.06,
        "At each distance, sentences within that distance are linked. Each curve shows the median number of connected groups across equal-size draws.",
        fontsize=9,
        color=MUTED,
    )
    caption(
        fig,
        0.055,
        0.031,
        "Solid and dashed curves show originals and rewrites. Shaded and hatched areas show their respective 10th–90th percentile ranges across draws.",
        fontsize=9,
        color=MUTED,
    )
    save(
        fig,
        "structure",
        "Rhythm and connectivity",
        "Reads sentence lengths in order for each document and compares median H0 connected-component counts at matched sample sizes.",
    )


def paired_changes(atlas, paired):
    fig = plt.figure(figsize=(13.2, 8.6))
    caption(
        fig,
        0.055,
        0.94,
        "How the two rewrites changed",
        fontfamily="DejaVu Serif",
        fontsize=26,
    )
    caption(
        fig,
        0.055,
        0.889,
        "Both originals received an AI label and both rewrites received a Human label in the Pangram 4.1 study.",
        fontsize=10,
        color=MUTED,
    )
    rule(fig, 0.854)
    caption(
        fig,
        0.055,
        0.805,
        "Changes in sentence structure",
        fontfamily="DejaVu Serif",
        fontsize=16,
    )
    caption(
        fig,
        0.055,
        0.767,
        "Each mark compares one feature’s mean across a pair of passages.",
        fontsize=9.3,
        color=MUTED,
    )
    topics = paired["topics"]
    deltas = [topics[topic]["delta"] for topic in TOPICS]
    order = sorted(
        range(len(atlas["features"])), key=lambda i: sum(d[i] for d in deltas)
    )
    labels = [atlas["features"][i]["label"] for i in order]
    ax = fig.add_axes([0.202, 0.246, 0.275, 0.417])
    setup_axis(ax)
    ax.xaxis.grid(True)
    ax.yaxis.grid(False)
    ax.spines["left"].set_visible(False)
    ax.axvline(0, color=MUTED, lw=1, alpha=0.7)
    for j, i in enumerate(order):
        ax.plot([d[i] for d in deltas], [j - 0.095, j + 0.095], color=RULE, lw=1.2)
    handles = []
    for (title, color), delta, offset, marker in zip(
        TOPICS.values(), deltas, (-0.095, 0.095), ("s", "^"), strict=True
    ):
        points = ax.scatter(
            [delta[i] for i in order],
            [n + offset for n in range(len(order))],
            s=32,
            marker=marker,
            color=color,
            linewidths=0,
            label=title,
            zorder=3,
        )
        handles.append(points)
    ax.set_yticks(range(len(labels)), labels)
    ax.invert_yaxis()
    magnitude = max(abs(value) for values in deltas for value in values)
    ax.set_xlim(-magnitude * 1.15, magnitude * 1.15)
    ax.set_xticks([-1, -0.5, 0, 0.5, 1])
    ax.set_xlabel("Change from original to rewrite  (pooled SD)")
    fig.legend(
        handles=handles,
        loc="center left",
        bbox_to_anchor=(0.048, 0.718),
        ncol=2,
        borderaxespad=0,
        columnspacing=1.8,
        handletextpad=0.25,
    )
    cosine = paired["changeCosine"]
    drop = paired["leaveOneOutCosine"]
    caption(
        fig,
        0.055,
        0.159,
        f"Change-vector cosine   {cosine:.2f}",
        fontsize=14,
        fontweight="bold",
    )
    caption(
        fig,
        0.055,
        0.12,
        "A value of +1 means identical direction across the ten features.",
        fontsize=9,
    )
    caption(
        fig,
        0.055,
        0.09,
        f"Omitting one feature at a time gives {min(drop):.2f}–{max(drop):.2f}.",
        fontsize=9,
        color=MUTED,
    )

    x, width = 0.595, 0.361
    caption(
        fig,
        0.56,
        0.805,
        "Correspondence between paragraphs",
        fontfamily="DejaVu Serif",
        fontsize=16,
    )
    caption(
        fig,
        0.56,
        0.767,
        "Darker cells indicate greater MiniLM cosine similarity.",
        fontsize=9.3,
        color=MUTED,
    )
    cmap = LinearSegmentedColormap.from_list(
        "paragraphs", ["#fbfaf1", "#d3e1d9", "#91b4a9", "#507e74", "#153e37"]
    )
    for topic, y, height, heading in (
        ("sql", 0.591, 0.095, 0.717),
        ("science", 0.239, 0.235, 0.511),
    ):
        matrix = topics[topic]["alignment"]["meaning"]
        rows, cols = len(matrix), len(matrix[0])
        title, color = TOPICS[topic]
        caption(
            fig,
            0.56,
            heading,
            f"{title}   ·   {rows} × {cols} paragraphs",
            fontsize=10.2,
            fontweight="bold",
            color=color,
        )
        ax = fig.add_axes([x, y, width, height])
        mesh = ax.pcolormesh(
            range(cols + 1),
            range(rows + 1),
            matrix,
            cmap=cmap,
            vmin=0,
            vmax=1,
            edgecolors=PAPER,
            linewidth=0.55,
            shading="flat",
        )
        ax.set_xlim(0, cols)
        ax.set_ylim(rows, 0)
        ax.set_xticks([i + 0.5 for i in range(cols)], [str(i + 1) for i in range(cols)])
        row_ticks = list(range(rows)) if rows < 8 else list(range(0, rows, 2))
        ax.set_yticks([i + 0.5 for i in row_ticks], [str(i + 1) for i in row_ticks])
        ax.set_ylabel("Original paragraph")
        ax.tick_params(length=0, labelsize=8)
        for edge in ax.spines.values():
            edge.set_visible(False)
        if topic == "science":
            ax.set_xlabel("Rewrite paragraph")
            # Locate the opening's closest original paragraph. The bracket stays tied to its cell.
            match = max(range(rows), key=lambda i: matrix[i][0])
            ax.add_patch(
                Rectangle(
                    (0.03, match + 0.03),
                    0.94,
                    0.94,
                    fill=False,
                    lw=1.8,
                    edgecolor=INK,
                    clip_on=False,
                )
            )
            value = matrix[match][0]
            caption(
                fig,
                0.56,
                0.163,
                f"Outlined cell   ·   Original P{match + 1} → rewrite P1   ·   cosine {value:.2f}",
                fontsize=10,
                fontweight="bold",
            )
            caption(
                fig,
                0.56,
                0.133,
                "The opening’s closest match is the original closing surveillance example.",
                fontsize=9,
                color=MUTED,
            )
    cbar_ax = fig.add_axes([x, 0.085, width, 0.011])
    bar = fig.colorbar(
        mesh, cax=cbar_ax, orientation="horizontal", ticks=[0, 0.25, 0.5, 0.75, 1]
    )
    bar.outline.set_visible(False)
    bar.ax.tick_params(length=0, pad=2, labelsize=8)
    rule(fig, 0.05)
    caption(
        fig,
        0.055,
        0.023,
        "Sentence features are standardized across all four passages. Paragraph embeddings use the full paragraph, including standalone headings and list introductions.",
        fontsize=8.5,
        color=MUTED,
    )
    save(
        fig,
        "paired",
        "How the two rewrites changed",
        "Ten matched changes in standardized sentence features and two original-by-rewrite paragraph similarity matrices. A box marks the relocated surveillance example.",
    )


def read_dataset(filename):
    source = (ATLAS / filename).read_text(encoding="utf-8")
    return json.loads(source.split("=", maxsplit=1)[1].strip().removesuffix(";"))


def main():
    atlas = read_dataset("data.js")
    paired = read_dataset("paired-data.js")
    by_doc = {doc["id"]: [] for doc in atlas["documents"]}
    for s in atlas["sentences"]:
        by_doc[s["docId"]].append(s)
    with plt.rc_context(STYLE):
        projections(atlas, by_doc)
        projections(atlas, by_doc, paired["semantic"])
        structure(atlas, by_doc)
        paired_changes(atlas, paired)


if __name__ == "__main__":
    main()

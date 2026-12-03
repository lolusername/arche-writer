"use strict";
window.mountAtlasMethods = function mountAtlasMethods(topic, signal) {
  const atlas = window.TEXT_ATLAS;
  const result = window.ATLAS_PAIR;
  const $ = (id) => document.getElementById(id);
  const docs = new Map(atlas.documents.map((doc) => [doc.id, doc]));
  const pairShape = window.PAIR_SHAPES.topics[topic];
  const node = (tag, text, cls) => {
    const el = document.createElement(tag);
    if (text !== undefined) el.textContent = text;
    if (cls) el.className = cls;
    return el;
  };
  const fixed = (v, digits = 2) => v.toFixed(digits);
  const percent = (v) => Math.round(100 * v) + "%";
  let row = 0,
    col = 0;
  function paragraphSelect(select, n, value) {
    select.replaceChildren(
      ...Array.from(
        { length: n },
        (_, i) => new Option("Paragraph " + (i + 1), i),
      ),
    );
    select.value = String(value);
  }
  function align(reset = false) {
    const pair = result.topics[topic];
    const mode = $("alignment-mode").value;
    const matrix = pair.alignment[mode];
    const original = docs.get(pair.originalId).paragraphTexts;
    const rewrite = docs.get(pair.rewriteId).paragraphTexts;
    if (reset) {
      col = 0;
      row = matrix
        .map((r) => r[0])
        .indexOf(Math.max(...matrix.map((r) => r[0])));
    }
    paragraphSelect($("original-para"), original.length, row);
    paragraphSelect($("rewrite-para"), rewrite.length, col);
    $("original-excerpt").textContent = original[row];
    $("rewrite-excerpt").textContent = rewrite[col];
    $("pair-score").textContent = "Cosine " + fixed(matrix[row][col], 3);
    const container = $("heatmap");
    container.replaceChildren();
    container.style.setProperty("--columns", rewrite.length);
    const head = node("div", "Rewrite paragraph →", "matrix-head");
    container.appendChild(head);
    const grid = node("div", undefined, "heat-grid");
    grid.setAttribute("role", "group");
    grid.setAttribute(
      "aria-label",
      "Paragraph similarity matrix. Use arrow keys to move between pairs.",
    );
    grid.appendChild(node("span"));
    rewrite.forEach((_, j) =>
      grid.appendChild(node("span", String(j + 1), "column-number")),
    );
    matrix.forEach((cells, i) => {
      grid.appendChild(node("span", String(i + 1), "row-number"));
      cells.forEach((v, j) => {
        const button = node("button");
        button.type = "button";
        const selected = i === row && j === col;
        button.className = selected ? "heat-cell selected" : "heat-cell";
        button.tabIndex = selected ? 0 : -1;
        button.dataset.coords = [i, j].join("-");
        button.title =
          "Original " +
          (i + 1) +
          " · Rewrite " +
          (j + 1) +
          " · Cosine " +
          fixed(v, 3);
        button.setAttribute("aria-label", button.title);
        button.setAttribute("aria-pressed", String(selected));
        button.style.backgroundColor =
          "color-mix(in srgb, #174c49 " + 100 * Math.max(v, 0) + "%, #f1f1e8)";
        button.addEventListener("click", () => {
          row = i;
          col = j;
          align();
          gridFocus();
        });
        grid.appendChild(button);
      });
    });
    grid.addEventListener("keydown", (e) => {
      const delta = {
        ArrowLeft: [0, -1],
        ArrowRight: [0, 1],
        ArrowUp: [-1, 0],
        ArrowDown: [1, 0],
      }[e.key];
      if (!delta) return;
      e.preventDefault();
      row = Math.min(original.length - 1, Math.max(0, row + delta[0]));
      col = Math.min(rewrite.length - 1, Math.max(0, col + delta[1]));
      align();
      gridFocus();
    });
    const axis = node("div", "Original paragraph ↓", "matrix-side");
    container.append(axis, grid);
    $("alignment-caption").textContent =
      "Darker squares indicate greater " +
      (mode === "meaning" ? "semantic" : "vocabulary") +
      " similarity. The scale runs from 0 to 1; negative values use the lightest shade.";
    $("alignment-reading").textContent =
      topic === "science"
        ? "The surveillance example moves from the last paragraph to the opening. Both the pretrained model and the word-overlap measure rank original paragraph 11 first for rewrite paragraph 1."
        : "Three original paragraphs expand into seventeen blocks. The rewrite’s opening still matches the first original paragraph most closely under both measures.";
  }
  function gridFocus() {
    $("heatmap").querySelector(".selected").focus({ preventScroll: true });
  }

  const versions = ["original", "rewrite"];
  const featureLabels = new Map(
    window.PAIR_SHAPES.features.map((f) => [f.key, f.label]),
  );
  const styleNames = { structure: "structural", meaning: "semantic" };
  const sourceDocs = versions.map((version) =>
    docs.get(pairShape[version + "Id"]),
  );
  const profile = (version) => pairShape.versions[version];
  $("case-source").textContent =
    (topic === "sql"
      ? "SQL and NoSQL. "
      : "Secularism, science, and philosophy. ") +
    "The original was supplied as Astra 6.2 output. Hemmingway drafted the rewrite and Codex helped select and edit it. Pangram 4.1 marked the original AI and the rewrite Human, with " +
    (topic === "sql" ? "100%" : "92.6%") +
    " of the rewrite labeled Human in the November 30 study.";
  $("coverage").textContent =
    "Each resolution covers all " +
    profile("original").words.toLocaleString() +
    " cleaned words in the original and all " +
    profile("rewrite").words.toLocaleString() +
    " in the rewrite.";
  sourceDocs.forEach((doc, i) => {
    if (i) $("raw-links").append(" · ");
    const link = node("a", (i ? "Rewrite" : "Original") + " as submitted");
    link.href = "../../" + doc.path;
    $("raw-links").appendChild(link);
  });
  for (const f of window.PAIR_SHAPES.features)
    $("feature-dictionary").append(
      node("dt", f.label),
      node("dd", f.description),
    );
  let deltaCell = null;
  function deltaDescription(d) {
    return d < 0
      ? "closer together"
      : d > 0
        ? "farther apart"
        : "at the same distance";
  }
  function geometry(reset) {
    const mode = $("space").value;
    const count = +$("resolution").value;
    const space = pairShape.resolutions[count].spaces[mode];
    const before = space.versions.original.distances;
    const after = space.versions.rewrite.distances;
    const differences = before.map((r, i) => r.map((v, j) => after[i][j] - v));
    let max = 0,
      extreme = [0, 0];
    for (let i = 0; i < count; i++)
      for (let j = i + 1; j < count; j++) {
        const v = Math.abs(differences[i][j]);
        if (v > max) {
          max = v;
          extreme = [i, j];
        }
      }
    if (reset || !deltaCell) deltaCell = extreme;
    const root = $("delta-grid");
    root.replaceChildren();
    const head = node("span", "Reading progress →", "matrix-head");
    const side = node("span", "Reading progress ↓", "matrix-side");
    const grid = node("div", undefined, "heat-grid");
    grid.style.setProperty("--columns", count);
    grid.appendChild(node("span"));
    for (let j = 0; j < count; j++)
      grid.appendChild(node("span", String(j + 1), "column-number"));
    function select(i, j, focus) {
      deltaCell = [i, j];
      const v = differences[i][j];
      for (const b of grid.querySelectorAll("button")) {
        const active = b.dataset.index === i + "-" + j;
        b.classList.toggle("selected", active);
        b.setAttribute("aria-pressed", String(active));
        b.tabIndex = active ? 0 : -1;
        if (active && focus) b.focus({ preventScroll: true });
      }
      $("delta-choice").textContent = (v > 0 ? "+" : "") + fixed(v);
      const range = (k) =>
        ((100 * k) / count).toFixed(1).replace(/\.0$/, "") +
        "–" +
        ((100 * (k + 1)) / count).toFixed(1).replace(/\.0$/, "") +
        "%";
      $("delta-explain").textContent =
        "Sections " +
        (i + 1) +
        " and " +
        (j + 1) +
        " (" +
        range(i) +
        " and " +
        range(j) +
        " through the text) are " +
        deltaDescription(v) +
        " in the rewrite.";
      $("distance-readout").replaceChildren(
        node("dt", "Original distance"),
        node("dd", fixed(before[i][j])),
        node("dt", "Rewrite distance"),
        node("dd", fixed(after[i][j])),
      );
      const drivers = $("delta-drivers");
      drivers.replaceChildren();
      if (mode === "structure" && i !== j) {
        const resolution = pairShape.resolutions[count];
        const squaredGap = (version, feature) => {
          const blocks = resolution.bins[version];
          return (
            ((blocks[i].values[feature.key] - blocks[j].values[feature.key]) /
              feature.scale) **
            2
          );
        };
        const terms = resolution.scaling
          .filter((feature) => feature.active)
          .map((feature) => ({
            label: featureLabels.get(feature.key),
            value:
              squaredGap("rewrite", feature) - squaredGap("original", feature),
          }))
          .sort((a, b) => Math.abs(b.value) - Math.abs(a.value));
        drivers.append(node("h4", "Largest changes by feature"));
        const items = node("dl");
        for (const term of terms.slice(0, 2)) {
          items.append(
            node("dt", term.label),
            node("dd", (term.value > 0 ? "+" : "") + fixed(term.value)),
          );
        }
        drivers.append(
          items,
          node(
            "p",
            "Contributions to the change in squared distance. Positive values widen the gap between these sections. Negative values narrow it.",
            "caption",
          ),
        );
      }
    }
    differences.forEach((r, i) => {
      grid.appendChild(node("span", String(i + 1), "row-number"));
      r.forEach((v, j) => {
        const b = node("button", undefined, "heat-cell");
        b.type = "button";
        b.dataset.index = i + "-" + j;
        b.title =
          "Sections " +
          (i + 1) +
          " and " +
          (j + 1) +
          " · distance change " +
          fixed(v);
        b.setAttribute("aria-label", b.title);
        b.style.backgroundColor =
          "color-mix(in srgb, " +
          (v < 0 ? "#226480" : "#ac5032") +
          " " +
          (max ? (100 * Math.abs(v)) / max : 0) +
          "%, #f4f2eb)";
        b.addEventListener("click", () => select(i, j, true));
        grid.appendChild(b);
      });
    });
    grid.addEventListener("keydown", (e) => {
      const d = {
        ArrowLeft: [0, -1],
        ArrowRight: [0, 1],
        ArrowDown: [1, 0],
        ArrowUp: [-1, 0],
      }[e.key];
      if (!d) return;
      e.preventDefault();
      select(
        Math.max(0, Math.min(count - 1, deltaCell[0] + d[0])),
        Math.max(0, Math.min(count - 1, deltaCell[1] + d[1])),
        true,
      );
    });
    root.append(head, side, grid);
    select(...deltaCell, false);
    $("key-min").textContent = "−" + fixed(max) + " · closer";
    $("key-max").textContent = "+" + fixed(max) + " · farther";
    const comp = space.comparison;
    const cards = [
      [
        "Mean-profile movement",
        comp.centerDistance,
        "Distance between the word-weighted means of the two document profiles.",
      ],
      [
        "Same reading position",
        comp.alignedRms,
        "Match beginning to beginning, middle to middle, and end to end.",
      ],
      [
        "Any reading position",
        comp.w2,
        "Optimal transport (W₂) can match similar sections anywhere in the two texts.",
      ],
    ];
    $("geometry-values").replaceChildren(
      ...cards.map(([name, value, definition]) => {
        const card = node("article");
        card.append(
          node("h3", name),
          node("div", fixed(value), "metric-large"),
          node("p", definition),
        );
        return card;
      }),
    );
    const discount = comp.alignedRms ? 1 - comp.w2 / comp.alignedRms : 0;
    $("order-reading").textContent =
      "Allowing sections to match anywhere reduces the " +
      styleNames[mode] +
      " distance by " +
      percent(Math.max(0, discount)) +
      " compared with matching the same reading positions. " +
      "Repeated themes and similar writing patterns can both make a match less costly.";
    const table = $("scale-rows");
    table.replaceChildren();
    for (const n of [4, 8, 12]) {
      const model = pairShape.resolutions[n].spaces[mode];
      const a = model.versions.original.spread,
        b = model.versions.rewrite.spread;
      const diff = b - a;
      const tr = node("tr");
      if (n === count) tr.className = "active-row";
      tr.append(
        node("th", String(n)),
        node("td", fixed(a)),
        node("td", fixed(b)),
        node("td", (diff > 0 ? "+" : "") + fixed(diff)),
        node("td", fixed(model.comparison.recurrenceRms)),
      );
      table.appendChild(tr);
    }
  }
  $("alignment-mode").addEventListener("change", () => align(), { signal });
  $("original-para").addEventListener(
    "change",
    (e) => {
      row = +e.target.value;
      align();
    },
    { signal },
  );
  $("rewrite-para").addEventListener(
    "change",
    (e) => {
      col = +e.target.value;
      align();
    },
    { signal },
  );
  $("space").addEventListener("change", () => geometry(true), { signal });
  $("resolution").addEventListener("change", () => geometry(true), { signal });
  geometry(true);
  align(true);
};

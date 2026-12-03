window.mountAtlasOrder = function mountAtlasOrder(pair) {
  const el = (id) => document.getElementById(id);
  const { order, topology } = window.ORDER_TOPOLOGY.topics[pair];
  const changes = window.PARAGRAPH_CHANGE[pair];
  const rotation = order.kind === "permutation";
  const docs = ["original", "rewrite"].map((version) =>
    window.TEXT_ATLAS.documents.find((doc) => doc.id === pair + "-" + version),
  );
  const features = window.MULTISCALE.features;
  const selectOption = (value, text) => new Option(text, value);
  const score = (n) => n.toFixed(3);
  const signed = (n) =>
    (n > 0 ? "+" : n < 0 ? "−" : "") + Math.abs(n).toFixed(2);
  const ratio = (n) => (100 * n).toFixed(2) + "%";
  const plural = (n, word) => n + " " + word + (n === 1 ? "" : "s");
  const range = (n) => Array.from({ length: n }, (_, i) => i + 1);
  const count = order.rewriteCount;
  const toNode = (tag, className, text) => {
    const node = document.createElement(tag);
    node.className = className;
    node.textContent = text;
    return node;
  };

  el("study-title").textContent = rotation
    ? "The ending becomes the opening"
    : "Three paragraphs become seventeen";
  el("lead").textContent = rotation
    ? "The surveillance example moves to the front, so a practical question now frames the argument."
    : "The rewrite gives ten paragraphs to trade-offs that originally took one.";
  const modes = rotation
    ? [
        ["best", "Best one-to-one match"],
        ["identity", "Fixed paragraph positions"],
      ]
    : [
        ["monotone", "Preserve source order"],
        ["free", "Nearest source, any order"],
      ];
  for (const [key, name] of modes) el("alignment").add(selectOption(key, name));
  for (const j of range(count))
    el("selected-para").add(selectOption(j, "Paragraph " + j));
  for (const f of features) el("feature").add(selectOption(f.key, f.label));
  el("feature").value = rotation ? "questions" : "commas";

  const wholeRates = (key) => {
    const fit = window.PARAGRAPH_CHANGE[key].meaning;
    return fit.best || fit.monotone;
  };
  const ratesHere = wholeRates(pair);
  if (rotation) {
    const questions = (text) => (text.match(/\?/g) || []).length;
    const [original, rewrite] = docs.map((doc) =>
      doc.paragraphTexts.map(questions),
    );
    const total = rewrite.reduce((sum, n) => sum + n, 0);
    el("language-finding").textContent =
      "The closing surveillance example in the original contains " +
      original.at(-1) +
      " question marks. In its new opening position it contains " +
      rewrite[0] +
      " of the rewrite’s " +
      total +
      ". The reader now encounters the problem as a series of questions.";
  } else {
    const commas = ratesHere.commas;
    el("language-finding").textContent =
      "Commas fall from " +
      commas.original.toFixed(2) +
      " to " +
      commas.rewrite.toFixed(2) +
      " per 100 words. In the ordered match, edits within paragraph groups account for a drop of " +
      Math.abs(commas.within).toFixed(2) +
      ". Changes in group length offset just " +
      commas.composition.toFixed(2) +
      " of that drop.";
  }
  const schemes = window.MULTISCALE.topics[pair].scaleCheck.schemes;
  const changeInSpread = ({ original, rewrite }) => {
    const pct = 100 * (rewrite.spread / original.spread - 1);
    return (pct < 0 ? "falls " : "rises ") + Math.abs(pct).toFixed(1) + "%";
  };
  el("scale-finding").textContent =
    "Divide each version into eight sections by word count. The average structural distance between sections " +
    changeInSpread(schemes.binSD) +
    " when features are scaled by variation between sections. " +
    "With the same sections scaled by variation between words, it " +
    changeInSpread(schemes.wordSD) +
    ". " +
    (rotation
      ? "Both measurements find greater stylistic differences across the rewrite."
      : "Whether the rewrite looks more uniform depends on how the features are weighted.");
  const ratesOther = wholeRates(rotation ? "sql" : "science");
  const aligned = features.filter(
    ({ key }) => ratesHere[key].change * ratesOther[key].change > 0,
  ).length;
  el("shared-directions").textContent =
    aligned +
    " of the " +
    features.length +
    " measured features move in the same direction in both rewrites. Both use shorter words, fewer commas per 100 words, and more first- and second-person references per 100 words. These are two AI-assisted rewrites selected for a Human detector label.";
  el("rate-table").replaceChildren(
    ...features.map(({ key, label, unit }) => {
      const tr = document.createElement("tr");
      const name = toNode("th", "", label + " · " + unit);
      name.scope = "row";
      const { original, rewrite, change } = ratesHere[key];
      tr.append(
        name,
        ...[original.toFixed(2), rewrite.toFixed(2), signed(change)].map(
          (value) => toNode("td", "", value),
        ),
      );
      return tr;
    }),
  );

  function sourceMap(model, mode) {
    if (rotation) return mode === "best" ? model.sourceAtRewrite : range(count);
    return model[mode].sourceAtRewrite;
  }

  function labels(positions) {
    const row = toNode("div", "slot-labels par-slot", "");
    for (const [name, centre] of positions) {
      const tag = toNode("span", "", name);
      tag.style.left = centre * 100 + "%";
      row.append(tag);
    }
    return row;
  }

  function renderWeave(mapping, selected) {
    const sources = range(order.originalCount);
    const topLabels = sources.map((src) => [src, (src - 0.5) / sources.length]);
    const children = sources.map((src) =>
      range(count).filter((j) => mapping[j - 1] === src),
    );
    const svgNS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("viewBox", "0 0 1000 120");
    svg.setAttribute("preserveAspectRatio", "none");
    svg.setAttribute("role", "img");
    svg.setAttribute(
      "aria-label",
      "Ribbons from " +
        order.originalCount +
        " original paragraphs to " +
        count +
        " rewrite paragraphs. Original paragraph numbers in rewrite order: " +
        mapping.join(", "),
    );
    const width = 1000 / count,
      sourceWidth = 1000 / sources.length,
      gap = 1.25;
    for (const j of [...range(count).filter((v) => v !== selected), selected]) {
      const src = mapping[j - 1];
      const group = children[src - 1],
        span = (sourceWidth - 6) / group.length;
      const a = (src - 1) * sourceWidth + 3 + group.indexOf(j) * span + gap;
      const b = (j - 1) * width + gap;
      const a1 = a + span - 2 * gap,
        b1 = b + width - 2 * gap;
      const path = document.createElementNS(svgNS, "path");
      path.setAttribute(
        "d",
        "M" +
          a +
          " 1 H" +
          a1 +
          " C" +
          a1 +
          " 59 " +
          b1 +
          " 61 " +
          b1 +
          " 119 H" +
          b +
          " C" +
          b +
          " 61 " +
          a +
          " 59 " +
          a +
          " 1 Z",
      );
      path.setAttribute(
        "fill",
        rotation
          ? src === count
            ? "#ad553c"
            : "#358385"
          : ["#387f81", "#b0863d", "#7e7097"][src - 1],
      );
      path.setAttribute("opacity", j === selected ? "1" : "0.55");
      path.setAttribute("stroke", j === selected ? "#263c37" : "none");
      path.setAttribute("vector-effect", "non-scaling-stroke");
      path.style.cursor = "pointer";
      const title = document.createElementNS(svgNS, "title");
      title.textContent = "Original " + src + " → rewrite " + j;
      path.append(title);
      path.addEventListener("click", () => {
        el("selected-para").value = j;
        el("match-details").open = true;
        renderOrder();
      });
      svg.append(path);
    }
    el("weave").replaceChildren(
      toNode(
        "div",
        "flow-label",
        "Original · labeled AI · " +
          window.PAIR_SHAPES.topics[
            pair
          ].versions.original.words.toLocaleString("en-US") +
          " words",
      ),
      labels(topLabels),
      svg,
      labels(range(count).map((j) => [j, (j - 0.5) / count])),
      toNode(
        "div",
        "flow-label",
        "Rewrite · labeled Human · " +
          window.PAIR_SHAPES.topics[pair].versions.rewrite.words.toLocaleString(
            "en-US",
          ) +
          " words",
      ),
    );
    el("weave-caption").textContent =
      "Read each row from left to right. Each numbered slot is one paragraph. Follow a ribbon to its match.";
    const src = mapping[selected - 1];
    el("selected-label").textContent =
      "Original " + src + " → rewrite " + selected;
    el("left-name").textContent = "Original · paragraph " + src;
    el("right-name").textContent = "Rewrite · paragraph " + selected;
    el("left-text").textContent = docs[0].paragraphTexts[src - 1];
    el("right-text").textContent = docs[1].paragraphTexts[selected - 1];
  }

  function readOrder(model, mode) {
    const fixed = mode === "identity";
    if (rotation) {
      el("group-finding").textContent = fixed
        ? "Fixed positions miss the rotation from last to first."
        : "A one-step rotation moves paragraph 11 to the front. The other ten stay in order.";
    } else {
      el("group-finding").textContent =
        mode === "free"
          ? "Allowing paragraphs to match out of order changes " +
            model.changedAssignments +
            " matches."
          : "A rotation preserves paragraph count. Here the three originals split into groups of 3, 4 and 10.";
    }
    el("model-head").textContent = rotation
      ? fixed
        ? "Comparing the two openings"
        : "Follow paragraph 11"
      : mode === "free"
        ? "Earlier topics return"
        : "The practical comparison expands";
    el("model-reading").textContent = rotation
      ? fixed
        ? "The original opens with a claim about secularism and science. The rewrite opens with a city’s surveillance cameras. Matching opening to opening pairs paragraphs about different things."
        : "The question of whether surveillance reduces crime now introduces the essay. Both matching methods recover this one-step rotation. With " +
          (el("model").value === "meaning" ? "meaning" : "vocabulary") +
          " matching, average similarity rises from " +
          score(model.fixedScore) +
          " at fixed positions to " +
          score(model.bestScore) +
          " after the rotation."
      : mode === "free"
        ? "With no order constraint, " +
          model.changedAssignments +
          " rewrite paragraphs switch to another source. Even late in the comparison, the rewrite returns to ideas from the earlier database definitions."
        : "The rewrite develops queries, consistency, transactions, and scaling separately, then ends with three questions. Meaning and vocabulary matching both chose this grouping from all " +
          model.candidateCount +
          " possible ordered splits.";
    const rows = rotation
      ? [
          ["Fixed-position similarity", model.fixedScore],
          ["Best assignment", model.bestScore],
          ["Runner-up assignment", model.secondBestScore],
        ]
      : [
          ["Closest-source similarity", model.free.score],
          ["Ordered similarity", model.monotone.score],
          ["Cost of preserving order", model.orderCost],
        ];
    el("fit").replaceChildren(
      ...rows.flatMap(([name, num]) => [
        toNode("dt", "", name),
        toNode("dd", "", score(num)),
      ]),
    );
    el("algebra").textContent = rotation
      ? "Number both versions from 1 to 11. The optimal map sends original i to rewrite i + 1, with 11 wrapping to 1. Its cycle notation is " +
        model.cycleNotation +
        ". Applying this map eleven times returns every index to its start. It preserves cyclic order, with ten inversions when read on a line. Both matching models select this rotation from the 39,916,800 possible one-to-one assignments."
      : "Both models choose the same groups from all 120 possible ordered splits. The assignment maps 17 rewrite positions onto 3 original positions. Each source has a consecutive group of preimages. The free fit maximizes each paragraph’s similarity independently.";
    el("category").textContent = rotation
      ? "If paragraph positions form a linear order, the optimal rotation breaks that order at the wrap. Treat the positions as a cycle and the same move is a cyclic symmetry. This describes a specific editorial operation on these paragraphs."
      : "A finite linear order can be viewed as a category with one arrow from i to j whenever i ≤ j. A monotone assignment preserves every such arrow. The fitted ordered grouping is a surjective functor between these two finite orders. Similarity scores measure how much textual evidence supports that interpretation.";
  }

  function renderRates() {
    const feat = features.find((f) => f.key === el("feature").value);
    const mode = el("alignment").value;
    const d = changes[el("model").value][mode][feat.key];
    const lines = [
      ["Whole-document change", d.change],
      ["Within matched groups", d.within],
      ["Group size change", d.composition],
    ];
    const max = Math.max(...lines.map(([, n]) => Math.abs(n)), 0.000001);
    el("rate-plot").replaceChildren(
      ...lines.map(([label, n]) => {
        const row = toNode("div", "rate-line", "");
        const rail = toNode("div", "rate-rail", "");
        const bar = toNode("span", "", "");
        const w = (49 * Math.abs(n)) / max;
        bar.style.cssText =
          "left:" +
          (n < 0 ? 50 - w : 50) +
          "%;width:" +
          w +
          "%;background:" +
          (n < 0 ? "#36757d" : "#ad553c");
        rail.append(bar);
        row.append(toNode("span", "", label), rail, toNode("b", "", signed(n)));
        return row;
      }),
      toNode(
        "p",
        "technical",
        "Negative bars extend left of zero. Positive bars extend right. Units: " +
          feat.unit +
          ".",
      ),
    );
    el("rate-name").textContent = feat.label;
    el("rate-reading").textContent =
      "The original averages " +
      d.original.toFixed(2) +
      " and the rewrite " +
      d.rewrite.toFixed(2) +
      " " +
      feat.unit +
      ". Under this alignment, edits inside groups contribute " +
      signed(d.within) +
      ", and changes in their word shares contribute " +
      signed(d.composition) +
      ".";
    const fits = Object.values(changes).flatMap((methods) =>
      Object.values(methods).map((rates) => rates[feat.key].within),
    );
    const lo = Math.min(...fits),
      hi = Math.max(...fits);
    el("rate-sensitivity").textContent =
      "Across both models and both alignment options, the within-group contribution ranges from " +
      signed(lo) +
      " to " +
      signed(hi) +
      " " +
      feat.unit +
      ".";
  }

  function renderOrder() {
    const model = order[el("model").value],
      mode = el("alignment").value;
    renderWeave(sourceMap(model, mode), Number(el("selected-para").value));
    readOrder(model, mode);
    renderRates();
  }

  function renderTopology() {
    const space = el("top-space").value,
      resolution = el("top-count").value;
    const data = topology[resolution][space];
    el("barcodes").replaceChildren(
      ...["original", "rewrite"].map((v) => {
        const series = [...data[v].bars].sort(
          (a, b) => b.persistence - a.persistence,
        );
        const panel = toNode("section", "barcode-panel", "");
        const bars = toNode("div", "bars", "");
        if (!series.length)
          bars.append(toNode("p", "", "No positive-lifetime loops"));
        series.forEach((bar, i) => {
          const mark = toNode("span", "", "");
          mark.style.left = ratio(bar.normalizedBirth);
          mark.style.width = ratio(bar.normalizedPersistence);
          mark.style.top = 12 + (70 * (i + 0.5)) / series.length + "%";
          mark.title =
            "Born " +
            ratio(bar.normalizedBirth) +
            " · dies " +
            ratio(bar.normalizedDeath) +
            " · lifetime " +
            ratio(bar.normalizedPersistence);
          mark.setAttribute("aria-label", mark.title);
          bars.append(mark);
        });
        const axis = toNode("div", "bar-axis", "");
        ["0", "0.25", "0.50", "0.75", "1"].forEach((v) =>
          axis.append(toNode("span", "", v)),
        );
        panel.append(
          toNode(
            "h3",
            "",
            v === "original"
              ? "Original · labeled AI"
              : "Rewrite · labeled Human",
          ),
          bars,
          axis,
        );
        return panel;
      }),
    );
    el("top-reading").textContent =
      "At " +
      resolution +
      " sections, the original has " +
      plural(data.original.bars.length, "loop") +
      " with positive lifetime and the rewrite has " +
      plural(data.rewrite.bars.length, "loop") +
      ". " +
      (space === "structure"
        ? "At four sections neither version has a structural loop. The short bars at finer resolutions depend on how the text is divided."
        : rotation
          ? "At eight sections the original has a semantic loop and the rewrite has none. At twelve, both have loops."
          : "A semantic loop appears in the rewrite at four and eight sections. At twelve sections both versions have loops.");
    el("h1-summary").replaceChildren(
      ...Object.keys(topology).map((n) => {
        const tr = document.createElement("tr");
        const th = document.createElement("th");
        th.scope = "row";
        th.textContent = n + " sections";
        tr.append(
          th,
          ...["original", "rewrite"].map((v) =>
            toNode("td", "", ratio(topology[n][space][v].normalizedLongest)),
          ),
        );
        return tr;
      }),
    );
  }
  for (const id of ["model", "alignment", "selected-para"])
    el(id).addEventListener("change", renderOrder);
  el("feature").addEventListener("change", renderRates);
  for (const id of ["top-space", "top-count"])
    el(id).addEventListener("change", renderTopology);
  renderOrder();
  renderTopology();
};

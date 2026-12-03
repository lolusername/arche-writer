window.mountAtlasViews = function mountAtlasViews(topic, signal) {
  "use strict";
  const data = window.PAIR_SHAPES;
  const evidence = window.ATLAS_EVIDENCE || {};
  const view = document.getElementById("view");
  if (!data) {
    view.textContent =
      "The document maps could not load. Keep the atlas data files beside this page.";
    return;
  }

  const pair = data.topics[topic];
  const versions = ["original", "rewrite"];
  const labels = { original: "Original", rewrite: "Rewrite" };
  const colors = { original: "#176484", rewrite: "#aa4c29" };
  const shortTopicName = topic === "sql" ? "SQL and NoSQL" : "Philosophy";
  const state = {
    view: "bands",
    space: "structure",
    method: "pca",
    blocks: 8,
    radius: 35,
  };
  const domain = () =>
    pair.resolutions[String(state.blocks)].spaces[state.space];
  const detail = (version) => pair.versions[version];
  const verdict = (version) =>
    evidence[pair[version + "Id"]]?.label || "Unreported";
  const byId = (id) => document.getElementById(id);
  const f = (value, digits = 2) =>
    Number(value).toLocaleString("en-US", { maximumFractionDigits: digits });
  const esc = (value) =>
    String(value ?? "").replace(
      /[&<>"']/g,
      (c) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[c],
    );
  const sourceLink = (version) =>
    "../../examples/" +
    encodeURIComponent(detail(version).path.split("/").pop());
  const dimensions = () =>
    state.space === "structure" ? "structural" : "semantic";
  const description = () =>
    state.space === "structure"
      ? "Structure measures word use and punctuation in each region."
      : "Meaning uses pretrained MiniLM embeddings to represent the content of each region.";

  function renderFigures() {
    byId("figure-scope").textContent =
      shortTopicName +
      " original and rewrite, with vector and raster downloads.";
    const items = [
      ["order", "Document signatures"],
      ["structure", "Structural reading paths"],
      ["meaning", "Semantic reading paths"],
      ["advanced", "Paragraph movement and structural change"],
    ];
    byId("gallery").innerHTML = items
      .map(([id, title]) => {
        const url = "figures/" + topic + "-" + id;
        return (
          '<article><a class="preview" href="' +
          url +
          '.svg" aria-label="Open ' +
          title +
          '"><img loading="lazy" src="' +
          url +
          '.svg" alt="' +
          title +
          " for " +
          esc(shortTopicName) +
          '"></a><div class="gallery-caption"><h3>' +
          title +
          '</h3><div><a href="' +
          url +
          '.svg" download aria-label="Download ' +
          title +
          ' as SVG">SVG ↓</a><a href="' +
          url +
          '.png" download aria-label="Download ' +
          title +
          ' as PNG">PNG ↓</a></div></div></article>'
        );
      })
      .join("");
  }

  function buttons(key, label, options) {
    return (
      '<fieldset><legend class="field-label">' +
      label +
      '</legend><div class="segmented">' +
      options
        .map(
          ([id, name]) =>
            '<button type="button" data-' +
            key +
            '="' +
            id +
            '" aria-pressed="' +
            (state[key] === id) +
            '">' +
            name +
            "</button>",
        )
        .join("") +
      "</div></fieldset>"
    );
  }
  function sectionHead(title, text, controls = true) {
    let tools = "";
    if (controls) {
      tools =
        '<div class="tools">' +
        buttons("space", "Representation", [
          ["structure", "Structure"],
          ["meaning", "Meaning"],
        ]);
      if (state.view === "path")
        tools += buttons("method", "Projection", [
          ["pca", "PCA"],
          ["umap", "UMAP"],
          ["tsne", "t-SNE"],
        ]);
      tools +=
        '<label><span class="field-label">Text regions</span><select id="blocks">' +
        [4, 8, 12]
          .map(
            (n) =>
              '<option value="' +
              n +
              '"' +
              (state.blocks === n ? " selected" : "") +
              ">" +
              n +
              "</option>",
          )
          .join("") +
        "</select></label></div>";
    }
    return (
      '<div class="section-head"><div><h2>' +
      title +
      "</h2><p>" +
      text +
      "</p></div>" +
      tools +
      "</div>"
    );
  }
  function panel(version) {
    return (
      '<figure class="plot-panel v-' +
      version +
      '"><figcaption class="panel-head"><div><h3>' +
      labels[version] +
      "</h3><p>" +
      f(detail(version).words, 0) +
      " words · " +
      f(detail(version).paragraphs, 0) +
      ' paragraphs</p></div><span class="status">Pangram · ' +
      esc(verdict(version)) +
      '</span></figcaption><div class="chart" id="plot-' +
      version +
      '"></div></figure>'
    );
  }
  const metric = (title, value) =>
    '<dl class="metric"><dt>' + title + "</dt><dd>" + value + "</dd></dl>";
  const metricsPair = (before, after, digits = 2) =>
    f(before, digits) + " → " + f(after, digits);
  const reading = (title, text, a, b) =>
    '<aside class="insight"><h3>' +
    title +
    "</h3><p>" +
    text +
    "</p>" +
    a +
    b +
    "</aside>";

  function collectiveNote() {
    return (
      "Pangram labeled the complete AI-written original " +
      verdict("original") +
      " and the complete AI-assisted rewrite " +
      verdict("rewrite") +
      "."
    );
  }
  function shapeView() {
    const d = domain();
    const [before, after] = versions.map((v) => d.versions[v].distances);
    const ends = [before[0].at(-1), after[0].at(-1)];
    const overall = versions.map((v) => d.versions[v].spread);
    const direction = Math.sign(overall[1] - overall[0]);
    const persistent = [4, 8, 12].every((count) => {
      const v = pair.resolutions[String(count)].spaces[state.space].versions;
      return Math.sign(v.rewrite.spread - v.original.spread) === direction;
    });
    const result =
      "Across the complete rewrite, regions are " +
      (direction < 0 ? "more similar" : "more varied") +
      " in " +
      (state.space === "structure" ? "structure" : "meaning") +
      " on average. " +
      (persistent
        ? "The same direction appears with 4, 8, and 12 regions."
        : "The direction depends on how many regions divide the text.");
    const check = window.MULTISCALE.topics[topic].scaleCheck.schemes;
    const changedSign =
      Math.sign(check.wordSD.spreadChange) !==
      Math.sign(check.binSD.spreadChange);
    const scaleNote =
      state.space === "structure"
        ? " At eight regions, using word-level standard deviations " +
          (changedSign ? "reverses the direction" : "preserves the direction") +
          " (" +
          metricsPair(
            check.wordSD.original.spread,
            check.wordSD.rewrite.spread,
            3,
          ) +
          ")."
        : "";
    return (
      sectionHead(
        "How the whole text holds together",
        "Each square covers one complete passage. Both axes run from the opening to the ending. Dark cells connect similar regions.",
      ) +
      '<div class="presentation">' +
      versions.map(panel).join("") +
      reading(
        "What changed",
        result + scaleNote,
        metric(
          "Mean internal distance · original → rewrite",
          metricsPair(...overall),
        ),
        metric("Opening–closing distance", metricsPair(...ends)),
      ) +
      "</div>" +
      '<div class="scale-info"><div class="scale-wrap"><strong>Distance</strong><span>0 · similar</span><i class="ramp"></i><span>' +
      f(d.maxDistance) +
      ' · different</span></div><span class="caption">Pangram labels apply to the whole AI-written original and AI-assisted rewrite.</span></div>' +
      '<details class="details"><summary>How the signatures are built</summary><p>Each document is divided into ' +
      state.blocks +
      " consecutive regions with nearly equal word counts, covering the full cleaned body. Every cell gives the Euclidean distance between two regions of that document in the original vector space. A region has zero distance from itself, which produces the dark diagonal. " +
      description() +
      " The two figures use the same scale, calibrated on these two documents. " +
      collectiveNote() +
      '</p></details><div id="architecture"></div>'
    );
  }

  function svg(w, h, name, content) {
    return (
      '<svg xmlns="http://www.w3.org/2000/svg" width="' +
      w +
      '" height="' +
      h +
      '" viewBox="0 0 ' +
      w +
      " " +
      h +
      '" role="img" aria-label="' +
      esc(name) +
      '">' +
      content +
      "</svg>"
    );
  }
  function line(x1, y1, x2, y2, extra) {
    return (
      '<line x1="' +
      x1 +
      '" y1="' +
      y1 +
      '" x2="' +
      x2 +
      '" y2="' +
      y2 +
      '" ' +
      extra +
      "/>"
    );
  }
  function text(x, y, value, anchor = "middle", cls = "tick") {
    return (
      '<text x="' +
      x +
      '" y="' +
      y +
      '" class="' +
      cls +
      '" text-anchor="' +
      anchor +
      '">' +
      esc(value) +
      "</text>"
    );
  }
  function yTitle(x, y, value) {
    return (
      '<text class="axis-title" transform="translate(' +
      x +
      " " +
      y +
      ') rotate(-90)" text-anchor="middle">' +
      esc(value) +
      "</text>"
    );
  }
  const stops = [
    "123e38",
    "416d64",
    "7ea597",
    "c2d5c4",
    "eff0d8",
    "faf7ec",
  ].map((hex) => [0, 2, 4].map((i) => parseInt(hex.slice(i, i + 2), 16)));
  function distanceColor(fraction) {
    const pos = Math.min(1, Math.max(0, fraction)) * (stops.length - 1);
    const i = Math.min(Math.floor(pos), stops.length - 2),
      mix = pos - i;
    return (
      "rgb(" +
      stops[i]
        .map((c, j) => Math.round(c + (stops[i + 1][j] - c) * mix))
        .join(",") +
      ")"
    );
  }
  function drawShape() {
    const d = domain();
    for (const version of versions) {
      const plot = byId("plot-" + version),
        matrix = d.versions[version].distances;
      const w = Math.floor(plot.clientWidth),
        compact = w < 270;
      const pad = compact
        ? { l: 31, r: 12, t: 7, b: 31 }
        : { l: 46, r: 21, t: 14, b: 42 };
      const box = Math.min(360, w - pad.l - pad.r),
        left = pad.l + (w - pad.l - pad.r - box) / 2,
        top = pad.t;
      const bounds = [
        0,
        ...pair.resolutions[String(state.blocks)].bins[version].map(
          (bin) => (bin.endWord / detail(version).words) * box,
        ),
      ];
      let content = '<g shape-rendering="crispEdges">';
      for (let i = 0; i < matrix.length; i++) {
        for (let j = 0; j < matrix.length; j++) {
          content +=
            '<rect x="' +
            (left + bounds[j]) +
            '" y="' +
            (top + bounds[i]) +
            '" width="' +
            (bounds[j + 1] - bounds[j]) +
            '" height="' +
            (bounds[i + 1] - bounds[i]) +
            '" fill="' +
            distanceColor(matrix[i][j] / (d.maxDistance || 1)) +
            '"><title>Region ' +
            (i + 1) +
            " and region " +
            (j + 1) +
            " · distance " +
            f(matrix[i][j]) +
            "</title></rect>";
        }
      }
      content +=
        '</g><rect x="' +
        left +
        '" y="' +
        top +
        '" width="' +
        box +
        '" height="' +
        box +
        '" fill="none" stroke="#9da99b" stroke-width=".6"/>';
      for (const pct of [0, 0.5, 1]) {
        content += text(
          left + pct * box,
          top + box + (compact ? 12 : 16),
          pct * 100 + "%",
        );
        content += text(left - 4, top + pct * box + 3, pct * 100 + "%", "end");
      }
      content += text(
        left + box / 2,
        top + box + (compact ? 25 : 32),
        "Reading progress",
        "middle",
        "axis-title",
      );
      content += yTitle(compact ? 7 : 10, top + box / 2, "Reading progress");
      plot.innerHTML = svg(
        w,
        top + box + pad.b,
        labels[version] +
          " full-text " +
          dimensions() +
          " distance matrix from beginning to end",
        content,
      );
    }
  }

  function pathView() {
    const d = domain(),
      p = d.projections[state.method];
    const lengths = versions.map((v) => d.versions[v].pathLength);
    const note =
      "Following the complete text in order, the rewrite travels " +
      (lengths[1] > lengths[0] ? "farther" : "a shorter distance") +
      " through " +
      dimensions() +
      " space at this resolution. The path length below uses all dimensions.";
    return (
      sectionHead(
        "One reading path per document",
        "Follow the line from the open start marker to the filled end marker. Both paths use the same axes fitted to this pair.",
      ) +
      '<div class="presentation">' +
      versions.map(panel).join("") +
      reading(
        "How far the text moves",
        note,
        metric("Full-space path length", metricsPair(...lengths)),
        metric("2D neighbor overlap", f(p.neighborOverlap * 100, 1) + "%"),
      ) +
      "</div>" +
      '<details class="details" open><summary>Reading the projection</summary><p>' +
      esc(p.settings) +
      " " +
      (state.method === "pca"
        ? "The axes show the two largest directions of variation in this pair. The percentages give the variance each captures."
        : "The projection emphasizes nearby regions. Long-range gaps and angles depend on the projection settings.") +
      " The line connects contiguous regions from the first word to the last. Each path represents the complete document. " +
      description() +
      "</p></details>"
    );
  }

  function ticks(low, high, n) {
    const rough = (high - low) / n;
    if (!(rough > 0)) return [low];
    const power = 10 ** Math.floor(Math.log10(rough));
    const step = [1, 2, 2.5, 5, 10]
      .map((v) => v * power)
      .find((v) => v >= rough);
    const result = [];
    for (let i = Math.ceil(low / step); i <= Math.floor(high / step); i++)
      result.push(i === 0 ? 0 : i * step);
    return result;
  }
  function drawPaths() {
    const d = domain(),
      proj = d.projections[state.method];
    const all = versions.flatMap((v) => d.versions[v].coords[state.method]);
    const xx = all.map((p) => p[0]),
      yy = all.map((p) => p[1]);
    const midX = (Math.max(...xx) + Math.min(...xx)) / 2,
      midY = (Math.max(...yy) + Math.min(...yy)) / 2;
    for (const v of versions) {
      const plot = byId("plot-" + v),
        w = Math.floor(plot.clientWidth),
        compact = w < 270;
      const h = Math.max(156, Math.min(360, w * 0.88)),
        left = compact ? 27 : 45,
        right = w - (compact ? 7 : 14),
        top = compact ? 9 : 12,
        bottom = h - (compact ? 30 : 42);
      const units =
        1.22 *
        Math.max(
          (Math.max(...xx) - Math.min(...xx)) / (right - left),
          (Math.max(...yy) - Math.min(...yy)) / (bottom - top),
          Number.EPSILON,
        );
      const x = (v) => (left + right) / 2 + (v - midX) / units,
        y = (v) => (top + bottom) / 2 - (v - midY) / units;
      const halfX = ((right - left) * units) / 2,
        halfY = ((bottom - top) * units) / 2;
      let content = "";
      for (const t of ticks(midX - halfX, midX + halfX, compact ? 3 : 5)) {
        content +=
          line(x(t), top, x(t), bottom, 'class="gridline"') +
          text(x(t), bottom + 13, f(t));
      }
      for (const t of ticks(midY - halfY, midY + halfY, compact ? 3 : 5)) {
        content +=
          line(left, y(t), right, y(t), 'class="gridline"') +
          text(left - 4, y(t) + 3, f(t), "end");
      }
      content +=
        line(left, top, left, bottom, 'class="axisline"') +
        line(left, bottom, right, bottom, 'class="axisline"');
      content +=
        text((left + right) / 2, h - 4, proj.axes[0], "middle", "axis-title") +
        yTitle(compact ? 7 : 10, (top + bottom) / 2, proj.axes[1]);
      const coords = d.versions[v].coords[state.method],
        points = coords.map((p) => [x(p[0]), y(p[1])]);
      for (let i = 1; i < points.length; i++) {
        const [x1, y1] = points[i - 1],
          [x2, y2] = points[i];
        const alpha = 0.42 + (0.58 * i) / (points.length - 1);
        content += line(
          x1,
          y1,
          x2,
          y2,
          'stroke="' +
            colors[v] +
            '" stroke-width="2" opacity="' +
            alpha +
            '" stroke-linecap="round"',
        );
        // Mid-segment arrows make the reading direction visible at crossings.
        const dx = x2 - x1,
          dy = y2 - y1,
          length = Math.hypot(dx, dy);
        if (length > (compact ? 16 : 24)) {
          const cx = (x1 + x2) / 2,
            cy = (y1 + y2) / 2,
            ux = dx / length,
            uy = dy / length,
            size = compact ? 2.6 : 3.5;
          const arrow = [
            [cx + ux * size, cy + uy * size],
            [
              cx - ux * size - uy * size * 0.8,
              cy - uy * size + ux * size * 0.8,
            ],
            [
              cx - ux * size + uy * size * 0.8,
              cy - uy * size - ux * size * 0.8,
            ],
          ];
          content +=
            '<polygon points="' +
            arrow.map((p) => p.join(",")).join(" ") +
            '" fill="' +
            colors[v] +
            '"/>';
        }
      }
      [points[0], points.at(-1)].forEach(([cx, cy], i) => {
        content +=
          '<circle cx="' +
          cx +
          '" cy="' +
          cy +
          '" r="' +
          (compact ? 3.3 : 4.6) +
          '" fill="' +
          (i ? colors[v] : "#fffefa") +
          '" stroke="' +
          colors[v] +
          '" stroke-width="1.8"><title>' +
          (i ? "End" : "Start") +
          "</title></circle>";
      });
      plot.innerHTML = svg(
        w,
        h,
        labels[v] + " whole-document reading trajectory in " + proj.name,
        content,
      );
    }
  }

  function profileView() {
    const rows = [
      ["Body words", ...versions.map((v) => f(detail(v).words, 0))],
      ["Paragraphs", ...versions.map((v) => f(detail(v).paragraphs, 0))],
      [
        "Average paragraph length · words",
        ...versions.map((v) => f(detail(v).words / detail(v).paragraphs, 1)),
      ],
      ...data.features.map((feat) => [
        esc(feat.label) + " · " + esc(feat.unit),
        ...versions.map((v) => f(detail(v).profile[feat.key])),
      ]),
      ["Pangram verdict on full text", ...versions.map((v) => esc(verdict(v)))],
      [
        "Share labeled Human in study",
        ...versions.map((v) => {
          const value = evidence[pair[v + "Id"]]?.humanPercent;
          return value == null ? "Unreported" : f(value, 1) + "%";
        }),
      ],
      [
        "Source document",
        ...versions.map(
          (v) =>
            '<a href="' +
            sourceLink(v) +
            '">Read ' +
            labels[v].toLowerCase() +
            " ↗</a>",
        ),
      ],
    ];
    return (
      sectionHead(
        "A profile of the complete text",
        "These measurements use all words in each document and stay the same at every regional resolution.",
        false,
      ) +
      '<div class="profile-block"><div class="table-scroll" role="region" aria-label="Whole-text comparison" tabindex="0"><table><thead><tr><th scope="col">Measure</th><th scope="col">Original</th><th scope="col">Rewrite</th></tr></thead><tbody>' +
      rows
        .map(
          ([label, a, b]) =>
            '<tr><th scope="row">' +
            label +
            "</th><td>" +
            a +
            "</td><td>" +
            b +
            "</td></tr>",
        )
        .join("") +
      '</tbody></table></div></div><p class="caption">Whole-document MiniLM cosine similarity is <strong>' +
      f(pair.wholeSemanticCosine, 3) +
      "</strong> on a scale from −1 to 1. A value near 1 indicates similar directions in the model’s semantic space. " +
      collectiveNote() +
      ' <a href="' +
      esc(evidence[pair.originalId]?.sourceHref || "#methods") +
      '">Study record ↗</a></p>' +
      '<details class="details"><summary>Measurement definitions</summary>' +
      data.features
        .map(
          (feat) =>
            "<p><strong>" +
            esc(feat.label) +
            ".</strong> " +
            esc(feat.description) +
            "</p>",
        )
        .join("") +
      "</details>"
    );
  }
  function topologyView() {
    return (
      sectionHead(
        "How the document connects",
        "Increase the distance until each text becomes one connected group. Each curve summarizes all regions of one complete passage.",
      ) +
      '<div class="topology-layout"><div class="topology-panel"><div class="topology-plot" id="topology-plot"></div>' +
      '<label>Distance threshold <input id="radius" type="range" min="0" max="100" step="1" value="' +
      state.radius +
      '"><output id="radius-out" for="radius"></output></label>' +
      '<div class="keyline"><i class="line"></i> Original · solid <i class="line rewrite"></i> Rewrite · dashed</div></div>' +
      '<aside class="insight" id="groups"></aside></div><p class="caption">Zero-dimensional persistent homology (H₀) counts the connected components of the document’s regions. Regions link whenever their full-dimensional distance is at or below the threshold. A chain of links can connect distant parts of the passage. This summary uses every region and disregards their order. <a href="#loops">Inspect the loop lifetimes</a></p>'
    );
  }
  function drawTopology() {
    const d = domain(),
      plot = byId("topology-plot");
    const w = Math.max(195, Math.floor(plot.clientWidth)),
      h = Math.min(330, Math.max(220, w * 0.43)),
      l = 39,
      r = w - 15,
      t = 12,
      b = h - 40;
    const x = (n) => l + ((r - l) * n) / d.maxDistance,
      y = (n) => b - ((b - t) * n) / state.blocks;
    let content = "";
    for (const value of ticks(0, d.maxDistance, 5)) {
      content +=
        line(x(value), t, x(value), b, 'class="gridline"') +
        text(x(value), b + 14, f(value));
    }
    for (const value of ticks(0, state.blocks, 4).filter(Number.isInteger)) {
      content +=
        line(l, y(value), r, y(value), 'class="gridline"') +
        text(l - 6, y(value) + 3, value, "end");
    }
    const threshold = (state.radius / 100) * d.maxDistance,
      counts = {};
    for (const v of versions) {
      let count = state.blocks;
      const path = [[x(0), y(count)]];
      const deaths = d.versions[v].h0Deaths;
      for (const death of deaths) {
        path.push([x(death), y(count)], [x(death), y(--count)]);
      }
      path.push([x(d.maxDistance), y(count)]);
      content +=
        '<polyline fill="none" points="' +
        path.map((p) => p.join(",")).join(" ") +
        '" stroke="' +
        colors[v] +
        '" stroke-width="2.3"' +
        (v === "rewrite" ? ' stroke-dasharray="6 3"' : "") +
        "/>";
      counts[v] =
        state.blocks - deaths.filter((death) => death <= threshold).length;
    }
    content +=
      line(
        x(threshold),
        t,
        x(threshold),
        b,
        'stroke="#606c65" stroke-dasharray="2 3"',
      ) +
      text((l + r) / 2, h - 4, "Distance threshold", "middle", "axis-title") +
      yTitle(10, (t + b) / 2, "Connected groups");
    plot.innerHTML = svg(
      w,
      h,
      "Number of connected groups across the complete original and rewrite",
      content,
    );
    byId("radius-out").value = f(threshold);
    byId("radius").setAttribute(
      "aria-valuetext",
      f(threshold) + " distance units",
    );
    byId("groups").innerHTML =
      "<h3>At this threshold</h3><p>One group means every region connects to the rest of the document through a chain of links.</p>" +
      metric("Original groups", counts.original) +
      metric("Rewrite groups", counts.rewrite);
  }
  function draw() {
    if (!view.isConnected || !view.clientWidth) return;
    if (state.view === "shape") drawShape();
    if (state.view === "path") drawPaths();
    if (state.view === "topology") drawTopology();
  }
  function render() {
    tabs.querySelectorAll("[data-view]").forEach((tab) => {
      const active = tab.dataset.view === state.view;
      tab.setAttribute("aria-selected", String(active));
      tab.tabIndex = active ? 0 : -1;
    });
    view.setAttribute("aria-labelledby", "tab-" + state.view);
    const views = {
      bands: () => '<div id="reading-bands"></div>',
      shape: shapeView,
      path: pathView,
      profile: profileView,
      topology: topologyView,
    };
    view.innerHTML = views[state.view]();
    if (state.view === "bands")
      window.mountReadingBands(byId("reading-bands"), topic);
    draw();
    if (state.view === "shape")
      window.drawArchitecture(byId("architecture"), topic);
  }
  const tabs = view.parentElement.querySelector(".tabs");
  tabs.addEventListener("click", (e) => {
    const tab = e.target.closest("[data-view]");
    if (tab) {
      state.view = tab.dataset.view;
      render();
    }
  });
  tabs.addEventListener("keydown", (e) => {
    if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) return;
    e.preventDefault();
    const buttons = [...tabs.querySelectorAll("button")],
      at = buttons.indexOf(document.activeElement);
    const i =
      e.key === "Home"
        ? 0
        : e.key === "End"
          ? buttons.length - 1
          : (at + (e.key === "ArrowRight" ? 1 : -1) + buttons.length) %
            buttons.length;
    buttons[i].focus();
    buttons[i].click();
  });
  view.addEventListener("click", (e) => {
    const button = e.target.closest("button");
    if (!button) return;
    for (const key of ["space", "method"]) {
      if (!button.dataset[key]) continue;
      state[key] = button.dataset[key];
      render();
      view
        .querySelector("[data-" + key + '="' + state[key] + '"]')
        .focus({ preventScroll: true });
      return;
    }
  });
  view.addEventListener("change", (e) => {
    if (e.target.id === "blocks") {
      state.blocks = Number(e.target.value);
      render();
      byId("blocks").focus({ preventScroll: true });
    }
  });
  view.addEventListener("input", (e) => {
    if (e.target.id === "radius") {
      state.radius = Number(e.target.value);
      drawTopology();
    }
  });
  let lastWidth = 0,
    frame;
  const scheduleDraw = () => {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(draw);
  };
  const observer = new ResizeObserver(([entry]) => {
    const width = entry.contentRect.width;
    if (Math.abs(width - lastWidth) < 0.5) return;
    lastWidth = width;
    scheduleDraw();
  });
  observer.observe(view);
  for (let parent = view.parentElement; parent; parent = parent.parentElement) {
    if (parent.tagName === "DETAILS")
      parent.addEventListener("toggle", scheduleDraw, { signal });
  }
  signal.addEventListener(
    "abort",
    () => {
      observer.disconnect();
      cancelAnimationFrame(frame);
    },
    { once: true },
  );
  renderFigures();
  render();
};

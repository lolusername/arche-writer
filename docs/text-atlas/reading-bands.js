(() => {
  "use strict";
  const versions = ["original", "rewrite"];
  const names = {
    original: "Original",
    rewrite: "Rewrite",
    difference: "Change",
  };
  const shortLabels = {
    unitLength: "Unit length",
    wordLength: "Word length",
    commas: "Commas",
    internalStops: "Colons / semicolons",
    articles: "Articles",
    participants: "First / second person",
    coordinators: "Coordinating words",
    subordinators: "Subordinating words",
    relationWords: "Relation words",
    questions: "Questions",
  };
  const levels = {
    2: "Halves",
    4: "Quarters",
    8: "Eighths",
    16: "Sixteenths",
    32: "Thirty-seconds",
  };
  const esc = (value) =>
    String(value).replace(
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
  const format = (number, digits = 1) =>
    number.toLocaleString("en-US", { maximumFractionDigits: digits });
  const percent = (ratio, digits = 1) => format(ratio * 100, digits) + "%";
  const savedState = new Map();

  window.mountReadingBands = function mountReadingBands(root, topic) {
    const data = window.MULTISCALE;
    if (!data) {
      root.textContent =
        "The reading bands need multiscale-data.js in the atlas folder.";
      return;
    }
    const pair = data.topics[topic];
    const docs = window.PAIR_SHAPES.topics[topic];
    const features = data.features;
    const featureIndex = new Map(
      features.map((feature, i) => [feature.key, i]),
    );
    // Every feature has one vertical scale across both documents and all resolutions.
    const amplitudes = features.map((_, i) =>
      Math.max(
        Number.EPSILON,
        ...Object.values(pair.resolutions).flatMap((r) =>
          versions.flatMap((v) =>
            r.versions[v].z.map((row) => Math.abs(row[i])),
          ),
        ),
      ),
    );
    const scaleComparison = pair.scaleCheck.schemes;
    const alternative = scaleComparison.wordSD;
    const reversed =
      Math.sign(alternative.spreadChange) !==
      Math.sign(scaleComparison.binSD.spreadChange);
    const scaleText =
      "At eight matched regions, scaling features by word-level variation " +
      (reversed ? "reverses" : "preserves") +
      " the direction of the spread change seen with region-level scaling. Mean distance is " +
      format(scaleComparison.binSD.original.spread, 3) +
      " → " +
      format(scaleComparison.binSD.rewrite.spread, 3) +
      " on the region scale and " +
      format(alternative.original.spread, 3) +
      " → " +
      format(alternative.rewrite.spread, 3) +
      " on the word scale.";
    const state = savedState.get(topic) || {
      size: 16,
      feature: "all",
      signal: "difference",
      level: null,
    };
    savedState.set(topic, state);

    function selectOptions(options, value) {
      return options
        .map(
          ([key, label]) =>
            '<option value="' +
            esc(key) +
            '"' +
            (String(key) === String(value) ? " selected" : "") +
            ">" +
            esc(label) +
            "</option>",
        )
        .join("");
    }

    // Each interval is constant at its measured mean. Vertical edges mark change.
    function strip(values, amplitude, scale, label) {
      const mid = 13;
      const h = (z) => mid - (11.7 * z) / amplitude;
      const step = 1000 / values.length;
      let path = "M0 " + h(values[0]);
      for (let i = 0; i < values.length; i++) {
        if (i) path += " V" + h(values[i]);
        path += " H" + step * (i + 1);
      }
      const guides = [];
      if (scale) {
        for (let n = 1; n < scale; n++)
          guides.push(
            '<line class="band-guide" x1="' +
              (n * 1000) / scale +
              '" x2="' +
              (n * 1000) / scale +
              '" y1="0" y2="26"/>',
          );
      }
      return (
        '<svg class="band-strip" viewBox="0 0 1000 26" preserveAspectRatio="none" role="img" aria-label="' +
        esc(label) +
        '"><line class="band-baseline" x1="0" x2="1000" y1="13" y2="13"/><path class="band-fill" d="' +
        path +
        ' V13 H0 Z"/><path class="band-outline" d="' +
        path +
        '"/>' +
        guides.join("") +
        "</svg>"
      );
    }

    function score(version, r) {
      const doc = docs.versions[version];
      const verdict = window.ATLAS_EVIDENCE[doc.id].label;
      const rows = features
        .map((feature, i) => {
          const name = shortLabels[feature.key] || feature.label;
          const values = r.versions[version].z.map((region) => region[i]);
          const description =
            names[version] + ", " + feature.label + " from opening to end";
          return (
            '<button type="button" class="band-track" data-feature="' +
            esc(feature.key) +
            '" data-version="' +
            version +
            '" aria-pressed="' +
            (state.feature === feature.key) +
            '" aria-label="Inspect ' +
            esc(feature.label) +
            " in the " +
            version +
            '"><span class="band-name">' +
            esc(name) +
            "</span>" +
            strip(values, amplitudes[i], state.level, description) +
            "</button>"
          );
        })
        .join("");
      return (
        '<figure class="band-panel band-' +
        version +
        '"><figcaption class="panel-head"><div><h3>' +
        names[version] +
        "</h3><p>" +
        format(doc.words, 0) +
        " words · " +
        doc.paragraphs +
        ' paragraphs</p></div><span class="status">Pangram · ' +
        esc(verdict) +
        "</span></figcaption>" +
        '<div class="band-tracks">' +
        rows +
        '</div><div class="band-axis" aria-label="Reading progress"><span>0%</span><span>Reading progress</span><span>100%</span></div></figure>'
      );
    }

    function breakdown(r, feature) {
      const signal =
        state.signal === "difference" ? r.difference : r.versions[state.signal];
      const index = feature ? featureIndex.get(feature.key) : null;
      const buckets = signal.levels.map((level) => ({
        n: level.partitions,
        energy: feature ? level.byFeature[index] : level.energy,
      }));
      const total = buckets.reduce((sum, b) => sum + b.energy, 0);
      for (const b of buckets) b.share = total > 0 ? b.energy / total : 0;
      const picked = buckets.find((b) => b.n === state.level);
      const highest = buckets.reduce((a, b) => (a.energy >= b.energy ? a : b));
      const focus = picked || highest;
      const title =
        state.signal === "difference"
          ? "Scale of the change"
          : "Scale of the " + state.signal;
      const what =
        state.signal === "difference" ? "rewrite change" : "variation";
      const featureName = feature
        ? feature.label.toLowerCase()
        : "all features";
      const coverage =
        signal.wordEnergy > 0
          ? percent(signal.resolvedEnergy / signal.wordEnergy)
          : "0%";
      const intro =
        state.signal === "difference"
          ? "The bars show where the rewrite shifts the pattern across the passage."
          : "The bars show whether this version’s features vary over broad or fine parts of the passage.";
      const status =
        total === 0
          ? "This track is constant at this resolution."
          : percent(focus.share) +
            " of the resolved " +
            what +
            " for " +
            featureName +
            " lies at the " +
            levels[focus.n].toLowerCase() +
            " scale.";
      const buttons = buckets
        .map(
          (b) =>
            '<button type="button" class="energy-row" data-level="' +
            b.n +
            '" aria-pressed="' +
            (state.level === b.n) +
            '" aria-label="Inspect ' +
            levels[b.n] +
            ", " +
            percent(b.share) +
            ' of resolved energy"><span>' +
            levels[b.n] +
            '</span><i class="energy-track"><i style="width:' +
            b.share * 100 +
            '%"></i></i><strong>' +
            percent(b.share) +
            "</strong></button>",
        )
        .join("");
      return (
        '<aside class="energy-panel"><h3>' +
        title +
        "</h3><p>" +
        intro +
        '</p><label class="energy-type"><span>Analyze</span><select id="band-signal">' +
        selectOptions(
          [
            ["difference", "Rewrite change"],
            ["original", "Original"],
            ["rewrite", "Rewrite"],
          ],
          state.signal,
        ) +
        "</select></label>" +
        '<div class="energy-label">Share of resolved energy</div><div class="energy-rows">' +
        buttons +
        '</div><p class="level-readout" aria-live="polite">' +
        status +
        "</p>" +
        '<p class="energy-guide">At the ' +
        levels[focus.n].toLowerCase() +
        " scale, each adjacent pair of " +
        Math.round(10000 / focus.n) / 100 +
        "% spans is compared. Across all features, this resolution captures " +
        coverage +
        " of the word-level centered " +
        what +
        ".</p></aside>"
      );
    }

    function inspect(r, feature) {
      if (!feature) {
        const change = r.difference;
        const peak = change.peak;
        const target = features[featureIndex.get(peak.featureKey)];
        const coverage =
          change.wordEnergy > 0
            ? percent(change.resolvedEnergy / change.wordEnergy)
            : "0%";
        return (
          '<div class="band-readout"><strong>Strongest local contrast</strong><p>' +
          esc(target.label) +
          " contributes the largest individual Haar contrast in the rewrite change. It spans " +
          percent(peak.start, 1) +
          "–" +
          percent(peak.end, 1) +
          " of the text and accounts for " +
          percent(peak.share) +
          " of the resolved change energy. " +
          "At " +
          state.size +
          " regions, the bands capture " +
          coverage +
          " of the full word-level variation in the centered change signal.</p></div>"
        );
      }
      const idx = featureIndex.get(feature.key);
      const actual = versions.map((v) => docs.versions[v].profile[feature.key]);
      const highs = versions.map((v) => {
        const track = r.versions[v].raw.map((region) => region[idx]);
        const at = track.indexOf(Math.max(...track));
        return (
          names[v] +
          " peaks at " +
          format(track[at], 2) +
          " in the " +
          percent(at / state.size) +
          "–" +
          percent((at + 1) / state.size) +
          " interval"
        );
      });
      return (
        '<div class="band-readout"><strong>' +
        esc(feature.label) +
        "</strong><p>The whole-text mean changes from " +
        format(actual[0], 2) +
        " to " +
        format(actual[1], 2) +
        " " +
        esc(feature.unit) +
        ". " +
        highs.join(". ") +
        ". " +
        esc(feature.description) +
        '</p><button type="button" id="all-tracks">Show all features</button></div>'
      );
    }

    function render(focusSelector) {
      const r = pair.resolutions[String(state.size)];
      const feature = features.find((f) => f.key === state.feature);
      root.innerHTML =
        '<div class="section-head band-heading"><div><h2>Reading bands</h2><p>Read each band from the first word to the last. Above its center line, the feature is higher than that document’s average. Select a track to compare it.</p></div>' +
        '<div class="band-controls"><label><span class="field-label">Inspect feature</span><select id="band-feature">' +
        selectOptions(
          [["all", "All features"], ...features.map((f) => [f.key, f.label])],
          state.feature,
        ) +
        "</select></label>" +
        '<label><span class="field-label">Text regions</span><select id="band-resolution">' +
        selectOptions(
          [4, 8, 16, 32].map((n) => [n, n]),
          state.size,
        ) +
        "</select></label></div></div>" +
        '<div class="band-workspace">' +
        versions.map((v) => score(v, r)).join("") +
        breakdown(r, feature) +
        "</div>" +
        '<p class="band-note">Each feature uses the same vertical scale in both versions. Pangram labeled the complete AI-written original and AI-assisted rewrite.</p>' +
        inspect(r, feature) +
        '<details class="details"><summary>How to read the scales and energy</summary><p>Each feature follows relative word position through the whole document. Values are centered on that document’s own mean and divided by a shared word-level standard deviation for this pair. The track height is fixed separately for each feature across both documents and all four resolutions.</p>' +
        "<p>The Haar decomposition compares the two halves of the text, then adjacent quarters, eighths and finer intervals. Each bar shows the squared contrasts at one scale divided by their sum at the displayed resolution. The rewrite-change signal subtracts the original centered track from the rewrite at matching progress. This removes any constant whole-text shift in the feature. Variation within the finest displayed intervals remains unresolved.</p><p>" +
        esc(scaleText) +
        "</p></details>";
      if (focusSelector)
        root.querySelector(focusSelector)?.focus({ preventScroll: true });
    }
    root.addEventListener("change", (event) => {
      const id = event.target.id;
      if (id === "band-resolution") {
        state.size = Number(event.target.value);
        if (state.level > state.size) state.level = null;
      } else if (id === "band-feature") state.feature = event.target.value;
      else if (id === "band-signal") state.signal = event.target.value;
      else return;
      render("#" + id);
    });
    root.addEventListener("click", (event) => {
      const row = event.target.closest("button");
      if (!row) return;
      if (row.dataset.feature) {
        state.feature =
          state.feature === row.dataset.feature ? "all" : row.dataset.feature;
        render(
          '[data-feature="' +
            row.dataset.feature +
            '"][data-version="' +
            row.dataset.version +
            '"]',
        );
      } else if (row.dataset.level) {
        const n = Number(row.dataset.level);
        state.level = state.level === n ? null : n;
        render('[data-level="' + n + '"]');
      } else if (row.id === "all-tracks") {
        state.feature = "all";
        render("#band-feature");
      }
    });
    render();
  };
})();

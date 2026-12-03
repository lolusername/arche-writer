(() => {
  const main = document.getElementById("comparison");
  const template = document.getElementById("pair-template");
  const chooser = document.querySelector(".pair-nav");
  let activePair, controller;

  function drawRhythm(pair) {
    const series = window.MULTISCALE.topics[pair].resolutions[16];
    const peak = series.difference.peak;
    const feature = window.MULTISCALE.features.findIndex(
      (f) => f.key === peak.featureKey,
    );
    const count = series.versions.original.raw.length;
    const values = (v) => series.versions[v].raw.map((row) => row[feature]);
    const original = values("original"),
      rewrite = values("rewrite");
    const first = Math.round(peak.start * count),
      last = Math.round(peak.end * count);
    const mid = (first + last) / 2;
    const mean = (a, i, j) =>
      a.slice(i, j).reduce((s, v) => s + v, 0) / (j - i);
    const halves = (a) => [
      mean(a, first, mid).toFixed(1),
      mean(a, mid, last).toFixed(1),
    ];
    const transition = (values) => {
      const [before, after] = halves(values);
      return (
        (Number(after) < Number(before) ? "falls" : "rises") +
        " from " +
        before +
        " to " +
        after
      );
    };
    const interval = peak.start * 100 + "% to " + peak.end * 100 + "%";
    document.getElementById("rhythm-reading").textContent =
      "The largest contrast in the 16-section analysis spans " +
      interval +
      " of reading progress. Across the two halves of that span, average unit length " +
      transition(original) +
      " words in the original and " +
      transition(rewrite) +
      " in the rewrite.";
    const left = 28,
      right = 506,
      bottom = 99,
      top = 9;
    const ceiling = Math.ceil(Math.max(...original, ...rewrite) / 10) * 10;
    const x = (i) => left + ((right - left) * i) / count;
    const y = (v) => bottom - ((bottom - top) * v) / ceiling;
    // Keep flat intervals and their exact transitions visible, with the same y scale for both texts.
    const trace = (arr) =>
      arr
        .map(
          (v, i) => (i ? "V" + y(v) : "M" + left + " " + y(v)) + "H" + x(i + 1),
        )
        .join(" ");
    const rules = [0, ceiling / 2, ceiling]
      .map(
        (n) =>
          '<path class="rhythm-guide" d="M' +
          left +
          " " +
          y(n) +
          "H" +
          right +
          '"/>' +
          '<text x="19" y="' +
          (y(n) + 4) +
          '" text-anchor="end">' +
          n +
          "</text>",
      )
      .join("");
    const axis = [
      [left, "start", "Start"],
      [(left + right) / 2, "middle", "50%"],
      [right, "end", "End"],
    ]
      .map(
        ([at, align, label]) =>
          '<text x="' +
          at +
          '" y="116" text-anchor="' +
          align +
          '">' +
          label +
          "</text>",
      )
      .join("");
    document.getElementById("rhythm-plot").innerHTML =
      '<div class="trace-legend"><span>Original</span><span>Rewrite</span><span>Highlighted span</span></div>' +
      '<svg role="img" aria-label="Word-weighted unit length across both complete texts. Highlighted reading interval from ' +
      interval +
      '." viewBox="0 0 516 122">' +
      '<rect class="peak-span" x="' +
      x(first) +
      '" y="' +
      top +
      '" width="' +
      (x(last) - x(first)) +
      '" height="' +
      (bottom - top) +
      '"/>' +
      rules +
      '<path class="trace original" d="' +
      trace(original) +
      '"/><path class="trace rewrite" d="' +
      trace(rewrite) +
      '"/>' +
      axis +
      "</svg>";
  }

  function showPair(pair) {
    if (activePair === pair) return;
    activePair = pair;
    controller?.abort();
    controller = new AbortController();
    main.replaceChildren(template.content.cloneNode(true));
    for (const button of chooser.querySelectorAll("[data-pair]")) {
      button.setAttribute("aria-pressed", String(button.dataset.pair === pair));
    }
    window.mountAtlasOrder(pair);
    window.mountVectorView(pair);
    window.mountTopologyView(pair);
    drawRhythm(pair);
    for (const ext of ["svg", "png"]) {
      document.getElementById("save-" + ext).href =
        "figures/" + pair + "-shape." + ext;
    }
    document.title =
      (pair === "sql" ? "SQL and NoSQL" : "Philosophy") +
      " · Rewrite comparison";
    const more = document.getElementById("more-analysis");
    let initialized = false;
    const mountDetails = () => {
      if (!more.open || initialized) return;
      window.mountAtlasViews(pair, controller.signal);
      window.mountAtlasMethods(pair, controller.signal);
      initialized = true;
    };
    more.addEventListener("toggle", mountDetails, {
      signal: controller.signal,
    });
  }

  function revealAnchor() {
    const id = location.hash.slice(1);
    if (!id || id.startsWith("pair=")) return;
    const target = document.getElementById(id);
    if (!target) return;
    for (let node = target; node; node = node.parentElement) {
      if (node.tagName === "DETAILS") node.open = true;
    }
    if (target.isConnected)
      requestAnimationFrame(() => target.scrollIntoView());
  }

  function restore() {
    const url = new URL(location.href);
    const fallbackPair = new URLSearchParams(url.hash.slice(1)).get("pair");
    showPair(
      (fallbackPair || url.searchParams.get("pair")) === "science"
        ? "science"
        : "sql",
    );
    revealAnchor();
  }

  chooser.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-pair]");
    if (!button || button.dataset.pair === activePair) return;
    const pair = button.dataset.pair;
    const url = new URL(location.href);
    url.searchParams.set("pair", pair);
    url.hash = "";
    try {
      history.pushState(null, "", url);
    } catch (err) {
      // Some browsers only permit fragment history changes on file URLs.
      if (location.protocol !== "file:" || err.name !== "SecurityError")
        throw err;
      location.hash = "pair=" + pair;
    }
    showPair(pair);
  });
  window.addEventListener("popstate", restore);
  window.addEventListener("hashchange", restore);
  main.addEventListener("click", (event) => {
    const anchor = event.target.closest('a[href^="#"]');
    if (anchor && location.hash === anchor.getAttribute("href")) revealAnchor();
  });
  restore();
})();

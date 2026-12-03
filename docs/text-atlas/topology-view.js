window.mountTopologyView = function mountTopologyView(pair) {
  const display = document.getElementById("tda-display");
  const caption = document.getElementById("tda-caption");
  const count = document.getElementById("tda-count");
  const topology = window.ORDER_TOPOLOGY.topics[pair].topology;
  const versions = [
    ["original", "Original · AI", "var(--chart-ink, #266e72)"],
    ["rewrite", "Rewrite · Human", "var(--chart-rust, #a74f34)"],
  ];
  const percent = (ratio) => (100 * ratio).toFixed(1) + "%";

  function svgElement(name, attrs, text = "") {
    const node = document.createElementNS("http://www.w3.org/2000/svg", name);
    for (const [key, value] of Object.entries(attrs))
      node.setAttribute(key, value);
    node.textContent = text;
    return node;
  }

  function chartRow(bars, color, name) {
    const height = Math.max(1, bars.length) * 19;
    const svg = svgElement("svg", {
      width: "100%",
      height,
      "aria-hidden": "true",
    });
    svg.style.height = height + "px";
    for (const tick of [0, 25, 50, 75, 100]) {
      svg.append(
        svgElement("line", {
          x1: tick + "%",
          x2: tick + "%",
          y1: 0,
          y2: height,
          stroke: "var(--rule, #d3d9d1)",
          "stroke-width": 1,
        }),
      );
    }
    if (!bars.length) {
      svg.append(
        svgElement(
          "text",
          { x: "3%", y: 14, fill: "var(--muted, #58645d)", "font-size": 12 },
          "No persistent loop",
        ),
      );
    }
    bars.forEach((bar, i) => {
      const y = 10 + i * 19;
      const start = 100 * bar.normalizedBirth + "%";
      const end = 100 * bar.normalizedDeath + "%";
      const range =
        (100 * bar.normalizedBirth).toFixed(1) +
        "–" +
        percent(bar.normalizedDeath);
      const group = svgElement("g", {});
      group.append(
        svgElement(
          "title",
          {},
          name + ", loop " + (i + 1) + ", " + range + " of the shared diameter",
        ),
      );
      group.append(
        svgElement("line", {
          x1: start,
          x2: end,
          y1: y,
          y2: y,
          stroke: color,
          "stroke-width": 5,
          "stroke-linecap": "butt",
        }),
      );
      group.append(
        svgElement(
          "text",
          {
            x: start,
            dx: -5,
            y: y + 4,
            "text-anchor": "end",
            fill: "var(--ink, #28352e)",
            "font-size": 11,
          },
          range,
        ),
      );
      svg.append(group);
    });
    return svg;
  }

  function finding(n) {
    const metrics = topology[n].meaning;
    const o = metrics.original.bars.length,
      r = metrics.rewrite.bars.length;
    if (o === 0 && r === 0) return "neither version has a loop";
    if (o === r)
      return "both versions have " + o + (o === 1 ? " loop" : " loops");
    if (!o || !r) {
      const total = o || r;
      return (
        "only the " +
        (o ? "original" : "rewrite") +
        " has " +
        (total === 1 ? "a loop" : total + " loops")
      );
    }
    return "the original has " + o + " loops and the rewrite has " + r;
  }

  function render() {
    const selected = count.value;
    const columns = document.createElement("div");
    Object.assign(columns.style, {
      display: "grid",
      gridTemplateColumns: "max-content minmax(0, 1fr)",
      gap: "5px 12px",
      alignItems: "center",
      padding: "2px 0",
    });
    const summary = [];
    for (const [key, label, color] of versions) {
      const bars = topology[selected].meaning[key].bars;
      const row = document.createElement("strong");
      Object.assign(row.style, { fontSize: "12px", color });
      row.textContent = label;
      columns.append(row, chartRow(bars, color, label));
      const ranges = bars.map(
        (bar) =>
          percent(bar.normalizedBirth) + " to " + percent(bar.normalizedDeath),
      );
      summary.push(
        label + ", " + (ranges.join(" and ") || "no persistent loop"),
      );
    }
    const axis = svgElement("svg", {
      width: "100%",
      height: 20,
      "aria-hidden": "true",
    });
    axis.style.gridColumn = "2";
    axis.style.height = "20px";
    for (const tick of [0, 25, 50, 75, 100]) {
      axis.append(
        svgElement(
          "text",
          {
            x: tick + "%",
            y: 12,
            class: tick === 25 || tick === 75 ? "tda-minor-tick" : "",
            "font-size": 11,
            "text-anchor":
              tick === 0 ? "start" : tick === 100 ? "end" : "middle",
            fill: "var(--muted, #58645d)",
          },
          tick + "%",
        ),
      );
    }
    const units = document.createElement("span");
    Object.assign(units.style, {
      gridColumn: "2",
      textAlign: "center",
      fontSize: "11px",
      color: "var(--muted, #58645d)",
      marginTop: "-5px",
    });
    units.textContent = "Semantic distance (% of shared diameter)";
    columns.append(axis, units);
    columns.setAttribute("role", "img");
    columns.setAttribute(
      "aria-label",
      "Persistent loops across semantic distance with " +
        selected +
        " sections. " +
        summary.join(". ") +
        ". Distances are percentages of the shared diameter.",
    );
    display.replaceChildren(columns);
    // Compare the selected partition with a different resolution of the same two texts.
    const comparison = selected === "12" ? 8 : 12;
    caption.textContent =
      "At " +
      selected +
      " sections, " +
      finding(selected) +
      ". At " +
      comparison +
      ", " +
      finding(comparison) +
      ". The loop pattern depends on scale.";
  }

  count.onchange = render;
  render();
};

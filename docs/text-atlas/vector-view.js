(() => {
  "use strict";

  const versions = ["original", "rewrite"];
  const labels = {
    original: "Original · labeled AI",
    rewrite: "Rewrite · labeled Human",
  };
  const colors = { original: "#176484", rewrite: "#aa4c29" };
  const width = 280;
  const height = 155;
  const inset = 14;

  function svgElement(tag, attributes = {}) {
    const element = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [key, value] of Object.entries(attributes)) {
      element.setAttribute(key, value);
    }
    return element;
  }

  // Both routes keep the same origin and one scale factor for x and y.
  function sharedProjection(points) {
    const xs = points.map(([x]) => x),
      ys = points.map(([, y]) => y);
    const left = Math.min(...xs),
      right = Math.max(...xs);
    const bottom = Math.min(...ys),
      top = Math.max(...ys);
    const scale = Math.min(
      (width - 2 * inset) / (right - left || 1),
      (height - 2 * inset) / (top - bottom || 1),
    );
    return ([x, y]) => [
      width / 2 + scale * (x - (left + right) / 2),
      height / 2 - scale * (y - (top + bottom) / 2),
    ];
  }

  function drawRoute(version, points, projection) {
    const panel = document.createElement("figure");
    panel.className = "vector-panel";
    const label = document.createElement("figcaption");
    label.textContent = labels[version];
    const svg = svgElement("svg", {
      viewBox: "0 0 " + width + " " + height,
      preserveAspectRatio: "xMidYMid meet",
      role: "img",
      "aria-label":
        labels[version] +
        ". " +
        projection.name +
        " projection of all eight sections in reading order. The open circle marks the opening and the arrow marks the ending. Axes: " +
        projection.axes.join(" and ") +
        ".",
    });
    const grid = svgElement("path", {
      d: "M70 0V155 M140 0V155 M210 0V155 M0 38.75H280 M0 77.5H280 M0 116.25H280",
      fill: "none",
      stroke: "#dfe3d9",
      "stroke-width": 0.7,
    });
    svg.append(grid);
    const color = colors[version];
    const markerId = "semantic-arrow-" + version;
    const defs = svgElement("defs");
    const arrow = svgElement("marker", {
      id: markerId,
      viewBox: "0 0 10 8",
      refX: 9,
      refY: 4,
      markerWidth: 10,
      markerHeight: 8,
      markerUnits: "userSpaceOnUse",
      orient: "auto",
    });
    arrow.append(svgElement("path", { d: "M0 0L10 4L0 8L2 4Z", fill: color }));
    defs.append(arrow);
    svg.append(defs);
    for (let i = 1; i < points.length; i++) {
      const [x1, y1] = points[i - 1],
        [x2, y2] = points[i];
      const step = svgElement("line", {
        x1,
        y1,
        x2,
        y2,
        stroke: color,
        "stroke-width": 2.3,
        "stroke-linecap": "round",
        opacity: 0.4 + (0.6 * i) / (points.length - 1),
      });
      if (i === points.length - 1)
        step.setAttribute("marker-end", "url(#" + markerId + ")");
      svg.append(step);
    }
    const [cx, cy] = points[0];
    svg.append(
      svgElement("circle", {
        cx,
        cy,
        r: 3.4,
        stroke: color,
        "stroke-width": 1.9,
        fill: "#fffefa",
      }),
    );
    panel.append(label, svg);
    return panel;
  }

  window.mountVectorView = function mountVectorView(pair) {
    const space =
      window.PAIR_SHAPES.topics[pair].resolutions["8"].spaces.meaning;
    const display = document.getElementById("vector-display");
    const caption = document.getElementById("vector-caption");
    const select = document.getElementById("vector-method");
    const before = space.versions.original.adjacentDistance;
    const after = space.versions.rewrite.adjacentDistance;
    const change = (after - before) / before;
    function render() {
      const method = select.value;
      const projection = space.projections[method];
      const paths = versions.map((v) => space.versions[v].coords[method]);
      const project = sharedProjection(paths.flat());
      display.replaceChildren(
        ...paths.map((points, i) =>
          drawRoute(versions[i], points.map(project), projection),
        ),
      );
      caption.textContent =
        "Neighboring sections are " +
        Math.abs(100 * change).toFixed(1) +
        "% " +
        (change < 0 ? "closer in meaning" : "farther apart in meaning") +
        " in the rewrite.";
      caption.title =
        "Mean distance across seven steps through eight sections: " +
        before.toFixed(3) +
        " → " +
        after.toFixed(3) +
        " in the original " +
        space.dimension +
        "-dimensional embedding space.";
    }
    select.onchange = render;
    render();
  };
})();

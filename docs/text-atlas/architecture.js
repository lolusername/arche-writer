// A complete paragraph is one step: its width is its share of the document.
window.drawArchitecture = function drawArchitecture(element, topic) {
  const pair = window.PAIR_SHAPES.topics[topic];
  const entries = [pair.versions.original, pair.versions.rewrite];
  const ceiling =
    Math.ceil(Math.max(...entries.flatMap((v) => v.paragraphWords)) / 10) * 10;
  const card = (version, label, key) => {
    let consumed = 0;
    const rectangles = version.paragraphWords.map((words, i) => {
      const x = (consumed / version.words) * 1000;
      consumed += words;
      const end = (consumed / version.words) * 1000;
      const h = (words / ceiling) * 100;
      return (
        '<rect x="' +
        x +
        '" y="' +
        (100 - h) +
        '" width="' +
        (end - x) +
        '" height="' +
        h +
        '" stroke-width=".8" vector-effect="non-scaling-stroke"><title>Paragraph ' +
        (i + 1) +
        " · " +
        words +
        " words</title></rect>"
      );
    });
    const longest = Math.max(...version.paragraphWords);
    return (
      '<figure class="architecture-card ' +
      key +
      '"><figcaption><b>' +
      label +
      "</b><span>" +
      version.paragraphs +
      " paragraphs · " +
      version.words.toLocaleString() +
      " words</span></figcaption>" +
      '<div class="architecture-plane"><span class="architecture-ceiling">' +
      ceiling +
      "</span>" +
      '<svg viewBox="0 0 1000 100" preserveAspectRatio="none" role="img" aria-label="' +
      label +
      ', all paragraphs in reading order. Heights give words in each paragraph.">' +
      '<path d="M0 0H1000 M0 50H1000 M0 100H1000" fill="none" stroke="#d7d8cf" stroke-width="1" vector-effect="non-scaling-stroke"/>' +
      rectangles.join("") +
      '</svg></div><div class="architecture-axis"><span>Start</span><span>50%</span><span>End</span></div>' +
      "<p>Longest paragraph <b>" +
      longest +
      " words</b> (" +
      Math.round((longest / version.words) * 100) +
      "% of this version).</p></figure>"
    );
  };
  element.innerHTML =
    '<section class="architecture"><h3>Paragraphs from start to finish</h3>' +
    '<p class="architecture-intro">Each block is one paragraph. Height shows its word count on the same scale in both panels. Width shows how much of the document it occupies.</p>' +
    '<div class="architecture-grid">' +
    card(entries[0], "AI-labeled original", "original") +
    card(entries[1], "Human-labeled rewrite", "rewrite") +
    "</div></section>";
};

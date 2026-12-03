// Recorded whole-document results for the exact four examples linked in the study.
(() => {
  const study = { source: "Pangram 4.1 · Nov 30, 2026", sourceHref: "https://github.com/lolusername/arche-writer/blob/0a32854963d30ba7e081ce24561f57971fd00f18/docs/validation.md#two-passage-study" };
  const original = { ...study, label: "AI", humanPercent: null, note: "Original supplied as Astra 6.2 output." };
  const rewrite = { ...study, label: "Human", note: "Hemmingway draft selected and edited with Codex." };
  window.ATLAS_EVIDENCE = {
    "sql-original": original,
    "sql-rewrite": { ...rewrite, humanPercent: 100 },
    "science-original": original,
    "science-rewrite": { ...rewrite, humanPercent: 92.6 }
  };
})();

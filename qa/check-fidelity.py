"""Run a small source-fidelity regression set through the actual on-device reviewer.

With the backend's MLX dependencies installed:
    python qa/check-fidelity.py --model /path/to/installed/model > fidelity-results.jsonl

Each output line includes the passages, the resulting text or refusal, and a reference-based assessment.
An unfamiliar correction needs a reader's judgment. No Pangram account or network access is used.
"""

import argparse
import json
import sys
import threading
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from prose_lab.core import digest
from prose_lab.fidelity import FidelityReviewError, MeaningDifference, review_candidate
from prose_lab.writer import Writer


def assess(case, result):
    if result is None:
        return "faithful draft blocked" if case["faithful"] else "changed draft blocked"
    if result == case["draft"]:
        return "faithful draft kept" if case["faithful"] else "changed meaning missed"
    if result == case["source"] or result in case.get("accepted_corrections", []):
        return (
            "faithful draft unnecessarily edited"
            if case["faithful"]
            else "reference correction"
        )
    return "inspect correction"


def load_cases():
    directory = Path(__file__).resolve().parent
    cases = json.loads((directory / "fidelity-cases.json").read_text())
    for case in cases:
        if "source_file" not in case:
            continue
        source = (directory.parent / case["source_file"]).read_text()
        if "draft_file" in case:
            draft = (directory.parent / case["draft_file"]).read_text()
        else:
            edit = case["replacement"]
            if source.count(edit["before"]) != 1:
                raise ValueError(
                    f"{case['id']}: could not reproduce the saved edit from its source."
                )
            draft = source.replace(edit["before"], edit["after"])
        if digest(draft) != case["draft_sha256"]:
            raise ValueError(
                f"{case['id']}: the reproduced draft differs from the tested text."
            )
        case.update(source=source, draft=draft)
    return cases


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--model",
        required=True,
        type=Path,
        help="Directory of an installed Hemmingway MLX model",
    )
    parser.add_argument(
        "--case", action="append", help="Run only this case ID (repeatable)"
    )
    args = parser.parse_args()
    model = args.model.expanduser().resolve()
    if not (model / "config.json").is_file():
        parser.error("--model must point to the installed model directory")
    cases = load_cases()
    if args.case:
        unknown = set(args.case) - {case["id"] for case in cases}
        if unknown:
            parser.error("unknown case IDs: " + ", ".join(sorted(unknown)))
        cases = [case for case in cases if case["id"] in args.case]

    outcomes = Counter()
    with TemporaryDirectory(prefix="arche-writer-fidelity-") as directory:
        writer = Writer(Path(directory))
        settings = {"provider": "mlx", "model_path": str(model)}
        try:
            for case in cases:
                report = dict(case)
                try:
                    result = review_candidate(
                        writer,
                        case["source"],
                        case["draft"],
                        settings,
                        threading.Event(),
                        lambda _: None,
                        "",
                    )
                except MeaningDifference as error:
                    final = None
                    report["verifier_finding"] = str(error)
                    assessment = assess(case, final)
                except FidelityReviewError as error:
                    final = None
                    report["review_error"] = str(error)
                    assessment = "review inconclusive"
                except ValueError as error:
                    final = None
                    report["writer_error"] = str(error)
                    assessment = "writer failed"
                else:
                    final = result["text"]
                    report["review"] = result["provenance"]
                    assessment = assess(case, final)
                report["final_text"] = final
                report["assessment"] = assessment
                outcomes[report["assessment"]] += 1
                print(json.dumps(report, ensure_ascii=False), flush=True)
        finally:
            writer.stop()
    print(json.dumps(dict(outcomes), sort_keys=True), file=sys.stderr)
    return int(
        any(
            outcomes[name]
            for name in (
                "faithful draft blocked",
                "changed meaning missed",
                "faithful draft unnecessarily edited",
                "inspect correction",
                "review inconclusive",
                "writer failed",
            )
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())

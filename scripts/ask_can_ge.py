from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Ask the Can Ge advisor a question using the packaged local corpus."
    )
    parser.add_argument("query", help="The business or strategy question to ask.")
    parser.add_argument(
        "--limit",
        type=int,
        default=6,
        help="Number of source videos to use. Default: 6",
    )
    parser.add_argument(
        "--evidence-limit",
        type=int,
        default=6,
        help="Maximum number of evidence bullets. Default: 6",
    )
    parser.add_argument(
        "--output",
        required=False,
        help="Optional markdown output path.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    scripts_dir = Path(__file__).resolve().parent
    skill_dir = scripts_dir.parent
    references_dir = skill_dir / "references"

    command = [
        sys.executable,
        str(scripts_dir / "answer_with_advisor.py"),
        "--advisor-corpus",
        str(references_dir / "packaged" / "advisor-corpus.jsonl"),
        "--index-path",
        str(references_dir / "generated" / "corpus-index.jsonl"),
        "--transcript-dir",
        str(references_dir / "generated" / "transcripts"),
        "--query",
        args.query,
        "--limit",
        str(args.limit),
        "--evidence-limit",
        str(args.evidence_limit),
    ]
    if args.output:
        command.extend(["--output", args.output])

    completed = subprocess.run(command)
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())

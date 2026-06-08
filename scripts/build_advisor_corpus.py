from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the full advisor corpus build pipeline.")
    parser.add_argument("--corpus-dir", required=True, help="Root path of the downloaded video corpus.")
    parser.add_argument("--work-dir", required=True, help="Working directory for generated artifacts.")
    parser.add_argument("--model", default="small", help="Whisper model size or local path. Default: small")
    parser.add_argument("--device", default="auto", help="Transcription device. Default: auto")
    parser.add_argument("--compute-type", default="auto", help="Transcription compute type. Default: auto")
    return parser.parse_args()


def run_step(label: str, command: list[str]) -> None:
    print(f"[step] {label}")
    print(" ".join(command))
    subprocess.run(command, check=True)


def main() -> int:
    args = parse_args()
    base_dir = Path(__file__).resolve().parent
    work_dir = Path(args.work_dir).expanduser()
    generated_dir = work_dir / "generated"
    transcripts_dir = generated_dir / "transcripts"
    filtered_dir = work_dir / "filtered"
    packaged_dir = work_dir / "packaged"
    index_path = generated_dir / "corpus-index.jsonl"

    run_step(
        "index",
        [
            sys.executable,
            str(base_dir / "index_corpus.py"),
            "--corpus-dir",
            args.corpus_dir,
            "--output-dir",
            str(generated_dir),
        ],
    )
    run_step(
        "transcribe",
        [
            sys.executable,
            str(base_dir / "transcribe_videos.py"),
            "--index-path",
            str(index_path),
            "--output-dir",
            str(transcripts_dir),
            "--model",
            args.model,
            "--device",
            args.device,
            "--compute-type",
            args.compute_type,
        ],
    )
    run_step(
        "filter",
        [
            sys.executable,
            str(base_dir / "filter_corpus.py"),
            "--index-path",
            str(index_path),
            "--transcript-dir",
            str(transcripts_dir),
            "--output-dir",
            str(filtered_dir),
        ],
    )
    run_step(
        "package",
        [
            sys.executable,
            str(base_dir / "package_corpus.py"),
            "--index-path",
            str(index_path),
            "--transcript-dir",
            str(transcripts_dir),
            "--filter-path",
            str(filtered_dir / "filter-decisions.jsonl"),
            "--output-dir",
            str(packaged_dir),
        ],
    )
    print(f"Pipeline complete. Work dir: {work_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

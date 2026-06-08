from __future__ import annotations

import argparse
import json
import os
import site
import sys
from pathlib import Path


def configure_windows_cuda_runtime() -> None:
    if os.name != "nt":
        return

    candidate_roots = []
    try:
        candidate_roots.extend(site.getsitepackages())
    except Exception:
        pass

    try:
        candidate_roots.append(site.getusersitepackages())
    except Exception:
        pass

    candidate_roots.extend(path for path in sys.path if isinstance(path, str))
    seen = set()
    for root in candidate_roots:
        if not root:
            continue
        nvidia_dir = Path(root) / "nvidia"
        if not nvidia_dir.exists():
            continue
        for bin_dir in nvidia_dir.glob("*/bin"):
            bin_path = str(bin_dir.resolve())
            if bin_path in seen:
                continue
            seen.add(bin_path)
            os.add_dll_directory(bin_path)
            os.environ["PATH"] = bin_path + os.pathsep + os.environ.get("PATH", "")


configure_windows_cuda_runtime()

import ctranslate2
from faster_whisper import WhisperModel

from corpus_utils import load_index_records


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Transcribe video files from the indexed corpus with faster-whisper."
    )
    parser.add_argument("--index-path", required=True, help="Path to corpus-index.jsonl.")
    parser.add_argument(
        "--output-dir",
        required=True,
        help="Directory where transcript markdown/json files will be written.",
    )
    parser.add_argument(
        "--model",
        default="small",
        help="Whisper model size or local model path. Default: small",
    )
    parser.add_argument(
        "--language",
        default="zh",
        help="Language hint passed to faster-whisper. Default: zh",
    )
    parser.add_argument(
        "--device",
        default="auto",
        help="Device for inference. Default: auto",
    )
    parser.add_argument(
        "--compute-type",
        default="auto",
        help="Compute type for inference. Default: auto",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Maximum number of videos to transcribe. Default: 0 means no limit.",
    )
    parser.add_argument(
        "--video-id",
        action="append",
        default=[],
        help="Specific video_id to transcribe. Repeatable.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-transcribe even when transcript files already exist.",
    )
    return parser.parse_args()


def resolve_model_spec(model_spec: str) -> str:
    candidate = Path(model_spec).expanduser()
    if candidate.exists():
        return str(candidate)

    snapshots_root = (
        Path.home()
        / ".cache"
        / "huggingface"
        / "hub"
        / f"models--Systran--faster-whisper-{model_spec}"
        / "snapshots"
    )
    if not snapshots_root.exists():
        return model_spec

    snapshots = sorted(
        [path for path in snapshots_root.iterdir() if path.is_dir()],
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    for snapshot in snapshots:
        if (snapshot / "model.bin").exists() and (snapshot / "config.json").exists():
            return str(snapshot)
    return model_spec


def resolve_runtime(device: str, compute_type: str) -> tuple[str, str]:
    resolved_device = device
    if device == "auto":
        resolved_device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"

    resolved_compute = compute_type
    if compute_type == "auto":
        resolved_compute = "float16" if resolved_device == "cuda" else "int8"
    return resolved_device, resolved_compute


def format_timestamp(seconds: float) -> str:
    total_ms = max(0, int(seconds * 1000))
    hours, remainder = divmod(total_ms, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, ms = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{ms:03d}"


def transcript_exists(output_dir: Path, video_id: str) -> bool:
    return (output_dir / f"{video_id}.md").exists() and (output_dir / f"{video_id}.json").exists()


def write_manifest(path: Path, manifest: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_transcript(output_dir: Path, record: dict, segments: list[dict], info: dict, model_name: str) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    video_id = record["video_id"]
    markdown_path = output_dir / f"{video_id}.md"
    json_path = output_dir / f"{video_id}.json"

    header_lines = [
        "---",
        f"video_id: {video_id}",
        f"title: {json.dumps(record.get('title', ''), ensure_ascii=False)}",
        f"source_url: {record.get('source_url') or ''}",
        f"video_path: {record.get('video_path') or ''}",
        f"model: {model_name}",
        f"language: {info.get('language') or ''}",
        "---",
        "",
        "# Transcript",
        "",
    ]
    for segment in segments:
        start = format_timestamp(segment["start"])
        end = format_timestamp(segment["end"])
        text = segment["text"].strip()
        header_lines.append(f"- [{start} -> {end}] {text}")

    markdown_path.write_text("\n".join(header_lines) + "\n", encoding="utf-8")
    payload = {
        "record": record,
        "model": model_name,
        "info": info,
        "segments": segments,
    }
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    args = parse_args()
    index_path = Path(args.index_path).expanduser()
    output_dir = Path(args.output_dir).expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)
    records = load_index_records(index_path)

    selected_ids = set(args.video_id)
    if selected_ids:
        records = [record for record in records if record["video_id"] in selected_ids]
    else:
        records = [record for record in records if record.get("video_path")]

    if args.limit > 0:
        records = records[: args.limit]

    if not records:
        print("No matching videos to transcribe.")
        return 0

    model_spec = resolve_model_spec(args.model)
    resolved_device, resolved_compute = resolve_runtime(args.device, args.compute_type)
    print(f"Using model: {model_spec}")
    print(f"Using device: {resolved_device}")
    print(f"Using compute type: {resolved_compute}")
    try:
        model = WhisperModel(model_spec, device=resolved_device, compute_type=resolved_compute)
    except Exception as exc:
        if args.device == "auto" and resolved_device == "cuda":
            print(f"GPU model initialization failed: {exc}")
            print("Falling back to CPU/int8.")
            resolved_device, resolved_compute = "cpu", "int8"
            model = WhisperModel(model_spec, device=resolved_device, compute_type=resolved_compute)
        else:
            raise

    manifest = []
    manifest_path = output_dir / "transcripts-manifest.json"
    success_count = 0
    total = len(records)
    fallback_used = resolved_device == "cpu"

    for index, record in enumerate(records, start=1):
        video_id = record["video_id"]
        if not record.get("video_path"):
            manifest.append({"video_id": video_id, "status": "missing-video"})
            write_manifest(manifest_path, manifest)
            continue

        if transcript_exists(output_dir, video_id) and not args.force:
            manifest.append({"video_id": video_id, "status": "skipped-existing"})
            write_manifest(manifest_path, manifest)
            print(f"[skip] {video_id} ({index}/{total})")
            continue

        try:
            segments_iter, info = model.transcribe(
                record["video_path"],
                language=args.language,
                vad_filter=True,
                beam_size=5,
            )
        except Exception as exc:
            if args.device == "auto" and resolved_device == "cuda" and not fallback_used:
                print(f"GPU transcription failed on {video_id}: {exc}")
                print("Falling back to CPU/int8 for the remaining videos.")
                resolved_device, resolved_compute = "cpu", "int8"
                model = WhisperModel(model_spec, device=resolved_device, compute_type=resolved_compute)
                fallback_used = True
                segments_iter, info = model.transcribe(
                    record["video_path"],
                    language=args.language,
                    vad_filter=True,
                    beam_size=5,
                )
            else:
                raise

        try:
            segments = [
                {"start": seg.start, "end": seg.end, "text": seg.text}
                for seg in segments_iter
            ]
            info_payload = {
                "language": getattr(info, "language", None),
                "language_probability": getattr(info, "language_probability", None),
                "duration": getattr(info, "duration", None),
                "duration_after_vad": getattr(info, "duration_after_vad", None),
            }
            write_transcript(output_dir, record, segments, info_payload, model_spec)
            manifest.append(
                {
                    "video_id": video_id,
                    "status": "ok",
                    "segments": len(segments),
                    "transcript_path": str(output_dir / f"{video_id}.json"),
                }
            )
            success_count += 1
            write_manifest(manifest_path, manifest)
            print(f"[ok] {video_id} ({index}/{total}, {len(segments)} segments)")
        except Exception as exc:  # pragma: no cover - defensive logging for local pipeline use
            manifest.append({"video_id": video_id, "status": "error", "error": str(exc)})
            write_manifest(manifest_path, manifest)
            print(f"[error] {video_id} ({index}/{total}): {exc}")

    print(f"Transcribed {success_count} video(s). Output: {output_dir}")
    return 0 if success_count else 1


if __name__ == "__main__":
    raise SystemExit(main())

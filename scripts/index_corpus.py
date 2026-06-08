from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path


ENCODINGS = (
    "utf-8-sig",
    "utf-8",
    "utf-16",
    "utf-16-le",
    "utf-16-be",
    "gb18030",
    "gbk",
)

URL_RE = re.compile(r"https?://\S+")


@dataclass
class VideoRecord:
    video_id: str
    folder_path: str
    video_path: str | None
    metadata_path: str | None
    cover_path: str | None
    title: str | None
    source_url: str | None
    metadata_encoding: str | None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Index a downloaded Douyin-style video corpus into JSONL and Markdown."
    )
    parser.add_argument(
        "--corpus-dir",
        required=True,
        help="Root folder that contains one subdirectory per video package.",
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        help="Directory where generated index files will be written.",
    )
    return parser.parse_args()


def read_text_guess(path: Path) -> tuple[str, str | None]:
    data = path.read_bytes()
    for encoding in ENCODINGS:
        try:
            return data.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace"), None


def clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def extract_title(text: str) -> str | None:
    normalized = text.replace("\r\n", "\n")
    patterns = (
        r"原标题[:：]?\s*-+\s*(.*?)\s*-+\s*原链接",
        r"标题[:：]?\s*-+\s*(.*?)\s*-+\s*链接",
    )
    for pattern in patterns:
        match = re.search(pattern, normalized, flags=re.S)
        if match:
            title = clean_text(match.group(1))
            if title:
                return title

    lines = []
    for line in normalized.splitlines():
        line = line.strip()
        if not line:
            continue
        if re.fullmatch(r"[-=]{3,}", line):
            continue
        if URL_RE.fullmatch(line):
            continue
        if any(marker in line for marker in ("原标题", "原链接", "标题", "链接")):
            continue
        lines.append(line)

    if not lines:
        return None
    return clean_text(max(lines, key=len))


def build_record(folder: Path) -> VideoRecord:
    video_id = folder.name
    mp4_path = folder / f"{video_id}.mp4"
    if not mp4_path.exists():
        candidates = sorted(folder.glob("*.mp4"))
        mp4_path = candidates[0] if candidates else None

    metadata_path = folder / "作品信息.txt"
    metadata_text = None
    metadata_encoding = None
    if metadata_path.exists():
        metadata_text, metadata_encoding = read_text_guess(metadata_path)

    cover_candidates = sorted(folder.glob("*.jpg"))
    cover_path = cover_candidates[0] if cover_candidates else None

    title = extract_title(metadata_text) if metadata_text else None
    url_match = URL_RE.search(metadata_text or "")
    source_url = url_match.group(0) if url_match else None

    return VideoRecord(
        video_id=video_id,
        folder_path=str(folder),
        video_path=str(mp4_path) if mp4_path else None,
        metadata_path=str(metadata_path) if metadata_path.exists() else None,
        cover_path=str(cover_path) if cover_path else None,
        title=title,
        source_url=source_url,
        metadata_encoding=metadata_encoding,
    )


def write_markdown(records: list[VideoRecord], output_path: Path) -> None:
    lines = [
        "# Corpus Catalog",
        "",
        f"Total videos: {len(records)}",
        "",
    ]
    for record in records:
        title = record.title or "(missing title)"
        lines.append(f"- `{record.video_id}` {title}")
        if record.source_url:
            lines.append(f"  Source: {record.source_url}")
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    args = parse_args()
    corpus_dir = Path(args.corpus_dir).expanduser()
    output_dir = Path(args.output_dir).expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)

    folders = sorted([path for path in corpus_dir.iterdir() if path.is_dir()], key=lambda p: p.name)
    records = [build_record(folder) for folder in folders]

    jsonl_path = output_dir / "corpus-index.jsonl"
    with jsonl_path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(asdict(record), ensure_ascii=False) + "\n")

    summary = {
        "corpus_dir": str(corpus_dir),
        "video_count": len(records),
        "videos_with_mp4": sum(1 for record in records if record.video_path),
        "videos_with_metadata": sum(1 for record in records if record.metadata_path),
        "videos_with_title": sum(1 for record in records if record.title),
    }
    (output_dir / "corpus-summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    write_markdown(records, output_dir / "catalog.md")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"Index written to: {jsonl_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

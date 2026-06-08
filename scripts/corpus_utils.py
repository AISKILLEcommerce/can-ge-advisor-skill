from __future__ import annotations

import json
import re
from pathlib import Path


def load_index_records(index_path: Path) -> list[dict]:
    records = []
    with index_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def normalize_text(text: str | None) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def normalize_lower(text: str | None) -> str:
    return normalize_text(text).lower()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def extract_transcript_text(payload: dict) -> str:
    return "\n".join(segment.get("text", "").strip() for segment in payload.get("segments", []) if segment.get("text"))


def load_transcript_bundle(transcript_dir: Path | None, video_id: str) -> tuple[str, str | None]:
    if not transcript_dir:
        return "", None

    json_path = transcript_dir / f"{video_id}.json"
    if json_path.exists():
        payload = read_json(json_path)
        return extract_transcript_text(payload), str(json_path)

    md_path = transcript_dir / f"{video_id}.md"
    if not md_path.exists():
        return "", None

    lines = md_path.read_text(encoding="utf-8").splitlines()
    transcript_lines = []
    in_transcript = False
    for line in lines:
        if line.strip() == "# Transcript":
            in_transcript = True
            continue
        if not in_transcript:
            continue
        line = line.strip()
        if not line:
            continue
        if "] " in line:
            transcript_lines.append(line.split("] ", 1)[1].strip())
        else:
            transcript_lines.append(line)
    return "\n".join(transcript_lines), str(md_path)


def count_keyword_hits(text: str, keywords: dict[str, int]) -> tuple[int, list[str]]:
    score = 0
    matched = []
    haystack = normalize_lower(text)
    for keyword, weight in keywords.items():
        hits = haystack.count(keyword.lower())
        if hits:
            score += min(3, hits) * weight
            matched.append(keyword)
    return score, matched

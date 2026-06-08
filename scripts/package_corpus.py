from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from corpus_utils import load_index_records, load_transcript_bundle, normalize_lower


TOPIC_KEYWORDS = {
    "traffic": ["流量", "短视频", "抖音", "直播", "内容", "账号", "粉丝", "ip"],
    "monetization": ["变现", "gmv", "客单", "销售", "成交", "利润", "转化"],
    "founder": ["创业", "老板", "创始人", "企业家", "团队", "组织", "管理"],
    "strategy": ["认知", "战略", "定位", "模式", "转型", "增长", "风口"],
    "operations": ["供应链", "运营", "私域", "渠道", "产品", "用户"],
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Package filtered transcripts into a clean advisor corpus.")
    parser.add_argument("--index-path", required=True, help="Path to corpus-index.jsonl.")
    parser.add_argument("--transcript-dir", required=True, help="Path to transcript output directory.")
    parser.add_argument("--filter-path", required=True, help="Path to filter-decisions.jsonl.")
    parser.add_argument("--output-dir", required=True, help="Directory for packaged advisor corpus.")
    return parser.parse_args()


def load_filter_rows(path: Path) -> list[dict]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def infer_topics(text: str, title: str) -> list[str]:
    combined = normalize_lower(f"{title}\n{text}")
    topics = []
    for topic, keywords in TOPIC_KEYWORDS.items():
        if any(keyword.lower() in combined for keyword in keywords):
            topics.append(topic)
    return topics or ["general"]


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> int:
    args = parse_args()
    index_path = Path(args.index_path).expanduser()
    transcript_dir = Path(args.transcript_dir).expanduser()
    filter_path = Path(args.filter_path).expanduser()
    output_dir = Path(args.output_dir).expanduser()

    records = {record["video_id"]: record for record in load_index_records(index_path)}
    filter_rows = load_filter_rows(filter_path)

    packaged_rows = []
    topic_counter = Counter()
    missing_transcripts = []

    for row in filter_rows:
        if row.get("decision") != "keep":
            continue

        video_id = row["video_id"]
        record = records.get(video_id)
        if not record:
            continue

        transcript_text, transcript_path = load_transcript_bundle(transcript_dir, video_id)
        clean_text = transcript_text.strip()
        if not clean_text:
            missing_transcripts.append(video_id)
            continue

        topics = infer_topics(clean_text, record.get("title") or "")
        topic_counter.update(topics)
        packaged_rows.append(
            {
                "video_id": video_id,
                "title": record.get("title"),
                "source_url": record.get("source_url"),
                "topics": topics,
                "word_count": len(clean_text),
                "text": clean_text,
                "transcript_path": transcript_path,
                "filter_scores": row.get("scores"),
            }
        )

    write_jsonl(output_dir / "advisor-corpus.jsonl", packaged_rows)
    write_json(output_dir / "advisor-corpus-summary.json", {
        "kept_items_packaged": len(packaged_rows),
        "missing_transcripts": missing_transcripts,
        "topic_counts": dict(topic_counter),
    })

    lines = [
        "# Advisor Corpus",
        "",
        f"Kept items packaged: {len(packaged_rows)}",
        f"Missing transcripts: {len(missing_transcripts)}",
        "",
        "## Topic Counts",
        "",
    ]
    for topic, count in sorted(topic_counter.items()):
        lines.append(f"- {topic}: {count}")
    (output_dir / "advisor-corpus.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(json.dumps({
        "kept_items_packaged": len(packaged_rows),
        "missing_transcripts": len(missing_transcripts),
        "topic_counts": dict(topic_counter),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

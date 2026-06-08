from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from corpus_utils import count_keyword_hits, load_index_records, load_transcript_bundle, normalize_lower


ADVISORY_TITLE_KEYWORDS = {
    "创业": 4,
    "老板": 4,
    "团队": 4,
    "流量": 4,
    "变现": 4,
    "gmv": 4,
    "认知": 4,
    "商业": 4,
    "销售": 3,
    "短视频": 4,
    "抖音": 3,
    "ip": 4,
    "创始人": 4,
    "供应链": 3,
    "风口": 3,
    "增长": 3,
    "转型": 3,
    "专访": 3,
    "对话": 3,
    "私域": 4,
    "直播": 3,
}

ADVISORY_BODY_KEYWORDS = {
    "创业": 2,
    "老板": 2,
    "团队": 2,
    "流量": 2,
    "变现": 2,
    "gmv": 2,
    "认知": 2,
    "销售": 2,
    "组织": 2,
    "商业": 2,
    "定位": 2,
    "产品": 2,
    "用户": 2,
    "渠道": 2,
    "运营": 2,
    "私域": 2,
    "直播": 2,
    "短视频": 2,
    "抖音": 2,
    "创始人": 2,
    "供应链": 2,
    "转型": 2,
    "增长": 2,
}

AD_KEYWORDS = {
    "下单": 5,
    "购买": 5,
    "点击": 4,
    "链接": 4,
    "私信": 5,
    "微信": 5,
    "报名": 5,
    "名额": 3,
    "课程": 4,
    "咨询": 4,
    "直播间": 5,
    "橱窗": 4,
    "团购": 4,
    "优惠": 4,
    "福利": 3,
    "招商": 5,
    "代理": 5,
    "合作": 3,
    "加我": 4,
    "扫码": 5,
    "领取": 4,
}

VLOG_KEYWORDS = {
    "vlog": 6,
    "日常": 5,
    "生活": 5,
    "一天": 4,
    "出差": 4,
    "旅游": 5,
    "回家": 4,
    "健身": 4,
    "吃饭": 4,
    "机场": 4,
    "高铁": 4,
    "酒店": 4,
    "逛街": 4,
    "开箱": 4,
    "记录": 3,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Classify corpus items into keep, drop, or review buckets.")
    parser.add_argument("--index-path", required=True, help="Path to corpus-index.jsonl.")
    parser.add_argument("--transcript-dir", required=True, help="Path to transcript output directory.")
    parser.add_argument("--output-dir", required=True, help="Directory for filter decision artifacts.")
    return parser.parse_args()


def classify_record(record: dict, transcript_text: str) -> dict:
    title = record.get("title") or ""
    body = transcript_text[:8000]
    title_norm = normalize_lower(title)
    body_norm = normalize_lower(body)
    combined = f"{title_norm}\n{body_norm}"

    keep_title_score, keep_title_hits = count_keyword_hits(title_norm, ADVISORY_TITLE_KEYWORDS)
    keep_body_score, keep_body_hits = count_keyword_hits(body_norm, ADVISORY_BODY_KEYWORDS)
    ad_score, ad_hits = count_keyword_hits(combined, AD_KEYWORDS)
    vlog_score, vlog_hits = count_keyword_hits(combined, VLOG_KEYWORDS)
    keep_score = keep_title_score + keep_body_score

    if "专访" in title or "对话" in title:
        keep_score += 2
        keep_title_hits.append("interview-format")
    if "创始人" in title or "老板" in title:
        keep_score += 2
        keep_title_hits.append("founder-or-boss")

    if vlog_score >= 8 and vlog_score >= keep_score + 3:
        decision = "drop-vlog"
    elif ad_score >= 10 and ad_score >= keep_score + 4:
        decision = "drop-ad"
    elif keep_score >= 8 and keep_score >= max(ad_score, vlog_score):
        decision = "keep"
    elif keep_score >= 5 and ad_score < 10 and vlog_score < 8:
        decision = "keep"
    else:
        decision = "review"

    return {
        "video_id": record["video_id"],
        "title": title,
        "source_url": record.get("source_url"),
        "decision": decision,
        "scores": {
            "keep": keep_score,
            "ad": ad_score,
            "vlog": vlog_score,
        },
        "matched_keywords": {
            "keep": sorted(set(keep_title_hits + keep_body_hits)),
            "ad": sorted(set(ad_hits)),
            "vlog": sorted(set(vlog_hits)),
        },
        "has_transcript": bool(transcript_text.strip()),
    }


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
    output_dir = Path(args.output_dir).expanduser()

    records = load_index_records(index_path)
    decisions = []
    counter = Counter()

    for record in records:
        transcript_text, transcript_path = load_transcript_bundle(transcript_dir, record["video_id"])
        decision = classify_record(record, transcript_text)
        decision["transcript_path"] = transcript_path
        decisions.append(decision)
        counter[decision["decision"]] += 1

    write_jsonl(output_dir / "filter-decisions.jsonl", decisions)
    write_json(output_dir / "filter-summary.json", {"counts": dict(counter), "total": len(decisions)})
    write_json(output_dir / "keep.json", [row for row in decisions if row["decision"] == "keep"])
    write_json(output_dir / "drop-ad.json", [row for row in decisions if row["decision"] == "drop-ad"])
    write_json(output_dir / "drop-vlog.json", [row for row in decisions if row["decision"] == "drop-vlog"])
    write_json(output_dir / "review.json", [row for row in decisions if row["decision"] == "review"])

    print(json.dumps({"counts": dict(counter), "total": len(decisions)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from corpus_utils import load_index_records, load_transcript_bundle, normalize_lower


TOKEN_RE = re.compile(r"[\u4e00-\u9fff]{2,}|[A-Za-z0-9_]+")
CHINESE_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")
DOMAIN_KEYWORDS = (
    "流量",
    "变现",
    "团队",
    "老板",
    "创业",
    "定位",
    "项目",
    "产品",
    "赛道",
    "风口",
    "抖音",
    "短视频",
    "认知",
    "销售",
    "增长",
    "管理",
    "利润",
    "客单",
    "操盘",
    "培训",
    "私域",
    "直播",
    "创始人",
    "供应链",
    "转型",
    "战略",
    "婚姻",
    "教育",
    "情感",
    "家庭",
    "会议",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Search the packaged advisor corpus, with fallback to the raw indexed corpus."
    )
    parser.add_argument("--index-path", required=False, help="Path to corpus-index.jsonl.")
    parser.add_argument(
        "--advisor-corpus",
        required=False,
        help="Path to advisor-corpus.jsonl. If omitted, the script will try to infer it from --index-path.",
    )
    parser.add_argument(
        "--transcript-dir",
        required=False,
        help="Directory that contains transcript markdown files named <video_id>.md.",
    )
    parser.add_argument("--query", required=True, help="Query string to search for.")
    parser.add_argument("--limit", type=int, default=8, help="Maximum results. Default: 8")
    return parser.parse_args()


def tokenize(query: str) -> list[str]:
    query_lower = query.lower().strip()
    tokens = [match for match in TOKEN_RE.findall(query_lower) if match]
    keyword_hits = [keyword for keyword in DOMAIN_KEYWORDS if keyword.lower() in query_lower]

    chinese_chunks = CHINESE_RUN_RE.findall(query_lower)
    chunk_tokens = []
    for chunk in chinese_chunks:
        if len(chunk) <= 4:
            chunk_tokens.append(chunk)
            continue
        for keyword in keyword_hits:
            if keyword.lower() in chunk:
                chunk_tokens.append(keyword.lower())
        for size in (4, 3, 2):
            for index in range(0, len(chunk) - size + 1):
                piece = chunk[index : index + size]
                if piece in DOMAIN_KEYWORDS:
                    chunk_tokens.append(piece)

    tokens.extend(keyword_hits)
    tokens.extend(chunk_tokens)
    if not tokens:
        tokens = [query_lower]
    seen = set()
    ordered = []
    for token in tokens:
        if token and token not in seen:
            seen.add(token)
            ordered.append(token)
    return ordered


def score_match(title: str, body: str, query: str, tokens: list[str]) -> int:
    score = 0
    if query and query in title:
        score += 40
    if query and query in body:
        score += 25
    for token in tokens:
        if token in title:
            score += 12
        body_hits = body.count(token)
        if body_hits:
            score += min(10, body_hits)
    return score


def snippet_for(query: str, tokens: list[str], body: str) -> str | None:
    haystack = body
    match_index = -1
    needle = query if query and query in haystack else None
    if not needle:
        for token in tokens:
            if token in haystack:
                needle = token
                break
    if not needle:
        return None
    match_index = haystack.index(needle)
    start = max(0, match_index - 80)
    end = min(len(haystack), match_index + len(needle) + 120)
    return haystack[start:end].replace("\n", " ")


def load_jsonl_rows(path: Path) -> list[dict]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def infer_advisor_corpus_path(index_path: Path | None) -> Path | None:
    if not index_path:
        return None
    return index_path.parent.parent / "packaged" / "advisor-corpus.jsonl"


def search_packaged_corpus(advisor_corpus_path: Path, query: str, tokens: list[str], limit: int) -> list[dict]:
    rows = load_jsonl_rows(advisor_corpus_path)
    scored = []
    for row in rows:
        title = normalize_lower(row.get("title"))
        body = normalize_lower(row.get("text"))
        topics = [str(topic) for topic in row.get("topics", [])]
        score = score_match(title, body, query, tokens)
        for token in tokens:
            if token in " ".join(topics).lower():
                score += 6
        if score <= 0:
            continue
        scored.append(
            {
                "score": score,
                "video_id": row["video_id"],
                "title": row.get("title"),
                "source_url": row.get("source_url"),
                "transcript_path": row.get("transcript_path"),
                "topics": topics,
                "snippet": snippet_for(query, tokens, row.get("text", "")),
                "source": "packaged-advisor-corpus",
            }
        )

    scored.sort(key=lambda item: (-item["score"], item["video_id"]))
    return scored[:limit]


def search_raw_corpus(index_path: Path, transcript_dir: Path | None, query: str, tokens: list[str], limit: int) -> list[dict]:
    records = load_index_records(index_path)
    scored = []
    for record in records:
        title = normalize_lower(record.get("title"))
        transcript_text, transcript_path = load_transcript_bundle(transcript_dir, record["video_id"])
        body = normalize_lower(transcript_text)
        score = score_match(title, body, query, tokens)
        if score <= 0:
            continue
        scored.append(
            {
                "score": score,
                "video_id": record["video_id"],
                "title": record.get("title"),
                "source_url": record.get("source_url"),
                "transcript_path": transcript_path,
                "snippet": snippet_for(query, tokens, transcript_text),
                "source": "raw-corpus-fallback",
            }
        )

    scored.sort(key=lambda item: (-item["score"], item["video_id"]))
    return scored[:limit]


def main() -> int:
    args = parse_args()
    index_path = Path(args.index_path).expanduser() if args.index_path else None
    transcript_dir = Path(args.transcript_dir).expanduser() if args.transcript_dir else None
    advisor_corpus_path = Path(args.advisor_corpus).expanduser() if args.advisor_corpus else infer_advisor_corpus_path(index_path)
    query = normalize_lower(args.query)
    tokens = tokenize(args.query)

    if advisor_corpus_path and advisor_corpus_path.exists():
        results = search_packaged_corpus(advisor_corpus_path, query, tokens, args.limit)
    else:
        if not index_path:
            raise SystemExit("Either --advisor-corpus must exist or --index-path must be provided for raw-corpus fallback.")
        results = search_raw_corpus(index_path, transcript_dir, query, tokens, args.limit)

    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

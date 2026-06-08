from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

from corpus_utils import normalize_lower
from search_corpus import (
    infer_advisor_corpus_path,
    load_jsonl_rows,
    search_packaged_corpus,
    search_raw_corpus,
    tokenize,
)


SENTENCE_SPLIT_RE = re.compile(r"[。！？!?；;\n]+")
CLAIM_HINTS = (
    "本质",
    "核心",
    "关键",
    "应该",
    "不要",
    "先",
    "流量",
    "变现",
    "团队",
    "老板",
    "定位",
    "风口",
    "赛道",
    "项目",
    "操盘",
    "分润",
)

TOPIC_JUDGMENTS = {
    "strategy": "先看赛道、定位和风口，不要一上来就把问题缩成单点技巧。",
    "traffic": "流量是前置变量，内容和分发没有起来，后面的成交和放大都做不深。",
    "monetization": "变现不是孤立动作，通常要建立在更对的项目、更高的客单和更稳定的流量之上。",
    "founder": "老板和核心操盘手的认知、取舍和分配方式，会直接决定上限。",
    "operations": "要把方法做成可复制的流程，而不是靠单点能人硬顶。",
    "general": "先抓住最核心的矛盾，再决定是放大、收缩还是换方向。",
}

TOPIC_ACTIONS = {
    "strategy": "先重新判断赛道、目标人群和风口位置，确认是不是值得继续重压。",
    "traffic": "围绕一个主IP或主叙事做连续内容，不要在多个方向上分散发力。",
    "monetization": "先确认高利润或高转化项目，再放大流量，不要用低利润项目硬堆规模。",
    "founder": "把老板亲自抓的事情缩到定位、关键人和分润机制，不要事事自己下场。",
    "operations": "把 SOP、操盘手训练和分工机制固化下来，保证能复制第二个、第三个结果。",
    "general": "先解决最影响结果的一个瓶颈，再扩到第二层问题。",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate a structured Can Ge style advisor brief from the packaged advisor corpus."
    )
    parser.add_argument("--query", required=True, help="User question or business problem.")
    parser.add_argument("--index-path", required=False, help="Path to corpus-index.jsonl for fallback search.")
    parser.add_argument("--advisor-corpus", required=False, help="Path to advisor-corpus.jsonl.")
    parser.add_argument("--transcript-dir", required=False, help="Path to raw transcript directory for fallback search.")
    parser.add_argument("--limit", type=int, default=6, help="Number of top source videos to use. Default: 6")
    parser.add_argument("--evidence-limit", type=int, default=6, help="Maximum number of evidence bullets. Default: 6")
    parser.add_argument("--output", required=False, help="Optional path to write the advisor brief markdown.")
    return parser.parse_args()


def load_advisor_lookup(advisor_corpus_path: Path | None) -> dict[str, dict]:
    if not advisor_corpus_path or not advisor_corpus_path.exists():
        return {}
    return {row["video_id"]: row for row in load_jsonl_rows(advisor_corpus_path)}


def split_sentences(text: str) -> list[str]:
    raw_parts = SENTENCE_SPLIT_RE.split(text)
    sentences = []
    for part in raw_parts:
        part = re.sub(r"\s+", " ", part).strip()
        if len(part) < 10:
            continue
        if len(part) > 220:
            part = part[:220].rstrip()
        sentences.append(part)
    return sentences


def score_sentence(sentence: str, query: str, tokens: list[str], base_score: int) -> int:
    sentence_norm = normalize_lower(sentence)
    score = max(1, base_score // 2)
    if query and query in sentence_norm:
        score += 30
    for token in tokens:
        hits = sentence_norm.count(token)
        if hits:
            score += min(4, hits) * 6
    for hint in CLAIM_HINTS:
        if hint in sentence:
            score += 4
    return score


def is_candidate_sentence(sentence: str, tokens: list[str]) -> bool:
    sentence_norm = normalize_lower(sentence)
    if any(token in sentence_norm for token in tokens if len(token) >= 2):
        return True
    if any(hint in sentence for hint in CLAIM_HINTS):
        return True
    return False


def collect_evidence(results: list[dict], advisor_lookup: dict[str, dict], query: str, tokens: list[str], evidence_limit: int) -> list[dict]:
    candidates = []
    seen_sentences = set()
    for result in results:
        row = advisor_lookup.get(result["video_id"], {})
        text = row.get("text") or result.get("snippet") or ""
        sentences = split_sentences(text)
        scored_sentences = []
        for sentence in sentences:
            sent_key = normalize_lower(sentence)
            if sent_key in seen_sentences:
                continue
            if not is_candidate_sentence(sentence, tokens):
                continue
            scored_sentences.append(
                {
                    "video_id": result["video_id"],
                    "title": result.get("title"),
                    "sentence": sentence,
                    "topics": result.get("topics", []),
                    "source_url": result.get("source_url"),
                    "score": score_sentence(sentence, query, tokens, result["score"]),
                }
            )
        scored_sentences.sort(key=lambda item: (-item["score"], item["sentence"]))
        for item in scored_sentences[:1]:
            seen_sentences.add(normalize_lower(item["sentence"]))
            candidates.append(item)

    candidates.sort(key=lambda item: (-item["score"], item["video_id"]))
    return candidates[:evidence_limit]


def summarize_topics(results: list[dict]) -> list[str]:
    counter: Counter[str] = Counter()
    for result in results:
        for topic in result.get("topics", []):
            counter[topic] += max(1, result["score"] // 10)
    ranked = [topic for topic, _ in counter.most_common()]
    return ranked or ["general"]


def build_judgment(topics: list[str]) -> str:
    lines = []
    for topic in topics[:3]:
        line = TOPIC_JUDGMENTS.get(topic)
        if line and line not in lines:
            lines.append(line)
    return " ".join(lines[:2]) if lines else TOPIC_JUDGMENTS["general"]


def build_inference(topics: list[str], results: list[dict]) -> str:
    top_topic = topics[0] if topics else "general"
    if top_topic == "traffic":
        return "从高分语料看，参哥通常会把这类问题先还原成流量和表达能力的问题，然后再讨论成交和团队放大。"
    if top_topic == "monetization":
        return "从高分语料看，参哥更看重项目质量、客单和利润结构，而不是只看表面规模。"
    if top_topic == "founder":
        return "从高分语料看，参哥会把结果先归因到老板认知、选人和分钱方式，再谈执行细节。"
    if top_topic == "strategy":
        return "从高分语料看，参哥会先判断你是不是站在正确赛道和风口里，再决定是否继续重投入。"
    if top_topic == "operations":
        return "从高分语料看，参哥会优先追问流程、复制能力和操盘手体系，而不是只看单点结果。"
    return "从高分语料看，参哥更倾向于先抓主矛盾，再决定打法，而不是平均用力。"


def build_actions(topics: list[str]) -> list[str]:
    actions = []
    for topic in topics:
        action = TOPIC_ACTIONS.get(topic)
        if action and action not in actions:
            actions.append(action)
    if TOPIC_ACTIONS["general"] not in actions:
        actions.append(TOPIC_ACTIONS["general"])
    return actions[:4]


def format_brief(query: str, results: list[dict], evidence: list[dict], topics: list[str]) -> str:
    lines = [
        "# Advisor Brief",
        "",
        f"Question: {query}",
        "",
        "## Direct View",
        "",
        build_judgment(topics),
        "",
        "## Corpus-Backed Claims",
        "",
    ]
    for item in evidence:
        lines.append(f"- [{item['video_id']}] {item['title']}: {item['sentence']}")

    lines.extend(
        [
            "",
            "## Inference",
            "",
            build_inference(topics, results),
            "",
            "## Action Plan",
            "",
        ]
    )
    for index, action in enumerate(build_actions(topics), start=1):
        lines.append(f"{index}. {action}")

    lines.extend(
        [
            "",
            "## References",
            "",
        ]
    )
    for result in results:
        topic_text = ", ".join(result.get("topics", [])) or "general"
        lines.append(
            f"- [{result['video_id']}] {result['title']} | score={result['score']} | topics={topic_text} | {result.get('source_url') or ''}"
        )

    return "\n".join(lines) + "\n"


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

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

    if not results:
        raise SystemExit("No relevant corpus matches found for the query.")

    advisor_lookup = load_advisor_lookup(advisor_corpus_path)
    evidence = collect_evidence(results, advisor_lookup, query, tokens, args.evidence_limit)
    topics = summarize_topics(results)
    brief = format_brief(args.query, results, evidence, topics)

    if args.output:
        output_path = Path(args.output).expanduser()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(brief, encoding="utf-8")

    print(brief)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

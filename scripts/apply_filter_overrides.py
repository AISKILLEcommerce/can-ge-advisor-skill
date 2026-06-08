from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Apply manual decision overrides to filtered corpus results.")
    parser.add_argument("--filter-path", required=True, help="Path to filter-decisions.jsonl.")
    parser.add_argument("--overrides-path", required=True, help="Path to manual overrides JSON.")
    parser.add_argument("--output-dir", required=True, help="Directory where updated decision artifacts will be written.")
    return parser.parse_args()


def slugify_decision(decision: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", decision.lower()).strip("-")


def load_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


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
    filter_path = Path(args.filter_path).expanduser()
    overrides_path = Path(args.overrides_path).expanduser()
    output_dir = Path(args.output_dir).expanduser()

    rows = load_jsonl(filter_path)
    overrides = json.loads(overrides_path.read_text(encoding="utf-8"))
    overrides_by_id = {row["video_id"]: row for row in overrides}

    counter = Counter()
    grouped: dict[str, list[dict]] = defaultdict(list)
    applied = 0

    for row in rows:
        override = overrides_by_id.get(row["video_id"])
        if override:
            row["decision"] = override["decision"]
            row["manual_override"] = {
                "decision": override["decision"],
                "reason": override.get("reason", ""),
            }
            applied += 1
        counter[row["decision"]] += 1
        grouped[row["decision"]].append(row)

    rows.sort(key=lambda item: item["video_id"])
    write_jsonl(output_dir / "filter-decisions.jsonl", rows)
    write_json(output_dir / "filter-summary.json", {"counts": dict(counter), "total": len(rows), "manual_overrides_applied": applied})

    for decision, decision_rows in grouped.items():
        write_json(output_dir / f"{slugify_decision(decision)}.json", decision_rows)

    # Preserve commonly-used file names even when a bucket is empty.
    for decision in ("keep", "review", "drop-ad", "drop-vlog", "drop-unusable"):
        decision_rows = grouped.get(decision, [])
        write_json(output_dir / f"{slugify_decision(decision)}.json", decision_rows)

    print(json.dumps({"counts": dict(counter), "total": len(rows), "manual_overrides_applied": applied}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

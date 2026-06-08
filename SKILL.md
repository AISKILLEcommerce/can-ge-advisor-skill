---
name: can-ge-advisor
description: Distill and consult over the local Can Ge video corpus. Use when Codex needs to answer business, traffic, monetization, IP, short-video, founder growth, or strategy questions in a Can Ge style advisor voice, grounded in the downloaded videos, titles, links, and locally generated transcripts.
---

# Can Ge Advisor

## Overview

Use this skill to turn the downloaded Can Ge corpus into a grounded advisor workflow. Do not rely on memory alone. Build or refresh local indexes, transcribe only the most relevant videos, then answer with explicit separation between corpus-backed claims and your own inference.

## Workflow

1. Build the full advisor corpus when the local video set changes.

Run:

```powershell
python scripts/build_advisor_corpus.py --corpus-dir "<path-to-can-ge-corpus>" --work-dir references --model small --device auto --compute-type auto
```

This runs indexing, transcription, filtering, and packaging as a resumable pipeline.

2. Ensure the corpus index exists.

Run:

```powershell
python scripts/index_corpus.py --corpus-dir "<path-to-can-ge-corpus>" --output-dir references/generated
```

This creates:

- `references/generated/corpus-index.jsonl`
- `references/generated/corpus-summary.json`
- `references/generated/catalog.md`

3. Search the packaged advisor corpus for the user's topic.

Run:

```powershell
python scripts/search_corpus.py --advisor-corpus references/packaged/advisor-corpus.jsonl --index-path references/generated/corpus-index.jsonl --transcript-dir references/generated/transcripts --query "<query>"
```

This prefers the cleaned `advisor-corpus.jsonl` and falls back to raw transcripts only when the packaged corpus is missing.
Use search results to identify the most relevant `video_id`, title, source link, transcript path, and topic labels.

4. If search finds relevant titles but transcripts are missing, transcribe only the top few videos first.

Run:

```powershell
python scripts/transcribe_videos.py --index-path references/generated/corpus-index.jsonl --output-dir references/generated/transcripts --video-id 7312373311466409267
```

Default settings use `faster-whisper` with `tiny`, `cpu`, and `int8` for a low-friction first pass. Increase model size only when the user needs better fidelity.
If the environment is offline, `transcribe_videos.py` will first look for a matching cached Hugging Face snapshot under the local user cache before attempting a download.

5. Generate an advisor brief for the user's actual question.

Run:

```powershell
python scripts/answer_with_advisor.py --advisor-corpus references/packaged/advisor-corpus.jsonl --index-path references/generated/corpus-index.jsonl --transcript-dir references/generated/transcripts --query "<user-question>"
```

Short form:

```powershell
python scripts/ask_can_ge.py "<user-question>"
```

This produces a structured brief with:

- direct view
- corpus-backed claims
- inference
- action plan
- references

6. Read the relevant packaged corpus rows and synthesize an answer.

Use the packaged text and metadata together. Drop to raw transcript files only when you need longer context than the packaged search result snippet provides. Prefer 3-8 closely related videos over broad sampling.

## Answering Rules

- Start with a direct judgment, not a long preamble.
- Separate `corpus-backed claims` from `inference`.
- Convert the material into advisor output:
  - diagnosis
  - mechanism
  - action plan
  - risks or tradeoffs
- Cite evidence with `video_id + title` when making non-obvious claims.
- If the corpus is thin on a topic, say so and narrow the answer to what the corpus actually covers.
- If no transcript exists yet, say that the current answer is metadata-only and lower confidence.

## Retrieval Guidance

- For broad requests like "How would Can Ge view my project?", search for the user's industry, growth stage, monetization model, and bottleneck separately.
- For execution questions, bias toward videos whose titles mention concrete levers such as traffic, monetization, IP, founder circles, cognition, entrepreneurship, boss, team, sales, or short video.
- For founder questions, prefer transcripts that contain diagnosis and prescriptions rather than pure interviews.
- If multiple videos conflict, report the conflict instead of averaging them away.

## Generated Artifacts

- `references/generated/corpus-index.jsonl`: master metadata index
- `references/generated/catalog.md`: human-readable catalog
- `references/generated/transcripts/<video_id>.md`: transcript markdown
- `references/generated/transcripts/<video_id>.json`: raw transcript payload
- `references/generated/transcripts/transcripts-manifest.json`: batch transcription status
- `references/filtered/filter-decisions.jsonl`: keep/drop/review decisions
- `references/packaged/advisor-corpus.jsonl`: filtered advisor-ready corpus
- `references/packaged/advisor-corpus-summary.json`: packaging summary

## Maintenance

- Re-run `index_corpus.py` whenever new video folders are added under the corpus root.
- Keep transcripts incremental. Do not transcribe all videos by default unless the user explicitly asks for a full offline build.
- If transcription quality is poor, retry the same `video_id` with a larger model before changing the skill instructions.

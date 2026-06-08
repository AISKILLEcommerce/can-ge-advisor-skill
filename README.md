# can-ge-advisor

`can-ge-advisor` is a Codex skill for answering business, traffic, monetization, IP, and founder questions in a Can Ge-style advisor voice, grounded in a local video corpus.

## What is included

- `SKILL.md`: the skill definition and operating workflow
- `scripts/`: corpus indexing, transcription, filtering, packaging, retrieval, and answer generation
- `agents/openai.yaml`: agent UI metadata

## What is not included

This public repo does **not** include:

- downloaded source videos
- generated transcripts
- packaged corpus outputs
- run logs

You need to build those locally from your own corpus.

## Requirements

- Python 3.10+
- `faster-whisper`
- `ctranslate2`

Install:

```powershell
python -m pip install -r requirements.txt
```

## Typical workflow

1. Build or refresh the corpus index:

```powershell
python scripts/index_corpus.py --corpus-dir "<path-to-can-ge-corpus>" --output-dir references/generated
```

2. Transcribe only the videos you need first:

```powershell
python scripts/transcribe_videos.py --index-path references/generated/corpus-index.jsonl --output-dir references/generated/transcripts --video-id 7312373311466409267
```

3. Filter and package the advisor corpus:

```powershell
python scripts/filter_corpus.py --index-path references/generated/corpus-index.jsonl --transcript-dir references/generated/transcripts --output-dir references/filtered
python scripts/package_corpus.py --index-path references/generated/corpus-index.jsonl --transcript-dir references/generated/transcripts --filter-path references/filtered/filter-decisions.jsonl --output-dir references/packaged
```

4. Ask a question:

```powershell
python scripts/ask_can_ge.py "关于AI的项目什么能做,什么不能做？"
```

## Notes

- The skill is designed around local-first retrieval, not memory-only answering.
- Public release is limited to the reusable skill logic. Keep corpus artifacts private unless you are certain you have the rights to publish them.

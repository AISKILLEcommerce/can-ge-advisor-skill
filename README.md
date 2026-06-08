# shen-ge-skill

`shen-ge-skill` 是公开发布的 Codex skill 仓库，当前主要内容是 `can-ge-advisor`。

`shen-ge-skill` is a public Codex skill repository. Its primary published asset right now is `can-ge-advisor`.

## 项目说明 | Overview

`can-ge-advisor` 用本地参哥视频语料做检索、转录、过滤、打包和问答，适合回答商业、流量、变现、IP 与创业判断类问题。

`can-ge-advisor` is a local-first advisor skill that indexes, transcribes, filters, packages, and queries a Can Ge video corpus for business, traffic, monetization, IP, and founder-oriented questions.

## 包含内容 | Included

- `SKILL.md`：skill 定义和工作流说明
- `scripts/`：索引、转录、过滤、打包、检索、生成回答所需脚本
- `agents/openai.yaml`：agent 展示元数据

- `SKILL.md`: skill definition and workflow
- `scripts/`: scripts for indexing, transcription, filtering, packaging, retrieval, and answer generation
- `agents/openai.yaml`: agent display metadata

## 不包含内容 | Not Included

这个公开仓库默认不包含以下本地语料产物：

This public repository intentionally does not include these local corpus artifacts:

- 原始下载视频
- 生成后的 transcript
- 打包后的 advisor corpus
- 运行日志

- downloaded source videos
- generated transcripts
- packaged advisor corpus outputs
- run logs

这些内容需要你在本地基于自己的语料自行构建。

You are expected to build these locally from your own corpus.

## 依赖 | Requirements

- Python 3.10+
- `faster-whisper`
- `ctranslate2`

安装命令：

Install with:

```powershell
python -m pip install -r requirements.txt
```

## 基本流程 | Typical Workflow

1. 建立或刷新索引：

1. Build or refresh the corpus index:

```powershell
python scripts/index_corpus.py --corpus-dir "<path-to-can-ge-corpus>" --output-dir references/generated
```

2. 先转录最相关的视频：

2. Transcribe only the most relevant videos first:

```powershell
python scripts/transcribe_videos.py --index-path references/generated/corpus-index.jsonl --output-dir references/generated/transcripts --video-id 7312373311466409267
```

3. 过滤并打包 advisor corpus：

3. Filter and package the advisor corpus:

```powershell
python scripts/filter_corpus.py --index-path references/generated/corpus-index.jsonl --transcript-dir references/generated/transcripts --output-dir references/filtered
python scripts/package_corpus.py --index-path references/generated/corpus-index.jsonl --transcript-dir references/generated/transcripts --filter-path references/filtered/filter-decisions.jsonl --output-dir references/packaged
```

4. 提问：

4. Ask a question:

```powershell
python scripts/ask_can_ge.py "关于AI的项目什么能做，什么不能做？"
```

## 说明 | Notes

- 这是一个本地优先的检索型 skill，不是纯记忆式回答工具。
- 如果你没有相关内容的公开权利，不要把本地语料、转录结果或打包结果一起发到公开仓库。

- This is a local-first retrieval skill, not a memory-only answering tool.
- Do not publish local corpus files, transcripts, or packaged outputs unless you are certain you have the rights to make them public.

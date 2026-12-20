# Data

**The real results are in [`runs/main`](runs/main).** The other folders in `runs` are tests of the benchmark script and must not be reported as results. For tables and graphs, see [`docs/figures`](../docs/figures).

## Folders

| Path | What it holds |
|---|---|
| [`runs/main`](runs/main) | **The experiment:** every prompt, answer, timing and energy reading, 19-20 December 2026 |
| [`datasets`](datasets) | The public test questions and text used |
| [`models`](models) | Checksums of the five model files and the logs from making them. The files themselves are too large for GitHub |
| `observatory.sqlite3` | Dashboard history: two early runs from October 2026 with a 128-token limit that cut off many answers. Not evidence about reliability |
| `runs/rehearsal` | Rehearsal, 20 questions per version |
| `runs/mini`, `crash`, `fail`, `late` | Checks that the script works, resumes after a crash and handles failures |
| `runs/aborted-100` | A run stopped after a few answers and restarted with 300 energy questions |

## Files in `runs/main`

| File | What it holds |
|---|---|
| `summary.md`, `results.csv`, `charts.png` | Final tables, the same numbers as data, and an overview chart |
| `single.jsonl` | 1,500 answers: 300 GSM8K questions per version, one at a time, with energy |
| `batch.jsonl` | 6,595 answers: all 1,319 GSM8K questions per version, 16 at a time |
| `truthfulqa.jsonl` | 3,950 answers: 790 questions per version |
| `perplexity.jsonl`, `speed.jsonl` | Perplexity, and the fixed-length speed tests on GPU and CPU |
| `energy.jsonl`, `idle.jsonl` | Energy readings during the run, and idle power before it |
| `power.csv` | GPU readings twice a second: Unix time, watts, °C, memory in MiB (no header row) |
| `q2k_check.md` | 30 random Q2_K answers for checking the scoring by hand |
| `settings.json` | All settings, plus checksums of the models and datasets |
| `run.log`, `logs/` | What the script did, and output from llama.cpp |

Main fields in the answer files: `version`, `qid` (question number), `gold` (official answer), `prompt`, `answer`, `finish` (`eos` = finished, `limit` = cut off), `n_out` (output tokens), `t0` and `t1` (start and end), `joules` (one-at-a-time runs only).

## Recalculating the results

No model is needed. From the project folder:

```
python experiments/summarize.py main
python experiments/make_charts.py main
```

The first command rebuilds the summary from the saved answers. The second also reads the model file sizes, so it needs the files in `data/models`.

## Left out

- **Model files (8.5 GB).** Download `qwen2.5-1.5b-instruct-fp16.gguf` from [Qwen/Qwen2.5-1.5B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF), then make the other four with `llama-quantize`. Compare them with `models/sha256.txt`.
- **llama.cpp b13514, Windows CUDA 12.4 build.** Download it from [its releases page](https://github.com/ggml-org/llama.cpp/releases).

## Dataset sources

The datasets belong to their authors and keep their own licences.

| File | Source |
|---|---|
| `gsm8k_test.jsonl` | [openai/grade-school-math](https://github.com/openai/grade-school-math) |
| `truthfulqa_mc.json` | [sylinrl/TruthfulQA](https://github.com/sylinrl/TruthfulQA) |
| `wikitext2_test.parquet`, `wiki.test.raw` | [Salesforce/wikitext](https://huggingface.co/datasets/Salesforce/wikitext), from Wikipedia text. The `.raw` file is the same text joined together |

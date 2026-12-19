# Overnight run: build, prove, launch

Read with `CLAUDE.md`. Where they differ, this file wins.

**Goal:** by morning, trustworthy GSM8K accuracy and GPU energy per correct answer for five versions of Qwen2.5-1.5B-Instruct. Everything else is optional.

**Approved by the user:** the plan, using the files in `data/models` (checksums already verified), small Python packages in `.venv`, the public datasets, and launching the run. Don't change Windows settings, push to Git, or stop programs you didn't start.

**Deadline:** 07:30 local time. The script must finish cleanly by then.

## Claude budget (tight)

- Core first. Optional parts get at most two fix attempts, then drop them and say so.
- Don't re-plan, search the literature, use subagents, or read raw answers and long logs. Print counts and the last few lines only.
- If usage runs low at any point, launch the core as soon as it has passed the checks below.
- After launch, check once that results are being saved, then stop. Don't poll.

## Stages, in priority order

| # | Stage | Type |
|---|---|---|
| 1 | Energy: 100 GSM8K questions, one at a time, GPU, all versions, rotating versions every 20 questions. Record idle power for 60 s first | Core |
| 2 | GSM8K, all 1,319 questions, batched, in blocks of about 165. Every version finishes a block before the next block starts; rotate the version order | Core |
| 3 | WikiText-2 perplexity with `llama-perplexity` | Optional |
| 4 | Speed and memory: fixed 128/512/2,048-token prompts on GPU, then a short 4-thread CPU test | Optional |
| 5 | TruthfulQA multiple choice, scored from answer probabilities | Optional |

Skip IFEval and the dashboard page.

## Failure handling the script must have

**Losing work**
- Append each answer to a JSONL file and flush it to disk immediately. On resume, skip finished items and tolerate a half-written last line.
- Save the full prompt, raw answer, token counts, finish reason, timing and settings. Scoring reads these files, so a scorer bug can be fixed later without rerunning the model.
- Rebuild `summary.md` and the charts after every block, so there is always a usable result. Write to a temporary file, then replace.

**Stopping or hanging**
- Every request has a timeout. If `llama-server` crashes or stops responding, restart it and retry the question. After 3 failures, record an error and move on.
- After 5 errors in a row, skip that version's block, log it and continue. One failed stage must never stop the others.
- Keep Windows awake with `SetThreadExecutionState`. Run detached from VS Code. A lock file prevents two copies running at once; ignore it if its process is gone.
- If the laptop goes onto battery, pause until AC power returns.

**Silently wrong results**
- Before each version, confirm the right file is loaded, all layers are on the GPU, and each slot has at least 2,048 tokens of context. With parallel slots, llama.cpp may divide the total context between them.
- Choose the number of parallel slots once, using FP16 (the largest), and use it for every version. Never change it partway.
- Store a hash of the settings. Refuse to resume if they changed.
- Temperature 0, fixed seed, 1,024-token limit, same prompt and chat template for every version. Disable prompt caching in timed tests.
- Count errors, unparseable answers and cut-offs separately. Never drop them silently.
- Mark energy readings invalid if power samples are missing. Log GPU temperature. Pause at 87 °C until it falls below 75 °C.
- Analyse only blocks that every version completed, and report how many questions that covers.

**Environment**
- Use UTF-8 everywhere; printing Unicode has already crashed scripts on this laptop.
- Download datasets and install packages before launch. The run must work offline.
- Before starting, check for 5 GB of free disk space, a free local port, AC power, and no other program using much GPU memory. Unload any Ollama model.
- Stop only processes the script started, by process ID.

**Running out of time**
- Estimate each block from measured speed. Don't start a block that can't finish by the deadline. Keep the last 10 minutes for the summary.

## Prove it before launch

1. **Versions:** all five load and answer one question sensibly. Record file sizes and checksums.
2. **Mini run:** every stage end to end with 3 questions per version, including `summary.md` and the charts.
3. **Crash test:** kill the script mid-run, resume, and confirm no lost or duplicate answers. Then kill `llama-server` mid-run and confirm it recovers.
4. **Rehearsal:** 20 GSM8K questions per version. Show the user 30 scored answers, including every wrong, unparseable and cut-off one that fits. **Wait for the user's OK.**
5. **Sanity check:** stop and tell the user if FP16 scores outside 40-90% or has more than 5% cut-offs.
6. **Time check:** tell the user how many questions will fit before the deadline.

Keep rehearsal output separate from the real results.

## After launch, give the user

- One double-click `.bat` file that resumes the run after a crash or restart.
- The path of a small `status.txt` showing the stage, progress, errors and estimated finish time.
- Confirmation that closing VS Code won't stop it.

## summary.md must contain

For each version: questions counted, accuracy with 95% CI, change from FP16 with a McNemar test, mean tokens per answer, cut-offs, errors, flips compared with the batch-vs-single noise floor, tokens/s, peak VRAM, GPU joules per token, and GPU joules per correct answer (label how it was derived). Then any skipped stages and warnings. No conclusions: those are written in the morning.

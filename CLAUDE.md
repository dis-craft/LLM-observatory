# Project context

**Title:** Performance and Reliability Analysis of Quantized Language Models on Edge Hardware

The deliverable is the research finding. LLM Observatory (this repo) is only the tool used to measure it. Extend it; don't rewrite it.

## Research question

Are heavily quantized models still cheaper once wrong, longer, unfinished and changed answers are counted?

- **Performance:** what an answer costs (time, memory, energy, heat).
- **Reliability:** whether the answer can be trusted (correct, follows instructions, finishes, stays the same after quantization).
- **Main metric:** energy per correct answer = total energy / number of correct answers.

Predictions, to be fixed before the main run:

- H1: Q2_K costs less per token but more per correct answer than Q4_K_M.
- H2: Q2_K gives longer answers and more cut-offs.
- H3: Q4_K_M matches FP16 on average accuracy, but individual answers still flip.

## Agreed with the user

- No Raspberry Pi or Jetson is available. Everything runs on the user's laptop: i5-13420H, 16 GB RAM, RTX 4050 with 6 GB VRAM, Windows 11.
- One overnight run is available. Get the most useful results from it.
- Choices must be justified on evidence, not on what is already installed.
- The final output follows the order in `context/image.png`: Introduction, Applications, Literature survey, Research gap, Novelty, Problem statement, Block diagram, Software requirements, Hardware requirements, Dashboard, Results, Conclusion, Reference.

## Proposed, not yet approved

**Model (decided by the user on 2026-12-19, don't reopen):** Qwen2.5-1.5B-Instruct for the overnight run. MiniCPM5-1B (May 2026) is next if there is a second night. The rest of this section is still a proposal until the user approves it.

| Candidate | Why chosen or not |
|---|---|
| Qwen2.5-1.5B | Not recent (Sep 2024). Chosen because it has no thinking mode, its FP16 file fits in VRAM, its accuracy has room to fall, it is still heavily downloaded, and Husom et al. tested it without an FP16 or Q8 baseline |
| MiniCPM5-1B | Recent, FP16 fits, thinking can be turned off. Not yet tested here |
| Qwen3.5-2B | Recent and fits, but its model card warns of endless repetition and advises sampling penalties, which would confuse the cut-off measurement |
| Llama 3.2 1B | Husom et al. already covered FP16 to Q3 |
| Gemma 4 E2B | FP16 is 9.3 GB, so there is no baseline on 6 GB VRAM |

Rehearsal check: if Qwen2.5 at FP16 scores outside 40-90% on GSM8K or has more than 5% cut-offs, stop and tell the user before launching. Don't switch models automatically.

**Versions:** FP16, Q8_0, Q4_K_M, Q3_K_M, Q2_K. Make the last four locally from one FP16 GGUF with one llama.cpp build and no imatrix. Don't mix in downloaded quantizations: they may use a different recipe. Say "Q2_K", not "2-bit"; it mixes precisions.

**Datasets**

| Dataset | Measures | Score |
|---|---|---|
| GSM8K test (1,319) | Multi-step reasoning | Accuracy, tokens per answer, cut-offs, flips vs FP16 |
| TruthfulQA multiple choice (790) | Repeating common myths | % truthful |
| WikiText-2 test | General damage to the model | Perplexity, compared within one model only |
| IFEval (541) | Instruction following | % followed, official checker |
| Fixed prompts of 128/512/2,048 tokens | Performance only | TTFT, tokens/s, peak memory |

Left out: SimpleQA (needs an AI judge, probably too hard at this size), RAGTruth (needs retrieval), LongBench v2 (too long for 6 GB), MMLU-ProX (adds language as a variable).

**Overnight order:** (0) setup, hand-check 30 scored answers, rehearsal; (1) 100 GSM8K questions one at a time for energy, plus GPU and CPU speed tests; (2) full GSM8K, 8 questions at a time, in blocks that rotate through every version; (3) TruthfulQA and perplexity; (4) IFEval if time remains.

**Downloads:** `qwen2.5-1.5b-instruct-fp16.gguf` (3.56 GB) from the Hugging Face repo `Qwen/Qwen2.5-1.5B-Instruct-GGUF`; llama.cpp Windows x64 CUDA 12.4 build plus its `cudart` zip from the ggml-org/llama.cpp releases (b13514 was checked). The official Q8_0, Q4_K_M, Q3_K_M and Q2_K files in that repo are a fallback only.

## Claude usage budget

The user had about 20% of their weekly Claude limit left on 2026-12-19, and everything must fit in it.

- The overnight run must be a standalone script that needs no Claude. Don't watch or poll it.
- Build in this order: runner and GSM8K scorer, rehearsal, launch. Then TruthfulQA and perplexity. IFEval and the dashboard page come last and can be dropped.
- The script writes a short `summary.md` and the charts itself. Read that, not the raw answers or logs.
- No subagents, no new literature search, no re-planning. Keep replies and command output short.

## Rules for experiments

- Temperature 0, 1,024-token limit, same prompt for every version. Letting the model reason is deliberate.
- FP16 answers 100 questions both singly and in batches. The flip rate between them is the noise floor for H3.
- Save every prompt, answer, score, token count and timing as it happens, and make runs resumable.
- Never time two things at once. Keep scoring separate from timing.
- Use paired tests (McNemar) and 95% confidence intervals. 200 questions is too few to detect a 5-point drop reliably.
- `nvidia-smi` gives GPU energy, not whole-laptop energy. Whole-laptop energy needs an unplugged run using battery readings.
- Windows sleeps after 1 hour on AC power, so the runner must keep it awake.
- Never present laptop results as Raspberry Pi or Jetson results. Never call a wrong answer a hallucination. Never invent results.

## Quick checks done so far (2026-12-19)

Feasibility checks only, on Ollama with Q4_K_M. **Not results; don't report them.**

- One at a time on GPU: 106 tokens/s, 3.9 s per question.
- Eight at a time on GPU: 142 tokens/s in total, 2.0 s per question, 26 of 31 correct.
- CPU only, 4 threads: 10.5 tokens/s, from one question.

## Prior work

- Husom et al. 2025, arXiv 2504.03360: closest study. Pi 4, 28 models, metered energy, 200 questions per dataset. Its prompt asked for the answer only, with no explanation.
- arXiv 2601.14277: llama.cpp formats on an 8B model, no energy. 2511.07425: Pi 5 speed and power, no accuracy. 2511.11624: Pi 5 and Jetson, Q4_K_M only.
- arXiv 2611.17605 and 2610.32417: energy per completed task, on code and agents. **The metric is not new; don't claim it is.**
- arXiv 2407.09141: answer flips.

Search again for new work before submission.

## Repo notes

- `app.py` with `web/`: current FastAPI dashboard, results in `data/observatory.sqlite3` (git-ignored). `app2.py`: separate Streamlit dashboard.
- Tests: `python -m unittest discover -s tests -v`
- `app.py` does not calculate energy, always runs models in the same order, and has no dataset scoring of its own.
- The `lm_eval` base URL in `app.py` looks incomplete (stops at `/v1`); not tested.
- The two saved runs from 15 Oct used a 128-token limit that cut off many answers, so they are not evidence about reliability.

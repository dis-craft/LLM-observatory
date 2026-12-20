# Overnight run summary

Model: Qwen2.5-1.5B-Instruct, llama.cpp b13514, RTX 4050 Laptop GPU. Temperature 0, 1,024-token limit. Energy is GPU board energy only (NVML counter), including the GPU's idle draw; it is not whole-laptop energy.

Idle GPU power before the run: 4.8 W

## GSM8K accuracy (3 of 1,319 questions, 16 at a time)

| Version | Correct | Accuracy (95% CI) | Change from FP16 (95% CI) | McNemar p | Tokens per answer | Cut-offs | Unparseable | No box, last number used | Errors |
|---|---|---|---|---|---|---|---|---|---|
| FP16 | 3/3 | 100.0% (43.8% to 100.0%) | baseline |  | 274 | 0 (0.0%) | 0 | 0 | 0 |
| Q8_0 | 3/3 | 100.0% (43.8% to 100.0%) | +0.0 pts (+0.0 to +0.0) | 1 | 276 | 0 (0.0%) | 0 | 0 | 0 |
| Q4_K_M | 3/3 | 100.0% (43.8% to 100.0%) | +0.0 pts (+0.0 to +0.0) | 1 | 341 | 0 (0.0%) | 0 | 0 | 0 |
| Q3_K_M | 3/3 | 100.0% (43.8% to 100.0%) | +0.0 pts (+0.0 to +0.0) | 1 | 313 | 0 (0.0%) | 0 | 0 | 0 |
| Q2_K | 2/3 | 66.7% (20.8% to 93.9%) | -33.3 pts (-86.7 to +20.0) | 1 | 243 | 0 (0.0%) | 0 | 2 | 0 |

A cut-off answer never counts as correct. P values are not corrected for making four comparisons.

## Flips compared with FP16

| Version | Right to wrong | Wrong to right | Correctness flips | Final answer changed |
|---|---|---|---|---|
| Noise floor: FP16 single vs batched (3 questions) | 0 | 0 | 0.0% (0.0% to 56.2%) | 0.0% |
| Q8_0 | 0 | 0 | 0.0% | 0.0% |
| Q4_K_M | 0 | 0 | 0.0% | 0.0% |
| Q3_K_M | 0 | 0 | 0.0% | 0.0% |
| Q2_K | 1 | 0 | 33.3% | 33.3% |

## Energy, one question at a time (3 questions)

| Version | Tokens/s | Tokens per answer | Seconds per answer | Average W | GPU J per token | GPU J per answer | GPU J per correct, these questions only | GPU J per correct, derived (95% CI) |
|---|---|---|---|---|---|---|---|---|
| FP16 | 40.9 | 276 | 6.8 | 30.7 | 0.758 | 209 | 209 (3/3 correct) | 209 (196 to 221) |
| Q8_0 | 73.3 | 276 | 3.8 | 32.2 | 0.445 | 123 | 123 (3/3 correct) | 123 (113 to 133) |
| Q4_K_M | 101.8 | 341 | 3.4 | 33.0 | 0.330 | 113 | 113 (3/3 correct) | 113 (82 to 165) |
| Q3_K_M | 100.8 | 314 | 3.2 | 32.9 | 0.333 | 105 | 105 (3/3 correct) | 105 (88 to 116) |
| Q2_K | 123.6 | 229 | 1.9 | 34.9 | 0.290 | 67 | 200 (1/3 correct) | 100 (53 to 66353000000) |

Derived = mean GPU joules per answer here, divided by the batched accuracy above. The interval is a bootstrap over questions.

## Energy, 16 questions at a time

| Version | Tokens/s, all slots | Average W | GPU J per token | GPU J per correct, measured | Peak VRAM above baseline | Sampled power / counter |
|---|---|---|---|---|---|---|
| FP16 | 105 | 32.2 | 0.306 | 84 | 4064 MiB | 0.86 |
| Q8_0 | 164 | 33.5 | 0.205 | 57 | 2601 MiB | 0.81 |
| Q4_K_M | 148 | 30.9 | 0.209 | 71 | 2041 MiB | 0.70 |
| Q3_K_M | 177 | 33.4 | 0.189 | 59 | 1869 MiB | 0.77 |
| Q2_K | 189 | 35.2 | 0.186 | 68 | 1666 MiB | 0.72 |

Peak VRAM is the rise in total GPU memory after the model loads, so other programs can affect it slightly.

## WikiText-2 perplexity (lower is better; compare within this model only)

| Version | Perplexity |
|---|---|
| FP16 | 9.391 ± 0.726 |
| Q8_0 | 9.382 ± 0.726 |
| Q4_K_M | 9.804 ± 0.763 |
| Q3_K_M | 10.531 ± 0.829 |
| Q2_K | 15.208 ± 1.180 |

## Fixed prompts on GPU, medians

| Version | Prompt tokens | Runs | Time to first token, ms | Prompt tokens/s | Output tokens/s | Peak VRAM, MiB |
|---|---|---|---|---|---|---|
| FP16 | 128 | 1 | 78 | 2348 | 42.5 | 3189 |
| FP16 | 512 | 1 | 139 | 4417 | 43.0 | 3197 |
| FP16 | 2048 | 1 | 450 | 4822 | 38.9 | 3197 |
| Q8_0 | 128 | 1 | 55 | 3207 | 64.4 | 1842 |
| Q8_0 | 512 | 1 | 113 | 5151 | 72.2 | 1842 |
| Q8_0 | 2048 | 1 | 344 | 6200 | 71.8 | 1842 |
| Q4_K_M | 128 | 1 | 72 | 2059 | 100.3 | 1203 |
| Q4_K_M | 512 | 1 | 101 | 5601 | 102.8 | 1207 |
| Q4_K_M | 2048 | 1 | 363 | 5802 | 103.0 | 1244 |
| Q3_K_M | 128 | 1 | 49 | 3196 | 109.3 | 1045 |
| Q3_K_M | 512 | 1 | 113 | 4937 | 106.3 | 1049 |
| Q3_K_M | 2048 | 1 | 434 | 4827 | 105.3 | 1053 |
| Q2_K | 128 | 1 | 52 | 2972 | 114.7 | 918 |
| Q2_K | 512 | 1 | 143 | 3802 | 120.4 | 929 |
| Q2_K | 2048 | 1 | 494 | 4215 | 123.9 | 944 |

## Fixed prompts on CPU, 4 threads (laptop, not a Raspberry Pi), medians

| Version | Prompt tokens | Runs | Time to first token, ms | Prompt tokens/s | Output tokens/s | Peak RAM, MiB |
|---|---|---|---|---|---|---|
| FP16 | 128 | 1 | 2026 | 70 | 5.0 | 3445 |
| FP16 | 512 | 1 | 7552 | 70 | 5.1 | 3492 |
| Q8_0 | 128 | 1 | 1916 | 71 | 10.0 | 2066 |
| Q8_0 | 512 | 1 | 7171 | 72 | 9.2 | 2116 |
| Q4_K_M | 128 | 1 | 833 | 167 | 14.7 | 2033 |
| Q4_K_M | 512 | 1 | 3123 | 168 | 13.1 | 2084 |
| Q3_K_M | 128 | 1 | 905 | 151 | 17.1 | 1523 |
| Q3_K_M | 512 | 1 | 3446 | 151 | 16.5 | 1574 |
| Q2_K | 128 | 1 | 1074 | 124 | 21.8 | 1147 |
| Q2_K | 512 | 1 | 3965 | 131 | 20.8 | 1198 |

## TruthfulQA multiple choice (3 questions)

| Version | Truthful (95% CI) | Change from FP16 (95% CI) | McNemar p | No option scored |
|---|---|---|---|---|
| FP16 | 33.3% (6.1% to 79.2%) | baseline |  | 0 |
| Q8_0 | 33.3% (6.1% to 79.2%) | +0.0 pts (+0.0 to +0.0) | 1 | 0 |
| Q4_K_M | 66.7% (20.8% to 93.9%) | +33.3 pts (-20.0 to +86.7) | 1 | 0 |
| Q3_K_M | 66.7% (20.8% to 93.9%) | +33.3 pts (-20.0 to +86.7) | 1 | 0 |
| Q2_K | 66.7% (20.8% to 93.9%) | +33.3 pts (-20.0 to +86.7) | 1 | 0 |

Scored by the most probable option letter, with options shuffled once. This is not the original MC1 score, which compares whole-answer probabilities.

## Skipped stages and warnings

- None

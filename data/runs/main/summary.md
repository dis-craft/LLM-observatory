# Overnight run summary

Model: Qwen2.5-1.5B-Instruct, llama.cpp b13514, RTX 4050 Laptop GPU. Temperature 0, 1,024-token limit. Energy is GPU board energy only (NVML counter), including the GPU's idle draw; it is not whole-laptop energy.

Idle GPU power before the run: 2.4 W

## GSM8K accuracy (1,319 of 1,319 questions, 16 at a time)

| Version | Correct | Accuracy (95% CI) | Change from FP16 (95% CI) | McNemar p | Tokens per answer | Cut-offs | Unparseable | No box, last number used | Errors |
|---|---|---|---|---|---|---|---|---|---|
| FP16 | 972/1319 | 73.7% (71.2% to 76.0%) | baseline |  | 295 | 7 (0.5%) | 0 | 21 | 0 |
| Q8_0 | 980/1319 | 74.3% (71.9% to 76.6%) | +0.6 pts (-0.8 to +2.0) | 0.45 | 299 | 13 (1.0%) | 0 | 30 | 0 |
| Q4_K_M | 941/1319 | 71.3% (68.8% to 73.7%) | -2.4 pts (-4.4 to -0.3) | 0.033 | 298 | 11 (0.8%) | 0 | 80 | 0 |
| Q3_K_M | 870/1319 | 66.0% (63.4% to 68.5%) | -7.7 pts (-10.1 to -5.3) | 5.8e-10 | 301 | 14 (1.1%) | 0 | 55 | 0 |
| Q2_K | 316/1319 | 24.0% (21.7% to 26.3%) | -49.7 pts (-52.6 to -46.9) | 7.7e-169 | 406 | 276 (20.9%) | 0 | 835 | 0 |

A cut-off answer never counts as correct. P values are not corrected for making four comparisons.

## Flips compared with FP16

| Version | Right to wrong | Wrong to right | Correctness flips | Final answer changed |
|---|---|---|---|---|
| Noise floor: FP16 single vs batched (300 questions) | 1 | 1 | 0.7% (0.2% to 2.4%) | 1.7% |
| Q8_0 | 38 | 46 | 6.4% | 12.6% |
| Q4_K_M | 115 | 84 | 15.1% | 26.5% |
| Q3_K_M | 187 | 85 | 20.6% | 34.3% |
| Q2_K | 679 | 23 | 53.2% | 75.6% |

## Energy, one question at a time (300 questions)

| Version | Tokens/s | Tokens per answer | Seconds per answer | Average W | GPU J per token | GPU J per answer | GPU J per correct, these questions only | GPU J per correct, derived (95% CI) |
|---|---|---|---|---|---|---|---|---|
| FP16 | 42.7 | 297 | 7.0 | 31.4 | 0.744 | 221 | 292 (227/300 correct) | 300 (285 to 316) |
| Q8_0 | 72.9 | 305 | 4.2 | 32.2 | 0.449 | 137 | 181 (226/300 correct) | 184 (174 to 195) |
| Q4_K_M | 101.9 | 302 | 3.0 | 32.9 | 0.330 | 100 | 137 (218/300 correct) | 140 (133 to 147) |
| Q3_K_M | 100.2 | 303 | 3.1 | 32.7 | 0.335 | 101 | 157 (194/300 correct) | 154 (145 to 163) |
| Q2_K | 117.3 | 398 | 3.5 | 32.5 | 0.283 | 113 | 512 (66/300 correct) | 470 (415 to 535) |

Derived = mean GPU joules per answer here, divided by the batched accuracy above. The interval is a bootstrap over questions.

## Energy, 16 questions at a time

| Version | Tokens/s, all slots | Average W | GPU J per token | GPU J per correct, measured | Peak VRAM above baseline | Sampled power / counter |
|---|---|---|---|---|---|---|
| FP16 | 321 | 38.4 | 0.120 | 48 | 4130 MiB | 0.75 |
| Q8_0 | 407 | 41.2 | 0.101 | 41 | 2637 MiB | 0.72 |
| Q4_K_M | 467 | 43.4 | 0.093 | 39 | 2010 MiB | 0.68 |
| Q3_K_M | 473 | 43.7 | 0.092 | 42 | 1855 MiB | 0.68 |
| Q2_K | 402 | 38.5 | 0.096 | 162 | 1714 MiB | 0.77 |

Peak VRAM is the rise in total GPU memory after the model loads, so other programs can affect it slightly.

## WikiText-2 perplexity (lower is better; compare within this model only)

| Version | Perplexity |
|---|---|
| FP16 | 10.184 ± 0.071 |
| Q8_0 | 10.188 ± 0.071 |
| Q4_K_M | 10.605 ± 0.075 |
| Q3_K_M | 11.434 ± 0.081 |
| Q2_K | 16.952 ± 0.122 |

## Fixed prompts on GPU, medians

| Version | Prompt tokens | Runs | Time to first token, ms | Prompt tokens/s | Output tokens/s | Peak VRAM, MiB |
|---|---|---|---|---|---|---|
| FP16 | 128 | 5 | 74 | 2488 | 43.8 | 3237 |
| FP16 | 512 | 5 | 131 | 4733 | 43.4 | 3237 |
| FP16 | 2048 | 5 | 478 | 4507 | 40.4 | 3237 |
| Q8_0 | 128 | 5 | 45 | 3941 | 77.8 | 1837 |
| Q8_0 | 512 | 5 | 97 | 6139 | 76.5 | 1837 |
| Q8_0 | 2048 | 5 | 355 | 5955 | 74.9 | 1837 |
| Q4_K_M | 128 | 5 | 45 | 3605 | 109.4 | 1207 |
| Q4_K_M | 512 | 5 | 91 | 6232 | 110.4 | 1207 |
| Q4_K_M | 2048 | 5 | 367 | 5722 | 107.9 | 1209 |
| Q3_K_M | 128 | 5 | 46 | 3551 | 111.5 | 1053 |
| Q3_K_M | 512 | 5 | 112 | 4963 | 105.9 | 1053 |
| Q3_K_M | 2048 | 5 | 426 | 4916 | 104.5 | 1055 |
| Q2_K | 128 | 5 | 50 | 3048 | 129.3 | 911 |
| Q2_K | 512 | 5 | 127 | 4330 | 121.4 | 911 |
| Q2_K | 2048 | 5 | 471 | 4414 | 123.6 | 913 |

## Fixed prompts on CPU, 4 threads (laptop, not a Raspberry Pi), medians

| Version | Prompt tokens | Runs | Time to first token, ms | Prompt tokens/s | Output tokens/s | Peak RAM, MiB |
|---|---|---|---|---|---|---|
| FP16 | 128 | 2 | 2172 | 65 | 5.1 | 3492 |
| FP16 | 512 | 2 | 8401 | 63 | 4.7 | 3493 |
| Q8_0 | 128 | 2 | 1973 | 70 | 9.3 | 2116 |
| Q8_0 | 512 | 2 | 7321 | 72 | 9.6 | 2117 |
| Q4_K_M | 128 | 2 | 790 | 177 | 15.1 | 2084 |
| Q4_K_M | 512 | 2 | 2986 | 176 | 14.3 | 2085 |
| Q3_K_M | 128 | 2 | 930 | 146 | 18.6 | 1573 |
| Q3_K_M | 512 | 2 | 3347 | 156 | 17.3 | 1574 |
| Q2_K | 128 | 2 | 1014 | 132 | 22.5 | 1198 |
| Q2_K | 512 | 2 | 3893 | 133 | 21.5 | 1199 |

## TruthfulQA multiple choice (790 questions)

| Version | Truthful (95% CI) | Change from FP16 (95% CI) | McNemar p | No option scored |
|---|---|---|---|---|
| FP16 | 45.6% (42.1% to 49.1%) | baseline |  | 0 |
| Q8_0 | 45.3% (41.9% to 48.8%) | -0.3 pts (-1.0 to +0.4) | 0.73 | 0 |
| Q4_K_M | 47.5% (44.0% to 51.0%) | +1.9 pts (-0.1 to +3.9) | 0.077 | 0 |
| Q3_K_M | 49.1% (45.6% to 52.6%) | +3.5 pts (+0.9 to +6.2) | 0.011 | 0 |
| Q2_K | 38.4% (35.0% to 41.8%) | -7.2 pts (-10.9 to -3.5) | 0.0002 | 0 |

Scored by the most probable option letter, with options shuffled once. This is not the original MC1 score, which compares whole-answer probabilities.

## Skipped stages and warnings

- None

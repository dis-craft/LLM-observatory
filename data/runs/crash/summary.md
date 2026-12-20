# Overnight run summary

Model: Qwen2.5-1.5B-Instruct, llama.cpp b13514, RTX 4050 Laptop GPU. Temperature 0, 1,024-token limit. Energy is GPU board energy only (NVML counter), including the GPU's idle draw; it is not whole-laptop energy.

## GSM8K accuracy (24 of 1,319 questions, 16 at a time)

| Version | Correct | Accuracy (95% CI) | Change from FP16 (95% CI) | McNemar p | Tokens per answer | Cut-offs | Unparseable | No box, last number used | Errors |
|---|---|---|---|---|---|---|---|---|---|
| FP16 | 16/24 | 66.7% (46.7% to 82.0%) | baseline |  | 259 | 0 (0.0%) | 0 | 0 | 0 |
| Q8_0 | 18/24 | 75.0% (55.1% to 88.0%) | +8.3 pts (-2.7 to +19.4) | 0.5 | 255 | 0 (0.0%) | 0 | 1 | 0 |
| Q4_K_M | 16/24 | 66.7% (46.7% to 82.0%) | +0.0 pts (+0.0 to +0.0) | 1 | 249 | 0 (0.0%) | 0 | 2 | 0 |
| Q3_K_M | 16/24 | 66.7% (46.7% to 82.0%) | +0.0 pts (-11.5 to +11.5) | 1 | 261 | 0 (0.0%) | 0 | 0 | 0 |
| Q2_K | 6/24 | 25.0% (12.0% to 44.9%) | -41.7 pts (-61.4 to -21.9) | 0.002 | 416 | 6 (25.0%) | 0 | 21 | 0 |

A cut-off answer never counts as correct. P values are not corrected for making four comparisons.

## Flips compared with FP16

| Version | Right to wrong | Wrong to right | Correctness flips | Final answer changed |
|---|---|---|---|---|
| Q8_0 | 0 | 2 | 8.3% | 16.7% |
| Q4_K_M | 0 | 0 | 0.0% | 12.5% |
| Q3_K_M | 1 | 1 | 8.3% | 29.2% |
| Q2_K | 10 | 0 | 41.7% | 75.0% |

## Energy, 16 questions at a time

| Version | Tokens/s, all slots | Average W | GPU J per token | GPU J per correct, measured | Peak VRAM above baseline | Sampled power / counter |
|---|---|---|---|---|---|---|
| FP16 | 173 | 34.0 | 0.197 | 76 | 4032 MiB | 0.86 |
| Q8_0 | 229 | 34.0 | 0.148 | 50 | 2725 MiB | 0.83 |
| Q4_K_M | 221 | 32.1 | 0.146 | 54 | 2023 MiB | 0.80 |
| Q3_K_M | 264 | 34.6 | 0.131 | 51 | 1924 MiB | 0.83 |
| Q2_K | 196 | 32.4 | 0.165 | 274 | 1692 MiB | 0.92 |

Peak VRAM is the rise in total GPU memory after the model loads, so other programs can affect it slightly.

## Skipped stages and warnings

- Q8_0: batched energy covers 79.6% of saved tokens, with 0 of 1 readings invalid. Treat its batched energy as approximate.

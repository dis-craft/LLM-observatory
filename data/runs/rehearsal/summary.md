# Overnight run summary

Model: Qwen2.5-1.5B-Instruct, llama.cpp b13514, RTX 4050 Laptop GPU. Temperature 0, 1,024-token limit. Energy is GPU board energy only (NVML counter), including the GPU's idle draw; it is not whole-laptop energy.

## GSM8K accuracy (20 of 1,319 questions, 16 at a time)

| Version | Correct | Accuracy (95% CI) | Change from FP16 (95% CI) | McNemar p | Tokens per answer | Cut-offs | Unparseable | No box, last number used | Errors |
|---|---|---|---|---|---|---|---|---|---|
| FP16 | 14/20 | 70.0% (48.1% to 85.5%) | baseline |  | 252 | 0 (0.0%) | 0 | 0 | 0 |
| Q8_0 | 15/20 | 75.0% (53.1% to 88.8%) | +5.0 pts (-4.6 to +14.6) | 1 | 256 | 0 (0.0%) | 0 | 1 | 0 |
| Q4_K_M | 15/20 | 75.0% (53.1% to 88.8%) | +5.0 pts (-4.6 to +14.6) | 1 | 248 | 0 (0.0%) | 0 | 3 | 0 |
| Q3_K_M | 13/20 | 65.0% (43.3% to 81.9%) | -5.0 pts (-21.8 to +11.8) | 1 | 269 | 0 (0.0%) | 0 | 0 | 0 |
| Q2_K | 5/20 | 25.0% (11.2% to 46.9%) | -45.0 pts (-66.8 to -23.2) | 0.0039 | 438 | 6 (30.0%) | 0 | 15 | 0 |

A cut-off answer never counts as correct. P values are not corrected for making four comparisons.

## Flips compared with FP16

| Version | Right to wrong | Wrong to right | Correctness flips | Final answer changed |
|---|---|---|---|---|
| Q8_0 | 0 | 1 | 5.0% | 10.0% |
| Q4_K_M | 0 | 1 | 5.0% | 20.0% |
| Q3_K_M | 2 | 1 | 15.0% | 30.0% |
| Q2_K | 9 | 0 | 45.0% | 75.0% |

## Energy, 16 questions at a time

| Version | Tokens/s, all slots | Average W | GPU J per token | GPU J per correct, measured | Peak VRAM above baseline | Sampled power / counter |
|---|---|---|---|---|---|---|
| FP16 | 128 | 32.2 | 0.251 | 90 | 4067 MiB | 0.92 |
| Q8_0 | 215 | 36.1 | 0.168 | 57 | 2657 MiB | 0.79 |
| Q4_K_M | 234 | 34.0 | 0.146 | 48 | 2007 MiB | 0.85 |
| Q3_K_M | 247 | 34.0 | 0.138 | 57 | 1868 MiB | 0.87 |
| Q2_K | 170 | 32.0 | 0.188 | 330 | 1775 MiB | 0.93 |

Peak VRAM is the rise in total GPU memory after the model loads, so other programs can affect it slightly.

## Skipped stages and warnings

- None

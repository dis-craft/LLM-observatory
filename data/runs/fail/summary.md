# Overnight run summary

Model: Qwen2.5-1.5B-Instruct, llama.cpp b13514, RTX 4050 Laptop GPU. Temperature 0, 1,024-token limit. Energy is GPU board energy only (NVML counter), including the GPU's idle draw; it is not whole-laptop energy.

## GSM8K accuracy (8 of 1,319 questions, 16 at a time)

| Version | Correct | Accuracy (95% CI) | Change from FP16 (95% CI) | McNemar p | Tokens per answer | Cut-offs | Unparseable | No box, last number used | Errors |
|---|---|---|---|---|---|---|---|---|---|
| FP16 | 5/8 | 62.5% (30.6% to 86.3%) | baseline |  | 252 | 0 (0.0%) | 0 | 0 | 0 |
| Q8_0 | 6/8 | 75.0% (40.9% to 92.9%) | +12.5 pts (-10.4 to +35.4) | 1 | 253 | 0 (0.0%) | 0 | 0 | 0 |
| Q4_K_M | 5/8 | 62.5% (30.6% to 86.3%) | +0.0 pts (+0.0 to +0.0) | 1 | 269 | 0 (0.0%) | 0 | 0 | 0 |
| Q2_K | 0/8 | 0.0% (0.0% to 32.4%) | -62.5 pts (-96.0 to -29.0) | 0.062 | 517 | 3 (37.5%) | 0 | 5 | 0 |

A cut-off answer never counts as correct. P values are not corrected for making four comparisons.

## Flips compared with FP16

| Version | Right to wrong | Wrong to right | Correctness flips | Final answer changed |
|---|---|---|---|---|
| Q8_0 | 0 | 1 | 12.5% | 12.5% |
| Q4_K_M | 0 | 0 | 0.0% | 25.0% |
| Q2_K | 5 | 0 | 62.5% | 100.0% |

## Energy, 16 questions at a time

| Version | Tokens/s, all slots | Average W | GPU J per token | GPU J per correct, measured | Peak VRAM above baseline | Sampled power / counter |
|---|---|---|---|---|---|---|
| FP16 | 156 | 32.0 | 0.205 | 83 | 4077 MiB | 0.89 |
| Q8_0 | 173 | 33.7 | 0.194 | 66 | 2614 MiB | 0.84 |
| Q4_K_M | 205 | 32.2 | 0.157 | 68 | 1995 MiB | 0.84 |
| Q2_K | 163 | 31.1 | 0.191 | 788 | 1699 MiB | 0.92 |

Peak VRAM is the rise in total GPU memory after the model loads, so other programs can affect it slightly.

## Skipped stages and warnings

- Left out of the batched tables because they finished no block: Q3_K_M.

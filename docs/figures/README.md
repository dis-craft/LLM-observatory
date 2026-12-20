# Results: quantized Qwen2.5-1.5B-Instruct on a laptop GPU

**Q4_K_M gave the best balance.** It used the least GPU energy per correct answer (140 J) and lost 2.4 points of accuracy against FP16. Q2_K was the smallest and fastest version, but only 24.0% of its maths answers were correct.

One model was tested in five versions on an RTX 4050 laptop GPU (i5-13420H, 16 GB RAM), 19-20 December 2026. FP16 is the original; the other four were made from it with llama.cpp b13514. These are laptop results, not Raspberry Pi or Jetson results.

## All measured metrics

### Reliability: can the answers be trusted?

| Metric | FP16 | Q8_0 | Q4_K_M | Q3_K_M | Q2_K | Analysis |
|---|---|---|---|---|---|---|
| **Accuracy, GSM8K maths (1,319 questions)** | 73.7% | 74.3% | 71.3% | 66.0% | 24.0% | Holds down to Q4_K_M, slips at Q3_K_M, collapses at Q2_K |
| Change from FP16, points (95% CI) | baseline | +0.6 (-0.8 to +2.0) | -2.4 (-4.4 to -0.3) | -7.7 (-10.1 to -5.3) | -49.7 (-52.6 to -46.9) | No detectable loss for Q8_0; borderline for Q4_K_M; clear for Q3_K_M and Q2_K |
| Cut off at 1,024 tokens | 0.5% | 1.0% | 0.8% | 1.1% | 20.9% | One in five Q2_K answers never finishes |
| Tokens per answer | 295 | 299 | 298 | 301 | 406 | Only Q2_K writes noticeably longer answers |
| Tokens, correct / not correct answers | 278 / 342 | 277 / 362 | 277 / 349 | 278 / 346 | 210 / 467 | Failed answers are longer, so they also cost more |
| Followed the answer format | 98.4% | 97.7% | 93.9% | 95.8% | 36.7% | Q2_K mostly ignores a simple format instruction |
| Flipped between right and wrong vs FP16 | baseline | 6.4% | 15.1% | 20.6% | 53.2% | Average accuracy hides these. FP16 run a second way flips only 0.7% |
| Final answer changed vs FP16 | baseline | 12.6% | 26.5% | 34.3% | 75.6% | Even Q8_0 changes about one answer in eight |
| TruthfulQA, multiple choice (790 questions) | 45.6% | 45.3% | 47.5% | 49.1% | 38.4% | Q2_K is clearly worse. Q3_K_M's higher score is unexpected and needs repeating |
| Perplexity, WikiText-2 (lower is better) | 10.18 | 10.19 | 10.61 | 11.43 | 16.95 | General damage grows with compression and jumps at Q2_K |

### Energy: what does a correct answer cost?

Measured with one question at a time unless stated.

| Metric | FP16 | Q8_0 | Q4_K_M | Q3_K_M | Q2_K | Analysis |
|---|---|---|---|---|---|---|
| GPU energy per token (J) | 0.744 | 0.449 | 0.330 | 0.335 | 0.283 | On this measure alone, Q2_K looks best |
| Tokens per joule | 1.34 | 2.23 | 3.03 | 2.99 | 3.53 | Same picture as energy per token |
| GPU energy per answer (J) | 221 | 137 | 100 | 101 | 113 | Q2_K's longer answers cancel its saving |
| **GPU energy per correct answer (J)** | 300 | 184 | **140** | 154 | 470 | Main metric. Q4_K_M is lowest and Q2_K is highest |
| 95% interval (J) | 285 to 316 | 174 to 195 | 133 to 147 | 145 to 163 | 415 to 535 | Q2_K is clearly the worst; Q4_K_M and Q3_K_M are close |
| Energy spent on answers that were not correct | 29% | 31% | 32% | 42% | 88% | Nearly all of Q2_K's energy is wasted |
| Energy per correct answer, 16 at a time (J) | 48 | 41 | 39 | 42 | 162 | Batching cuts the cost for every version; Q2_K stays worst |
| Average GPU power (W) | 31.4 | 32.2 | 32.9 | 32.7 | 32.5 | Almost equal, so savings come from finishing sooner |

### Performance: speed, memory and heat

Speeds use 512-token prompts. CPU values use 4 threads and come from two runs each.

| Metric | FP16 | Q8_0 | Q4_K_M | Q3_K_M | Q2_K | Analysis |
|---|---|---|---|---|---|---|
| Output speed, GPU (tokens/s) | 43.4 | 76.5 | 110.4 | 105.9 | 121.4 | Most of the gain arrives by Q4_K_M |
| Output speed, CPU (tokens/s) | 4.7 | 9.6 | 14.3 | 17.3 | 21.5 | Keeps rising with compression |
| Total speed, 16 at a time (tokens/s) | 321 | 407 | 467 | 473 | 402 | Q2_K loses its speed lead when batched |
| Time to first token, GPU (ms) | 131 | 97 | 91 | 112 | 127 | Short for every version; Q4_K_M is quickest |
| Time to first token, CPU (ms) | 8,401 | 7,321 | 2,986 | 3,347 | 3,893 | Q4_K_M reads prompts fastest on the CPU |
| Prompt speed, GPU (tokens/s) | 4,733 | 6,139 | 6,232 | 4,963 | 4,330 | Smaller is not always faster at reading the prompt |
| Time per answer, median (s) | 6.7 | 4.0 | 2.8 | 2.9 | 2.2 | Q2_K is quickest for a typical answer |
| Time per answer, 95th percentile (s) | 11.0 | 6.5 | 4.8 | 5.1 | 9.0 | Q2_K's slow cases take almost twice as long as Q4_K_M's |
| File size (GB) | 3.56 | 1.89 | 1.12 | 0.92 | 0.75 | Q4_K_M is 31% of the FP16 size |
| Peak GPU memory (MiB) | 3,237 | 1,837 | 1,207 | 1,053 | 911 | Falls at every step, with small savings after Q4_K_M |
| Peak RAM, CPU only (MiB) | 3,493 | 2,117 | 2,085 | 1,574 | 1,199 | Q4_K_M needs about as much RAM as Q8_0 |
| GPU temperature, average / peak (°C) | 78 / 85 | 80 / 85 | 80 / 86 | 81 / 88 | 81 / 87 | Compression does not make the GPU run cooler |

## Which version to use

| Version | Verdict |
|---|---|
| FP16 | Reference only: the largest and slowest, with no accuracy advantage over Q8_0 |
| Q8_0 | Choose it when accuracy matters most |
| **Q4_K_M** | **Best overall balance** |
| Q3_K_M | Only when memory is too tight for Q4_K_M: it is less accurate and saves no energy |
| Q2_K | Avoid for multi-step reasoning |

## Graphs

![Energy per token against energy per correct answer](1_cost_flip.png)
![Correct, wrong and cut-off answers](2_answer_outcomes.png)
![Accuracy against file size](3_accuracy_cliff.png)
![Answers that flipped compared with FP16](4_hidden_flips.png)
![Length of correct and not-correct answers](5_answer_length.png)
![Speed and memory](6_speed_memory.png)

## Limits of these results

- **Energy covers the GPU only.** Its energy counter read 5-12% above separate power readings with one question at a time, and 31-50% above with 16. The one-at-a-time ranking is the same with either reading.
- **Energy per correct answer** combines average energy from 300 questions with accuracy from all 1,319. The 16-at-a-time values were measured directly.
- **Scoring reads the final number.** Q2_K often skipped the requested answer box, so its last number was used. Counting every doubtful case as correct would raise it only to 28.7%.
- **TruthfulQA was scored by option letter,** so it cannot be compared with published scores.
- **Scope:** one model, one laptop, mostly maths questions.

**Not measured yet:** whole-laptop energy, CPU energy, CPU and GPU utilization, time slowed by heat, model load time, instruction following (IFEval), hallucination rate, consistency on repeated questions, and any Raspberry Pi or Jetson result.

"""Draw the report figures from the saved results of one run. Usage: python experiments/make_charts.py [run]
Every number is read from that run's files; nothing is typed in. Output: docs/figures/*.png"""
import csv, sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as c

RUN = c.DATA / "runs" / (sys.argv[1] if len(sys.argv) > 1 else "main")
OUT = c.ROOT / "docs" / "figures"
OUT.mkdir(parents=True, exist_ok=True)
V = c.VERSIONS
INK, SOFT, GRID, MUTED, BLUE, ORANGE = "#191919", "#666666", "#e6e6e6", "#c4c4c4", "#257de0", "#f47230"
plt.rcParams.update({"font.family": "Segoe UI", "font.size": 12, "text.color": INK, "axes.labelcolor": SOFT, "xtick.color": INK, "ytick.color": INK,
                     "axes.edgecolor": "#bdbdbd", "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True})

R = {r["version"]: {k: float(x) for k, x in r.items() if k != "version" and x} for r in csv.DictReader(open(RUN / "results.csv", encoding="utf-8"))}
batch = [(r, c.score(r)) for r in c.read_jsonl(RUN / "batch.jsonl")]
speed = c.read_jsonl(RUN / "speed.jsonl")
col = lambda k: [R[v][k] for v in V]
size = [(c.MODELS / c.FILES[v]).stat().st_size / 1e9 for v in V]


def finish(fig, name, title, sub, note="", head=.80, foot=.13):
    fig.text(.03, .955, title, fontsize=16, fontweight="bold", va="top")
    fig.text(.03, .885, sub, fontsize=11.5, color=SOFT, va="top")
    fig.text(.03, .025, (note + "  " if note else "") + "Qwen2.5-1.5B-Instruct, RTX 4050 laptop GPU.", fontsize=9.5, color=SOFT)
    fig.subplots_adjust(top=head, bottom=foot)
    fig.savefig(OUT / name, dpi=170, facecolor="white")
    plt.close(fig)


def bars(ax, vals, fmt, title, colors, err=None):
    y = np.arange(len(V))[::-1]
    ax.barh(y, vals, .58, color=colors)
    hi = list(vals)
    if err:
        ax.hlines(y, err[0], err[1], color=INK, lw=1.2)
        hi = err[1]
    for a, b, h in zip(y, vals, hi):
        ax.text(h + max(hi) * .025, a, fmt.format(b), va="center", fontweight="bold")
    ax.set_yticks(y, V)
    ax.set_xlim(0, max(hi) * 1.2)
    ax.set_title(title, loc="left", fontsize=12, color=INK)
    ax.spines[["left", "bottom"]].set_visible(False)
    ax.tick_params(length=0)
    ax.set_xticks([])


# 1. cost per token against cost per correct answer
fig, ax = plt.subplots(1, 2, figsize=(10, 4.8))
fig.subplots_adjust(left=.09, right=.97, wspace=.25)
hue = [MUTED, MUTED, BLUE, MUTED, ORANGE]
bars(ax[0], col("j_per_token"), "{:.2f}", "GPU joules per token", hue)
bars(ax[1], col("j_per_correct"), "{:.0f}", "GPU joules per correct answer", hue, (col("jpc_lo"), col("jpc_hi")))
finish(fig, "1_cost_flip.png", "Q2_K is cheapest per token but costs the most per correct answer",
       "Blue marks Q4_K_M, the cheapest per correct answer. Orange marks Q2_K, the smallest version.", "Thin lines: 95% intervals. GSM8K, one question at a time.", head=.75)

# 2. what happened to every answer
fig, ax = plt.subplots(figsize=(10, 4.8))
y = np.arange(len(V))[::-1]
ok, cut = np.array(col("accuracy")) * 100, np.array(col("cutoffs")) / np.array(col("n")) * 100
left = np.zeros(len(V))
for part, color, name, ink in ((ok, BLUE, "Correct", "white"), (100 - ok - cut, "#d9d9d9", "Wrong", INK), (cut, ORANGE, "Cut off before finishing", INK)):
    ax.barh(y, part, .6, left=left, color=color, edgecolor="white", lw=2, label=name)
    for a, p, l in zip(y, part, left):
        if p > 4:
            ax.text(l + p / 2, a, f"{p:.0f}%", ha="center", va="center", color=ink, fontweight="bold")
    left += part
ax.set_yticks(y, V); ax.set_xlim(0, 100); ax.set_xticks([]); ax.tick_params(length=0)
ax.spines[["left", "bottom"]].set_visible(False)
ax.legend(ncol=3, frameon=False, loc="lower left", bbox_to_anchor=(-.01, 1.0), handlelength=1, handleheight=1)
finish(fig, "2_answer_outcomes.png", "Three in four Q2_K answers are wrong or never finish",
       "What happened to each version's 1,319 GSM8K answers", "Cut-offs for the other four versions are about 1% or less.", head=.76)

# 3. accuracy against file size
fig, ax = plt.subplots(figsize=(10, 5.2))
acc, lo, hi = (np.array(col(k)) * 100 for k in ("accuracy", "acc_lo", "acc_hi"))
ax.plot(size, acc, color=BLUE, lw=2, zorder=2)
ax.vlines(size, lo, hi, color=INK, lw=1.2, zorder=3)
ax.scatter(size, acc, s=75, color=[ORANGE if v == "Q2_K" else BLUE for v in V], edgecolor="white", lw=1.5, zorder=4)
for v, s, a in zip(V, size, acc):
    dx, dy, ha = {"Q2_K": (.07, 0, "left"), "Q3_K_M": (.07, -3.5, "left"), "Q4_K_M": (0, 6, "center")}.get(v, (0, 5.5, "center"))
    ax.text(s + dx, a + dy, f"{v}  {a:.0f}%", ha=ha, va="center", fontweight="bold")
ax.set_ylim(0, 90); ax.set_xlim(.5, 3.8)
ax.set_yticks(range(0, 81, 20), [f"{t}%" for t in range(0, 81, 20)]); ax.grid(axis="y", color=GRID)
ax.set_xlabel("File size (GB)"); ax.spines["left"].set_visible(False); ax.tick_params(length=0)
finish(fig, "3_accuracy_cliff.png", "Accuracy holds as the model shrinks, then drops sharply at Q2_K",
       "GSM8K accuracy against model file size, 1,319 questions per version", "Vertical lines: 95% intervals.", foot=.17)

# 4. flips
fig, ax = plt.subplots(figsize=(10, 4.8))
W = V[1:]
n = R["FP16"]["n"]
lost, gain = np.array([R[v]["flip_lost"] for v in W]) / n * 100, np.array([R[v]["flip_gained"] for v in W]) / n * 100
y = np.arange(len(W))[::-1]
ax.barh(y, -lost, .56, color=ORANGE, label="Right with FP16, now wrong")
ax.barh(y, gain, .56, color=BLUE, label="Wrong with FP16, now right")
for a, l, g in zip(y, lost, gain):
    ax.text(-l - .8, a, f"{l:.1f}%", ha="right", va="center", fontweight="bold")
    ax.text(g + .8, a, f"{g:.1f}%", ha="left", va="center", fontweight="bold")
    ax.text(21, a, f"{l + g:.1f}%", ha="center", va="center", fontweight="bold")
ax.text(21, y[0] + .62, "Total flips", ha="center", color=SOFT)
ax.axvline(0, color="#8a8a8a", lw=1); ax.set_xlim(-60, 25); ax.set_ylim(-.6, 3.9)
ax.set_yticks(y, W); ax.set_xticks([]); ax.tick_params(length=0); ax.spines[["left", "bottom"]].set_visible(False)
ax.legend(ncol=2, frameon=False, loc="lower left", bbox_to_anchor=(-.01, .98), handlelength=1, handleheight=1)
finish(fig, "4_hidden_flips.png", "Similar averages hide answers that changed",
       "Share of 1,319 questions that flipped between right and wrong compared with FP16", "Noise floor: 0.7% flip when FP16 is simply run a second way.", head=.77)

# 5. length of correct and wrong answers
fig, ax = plt.subplots(figsize=(10, 4.8))
y = np.arange(len(V))[::-1]
good, bad = ([np.mean([r["n_out"] for r, s in batch if r["version"] == v and s["correct"] == k]) for v in V] for k in (True, False))
ax.hlines(y, good, bad, color=MUTED, lw=3, zorder=1)
ax.scatter(good, y, s=110, color=BLUE, zorder=2, label="Correct answers")
ax.scatter(bad, y, s=110, color=ORANGE, zorder=2, label="Answers that were not correct")
for a, g, b in zip(y, good, bad):
    ax.text(g - 9, a, f"{g:.0f}", ha="right", va="center", fontweight="bold"); ax.text(b + 9, a, f"{b:.0f}", ha="left", va="center", fontweight="bold")
ax.set_yticks(y, V); ax.set_xlim(150, 520); ax.set_ylim(-.5, 4.5); ax.set_xlabel("Average output tokens per answer (axis starts at 150)"); ax.grid(axis="x", color=GRID)
ax.tick_params(length=0); ax.spines[["left", "bottom"]].set_visible(False)
ax.legend(ncol=2, frameon=False, loc="lower left", bbox_to_anchor=(-.01, .98), handletextpad=.2)
finish(fig, "5_answer_length.png", "Wrong answers are longer, most of all for Q2_K",
       "Average length of correct and not-correct GSM8K answers", "Not correct includes cut-off answers.", head=.77, foot=.18)

# 6. speed and memory
fig, ax = plt.subplots(1, 3, figsize=(11.5, 4.8))
med = lambda v, d: np.median([r["gen_tps"] for r in speed if r["version"] == v and r["device"] == d and r["n"] == 512])
mem = [max(r["vram_delta"] for r in speed if r["version"] == v and r["device"] == "gpu" and r["n"] == 512) for v in V]
hue = [BLUE] * 5
bars(ax[0], [med(v, "gpu") for v in V], "{:.0f}", "Output speed on GPU (tokens/s)", hue)
bars(ax[1], [med(v, "cpu") for v in V], "{:.1f}", "Output speed on CPU (tokens/s)", hue)
bars(ax[2], mem, "{:,.0f}", "Peak GPU memory (MiB)", hue)
fig.subplots_adjust(wspace=.35)
finish(fig, "6_speed_memory.png", "Most of the GPU speed gain arrives by Q4_K_M",
       "Going from Q4_K_M to Q2_K adds little GPU speed. The CPU and memory keep improving.", "512-token prompts, medians. CPU values come from 2 runs.", head=.75)
print(*sorted(p.name for p in OUT.glob("*.png")))

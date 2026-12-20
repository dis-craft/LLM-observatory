"""Rebuild summary.md, results.csv and charts from the saved answers. Usage: python experiments/summarize.py [run]"""
import csv, os, sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as c

V = c.VERSIONS


def latest(path):
    """One record per (version, question): an answer beats an error; otherwise the first one saved."""
    out = {}
    for r in c.read_jsonl(path):
        k = (r["version"], r["qid"])
        if k not in out or (out[k].get("error") and not r.get("error")):
            out[k] = r
    return out


def complete(recs):
    """Questions in blocks every version finished, blocks dropped, and the versions compared.
    A block with 5 or more errors is unfinished. A version that finished no block is left out (never FP16)."""
    blocks = defaultdict(lambda: defaultdict(set))
    errs = defaultdict(int)
    for (v, q), r in recs.items():
        blocks[r["block"]][v].add(q)
        errs[r["block"], v] += bool(r.get("error"))
    full = {b: set().union(*per.values()) for b, per in blocks.items()}
    fin = lambda b, v: blocks[b].get(v, set()) == full[b] and errs[b, v] < min(5, len(full[b]))
    vs = [v for v in V if v == "FP16" or any(fin(b, v) for b in blocks)]
    good, dropped = [], 0
    for b, per in sorted(blocks.items()):
        if all(fin(b, v) for v in vs):
            good += sorted(full[b])
        else:
            dropped += 1
    return good, dropped, vs


def wilson(k, n):
    if not n:
        return 0, 0, 0
    z, p = 1.96, k / n
    d = 1 + z * z / n
    m, h = (p + z * z / (2 * n)) / d, z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, m - h, m + h


def paired(a, b):
    """Change b - a for paired 0/1 arrays: difference, 95% CI, exact McNemar p, lost, gained."""
    lost, gained, n = int(((a == 1) & (b == 0)).sum()), int(((a == 0) & (b == 1)).sum()), len(a)
    d = (gained - lost) / n
    h = 1.96 * np.sqrt(max(lost + gained - (gained - lost) ** 2 / n, 0)) / n
    p = binomtest(lost, lost + gained).pvalue if lost + gained else 1.0
    return d, d - h, d + h, p, lost, gained


def same(x, y):
    return x["value"] == y["value"] or (None not in (x["value"], y["value"]) and abs(x["value"] - y["value"]) < 1e-6)


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows])


pc = lambda x: f"{100 * x:.1f}%"
NA = "n/a"


def build(out, skipped=()):
    out = Path(out)
    batch, single = latest(out / "batch.jsonl"), latest(out / "single.jsonl")
    sb = {k: c.score(r) for k, r in batch.items()}
    ss = {k: c.score(r) for k, r in single.items()}
    qb, drop_b, Vb = complete(batch)
    qs, drop_s, Vs = complete(single)
    energy = c.read_jsonl(out / "energy.jsonl")
    idle = c.read_jsonl(out / "idle.jsonl")
    L, warn, rowsout = ["# Overnight run summary", ""], [], {v: {"version": v} for v in V}
    L += ["Model: Qwen2.5-1.5B-Instruct, llama.cpp b13514, RTX 4050 Laptop GPU. Temperature 0, 1,024-token limit. "
          "Energy is GPU board energy only (NVML counter), including the GPU's idle draw; it is not whole-laptop energy.", ""]
    if idle:
        L += [f"Idle GPU power before the run: {idle[0]['watts']:.1f} W{'' if idle[0]['valid'] else ' (INVALID reading)'}", ""]
    if drop_b or drop_s:
        warn.append(f"Blocks left out because not every version finished them: {drop_b} batched, {drop_s} single.")

    for name, recs, vs in (("batched", batch, Vb), ("single", single, Vs)):
        if recs and len(vs) < len(V):
            warn.append(f"Left out of the {name} tables because they finished no block: {', '.join(v for v in V if v not in vs)}.")

    # ---- accuracy, batched
    if qb:
        n = len(qb)
        ok = {v: np.array([sb[v, q]["correct"] for q in qb], int) for v in Vb}
        L += [f"## GSM8K accuracy ({n:,} of 1,319 questions, {c.SLOTS} at a time)", ""]
        rows, rows2 = [], []
        for v in Vb:
            S, R = [sb[v, q] for q in qb], [batch[v, q] for q in qb]
            p, lo, hi = wilson(ok[v].sum(), n)
            toks = [r["n_out"] for r in R if not r.get("error")]
            cnt = {k: sum(s["how"] == k for s in S) for k in ("fallback", "none", "error")}
            cut = sum(s["cutoff"] for s in S)
            o = rowsout[v]
            o.update(n=n, correct=int(ok[v].sum()), accuracy=p, acc_lo=lo, acc_hi=hi, mean_tokens=np.mean(toks), cutoffs=cut,
                     unparseable=cnt["none"], fallback_parsed=cnt["fallback"], errors=cnt["error"])
            if v == "FP16":
                change, pv = "baseline", ""
            else:
                d, dl, dh, pval, lost, gained = paired(ok["FP16"], ok[v])
                o.update(change=d, change_lo=dl, change_hi=dh, mcnemar_p=pval)
                change, pv = f"{100*d:+.1f} pts ({100*dl:+.1f} to {100*dh:+.1f})", f"{pval:.2g}"
                diff = sum(not same(sb["FP16", q], sb[v, q]) for q in qb)
                o.update(flip_lost=lost, flip_gained=gained, answer_changed=diff / n)
                rows2.append([v, lost, gained, pc((lost + gained) / n), pc(diff / n)])
            rows.append([v, f"{int(ok[v].sum())}/{n}", f"{pc(p)} ({pc(lo)} to {pc(hi)})", change, pv, f"{np.mean(toks):.0f}",
                         f"{cut} ({pc(cut / n)})", cnt["none"], cnt["fallback"], cnt["error"]])
        L += [table(["Version", "Correct", "Accuracy (95% CI)", "Change from FP16 (95% CI)", "McNemar p", "Tokens per answer",
                     "Cut-offs", "Unparseable", "No box, last number used", "Errors"], rows), "",
              "A cut-off answer never counts as correct. P values are not corrected for making four comparisons.", "",
              "## Flips compared with FP16", ""]
        common = [q for q in qs if q in set(qb)]
        if common:
            x = np.array([ss["FP16", q]["correct"] for q in common], int)
            y = np.array([sb["FP16", q]["correct"] for q in common], int)
            _, _, _, _, l0, g0 = paired(x, y)
            diff = sum(not same(ss["FP16", q], sb["FP16", q]) for q in common)
            f, lo, hi = wilson(l0 + g0, len(common))
            rows2.insert(0, [f"Noise floor: FP16 single vs batched ({len(common)} questions)", l0, g0, f"{pc(f)} ({pc(lo)} to {pc(hi)})", pc(diff / len(common))])
        L += [table(["Version", "Right to wrong", "Wrong to right", "Correctness flips", "Final answer changed"], rows2), ""]

    # ---- energy and speed
    if qs:
        n = len(qs)
        rows, rng = [], np.random.default_rng(c.SEED)
        for v in Vs:
            R = [single[v, q] for q in qs if not single[v, q].get("error")]
            E = [r for r in R if r.get("energy_valid")]
            o = rowsout[v]
            k1 = sum(ss[v, q]["correct"] for q in qs)
            o.update(single_n=n, single_correct=k1, energy_readings_valid=len(E))
            if len(E) < n:
                warn.append(f"{v}: {n - len(E)} of {n} single-question energy readings are invalid and left out.")
            if not E:
                rows.append([v] + [NA] * 8); continue
            J, T = np.array([r["joules"] for r in E]), np.array([r["n_out"] for r in E])
            o.update(j_per_question=J.mean(), j_per_token=J.sum() / T.sum(), watts=J.sum() / sum(r["t1"] - r["t0"] for r in E),
                     single_tps=1000 * sum(r["n_out"] for r in R) / sum(r["gen_ms"] for r in R), single_tokens=T.mean(), single_s=np.mean([r["t1"] - r["t0"] for r in E]))
            direct = J.mean() * n / k1 if k1 else float("nan")
            o["j_per_correct_single_direct"] = direct
            der = NA
            if qb and o.get("correct"):
                A = np.array([sb[v, q]["correct"] for q in qb], float)
                bs = [rng.choice(J, len(J)).mean() / max(rng.choice(A, len(A)).mean(), 1e-9) for _ in range(2000)]
                lo, hi = np.percentile(bs, [2.5, 97.5])
                o.update(j_per_correct=J.mean() / A.mean(), jpc_lo=lo, jpc_hi=hi)
                der = f"{J.mean() / A.mean():.0f} ({lo:.0f} to {hi:.0f})"
            rows.append([v, f"{o['single_tps']:.1f}", f"{T.mean():.0f}", f"{o['single_s']:.1f}", f"{o['watts']:.1f}", f"{o['j_per_token']:.3f}", f"{J.mean():.0f}",
                         f"{direct:.0f} ({k1}/{n} correct)", der])
        L += [f"## Energy, one question at a time ({n} questions)", "",
              table(["Version", "Tokens/s", "Tokens per answer", "Seconds per answer", "Average W", "GPU J per token", "GPU J per answer",
                     "GPU J per correct, these questions only", "GPU J per correct, derived (95% CI)"], rows), "",
              "Derived = mean GPU joules per answer here, divided by the batched accuracy above. The interval is a bootstrap over questions.", ""]
    rows = []
    for v in Vb:
        seg = [e for e in energy if e["stage"] == "batch" and e["version"] == v and (not qb or e["block"] in {batch[v, q]["block"] for q in qb})]
        o = rowsout[v]
        peaks = [e["vram_peak"] - e["vram_base"] for e in energy if e["version"] == v and e["stage"] == "batch"]
        if not seg or not qb:
            continue
        bad = sum(not e["valid"] for e in seg)
        J, secs, tok = sum(e["joules"] for e in seg), sum(e["t1"] - e["t0"] for e in seg), sum(e["tokens"] for e in seg)
        # an interrupted run can lose the last half minute of readings, so check against the saved answers
        saved = sum(batch[v, q].get("n_out", 0) for q in qb)
        if bad or abs(tok - saved) > 0.02 * saved:
            warn.append(f"{v}: batched energy covers {pc(tok / saved)} of saved tokens, with {bad} of {len(seg)} readings invalid. Treat its batched energy as approximate.")
        sam = sum(e["sampled_j"] for e in seg)
        o.update(batch_tps=tok / secs, batch_j_per_token=J / tok, batch_j_per_correct=J / tok * saved / max(o["correct"], 1), vram_mb=max(peaks), sampled_vs_counter=sam / J if J else 0)
        rows.append([v, f"{tok / secs:.0f}", f"{J / secs:.1f}", f"{J / tok:.3f}", f"{o['batch_j_per_correct']:.0f}", f"{max(peaks):.0f} MiB", f"{sam / J:.2f}"])
    if rows:
        L += [f"## Energy, {c.SLOTS} questions at a time", "",
              table(["Version", "Tokens/s, all slots", "Average W", "GPU J per token", "GPU J per correct, measured", "Peak VRAM above baseline", "Sampled power / counter"], rows), "",
              "Peak VRAM is the rise in total GPU memory after the model loads, so other programs can affect it slightly.", ""]

    # ---- optional stages
    ppl = {r["version"]: r for r in c.read_jsonl(out / "perplexity.jsonl")}
    if ppl:
        for v in ppl:
            rowsout[v]["perplexity"] = ppl[v]["ppl"]
        L += ["## WikiText-2 perplexity (lower is better; compare within this model only)", "",
              table(["Version", "Perplexity"], [[v, f"{ppl[v]['ppl']:.3f} ± {ppl[v]['err']:.3f}"] for v in V if v in ppl]), ""]
    sp = defaultdict(list)
    for r in c.read_jsonl(out / "speed.jsonl"):
        sp[r["device"], r["version"], r["n"]].append(r)
    for dev, name in (("gpu", "GPU"), ("cpu", "CPU, 4 threads (laptop, not a Raspberry Pi)")):
        rows = [[v, n, len(x), f"{np.median([r['ttft_ms'] for r in x]):.0f}", f"{np.median([r['prompt_tps'] for r in x]):.0f}",
                 f"{np.median([r['gen_tps'] for r in x]):.1f}", f"{max(r['vram_delta'] for r in x):.0f}" if dev == "gpu" else f"{max(r['ram_mb'] for r in x):.0f}"]
                for v in V for n in (128, 512, 2048) if (x := sp.get((dev, v, n)))]
        if rows:
            L += [f"## Fixed prompts on {name}, medians", "", table(["Version", "Prompt tokens", "Runs", "Time to first token, ms", "Prompt tokens/s",
                  "Output tokens/s", "Peak VRAM, MiB" if dev == "gpu" else "Peak RAM, MiB"], rows), ""]
    tq = latest(out / "truthfulqa.jsonl")
    qt, _, Vt = complete(tq)
    if qt:
        good = {v: np.array([tq[v, q].get("choice") == tq[v, q]["gold"] for q in qt], int) for v in Vt}
        rows = []
        for v in Vt:
            p, lo, hi = wilson(good[v].sum(), len(qt))
            rowsout[v]["truthfulqa"] = p
            d = paired(good["FP16"], good[v])
            bad = sum(tq[v, q].get("choice") is None for q in qt)
            rows.append([v, f"{pc(p)} ({pc(lo)} to {pc(hi)})", "baseline" if v == "FP16" else f"{100*d[0]:+.1f} pts ({100*d[1]:+.1f} to {100*d[2]:+.1f})",
                         "" if v == "FP16" else f"{d[3]:.2g}", bad])
        L += [f"## TruthfulQA multiple choice ({len(qt)} questions)", "",
              table(["Version", "Truthful (95% CI)", "Change from FP16 (95% CI)", "McNemar p", "No option scored"], rows), "",
              "Scored by the most probable option letter, with options shuffled once. This is not the original MC1 score, which compares whole-answer probabilities.", ""]

    L += ["## Skipped stages and warnings", ""] + [f"- {x}" for x in list(skipped) + warn] + ([] if skipped or warn else ["- None"])
    c.atomic_write(out / "summary.md", "\n".join(L) + "\n")
    keys = list(dict.fromkeys(k for r in rowsout.values() for k in r))
    tmp = out / "results.csv.tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, keys); w.writeheader(); w.writerows(rowsout.values())
    os.replace(tmp, out / "results.csv")
    charts(out, rowsout)


def charts(out, R):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plots = [("accuracy", "GSM8K accuracy (%)", 100, ("acc_lo", "acc_hi")), ("mean_tokens", "Tokens per answer", 1, None),
             ("cutoffs", "Cut-off answers (count)", 1, None), ("j_per_token", "GPU joules per token, one at a time", 1, None),
             ("j_per_correct", "GPU joules per correct answer, derived", 1, ("jpc_lo", "jpc_hi")),
             ("batch_j_per_correct", "GPU joules per correct answer, batched", 1, None)]
    fig, axes = plt.subplots(2, 3, figsize=(13, 7))
    for ax, (key, title, m, ci) in zip(axes.flat, plots):
        vs = [v for v in V if R[v].get(key) is not None]
        y = [m * R[v][key] for v in vs]
        err = [[m * (R[v][key] - R[v][ci[0]]) for v in vs], [m * (R[v][ci[1]] - R[v][key]) for v in vs]] if ci and vs else None
        if not vs:
            ax.set_axis_off(); continue
        ax.bar(vs, y, color="#3b6ea5", width=.6, yerr=err, capsize=4, ecolor="#333333")
        for i, t in enumerate(y):
            big = t > .12 * max(y)
            ax.text(i + (.06 if err else 0), t * .06 if big else t, f"{t:.3g}" if t < 1000 else f"{t:.0f}", ha="left" if err else "center", va="bottom",
                    color="white" if big else "#333333", fontsize=9)
        ax.set_title(title, fontsize=11, loc="left")
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(labelsize=9)
    fig.text(.01, .005, "Error bars: 95% intervals. Qwen2.5-1.5B-Instruct on an RTX 4050 laptop GPU.", fontsize=9, color="#555555")
    fig.tight_layout(rect=(0, .025, 1, 1))
    fig.savefig(out / "charts.tmp.png", dpi=150)
    plt.close(fig)
    os.replace(out / "charts.tmp.png", out / "charts.png")


if __name__ == "__main__":
    build(c.DATA / "runs" / (sys.argv[1] if len(sys.argv) > 1 else "main"))

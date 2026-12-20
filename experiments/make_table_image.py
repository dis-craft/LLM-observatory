"""Draw the metric tables in docs/figures/README.md as images, so the numbers always match that file."""
import re, textwrap
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

OUT = Path(__file__).resolve().parent.parent / "docs" / "figures"
plt.rcParams["font.family"] = "Segoe UI"
W = [3.5, 1.25, 1.25, 1.25, 1.25, 1.25, 4.3]          # column widths, inches
WRAP = [40, 14, 14, 14, 14, 14, 50]
LINE, PAD = .205, .17
INK, SOFT, BLUE, TINT, RULE = "#191919", "#666666", "#1757ac", "#e8f2fe", "#dcdcdc"

sections, name = [], None
for line in (OUT / "README.md").read_text("utf-8").splitlines():
    if line.startswith("### "):
        name = line[4:]
        sections.append((name, []))
    elif line.startswith("## "):
        name = None
    elif name and line.startswith("|") and not line.startswith("|---"):
        sections[-1][1].append([x.strip() for x in line.strip("|").split("|")])


def draw(parts, file, title):
    rows = []                                          # (kind, wrapped cells, bold flags, height)
    for sec, table in parts:
        rows.append(("section", [sec], [True], .5))
        for i, r in enumerate(table):
            bold = [x.startswith("**") or i == 0 for x in r]
            cells = [textwrap.wrap(x.replace("**", ""), n) or [""] for x, n in zip(r, WRAP)]
            rows.append(("head" if i == 0 else "row", cells, bold, max(map(len, cells)) * LINE + PAD))
    width, top, foot = sum(W) + .6, .95, .5
    height = top + sum(r[3] for r in rows) + foot
    fig = plt.figure(figsize=(width, height))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, width); ax.set_ylim(height, 0); ax.axis("off")
    ax.text(.3, .33, title, fontsize=17, fontweight="bold", color=INK, va="center")
    ax.text(.3, .68, "Qwen2.5-1.5B-Instruct in five versions, RTX 4050 laptop GPU. Shaded column: best overall balance.", fontsize=11, color=SOFT, va="center")
    y = top
    for kind, cells, bold, h in rows:
        if kind == "section":
            ax.text(.3, y + h * .6, cells[0], fontsize=13, fontweight="bold", color=BLUE, va="center")
        else:
            x = .3
            ax.add_patch(Rectangle((.3 + sum(W[:3]), y), W[3], h, color=TINT, lw=0))
            for j, (lines, b) in enumerate(zip(cells, bold)):
                mid = 0 < j < 6
                ax.text(x + (W[j] / 2 if mid else .08), y + h / 2, "\n".join(lines), fontsize=10.5, va="center", ha="center" if mid else "left", linespacing=1.15,
                        fontweight="bold" if b else "normal", color=SOFT if kind == "head" else INK)
                x += W[j]
            ax.plot([.3, width - .3], [y + h] * 2, color="#8a8a8a" if kind == "head" else RULE, lw=1.1 if kind == "head" else .7)
        y += h
    ax.text(.3, y + .27, "Energy covers the GPU only. CPU speeds come from two runs each. Laptop results, not Raspberry Pi or Jetson results.", fontsize=9.5, color=SOFT, va="center")
    fig.savefig(OUT / file, dpi=150, facecolor="white")
    plt.close(fig)


draw(sections, "8_all_metrics_table.png", "All measured metrics")
for s, f in zip(sections, ("8a_reliability_table.png", "8b_energy_table.png", "8c_performance_table.png")):
    draw([s], f, "Measured metrics")
print([(s[0][:12], len(s[1]) - 1) for s in sections])

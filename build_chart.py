#!/usr/bin/env python3
"""
build_chart.py - draws the Brand 07 table in the evidence pack as a chart, from
results/05_drilldown.csv: size / fit returns by style, this week against usual.

    python3 build_chart.py        (needs matplotlib)
"""
import csv
from pathlib import Path

import matplotlib.pyplot as plt

ROOT = Path(__file__).parent
TOPS = ["B07-TOP-1", "B07-TOP-2", "B07-TOP-3", "B07-TOP-4"]
ORANGE, GREY, INK, MUTED = "#f47230", "#b4b4b4", "#1f2937", "#6b7280"


def main():
    with open(ROOT / "results" / "05_drilldown.csv") as f:
        styles = [r for r in csv.DictReader(f) if r["spike_id"] == "1" and r["split"] == "Style"]
    groups = {name: [r for r in styles if r["segment"] == name] for name in TOPS}
    groups["Other 12 styles"] = [r for r in styles if r["segment"] not in TOPS]

    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=160)
    for y, rows in enumerate(groups.values()):
        delivered = sum(int(r["delivered"]) for r in rows)
        now = 100 * sum(int(r["returned"]) for r in rows) / delivered
        usual = 100 * sum(float(r["expected"]) for r in rows) / delivered
        for offset, value, colour in ((-0.19, now, ORANGE), (0.19, usual, GREY)):
            ax.barh(y + offset, value, height=0.34, color=colour)
            ax.text(value + 0.6, y + offset, f"{value:.0f}%", va="center", fontsize=10, color=INK)

    ax.set_yticks(range(len(groups)), groups, fontsize=10, color=INK)
    ax.invert_yaxis()
    ax.set_xlim(0, 50)
    ax.xaxis.set_visible(False)
    ax.tick_params(length=0)
    for side in ("top", "right", "bottom"):
        ax.spines[side].set_visible(False)
    ax.spines["left"].set_color("#d1d5db")
    fig.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=ORANGE), plt.Rectangle((0, 0), 1, 1, color=GREY)],
               labels=["This week", "Usual"], loc="upper left", bbox_to_anchor=(0.025, 0.865), ncols=2,
               frameon=False, fontsize=10, handlelength=1, handleheight=1, labelcolor=INK)
    fig.text(0.035, 0.94, "Four Brand 07 tops come back for fit about four times as often as usual",
             fontsize=12.5, fontweight="bold", color=INK)
    fig.text(0.035, 0.885, "Size / fit returns as a share of items delivered, 20 to 26 Sep 2026 (made-up data)",
             fontsize=9.5, color=MUTED)
    fig.subplots_adjust(left=0.17, right=0.97, top=0.78, bottom=0.04)
    (ROOT / "charts").mkdir(exist_ok=True)
    fig.savefig(ROOT / "charts" / "brand_07_by_style.png")
    print("saved charts/brand_07_by_style.png")


if __name__ == "__main__":
    main()

"""One picture for the README."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

INK, SOFT = "#20304a", "#5b6779"


def limits(result: dict, out: Path) -> None:
    keys = [k for k in result["limits"] if 0.01 <= float(k) <= 0.1]
    x = range(len(keys))
    fig, ax = plt.subplots(figsize=(8.4, 4.3), dpi=150)
    for key, name, colour in (("found", "Late projects warned", "#1f6fb5"), ("false_alarm", "Fine projects warned", "#c9502f")):
        y = [result["limits"][k][key] * 100 for k in keys]
        ax.plot(x, y, color=colour, lw=2, marker="o", ms=8, mec="white", mew=1.5)
        ax.annotate(name, (x[-1], y[-1]), (12, 0), textcoords="offset points", va="center", color=INK, fontsize=10)
        for k in (result["limit"], result["usual_limit"]):
            i = keys.index(str(k))
            ax.annotate(f"{y[i]:.0f}%", (i, y[i]), (0, 10), textcoords="offset points", ha="center", color=INK, fontsize=10, fontweight="bold")
    ax.set(ylim=(0, 80), xlim=(-0.3, len(keys) + 0.35), xticks=list(x), yticks=[0, 25, 50, 75])
    ax.set_xticklabels([f"{float(k):.0%}" for k in keys])
    ax.set_yticklabels([f"{v}%" for v in (0, 25, 50, 75)])
    ax.set_xlabel("Warn when the rolled plan is later than", color=SOFT)
    ax.set_title("A 2% limit finds far more late projects than a 5% limit", loc="left", color=INK, fontsize=12, fontweight="bold")
    ax.grid(axis="y", color="#e4e8ee", lw=0.8)
    ax.tick_params(length=0, colors=SOFT)
    ax.spines[:].set_visible(False)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)

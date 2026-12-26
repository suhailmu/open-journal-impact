"""Charts for the article and the README."""
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from validate import *

INK, SOFT, BLUE, ORANGE, GRID = "#191919", "#666666", "#257de0", "#f47230", "#e6e6e6"
plt.rcParams.update({"font.family": "Helvetica Neue", "font.size": 13, "text.color": INK, "axes.labelcolor": SOFT,
                     "xtick.color": SOFT, "ytick.color": INK, "axes.edgecolor": GRID, "axes.spines.top": False,
                     "axes.spines.right": False, "figure.facecolor": "white", "savefig.facecolor": "white"})
OUT = ROOT / "publish" / "images"
OUT.mkdir(parents=True, exist_ok=True)


def head(fig, title, sub, x=0.02):
    fig.text(x, 0.955, title, fontsize=18, fontweight="bold", va="top")
    fig.text(x, 0.885, sub, fontsize=12.5, color=SOFT, va="top")


def ca():
    d = pd.read_csv(ROOT / "results" / "ca_papers.csv").sort_values("c", ascending=False).reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(10, 5.6))
    fig.subplots_adjust(left=.08, right=.97, top=.82, bottom=.12)
    ax.bar(d.index + 1, d.c, width=.8, color=[ORANGE] * 2 + [BLUE] * (len(d) - 2))
    ax.set_yticks([0, 2000, 4000, 6000], ["0", "2,000", "4,000", "6,000"]); ax.set_ylim(0, 6300); ax.grid(axis="y", color=GRID); ax.set_axisbelow(True)
    ax.spines["left"].set_visible(False); ax.tick_params(length=0); ax.set_xlim(0, len(d) + 1)
    ax.set_xlabel(f"The {len(d)} papers of 2022 and 2023, from most to least cited")
    ax.annotate(f"Cancer statistics, 2023: {d.c[0]:,}", (1.6, d.c[0]), (3, d.c[0] - 420), fontsize=13)
    ax.annotate(f"Cancer statistics, 2022: {d.c[1]:,}", (2.6, d.c[1]), (4, d.c[1] - 150), fontsize=13)
    r = pd.read_csv(ROOT / "release" / "journal_impact_2024.csv").set_index("journal")
    m = r.impact["CA Cancer J Clin"]  # also counts the few citations to letters and other pieces
    ax.axhline(m, color=INK, lw=1.2, ls=(0, (4, 3))); ax.text(len(d) + .8, m + 90, f"impact figure: {m:.0f}   middle paper: {d.c.median():.0f}", ha="right", fontsize=13)
    head(fig, f"Two papers earned {d.c[:2].sum() / d.c.sum():.0%} of the citations", "CA: A Cancer Journal for Clinicians, citations in 2024 for each paper")
    fig.savefig(OUT / "ca-papers.png", dpi=200); plt.close(fig)


def fields():
    t = pd.read_csv(ROOT / "results" / "published_jif.csv").set_index("group")
    names = {"Medicine": "Medicine", "Biochemistry": "Biochemistry and Genetics", "Psychology": "Psychology", "Social Sciences": "Social Sciences",
             "Engineering": "Engineering", "Chemistry": "Chemistry", "Physics": "Physics and Astronomy"}
    g = t.loc[list(names)].sort_values("median_ratio")
    fig, ax = plt.subplots(figsize=(10, 4.6)); fig.subplots_adjust(left=.29, right=.95, top=.74, bottom=.04)
    ax.barh([f"{names[i]} ({g.journals[i]:,})" for i in g.index], g.median_ratio * 100, height=.66, color=BLUE)
    for y, v in enumerate(g.median_ratio): ax.text(v * 100 - 1, y, f"{v:.0%}", va="center", ha="right", fontsize=12, color="white", fontweight="bold")
    ax.plot([100, 100], [-.6, len(g) - .45], color=INK, lw=1, ls=(0, (4, 3))); ax.text(100, len(g) - .3, "equal", ha="center", va="bottom", fontsize=12)
    ax.set_ylim(-.8, len(g) + .4); ax.set_xlim(0, 104); ax.set_xticks([]); ax.tick_params(length=0)
    for e in ("bottom", "left"): ax.spines[e].set_visible(False)
    head(fig, "Closest in biology and medicine, about half in physics", "Free figure as a share of the published impact factor, median journal (number of journals)")
    fig.savefig(OUT / "fields.png", dpi=200); plt.close(fig)


def published():
    m = pd.read_parquet(D / "wikipedia_matched.parquet")
    total, rho = len(m), m.impact.corr(m.jif, method="spearman")
    fig, ax = plt.subplots(figsize=(10, 8.6)); fig.subplots_adjust(left=.09, right=.96, top=.85, bottom=.08)
    ax.scatter(m.jif, m.impact, s=22, color=BLUE, alpha=.35, linewidths=0)
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlim(.2, 500); ax.set_ylim(.1, 800); t = [.3, 1, 3, 10, 30, 100, 300]
    ax.set_xticks(t, [str(i) for i in t]); ax.set_yticks([.1] + t, [str(i) for i in [.1] + t]); ax.minorticks_off(); ax.tick_params(length=0)
    ax.grid(color=GRID); ax.set_axisbelow(True); ax.plot([.3, 400], [.3, 400], color=INK, lw=1, ls=(0, (4, 3)))
    ax.text(150, 215, "equal", rotation=40, fontsize=12)
    ax.set_xlabel("Published impact factor (as listed on Wikipedia, same year)"); ax.set_ylabel("Impact from free NIH data", color=SOFT)
    for j, n, dx, dy in (("Nature", "Nature", 8, -14), ("N Engl J Med", "NEJM", 8, -12), ("CA Cancer J Clin", "CA: A Cancer Journal", -128, 10), ("JAMA", "JAMA", 8, -10), ("PLoS One", "PLOS One", 8, -14), ("Lancet", "The Lancet", 8, -10)):
        for r in m[m.journal == j].itertuples():
            ax.scatter([r.jif], [r.impact], s=60, color=ORANGE, edgecolor="white", linewidth=1.5, zorder=3)
            ax.annotate(n, (r.jif, r.impact), xytext=(dx, dy), textcoords="offset points", fontsize=12)
    head(fig, "The free version ranks journals much like the published one", f"{total:,} journals, 2015 to 2024, one year for each journal. Rank correlation {rho:.2f}")
    fig.savefig(OUT / "published.png", dpi=170); plt.close(fig)


def spread():
    d = pd.read_csv(ROOT / "release" / "journal_impact_2024.csv")
    every = len(d)
    d = d[(d.average > .08) & (d.h50 > .5)]
    two = d.top2_share > .5
    fig, ax = plt.subplots(figsize=(10, 8.6)); fig.subplots_adjust(left=.09, right=.96, top=.85, bottom=.08)
    ax.scatter(d.average[~two], d.h50[~two], s=16, color=BLUE, alpha=.25, linewidths=0)
    ax.scatter(d.average[two], d.h50[two], s=60, color=ORANGE, edgecolor="white", linewidth=1.2, zorder=3)
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlim(.08, 400); ax.set_ylim(.5, 50)
    t = [.1, .3, 1, 3, 10, 30, 100, 300]; u = [1, 2, 5, 10, 20, 30]
    ax.set_xticks(t, [str(i) for i in t]); ax.set_yticks(u, [str(i) for i in u]); ax.minorticks_off(); ax.tick_params(length=0)
    ax.grid(color=GRID); ax.set_axisbelow(True)
    ax.set_xlabel("Plain average (citations in 2024 for each article or review)"); ax.set_ylabel("h-index of 50 papers (main score)", color=SOFT)
    for j, n, dx, dy in (("CA Cancer J Clin", "CA: A Cancer Journal", -92, 12), ("N Engl J Med", "NEJM", 9, -5), ("PLoS One", "PLOS One", -66, 8), ("Lancet", "The Lancet", 9, -8), ("JAMA", "JAMA", 9, -8)):
        r = d[d.journal == j].iloc[0]
        if not r.top2_share > .5:
            ax.scatter([r.average], [r.h50], s=48, color=INK, edgecolor="white", linewidth=1.2, zorder=4)
        ax.annotate(n, (r.average, r.h50), xytext=(dx, dy), textcoords="offset points", fontsize=12, zorder=5)
    ax.scatter([5], [.85], s=60, color=ORANGE, edgecolor="white", linewidth=1.2)
    ax.text(5.9, .85, "Two papers bring more than half\nof the citations", va="center", fontsize=12)
    head(fig, "Journals carried by one or two papers fall below the rest", f"{len(d):,} journals, 2024. Not shown: {every - len(d)} journals with almost no citations")
    fig.savefig(OUT / "spread.png", dpi=170); plt.close(fig); print(len(d), int(two.sum()))


if __name__ == "__main__":
    for f in sys.argv[1:] or ["ca", "fields", "published", "spread"]:
        globals()[f]()

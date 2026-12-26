"""H15: the item rules of H8 (measures3) and H14 (measures4) against the published impact factors. Usage: compare_rules.py dev|test"""
from validate import *

if __name__ == "__main__":
    part = sys.argv[1]
    w = pd.read_parquet(D / "wikipedia_matched.parquet")[["journal", "year", "jif"]]
    w = w[w.journal.map(half) == part]
    cols = ["journal", "year", "items_research", "impact", "log_impact"]
    m = w.merge(pd.read_parquet(D / "measures3.parquet")[cols], on=["journal", "year"]).merge(
        pd.read_parquet(D / "measures4.parquet")[cols], on=["journal", "year"], how="left", suffixes=("_old", "_new"))
    k = m[m.items_research_new >= 50].copy()
    print(part, "journals", len(m), "left with 50 items", len(k))
    for lab, x in (("all", k), ("value changes by more than 10%", k[(np.log(k.impact_new / k.impact_old)).abs() > np.log(1.1)])):
        for v in ("old", "new"):
            q = x[f"impact_{v}"] / x.jif
            print(f"  {lab:32s}{v}  n {len(x)}  rho {x[f'impact_{v}'].corr(x.jif, method='spearman'):.4f}  log average rho {x[f'log_impact_{v}'].corr(x.jif, method='spearman'):.4f}"
                  f"  median ratio {q.median():.3f}  within 25% {q.between(.75, 1.25).mean():.3f}  under half {(q < .5).mean():.3f}  over 1.5 {(q > 1.5).mean():.3f}")

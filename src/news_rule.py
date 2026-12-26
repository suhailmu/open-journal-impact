"""H16: every score with no rule for news (papers2) and with the rule of H15 (papers4), against the published impact factors."""
import pathlib
import duckdb
import numpy as np
import pandas as pd

D = pathlib.Path(__file__).resolve().parent.parent / "data"
SCORES, KEY = ["impact", "log_impact", "h_standard", "h"], ["journal", "year"]


def main():
    a, b = (pd.read_parquet(D / f)[KEY + ["items_research"] + SCORES] for f in ("measures.parquet", "measures4.parquet"))
    m = a.merge(b, on=KEY, suffixes=("_no", "_rule"))
    m = m[(m.items_research_no >= 50) & (m.items_research_rule >= 50)]
    w = pd.read_parquet(D / "wikipedia_matched.parquet")[KEY + ["jif"]].merge(m, on=KEY)
    changed = w[np.log(w.impact_rule / w.impact_no).abs() > np.log(1.1)]
    rows = [(g, len(x), s, x[s + "_no"].corr(x.jif, method="spearman"), x[s + "_rule"].corr(x.jif, method="spearman"))
            for g, x in (("all", w), ("impact changes by more than 10%", changed)) for s in SCORES]
    out = pd.DataFrame(rows, columns=["group", "journals", "score", "rho_no_rule", "rho_rule"])
    out.to_csv(D.parent / "results" / "news_rule.csv", index=False)
    print(out.round(3).to_string(index=False))


if __name__ == "__main__":
    main()

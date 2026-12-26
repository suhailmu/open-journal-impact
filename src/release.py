"""Write the public files in release/."""
import pathlib
import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
D, R = ROOT / "data", ROOT / "release"
MIN_ITEMS = 50


def main():
    d = pd.read_parquet(D / "measures.parquet")
    d = d[d.items_research >= MIN_ITEMS]
    ids = pd.read_parquet(D / "journal_ids.parquet").drop(columns="share")
    net = pd.read_parquet(D / "network.parquet")
    d = d.merge(ids, on="journal", how="left")
    d["ci"] = 1.96 * d.se_strict
    out = pd.DataFrame({
        "year": d.year, "journal": d.journal, "title": d.title, "nlm_id": d.nlm_id, "issn_print": d.issn_print,
        "issn_online": d.issn_online, "items": d.items_research, "citations": d.cites_all, "citations_to_items": d.cites_research,
        "self_citations": d.self_cites,
        "impact": d.impact.round(9).round(3), "typical_impact": d.log_impact.round(9).round(3), "h50": d.h_standard.round(9).round(2),
        "average": d.impact_strict.round(9).round(3), "average_margin_95": d.ci.round(9).round(3), "median": d.median_cites,
        "uncited_share": d.uncited_share.round(9).round(3), "top2_share": d.top2_share.round(9).round(3),
        "h2": d.h, "many_citations_to_other_pieces": d.cites_research < 0.75 * d.cites_all})
    g = out.groupby("year")
    out["impact_rank"] = g.impact.rank(ascending=False, method="min").astype(int)
    out["typical_rank"] = g.typical_impact.rank(ascending=False, method="min").astype(int)
    out["h50_rank"] = g.h50.rank(ascending=False, method="min").astype(int)
    out["h2_rank"] = g.h2.rank(ascending=False, method="min").astype(int)
    out["h50_percentile"] = (g.h50.rank(pct=True) * 100).round(1)
    out = out.sort_values(["year", "h50_rank", "journal"], ascending=[False, True, True])
    first = ["year", "journal", "title", "nlm_id", "issn_print", "issn_online", "items", "h50", "h50_rank", "h50_percentile", "typical_impact", "typical_rank",
             "impact", "impact_rank", "h2", "h2_rank"]
    out = out[first + [c for c in out if c not in first]]
    now = out[out.year == 2024].merge(net[["journal", "influence_5y"]], on="journal", how="left")
    now["influence_5y"] = now.influence_5y.round(3)
    now.to_csv(R / "journal_impact_2024.csv", index=False)
    out.to_csv(R / "journal_impact_2015_2024.csv", index=False)
    m = net[["journal", "papers", "march_pagerank"]].merge(ids[["journal", "title", "nlm_id"]], on="journal", how="left")
    m["march_pagerank"] = m.march_pagerank.round(6)
    m.sort_values("march_pagerank", ascending=False)[["journal", "title", "nlm_id", "papers", "march_pagerank"]].to_csv(
        R / "journal_pagerank_all_years.csv", index=False)
    print(len(now), len(out), len(m), "many citations to other pieces", int(now.many_citations_to_other_pieces.sum()), "no title", int(now.title.isna().sum()),
          "no issn", int((now.issn_print.fillna("") + now.issn_online.fillna("") == "").sum()))
    print(now.head(12)[["journal", "items", "impact", "typical_impact", "impact_rank", "h50", "h50_rank", "median", "top2_share"]].to_string())
    print(now.nsmallest(12, "impact_rank")[["journal", "items", "impact", "typical_impact", "typical_rank", "h50", "h50_rank", "median", "top2_share"]].to_string())


if __name__ == "__main__":
    main()

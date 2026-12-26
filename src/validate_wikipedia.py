"""Compare `impact` with the published impact factor that Wikipedia gives for the same journal and the same year."""
import sys
from validate import *


def load():
    w = pd.read_csv(D / "wikipedia_impact.csv", dtype=str, keep_default_na=False)
    w["jif"] = pd.to_numeric(w.impact.str.extract(r"^\s*'*(\d+(?:\.\d+)?)")[0], errors="coerce")
    w["year"] = pd.to_numeric(w.impact_year.str.extract(r"((?:19|20)\d\d)")[0], errors="coerce")
    w = w[(w.jif > 0) & (w.jif < 600) & w.year.notna()].drop(columns=["impact", "impact_year"])
    w["issn"] = [[norm(a), norm(b)] for a, b in zip(w.issn, w.eissn)]
    w = w.explode("issn")
    return w[w.issn.str.len() == 8].drop_duplicates(["issn", "year"])[["issn", "pageid", "title", "jif", "year"]].rename(columns={"title": "w_title"})


def clear_matches(w, ids):
    """Leave out pages whose ISSNs belong to more than one journal, and journals claimed by more than one page."""
    a = ids.melt("journal", ["issn_print", "issn_online"], value_name="issn")
    x = w.merge(a.assign(issn=a.issn.map(norm)).query("issn != ''").drop_duplicates(["journal", "issn"])[["journal", "issn"]], on="issn")
    x = x.drop_duplicates(["pageid", "journal"])
    pages, journals = x.groupby("pageid").journal.nunique(), x.groupby("journal").pageid.nunique()
    return pages.index[pages > 1], journals.index[journals > 1]


if __name__ == "__main__":
    w = load()
    print("values by year", w.drop_duplicates("pageid").year.value_counts().sort_index(ascending=False).head(8).to_dict())
    d = with_issn(pd.read_parquet(D / "measures.parquet").query("items_research >= 50"))
    ms = [match(d[d.year == y], w[w.year == y].drop(columns="year")) for y in range(2015, 2025) if (w.year == y).any()]
    m = pd.concat(ms)
    pages, journals = clear_matches(w, pd.read_parquet(D / "journal_ids.parquet"))
    unclear = m.pageid.isin(pages) | m.journal.isin(journals)
    print("matched", len(m), "left out, unclear ISSN", int(unclear.sum()))
    m = m[~unclear].reset_index(drop=True)
    assert m.journal.is_unique and m.pageid.is_unique
    m["ratio"] = m.impact / m.jif
    m.to_parquet(D / "wikipedia_matched.parquet", index=False)
    rows = []
    for lab, x in [("all years", m)] + [(int(y), g) for y, g in m.groupby("year")] + [("50-199 items", m[m.items_research < 200]), ("200+ items", m[m.items_research >= 200])]:
        rows.append([lab, len(x), *(x[c].corr(x.jif, method="spearman") for c in ("impact", "impact_strict", "log_impact", "log_shrunk", "h_standard", "h_capped", "h")),
                     x.ratio.median(), (x.ratio.between(.75, 1.25)).mean()])
    a = pd.read_parquet(D / "journal_ids.parquet")[["journal", "issn_print", "issn_online"]].melt("journal", value_name="issn")
    f = a.assign(issn=a.issn.map(norm)).merge(scimago(2024)[["issn", "areas"]], on="issn").drop_duplicates("journal")
    for area in ("Medicine", "Biochemistry", "Psychology", "Social Sciences", "Chemistry", "Engineering", "Physics"):
        x = m[m.journal.isin(f[f.areas.str.contains(rf"(?:^|;)\s*{area}(?:,|;|$| and)", regex=True)].journal)]
        rows.append([area, len(x), *(x[c].corr(x.jif, method="spearman") for c in ("impact", "impact_strict", "log_impact", "log_shrunk", "h_standard", "h_capped", "h")),
                     x.ratio.median(), (x.ratio.between(.75, 1.25)).mean()])
    t = pd.DataFrame(rows, columns="group journals impact strict log log_shrunk h50 h_capped h median_ratio within_25pct".split())
    t.to_csv(ROOT / "results" / "published_jif.csv", index=False)
    print(t.round(3).to_string(index=False))

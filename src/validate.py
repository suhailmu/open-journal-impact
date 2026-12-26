"""Compare the measures with outside lists. `dev` = the half used for choices, `test` = the half looked at once at the end."""
import hashlib
import pathlib
import sys
import duckdb
import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
D = ROOT / "data"
norm = lambda s: s.replace("-", "").strip().upper() if isinstance(s, str) else ""


def half(journal):
    return "dev" if int(hashlib.md5(journal.encode()).hexdigest(), 16) % 2 == 0 else "test"


def scimago(year):
    s = duckdb.sql(f"""select title s_title, issn, sjr, citations_doc_2years s_cpd2, citable_docs_3years s_docs, areas, categories, h_index s_h
        from '{D}/sjr_mirror.parquet' where year = {year} and type = 'journal'""").df()
    s = s.assign(issn=s.issn.str.split(",")).explode("issn")
    s["issn"] = s.issn.map(norm)
    return s[s.issn.str.len() == 8].drop_duplicates("issn")


def with_issn(d):
    ids = pd.read_parquet(D / "journal_ids.parquet")
    return d.merge(ids, on="journal", how="left")


def match(d, s):
    """Join on either ISSN. A journal keeps the first match, and an outside title is used once (largest journal wins)."""
    a = d.assign(issn=d.issn_print.map(norm)).query("issn != ''").merge(s, on="issn")
    b = d.assign(issn=d.issn_online.map(norm)).query("issn != ''").merge(s, on="issn")
    m = pd.concat([a, b]).drop_duplicates("journal").sort_values("items_research", ascending=False)
    return m.drop_duplicates(m.columns.intersection(["s_title", "pageid"])[0]).reset_index(drop=True)


def measures(file, year):
    d = pd.read_parquet(D / file)
    d = d[(d.year == year) & (d.items_research >= 50)]
    return with_issn(d.merge(pd.read_parquet(D / "network.parquet")[["journal", "march_pagerank", "influence_5y", "papers"]], on="journal"))


COLS = ["impact", "impact_ref", "impact_strict", "log_impact", "log_shrunk", "h", "influence_5y", "march_pagerank", "papers"]


def report(m, target, label):
    rows = [[label, target, c, len(m), m[c].corr(m[target], method="spearman"),
             np.log(m[c].clip(lower=.01)).corr(np.log(m[target].clip(lower=.01))), (m[c] / m[target]).median()] for c in COLS]
    return pd.DataFrame(rows, columns="version target measure journals spearman log_pearson median_ratio".split())


if __name__ == "__main__":
    which = sys.argv[1]
    pd.set_option("display.width", 200)
    s = scimago(2024)
    s = s[s.s_cpd2 > 0]
    out = []
    for label, f in (("iCite flag", "measures_icite_flag.parquet"), ("PubMed types", "measures.parquet"), ("PubMed types, no front matter", "measures3.parquet"), ("abstract or 10 references", "measures4.parquet")):
        d = measures(f, 2024)
        d = d[d.journal.map(half) == which]
        m = match(d, s)
        print(label, "journals", len(d), "matched", len(m))
        out += [report(m, "s_cpd2", label), report(m, "sjr", label)]
        rv = duckdb.sql(f"""select journal, avg(is_review::int) rev from '{D}/papers2.parquet' where year in (2022, 2023) and is_research group by 1""").df()
        r = m.merge(rv, on="journal").query("rev > .5")
        (r.impact.size) and print("  review journals", len(r), "median ratio of impact to SCImago", round((r.impact / r.s_cpd2).median(), 2), "strict", round((r.impact_strict / r.s_cpd2).median(), 2))
    o = pd.concat(out)
    o.to_csv(ROOT / "results" / f"scimago_{which}.csv", index=False)
    print(o.round(3).to_string(index=False))

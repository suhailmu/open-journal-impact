"""H13: the free OpenAlex score against the published 2025 impact factors on Wikipedia, next to our 2024 scores for the same journals."""
from validate import *
from validate_wikipedia import clear_matches, load

if __name__ == "__main__":
    o = pd.read_parquet(D / "openalex_sources.parquet")
    o = o[o.type == "journal"].assign(issn=o.issn.map(norm)).drop_duplicates("issn")
    ids = pd.read_parquet(D / "journal_ids.parquet")
    d = pd.read_parquet(D / "measures.parquet").query("year == 2024 and items_research >= 50")
    d = with_issn(d)
    w = load()
    pages, journals = clear_matches(w, ids)
    m = match(d, w[(w.year == 2025) & ~w.pageid.isin(pages)].drop(columns="year"))
    m = m[~m.journal.isin(journals)]
    a = m.drop(columns="issn").melt(["journal"], ["issn_print", "issn_online"], value_name="issn")
    a = a.assign(issn=a.issn.map(norm)).merge(o, on="issn").drop_duplicates(["journal", "id"])
    a = a[~a.journal.duplicated(keep=False)]
    m = m.merge(a[["journal", "id", "oa_title", "oa_2yr", "works"]], on="journal")
    areas = scimago(2024)[["issn", "areas"]]
    f = ids.melt("journal", ["issn_print", "issn_online"], value_name="issn")
    f = f.assign(issn=f.issn.map(norm)).merge(areas, on="issn").drop_duplicates("journal").set_index("journal").areas
    m["areas"] = m.journal.map(f).fillna("")
    m.to_parquet(D / "openalex_matched.parquet", index=False)
    bio = m.areas.str.contains("Medicine|Biochemistry|Immunology|Neuroscience|Nursing|Pharmacology|Health|Dentistry|Veterinary")
    rows = []
    rng = np.random.default_rng(1)
    for lab, x in (("all", m), ("medicine and biology", m[bio]), ("other fields", m[~bio & (m.areas != "")]), ("50-199 items", m[m.items_research < 200]),
                   ("200+ items", m[m.items_research >= 200])):
        r = lambda t, c: t[c].corr(t.jif, method="spearman")
        boot = [r(b, "impact") - r(b, "oa_2yr") for b in (x.sample(len(x), replace=True, random_state=int(s)) for s in rng.integers(1e9, size=1000))]
        q = {c: x[c] / x.jif for c in ("oa_2yr", "impact")}
        rows.append([lab, len(x), r(x, "oa_2yr"), r(x, "impact"), r(x, "log_impact"), r(x, "h_standard"), *np.quantile(boot, [.025, .975]),
                     q["oa_2yr"].median(), q["impact"].median(), q["oa_2yr"].between(.75, 1.25).mean(), q["impact"].between(.75, 1.25).mean()])
    t = pd.DataFrame(rows, columns="group journals rho_openalex rho_impact rho_log rho_h50 diff_low diff_high ratio_openalex ratio_impact near_openalex near_impact".split())
    t.to_csv(ROOT / "results" / "openalex.csv", index=False)
    print(t.round(3).to_string(index=False))
    m["qo"], m["qi"] = m.oa_2yr / m.jif, m.impact / m.jif
    print(m.nlargest(15, "jif")[["journal", "items_research", "jif", "oa_2yr", "impact", "qo", "qi"]].round(2).to_string(index=False))
    print("zero or missing", int((~(m.oa_2yr > 0)).sum()), "off by more than 3 times: openalex", int(((m.qo < 1 / 3) | (m.qo > 3)).sum()), "ours", int(((m.qi < 1 / 3) | (m.qi > 3)).sum()))
    print(m[(m.qo < 1 / 3) | (m.qo > 3)].nlargest(12, "jif")[["journal", "oa_title", "jif", "oa_2yr", "impact"]].round(2).to_string(index=False))

"""H12: are the scores fair to size, and how well does an h-index at one standard size repeat?"""
from impact import _window, standard_h
from h_variants import *


def allscores(i, m, cap):
    s = scores(i, 0.0)[["plain", "log", "h_index", "h_capped"]].astype(float)
    s["log"] = np.expm1(s["log"])
    g = i.groupby("journal").c
    s["common_cap"] = i.c.clip(upper=cap).groupby(i.journal).mean()
    s["standard_h"] = g.apply(lambda c: standard_h(c.to_numpy(), m))
    return s


if __name__ == "__main__":
    con = duckdb.connect()
    con.execute("set threads=8; set memory_limit='32GB'")
    _window(con, str(D / "papers2.parquet"), str(D / "edges.parquet"), [Y])
    i = con.execute("""select w.journal, w.pmid, coalesce(c.c, 0)::int c from _w w left join _c c on c.pmid = w.pmid and c.y = w.y
        where w.is_research order by w.journal, w.pmid""").df()
    i = i[i.groupby("journal").c.transform("size") >= 50].reset_index(drop=True)
    cap = i.c.quantile(.99)
    n = i.groupby("journal").c.transform("size")
    side = i.journal.map({j: which_half(j) for j in i.journal.unique()})
    full = allscores(i, 50, cap)

    big = i[n >= 400].reset_index(drop=True)
    r = []
    for seed in range(20):
        rk = pd.Series(np.random.default_rng(seed).random(len(big))).groupby(big.journal).rank(method="first")
        r.append(allscores(big[rk <= 50], 50, cap))
    mean = sum(r) / len(r)
    ratio = (mean / full.loc[mean.index]).median()

    rho = {p: {m: [] for m in full} for p in ("dev", "test")}
    for p in rho:
        x = i[(side == p) & (n < 200)].reset_index(drop=True)
        for seed in range(10):
            rk = pd.Series(np.random.default_rng(seed).random(len(x))).groupby(x.journal).rank(method="first")
            first = (rk.to_numpy() % 2).astype(bool)
            a, b = allscores(x[first], 25, cap), allscores(x[~first], 25, cap)
            for m in full:
                rho[p][m].append(a[m].corr(b[m], method="spearman"))
    size = i.groupby("journal").c.size()
    w = pd.read_parquet(D / "wikipedia_matched.parquet").query("year == 2024").set_index("journal").jif
    s = scimago(Y)
    k = match(with_issn(full.reset_index().assign(items_research=size.to_numpy())), s[s.s_cpd2 > 0])
    t = pd.DataFrame({"size_ratio": ratio, "repeat_dev": {m: np.mean(v) for m, v in rho["dev"].items()},
                      "repeat_test": {m: np.mean(v) for m, v in rho["test"].items()},
                      "with_items": full.corrwith(size, method="spearman"),
                      "published_2024": {m: full[m].reindex(w.index).corr(w, method="spearman") for m in full},
                      "scimago": {m: k[m].corr(k.s_cpd2, method="spearman") for m in full},
                      "CA_score": full.loc["CA Cancer J Clin"], "CA_rank": full.rank(ascending=False, method="min").loc["CA Cancer J Clin"]})
    t.to_csv(D.parent / "results" / "size_test.csv")
    print("cap", cap, "large journals", big.journal.nunique(), "published 2024", len(w))
    print(t.round(3).to_string())
    for m in ("log", "standard_h", "common_cap"):
        print(m, full[m].nlargest(12).round(1).to_dict())

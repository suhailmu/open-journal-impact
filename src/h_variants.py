"""H10: two h-index versions against the averages. Usage: h_variants.py dev|test (b is always fitted on the dev half)."""
import sys
from impact import _window
from split_half import *
from validate import match, scimago, with_issn

NAMES = ["plain", "log_shrunk", "h_index", "h_sized", "h_capped"]


def scores(i, b):
    s = score(i.copy())
    cap = np.minimum(i.c.to_numpy(), i.journal.map(s.h_index).to_numpy())
    s["h_capped"] = pd.Series(cap, index=i.index).groupby(i.journal).mean()
    s["h_sized"] = s.h_index / s["items"] ** b
    return s


def slope(i):
    s = score(i.copy()).query("h_index > 0")
    x = np.column_stack([np.ones(len(s)), np.log(s["items"].astype(float)), np.log(np.expm1(s["log"]))])
    return np.linalg.lstsq(x, np.log(s.h_index.astype(float)), rcond=None)[0][1]


if __name__ == "__main__":
    part = sys.argv[1]
    con = duckdb.connect()
    con.execute("set threads=8; set memory_limit='32GB'")
    _window(con, str(D / "papers2.parquet"), str(D / "edges.parquet"), [Y])
    i = con.execute("""select w.journal, w.pmid, coalesce(c.c, 0)::int c from _w w left join _c c on c.pmid = w.pmid and c.y = w.y
        where w.is_research order by w.journal, w.pmid""").df()
    i = i[i.groupby("journal").c.transform("size") >= 50]
    side = i.journal.map({j: which_half(j) for j in i.journal.unique()})
    b = slope(i[side == "dev"])
    i = i[side == part].reset_index(drop=True)
    full = scores(i, b)
    small = full.index[full["items"] < 200]
    rho = {m: [] for m in NAMES}
    for seed in range(10):
        r = pd.Series(np.random.default_rng(seed).random(len(i))).groupby(i.journal).rank(method="first")
        first = (r.to_numpy() % 2).astype(bool)
        x, y = scores(i[first], b), scores(i[~first], b)
        for m in NAMES:
            rho[m].append(x.loc[small, m].corr(y.loc[small, m], method="spearman"))
    s = scimago(Y)
    k = match(with_issn(full.reset_index().assign(items_research=full["items"].to_numpy())), s[s.s_cpd2 > 0])
    t = pd.DataFrame({"repeat_small": {m: np.mean(rho[m]) for m in NAMES},
                      "with_items": {m: full[m].corr(full["items"], method="spearman") for m in NAMES},
                      "with_scimago": {m: k[m].corr(k.s_cpd2, method="spearman") for m in NAMES}})
    t.insert(0, "b", b)
    t.insert(0, "small_journals", len(small))
    t.to_csv(D.parent / "results" / f"h_variants_{part}.csv")
    print(t.round(4).to_string())
    full["n_rank"] = full.plain.rank(ascending=False)
    if "CA Cancer J Clin" in full.index:
        print(pd.DataFrame({m: [full.loc["CA Cancer J Clin", m], full[m].rank(ascending=False)["CA Cancer J Clin"]] for m in NAMES}, index=["score", "rank in this half"]).round(2).to_string())

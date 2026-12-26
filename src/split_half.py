"""H5: split the papers of each journal at random into two halves and see how well each measure repeats."""
import pathlib
import sys
import duckdb
import numpy as np
import pandas as pd
from impact import _window, shrink
from validate import half as which_half

D = pathlib.Path(__file__).resolve().parent.parent / "data"
Y = 2024


def score(i):
    i = i.sort_values(["journal", "c"], ascending=[True, False])
    i["rk"] = i.groupby("journal").cumcount() + 1
    i["l"] = np.log1p(i.c)
    g = i.assign(h=(i.c >= i.rk)).groupby("journal")
    d = g.agg(items=("c", "size"), plain=("c", "mean"), h_index=("h", "sum"), mean_log=("l", "mean"), v=("l", "var"))
    d["ss"] = d.v.fillna(0) * (d["items"] - 1)
    d["log"] = d.mean_log
    d["log_shrunk"] = shrink(d)
    return d[["items", "plain", "h_index", "log", "log_shrunk"]]


def main(part):
    con = duckdb.connect()
    con.execute("set threads=8; set memory_limit='32GB'")
    _window(con, str(D / "papers2.parquet"), str(D / "edges.parquet"), [Y])
    i = con.execute("""select w.journal, w.pmid, coalesce(c.c, 0)::int c from _w w left join _c c on c.pmid = w.pmid and c.y = w.y
        where w.is_research order by w.journal, w.pmid""").df()
    n = i.groupby("journal").c.transform("size")
    keep = {j for j in i.journal.unique() if which_half(j) == part}
    i = i[(n >= 50) & i.journal.isin(keep)].reset_index(drop=True)
    size = i.groupby("journal").c.size()
    bands = {"50-199": size[size < 200].index, "200-999": size[(size >= 200) & (size < 1000)].index, "1000+": size[size >= 1000].index}
    rows = []
    for seed in range(10):
        rng = np.random.default_rng(seed)
        r = pd.Series(rng.random(len(i))).groupby(i.journal).rank(method="first")
        first = (r.to_numpy() % 2).astype(bool)
        a, b = score(i[first].copy()), score(i[~first].copy())
        for band, js in bands.items():
            for m in ("plain", "h_index", "log", "log_shrunk"):
                rows.append([seed, band, len(js), m, a.loc[js, m].corr(b.loc[js, m], method="spearman")])
    out = pd.DataFrame(rows, columns="seed band journals measure rho".split())
    t = out.groupby(["band", "journals", "measure"]).rho.agg(["mean", "min", "max"]).round(4)
    t.to_csv(D.parent / "results" / f"split_half_{part}.csv")
    print(t.to_string())


if __name__ == "__main__":
    main(sys.argv[1])

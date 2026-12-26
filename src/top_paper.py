"""H11: how much each score falls when the most cited paper of a journal is removed (small journals, 2024)."""
from impact import _window
from h_variants import *


def raw(i):
    s = scores(i, 0.0)
    s["log"] = np.expm1(s["log"])
    return s[["plain", "log", "h_capped", "h_index"]].astype(float)


if __name__ == "__main__":
    con = duckdb.connect()
    con.execute("set threads=6; set memory_limit='24GB'")
    _window(con, str(D / "papers2.parquet"), str(D / "edges.parquet"), [Y])
    i = con.execute("""select w.journal, w.pmid, coalesce(c.c, 0)::int c from _w w left join _c c on c.pmid = w.pmid and c.y = w.y
        where w.is_research order by w.journal, c desc, w.pmid""").df()
    i = i[i.groupby("journal").c.transform("size").between(50, 199)].reset_index(drop=True)
    rk = i.groupby("journal").cumcount()
    a, b, b2 = raw(i), raw(i[rk > 0]), raw(i[rk > 1])
    fall = (1 - b / a).where(a > 0)
    t = fall.quantile([.5, .95, .99]).T
    t["max"] = fall.max()
    t["over_10pct"] = (fall > .1).mean()
    t.insert(0, "journals", len(a))
    t.to_csv(D.parent / "results" / "top_paper.csv")
    print(t.round(3).to_string())
    print(pd.DataFrame({"all": a.loc["CA Cancer J Clin"], "without top 1": b.loc["CA Cancer J Clin"], "without top 2": b2.loc["CA Cancer J Clin"]}).round(1).to_string())

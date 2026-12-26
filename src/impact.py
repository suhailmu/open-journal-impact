"""Open journal measures from the NIH iCite snapshot. The definitions are in SPEC.md."""
import numpy as np
import pandas as pd
from scipy.stats import hypergeom
import scipy.sparse as sp

RETRACTED = r"""regexp_matches(coalesce(title, ''), '^[\s"''“”‘’«\[]*retracted', 'i')"""


def _window(con, papers, edges, years):
    """Create temp tables: _p (usable papers), _w (window items by Y) and _c (citations of each window item in Y)."""
    ys = ", ".join(f"({int(y)})" for y in sorted(set(years)))
    con.execute(f"create or replace temp table _y as select * from (values {ys}) t(y)")
    con.execute(f"""create or replace temp table _p as
        select pmid, year::int as year, journal, coalesce(is_research, false) as is_research
        from read_parquet('{papers}') where not {RETRACTED}""")
    con.execute("""create or replace temp table _w as
        select y, pmid, journal, is_research from _p join _y on _p.year between y - 2 and y - 1
        where journal is not null and journal <> ''""")
    con.execute(f"""create or replace temp table _c as
        select w.y, w.pmid, count(*) as c, count(*) filter (where p.journal = w.journal) as c_self
        from read_parquet('{edges}') e
        join (select pmid, year, journal from _p where year in (select y from _y)) p on p.pmid = e.citing
        join _w w on w.pmid = e.cited and w.y = p.year group by 1, 2""")


def two_year_impact(con, papers, edges, years):
    _window(con, papers, edges, years)
    con.execute(f"""create or replace temp table _r as select distinct citing as pmid from read_parquet('{edges}')
        where citing in (select pmid from _w where is_research) and cited in (select pmid from _p)""")
    d = con.execute("""
        select w.journal, w.y as year,
          sum(coalesce(c.c, 0))::bigint as cites_all,
          coalesce(sum(c.c) filter (where w.is_research), 0)::bigint as cites_research,
          count(*) filter (where w.is_research) as items_research,
          count(r.pmid) filter (where w.is_research) as items_ref,
          sum(coalesce(c.c_self, 0))::bigint as self_cites,
          stddev_samp(coalesce(c.c, 0)) filter (where w.is_research) as sd
        from _w w left join _c c on c.y = w.y and c.pmid = w.pmid left join _r r on r.pmid = w.pmid
        group by 1, 2 having count(*) filter (where w.is_research) > 0 order by year, journal""").df()
    d["impact"] = d.cites_all / d.items_research
    d["impact_ref"] = d.cites_all / d.items_ref.where(d.items_ref > 0)
    d["impact_strict"] = d.cites_research / d.items_research
    d["se_strict"] = d.pop("sd").astype(float) / np.sqrt(d.items_research)
    return d.sort_values(["year", "journal"], ignore_index=True)


def shrink(d):
    """Empirical Bayes on the log scale for one year. d has items, mean_log and ss (sum of squares inside the journal)."""
    two, ten = d["items"] >= 2, d["items"] >= 10
    if ten.sum() < 2:
        return d.mean_log
    v = d.ss[two].sum() / (d["items"][two] - 1).sum()
    mu, noise = d.mean_log[ten].mean(), v / d["items"]
    t2 = max(0.0, d.mean_log[ten].var(ddof=1) - noise[ten].mean())
    total = t2 + noise
    return ((t2 * d.mean_log + noise * mu) / total.where(total > 0)).fillna(d.mean_log)


def robust_impact(con, papers, edges, years):
    _window(con, papers, edges, years)
    d = con.execute("""
        with i as (select w.journal, w.y as year, coalesce(c.c, 0) as c
                   from _w w left join _c c on c.y = w.y and c.pmid = w.pmid where w.is_research),
        k as (select *, row_number() over (partition by journal, year order by c desc) as rk from i),
        g as (select *, count(*) filter (where c >= rk) over (partition by journal, year) as h from k)
        select journal, year, count(*) as items, any_value(h) as h, avg(least(c, h)) as h_capped, avg(ln(1 + c)) as mean_log,
               coalesce(var_samp(ln(1 + c)), 0) * (count(*) - 1) as ss
        from g group by 1, 2 order by year, journal""").df()
    d["log_impact"] = np.expm1(d.mean_log)
    s = pd.concat([shrink(g) for _, g in d.groupby("year")]) if len(d) else d.mean_log
    d["log_shrunk"] = np.expm1(s)
    return d.drop(columns="ss").sort_values(["year", "journal"], ignore_index=True)


def standard_h(c, m):
    """Expected h-index of m papers drawn at random without replacement from the citation counts c."""
    n = len(c)
    if n < m:
        return np.nan
    h = np.arange(1, m + 1)
    k = n - np.searchsorted(np.sort(c), h, side="left")
    return hypergeom.sf(h - 1, n, k, m).sum()


def spread(con, papers, edges, years, m=50):
    _window(con, papers, edges, years)
    i = con.execute("""select w.journal, w.y as year, coalesce(c.c, 0)::int as c from _w w left join _c c on c.y = w.y and c.pmid = w.pmid
        where w.is_research order by year, w.journal, c desc""").df()
    rows = []
    for (year, journal), c in i.groupby(["year", "journal"], sort=True).c:
        c = c.to_numpy()
        total = c.sum()
        rows.append((journal, year, np.median(c), (c == 0).mean(), np.sort(c)[-2:].sum() / total if total else np.nan, standard_h(c, m)))
    return pd.DataFrame(rows, columns=["journal", "year", "median_cites", "uncited_share", "top2_share", "h_standard"])


def march_pagerank(n_papers, citing, cited, count, damping=0.85, cut=0.01, tol=1e-9, rounds=1000):
    n_papers, citing, cited = np.asarray(n_papers, float), np.asarray(citing), np.asarray(cited)
    n = len(n_papers)
    w = np.asarray(count, float) / n_papers[citing]
    k = w > cut
    m = sp.csr_matrix((w[k], (cited[k], citing[k])), shape=(n, n))
    out = np.asarray(m.sum(axis=0)).ravel()
    inv = np.divide(1.0, out, out=np.zeros(n), where=out > 0)
    r = np.full(n, 1 - damping)
    for _ in range(rounds):
        new = (1 - damping) + damping * (m @ (r * inv))
        done = np.abs(new - r).max() < tol
        r = new
        if done:
            break
    return r


def article_influence(items, citing, cited, count, damping=0.85, tol=1e-12, rounds=2000):
    items, citing, cited, count = np.asarray(items, float), np.asarray(citing), np.asarray(cited), np.asarray(count, float)
    n, k = len(items), citing != cited
    a = items / items.sum()
    h = sp.csr_matrix((count[k], (cited[k], citing[k])), shape=(n, n))
    out = np.asarray(h.sum(axis=0)).ravel()
    inv, dangling = np.divide(1.0, out, out=np.zeros(n), where=out > 0), out == 0
    pi = a.copy()
    for _ in range(rounds):
        new = damping * (h @ (pi * inv) + a * pi[dangling].sum()) + (1 - damping) * a
        new /= new.sum()
        done = np.abs(new - pi).max() < tol
        pi = new
        if done:
            break
    ef = h @ (pi * inv)
    if ef.sum() > 0:
        ef = ef / ef.sum()
    return np.divide(ef, a, out=np.full(n, np.nan), where=a > 0)

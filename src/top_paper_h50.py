"""H17: how far do the one or two most cited papers move h50? 2024, journals with 50 to 199 items, and CA."""
import pathlib
import duckdb
import numpy as np
import pandas as pd
from impact import standard_h

D = pathlib.Path(__file__).resolve().parent.parent / "data"


def main():
    con = duckdb.connect()
    con.execute("set threads=8; set memory_limit='30GB'")
    c = con.execute(f"""with i as (select pmid, journal from '{D}/papers2.parquet' where is_research and year in (2022, 2023) and journal is not null
          and not regexp_matches(coalesce(title, ''), '^[\\s"''\\[]*retracted', 'i')),
        k as (select e.cited pmid, count(*) c from '{D}/edges.parquet' e join '{D}/papers2.parquet' p on p.pmid = e.citing where p.year = 2024
          and not regexp_matches(coalesce(p.title, ''), '^[\\s"''\\[]*retracted', 'i') group by 1)
        select journal, coalesce(c, 0) c from i left join k using (pmid) order by journal, c desc""").df()
    rows = []
    for j, g in c.groupby("journal", sort=False):
        x = g.c.to_numpy()
        if not (52 <= len(x) < 200) or x.sum() == 0:
            continue
        rows.append((j, len(x), x.mean(), x[1:].mean(), x[2:].mean(), standard_h(x, 50), standard_h(x[1:], 50), standard_h(x[2:], 50)))
    r = pd.DataFrame(rows, columns="journal items mean mean_1 mean_2 h50 h50_1 h50_2".split())
    fall = pd.DataFrame({f"{s}, without top {k}": 1 - r[f"{s}_{k}"] / r[s] for s in ("mean", "h50") for k in (1, 2)})
    print(len(r), "journals")
    print(fall.quantile([.5, .95, .99, 1]).round(3).to_string())
    print(r[r.journal == "CA Cancer J Clin"].round(2).to_string(index=False))
    fall.quantile([.5, .95, .99, 1]).round(4).to_csv(D.parent / "results" / "top_paper_h50.csv")


if __name__ == "__main__":
    main()

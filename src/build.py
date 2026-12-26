"""Compute the measures for each year from the iCite snapshot and save them in data/measures.parquet."""
import pathlib
import sys
import duckdb
from impact import robust_impact, spread, two_year_impact

D = pathlib.Path(__file__).resolve().parent.parent / "data"


def main(first=2015, last=2024, papers="papers2.parquet", out="measures.parquet"):
    con = duckdb.connect()
    con.execute("set threads=10; set memory_limit='40GB'; set preserve_insertion_order=false")
    years = list(range(first, last + 1))
    p, e = str(D / papers), str(D / "edges.parquet")
    a = two_year_impact(con, p, e, years)
    b = robust_impact(con, p, e, years)
    d = a.merge(b, on=["journal", "year"], how="outer", validate="one_to_one", indicator=True)
    assert (d._merge == "both").all() and (d["items"] == d.items_research).all()
    d = d.drop(columns="_merge").merge(spread(con, p, e, years), on=["journal", "year"], validate="one_to_one")
    assert len(d) == len(a)
    d.drop(columns=["items"]).to_parquet(D / out, index=False)
    print(d.groupby("year").agg(journals=("journal", "size"), items=("items_research", "sum"), cites=("cites_all", "sum")))


if __name__ == "__main__":
    main(*(int(a) if a.isdigit() else a for a in sys.argv[1:]))

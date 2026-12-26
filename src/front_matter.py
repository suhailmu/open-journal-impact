"""H8: items that cite nothing do not count, in journals and years where at least half of the items cite something."""
import pathlib
import duckdb

D = pathlib.Path(__file__).resolve().parent.parent / "data"


def main():
    c = duckdb.connect()
    c.execute("set threads=8; set memory_limit='30GB'; set preserve_insertion_order=false")
    c.execute(f"create table p as select * from '{D}/papers2.parquet'")
    c.execute(f"""create table r as select distinct citing as pmid from '{D}/edges.parquet'
        where cited in (select pmid from p) and citing in (select pmid from p where is_research and year >= 2012)""")
    c.execute("""create table s as select journal, year, avg((r.pmid is not null)::int) as share
        from p left join r using (pmid) where is_research and year >= 2012 group by 1, 2""")
    c.execute(f"""copy (select p.* replace (p.is_research and not coalesce(s.share >= 0.5 and r.pmid is null, false) as is_research)
        from p left join s using (journal, year) left join r using (pmid)) to '{D}/papers3.parquet' (format parquet, compression zstd)""")
    c.execute(f"""copy (select journal, avg((r.pmid is not null)::int) as refs_share from p left join r using (pmid)
        where is_research and year in (2022, 2023) group by 1) to '{D}/refs_share.parquet' (format parquet)""")
    print(c.execute(f"""select sum(a.is_research::int), sum(b.is_research::int) from p a join '{D}/papers3.parquet' b using (pmid)
        where a.year in (2022, 2023)""").fetchone())
    print(c.execute("select count(*), avg((share >= .5)::int) from s where year = 2023").fetchone())


if __name__ == "__main__":
    main()

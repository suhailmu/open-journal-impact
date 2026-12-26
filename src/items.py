"""H14: an item counts only if it has an abstract in PubMed or at least 10 references in the data. Writes data/papers4.parquet."""
import pathlib
import duckdb

D = pathlib.Path(__file__).resolve().parent.parent / "data"
MIN_REFS = 10


def main(raw="pubtypes_raw.parquet"):
    c = duckdb.connect()
    c.execute("set threads=10; set memory_limit='40GB'; set preserve_insertion_order=false")
    c.execute(f"create table a as select pmid, arg_max(abstract, file) as abstract from '{D}/{raw}' group by pmid")
    c.execute(f"create table i as select pmid from '{D}/papers2.parquet' where is_research and year >= 2012")
    c.execute(f"create table r as select citing as pmid, count(*) as refs from '{D}/edges.parquet' where citing in (select pmid from i) group by 1")
    # a paper that is not in the PubMed files keeps its flag
    c.execute(f"""copy (select p.* replace (p.is_research and (p.year < 2012 or coalesce(a.abstract, true) or coalesce(r.refs, 0) >= {MIN_REFS}) as is_research),
        a.abstract, r.refs from '{D}/papers2.parquet' p left join a using (pmid) left join r using (pmid)) to '{D}/papers4.parquet' (format parquet, compression zstd)""")
    print(c.execute(f"""select sum(a.is_research::int), sum(b.is_research::int), sum((b.is_research and b.abstract is null)::int)
        from '{D}/papers2.parquet' a join '{D}/papers4.parquet' b using (pmid) where a.year in (2022, 2023)""").fetchone())


if __name__ == "__main__":
    main()

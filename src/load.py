"""Convert the two iCite CSV files to Parquet, and count the links between journals over all years.

Usage: python src/load.py FOLDER   (the folder with icite_metadata.csv and open_citation_collection.csv)
"""
import pathlib
import sys
import duckdb

D = pathlib.Path(__file__).resolve().parent.parent / "data"


def papers(c, folder, out):
    c.execute(f"""copy (
        select pmid::int as pmid, replace(replace(title, chr(13), ' '), chr(10), ' ') as title, try_cast(year as smallint) as year,
               journal, lower(is_research_article) = 'true' as is_research
        from read_csv('{folder}/icite_metadata.csv', header=true, all_varchar=true, quote='"', escape='"', max_line_size=40000000)
        ) to '{out}' (format parquet, compression zstd)""")


def edges(c, folder, out):
    c.execute(f"""copy (select citing::int as citing, referenced::int as cited
        from read_csv('{folder}/open_citation_collection.csv', header=true, columns={{'citing': 'BIGINT', 'referenced': 'BIGINT'}}))
        to '{out}' (format parquet, compression zstd)""")


def journal_links(c, d):
    c.execute(f"""copy (select journal, (row_number() over (order by journal) - 1)::int as jid, count(*) as papers
        from '{d}/papers.parquet' where journal is not null and journal <> '' group by journal) to '{d}/journals.parquet' (format parquet)""")
    c.execute(f"create or replace temp table p as select pmid, jid from '{d}/papers.parquet' join '{d}/journals.parquet' using (journal)")
    c.execute(f"""copy (select a.jid as citing, b.jid as cited, count(*)::int as n from '{d}/edges.parquet' e
        join p a on a.pmid = e.citing join p b on b.pmid = e.cited group by 1, 2) to '{d}/journal_edges_all.parquet' (format parquet)""")


if __name__ == "__main__":
    con = duckdb.connect()
    con.execute("set threads=10; set memory_limit='40GB'; set preserve_insertion_order=false")
    D.mkdir(exist_ok=True)
    papers(con, sys.argv[1], D / "papers.parquet")
    edges(con, sys.argv[1], D / "edges.parquet")
    journal_links(con, D)

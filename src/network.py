"""The March 2026 PageRank and the influence per article (papers of 2019-2023, citations in 2024). Writes data/network.parquet."""
import pathlib
import duckdb
import numpy as np
from impact import article_influence, march_pagerank

D = pathlib.Path(__file__).resolve().parent.parent / "data"
Y = 2024


def main():
    c = duckdb.connect()
    c.execute("set threads=10; set memory_limit='40GB'; set preserve_insertion_order=false")
    j = c.execute(f"select journal, jid, papers from '{D}/journals.parquet' order by jid").df()
    e = c.execute(f"select * from '{D}/journal_edges_all.parquet'").df()
    j["march_pagerank"] = march_pagerank(j.papers, e.citing, e.cited, e.n)
    c.execute(f"create table p as select pmid, year, jid, is_research from '{D}/papers2.parquet' join '{D}/journals.parquet' using (journal)")
    items = c.execute(f"select jid, count(*) n from p where is_research and year between {Y - 5} and {Y - 1} group by 1").df()
    j["items_5y"] = j.jid.map(items.set_index("jid").n).fillna(0).astype(int)
    w = c.execute(f"""select a.jid citing, b.jid cited, count(*) n from '{D}/edges.parquet' e
        join (select * from p where year = {Y}) a on a.pmid = e.citing
        join (select * from p where year between {Y - 5} and {Y - 1}) b on b.pmid = e.cited group by 1, 2""").df()
    j["influence_5y"] = article_influence(np.asarray(j.items_5y), w.citing, w.cited, w.n)
    j.drop(columns="jid").to_parquet(D / "network.parquet", index=False)


if __name__ == "__main__":
    main()

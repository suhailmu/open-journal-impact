"""Make the project's src-layout importable without installing it."""

import sys
from pathlib import Path

import duckdb
import pytest


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@pytest.fixture
def snapshot(tmp_path):
    """Write tiny, explicit-schema Parquet inputs using DuckDB."""
    with duckdb.connect(":memory:", config={"threads": 1}) as con:

        def write(paper_rows, edge_rows):
            con.execute(
                "CREATE TABLE paper_fixture ("
                "pmid INTEGER, title VARCHAR, year SMALLINT, "
                "journal VARCHAR, is_research BOOLEAN)"
            )
            con.execute("CREATE TABLE edge_fixture (citing INTEGER, cited INTEGER)")
            if paper_rows:
                con.executemany(
                    "INSERT INTO paper_fixture VALUES (?, ?, ?, ?, ?)", paper_rows
                )
            if edge_rows:
                con.executemany("INSERT INTO edge_fixture VALUES (?, ?)", edge_rows)
            papers = tmp_path / "papers.parquet"
            edges = tmp_path / "edges.parquet"
            con.table("paper_fixture").write_parquet(str(papers))
            con.table("edge_fixture").write_parquet(str(edges))
            return con, str(papers), str(edges)

        yield write

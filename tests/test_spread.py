"""Hand-worked examples for section 5 of SPEC.md."""
import itertools

import duckdb
import numpy as np
import pandas as pd
import pytest

from impact import spread, standard_h


def h_index(c):
    return max(h for h in range(len(c) + 1) if sum(x >= h for x in c) >= h)


@pytest.mark.parametrize("m", [1, 2, 3, 5])
@pytest.mark.parametrize("c", [[1000, 3, 2, 1, 0], [5, 5, 5, 5, 5], [0, 0, 0, 0, 0], [9, 0, 4, 4, 1, 2]])
def test_standard_h_is_the_mean_over_all_samples(c, m):
    every = [h_index(s) for s in itertools.combinations(c, m)]
    assert standard_h(np.array(c), m) == pytest.approx(np.mean(every))


def test_standard_h_same_papers_twice_gives_the_same_score():
    assert standard_h(np.full(50, 100), 50) == pytest.approx(50)
    assert standard_h(np.full(100, 100), 50) == pytest.approx(50)


def test_standard_h_needs_enough_papers():
    assert np.isnan(standard_h(np.array([1, 2, 3]), 4))


def test_spread(tmp_path):
    items = {1: 10, 2: 6, 3: 2, 4: 0, 5: 0}  # citations of the items of journal A in 2024
    rows = [(p, "x", 2023, "A", True) for p in items] + [(6, "x", 2022, "A", False), (7, "x", 2022, "B", True)]
    citing = range(100, 110)
    rows += [(p, "x", 2024, "C", True) for p in citing]
    links = [(citing[k], p) for p, n in items.items() for k in range(n)] + [(100, 6)]
    pd.DataFrame(rows, columns=["pmid", "title", "year", "journal", "is_research"]).to_parquet(tmp_path / "p.parquet")
    pd.DataFrame(links, columns=["citing", "cited"]).to_parquet(tmp_path / "e.parquet")
    d = spread(duckdb.connect(), str(tmp_path / "p.parquet"), str(tmp_path / "e.parquet"), [2024], m=2).set_index("journal")
    a = d.loc["A"]
    assert (a.median_cites, a.uncited_share) == (2, pytest.approx(0.4))
    assert a.top2_share == pytest.approx(16 / 18)
    assert a.h_standard == pytest.approx(standard_h(np.array([10, 6, 2, 0, 0]), 2))
    assert d.loc["B", "uncited_share"] == 1 and np.isnan(d.loc["B", "top2_share"]) and np.isnan(d.loc["B", "h_standard"])

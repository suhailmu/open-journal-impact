"""Contract tests using tiny synthetic snapshots and independent expectations.

SPEC.md leaves these cases unresolved, so they are not assigned expectations:
* Article influence with no non-self links, or with sum(items) == 0.
* The weighted-mean claim needs zero-item journals to receive no link weight;
  otherwise their NaNs hide some of ef's mass. Zero-item fixtures respect this.

All citation expectations are hand-counted below. Graph oracles solve tiny
dense linear systems, independently of the iterative algorithms under test.
"""

import math

import numpy as np
import pandas as pd
import pytest
from pandas.api.types import is_integer_dtype

COUNT_COLUMNS = (
    "cites_all",
    "cites_research",
    "items_research",
    "items_ref",
    "self_cites",
)
FLOAT_COLUMNS = ("impact", "impact_ref", "impact_strict", "se_strict")
IMPACT_COLUMNS = ("journal", "year", *COUNT_COLUMNS, *FLOAT_COLUMNS)

# With at most six nodes, a maximum per-round change of 1e-9 bounds the
# one-norm fixed-point error by 6 * 1e-9 / (1 - .85). Column normalization
# contracts the one-norm, not necessarily the maximum norm.
MARCH_ATOL = 4e-8
INFLUENCE_ATOL = 1e-10


@pytest.fixture(scope="session")
def two_year_impact():
    # Defer imports so all cases can be collected before impact exists.
    from impact import two_year_impact

    return two_year_impact


@pytest.fixture(scope="session")
def march_pagerank():
    from impact import march_pagerank

    return march_pagerank


@pytest.fixture(scope="session")
def article_influence():
    from impact import article_influence

    return article_influence


def expected_row(journal, year, per_item, *, cites_all, items_ref=0, self_cites=0):
    """Turn an explicitly hand-counted research-item vector into one row."""
    n = len(per_item)
    cites_research = sum(per_item)
    mean = cites_research / n
    se = (
        math.sqrt(sum((value - mean) ** 2 for value in per_item) / (n * (n - 1)))
        if n > 1
        else math.nan
    )
    return {
        "journal": journal,
        "year": year,
        "cites_all": cites_all,
        "cites_research": cites_research,
        "items_research": n,
        "items_ref": items_ref,
        "self_cites": self_cites,
        "impact": cites_all / n,
        "impact_ref": cites_all / items_ref if items_ref else math.nan,
        "impact_strict": mean,
        "se_strict": se,
    }


def assert_impact_rows(actual, expected):
    assert isinstance(actual, pd.DataFrame)
    assert set(actual.columns) == set(IMPACT_COLUMNS)
    actual = actual.reset_index(drop=True)
    assert len(actual) == len(expected)
    # Compare in returned order: sorting the actual data would mask a defect.
    assert list(actual[["year", "journal"]].itertuples(index=False, name=None)) == [
        (row["year"], row["journal"]) for row in expected
    ]
    for column in COUNT_COLUMNS:
        if expected:
            assert is_integer_dtype(actual[column].dtype), column
        assert actual[column].tolist() == [row[column] for row in expected], column
    for column in FLOAT_COLUMNS:
        np.testing.assert_allclose(
            actual[column].to_numpy(dtype=float, na_value=np.nan),
            [row[column] for row in expected],
            rtol=1e-12,
            atol=1e-12,
            equal_nan=True,
            err_msg=column,
        )


def test_two_year_impact_window_edges_and_exact_citing_year(two_year_impact, snapshot):
    papers = [
        (1, "Y minus one", 2023, "Window", True),
        (2, "Y minus two", 2022, "Window", True),
        (3, "Same year is outside", 2024, "Window", True),
        (4, "Y minus three is outside", 2021, "Window", True),
        (10, "Eligible citing paper", 2024, "Source", False),
        (11, "Earlier citing paper", 2023, "Source", False),
        (12, "Later citing paper", 2025, "Source", False),
        (13, "Two years earlier", 2022, "Source", False),
        (14, "Three years earlier", 2021, "Source", False),
    ]
    links = [(10, target) for target in (1, 2, 3, 4)]
    links += [(source, target) for source in (11, 12, 13, 14) for target in (1, 2)]
    con, papers_path, edges_path = snapshot(papers, links)

    actual = two_year_impact(con, papers_path, edges_path, [2024])

    # Only 10 -> 1 and 10 -> 2 count; neither research item has references.
    assert_impact_rows(actual, [expected_row("Window", 2024, [1, 1], cites_all=2)])


def test_two_year_impact_nonresearch_numerator_references_and_self_cites(two_year_impact, snapshot):
    papers = [
        (1, "Research one", 2023, "A", True),
        (2, "Research two, uncited", 2022, "A", True),
        (3, "Editorial", 2023, "A", False),
        (4, "Letter", 2022, "A", False),
        (5, "No research items in this journal", 2023, "B", False),
        (10, "External nonresearch source", 2024, "B", False),
        (11, "Internal nonresearch source", 2024, "A", False),
    ]
    links = [(10, 1), (10, 3), (10, 4), (10, 5), (11, 3), (1, 2), (1, 3)]
    con, papers_path, edges_path = snapshot(papers, links)

    actual = two_year_impact(con, papers_path, edges_path, [2024])

    # Four A citations, only one to research; 11 -> 3 is a self-citation.
    # Item 1 has two references but contributes exactly one to items_ref.
    assert_impact_rows(
        actual,
        [expected_row("A", 2024, [1, 0], cites_all=4, items_ref=1, self_cites=1)],
    )


def test_two_year_impact_items_ref_uses_only_valid_nonretracted_links(two_year_impact, snapshot):
    papers = [(i, f"Item {i}", 2023, "A", True) for i in range(1, 6)]
    papers += [
        (10, "Valid old reference", 2020, "Old", True),
        (11, "RETRACTED reference", 2020, "Old", True),
        (12, "Another valid old reference", 2020, "Old", True),
    ]
    links = [(1, 10), (1, 12), (2, 999), (3, 11), (999, 4), (5, 10)]
    con, papers_path, edges_path = snapshot(papers, links)

    actual = two_year_impact(con, papers_path, edges_path, [2024])

    # Items 1 and 5 have valid references. Missing/retracted endpoints are
    # ignored everywhere, including when deciding whether an item has refs.
    assert_impact_rows(
        actual, [expected_row("A", 2024, [0, 0, 0, 0, 0], cites_all=0, items_ref=2)]
    )


@pytest.mark.parametrize(
    "title",
    [
        "RETRACTED: withdrawn",
        "retracted: withdrawn",
        "ReTrAcTeD: withdrawn",
        '  "RETRACTED: withdrawn',
        "  'retracted: withdrawn",
        "  ' \"  ReTrAcTeD: withdrawn",
    ],
    ids=["upper", "lower", "mixed", "double-quote", "single-quote", "quotes-spaces"],
)
def test_two_year_impact_retractions_excluded_in_every_role(two_year_impact, snapshot, title):
    papers = [
        (1, "Ordinary research", 2023, "A", True),
        (2, title, 2022, "A", True),
        (3, title, 2023, "A", False),
        (4, "Discussion of RETRACTED papers", 2022, "A", True),
        (10, title, 2024, "Source", False),
        (11, "Ordinary source", 2024, "Source", False),
        (12, title, 2024, "A", False),
        (20, title, 2023, "RetractedOnly", True),
    ]
    links = [
        (11, 1), (11, 2), (11, 3), (11, 4), (11, 20),
        (10, 1), (10, 4), (12, 1), (1, 2), (4, 2), (2, 4),
    ]
    con, papers_path, edges_path = snapshot(papers, links)

    actual = two_year_impact(con, papers_path, edges_path, [2024])

    # Only ordinary source 11 cites surviving items 1 and 4. An occurrence
    # of RETRACTED in the middle of a title does not retract item 4.
    assert_impact_rows(actual, [expected_row("A", 2024, [1, 1], cites_all=2)])


def test_two_year_impact_ignores_links_with_missing_pmids(two_year_impact, snapshot):
    papers = [
        (1, "Research", 2023, "A", True),
        (2, "Uncited research", 2022, "A", True),
        (10, "Source", 2024, "Source", False),
    ]
    links = [(10, 1), (999, 1), (999, 2), (10, 999), (1, 999)]
    con, papers_path, edges_path = snapshot(papers, links)

    actual = two_year_impact(con, papers_path, edges_path, [2024])

    assert_impact_rows(actual, [expected_row("A", 2024, [1, 0], cites_all=1)])


def test_two_year_impact_null_years_and_null_journal_citing_papers(two_year_impact, snapshot):
    papers = [
        (1, "Research one", 2023, "A", True),
        (2, "Research two", 2022, "A", True),
        (3, "Unknown item year", None, "A", True),
        (4, "Unknown item journal", 2023, None, True),
        (5, "Unknown item year and journal", None, None, True),
        (10, "Unknown citing journal", 2024, None, False),
        (11, "Unknown citing year", None, "A", False),
        (12, "Unknown citing year and journal", None, None, False),
        (20, "Known source", 2024, "Source", False),
    ]
    links = [(10, 1), (20, 2), (20, 3), (20, 4), (20, 5), (11, 1), (12, 2)]
    con, papers_path, edges_path = snapshot(papers, links)

    actual = two_year_impact(con, papers_path, edges_path, [2024])

    # The numerator requires a known citing year, not a known citing journal:
    # 10 -> 1 and 20 -> 2 count for A, and neither is a self-citation.
    # NULL journals have no output row, as clarified by the user.
    assert_impact_rows(actual, [expected_row("A", 2024, [1, 1], cites_all=2)])


def test_two_year_impact_sample_se_includes_zeros_and_single_items_are_nan(two_year_impact, snapshot):
    papers = [(i, f"Item {i}", 2023, "Multi", True) for i in range(1, 5)]
    papers += [
        (5, "Uncited singleton", 2023, "SingleZero", True),
        (6, "Cited singleton", 2022, "SingleCited", True),
    ]
    papers += [(i, f"Source {i}", 2024, "Source", False) for i in range(10, 14)]
    links = [(i, 1) for i in range(10, 14)]
    links += [(10, 2), (11, 2), (10, 3), (10, 6), (11, 6)]
    con, papers_path, edges_path = snapshot(papers, links)

    actual = two_year_impact(con, papers_path, edges_path, [2024])

    # Multi has counts [4, 2, 1, 0], mean 7/4 and SE sqrt(35/48).
    assert_impact_rows(
        actual,
        [
            expected_row("Multi", 2024, [4, 2, 1, 0], cites_all=7),
            expected_row("SingleCited", 2024, [2], cites_all=2),
            expected_row("SingleZero", 2024, [0], cites_all=0),
        ],
    )


def test_two_year_impact_multiple_years_sorted_by_year_then_journal(two_year_impact, snapshot):
    papers = [
        (1, "Zulu 2020", 2020, "Zulu", True),
        (2, "Zulu 2021", 2021, "Zulu", True),
        (3, "Zulu 2022", 2022, "Zulu", True),
        (4, "Zulu 2023", 2023, "Zulu", True),
        (5, "Alpha 2020", 2020, "Alpha", True),
        (6, "Alpha 2021", 2021, "Alpha", True),
        (7, "Alpha 2022", 2022, "Alpha", True),
        (8, "Alpha 2023", 2023, "Alpha", True),
        (10, "Source 2022", 2022, "Source", False),
        (11, "Source 2023", 2023, "Source", False),
        (12, "Source 2024", 2024, "Source", False),
    ]
    links = [(10, 1), (10, 2), (10, 5)]
    links += [(11, 2), (11, 3), (11, 6), (11, 7)]
    links += [(12, 3), (12, 4), (12, 8)]
    con, papers_path, edges_path = snapshot(papers, links)

    actual = two_year_impact(con, papers_path, edges_path, [2024, 2022, 2023])

    assert_impact_rows(
        actual,
        [
            expected_row("Alpha", 2022, [1, 0], cites_all=1),
            expected_row("Zulu", 2022, [1, 1], cites_all=2),
            expected_row("Alpha", 2023, [1, 1], cites_all=2),
            expected_row("Zulu", 2023, [1, 1], cites_all=2),
            expected_row("Alpha", 2024, [0, 1], cites_all=1),
            expected_row("Zulu", 2024, [1, 1], cites_all=2),
        ],
    )


def test_two_year_impact_empty_edges_keep_uncited_research_items(two_year_impact, snapshot):
    con, papers_path, edges_path = snapshot(
        [(1, "First", 2023, "A", True), (2, "Second", 2022, "A", True)], []
    )

    actual = two_year_impact(con, papers_path, edges_path, [2024])

    assert_impact_rows(actual, [expected_row("A", 2024, [0, 0], cites_all=0)])


def test_two_year_impact_no_eligible_research_items_returns_empty_frame(two_year_impact, snapshot):
    papers = [
        (1, "Editorial", 2023, "A", False),
        (2, "Too old", 2021, "A", True),
        (3, "Too new", 2024, "A", True),
        (10, "Source", 2024, "Source", False),
    ]
    con, papers_path, edges_path = snapshot(papers, [(10, 1), (10, 2), (10, 3)])

    actual = two_year_impact(con, papers_path, edges_path, [2024])

    assert_impact_rows(actual, [])


def assert_scores(actual, expected, *, atol):
    assert isinstance(actual, np.ndarray)
    assert actual.shape == (len(expected),)
    assert np.issubdtype(actual.dtype, np.floating)
    np.testing.assert_allclose(actual, expected, rtol=0, atol=atol, equal_nan=True)


def dense_march_solution(n_papers, citing, cited, count):
    """Exact fixed point; rows receive, columns send. No power iteration."""
    n = len(n_papers)
    transition = np.zeros((n, n), dtype=float)
    for source, target, links in zip(citing, cited, count):
        weight = float(links) / n_papers[source]
        if weight > 0.01:
            transition[target, source] += weight
    for source in range(n):
        outgoing = sum(transition[:, source])
        if outgoing:
            transition[:, source] /= outgoing
    return np.linalg.solve(np.eye(n) - 0.85 * transition, np.full(n, 0.15))


def dense_influence_solution(items, citing, cited, count):
    """Solve stationarity algebraically, then use the unfilled link matrix."""
    n = len(items)
    a = np.asarray(items, dtype=float) / sum(items)
    links = np.zeros((n, n), dtype=float)
    for source, target, value in zip(citing, cited, count):
        if source != target:
            links[target, source] += value
    filled = np.zeros_like(links)
    for source in range(n):
        outgoing = sum(links[:, source])
        if outgoing:
            links[:, source] /= outgoing
            filled[:, source] = links[:, source]
        else:
            filled[:, source] = a
    pi = np.linalg.solve(np.eye(n) - 0.85 * filled, 0.15 * a)
    ef = links @ pi
    ef /= sum(ef)
    answer = np.full(n, np.nan)
    np.divide(ef, a, out=answer, where=a > 0)
    return answer


def random_small_graph(seed):
    """Six nodes, a forced dangling source, self-link and exact .01 weight."""
    rng = np.random.default_rng(seed)
    n_papers = rng.integers(20, 301, size=6)
    n_papers[0] = 100
    items = rng.integers(1, 16, size=6)
    by_source = rng.integers(0, 8, size=(6, 6))
    by_source[rng.random((6, 6)) < 0.55] = 0
    by_source[5, :] = 0
    by_source[0, 0] = 5
    by_source[0, 1] = 1
    by_source[0, 2] = 2
    by_source[1, 0] = 3
    citing, cited = np.nonzero(by_source)
    return n_papers, items, citing, cited, by_source[citing, cited]


def test_march_pagerank_strict_threshold_and_citing_journal_denominator(march_pagerank):
    n_papers = np.array([100, 1, 1000, 10])
    citing = np.array([0, 0, 0, 2])
    cited = np.array([1, 2, 3, 1])
    count = np.array([1, 2, 3, 9])

    actual = march_pagerank(n_papers, citing, cited, count)

    # 0 -> 1 has weight EXACTLY .01; 2 -> 1 has .009. Both are excluded.
    # Node 0 splits its .15 score 2:3 between nodes 2 and 3. All are sinks
    # except node 0. Different destination sizes catch using the wrong divisor.
    assert_scores(actual, [0.15, 0.15, 0.201, 0.2265], atol=MARCH_ATOL)


def test_march_pagerank_keeps_self_citations(march_pagerank):
    actual = march_pagerank(
        np.array([20, 10]), np.array([0]), np.array([0]), np.array([1])
    )

    # s0 = .15 + .85*s0 = 1; the disconnected dangling journal stays at .15.
    assert_scores(actual, [1.0, 0.15], atol=MARCH_ATOL)


def test_march_pagerank_dangling_journals_pass_on_nothing(march_pagerank):
    actual = march_pagerank(
        np.array([1, 1, 1]), np.array([0]), np.array([1]), np.array([1])
    )

    assert_scores(actual, [0.15, 0.15 + 0.85 * 0.15, 0.15], atol=MARCH_ATOL)


def test_march_pagerank_empty_graph_is_the_baseline(march_pagerank):
    empty = np.array([], dtype=np.int64)

    actual = march_pagerank(np.array([3, 7, 2]), empty, empty, empty)

    assert_scores(actual, [0.15, 0.15, 0.15], atol=MARCH_ATOL)


def test_march_pagerank_cycle_has_unit_scores_not_unit_sum(march_pagerank):
    actual = march_pagerank(
        np.array([1, 1, 1]),
        np.array([0, 1, 2]),
        np.array([1, 2, 0]),
        np.array([1, 1, 1]),
    )

    assert_scores(actual, [1.0, 1.0, 1.0], atol=MARCH_ATOL)


@pytest.mark.parametrize("seed", [7, 37, 2026])
def test_march_pagerank_random_small_graph_matches_dense_solution(march_pagerank, seed):
    n_papers, _, citing, cited, count = random_small_graph(seed)
    expected = dense_march_solution(n_papers, citing, cited, count)

    actual = march_pagerank(n_papers, citing, cited, count)

    assert_scores(actual, expected, atol=MARCH_ATOL)


@pytest.mark.parametrize("with_self_links", [False, True], ids=["cross-only", "self-heavy"])
def test_article_influence_ignores_self_citations_and_has_weighted_mean_one(
    article_influence, with_self_links
):
    items = np.array([1, 3])
    citing, cited, count = [0, 1], [1, 0], [2, 11]
    if with_self_links:
        citing += [0, 1]
        cited += [0, 1]
        count += [1000, 100000]

    actual = article_influence(items, np.array(citing), np.array(cited), np.array(count))

    # a = (1/4, 3/4), pi = (71/148, 77/148), ef = pi reversed.
    assert_scores(actual, [77 / 37, 71 / 111], atol=INFLUENCE_ATOL)
    assert np.dot(items / items.sum(), actual) == pytest.approx(1.0, abs=1e-12)


def test_article_influence_fills_dangling_columns_only_for_stationarity(article_influence):
    items = np.array([1, 3, 2])

    actual = article_influence(
        items, np.array([0, 1]), np.array([1, 0]), np.array([2, 11])
    )

    # Node 2 is dangling; unequal item counts distinguish filling with a from
    # filling uniformly. Unfilled H gives ef = (77/148, 71/148, 0).
    assert_scores(actual, [231 / 74, 71 / 74, 0.0], atol=INFLUENCE_ATOL)
    assert np.dot(items / items.sum(), actual) == pytest.approx(1.0, abs=1e-12)


def test_article_influence_zero_items_get_nan(article_influence):
    items = np.array([1, 3, 0])

    actual = article_influence(
        items, np.array([0, 1, 2]), np.array([1, 0, 0]), np.array([2, 11, 7])
    )

    # A journal can cite this year's window while having no window items.
    # Node 2 receives no links, so pi[2] = 0 and the other scores are unchanged.
    assert_scores(actual, [77 / 37, 71 / 111, np.nan], atol=INFLUENCE_ATOL)
    assert np.dot(items[:2] / items.sum(), actual[:2]) == pytest.approx(1.0, abs=1e-12)


def test_article_influence_single_link_normalizes_received_weight(article_influence):
    items = np.array([1, 2, 3])

    actual = article_influence(
        items, np.array([0]), np.array([1]), np.array([7])
    )

    # All non-teleport link weight goes to journal 1: ef = (0, 1, 0).
    assert_scores(actual, [0.0, 3.0, 0.0], atol=INFLUENCE_ATOL)
    assert np.dot(items / items.sum(), actual) == pytest.approx(1.0, abs=1e-12)


def test_article_influence_does_not_apply_the_march_weight_threshold(article_influence):
    actual = article_influence(
        np.array([100, 100]), np.array([0, 1]), np.array([1, 0]), np.array([1, 1])
    )

    assert_scores(actual, [1.0, 1.0], atol=INFLUENCE_ATOL)


@pytest.mark.parametrize("seed", [7, 37, 2026])
def test_article_influence_random_small_graph_matches_dense_solution(article_influence, seed):
    _, items, citing, cited, count = random_small_graph(seed)
    expected = dense_influence_solution(items, citing, cited, count)

    actual = article_influence(items, citing, cited, count)

    assert_scores(actual, expected, atol=INFLUENCE_ATOL)
    assert np.dot(items / items.sum(), actual) == pytest.approx(1.0, abs=1e-12)

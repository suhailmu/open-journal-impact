"""Independent, tiny examples for section 4 of SPEC.md.

Expected per-item counts are specified explicitly, h is enumerated directly,
and shrinkage uses scalar arithmetic over those counts, never impact's output.
NULL journals produce no rows; publication filters are outside these functions.
"""

import math

import numpy as np
import pandas as pd
import pytest
from pandas.api.types import is_integer_dtype


@pytest.fixture(scope="session")
def robust_impact():
    from impact import robust_impact

    return robust_impact


def capped(counts):
    h = max(h for h in range(len(counts) + 1) if sum(c >= h for c in counts) >= h)
    return sum(min(c, h) for c in counts) / len(counts)


def expected_rows(year, counts_by_journal):
    """Tiny scalar oracle; the supplied citation counts are hand-worked."""
    logs = {
        journal: [math.log1p(c) for c in counts]
        for journal, counts in counts_by_journal.items()
    }
    means = {journal: math.fsum(values) / len(values) for journal, values in logs.items()}
    anchors = [journal for journal, values in logs.items() if len(values) >= 10]
    mu = v = t2 = None
    if len(anchors) >= 2:
        degrees = sum(len(values) - 1 for values in logs.values() if len(values) >= 2)
        v = math.fsum(
            (value - means[journal]) ** 2
            for journal, values in logs.items()
            if len(values) >= 2
            for value in values
        ) / degrees
        mu = math.fsum(means[journal] for journal in anchors) / len(anchors)
        between = math.fsum((means[journal] - mu) ** 2 for journal in anchors)
        between /= len(anchors) - 1
        noise = math.fsum(v / len(logs[journal]) for journal in anchors) / len(anchors)
        t2 = max(0.0, between - noise)

    result = []
    for journal, counts in sorted(counts_by_journal.items()):
        n = len(counts)
        mean = means[journal]
        s = mean
        if len(anchors) >= 2 and t2 + v / n > 0:
            s = (t2 * mean + (v / n) * mu) / (t2 + v / n)
        result.append({
            "journal": journal,
            "year": year,
            "items": n,
            "h": max(h for h in range(n + 1) if sum(c >= h for c in counts) >= h),
            "h_capped": capped(counts),
            "mean_log": mean,
            "log_impact": math.expm1(mean),
            "log_shrunk": math.expm1(s),
        })
    return result


def assert_rows(actual, expected):
    assert isinstance(actual, pd.DataFrame)
    assert set(actual.columns) == {
        "journal", "year", "items", "h", "h_capped", "mean_log", "log_impact", "log_shrunk"
    }
    assert list(actual[["year", "journal"]].itertuples(index=False, name=None)) == [
        (row["year"], row["journal"]) for row in expected
    ]
    for column in ("items", "h"):
        if expected:
            assert is_integer_dtype(actual[column].dtype), column
        assert actual[column].tolist() == [row[column] for row in expected], column
    for column in ("h_capped", "mean_log", "log_impact", "log_shrunk"):
        np.testing.assert_allclose(
            actual[column].to_numpy(dtype=float, na_value=np.nan),
            [row[column] for row in expected],
            rtol=1e-11,
            atol=1e-12,
            err_msg=column,
        )


def counted_snapshot(snapshot, years):
    """Realize count vectors as distinct citation links, using both window years."""
    papers, edges = [], []
    next_pmid = 1
    for year, journals in years.items():
        targets = []
        for journal, counts in journals.items():
            for offset, count in enumerate(counts):
                pmid = next_pmid
                next_pmid += 1
                papers.append((pmid, f"Item {pmid}", year - 1 - offset % 2, journal, True))
                targets.append((pmid, count))
        sources = list(range(next_pmid, next_pmid + max(c for _, c in targets)))
        next_pmid += len(sources)
        papers.extend((pmid, "Citing editorial", year, "Sources", False) for pmid in sources)
        edges.extend((source, target) for target, count in targets for source in sources[:count])
    return snapshot(papers, edges)


@pytest.mark.parametrize(
    "counts,h",
    [([0], 0), ([0, 0, 0], 0), ([1, 1, 1], 1), ([2, 2, 0, 0], 2),
     ([3, 3, 3, 0, 0], 3), ([9, 9], 2), ([0, 1, 3], 1)],
    ids=["singleton-zero", "all-zero", "ties-one", "ties-two", "ties-three", "item-cap", "log-mean"],
)
def test_robust_items_h_and_log_scores(robust_impact, snapshot, counts, h):
    con, papers, edges = counted_snapshot(snapshot, {2024: {"A": counts}})
    expected = expected_rows(2024, {"A": counts})
    assert expected[0]["h"] == h

    actual = robust_impact(con, papers, edges, [2024])

    assert_rows(actual, expected)
    if counts == [0, 1, 3]:
        # (ln(1) + ln(2) + ln(4)) / 3 = ln(2), so exp(mean) - 1 = 1.
        assert actual.iloc[0]["mean_log"] == pytest.approx(math.log(2))
        assert actual.iloc[0]["log_impact"] == pytest.approx(1.0)


def anchor_counts():
    # Write L = ln(2). Means are L, 3L, 3L, 2L and 5L respectively.
    # The singleton contributes neither to pooled variance nor to the prior.
    # v = (10 + 12 + 180 + 8) L^2 / (9 + 11 + 19 + 1) = 21 L^2 / 4.
    # mu = 7L/3 (unweighted); t2 = 4L^2/3 - 49L^2/120 = 37L^2/40 > 0.
    return {
        "LargeA": [0] * 5 + [3] * 5,
        "LargeB": [3] * 6 + [15] * 6,
        "LargeC": [0] * 10 + [63] * 10,
        "Tiny": [0, 15],
        "Singleton": [31],
    }


def test_robust_shrinkage_uses_unweighted_large_journal_prior_and_all_within_variances(
    robust_impact, snapshot
):
    counts = anchor_counts()
    con, papers, edges = counted_snapshot(snapshot, {2024: counts})

    actual = robust_impact(con, papers, edges, [2024])

    assert_rows(actual, expected_rows(2024, counts))
    # Tiny's mean is 2L. Its shrinkage uses v/2 = 21L^2/8, giving s = 319L/142.
    tiny = actual.set_index("journal").loc["Tiny"]
    assert tiny["log_shrunk"] == pytest.approx(math.expm1(319 * math.log(2) / 142))


@pytest.mark.parametrize("one_anchor", [False, True], ids=["no-large-journals", "one-large-journal"])
def test_robust_fewer_than_two_large_journals_falls_back(robust_impact, snapshot, one_anchor):
    counts = {"Tiny": [15], "Medium": [0, 1, 7, 0, 3, 1, 0, 0, 3]}
    if one_anchor:
        counts["Large"] = [0] * 5 + [3] * 5
    con, papers, edges = counted_snapshot(snapshot, {2024: counts})

    actual = robust_impact(con, papers, edges, [2024])

    assert_rows(actual, expected_rows(2024, counts))
    np.testing.assert_allclose(actual["log_shrunk"], actual["log_impact"], rtol=1e-12)


def test_robust_t2_is_clipped_to_zero_and_positive_v_shrinks_to_mu(robust_impact, snapshot):
    counts = {"A": [0] * 5 + [3] * 5, "B": [0] * 6 + [3] * 6, "Tiny": [15]}
    con, papers, edges = counted_snapshot(snapshot, {2024: counts})

    actual = robust_impact(con, papers, edges, [2024])

    # The large means are both ln(2), but within-journal variance is positive.
    # t2 = 0 and every s = ln(2), including Tiny's original ln(16).
    assert_rows(actual, expected_rows(2024, counts))
    np.testing.assert_allclose(actual["log_shrunk"], 1.0, rtol=1e-12, atol=1e-12)


@pytest.mark.parametrize("different_means", [False, True], ids=["zero-denominator", "zero-v-positive-t2"])
def test_robust_zero_within_variance_preserves_means(robust_impact, snapshot, different_means):
    counts = {"A": [0 if different_means else 3] * 10, "B": [3] * 12, "Tiny": [7, 7]}
    con, papers, edges = counted_snapshot(snapshot, {2024: counts})

    actual = robust_impact(con, papers, edges, [2024])

    # If both v and t2 vanish, use each journal's own mean, including Tiny.
    assert_rows(actual, expected_rows(2024, counts))
    np.testing.assert_allclose(actual["log_shrunk"], actual["log_impact"], rtol=1e-12)


def test_robust_multiple_years_keep_pools_separate_and_sort(robust_impact, snapshot):
    counts_2022 = anchor_counts()
    counts_2024 = {"LargeA": [0] * 5 + [3] * 5, "LargeB": [0] * 6 + [3] * 6, "Tiny": [63]}
    con, papers, edges = counted_snapshot(snapshot, {2024: counts_2024, 2022: counts_2022})

    actual = robust_impact(con, papers, edges, [2024, 2022])

    assert_rows(actual, expected_rows(2022, counts_2022) + expected_rows(2024, counts_2024))


@pytest.mark.parametrize(
    "retracted_title",
    ["RETRACTED paper", "retracted paper", "ReTrAcTeD paper", '  "ReTrAcTeD paper'],
    ids=["upper", "lower", "mixed", "quoted"],
)
def test_robust_filters_items_and_links_but_all_citing_types_count(
    robust_impact, snapshot, retracted_title
):
    papers = [
        (1, "Research", 2023, "A", True),
        (2, "Discussion of RETRACTED papers", 2022, "A", True),
        (3, "Editorial", 2023, "A", False),
        (4, retracted_title, 2023, "A", True),
        (5, "Too old", 2021, "A", True),
        (6, "Too new", 2024, "A", True),
        (7, "Unknown year", None, "A", True),
        (8, "Unknown journal", 2023, None, True),
        (10, "Citing editorial with unknown journal", 2024, None, False),
        (11, "Citing research", 2024, "Source", True),
        (12, retracted_title, 2024, "Source", True),
        (13, "Early source", 2023, "Source", False),
        (14, "Late source", 2025, "Source", False),
        (15, "Undated source", None, "Source", False),
    ]
    edges = [(source, 1) for source in (10, 11, 12, 13, 14, 15, 999)]
    edges += [(10, target) for target in (3, 4, 5, 6, 7, 8, 999)] + [(11, 3), (11, 4)]
    con, papers_path, edges_path = snapshot(papers, edges)

    actual = robust_impact(con, papers_path, edges_path, [2024])

    # Surviving item counts are [2, 0]; nonresearch targets and retractions
    # are excluded, but a nonresearch source and a NULL-journal source count.
    assert_rows(actual, expected_rows(2024, {"A": [2, 0]}))


def test_robust_no_eligible_items_returns_empty_frame(robust_impact, snapshot):
    con, papers, edges = snapshot([
        (1, "Editorial", 2023, "A", False),
        (2, "RETRACTED research", 2022, "A", True),
        (3, "No journal", 2023, None, True),
    ], [])

    actual = robust_impact(con, papers, edges, [2024])

    assert_rows(actual, [])


@pytest.mark.parametrize(("counts", "expected"), [
    ([1000, 3, 2, 1], 7 / 4),   # h = 2: 2 + 2 + 2 + 1
    ([5, 5, 5, 5, 5], 5.0),     # h = 5: nothing is cut
    ([1000], 1.0),              # h = 1
    ([0, 0, 0], 0.0),           # h = 0
])
def test_capped_hand_worked(counts, expected):
    assert capped(counts) == pytest.approx(expected)

# Specification

Three journal measures from the NIH iCite snapshot. All code is in `src/impact.py`.

## Inputs

- `papers` (Parquet): `pmid INT, title TEXT, year SMALLINT, journal TEXT, is_research BOOLEAN` and other columns that are
  not used. One row for each paper. `journal` or `year` can be NULL.
- `edges` (Parquet): `citing INT, cited INT`. One row for each citation link. A PMID in `edges` can be absent from `papers`;
  such a link is ignored.

A paper is **retracted** if its title starts with "RETRACTED" (any case, after leading spaces, quotation marks and
opening square brackets, as in "[RETRACTED ARTICLE: ..."). iCite
changes the year of some retracted papers to the year of the retraction, so sections 1, 4 and 5 leave them out everywhere: as
citing papers, as cited papers and as items. The network measures do not use this title rule: `march_pagerank` uses all papers of the snapshot, and
`influence_5y` only leaves out what PubMed itself marks as retracted.

### Which papers are items (`is_research`)

`src/prepare.py` sets the column from the PubMed publication types:

- An item has the type "Journal Article" or "Review", and none of these: letter, editorial, comment, news, erratum, retraction
  notice, retracted publication, expression of concern, interview, biography, introductory article, patient handout, preprint.
- A paper without types in the PubMed files keeps the research flag of iCite.
- Retracted papers, retraction notices and preprints are removed completely, also as citing papers.
- Nothing else is removed. Rules for news pieces with the label "Journal Article" were tested and dropped (H8, H14 to H16).

If less than 75% of `cites_all` goes to items, `many_citations_to_other_pieces` is True.

## 1. Two-year impact: `two_year_impact(con, papers, edges, years)`

`con` is a DuckDB connection, `papers` and `edges` are path strings, and `years` is a list of integers. It returns a pandas
DataFrame with one row for each journal and year that has at least one item in `items_research`, sorted by `year`, `journal`.

For a year Y, the window is the papers of the journal with `year` equal to Y-1 or Y-2.

| Column | Meaning |
|---|---|
| `journal`, `year` | journal name as in iCite, and Y |
| `cites_all` | links from papers with year Y (any journal, any type) to all papers in the window |
| `cites_research` | the same, but only to papers in the window with `is_research` true |
| `items_research` | papers in the window with `is_research` true |
| `items_ref` | papers in the window with `is_research` true that cite at least one paper in `edges` (as `citing`) |
| `self_cites` | the part of `cites_all` where the citing paper is in the same journal |
| `impact` | `cites_all / items_research` |
| `impact_ref` | `cites_all / items_ref`, NULL (NaN) if `items_ref` is 0 |
| `impact_strict` | `cites_research / items_research` |
| `se_strict` | standard error of `impact_strict`: sample standard deviation (n-1) of citations per research item, including items with none, divided by sqrt(`items_research`). NaN if there is one item |

Counts are integers. A paper that cites the same paper twice counts once: `edges` has no duplicates, so no deduplication is
needed.

## 2. All-years PageRank, the March 2026 method: `march_pagerank(n_papers, citing, cited, count)`

`n_papers` is an array with the number of papers of each journal, by journal index. `citing`, `cited` and `count` are arrays of
equal length: journal index, journal index, number of links.

- weight = `count / n_papers[citing]`; keep a link only if the weight is **greater than** 0.01; self-citations are kept.
- each journal passes on its score in proportion to its kept weights. A journal with no kept links passes on nothing.
- score = 0.15 + 0.85 * (sum of what the journal receives), repeated from a start of 0.15 until the largest change is below
  1e-9, or for 1,000 rounds.

It returns an array of floats, one for each journal. The scores do not add up to the number of journals when some journals have
no kept links.

## 3. Influence per article: `article_influence(items, citing, cited, count)`

Follows the published idea of the Article Influence score. `items` is an array with the number of items of each journal in the
window. The links are from papers with year Y to papers in the window.

- Self-citations are removed first (`citing == cited`).
- `a[i] = items[i] / sum(items)`.
- Each column of the link matrix is divided by its total. A journal with no outgoing links gets the column `a`.
- P = 0.85 * H + 0.15 * a (the teleport vector). Find the leading vector `pi`, which sums to 1, to a largest change below 1e-12.
- weight that a journal receives through links: `ef = H pi`, scaled so that it sums to 1, where H is the matrix **without** the
  filled columns (a journal with no outgoing links passes on nothing here).
- influence per article = `ef[i] / a[i]`. The average article has the value 1. NaN if `items[i]` is 0.

It returns an array of floats, one for each journal. With `sum(ef) = 1`, the mean of the result weighted by `a` is 1.

## Rules

- Years with incomplete data are not computed: for the 2025-10 snapshot the last year is 2024.
- The release lists a journal only if `items_research` is at least 50. Smaller journals are counted but not listed.

## 4. Scores for small journals: `robust_impact(con, papers, edges, years)`

Same connection, inputs, exclusions and window as section 1, but only research items (`is_research` true) in the window. `c` is
the number of citations of one item from papers with year Y, zero included. One row for each journal and year with at least one
item, sorted by `year`, `journal`.

| Column | Meaning |
|---|---|
| `journal`, `year`, `items` | `items` = number of research items in the window (integer) |
| `h` | the largest h such that at least h items have c >= h (integer, can be 0) |
| `mean_log` | mean of ln(1 + c) |
| `log_impact` | exp(`mean_log`) - 1. The second score (`typical_impact` in the release) |
| `log_shrunk` | exp(s) - 1, with s as below. Not in the release (see H12) |
| `h_capped` | mean of min(c, `h`): no item counts for more than the h-index of its journal. Not in the release (see H12) |

For each year separately: v = pooled variance inside journals = sum of squared deviations of ln(1 + c) from the mean of the
journal, over all journals with at least 2 items, divided by the sum of (`items` - 1) over the same journals. Among journals with
at least 10 items: mu = plain mean of `mean_log`, and t2 = max(0, sample variance (n-1) of `mean_log` minus the mean of
v / `items`). Then s = (t2 * `mean_log` + (v / `items`) * mu) / (t2 + v / `items`). If there are fewer than 2 journals with at
least 10 items, or if t2 + v / `items` is 0, then s = `mean_log`.

## 5. Spread between papers: `spread(con, papers, edges, years, m=50)`

Same inputs, exclusions, window and items as section 4. One row for each journal and year with at least one item.

| Column | Meaning |
|---|---|
| `median_cites` | median of c |
| `uncited_share` | share of items with c = 0 |
| `top2_share` | sum of the two largest c, divided by the sum of c. NaN if the sum is 0 |
| `h_standard` | `standard_h(c, m)`. **The main score** (`h50` in the release) |

`standard_h(c, m)` is the expected h-index of m items drawn at random without replacement: the sum over h = 1 to m of
P(X >= h), where X is hypergeometric: m draws from all items, of which k(h) have c >= h. NaN if there are fewer than m items.

# Open journal impact

Journal impact figures for 5,800 to 6,800 biomedical journals a year, 2015 to 2024, worked out from free NIH data: the
[iCite](https://icite.od.nih.gov) snapshot of October 2025 (39.6 million papers, 877 million citation links) and the publication
types in PubMed. An article that explains the method and the checks will be
linked here.

These are not Journal Impact Factors. Journal Impact Factor and JIF are names that Clarivate uses for its own product. This project
has no connection with Clarivate, and the files in `release/` do not contain its values. The NIH had no part in it beyond publishing
the data.

## Files

| File | Content |
|---|---|
| `release/journal_impact_2024.csv` | 6,693 journals, 2024, with the influence per article |
| `release/journal_impact_2015_2024.csv` | 62,932 rows, one for each journal and year |
| `release/journal_pagerank_all_years.csv` | the first version (March 2026): PageRank over all years, 37,695 journals. It measures total influence, which grows with the size of a journal |

A journal is listed for a year if it has at least 50 items in the two years before.

| Column | Meaning |
|---|---|
| `journal`, `title`, `nlm_id`, `issn_print`, `issn_online` | the journal in PubMed and the NLM list |
| `items` | articles and reviews of the two years before `year` |
| `citations` | citations in `year` from papers in PubMed to anything that the journal published in those two years |
| `citations_to_items` | the part of `citations` that goes to the items |
| `self_citations` | the part of `citations` that comes from the journal itself |
| `impact` | `citations / items`: the formula of the published impact factor |
| `h50` | **the main score**: the h-index expected from 50 of the items, drawn at random (exact expected value). It hardly depends on the size of the journal (`src/size_test.py`), and one paper can raise it by 1 at most |
| `typical_impact` | the second score: the geometric average, exp(mean of ln(1 + c)) - 1, where c is the citations of one item in `year`. It repeats better than `h50` for small journals, but news pieces lower it more |
| `average`, `average_margin_95` | average citations of the items only (`citations_to_items / items`), and its 95% margin (1.96 standard errors) from the spread between the items |
| `median` | citations of the middle item |
| `uncited_share` | share of the items with no citation in `year` |
| `top2_share` | share of `citations_to_items` that goes to the two most cited items. High values show an average that is carried by one or two papers |
| `h50_rank`, `h50_percentile`, `typical_rank`, `impact_rank`, `h2_rank` | rank and percentile in the same year |
| `h2` | the plain h-index: the largest h such that h items have at least h citations each in `year`. News pieces hardly change it, but it grows with the size of the journal, so do not use it to compare journals of different size |
| `many_citations_to_other_pieces` | True if less than 75% of `citations` go to the items. `impact` can then be too high. Example: Ecology Letters, where PubMed calls many research papers "Letter" |
| `influence_5y` | citations in 2024 to papers of 2019 to 2023, weighted by the influence of the citing journal, without self-citations. The average paper is 1. |

## Limits

- Only citations from papers in PubMed count. The values are close to those of other lists in medicine and biology. They are too low in
  physics, engineering and computer science.
- An item is what PubMed labels as an article or a review (without a label, the research flag of iCite is used). PubMed gives the label "Journal Article" to many news pieces, so the averages and `h50` of journals
  with much news are too low. By `h50`, NEJM is 41st, The Lancet 99th, JAMA 299th and The BMJ 2,323rd. For these journals, use the plain h-index (`h2`): a piece that is
  hardly cited cannot change it (The BMJ is 38th by it). Their size helps them there. A rule that removes such pieces was tested and not used (H14 to H16 in `HYPOTHESES.md`).
- The figures end with 2024. A [newer iCite snapshot](https://doi.org/10.35092/yhjc35276431.v1) was released in December 2026.
- Compare journals of the same field only. Fields differ in how much they cite.
- A journal figure says little about one paper: in the median journal, about a third of the papers reach the average of their journal.

## Run it again

You need Python 3.11 or later, about 150 GB of disk space and a computer with 48 GB of memory or more
(the scripts allow DuckDB up to 40 GB). After the downloads, it takes a few minutes on a recent Mac.

1. Download `icite_metadata.zip` and `open_citation_collection.zip` from the
   [snapshot page](https://doi.org/10.35092/yhjc30581519.v1) in a browser and unpack them in one folder.
2. Download the PubMed [baseline](https://ftp.ncbi.nlm.nih.gov/pubmed/baseline/) and
   [update files](https://ftp.ncbi.nlm.nih.gov/pubmed/updatefiles/) into `PUBMED/baseline` and `PUBMED/updatefiles`, and
   [J_Medline.txt](https://ftp.ncbi.nlm.nih.gov/pubmed/J_Medline.txt) into `data/`.
3. Run:

```bash
pip install -r requirements.txt
python src/load.py ICITE_FOLDER
python src/pubtypes.py PUBMED data/pubtypes_raw.parquet
python src/prepare.py
python src/build.py
python src/network.py
python src/release.py
pytest
```

`SPEC.md` has the exact definitions and `HYPOTHESES.md` the log of what was expected before each test and what came out, with the
expectations that were wrong.

## Checks

- Most tests in `tests/` were written from the specification by a second AI model that had not seen the code. `tests/recount.py` counts
  2024 again from the raw CSV file without the project code: no differences in 13,042 journals.
- `src/validate.py` compares the results with SCImago's two-year figure, and `src/validate_wikipedia.py` with the impact factors that
  Wikipedia lists. Both sources were used for the comparison only and are not in this repository, so these two scripts do not run
  without them. Wikipedia pages with an ISSN that belongs to another journal were left out. The results are in `results/`.
- `src/split_half.py` and `src/h_variants.py` test how well each score repeats between two random halves of the papers. `src/size_test.py`
  tests if a score depends on the number of papers, and `src/top_paper.py` and `src/top_paper_h50.py` how far one paper moves it.
- `src/front_matter.py`, `src/items.py`, `src/compare_rules.py` and `src/news_rule.py` belong to rules for news that were tested and dropped. The release does not
  use them.

## Similar work

The geometric average for journals was proposed by [Thelwall and Fairclough (2015)](https://arxiv.org/abs/1510.08874), and the h-index for
journals by [Braun, Glänzel and Schubert (2005)](https://facweb.ischool.illinois.edu/sigmetrics/2005-December/002141.html).
[OpenAlex](https://openalex.org) (CC0) has a two-year average for each journal. It covers all fields, but it also counts conference abstracts and
editorials as papers, which makes it unreliable for many medical journals (`src/validate_openalex.py`, `results/openalex.csv`).
[IMPACT](https://dantyrr.github.io/IMPACT) by Daniel Tyrrell computes monthly citation rates from PubMed and iCite for more than 8,000 journals,
with regular updates and a rule for news labeled as articles. Use it for current figures. SCImago
and the Eigenfactor project publish measures weighted by the influence of the citing journal.

## License

Code: MIT (`LICENSE`). Data in `release/`: CC BY 4.0 (`release/LICENSE.md`). The iCite snapshot is CC0. Source: iCite; Hutchins, B. Ian; Santangelo, George (2025). iCite
Database Snapshot 2025-10. The NIH Figshare Archive. https://doi.org/10.35092/yhjc30581519.v1

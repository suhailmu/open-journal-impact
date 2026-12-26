# Hypotheses and results

Expectations are written before each test and are not changed afterwards. A new idea gets a new number.

Data: NIH iCite database snapshot 2025-10 (39,597,533 papers, 877,205,365 citation links).

## H1. The March scores can be reproduced from the snapshot

Background: a saved file from an earlier project holds a PageRank score for the top 10% of journals (3,789 rows, made in March
2026). The script that made it was not found. The table names in that project show a journal-to-journal citation graph with a
`raw_citation_count` and a `normalized_weight`.

- **Expectation:** weighted PageRank on the all-years journal graph, damping 0.85, on the Neo4j scale (scores add up to
  about the number of journals), reproduces the saved scores to within 1% for one of four edge weights: raw counts, raw
  counts without self-citations, counts divided by the papers in the cited journal, counts divided by the papers in the
  citing journal.
- **Counts against it:** no variant gives a median error under 1%.

## H2. The March score measures the size of a journal as much as its quality

- **Expectation:** the rank correlation between the March score and the number of papers in the journal is above 0.6, and
  the correlation with a published impact factor is below 0.6.
- **Counts against it:** the correlation with the impact factor is higher than the correlation with paper count.

## H3. A two-year impact factor from iCite ranks journals as the published one does

- **Expectation:** for journals with a published impact factor for the same year, the rank correlation is above 0.85. The
  iCite value is lower than the published value for most journals (median ratio 0.6 to 0.9), because iCite counts only
  citations from papers that are in PubMed.
- **Counts against it:** a rank correlation under 0.75, or a median ratio above 1.

## H4. The gap is widest outside medicine

- **Expectation:** the ratio of the iCite value to the published value is lower for journals in engineering, computing,
  physics and social science than for clinical journals.
- **Counts against it:** no difference, or a difference in the other direction.

### H1 result (25 December 2026)

Not supported as written. The paper counts match for all 3,789 journals, so the snapshot is the same. Raw counts give nearly
the same order (rank correlation 0.958), but the scores differ by 25% at the median. The other weights are further away. For
the five largest journals the saved score is a steady 1.40 to 1.45 times mine.

## H1b. The difference is in the damping, in fractional counting, or in dropped weak links

- **Expectation:** one of these gives a median error under 1%: a different damping factor (0.80 to 0.99); each citing paper
  shares one vote among its references; links dropped below a share of the citing journal's references; citations from or to
  research articles only.
- **Counts against it:** none does. Then the March method is recorded as only partly recovered, and the new release uses a
  method that is fully written down.

### H1b result (25 December 2026)

Supported, by the dropped weak links, and with a different weight from the ones I listed in H1. The March method was:

- link weight = citations from journal A to journal B, divided by the number of papers in journal A;
- links with a weight of 0.01 or less dropped, self-citations kept, all years, all article types;
- weighted PageRank with damping 0.85, run until it settles (20 rounds are not enough: 1.6% error at the median).

This reproduces all 3,789 saved scores: median error 0.00016%, largest error 0.0014%. The weight was found by a search over
about 90 combinations, but a match this close on 3,789 values cannot come from the search.

## H5. A log average or an h-index fixes the small journals with high scores (Suhail's idea, 25 December 2026)

One paper with thousands of citations can lift the plain average of a small journal. Candidates, all from the papers of the two
years before Y and their citations in Y:

1. plain average (`impact_strict`);
2. log average: exp(mean of ln(1 + citations)) - 1;
3. h-index: the largest h such that h papers have at least h citations each;
4. log average pulled toward the overall mean, more for journals with few papers (empirical Bayes).

Test: split the research papers of each journal at random into two halves. Score each half. A good measure gives the same
journal the same rank in both halves. Report small journals (50 to 199 papers) and larger ones separately. Then compare each
measure with outside lists.

- **Expectation:** for small journals the log average repeats better between halves than the plain average (rank correlation
  higher by at least 0.02). The h-index repeats well too, but follows the number of papers (rank correlation with paper count
  above 0.5), so on its own it moves the problem from small journals to large ones. Pulling toward the mean changes scores by
  less than 5% for journals with 50 papers or more, because journals differ far more from each other than chance explains.
- **Counts against it:** the plain average repeats as well as the log average for small journals.
- **Rule for the headline score, set now:** the measure with the best repeat correlation for small journals, among those with a
  rank correlation with paper count under 0.5 and a rank correlation above 0.85 with the outside two-year list (SCImago cites per
  document, 2024). The choice is made on half of the journals (chosen by a hash of the name) and then checked on the other half.

## H6. Items without references should not count as items

iCite marks news and comment pieces as research in some journals (Nature: 2,984 "research" items in 2022 and 2023, of which 507
cite nothing in PubMed).

- **Expectation:** leaving out research items with no references (`impact_ref`) brings the values closer to the published ones than
  `impact` for journals with much front matter (Nature, Science, BMJ, JAMA, NEJM, Lancet), and changes the overall rank
  correlation by less than 0.01.
- **Counts against it:** the overall rank correlation falls by more than 0.01.

### H5, first look (25 December 2026)

On iCite's own "research" flag, average rank correlation between halves over 10 random splits, small journals (50 to 199 papers,
3,410 journals): log average 0.917, pulled log average 0.918, plain average 0.898, h-index 0.843. The gain of the log average
(0.019) is just under the 0.02 that I expected. The h-index is the least repeatable. To be repeated after H7, because the flag
turned out to be wrong for this purpose.

## H7. Reviews must count as items

Found on the first run: iCite's `is_research_article` leaves out reviews (0.2% of 301,375 reviews from 2022 and 2023 are marked as
research), but citations to them stay in the numerator. Review journals come out far too high (Nature Reviews Molecular Cell Biology:
129). The published impact factor counts articles and reviews. New rule for an item, from the PubMed publication types: "Journal
Article" or "Review", and none of letter, editorial, comment, news, erratum, retraction notice, retracted publication, expression of
concern, interview, biography, introductory article, patient handout or preprint. A paper with no types in the files keeps
iCite's flag. Retracted papers and preprints are left out everywhere.

- **Expectation:** the rank correlation with SCImago cites per document (two years, 2024) rises by at least 0.02 over the version
  with iCite's flag. For journals where more than half of the items are reviews, the median ratio to SCImago falls from above 1.5 to
  between 0.6 and 1.1.
- **Counts against it:** the correlation rises by less than 0.005.
- All choices between versions are made on one half of the journals (even md5 of the journal name). The other half is looked at
  once, at the end.

### H2 result (selection half, 25 December 2026)

Supported. Rank correlation of the March score with the number of papers: 0.70 over all journals, 0.78 over those with at least 50
items. With SCImago cites per document (2024): 0.41.

### H6 result (selection half)

Not supported as a rule for all journals. `impact_ref` has a rank correlation of 0.80 with SCImago against 0.88 for `impact`. In some
journals the references are missing from the data, so real papers were thrown out.

### H7 result (selection half)

Partly supported. The rank correlation with SCImago rises from 0.868 to 0.876, less than the 0.02 that I expected and more than the
0.005 that would count against it. For review journals the median ratio falls from 2.41 to 0.94, as expected.

### H5, repeated with the corrected items

10 random splits, small journals (3,573): pulled log average 0.926, log average 0.926, plain average 0.905, h-index 0.860. Now the gain
of the log average is 0.021, above the 0.02 that I expected. The h-index follows the number of papers (0.62). Pulling toward the mean
changes the score by 0.6% at the median and 6% at the 95th percentile, close to what I expected.

## H8. Leave out items without references only where the journal reports references

NEJM, The Lancet and JAMA have many short pieces that PubMed calls "Journal Article" and that cite nothing. Rule: if at least half of
the items of a journal in a year cite something in the data, its items that cite nothing are front matter and do not count.

- **Expectation:** the rank correlation with SCImago does not fall by more than 0.002 against H7, and the values for NEJM, The Lancet
  and JAMA rise by at least 30%.
- **Counts against it:** the rank correlation falls by more than 0.002. Then the rule is dropped and this stays a stated limit.
- One threshold only (half). It is not tuned.

### H8 result (selection half)

Kept, with a gap. The rank correlation stays at 0.876. NEJM rises from 35.3 to 57.5 and The Lancet from 26.3 to 48.5. JAMA does not
change (10.2), against my expectation, because fewer than half of its items cite something. Changing the threshold until JAMA looks
right would be fitting to one journal, so the threshold stays.

## H9. Journals where fewer than half of the items have references cannot be ranked

For these journals the data cannot tell front matter from missing references.

- **Expectation:** leaving them out raises the rank correlation of `impact` with SCImago by at least 0.005 on the selection half.
- **Counts against it:** no rise. Then they are ranked with a warning only.

Note on the two halves: comparisons with outside lists used only the selection half until the final check. The split-half test of H5
was first run on all journals. It is now reported for each half of the journals separately.

### H9 result (selection half)

Not supported. Without these 182 journals the rank correlation falls from 0.876 to 0.863. They stay in the ranking with a warning.

### H4 result (selection half)

Supported. Median ratio of `impact` to SCImago cites per document: medicine 0.94, neuroscience 0.93, biochemistry 0.92, social
sciences 0.69, chemistry 0.66, engineering 0.59, physics 0.58, computer science 0.49.

### Choice of the headline score (selection half, by the rule in H5)

Small journals, repeat correlation: pulled log average 0.9258, log average 0.9251, plain average 0.9026, h-index 0.8577. The pulled log
average has a rank correlation of 0.28 with the number of items (limit 0.5) and 0.879 with SCImago (limit 0.85). It is the headline
score. The plain average stays in the release, because it is the one on the scale of the published impact factor.

## Final check, written before looking at the held-out half

- **Expectation:** on the held-out half, each rank correlation with SCImago is within 0.02 of the selection half (`impact` 0.876,
  pulled log average 0.879, influence per article with the SJR indicator 0.917, March score 0.41), and the order of the four measures
  for small journals in the split-half test is the same.

### Final check, result (held-out half, looked at once)

Supported. Rank correlations with SCImago: `impact` 0.865, pulled log average 0.866, influence per article (with the SJR indicator)
0.908, March score 0.404. All are within 0.02 of the selection half. Split-half test, small journals (1,784): pulled log average
0.924, log average 0.924, plain average 0.903, h-index 0.860. Same order.

### H3 result (25 December 2026, looked at once, after all choices)

Supported. 2,040 journals with an impact factor and a year (2015 to 2024) on Wikipedia, each compared with `impact` for the same year:
rank correlation 0.909, median ratio 0.82, 64% within 25% of the published value. Pulled log average 0.877, h-index 0.820. By year the
rank correlation is between 0.88 and 0.95. Wikipedia can hold old or wrong values, which lowers the agreement.

## H10. An h-index corrected for size, or used as a cap, beats the log average (Suhail's idea, 25 December 2026)

Two papers bring 71% of the citations of CA: A Cancer Journal for Clinicians, and about a third of papers reach the average of their
journal. The plain h-index cannot be lifted by two papers, but it grows with the number of papers. Two versions without that problem:

1. **size-corrected h:** h / items^b, with one b for all journals. b is the slope of ln(h) on ln(items) with ln(log average) held
   fixed, fitted on the selection half only.
2. **h-capped average:** no paper counts for more than the h-index of its journal: mean of min(citations, h).

Same test and same rule as H5 (split halves, small journals, selection half first). A version replaces the pulled log average as the
headline score only if its repeat correlation for small journals is higher by at least 0.005 and it meets the two limits in H5.

- **Expectation:** both lose most of the link with size (rank correlation with the number of items under 0.4). The h-capped average
  repeats about as well as the log average (within 0.01). The size-corrected h repeats worse than the log average (by 0.02 or more),
  because h is a small whole number in a small journal, so many journals tie. Neither replaces the log average.
- **Counts against it:** either version beats the log average by 0.005 or more.

### H10 result (selection half first, then the held-out half once)

Supported: neither version replaces the log average. Repeat correlation for small journals, selection half / held-out half: log average
0.926 / 0.924, h-capped average 0.923 / 0.923, plain average 0.903 / 0.903, plain h 0.858 / 0.860, size-corrected h 0.829 / 0.832
(b = 0.29). Rank correlation with the number of items: h-capped average 0.33 / 0.33, size-corrected h 0.26 / 0.26.

The h-capped average is practically as repeatable as the log average, so it is published next to it. Seen after the choice, and not used
for it: it agrees better with the published impact factors than the log average (0.892 against 0.877), and CA: A Cancer Journal for
Clinicians is 37th by it, against 2nd by the log average and 1st by the plain average.

### Independent recount

`tests/recount.py` counts citations, items and h for 2024 again from the raw CSV file, without the project code. The first run found one
difference in 13,042 journals (Nervenarzt, 203 against 202 citations): the specification did not say that a title can start with
"[RETRACTED". The code was right, and the specification was corrected. Now there are no differences.

## H11. How far does one paper move each score?

The direct test of the complaint about small journals: remove the most cited paper of each journal (2024 scores, 50 to 199 items) and
score the journal again. This explains the scores. It does not change the choice in H5 and H10.

- **Expectation:** at the 95th percentile the plain average falls by more than 20%, and the h-capped average, the log average and the
  plain h by less than 10%.
- **Counts against it:** the h-capped average moves as much as the plain average.

### H11 result (3,592 small journals)

Partly supported. Fall at the 95th percentile: plain average 20.6%, log average 9.2%, h-capped average 10.8% (just over the 10% that I
expected), plain h 25% (expected under 10%). The plain h moves in whole steps, so in a small journal a fall from 4 to 3 is already 25%.
CA: A Cancer Journal for Clinicians without its two top papers: plain average 245 to 75, h-capped average 16.0 to 15.2, plain h 25 to 24.

### Corrections after an independent check of the texts (25 December 2026)

- **H3:** 18 of the 2,040 matches were not clear, because an ISSN on the Wikipedia page belongs to another journal, or two pages claim the
  same journal. At least three were wrong (for example, Plant Molecular Biology matched to the Journal of Molecular Biology). All 18 are
  left out. Result for the other 2,022: rank correlation 0.910, median ratio 0.82, 64% within 25%; log average 0.878, h-capped average
  0.893, plain h 0.821. The conclusion does not change.
- **H5** missed two predictions: the first gain was 0.019 and not 0.02, and the pull toward the mean is above 5% for some journals with 50
  papers or more (6% at the 95th percentile). So 7 of the 12 numbered expectations (H1, H5, H6, H7, H8, H9, H11) missed at least one
  prediction.
- **H7:** the journals with mainly reviews were not the same in the two versions (47 and 156). For the same 47 journals the median ratio
  falls from 2.41 to 0.95.
- **New limit:** PubMed calls many research papers "Letter" in some journals (Ecology Letters: `impact` 14.9, but 5.7 with citations to
  items only). In 83 of 6,633 journals, less than 75% of the citations go to items. They now have a warning in the data.

## H12. Is each score fair to journals of different size? And the h-index at one standard size

An independent review (a second AI model) objected to the h-capped average: 50 papers with 100 citations each give h = 50 and a score of
50. 100 such papers give a score of 100, although the papers are the same. Two more candidates without this problem:

1. **standard h:** the h-index expected from the same number of papers for every journal (m papers drawn at random without
   replacement, exact expected value). m = 50 for the release and m = 25 for the half-journals of the split-half test.
2. **common cap:** no paper counts for more than one cap for all journals, the 99th percentile of citations over all items in the year.

Size test: take journals with 400 items or more. Score all their papers, and score random samples of 50 of them (20 samples). A fair score
stays the same: median ratio of sample to full near 1.

- **Expectation:** the ratio is 0.97 to 1.03 for the plain average, log average, common cap and standard h; under 0.8 for the h-capped average;
  under 0.4 for the plain h. The standard h repeats better than the plain h (0.858) but worse than the log average (0.925) by 0.005 or more.
- **Counts against it:** the h-capped average has a ratio above 0.95, or the standard h fails the size test.
- **Rule, set now:** a main score must pass the size test. Among those that pass, the best repeat correlation for small journals on the
  selection half wins, and a difference under 0.005 is a tie. Both halves have been looked at before, so this is a check and not a new proof.

### H12 result

Partly supported. Median ratio of the score of 50 random papers to the score of all papers (1,377 journals): plain average 1.00, log average
1.01, common cap 1.00, standard h 1.00, h-capped average 0.87 (not under 0.8 as I expected, but not fair either), plain h 0.45 (expected under
0.4). Repeat correlation for small journals, selection half / other half: log average 0.923 / 0.924, h-capped 0.922 / 0.922, common cap
0.910 / 0.911, plain average 0.901 / 0.904, standard h 0.878 / 0.878, plain h 0.859 / 0.858.

**Decision by the rule:** the log average is the main score. It passes the size test and repeats best. It is now published **without** the pull
toward the mean: the gain of the pull was 0.0007, too little for a more complicated score. The h-capped average fails the size test and leaves the
release. The standard h (`h50`) is published as the h-index that is fair to size. Common cap: passes, but no better than the log average.
CA: A Cancer Journal for Clinicians is 2nd by the log average, 8th by the standard h. A high rank there is not an error in itself: its median paper
has 19 citations. What changes is the distance: 246 against 64 for the next journal by the plain average, 24 against 28 for the first by the log average.

## H13. How good is the free score of OpenAlex?

OpenAlex (CC0) publishes `2yr_mean_citedness` for each journal: citations in the last full calendar year to works of the two years before,
divided by the number of works. It gives only the current value, so it is compared with the published impact factors that Wikipedia gives for
2025. Our newest year is 2024, so our score is one year behind in this comparison. That is a handicap for ours.

- **Expectation:** (a) on the same journals, the rank correlation with the published 2025 values is lower for OpenAlex than for our `impact`
  of 2024, by 0.02 or more. (b) For large journals with much front matter (NEJM, The Lancet, JAMA, Science, Nature, The BMJ), OpenAlex gives
  under 60% of the published value, because editorials, news and letters count as works. (c) Outside medicine and biology OpenAlex is
  closer to the published value than ours, because it is not limited to PubMed.
- **Counts against it:** OpenAlex has an equal or higher rank correlation on the same journals. Then the claim that our figures are better than
  OpenAlex as a copy of the impact factor must not be made.

### H13 result (25 December 2026, 299 journals with a published 2025 value)

Supported in all three parts.

- (a) Rank correlation with the published values: OpenAlex 0.762, our `impact` 0.862 (95% interval of the difference 0.015 to 0.183). In medicine and
  biology (232 journals): 0.730 against 0.944 (0.129 to 0.313).
- (b) The Lancet 0.19 of the published value, JAMA 0.16, Nature 0.39, The BMJ 0.06. Ours is also far too low for JAMA (0.16) and The BMJ (0.10).
  Science and NEJM have no published 2025 value in the data.
- (c) In other fields (64 journals) OpenAlex is better: 0.915 against 0.748, and its median ratio is 1.23 against 0.36.

Cause: OpenAlex divides by all works, also conference abstracts and editorials. Its value for CA: A Cancer Journal for Clinicians (380.43) can be
rebuilt only that way: citations in 2025 divided by all 93 works of 2023 and 2024 gives 380.5; articles and reviews only would give 516. Annals of
Oncology has 7,579 conference abstracts and 629 articles and reviews in those years, and gets 1.8 (published: 80.4, ours: 37.0).
In 196 of the 232 journals OpenAlex reaches at least half of the published value, and there the two are equal (0.943 and 0.940). These journals were
picked by the result, so this only shows that the weakness is in some journals, not in the citation data of OpenAlex.

## H14. An abstract separates papers from news better than references alone

Why JAMA and The BMJ fail (2022 and 2023 items): in JAMA 1,087 of 2,117 items have no references (news), but this is more than half, so the
front-matter rule of H8 does not start. In The BMJ 1,581 of 2,210 items are news and columns with 1 to 9 references, so they pass the rule.
PubMed calls all of them "Journal Article".

New rule in place of the H8 rule, for all journals and without a limit per journal: an item counts only if it has an abstract in PubMed **or** at
least 10 references in the data. Ten is set now and is not tuned. Everything else stays.

- **Expectation:** `impact` for 2024 rises to at least 25 for JAMA and at least 12 for The BMJ. NEJM, The Lancet, Nature and Science change by less than
  35%. The rank correlation of `impact` with SCImago cites per document on the selection half rises by at least 0.005 (now 0.876). Fewer than
  5% of the journals fall out because fewer than 50 items are left.
- **Counts against it:** the rank correlation falls by more than 0.002, or more than 5% of the journals fall out. Then the H8 rule stays.
- If it is kept: one look at the other half and at the published impact factors, and both are reported, also if they get worse.

### H14 result (selection half, against SCImago)

Rejected by its own rule. JAMA rises from 10.2 to 48.7 and The BMJ from 5.4 to 17.6, as expected, and 1% of the journals fall out. But NEJM changes by 41%
(expected under 35%), and the rank correlation with SCImago falls from 0.874 to 0.851 on the same journals.

Found while looking for the reason: SCImago gives JAMA 6.9, The BMJ 2.3 and CMAJ 1.6 citations per document. These are far below the published impact
factors, so SCImago appears to divide by all documents, news and editorials included. It cannot judge a rule that removes news: a correct rule
moves journals away from SCImago. 81% of the lost agreement comes from the 471 journals whose value goes up.

## H15. The rule of H14, judged by the published impact factors

Written after the H14 result, before any comparison of the new rule with the published values as a group (seen so far: JAMA, The BMJ, NEJM, The Lancet,
Nature, Science, Cell, CA, Annals of Oncology). Same rule, no change. Yardstick: the 2,022 clear matches with Wikipedia, each in its own year,
split by the md5 of the journal name.

- **Expectation:** on the selection half the rank correlation of `impact` with the published value rises by at least 0.005 (now about 0.91), and the share of
  journals within 25% of the published value rises.
- **Decision rule:** the new rule replaces H8 only if the rank correlation rises by at least 0.003 on the selection half **and** rises on the other half,
  which is looked at once, after the selection half.
- **Counts against it:** a smaller rise or a fall. Then the H8 rule stays, and JAMA and The BMJ stay as stated failures.

### H15 result

Supported, and the new rule replaces H8. Rank correlation of `impact` with the published impact factor: selection half (975 journals) 0.916 to 0.922, other
half (1,040 journals, looked at once) 0.901 to 0.907. All 2,015: 0.909 to 0.914 (95% interval of the rise 0.001 to 0.011). Where the value changes by more
than 10%, it rises from 0.933 to 0.962 and from 0.891 to 0.937, and the share within 25% of the published value from 37% to 71% and from 39% to 63%.
The rise over all journals is small, because the rule changes few journals. All later numbers use this rule (`papers4`, `measures4`).

## H16. The h-index does not need a rule for news (Suhail's point, 25 December 2026)

A news piece with few citations cannot change a plain h-index, but it lowers every average. So the h-index should be safe where the item rule matters.
Test: score 2015 to 2024 twice, with no rule for news (all items of H7) and with the rule of H15, and compare both with the published impact factors.

- **Expectation:** for JAMA and The BMJ the plain h changes by less than 5%, `impact` more than triples, and `h50` at least doubles, because random
  draws of 50 papers include the news. Without a rule for news, the rank correlation with the published values is still higher for `impact` than for the
  plain h, because the plain h follows the size of the journal.
- **Counts against it:** the plain h changes by more than 5%. Or, without a rule, the plain h agrees better with the published values than `impact`:
  then the h-index should be the main score.

### H16 result

Supported. Suhail's point is right for the plain h-index: with and without a rule for news it is 63 and 65 for JAMA, 42 and 43 for The BMJ, and in the journals
where the rule changes `impact` by more than 10%, the plain h does not change at the median (`impact`: 24%, log average 25%, `h50` 7%). `h50` is not
safe for journals with much news (JAMA 22.6 and 10.2, The BMJ 13.4 and 5.4), because random draws of 50 papers include the news.
The plain h still agrees less with the published values (0.82, with or without the rule) than `impact` without any rule for news (0.908; with the rule 0.915),
because it follows the size of the journal.

### Decision (Suhail, 25 December 2026): no rule for news

The rules of H8 and H15 are both dropped, although H15 passed its test. An item is what PubMed labels as an article or a review (H7), and nothing is removed
by a rule of this project. This is simpler to explain and to defend. The price is a stated limit: journals that publish much news under the label
"Journal Article" (JAMA, The BMJ, NEJM, The Lancet) get averages that are too low. The plain h-index needs no such rule and is shown next to the main score.
All numbers of the release use `papers2` and `measures`. The scripts of the dropped rules stay as a record (`front_matter.py`, `items.py`, `compare_rules.py`).

### Main score after the decision to have no rule for news (25 December 2026)

This choice was made after seeing the results, and it goes against the rule of H12, which picks the log average because it repeats best. H12 was run on data
without most of the news. With the news in, all on `papers2`:

| Score | Halves agree (other half) | 50 papers / all papers | Published values (2,029) | CA | NEJM | The Lancet | JAMA |
|---|---|---|---|---|---|---|---|
| plain average | 0.907 | 1.00 | 0.909 | 1 | 13 | 24 | 179 |
| log average | 0.927 | 1.01 | 0.871 | 18 | 137 | 367 | 1009 |
| plain h | 0.859 | 0.45 | 0.822 | 216 | 1 | 3 | 10 |
| standard h (`h50`) | 0.881 | 1.00 | 0.897 | 22 | 41 | 99 | 299 |

`h50` becomes the main score: it is fair to size, one or two papers cannot carry it, and news lowers it less than the log average. The price: it repeats less well
for small journals than the log average (0.88 against 0.93). The log average stays in the release as the second score.

## H17. One or two papers cannot carry `h50`

H11 tested this for the other scores, not for `h50`, which is now the main score.

- **Expectation:** without its most cited paper, the `h50` of a small journal (50 to 199 items) falls by less than 10% at the 95th percentile (plain average:
  about 20%). Without its two most cited papers, the `h50` of CA falls by less than 10%, and its plain average by more than 60%.
- **Counts against it:** a fall of 10% or more in either case. Then the article cannot say that a few papers do not carry the score.

### H17 result

Not supported as written. Without its most cited paper, the `h50` of a small journal falls by 10.9% at the 95th percentile, just over the 10% that I
expected (plain average: 20.6%). For CA the expectation holds: without its two most cited papers, `h50` goes from 19.6 to 19.1 and the plain average from 194
to 59. The sentence above, that one or two papers cannot carry `h50`, is therefore too strong. What holds by definition: one paper can raise an h-index by at
most 1, however often it is cited. In a journal with a low score, 1 is still a large share.

### Corrections after the second independent check (25 December 2026)

A second AI model recalculated the numbers of the article from the data. The main numbers held. Corrected in the texts:

- Journals in which the iCite flag leaves out more than half of the items came out at 5.0 times the published value (110 journals), but most of them had fewer
  than 50 items by that flag and would not be listed. For the 29 journals with at least 50 items by both definitions it is 2.3 times, and 0.8 with PubMed types.
- 0.78 (March score and number of papers) holds for the journals of the 2024 release. Over all 37,695 journals it is 0.70.
- 0.908 to 0.915 (rule for news) is for the 2,020 journals that have 50 items under both rules.
- "Does not depend on size" became "hardly depends on size", and the cause of the weak result of OpenAlex in medicine is now given as likely, not as proven.

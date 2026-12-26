"""Mark the items that count, and leave out retracted papers and preprints. Writes data/papers2.parquet and data/journal_ids.parquet."""
import pathlib
import duckdb

D = pathlib.Path(__file__).resolve().parent.parent / "data"
YES = {"D016428": "Journal Article", "D016454": "Review"}
NO = {"D016422": "Letter", "D016421": "Editorial", "D016420": "Comment", "D016433": "News", "D016425": "Published Erratum",
      "D016440": "Retraction Notice", "D016441": "Retracted Publication", "D000075742": "Expression of Concern",
      "D017203": "Interview", "D019215": "Biography", "D054711": "Introductory Journal Article",
      "D029282": "Patient Education Handout", "D000076942": "Preprint"}


def sql_list(d):
    return "[" + ", ".join(f"'{k}'" for k in d) + "]"


def main():
    c = duckdb.connect()
    c.execute("set threads=12; set memory_limit='40GB'; set preserve_insertion_order=false")
    # a paper can be in several PubMed files: the newest file wins
    c.execute(f"""copy (select pmid, arg_max(types, file) as types, arg_max(nlm_id, file) as nlm_id
        from '{D}/pubtypes_raw.parquet' group by pmid) to '{D}/pubtypes.parquet' (format parquet)""")
    c.execute(f"""copy (
        select p.pmid, p.title, p.year, p.journal, p.is_research as icite_research,
          case when t.types is null then p.is_research
               else list_has_any(t.types, {sql_list(YES)}) and not list_has_any(t.types, {sql_list(NO)}) end as is_research,
          coalesce(list_contains(t.types, 'D016454'), false) as is_review
        from '{D}/papers.parquet' p left join '{D}/pubtypes.parquet' t using (pmid)
        where not coalesce(list_has_any(t.types, ['D016441', 'D016440', 'D000076942']), false)
        ) to '{D}/papers2.parquet' (format parquet, compression zstd)""")
    # the journal id that most papers of a journal have, and the names and ISSNs from the NLM list
    c.execute(f"""create table m as select
        regexp_extract(b, 'JournalTitle: ([^\\n]*)', 1) title, regexp_extract(b, 'MedAbbr: ([^\\n]*)', 1) abbr,
        regexp_extract(b, 'ISSN \\(Print\\): ([^\\n]*)', 1) issn_print, regexp_extract(b, 'ISSN \\(Online\\): ([^\\n]*)', 1) issn_online,
        regexp_extract(b, 'NlmId: ([^\\n]*)', 1) nlm_id
        from (select unnest(string_split(content, '--------------------------------------------------------')) b
              from read_text('{D}/J_Medline.txt')) where b like '%JrId:%'""")
    c.execute(f"""copy (
        with k as (select p.journal, t.nlm_id, count(*) n from '{D}/papers.parquet' p join '{D}/pubtypes.parquet' t using (pmid)
                   where t.nlm_id is not null and p.journal is not null group by 1, 2),
        x as (select journal, arg_max(nlm_id, n) nlm_id, max(n) / sum(n) as share from k group by 1),
        j as (select journal from '{D}/journals.parquet')
        select j.journal, coalesce(a.nlm_id, b.nlm_id, x.nlm_id) nlm_id, coalesce(a.title, b.title) title,
          coalesce(a.issn_print, b.issn_print) issn_print, coalesce(a.issn_online, b.issn_online) issn_online, x.share
        from j left join x using (journal) left join m a on a.nlm_id = x.nlm_id left join m b on a.nlm_id is null and b.abbr = j.journal
        qualify row_number() over (partition by j.journal order by b.nlm_id) = 1
        ) to '{D}/journal_ids.parquet' (format parquet)""")
    print(c.execute(f"select count(*), sum(is_research::int), sum(icite_research::int) from '{D}/papers2.parquet'").fetchone())
    print(c.execute(f"select count(*), count(title), min(share), sum((share < .9)::int) from '{D}/journal_ids.parquet'").fetchone())


if __name__ == "__main__":
    main()

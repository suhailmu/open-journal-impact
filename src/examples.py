"""The facts behind the examples in the article."""
import sys
from impact import _window
from validate import *

c = duckdb.connect(); c.execute("set threads=8; set memory_limit='30GB'")
_window(c, str(D / "papers2.parquet"), str(D / "edges.parquet"), [2024])
c.execute("create table i as select w.journal, w.pmid, coalesce(c.c,0) c from _w w left join _c c using (y, pmid) where w.is_research")
pd.set_option("display.width", 220); pd.set_option("display.max_colwidth", 90)
print(c.execute("""select i.pmid, c, p.year, p.title from i join read_parquet('data/papers2.parquet') p using (pmid) where i.journal = 'CA Cancer J Clin' order by c desc limit 6""").df().to_string())
print(c.execute("""select journal, count(*) n, sum(c) cites, max(c) top, max(c)/sum(c) top_share, median(c) med, avg(c) mean, exp(avg(ln(1+c)))-1 typical,
   avg((c > (select avg(c) from i k where k.journal = i.journal))::int) above_mean from i
   where journal in ('CA Cancer J Clin','Nature','N Engl J Med','Lancet','Cell','PLoS One','Nat Rev Clin Oncol','J Hematol Oncol') group by 1 order by mean desc""").df().round(3).to_string())
x = c.execute("""with g as (select journal, avg(c) m, count(*) n from i group by 1 having n >= 50)
   select count(*) journals, sum((i.c > g.m)::int) / count(*) share_above_mean, sum((i.c = 0)::int)/count(*) zero from i join g using (journal)""").df(); print(x.to_string())
x = c.execute("""with g as (select journal, avg(c) m, median(c) md, avg((c=0)::int) z, max(c)/sum(c) t, count(*) n from i group by 1 having n >= 50 and sum(c) > 0),
   a as (select i.journal, avg((i.c > g.m)::int) s from i join g using (journal) group by 1)
   select count(*) js, median(s) med_share_above_mean, median(md/m) med_median_over_mean, avg((t>.25)::int) one_paper_quarter, sum((t>.25)::int) n_quarter,
   avg((t>.25)::int) filter (where n<200) small from g join a using (journal)""").df(); print(x.to_string())
i = c.execute("select * from i where journal = 'CA Cancer J Clin' order by c desc").df(); i.to_csv(ROOT / "results" / "ca_papers.csv", index=False)
d = pd.read_csv(ROOT / "release" / "journal_impact_2024.csv")
print("margin share of average", (d.average_margin_95 / d.average).quantile([.25, .5, .75]).round(3).tolist())
d["impact_strict"] = d.journal.map(pd.read_parquet(D / "measures.parquet").query("year == 2024").set_index("journal").impact_strict)
s = d[d["items"] < 200]; print("top 100 by plain that are small", (d.nsmallest(100, "impact_rank")["items"] < 200).sum(), "by typical", (d.nsmallest(100, "typical_rank")["items"] < 200).sum(), "small share", len(s) / len(d))
print("left top 100", d[(d.impact_rank <= 100) & (d.typical_rank > 200)][["journal", "items", "impact", "typical_impact", "impact_rank", "typical_rank"]].to_string())

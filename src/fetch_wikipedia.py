"""Collect impact factors that Wikipedia journal infoboxes give together with a year.

Used only to check the results. The values are not redistributed in this repository.
"""
import concurrent.futures as cf
import csv
import json
import pathlib
import re
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://en.wikipedia.org/w/api.php"
UA = {"User-Agent": "open-journal-impact-check/0.1 (research script)"}
OUT = pathlib.Path(__file__).resolve().parent.parent / "data" / "wikipedia_impact.csv"


def get(params):
    url = API + "?" + urllib.parse.urlencode({**params, "format": "json", "formatversion": 2})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                d = json.load(r)
            time.sleep(0.5)
            return d
        except urllib.error.HTTPError as e:
            if attempt == 5:
                raise
            time.sleep(int(e.headers.get("Retry-After") or 5 * 2 ** attempt))


def field(text, name):
    m = re.search(r"\|[ \t]*" + re.escape(name) + r"[ \t]*=[ \t]*([^\n|]*)", text)
    return re.sub(r"<ref.*|<!--.*", "", m.group(1)).strip() if m else ""


def main():
    ids, cont = [], {}
    while True:
        d = get({"action": "query", "list": "embeddedin", "eititle": "Template:Infobox journal", "einamespace": 0,
                 "eilimit": 500, **cont})
        ids += [p["pageid"] for p in d["query"]["embeddedin"]]
        if "continue" not in d:
            break
        cont = d["continue"]
    print("pages", len(ids))

    def batch(b):
        d = get({"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
                 "pageids": "|".join(map(str, b))})
        return [(p["pageid"], p["title"], p["revisions"][0]["slots"]["main"]["content"])
                for p in d["query"]["pages"] if "revisions" in p]

    rows, seen = [], 0
    chunks = [ids[i:i + 50] for i in range(0, len(ids), 50)]
    with cf.ThreadPoolExecutor(1) as ex:
        for res in ex.map(batch, chunks):
            for pid, title, text in res:
                seen += 1
                rows.append([pid, title, field(text, "abbreviation"), field(text, "ISSN"), field(text, "eISSN"),
                             field(text, "impact"), field(text, "impact-year")])
    with open(OUT, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow("pageid title abbreviation issn eissn impact impact_year".split())
        w.writerows(rows)
    print("read", seen, "with impact and year", sum(bool(r[5]) and bool(re.fullmatch(r"\d{4}", r[6])) for r in rows))


if __name__ == "__main__":
    main()

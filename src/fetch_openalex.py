"""Collect the current free scores of OpenAlex (CC0) for the journals in the release. About 140 requests, one at a time, no key."""
import json
import pathlib
import time
import urllib.error
import urllib.request

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent


def get(url):
    for _ in range(5):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return json.load(r), int(r.headers.get("x-ratelimit-remaining", 0))
        except urllib.error.HTTPError as e:
            if e.code != 429 and e.code < 500:
                raise
            time.sleep(int(e.headers.get("Retry-After", 5)))
    raise RuntimeError("no answer")


if __name__ == "__main__":
    d = pd.read_csv(ROOT / "release" / "journal_impact_2024.csv", dtype=str)
    issns = sorted({i for c in ("issn_print", "issn_online") for i in d[c].dropna()})
    rows = []
    for k in range(0, len(issns), 90):
        j, left = get("https://api.openalex.org/sources?per-page=100&select=id,display_name,issn,type,works_count,summary_stats&filter=issn:" + "|".join(issns[k:k + 90]))
        assert j["meta"]["count"] <= 100
        for s in j["results"]:
            rows += [(s["id"], s["display_name"], s["type"], s["works_count"], s["summary_stats"]["2yr_mean_citedness"], s["summary_stats"]["h_index"], i) for i in s["issn"] or []]
        if left < 50:
            raise SystemExit("daily limit is close")
        time.sleep(.1)
    pd.DataFrame(rows, columns="id oa_title type works oa_2yr oa_h issn".split()).drop_duplicates(["id", "issn"]).to_parquet(ROOT / "data" / "openalex_sources.parquet", index=False)
    print(len(issns), "ISSNs", len({r[0] for r in rows}), "sources, requests left today", left)

"""Read the publication types, the NLM journal id and whether there is an abstract, for each paper from the PubMed XML files (baseline + updates)."""
import gzip
import multiprocessing as mp
import pathlib
import re
import sys
import pyarrow as pa
import pyarrow.parquet as pq

PM = re.compile(rb"<PMID[^>]*>(\d+)</PMID>")
PT = re.compile(rb'<PublicationType UI="(\w+)">')
NLM = re.compile(rb"<NlmUniqueID>([^<]+)</NlmUniqueID>")
SCHEMA = pa.schema([("pmid", pa.int32()), ("types", pa.list_(pa.string())), ("nlm_id", pa.string()), ("file", pa.int32()), ("abstract", pa.bool_())])


def first_pmid(path):
    with gzip.open(path) as f:
        return int(PM.search(f.read(20000)).group(1))


def read(path):
    num = int(re.search(r"n(\d{4})\.xml", path.name).group(1))
    with gzip.open(path) as f:
        data = f.read()
    rows = {"pmid": [], "types": [], "nlm_id": [], "file": [], "abstract": []}
    for art in data.split(b"<PubmedArticle>")[1:]:
        # the paper's own data ends before its comments, corrections and references
        n = NLM.search(art)
        rows["pmid"].append(int(PM.search(art).group(1)))
        rows["types"].append([t.decode() for t in PT.findall(art)])
        rows["nlm_id"].append(n.group(1).decode() if n else None)
        rows["file"].append(num)
        rows["abstract"].append(b"<Abstract>" in art)
    return pa.table(rows, schema=SCHEMA)


def main(folder, out, min_pmid=22_000_000):
    base = sorted(pathlib.Path(folder, "baseline").glob("*.xml.gz"))
    upd = sorted(pathlib.Path(folder, "updatefiles").glob("*.xml.gz"))
    lo, hi = 0, len(base) - 1          # baseline files are in PMID order: find the first one that is needed
    while lo < hi:
        mid = (lo + hi) // 2
        lo, hi = (mid + 1, hi) if first_pmid(base[mid]) < min_pmid else (lo, mid)
    files = base[max(lo - 1, 0):] + upd
    print("files", len(files), "from", files[0].name, flush=True)
    with mp.Pool(13) as pool, pq.ParquetWriter(out, SCHEMA, compression="zstd") as w:
        for t in pool.imap_unordered(read, files):
            w.write_table(t)


if __name__ == "__main__":
    main(*sys.argv[1:3])

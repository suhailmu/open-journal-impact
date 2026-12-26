"""Recount 2024 directly from the raw citation CSV, independently of impact.

Run: python tests/recount.py --csv ICITE_FOLDER/open_citation_collection.csv

Only the raw CSV, papers2.parquet and (for comparison) measures.parquet are read.
No DuckDB, impact imports, derived edge files, or publication-size filters are
used. Citation links are unique as specified in SPEC.md; repeated target PMIDs
from different citing papers must each count, so accumulation uses np.add.at.

CSV blocks end at complete lines (both fields are integers). Eight workers at
most parse blocks with Arrow's internal threading disabled. The main thread
alone updates counts. PMID lookups plus a bounded queue keep memory far below
30 GB for this snapshot; both a pre-allocation estimate and peak RSS are checked.
"""

import argparse
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import resource
import sys
import time

# Set these before importing NumPy/Arrow; there is no BLAS work in this script.
for _variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                  "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_variable] = "1"

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as csv
import pyarrow.dataset as ds
import pyarrow.parquet as pq


ROOT = Path(__file__).resolve().parents[1]
RAW_CSV = ROOT / "data" / "open_citation_collection.csv"
METRICS = ("cites_all", "cites_research", "items_research", "h")
BLOCK_BYTES = 32 * 1024 * 1024
MEMORY_LIMIT = 30_000_000_000
RETRACTED_PATTERN = r'''^[\s"'\[]*RETRACTED'''


def peak_rss_bytes():
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if sys.platform == "darwin" else peak * 1024


def check_memory():
    if peak_rss_bytes() > MEMORY_LIMIT:
        raise MemoryError("Recount exceeded the 30 GB memory budget")


def maximum_pmid(path):
    """Use Parquet statistics; fall back to a bounded scan of just the IDs."""
    file = pq.ParquetFile(path)
    column = file.schema_arrow.get_field_index("pmid")
    if column < 0:
        raise ValueError("papers must contain pmid")
    stats = [file.metadata.row_group(i).column(column).statistics
             for i in range(file.metadata.num_row_groups)]
    if stats and all(s is not None and s.has_min_max for s in stats):
        return max(int(s.max) for s in stats)
    maximum = 0
    for batch in file.iter_batches(columns=["pmid"], batch_size=262144, use_threads=False):
        value = pc.max(batch.column(0)).as_py()
        if value is not None:
            maximum = max(maximum, value)
    return maximum


def paper_lookups(path, year, workers):
    size = maximum_pmid(path) + 1
    # 14 bytes/PMID: citing bool, target journal int32, research bool, count int64.
    # Reserve eight block sizes per worker for input, Arrow arrays and masks,
    # plus 2 GB for paper batches, grouping, allocator overhead and comparison.
    estimated = size * 14 + workers * BLOCK_BYTES * 8 + 2_000_000_000
    if estimated > MEMORY_LIMIT:
        raise MemoryError(f"Estimated working set {estimated / 1e9:.2f} GB exceeds 30 GB")
    citing_ok = np.zeros(size, dtype=bool)
    target_journal = np.full(size, -1, dtype=np.int32)
    target_research = np.zeros(size, dtype=bool)
    journals = {}
    seen = retracted = 0
    scanner = ds.dataset(path, format="parquet").scanner(
        columns=["pmid", "title", "year", "journal", "is_research"],
        filter=ds.field("year").isin([year - 2, year - 1, year]),
        batch_size=131072,
        batch_readahead=0,
        fragment_readahead=0,
        use_threads=False,
    )
    for batch in scanner.to_batches():
        seen += batch.num_rows
        pmids = batch.column("pmid").to_numpy(zero_copy_only=False)
        years = batch.column("year").to_numpy(zero_copy_only=False)
        if len(pmids) and (pmids.min() < 0 or pmids.max() >= size):
            raise ValueError("Invalid PMID or inconsistent Parquet statistics")
        excluded = pc.fill_null(
            pc.match_substring_regex(batch.column("title"), RETRACTED_PATTERN, ignore_case=True),
            False,
        ).to_numpy(zero_copy_only=False)
        retracted += int(excluded.sum())
        valid = ~excluded
        # A NULL journal never prevents a known, unretracted Y paper from citing.
        citing_ok[pmids[valid & (years == year)]] = True
        has_journal = batch.column("journal").is_valid().to_numpy(zero_copy_only=False)
        window = valid & has_journal & ((years == year - 1) | (years == year - 2))
        if not window.any():
            continue
        selected = batch.filter(pa.array(window))
        ids = selected.column("pmid").to_numpy(zero_copy_only=False)
        encoded = pc.dictionary_encode(selected.column("journal"))
        dictionary = encoded.dictionary.to_pylist()
        remap = np.fromiter(
            (journals.setdefault(name, len(journals)) for name in dictionary),
            dtype=np.int32,
            count=len(dictionary),
        )
        target_journal[ids] = remap[encoded.indices.to_numpy(zero_copy_only=False)]
        target_research[ids] = pc.fill_null(
            selected.column("is_research"), False
        ).to_numpy(zero_copy_only=False)
        check_memory()
    print(f"Relevant paper rows: {seen:,}; retracted by title: {retracted:,}", flush=True)
    print(f"Eligible citing papers: {int(citing_ok.sum()):,}", flush=True)
    return citing_ok, target_journal, target_research, journals


def csv_blocks(path):
    """Consume the file once, through EOF, keeping numeric records intact."""
    with path.open("rb", buffering=8 * 1024 * 1024) as stream:
        header = stream.readline().strip().lstrip(b"\xef\xbb\xbf")
        if header != b"citing,referenced":
            raise ValueError(f"Unexpected raw CSV header: {header!r}")
        while True:
            block = stream.read(BLOCK_BYTES)
            if not block:
                break
            if not block.endswith(b"\n"):
                block += stream.readline()
            yield block


def eligible_targets(block, citing_ok, target_journal):
    table = csv.read_csv(
        pa.BufferReader(block),
        read_options=csv.ReadOptions(
            column_names=["citing", "referenced"], use_threads=False, block_size=len(block)
        ),
        convert_options=csv.ConvertOptions(
            column_types={"citing": pa.int64(), "referenced": pa.int64()}
        ),
    )
    source = pc.fill_null(table.column("citing"), -1).to_numpy(zero_copy_only=False)
    target = pc.fill_null(table.column("referenced"), -1).to_numpy(zero_copy_only=False)
    size = len(citing_ok)
    if len(source) and source.min() >= 0 and source.max() < size:
        keep = citing_ok[source]
    else:
        keep = (source >= 0) & (source < size)
        keep[keep] = citing_ok[source[keep]]
    target = target[keep]
    target = target[(target >= 0) & (target < size)]
    target = target[target_journal[target] >= 0]
    return table.num_rows, target


def count_csv(path, citing_ok, target_journal, workers):
    citations = np.zeros(len(citing_ok), dtype=np.int64)
    rows = retained = 0
    last_report = time.monotonic()
    blocks = csv_blocks(path)
    with ThreadPoolExecutor(max_workers=workers) as executor:
        pending = deque()
        for _ in range(workers):
            block = next(blocks, None)
            if block is None:
                break
            pending.append(executor.submit(eligible_targets, block, citing_ok, target_journal))
        while pending:
            batch_rows, targets = pending.popleft().result()
            rows += batch_rows
            retained += len(targets)
            # Only this thread mutates the array; repeated indices accumulate.
            np.add.at(citations, targets, 1)
            block = next(blocks, None)
            if block is not None:
                pending.append(executor.submit(eligible_targets, block, citing_ok, target_journal))
            if time.monotonic() - last_report >= 15:
                print(f"CSV progress: {rows:,} rows; {retained:,} retained links", flush=True)
                last_report = time.monotonic()
                check_memory()
    check_memory()
    print(f"CSV rows read through EOF: {rows:,}", flush=True)
    print(f"Retained citation links: {retained:,}", flush=True)
    return citations


def aggregate(citations, target_journal, target_research, journals):
    n = len(journals)
    targets = np.flatnonzero(target_journal >= 0)
    research = targets[target_research[targets]]
    all_counts = np.zeros(n, dtype=np.int64)
    research_counts = np.zeros(n, dtype=np.int64)
    np.add.at(all_counts, target_journal[targets], citations[targets])
    np.add.at(research_counts, target_journal[research], citations[research])
    items = np.bincount(target_journal[research], minlength=n)

    # Uncited research items stay in items, but cannot increase h. Rank each
    # journal's positive citation counts from highest to lowest, then retain
    # the largest rank no greater than the corresponding citation count.
    cited_research = research[citations[research] > 0]
    groups = target_journal[cited_research]
    values = citations[cited_research]
    order = np.lexsort((-values, groups))
    groups, values = groups[order], values[order]
    h = np.zeros(n, dtype=np.int64)
    if len(groups):
        starts = np.r_[0, np.flatnonzero(groups[1:] != groups[:-1]) + 1]
        lengths = np.diff(np.r_[starts, len(groups)])
        ranks = np.arange(len(groups)) - np.repeat(starts, lengths) + 1
        qualifies = values >= ranks
        np.maximum.at(h, groups[qualifies], ranks[qualifies])
    return {
        name: (int(all_counts[index]), int(research_counts[index]), int(items[index]), int(h[index]))
        for name, index in journals.items() if items[index] > 0
    }


def compare(recounted, path, year):
    table = pq.read_table(
        path, columns=["journal", "year", *METRICS],
        filters=[("year", "=", year)], use_threads=False,
    )
    reported = {}
    for row in table.to_pylist():
        journal = row["journal"]
        if journal in reported:
            raise ValueError(f"Duplicate journal/year in measures: {journal!r}, {year}")
        reported[journal] = tuple(row[column] for column in METRICS)
    keys = set(recounted) | set(reported)
    common = set(recounted) & set(reported)
    missing = set(recounted) - set(reported)
    extra = set(reported) - set(recounted)
    print(f"Year: {year}")
    print(f"Journals compared: {len(keys):,} (present in both: {len(common):,})")
    print(f"Missing from measures: {len(missing):,}; extra in measures: {len(extra):,}")
    any_difference = False
    for index, column in enumerate(METRICS):
        differences = [
            name for name in keys
            if name not in recounted or name not in reported
            or recounted[name][index] != reported[name][index]
        ]
        print(f"{column} differences: {len(differences):,}")
        any_difference |= bool(differences)
        for name in sorted(differences, key=repr)[:3]:
            left = recounted[name][index] if name in recounted else "missing"
            right = reported[name][index] if name in reported else "missing"
            print(f"  {name!r}: recount={left}, measures={right}")
    return any_difference


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=RAW_CSV)
    parser.add_argument("--papers", type=Path, default=ROOT / "data/papers2.parquet")
    parser.add_argument("--measures", type=Path, default=ROOT / "data/measures.parquet")
    parser.add_argument("--year", type=int, default=2024)
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=8)
    args = parser.parse_args(argv)
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    started = time.monotonic()
    paths = (args.csv, args.papers, args.measures)
    fingerprints = {path: (path.stat().st_size, path.stat().st_mtime_ns) for path in paths}
    print(f"CSV workers: {args.workers}; memory limit: 30 GB", flush=True)
    citing_ok, target_journal, target_research, journals = paper_lookups(
        args.papers, args.year, args.workers
    )
    counts = count_csv(args.csv, citing_ok, target_journal, args.workers)
    recounted = aggregate(counts, target_journal, target_research, journals)
    different = compare(recounted, args.measures, args.year)
    for path, fingerprint in fingerprints.items():
        if (path.stat().st_size, path.stat().st_mtime_ns) != fingerprint:
            raise RuntimeError(f"Input changed during recount: {path}")
    check_memory()
    print(f"Elapsed: {time.monotonic() - started:.2f}s; peak RSS: {peak_rss_bytes() / 1e9:.2f} GB")
    return int(different)


if __name__ == "__main__":
    sys.exit(main())

"""Inspect source schema with the same checksummed downloader as the corpus build.

Run from the project root: uv run python scripts/inspect_metadata.py
"""

import argparse
import json
from collections import Counter
from pathlib import Path

import pyarrow.parquet as parquet
from pypdf import PdfReader

from adalat_agent.config import load_configs
from adalat_agent.data.download import Downloader
from adalat_agent.data.metadata import load_candidates

config = load_configs().data
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--sample-pdf", action="store_true")
parser.add_argument("--all-years", action="store_true")
args = parser.parse_args()
with Downloader(
    Path.cwd(),
    Path(config.paths.raw),
    Path(config.paths.download_manifest),
    config.source.bucket,
    config.source.region,
) as downloader:
    if args.all_years:
        candidates, failures, counts = load_candidates(downloader, config)
        print("Metadata rows:", counts)
        print("Topic-eligible candidates:", dict(Counter(item.area for item in candidates)))
        print("Metadata failures:", failures[:10], "total:", len(failures))
        raise SystemExit(0)
    path = downloader.fetch("metadata/parquet/year=2020/metadata.parquet", "metadata")
    table = parquet.ParquetFile(path).read()
    print(table.schema)
    print(f"Rows: {table.num_rows}")
    for row in table.slice(0, 3).to_pylist():
        print({key: str(value)[:600] for key, value in row.items() if key != "raw_html"})
    if args.sample_pdf:
        index_path = downloader.fetch(
            "data/tar/year=2020/english/english.index.json", "archive_index"
        )
        index = json.loads(index_path.read_text())
        print("Archive index preview:", str(index)[:3000])
        row = next(
            r
            for r in table.to_pylist()
            if "bail" in r["raw_html"].lower() and r["path"] != "2020_2_1_131"
        )
        print("PDF metadata path:", row["path"])
        return_files = index.get("files", [])
        if not return_files:
            return_files = [f for part in index.get("parts", []) for f in part.get("files", [])]
        print("Sample archive files:", str(return_files)[:500])
        filename = next(f for f in return_files if row["path"] in str(f))
        key = f"data/pdf/year=2020/english/{filename}"
        path = downloader.fetch(key, "judgment_pdf")
        reader = PdfReader(path)
        print(row["title"], key, f"pages={len(reader.pages)}")
        for page in reader.pages[:5]:
            print("--- PAGE ---")
            print(page.extract_text()[:9000])

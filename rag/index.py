"""build_index(parser): embed every page of one parser's output and write data/index/<parser>.lance once.

Run: python -m rag.index <parser>
"""
import json
import shutil
import sys
from datetime import timedelta
from pathlib import Path

import lancedb
import numpy as np
from lancedb.index import FTS

from rag import llm

INDEX_DIR = Path("data/index")
PARSED = Path("data/parsed")


def write_table(name, rows):
    """Delete and write once: appending or overwriting in place leaves old files behind (up to 28 files, 36 MB)."""
    shutil.rmtree(INDEX_DIR / f"{name}.lance", ignore_errors=True)
    tbl = lancedb.connect(INDEX_DIR).create_table(name, rows)
    tbl.create_index("text", config=FTS(with_position=True))  # positions let a fully quoted question work
    tbl.optimize(cleanup_older_than=timedelta(0))
    return tbl


def build_index(parser):
    pages = [json.loads(line) for f in sorted((PARSED / parser).glob("*.jsonl")) for line in f.read_text().splitlines()]
    bad = [p for p in pages if p["error"]]
    if bad:
        raise SystemExit(f"{len(bad)} pages have errors, for example {bad[0]['doc_id']} page {bad[0]['page']}. Fix them first.")
    vectors = []
    for i in range(0, len(pages), 100):
        vectors += llm.embed([p["text"] for p in pages[i : i + 100]])
    rows = [{k: p[k] for k in ("doc_id", "page", "doc_title", "slide_title", "text")} | {"vector": np.asarray(v, dtype=np.float32)}
            for p, v in zip(pages, vectors, strict=True)]
    tbl = write_table(parser, rows)
    print(f"{parser}: {tbl.count_rows()} pages indexed")


if __name__ == "__main__":
    build_index(sys.argv[1])

"""The ViDoRe V3 Pharmaceuticals dataset: page map, titles, questions and evidence pages.

Run `python -m rag.dataset fetch` once to write corpus_map.csv and corpus_ocr.parquet.
"""
import functools
import io
import sys
from pathlib import Path

import pandas as pd

DATA = Path("data/vidore_pharma")
REVISION = "262e203d7c59"  # the README pins this revision for end-to-end evaluation
CORPUS_URL = f"https://huggingface.co/datasets/vidore/vidore_v3_pharmaceuticals/resolve/{REVISION}/corpus/"
CORPUS_FILES = ["test-00000-of-00002.parquet", "test-00001-of-00002.parquet"]


def page_map(corpus: pd.DataFrame) -> pd.DataFrame:
    """corpus_id → doc_id and PDF page counted from 1. The dataset counts pages from 0."""
    out = corpus[["corpus_id", "doc_id"]].assign(page=corpus["page_number_in_doc"] + 1)
    return out.sort_values("corpus_id").reset_index(drop=True)


class _RangeFile(io.RawIOBase):
    """A seekable file over an HTTP URL that reads with Range requests, so only the needed columns download."""

    def __init__(self, url):
        import requests

        self.session = requests.Session()
        head = self.session.head(url, allow_redirects=True)
        self.url, self.size, self.pos = head.url, int(head.headers["Content-Length"]), 0

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = {0: offset, 1: self.pos + offset, 2: self.size + offset}[whence]
        return self.pos

    def readinto(self, b):
        n = min(len(b), self.size - self.pos)
        if n <= 0:
            return 0
        data = self.session.get(self.url, headers={"Range": f"bytes={self.pos}-{self.pos + n - 1}"}).content
        b[: len(data)] = data
        self.pos += len(data)
        return len(data)


def fetch():
    """Read the non-image corpus columns (about 9 MB of 751 MB) and write the page map and the OCR text."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    cols = ["corpus_id", "doc_id", "page_number_in_doc", "markdown"]
    tables = [pq.ParquetFile(io.BufferedReader(_RangeFile(CORPUS_URL + f), 1 << 20)).read(columns=cols) for f in CORPUS_FILES]
    corpus = pa.concat_tables(tables).to_pandas().sort_values("corpus_id").reset_index(drop=True)
    m = page_map(corpus)
    m.to_csv(DATA / "corpus_map.csv", index=False)
    m.assign(markdown=corpus["markdown"]).to_parquet(DATA / "corpus_ocr.parquet", index=False)
    print(f"{len(m)} pages, {m.doc_id.nunique()} documents")


def pdf_path(doc_id: str) -> Path:
    return DATA / "pdfs" / f"{doc_id}.pdf"


@functools.cache
def corpus_map() -> dict[int, tuple[str, int]]:
    m = pd.read_csv(DATA / "corpus_map.csv")
    return {int(r.corpus_id): (r.doc_id, int(r.page)) for r in m.itertuples()}


@functools.cache
def doc_types() -> dict[str, str]:
    """doc_id → "slides" or "book"."""
    m = pd.read_parquet(DATA / "documents_metadata/test-00000-of-00001.parquet")
    return dict(zip(m.doc_id, m.doc_type))


@functools.cache
def doc_titles() -> dict[str, str]:
    t = pd.read_csv(DATA / "doc_titles.csv")
    return dict(zip(t.doc_id, t.title))


@functools.cache
def questions(generator="human") -> tuple[dict, ...]:
    """The 182 human-written English queries, or with "sdg" the 182 machine-written ones, each with its evidence pages: {(doc_id, page): grade 1 or 2}."""
    q = pd.read_parquet(DATA / "queries/test-00000-of-00001.parquet")
    q = q[(q.query_generator == generator) & (q.language == "english")]
    qrels = pd.read_parquet(DATA / "qrels/test-00000-of-00001.parquet")
    pages = corpus_map()
    evidence = {}
    for r in qrels.itertuples():
        evidence.setdefault(int(r.query_id), {})[pages[int(r.corpus_id)]] = int(r.score)
    return tuple(
        {"query_id": int(r.query_id), "kind": "labelled", "question": r.query, "gold": r.answer, "evidence": evidence[int(r.query_id)]}
        for r in q.itertuples()
    )


if __name__ == "__main__" and sys.argv[1:] == ["fetch"]:
    fetch()

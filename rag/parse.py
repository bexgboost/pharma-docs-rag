"""parse(doc_id, parser) → one record per PDF page. Run: python -m rag.parse <parser>"""
import ctypes
import functools
import io
import json
import re
import sys
import threading
from pathlib import Path

import pandas as pd
import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c

from rag import dataset

# pypdfium2 is not thread-safe: parallel calls crash the whole process. Every call holds this lock.
PDFIUM_LOCK = threading.Lock()
PARSED = Path("data/parsed")
GENERIC = re.compile(r"^(slide( number)? \d+|powerpoint presentation)?$", re.I)


@functools.lru_cache(maxsize=256)
def page_image(doc_id, page, width=800) -> bytes:
    """One PDF page (counted from 1) as JPEG bytes, `width` pixels wide, for the app. 256 pages take about 30 MB."""
    with PDFIUM_LOCK:
        pdf = pdfium.PdfDocument(dataset.pdf_path(doc_id))
        p = pdf[page - 1]
        img = p.render(scale=width / p.get_width()).to_pil().convert("RGB")
        p.close()
        pdf.close()
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85)
    return buf.getvalue()


def clean(text: str) -> str:
    text = text.replace("\r\n", "\n")
    text = re.sub(r"[￾\x02]\n?", "", text)  # hyphenation mark at a line break: join the word
    text = text.replace("", "•")  # Wingdings bullet
    text = re.sub(r"[  - ]", " ", text)
    return text.strip()


def _largest_font_text(page, textpage) -> str:
    found = []
    for obj in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_TEXT], max_depth=15):
        size = ctypes.c_float()
        pdfium_c.FPDFTextObj_GetFontSize(obj.raw, ctypes.byref(size))
        m = obj.get_matrix()
        n = pdfium_c.FPDFTextObj_GetText(obj.raw, textpage.raw, None, 0)
        buf = ctypes.create_string_buffer(n)
        pdfium_c.FPDFTextObj_GetText(obj.raw, textpage.raw, ctypes.cast(buf, ctypes.POINTER(ctypes.c_ushort)), n)
        text = buf.raw[: n - 2].decode("utf-16-le", "replace").strip()
        if text:
            found.append((round(size.value * abs(m.d or m.a), 1), text))
    if not found:
        return ""
    top = max(s for s, _ in found)
    return " ".join(t for s, t in found if s >= top - 0.5)


def slide_titles(pdf, doc_id) -> dict[int, str]:
    """PDF page → title. Call with PDFIUM_LOCK held.

    Slides: the top-level outline title, unless it is missing or generic; then the largest-font text.
    Books: the heading path at the page, from the outline ("Chapter 6: ... > References"), as Docling's chunker does.
    """
    toc = [(b.level, b.get_title(), d.get_index() + 1)
           for b in pdf.get_toc() if (d := b.get_dest()) is not None and d.get_index() is not None]
    titles = {}
    if dataset.doc_types()[doc_id] == "book":
        one_top = sum(level == 0 for level, _, _ in toc) == 1  # then the top entry is the book's own title
        starts = {}
        for level, t, p in toc:
            if not (one_top and level == 0):
                starts.setdefault(p, []).append((level, clean(t)))
        path = {}
        for p in range(1, len(pdf) + 1):
            for level, t in starts.get(p, []):  # outline order, so the last entry on a page wins
                path = {k: v for k, v in path.items() if k < level} | {level: t}
            titles[p] = " > ".join(path[k] for k in sorted(path))
        return titles
    outline = {}
    for level, t, p in toc:
        if level == 0:
            outline.setdefault(p, clean(t))
    for p in range(1, len(pdf) + 1):
        t = outline.get(p, "")
        if GENERIC.match(t):
            page = pdf[p - 1]
            t = clean(_largest_font_text(page, page.get_textpage()))
        titles[p] = t[:150]
    return titles


@functools.cache
def _ocr() -> dict[tuple[str, int], str]:
    df = pd.read_parquet(dataset.DATA / "corpus_ocr.parquet")
    return {(r.doc_id, int(r.page)): r.markdown or "" for r in df.itertuples()}


def parse(doc_id, parser):
    with PDFIUM_LOCK:
        pdf = pdfium.PdfDocument(dataset.pdf_path(doc_id))
        titles = slide_titles(pdf, doc_id)
        if parser == "text_layer":
            bodies = {i + 1: clean(pdf[i].get_textpage().get_text_range()) for i in range(len(pdf))}
        pdf.close()  # closes its pages too, inside the lock
    if parser == "dataset_ocr":
        bodies = {p: clean(_ocr()[doc_id, p]) for p in titles}
    elif parser != "text_layer":
        raise ValueError(f"unknown parser {parser}")
    title = dataset.doc_titles()[doc_id]
    return [
        {"doc_id": doc_id, "page": p, "doc_title": title, "slide_title": titles[p],
         "text": f"# {title} | PDF page {p} | {titles[p]}\n\n{body}", "parser": parser, "error": None}
        for p, body in sorted(bodies.items())
    ]


if __name__ == "__main__":
    parser = sys.argv[1]
    out = PARSED / parser
    out.mkdir(parents=True, exist_ok=True)
    total = 0
    for doc_id in sorted(dataset.doc_types()):
        recs = parse(doc_id, parser)
        (out / f"{doc_id}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs))
        total += len(recs)
    print(f"{parser}: {total} pages")

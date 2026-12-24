"""The 20-page parser test (decisions.md, Parsing 1 and 2): each parser reads the same 20 pages, and a script scores the text against fixed checks.

uv run python -m evals.parser_test run text_layer | dataset_ocr | gemini
HF_HOME=<folder> uv run --with mlx-vlm --with torch --with torchvision python -m evals.parser_test run lighton
HF_HOME=<folder> uv run --with 'docling[ocrmac]' --with mlx-vlm python -m evals.parser_test run docling
HF_HOME=<folder> uv run --with transformers==5.14.1 --with torchvision==0.26.0 --with timm==1.0.22 --with beautifulsoup4 python -m evals.parser_test run nemotron
uv run python -m evals.parser_test score    scores the saved outputs again; no parser runs

The checks are in evals/parser_checks.jsonl; they were written before any parser ran. A run skips the pages it already has.
A local model runs in a child process with a memory cap, and this process stops it when free memory falls under 25%.
"""
import base64
import html
import io
import json
import re
import statistics
import subprocess
import sys
import tempfile
import time
import unicodedata
from pathlib import Path

CHECKS = Path("evals/parser_checks.jsonl")
OUT = Path("results/parser_test.json")
LOCAL = ("lighton", "docling", "nemotron")
MIN_FREE = 25  # percent of system memory
GAP = 12  # characters allowed between two items of a row: separators, a footnote star, "th" after a date

GEMINI = "google/gemini-3-flash-preview"
PROMPT = """Convert this PDF page to markdown.
Keep all text in reading order, word for word. Write tables as markdown tables.
Write each chart as a markdown table with every data point: one row per label on the axis, one column per series. When a value has no printed number, read it from the axis. Under it, write one line with the main point of the chart.
Write a diagram as text that keeps which label belongs to which value.
Return only the markdown."""


def pages():
    return [json.loads(line) for line in CHECKS.read_text().splitlines()]


# ---- scoring ----

def norm(text):
    """Plain text: no tags, markdown marks or line breaks, one kind of dash and quote, lower case."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    text = unicodedata.normalize("NFKC", text).replace("\\$", "$")
    text = re.sub(r"[‐‑‒–—−]", "-", text).replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", re.sub(r"[*_`#|]", " ", text)).strip().lower()


def tables(text):
    """Every HTML or markdown table as rows of cells."""
    out = [[re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S | re.I) for r in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S | re.I)]
           for t in re.findall(r"<table.*?</table>", text, re.S | re.I)]
    block = []
    for line in [*text.splitlines(), ""]:
        if line.strip().startswith("|"):
            if not set(line.strip()) <= set("|-: "):
                block.append(line.strip().strip("|").split("|"))
        elif block:
            out.append(block)
            block = []
    return [[[norm(c) for c in row] for row in t] for t in out]


def _key(s):
    return re.sub(r"[^a-z0-9]", "", s)


def _equal(cell, want, tol):
    m = re.search(r"-?\d[\d.,]*", cell)
    if not m:
        return False
    digits = m.group().rstrip(".,")
    if not tol and re.sub(r"\D", "", digits) == re.sub(r"\D", "", str(want)):  # 2,983.458 and 256,34 use other separators
        return True
    try:
        return abs(float(digits.replace(",", "")) - want) <= tol
    except ValueError:
        return False


def _row(text, items):
    """The items in order, with only separators between them."""
    return re.search(rf".{{0,{GAP}}}?".join(_item(i) for i in items), text) is not None


def _item(s):
    s = norm(s)
    end = r"(?!\d)" if s[-1].isdigit() else ""  # "Nov 23" also matches "Nov 23rd", but 5 does not match 51
    words = r"\s*".join(re.escape(w) for w in s.split())  # "N = 113" is also written "N=113"
    return rf"(?<![a-z0-9]){words}{end}"


def _value(text, c):
    """A table cell holds the value, and its row or column names the label and the series. Or one short line of text says it."""
    names = [_key(norm(n)) for n in (c["label"], c["series"]) if n]
    for t in tables(text):
        for i, row in enumerate(t):
            for j, cell in enumerate(row):
                if not _equal(cell, c["value"], c.get("tol", 0)):
                    continue
                around = row[:2] + [x for x in row if not re.search(r"\d", x)] + [t[k][j] for k in (0, 1) if k < i and j < len(t[k])]
                around = " ".join(_key(x) for n, x in enumerate(around) if not (n == j and n < 2))
                if all(n in around for n in names):
                    return True
    for line in text.splitlines():
        line = norm(line)
        if len(line) <= 80 and all(n in _key(line) for n in names):
            rest = line.replace(norm(c["label"]), " ")
            if any(_equal(x, c["value"], c.get("tol", 0)) for x in re.findall(r"\d[\d.,]*", rest)):
                return True
    return False


def passes(text, c):
    if "text" in c:
        return _key(norm(c["text"])) in _key(norm(text))  # letters and digits only: spacing and hyphenation do not count
    return _row(norm(text), c["row"]) if "row" in c else _value(text, c)


def score(out):
    for name, p in out.items():
        kinds, total = {}, [0, 0]
        for q in pages():
            got = p["pages"].get(f"{q['doc_id']}|{q['page']}")
            if got is None:
                continue
            got["passed"] = [passes(got["text"], c) for c in q["checks"]]
            for t in (kinds.setdefault(q["kind"], [0, 0]), total):
                t[0] += sum(got["passed"])
                t[1] += len(got["passed"])
        secs, costs = [x["seconds"] for x in p["pages"].values()], [x["cost"] for x in p["pages"].values()]
        p["summary"] = {"pages": len(p["pages"]), "passed": total[0], "checks": total[1], "by_kind": kinds,
                        "seconds_per_page": round(statistics.median(secs), 2), "cost_per_page": round(statistics.mean(costs), 5)}
    return out


# ---- parsers: each one is a generator of (page, text, seconds, cost) ----

def _png(doc_id, page):
    """400 DPI, at most 2,048 pixels on the long side, as the LightOnOCR card advises. Every vision parser gets the same image."""
    import pypdfium2 as pdfium

    from rag import dataset
    from rag.parse import PDFIUM_LOCK

    with PDFIUM_LOCK:
        pdf = pdfium.PdfDocument(dataset.pdf_path(doc_id))
        img = pdf[page - 1].render(scale=400 / 72).to_pil().convert("RGB")
        pdf.close()
    img.thumbnail((2048, 2048))
    return img


def saved(parser, todo):
    """The parsers the project already ran: read their page records."""
    for q in todo:
        rows = map(json.loads, Path("data/parsed", parser, f"{q['doc_id']}.jsonl").read_text().splitlines())
        yield q, next(r["text"] for r in rows if r["page"] == q["page"]).split("\n\n", 1)[1], 0.0, 0.0


def gemini(todo):
    from rag import llm

    for q in todo:
        buf = io.BytesIO()
        _png(q["doc_id"], q["page"]).save(buf, "PNG")
        url = f"data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}"
        text, meta, _ = llm.call(GEMINI, [{"role": "user", "content": [{"type": "text", "text": PROMPT}, {"type": "image_url", "image_url": {"url": url}}]}],
                                 effort="minimal")
        yield q, text, meta["seconds"], meta["cost"]


def lighton(todo):
    import mlx.core as mx
    from huggingface_hub import snapshot_download
    from mlx_vlm import convert, generate, load
    from mlx_vlm.prompt_utils import apply_chat_template

    mx.set_memory_limit(8 * 2**30)
    src = snapshot_download("lightonai/LightOnOCR-3-0.8B", revision="36d8636925327c671bd8e479c517a004f7566bd9")
    path = Path(src).parent / "mlx"
    if not path.exists():
        convert(src, mlx_path=str(path))  # the official weights, not a community copy
    model, processor = load(str(path))
    prompt = apply_chat_template(processor, model.config, "grounding", num_images=1)
    for q in todo:
        with tempfile.NamedTemporaryFile(suffix=".png") as f:
            _png(q["doc_id"], q["page"]).save(f.name)
            start = time.perf_counter()
            text = generate(model, processor, prompt, image=[f.name], max_tokens=4096, temperature=0.2, verbose=False).text
        yield q, text, time.perf_counter() - start, 0.0


def docling(todo):
    import mlx.core as mx
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.chart_extraction_options import ChartExtractionVlmEngineOptions
    from docling.datamodel.pipeline_options import OcrMacOptions, PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    from rag import dataset

    mx.set_memory_limit(8 * 2**30)
    opts = PdfPipelineOptions(do_chart_extraction=True, generate_picture_images=True,
                              ocr_options=OcrMacOptions(),  # macOS's own OCR for text in images; the default engine's model file did not load
                              chart_extraction_options=ChartExtractionVlmEngineOptions.from_preset("granite_vision_v4_mlx"))
    conv = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)})
    for q in todo:
        start = time.perf_counter()
        doc = conv.convert(dataset.pdf_path(q["doc_id"]), page_range=(q["page"], q["page"])).document
        yield q, doc.export_to_markdown(traverse_pictures=True), time.perf_counter() - start, 0.0


def nemotron(todo):
    """On the CPU: on the Mac's GPU it needs more than 12 GB for one page."""
    import torch
    from huggingface_hub import snapshot_download
    from transformers import AutoModel, AutoProcessor, GenerationConfig

    repo, rev = "nvidia/Nemotron-3.5-Parse", "e7ea79242a87ea0ad3919b672bfedb429a683206"  # its remote code was read at this revision
    sys.path.insert(0, snapshot_download(repo, revision=rev, ignore_patterns=["assets/*", "dflash2/*"]))
    from nemotron_parse.postprocessing import postprocess_document

    model = AutoModel.from_pretrained(repo, revision=rev, trust_remote_code=True, dtype=torch.float32).eval()  # bfloat16 uses one CPU core here
    processor = AutoProcessor.from_pretrained(repo, revision=rev, trust_remote_code=True)
    config = GenerationConfig.from_pretrained(repo, revision=rev)
    config.max_new_tokens = 4096  # as for LightOnOCR
    prompt = "</s><s><predict_bbox><predict_classes><output_markdown><predict_text_in_pic>"
    for q in todo:
        img = _png(q["doc_id"], q["page"])
        start = time.perf_counter()
        with torch.inference_mode():
            ids = model.generate(**processor(images=[img], text=prompt, return_tensors="pt", add_special_tokens=False), generation_config=config)
        raw = processor.batch_decode(ids, skip_special_tokens=False)[0]
        yield q, postprocess_document(raw, image_size=img.size)["markdown"], time.perf_counter() - start, 0.0


def _load():
    return json.loads(OUT.read_text()) if OUT.exists() else {}


def _save(out):
    OUT.write_text(json.dumps(score(out), indent=1, ensure_ascii=False))


def run(name):
    """Runs one parser on the pages it does not have yet and writes each page at once."""
    todo = [q for q in pages() if f"{q['doc_id']}|{q['page']}" not in _load().get(name, {}).get("pages", {})]
    reader = {"gemini": gemini, "lighton": lighton, "docling": docling, "nemotron": nemotron}.get(name, lambda t: saved(name, t))
    for q, text, seconds, cost in reader(todo) if todo else ():
        out = _load()
        out.setdefault(name, {"pages": {}})["pages"][f"{q['doc_id']}|{q['page']}"] = {"text": text, "seconds": round(seconds, 2), "cost": cost}
        _save(out)
        print(f"{name} {q['doc_id']} p. {q['page']}: {seconds:.1f} s", flush=True)


def free_memory():
    """Free system memory in percent, as macOS reports it."""
    text = subprocess.run(["memory_pressure"], capture_output=True, text=True).stdout
    return int(re.search(r"free percentage: (\d+)%", text).group(1))


def guarded(name):
    """A local model in a child process, so a stop frees its memory at once."""
    import os

    env = {**os.environ, "PYTORCH_MPS_HIGH_WATERMARK_RATIO": "0.45", "PYTORCH_MPS_LOW_WATERMARK_RATIO": "0.35"}
    child = subprocess.Popen([sys.executable, "-m", "evals.parser_test", "child", name], env=env)
    lowest = 100
    while child.poll() is None:
        lowest = min(lowest, free_memory())
        if lowest < MIN_FREE:
            child.kill()
            raise SystemExit(f"stopped {name}: free memory fell to {lowest}%")
        time.sleep(2)
    print(f"{name} ended with code {child.returncode}; lowest free memory {lowest}%")


if __name__ == "__main__":
    command, *rest = sys.argv[1:]
    if command == "run":
        (guarded if rest[0] in LOCAL else run)(rest[0])
    elif command == "child":
        run(rest[0])
    if command != "child" and OUT.exists():
        results = _load()
        _save(results)
        for parser, r in results.items():
            print(parser, json.dumps(r["summary"]))

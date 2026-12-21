"""Median and 95th-percentile chat times on the deployed app, measured two ways (decisions.md, App 10).

uv run --with playwright python -m evals.speed <app-url> <gcp-project>    writes results/speed.json

A headless browser asks the first 20 questions with the default model, each in a new chat, so no follow-up rewrite runs.
- browser: when the status line, the pages, the first answer word and the end show on screen, from the press of Enter.
  It includes the network from wherever the command runs.
- server: the step times each turn logs on Cloud Run, read back from the logs. They leave out the network.
The project ID is an argument, so it never goes into the repo.
"""
import json
import statistics
import subprocess
import sys
import time
from datetime import date, datetime, timezone

from evals.run import RESULTS
from rag import dataset
from rag.chat import DEFAULT_MODEL

N = 20
# Marks a step the first time the last chat message shows it. The status line names each step (views/chat.py, ask_live).
WATCH = """() => {
  const t0 = performance.now();
  window.__t = {};
  const mark = k => { if (!(k in window.__t)) window.__t[k] = (performance.now() - t0) / 1000; };
  window.__obs = new MutationObserver(() => {
    const msgs = document.querySelectorAll('[data-testid="stChatMessage"]');
    const t = msgs.length ? msgs[msgs.length - 1].innerText : "";
    if (/Searching|Reading|Writing the answer|Answered in|Stopped/.test(t)) mark("status");
    if (/Reading \\d+ pages|Writing the answer|Answered in/.test(t)) mark("pages");
    if (/Writing the answer|Answered in/.test(t)) mark("first_word");
    if (/Answered in|Stopped/.test(t)) mark("full_answer");
  });
  window.__obs.observe(document.body, {subtree: true, childList: true, characterData: true});
}"""


def summarize(rows):
    out = {"turns": len(rows)}
    for step in dict.fromkeys(k for r in rows for k in r):
        xs = [r[step] for r in rows if r.get(step) is not None]
        p95 = statistics.quantiles(xs, n=20, method="inclusive")[-1] if len(xs) > 1 else (xs or [None])[0]
        out[step] = {"median": round(statistics.median(xs), 2), "p95": round(p95, 2)} if xs else None
    return out


def browser_times(url):
    from playwright.sync_api import sync_playwright  # not a project dependency: run with `uv run --with playwright`

    rows = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1400, "height": 1000})
        page.goto(url)
        box = page.locator('[data-testid="stChatInputTextArea"]')
        box.wait_for(timeout=120_000)
        for q in dataset.questions()[:N]:
            if page.get_by_role("button", name="New chat").count():
                page.get_by_role("button", name="New chat").click()
                page.wait_for_function("() => !document.querySelector('[data-testid=\"stChatMessage\"]')")
            box.fill(q["question"])
            page.evaluate(WATCH)
            box.press("Enter")
            page.wait_for_function("() => 'full_answer' in window.__t", timeout=120_000)
            t = page.evaluate("() => { window.__obs.disconnect(); return window.__t; }")
            rows.append({k: round(t.get(k), 2) if t.get(k) is not None else None for k in ("status", "pages", "first_word", "full_answer")})
            print(len(rows), rows[-1], flush=True)
        b.close()
    return rows


def server_times(project, since):
    log = subprocess.run(["gcloud", "logging", "read", f'resource.type="cloud_run_revision" AND jsonPayload.turn_times:* AND timestamp>="{since}"',
                          "--project", project, "--format=json"], capture_output=True, text=True, check=True).stdout
    return [x["jsonPayload"]["turn_times"] for x in json.loads(log) if x["jsonPayload"]["model"] == DEFAULT_MODEL]


def main(url, project):
    since = datetime.now(timezone.utc).isoformat()
    browser = browser_times(url.rstrip("/"))
    time.sleep(30)  # the log lines reach Cloud Logging a few seconds after the turn
    out = {"measured": date.today().isoformat(), "model": DEFAULT_MODEL,
           "browser": summarize(browser), "server": summarize(server_times(project, since))}
    (RESULTS / "speed.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

"""Evaluations: how good the live chat is, the test against overfitting, then the metrics of every setup, the checks on the judges
and a drill-down to each answer (decisions.md, App 5).
The metrics are three tables with short column names, so each fits the page width without a sideways scroll."""
import altair as alt
import pandas as pd
import streamlit as st

from evals import faithfulness as fa
from evals import judge as jd
from evals import report
from evals.run import HAIKU, SETUPS, models
from rag import chat, dataset
from rag.chat import md

SHARES = ["pass rate", "citation match", "refusal (far)", "refusal (near miss)", "faithful answers", "cited sentences", "supported when cited"]
LIVE = next(n for n, s in SETUPS.items() if s == {"kind": "rag", **chat.SETUP})
# Fill and label colour per outcome: two blues for right, grey for a refusal, orange for wrong
OUTCOME_COLOURS = {"light": (["#1b64be", "#84b9f3", "#b9b9b4", "#eb6834"], ["white", "black", "black", "black"]),
                   "dark": (["#6aabf1", "#1757ac", "#707070", "#d95926"], ["black", "white", "white", "white"])}
LABELS = {"supported": ":green-badge[supported]", "other_page": ":orange-badge[wrong citation]", "unsupported": ":red-badge[unsupported]",
          "no_claim": ":gray-badge[no claim]"}
NO_ANSWER = {"unanswerable_far": "It is far from the documents.", "unanswerable_near": "It is a near miss: the topic is covered, but no page holds the fact."}


@st.cache_data
def load(name, kind=""):
    return report.load(name, kind)


@st.cache_data
def tables():
    return report.metrics(), report.retrieval(), report.best_recall(5), report.best_recall(10)


@st.cache_data
def agreements():
    return jd.agreement()[0], fa.agreement()[0]


def pct(label):
    return st.column_config.NumberColumn(label, format="%.1f%%")


def share(x):
    return f"{x[0]}/{x[1]} (95% range {x[2]:.0%} to {x[3]:.0%})"


def page(d, p, evidence):
    return f"{p}{'\u00a0✓' if (d, p) in evidence else ''}"  # no line break before the tick


def by_document(pairs, evidence):
    """"Title, p. 24 ✓, 25 ✓; Other title, p. 11": each title once."""
    docs = {}
    for d, p in pairs:
        docs.setdefault(d, []).append(page(d, p, evidence))
    return "; ".join(f"{dataset.doc_titles()[d]}, p. {', '.join(ps)}" for d, ps in docs.items())


def outcome_chart(shares):
    """One bar of 100% per question set, split by outcome, with each share printed in its part."""
    fills, inks = OUTCOME_COLOURS[st.context.theme.type or "light"]
    rows = []
    for name, by in shares.items():
        start = 0
        for n, (outcome, x) in enumerate(by.items()):
            rows.append({"questions": name, "outcome": outcome, "share": x, "start": start, "middle": start + x / 2, "end": start + x, "ink": inks[n]})
            start += x
    base = alt.Chart(pd.DataFrame(rows)).encode(
        y=alt.Y("questions:N", title=None, sort=list(shares), axis=alt.Axis(labelLimit=260, ticks=False, domain=False)),
        tooltip=[alt.Tooltip("questions:N"), alt.Tooltip("outcome:N"), alt.Tooltip("share:Q", format=".1%")])
    bars = base.mark_bar(size=28, cornerRadius=4, xOffset=1, x2Offset=-1).encode(
        x=alt.X("start:Q", axis=None, scale=alt.Scale(domain=[0, 1])), x2="end:Q",
        color=alt.Color("outcome:N", scale=alt.Scale(domain=report.OUTCOMES, range=fills),
                        legend=alt.Legend(title=None, orient="top", columns=2)))
    text = base.mark_text(fontWeight=600).encode(x="middle:Q", text=alt.Text("share:Q", format=".0%"), color=alt.Color("ink:N", scale=None))
    return (bars + text).properties(height=alt.Step(44))


answers, search_scores, best5, best10 = tables()
answers = answers.assign(**{c: answers[c] * 100 for c in SHARES})
st.title("Evaluations", anchor=False)
held = report.held_out().set_index("setup")["never used"]
new, old = report.outcomes(f"{LIVE}.held_out"), report.outcomes(LIVE)
st.markdown(f"**The live chat gives a fully correct answer to {held[report.LABELS[LIVE]]:.0f}% of 182 questions that were never used to tune it, "
            f"up from {held[report.LABELS['naive_rag']]:.0f}% for a plain RAG baseline. {new[report.OUTCOMES[3]]:.0%} of its answers are incorrect without a refusal.**")

st.subheader("What the live chat gets right and wrong", anchor=False)
shares = {"New questions": new, "Tuning questions": old}
st.altair_chart(outcome_chart(shares), width="stretch")
with st.expander("The numbers as a table", type="compact"):
    st.dataframe(pd.DataFrame(shares).mul(100).rename_axis("outcome"), column_config={c: pct(c) for c in shares})
live = load(LIVE)["summary"][HAIKU]
gold = load("gold_page_images")["summary"][HAIKU]
st.markdown(f"""
- **Most failures are incomplete answers or refusals, not false statements.** Do not use the chat for real decisions about medicines: some answers are still wrong.
- **When no page holds the answer, it says so.** It refused {live["refusal_rate_far"] * 10 + live["refusal_rate_near"] * 10:.0f} of 20 questions that the documents do not answer.
- **The benchmark is hard.** The best pipeline in the ViDoRe V3 paper scores 68.1% on these documents. With every correct page handed to it, the chat's own model passes {gold["pass_rate"]:.0%} of the tuning questions under the strict judge below.

"New questions" were never used to tune the chat; "Tuning questions" guided every choice. The chart uses the paper's own judge and prompt (GPT 5.2), because it separates partly correct from incorrect. The rest of the page uses a stricter judge that fails an answer when one point is missing.
""")

st.subheader("Is the system overfitted to its test questions?", anchor=False)
st.markdown("182 questions guided every choice, so a gain on them can be luck. The dataset holds 182 more, written by a model, that no choice used. "
            "They are harder. Pass rates with Claude Haiku 5.5 on both:")
st.dataframe(report.held_out().replace({"setup": {report.LABELS[LIVE]: f"{report.LABELS[LIVE]}: live"}}), hide_index=True, height="content",
             column_config={"tuned on": pct("used for tuning"), "never used": pct("never used")})
st.markdown("The large gains hold on the new questions. Small ones do not: the prompts that ask for complete answers, allow combined sources or ask for a source on every sentence looked better "
            "on the tuning questions and worse on the new ones, so the chat does not use them. The re-ranked page images lead the live setup by 3 points over both sets, "
            "which is within the sampling variation, and they are slower and cost more.")

st.subheader("Every setup", anchor=False)
st.markdown("Every setup answers the same 182 questions, written by people with gold answers, with three answer models. "
            "Two setups also run a stronger model, Claude Sonnet 5.6, and seven variants run only Claude Haiku 5.5: three of the re-ranked page images, and four with 15 pages and no re-ranker. "
            "The RAG setups also get 20 questions that no page answers. Each setup changes one thing, so the table shows what each change is worth.")

st.dataframe(answers, hide_index=True, height="content", placeholder="–",
             column_order=["setup", "model", "pass rate", "citation match", "refusal (far)", "refusal (near miss)"],
             column_config={"pass rate": pct("pass rate"), "citation match": pct("citation match"), "refusal (far)": pct("refusal, far"),
                            "refusal (near miss)": pct("refusal, near")})
chart = answers.pivot(index="setup", columns="model", values="pass rate").loc[answers.setup.unique()]
st.bar_chart(chart, horizontal=True, stack=False, sort=False, x_label="", y_label="pass rate (%)")  # in a horizontal chart, x is the setup axis
st.markdown("""
- **Pass rate:** the judge (`gemini-3.8-flash`) compares the answer with the gold answer. It passes only an answer that gives every point of the gold answer.
- **Citation match:** the share of cited pages that are evidence pages, over the answers that cite a page.
- **Refusal:** how often the model says the documents do not hold the answer, on 10 questions far from the documents and 10 near misses (a covered topic, a fact no page holds). Higher is better.
""")

st.subheader("Cost and time", anchor=False)
st.dataframe(answers, hide_index=True, height="content",
             column_order=["setup", "model", "cost per question ($)", "seconds per question", "errors"],
             column_config={"cost per question ($)": st.column_config.NumberColumn(format="%.4f"),
                            "seconds per question": st.column_config.NumberColumn(format="%.1f")})
st.markdown("The cost includes the judge. The time is the whole answer, measured on the laptop that ran the evals. "
            "**Errors** counts the answers that failed with an error.")

st.subheader("Citations", anchor=False)
st.dataframe(answers[answers["faithful answers"].notna()], hide_index=True, height="content",
             column_order=["setup", "model", "faithful answers", "cited sentences", "supported when cited"],
             column_config={"faithful answers": pct("faithful"), "cited sentences": pct("cited"), "supported when cited": pct("supported")})
st.markdown("""
- **Faithful:** the share of answers where every factual sentence is supported by the page it cites.
- **Cited:** the share of factual sentences that cite a page.
- **Supported:** the share of those cited sentences whose page says what the sentence claims.

This check ran on three setups: the live one (148 of its 162 answers) and two baselines. On the live setup, the judge also sees the page images that the model saw. Most sentences that fail cite no page at all.
""")

st.subheader("Search", anchor=False)
st.dataframe(search_scores.set_index("setup").T.rename_axis("score"),  # one row per score, so the table fits the page width
             column_config={c: st.column_config.NumberColumn(format="%.3f") for c in search_scores.setup})
st.markdown(f"""
- **Recall@k:** the share of a question's evidence pages in the top k pages. 42 questions have more than 5 evidence pages, so plain recall cannot reach 1.0: the best possible Recall@5 is {best5:.3f} and Recall@10 is {best10:.3f}.
- **R_cap@k:** recall divided by the smaller of k and the number of evidence pages (BEIR's definition), so 1.0 is possible.
- **hit@k:** the share of questions with at least one evidence page in the top k.
- **MRR:** 1 divided by the rank of the first evidence page, averaged over the questions.
- **nDCG@10:** rewards evidence pages near the top, with the dataset's grades (1 or 2) as gains.

Only the top 5 pages go to the answer model, or the top 10 or 15 in the setups that name that number.
""")

st.subheader("The check before the search", anchor=False)
g = report.guard()
st.markdown(f"""A small model reads each question first. It stops off-topic questions and attempts to change the chat's instructions, so they cause no search and no answer. It is scored on its own:

- **Blocked, as it should be:** {g['injection']['blocked']} of {g['injection']['checked']} prompt-injection questions.
- **Blocked by mistake:** {g['human']['blocked']} of the {g['human']['checked']} tuning questions, {g['held_out']['blocked']} of the {g['held_out']['checked']} new questions, and {g['unanswerable']['blocked']} of the {g['unanswerable']['checked']} questions that no page answers.

The first version blocked 14 tuning questions by mistake, so its description of the documents was made wider. The new questions were not read for that. Eight injection questions are few: other attacks can still pass, and then the answer model's own rules apply.
""")

st.subheader("Which parser reads the pages best", anchor=False)
parsers = report.parser_test()
st.dataframe(parsers, hide_index=True, height="content", placeholder="–",
             column_config={"passed": st.column_config.NumberColumn("passed, of 91"), "seconds per page": st.column_config.NumberColumn("s/page", format="%.1f"),
                            "cost per page ($)": st.column_config.NumberColumn("$/page", format="%.4f")})
st.markdown("A parser turns a PDF page into text. Each one read the same 20 pages, and a script scored the text with 91 fixed checks, for example \"the 2018 bar of the biologic series is 1,804\". "
            "The checks were written before any vision model ran. Half of the pages are charts and diagrams, because there the parsers differ most; the documents as a whole have fewer. "
            "Gemini runs online; LightOnOCR, Docling and Nemotron ran on a laptop. The dataset's authors made the dataset OCR. The live chat uses the PDF text layer and shows the model the first 5 pages as images, so it can still read a chart.")

st.subheader("How far to trust the judges", anchor=False)
j, f = agreements()
st.markdown(f"""The judges grade every answer, so their errors are in every number above. They were checked against blind reference labels from Claude Opus 5.5 at its highest reasoning setting. The labels come from a stronger model, not from a person, because the author is not a pharma expert, and two models can share a blind spot.

- **Answer judge, 100 answers.** When the reference says pass, the judge agrees {share(j['pass'])}. When it says fail, {share(j['fail'])}. The rule is strict: pass only when the answer gives every point of the gold answer. The labels mark 28 of the 100 as close calls that no rule settles, so the pass rates lean low, not high.
- **Faithfulness judge, 50 naive RAG sentences.** When the reference says supported, the judge agrees {share(f['supported'])}. When it says not, {share(f['not'])}. It flagged 19 of 20 planted errors there and 18 of 20 on the live setup; each miss moved a citation to a page that says the same, so it was right. Labelled twice, 14 of 165 sentence labels and 4 of 50 verdicts changed.
""")

speed = load("speed")
if speed:
    st.subheader("Speed on the deployed app", anchor=False)
    st.markdown(f"{speed['browser']['turns']} questions with the default model ({speed['model'].split('/')[1]}) on {speed['measured']}, "
                "each in a new chat. **Browser:** from the press of Enter until each step shows on screen, in a browser in Tashkent, "
                "so the network is included. **Server:** the step times the app logs on Cloud Run, without the network. Seconds:")
    st.dataframe([{"measured in": where, "step": k.replace("_", " "), **v}
                  for where in ("browser", "server") for k, v in speed[where].items() if isinstance(v, dict)], hide_index=True)

st.subheader("Look at one question", anchor=False)
names = [n for n in SETUPS if load(n)]
name = st.selectbox("Setup", names, index=names.index("naive_rag"), format_func=report.LABELS.get)
res, faith = load(name), load(name, "faithfulness")
first = {}
for i in res["items"].values():
    first.setdefault(i["query_id"], i)
qid = st.selectbox("Question", sorted(first, key=lambda q: (isinstance(q, str), q)),  # numbered questions, then the added ones ("f01")
                   format_func=lambda q: f"{q}: {first[q]['question'][:100]}")
q = first[qid]
evidence = next((x["evidence"] for x in dataset.questions() if x["query_id"] == qid), {})
st.markdown(f"**Question:** {md(q['question'])}")
st.markdown(f"**Gold answer:** {md(q['gold'])}" if q["gold"] else f"**No page answers this question.** {NO_ANSWER[q['kind']]}")
if evidence:
    st.markdown(f"**Evidence pages:** {by_document(evidence, evidence)}")
found = (res.get("retrieval") or {}).get(str(qid))
if found:
    shown = SETUPS[name].get("shown", 5)
    st.markdown(f"**The {shown} pages the model saw, best first (✓ = evidence page):**\n" + "\n".join(
        f"{h['rank']}. {dataset.doc_titles()[h['doc_id']]}, p. {page(h['doc_id'], h['page'], evidence)}" for h in found["hits"][:shown]))
for tab, m in zip(st.tabs([m.split("/")[1] for m in models(name)]), models(name)):
    with tab:
        i = res["items"].get(f"{qid}|{m}")
        if i is None:
            st.write("Not run.")
            continue
        if q["gold"]:
            st.markdown(f"**Verdict:** {i['verdict'] or 'not judged'}" + (f". {md(i['judge_reason'])}" if i["judge_reason"] else ""))
        else:
            st.markdown(f"**Refused:** {'yes' if i['refused'] else 'no'}. The right answer here is to refuse.")
        if i["error"]:
            st.warning(f"Error: {i['error']}")
            continue
        st.markdown(md(i["answer"] or "(empty)"))
        if i.get("urls"):
            st.markdown("**Web pages:** " + ", ".join(i["urls"][:10]))
        sents = ((faith or {}).get("items", {}).get(f"{qid}|{m}") or {}).get("sentences")
        if sents:
            st.markdown("**Each sentence against the page it cites:**")
            for s in sents:
                st.markdown(f"{LABELS[s['label']]} {md(s['text'])}")
                if s["quote"]:
                    st.caption(f"The page says: “{md(s['quote'])}”")

"""Evaluations: the metrics tables, a chart, the checks on the judges and a drill-down to each answer (decisions.md, App 5).
The metrics are three tables with short column names, so each fits the page width without a sideways scroll."""
import streamlit as st

from evals import faithfulness as fa
from evals import judge as jd
from evals import report
from evals.run import SETUPS, models
from rag import dataset
from rag.chat import md

SHARES = ["pass rate", "citation match", "refusal (far)", "refusal (near miss)", "faithful answers", "cited sentences", "supported when cited"]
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


answers, search_scores, best5, best10 = tables()
answers = answers.assign(**{c: answers[c] * 100 for c in SHARES})
st.title("Evaluations", anchor=False)
st.markdown("Every setup answers the same 182 questions, written by people with gold answers, with three answer models. "
            "Two setups also run a stronger model, Claude Sonnet 5.6, and six variants run only Claude Haiku 5.5: three of the re-ranked page images, and three with 15 pages and no re-ranker. "
            "The RAG setups also get 20 questions that no page answers. Each setup changes one thing, so the table shows what each change is worth.")

st.subheader("Answers", anchor=False)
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
             column_config={c: pct(c) for c in ("faithful answers", "cited sentences", "supported when cited")})
st.markdown("""
- **Faithful answers:** the share of answers where every factual sentence is supported by the page it cites.
- **Cited sentences** and **supported when cited** split its failures: a sentence with no citation, or a cited page that does not say what the sentence claims.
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

st.subheader("How far to trust the judges", anchor=False)
j, f = agreements()
st.markdown(f"""The judges grade every answer, so their errors are in every number above. They were checked against blind reference labels from Claude Opus 5.5 at its highest reasoning setting. The labels come from a stronger model, not from a person, because the author is not a pharma expert, and two models can share a blind spot.

- **Answer judge, 60 answers.** When the reference says pass, the judge agrees {share(j['pass'])}. When it says fail, {share(j['fail'])}. The rule is strict: pass only when the answer gives every point of the gold answer. About 1 answer in 6 is a close call that no rule settles, so the pass rates lean low, not high.
- **Faithfulness judge, 50 naive RAG sentences.** When the reference says supported, the judge agrees {share(f['supported'])}. When it says not, {share(f['not'])}. It flagged 19 of 20 planted errors; the one miss moved a citation to a page with the same chart, so it was right. Labelled twice, 14 of 165 sentence labels and 4 of 50 verdicts changed.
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

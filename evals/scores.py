"""Retrieval scores for one question.

`ranked`: the hits as (doc_id, page) in rank order. `evidence`: {(doc_id, page): grade}, grade 2 = full answer, 1 = part of it.
"""
import math


def recall(ranked, evidence, k):
    return len(set(ranked[:k]) & evidence.keys()) / len(evidence)


def r_cap(ranked, evidence, k):
    """BEIR's capped recall: a perfect top k scores 1.0 even when there are more than k evidence pages."""
    return len(set(ranked[:k]) & evidence.keys()) / min(k, len(evidence))


def hit(ranked, evidence, k):
    return float(any(p in evidence for p in ranked[:k]))


def mrr(ranked, evidence):
    return next((1 / i for i, p in enumerate(ranked, 1) if p in evidence), 0.0)


def ndcg(ranked, evidence, k=10):
    """Linear gains: the qrels' grades."""
    dcg = sum(evidence.get(p, 0) / math.log2(i + 1) for i, p in enumerate(ranked[:k], 1))
    ideal = sum(g / math.log2(i + 1) for i, g in enumerate(sorted(evidence.values(), reverse=True)[:k], 1))
    return dcg / ideal


def all_scores(ranked, evidence):
    ranked = [tuple(p) for p in ranked]
    return {
        "recall@5": recall(ranked, evidence, 5), "recall@10": recall(ranked, evidence, 10),
        "r_cap@5": r_cap(ranked, evidence, 5), "r_cap@10": r_cap(ranked, evidence, 10),
        "hit@5": hit(ranked, evidence, 5), "hit@10": hit(ranked, evidence, 10),
        "mrr": mrr(ranked, evidence), "ndcg@10": ndcg(ranked, evidence),
    }

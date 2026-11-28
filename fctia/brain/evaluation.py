"""Offline retrieval evaluation using explicitly labelled relevance judgments."""
import math

def evaluate(ranked, relevance, k=5):
    if type(k) is not int or not 1<=k<=100:
        raise ValueError("Invalid cutoff")
    if len(set(ranked))!=len(ranked):
        raise ValueError("Duplicate retrieval IDs")
    if not relevance or any(type(v) is not int or not 0<=v<=3 for v in relevance.values()):
        raise ValueError("Explicit relevance grades 0..3 required")
    positives=sum(v>0 for v in relevance.values())
    if not positives:
        raise ValueError("At least one relevant item required")
    grades=[relevance.get(i,0) for i in ranked[:k]]
    hits=sum(g>0 for g in grades)
    def dcg(values):
        return sum((2**g-1)/math.log2(i+2) for i,g in enumerate(values))
    ideal=sorted(relevance.values(),reverse=True)[:k]
    return {"k":k,"precision":hits/k,"recall":hits/positives,
        "mrr":next((1/(i+1) for i,g in enumerate(grades) if g>0),0.0),
        "ndcg":dcg(grades)/dcg(ideal),
        "unjudged":sum(i not in relevance for i in ranked[:k])}

def aggregate(cases,k=5):
    if not cases:
        raise ValueError("Evaluation cases required")
    rows=[evaluate(c["ranked"],c["relevance"],k) for c in cases]
    return {"queries":len(rows),"k":k,**{m:sum(r[m] for r in rows)/len(rows)
        for m in ("precision","recall","mrr","ndcg","unjudged")}}

"""Experimental evaluation of authorized retrieval; no real documents required."""
from time import perf_counter
from .evaluation import evaluate

def fuse(left,right,k=5):
    scores={}
    for ranking in (left,right):
        for i,ident in enumerate(ranking,1):
            scores[ident]=scores.get(ident,0)+1/(60+i)
    return sorted(scores,key=lambda ident:(-scores[ident],ident))[:k]

def compare(lexical,semantic,query,relevance,k=5):
    if type(k) is not int or not 1<=k<=25:
        raise ValueError("Invalid cutoff")
    if not isinstance(query,str) or not query.strip() or len(query)>1000:
        raise ValueError("Invalid query")
    if not isinstance(relevance,dict) or not 1<=len(relevance)<=100:
        raise ValueError("Explicit relevance judgments required")
    start=perf_counter()
    left=lexical(query,k)
    lexical_ms=(perf_counter()-start)*1000
    start=perf_counter()
    right=semantic(query,k)
    semantic_ms=(perf_counter()-start)*1000
    start=perf_counter()
    hybrid=fuse(left,right,k)
    fusion_ms=(perf_counter()-start)*1000
    return {"k":k,"judged":len(relevance),"rankings":{"lexical":left,"semantic":right,"hybrid":hybrid},"methods":{
        "lexical":{**evaluate(left,relevance,k),"latency_ms":lexical_ms},
        "semantic":{**evaluate(right,relevance,k),"latency_ms":semantic_ms},
        "hybrid":{**evaluate(hybrid,relevance,k),"latency_ms":lexical_ms+semantic_ms+fusion_ms}}}

def summarize_runs(rows):
    """Descriptive means, not a paired benchmark or independent-query estimate."""
    groups={}
    metrics=("precision","recall","mrr","ndcg","unjudged","latency_ms")
    for row in rows:
        key=(row["model"],row["k"],row["protocol"])
        groups.setdefault(key,[]).append(row)
    return [{"model":model,"k":k,"protocol":protocol,"runs":len(items),
        "methods":{method:{metric:sum(r["methods"][method][metric] for r in items)/len(items)
            for metric in metrics} for method in ("lexical","semantic","hybrid")}}
        for (model,k,protocol),items in sorted(groups.items())]

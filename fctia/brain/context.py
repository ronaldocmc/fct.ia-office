"""Retrieve approved knowledge for the assigned agent only."""
import json
from .postgres_store import digest

class ContextProvider:
    def __init__(self, brain, embeddings=None, limit=5, min_similarity=0.75):
        if not 1<=limit<=5 or not 0<=min_similarity<=1:
            raise ValueError("Invalid retrieval policy")
        self.brain=brain
        self.embeddings=embeddings
        self.limit=limit
        self.min_similarity=min_similarity

    def index_approved(self,scope,ident):
        if self.embeddings is None:
            raise RuntimeError("Local embedding provider not configured")
        rows=self.brain.search(scope,"")
        row=next((r for r in rows if r["id"]==ident),None)
        if row is None:
            raise LookupError("Approved knowledge not found")
        self.brain.embed(scope,ident,self.embeddings.model_id,self.embeddings.encode(row["content"],"passage"),digest(row["content"]))

    def retrieve(self,scope,title,payload):
        if not scope or payload.get("synthetic") is not True:
            raise ValueError("Only scoped synthetic tasks supported")
        if self.embeddings:
            query=(title+" "+json.dumps(payload,ensure_ascii=False))[:16000]
            rows=self.brain.semantic_search(scope,self.embeddings.model_id,self.embeddings.encode(query),self.limit)
            return [r for r in rows if r["similarity"]>=self.min_similarity]
        return self.brain.search(scope,title)[:self.limit]

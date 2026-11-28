"""Run once per scheduled invocation, using a locally provisioned model."""
import os
import json
from .postgres_store import PostgresBrain, digest
from .embeddings import LocalEmbeddings

def index_batch(brain, model, limit=25):
    if type(limit) is not int or not 1<=limit<=100:
        raise ValueError("Invalid batch size")
    with brain.transaction() as db:
        rows=db.execute("""SELECT k.id::text,k.scope,k.content
        FROM office_runtime.knowledge k
        LEFT JOIN office_runtime.embeddings e ON e.knowledge_id=k.id AND e.model=%s
        WHERE k.unit_id IS NULL AND k.state='approved' AND (e.knowledge_id IS NULL OR
        e.content_sha256<>encode(sha256(convert_to(k.content,'UTF8')),'hex'))
        ORDER BY k.created_at,k.id LIMIT %s""",(model.model_id,limit)).fetchall()
    indexed=0
    errors=[]
    for row in rows:
        try:
            brain.embed(row["scope"],row["id"],model.model_id,model.encode(row["content"],"passage"),digest(row["content"]))
            indexed+=1
        except Exception as exc:
            errors.append({"id":row["id"],"error_type":type(exc).__name__})
    return {"indexed":indexed,"errors":errors}

def main():
    model=LocalEmbeddings(os.environ["FCTIA_EMBEDDING_DIR"],os.environ["FCTIA_EMBEDDING_REVISION"])
    brain=PostgresBrain(os.environ["FCTIA_RUNTIME_DSN"])
    try:
        result=index_batch(brain,model)
        print(json.dumps(result))
        return int(bool(result["errors"]))
    finally:
        brain.close()

if __name__=="__main__":
    raise SystemExit(main())

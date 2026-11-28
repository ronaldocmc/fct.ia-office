"""Explicit administrator-run qualification; no writes, migrations or service activation."""
import argparse
import json
import os
from pathlib import Path

def database_probe(dsn):
    import psycopg
    with psycopg.connect(dsn,connect_timeout=5,options="-c default_transaction_read_only=on -c statement_timeout=5000") as db:
        name,readonly=db.execute("SELECT current_database(),current_setting('transaction_read_only')").fetchone()
        if name!="fctia_office_runtime" or readonly!="on":
            raise ValueError("Dedicated read-only database required")
        extension=db.execute("SELECT extversion FROM pg_extension WHERE extname='vector'").fetchone()
        if not extension:
            raise ValueError("pgvector required")
        for table in ("knowledge","embeddings","retrieval_experiments","units","memberships"):
            # Names are fixed constants, never user input.
            db.execute("SELECT 1 FROM office_runtime."+table+" LIMIT 0")
        dimension=db.execute("""SELECT format_type(a.atttypid,a.atttypmod)
            FROM pg_attribute a WHERE a.attrelid='office_runtime.embeddings'::regclass
            AND a.attname='embedding' AND NOT a.attisdropped""").fetchone()
        if not dimension or not dimension[0].endswith("vector(384)"):
            raise ValueError("Expected vector(384)")
        return {"database":name,"pgvector":extension[0],"dimension":384,"read_only":True}

def model_probe(directory,revision):
    from fctia.brain.model_integrity import verify_model
    from fctia.brain.embeddings import LocalEmbeddings
    import math
    from time import perf_counter
    integrity=verify_model(directory,revision)
    model=LocalEmbeddings(directory,revision)
    start=perf_counter()
    q=model.encode("Como solicitar manutenção?", "query")
    a=model.encode("Procedimento para solicitar manutenção de equipamentos.", "passage")
    b=model.encode("Receita fictícia de bolo de chocolate.", "passage")
    for vector in (q,a,b):
        if len(vector)!=384 or not all(math.isfinite(x) for x in vector):
            raise ValueError("Invalid embedding")
    def cosine(x,y):
        return sum(i*j for i,j in zip(x,y))/(math.sqrt(sum(i*i for i in x))*math.sqrt(sum(j*j for j in y)))
    relevant,unrelated=cosine(q,a),cosine(q,b)
    return {**integrity,"model":model.model_id,"relevant_similarity":relevant,
            "unrelated_similarity":unrelated,"ordering_pass":relevant>unrelated,
            "inference_ms":(perf_counter()-start)*1000}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--model-dir",default=os.getenv("FCTIA_EMBEDDING_DIR"))
    p.add_argument("--revision",default=os.getenv("FCTIA_EMBEDDING_REVISION"))
    args=p.parse_args()
    report={}
    for name,probe in (
        ("database",lambda:database_probe(os.environ["FCTIA_INSTITUTIONAL_DSN"])),
        ("model",lambda:model_probe(args.model_dir,args.revision))):
        try:
            report[name]={"ok":True,**probe()}
        except Exception as exc:
            # Do not print connection strings, tokens or exception details.
            report[name]={"ok":False,"error_type":type(exc).__name__}
    report["passed"]=all(report[n]["ok"] for n in ("database","model")) and report["model"].get("ordering_pass",False)
    report["oidc_checked"]=False
    print(json.dumps(report,indent=2))
    return 0 if report["passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())

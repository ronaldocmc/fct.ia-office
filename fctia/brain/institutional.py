"""Local semantic retrieval, scoped to approved knowledge in a single unit/profile."""
from .postgres_store import vector_literal,digest
from fctia.security.unit_service import UnitService

def search_context(db,unit,scope,model,query,limit=5):
    if type(limit) is not int or not 1<=limit<=25:
        raise ValueError("Invalid limit")
    vector=vector_literal(model.encode(query,"query"))
    return db.execute("""SELECT k.id::text,k.content,k.source,k.reviewer,k.unit_id::text AS owner_unit,k.scope AS owner_scope,k.supersedes::text,
        k.reviewed_at::text,e.model,e.content_sha256,
        1-(e.embedding OPERATOR(public.<=>) %s::public.vector) AS similarity
        FROM office_runtime.knowledge k JOIN office_runtime.embeddings e ON e.knowledge_id=k.id
        WHERE ((k.unit_id=%s AND k.scope=%s) OR EXISTS (SELECT 1 FROM office_runtime.knowledge_shares s JOIN office_runtime.units u ON u.id=s.owner_unit AND u.active WHERE s.knowledge_id=k.id AND s.owner_unit=k.unit_id AND s.owner_scope=k.scope AND s.target_unit=%s AND s.target_scope=%s AND s.revoked_at IS NULL)) AND k.state='approved' AND k.retired_at IS NULL AND e.model=%s
        AND e.content_sha256=encode(sha256(convert_to(k.content,'UTF8')),'hex')
        ORDER BY e.embedding OPERATOR(public.<=>) %s::public.vector,k.id LIMIT %s""",
        (vector,unit,scope,unit,scope,model.model_id,vector,limit)).fetchall()

class InstitutionalBrain(UnitService):
    def __init__(self,repository,model=None):
        super().__init__(repository)
        self.model=model

    def semantic(self,issuer,subject,unit,role,scope,query,limit=10):
        if self.model is None:
            raise ValueError("Local embedding model unavailable")
        with self.repository.transaction() as db:
            unit=self._authorize(db,issuer,subject,unit,role,scope,"brain.read")
            return search_context(db,unit,scope,self.model,query,limit)

    def index_batch(self,issuer,subject,unit,role,scope,limit=25):
        if self.model is None or type(limit) is not int or not 1<=limit<=100:
            raise ValueError("Model and valid batch size required")
        with self.repository.transaction() as db:
            unit=self._authorize(db,issuer,subject,unit,role,scope,"brain.approve")
            rows=db.execute("""SELECT k.id::text,k.content FROM office_runtime.knowledge k
                LEFT JOIN office_runtime.embeddings e ON e.knowledge_id=k.id AND e.model=%s
                WHERE k.unit_id=%s AND k.scope=%s AND k.state='approved' AND k.retired_at IS NULL
                AND (e.knowledge_id IS NULL OR e.content_sha256<>encode(sha256(convert_to(k.content,'UTF8')),'hex'))
                ORDER BY k.created_at,k.id LIMIT %s FOR UPDATE OF k SKIP LOCKED""",
                (self.model.model_id,unit,scope,limit)).fetchall()
            for row in rows:
                vector=vector_literal(self.model.encode(row["content"],"passage"))
                db.execute("""INSERT INTO office_runtime.embeddings(knowledge_id,model,content_sha256,embedding)
                    VALUES (%s,%s,%s,%s::public.vector)
                    ON CONFLICT(knowledge_id,model) DO UPDATE SET content_sha256=excluded.content_sha256,
                    embedding=excluded.embedding,created_at=now()""",
                    (row["id"],self.model.model_id,digest(row["content"]),vector))
            return {"indexed":len(rows),"model":self.model.model_id}

    def learn(self,issuer,subject,unit,role,scope,task_id,content):
        from uuid import UUID,uuid4
        if not isinstance(content,str) or not content.strip() or len(content)>16000:
            raise ValueError("Curated content required")
        task_id=str(UUID(task_id))
        with self.repository.transaction() as db:
            unit=self._authorize(db,issuer,subject,unit,role,scope,"brain.propose")
            task=db.execute("""SELECT id FROM office_runtime.tasks
                WHERE id=%s AND unit_id=%s AND agent=%s AND state='approved'
                AND payload->>'synthetic'='true' FOR UPDATE""",(task_id,unit,scope)).fetchone()
            if not task:
                raise LookupError("Approved synthetic task required")
            existing=db.execute("""SELECT knowledge_id::text,content_sha256
                FROM office_runtime.knowledge_origins WHERE task_id=%s""",(task_id,)).fetchone()
            fingerprint=digest(content)
            if existing:
                if existing["content_sha256"]!=fingerprint:
                    raise ValueError("Existing curated version differs; review required")
                return {"id":existing["knowledge_id"],"created":False}
            ident=str(uuid4())
            db.execute("""INSERT INTO office_runtime.knowledge(id,unit_id,scope,content,source,state,created_at)
                VALUES (%s,%s,%s,%s,%s,'pending',now())""",(ident,unit,scope,content,"task:"+task_id))
            db.execute("""INSERT INTO office_runtime.knowledge_origins(knowledge_id,task_id,author,content_sha256)
                VALUES (%s,%s,%s,%s)""",(ident,task_id,issuer+"#"+subject,fingerprint))
            return {"id":ident,"created":True}

    def pending(self,issuer,subject,unit,role,scope):
        with self.repository.transaction() as db:
            unit=self._authorize(db,issuer,subject,unit,role,scope,"brain.approve")
            return db.execute("""SELECT k.id::text,k.content,k.source,k.created_at::text,
                o.task_id::text,o.author,o.content_sha256
                FROM office_runtime.knowledge k LEFT JOIN office_runtime.knowledge_origins o ON o.knowledge_id=k.id
                WHERE k.unit_id=%s AND k.scope=%s AND k.state='pending'
                ORDER BY k.created_at,k.id LIMIT 100""",(unit,scope)).fetchall()

    def share(self,issuer,subject,unit,role,scope,ident,target_unit,target_scope,operation):
        from uuid import UUID
        from fctia.runtime.institutional_agent import PROFILES
        ident,target_unit=str(UUID(ident)),str(UUID(target_unit))
        if target_scope not in PROFILES or operation not in ("grant","revoke"):
            raise ValueError("Invalid sharing request")
        actor=issuer+"#"+subject
        with self.repository.transaction() as db:
            unit=self._authorize(db,issuer,subject,unit,role,scope,"brain.approve")
            if (unit,scope)==(target_unit,target_scope):
                raise ValueError("Cannot share with owner")
            row=db.execute("""SELECT id FROM office_runtime.knowledge
                WHERE id=%s AND unit_id=%s AND scope=%s AND state='approved' AND (retired_at IS NULL OR %s='revoke') FOR UPDATE""",
                (ident,unit,scope,operation)).fetchone()
            if not row:
                raise LookupError("Approved owned knowledge required")
            if operation=="grant":
                if not db.execute("SELECT id FROM office_runtime.units WHERE id=%s AND active FOR SHARE",(target_unit,)).fetchone():
                    raise LookupError("Active target required")
                changed=db.execute("""INSERT INTO office_runtime.knowledge_shares
                    (knowledge_id,owner_unit,owner_scope,target_unit,target_scope,granted_by)
                    VALUES (%s,%s,%s,%s,%s,%s)
                    ON CONFLICT(knowledge_id,target_unit,target_scope) DO UPDATE
                    SET granted_by=excluded.granted_by,granted_at=now(),revoked_at=NULL,revoked_by=NULL
                    WHERE knowledge_shares.revoked_at IS NOT NULL""",
                    (ident,unit,scope,target_unit,target_scope,actor)).rowcount
            else:
                changed=db.execute("""UPDATE office_runtime.knowledge_shares SET revoked_by=%s,revoked_at=now()
                    WHERE knowledge_id=%s AND owner_unit=%s AND owner_scope=%s AND target_unit=%s
                    AND target_scope=%s AND revoked_at IS NULL""",
                    (actor,ident,unit,scope,target_unit,target_scope)).rowcount
            if changed:
                db.execute("""INSERT INTO office_runtime.knowledge_share_events
                    (knowledge_id,target_unit,target_scope,actor,action) VALUES (%s,%s,%s,%s,%s)""",
                    (ident,target_unit,target_scope,actor,operation))
            return {"changed":bool(changed),"operation":operation}

    def shares(self,issuer,subject,unit,role,scope):
        with self.repository.transaction() as db:
            unit=self._authorize(db,issuer,subject,unit,role,scope,"brain.approve")
            return db.execute("""SELECT knowledge_id::text,target_unit::text,target_scope,
                granted_by,granted_at::text,revoked_by,revoked_at::text
                FROM office_runtime.knowledge_shares WHERE owner_unit=%s AND owner_scope=%s
                ORDER BY granted_at DESC LIMIT 100""",(unit,scope)).fetchall()

    def revise(self,issuer,subject,unit,role,scope,ident,content,synthetic=False):
        from uuid import UUID,uuid4
        if synthetic is not True or not isinstance(content,str) or not content.strip() or len(content)>16000:
            raise ValueError("Synthetic revision required")
        ident=str(UUID(ident))
        with self.repository.transaction() as db:
            unit=self._authorize(db,issuer,subject,unit,role,scope,"brain.propose")
            old=db.execute("""SELECT content FROM office_runtime.knowledge
                WHERE id=%s AND unit_id=%s AND scope=%s AND state='approved' AND retired_at IS NULL FOR UPDATE""",
                (ident,unit,scope)).fetchone()
            if not old:
                raise LookupError("Current owned knowledge required")
            if old["content"]==content:
                raise ValueError("Unchanged content")
            if db.execute("SELECT id FROM office_runtime.knowledge WHERE supersedes=%s",(ident,)).fetchone():
                raise ValueError("Revision already exists")
            new_id=str(uuid4())
            db.execute("""INSERT INTO office_runtime.knowledge(id,unit_id,scope,content,source,state,created_at,supersedes)
                VALUES (%s,%s,%s,%s,%s,'pending',now(),%s)""",
                (new_id,unit,scope,content,issuer+"#"+subject,ident))
            return {"id":new_id,"supersedes":ident}

    def history(self,issuer,subject,unit,role,scope):
        with self.repository.transaction() as db:
            unit=self._authorize(db,issuer,subject,unit,role,scope,"brain.approve")
            return db.execute("""SELECT k.id::text,k.supersedes::text,k.content,k.source,k.state,k.reviewer,
                k.created_at::text,k.reviewed_at::text,k.retired_at::text,k.retired_by,
                k.unit_id::text AS owner_unit,k.scope AS owner_scope,o.task_id::text,o.author,
                encode(sha256(convert_to(k.content,'UTF8')),'hex') AS content_sha256
                FROM office_runtime.knowledge k LEFT JOIN office_runtime.knowledge_origins o ON o.knowledge_id=k.id
                WHERE k.unit_id=%s AND k.scope=%s ORDER BY k.created_at DESC,k.id LIMIT 100""",(unit,scope)).fetchall()

    def dashboard(self,issuer,subject,unit,role,scope):
        with self.repository.transaction() as db:
            unit=self._authorize(db,issuer,subject,unit,role,scope,"brain.read")
            model=self.model.model_id if self.model else None
            counts=db.execute("""SELECT count(*) FILTER(WHERE k.state='approved' AND k.retired_at IS NULL) AS current,
                count(*) FILTER(WHERE k.state='pending') AS pending,
                count(*) FILTER(WHERE k.retired_at IS NOT NULL) AS retired,
                count(*) FILTER(WHERE k.state='approved' AND k.retired_at IS NULL AND EXISTS(
                  SELECT 1 FROM office_runtime.embeddings e WHERE e.knowledge_id=k.id AND e.model=%s
                  AND e.content_sha256=encode(sha256(convert_to(k.content,'UTF8')),'hex'))) AS indexed
                FROM office_runtime.knowledge k WHERE k.unit_id=%s AND k.scope=%s""",(model,unit,scope)).fetchone()
            counts["shared"]=db.execute("""SELECT count(*) AS n FROM office_runtime.knowledge k
                JOIN office_runtime.knowledge_shares s ON s.knowledge_id=k.id AND s.owner_unit=k.unit_id AND s.owner_scope=k.scope
                JOIN office_runtime.units u ON u.id=k.unit_id AND u.active
                WHERE s.target_unit=%s AND s.target_scope=%s AND s.revoked_at IS NULL
                AND k.state='approved' AND k.retired_at IS NULL""",(unit,scope)).fetchone()["n"]
            return {**counts,"model":model,"coverage":counts["indexed"]/counts["current"] if model and counts["current"] else None,
                    "quality":None}

    def evaluate_retrieval(self,issuer,subject,unit,role,scope,query,relevance,k=5):
        from .experiment import compare
        from uuid import UUID,uuid4
        from psycopg.types.json import Jsonb
        if self.model is None:
            raise ValueError("Local embedding model unavailable")
        if not isinstance(relevance,dict) or not 1<=len(relevance)<=100:
            raise ValueError("Relevance judgments required")
        if any(type(v) is not int or not 0<=v<=3 for v in relevance.values()):
            raise ValueError("Grades must be 0..3")
        relevance={str(UUID(i)):v for i,v in relevance.items()}
        with self.repository.transaction() as db:
            unit=self._authorize(db,issuer,subject,unit,role,scope,"brain.approve")
            # Limit evaluation to explicitly judged, authorized current records.
            visible=db.execute("""SELECT k.id::text FROM office_runtime.knowledge k
                WHERE k.state='approved' AND k.retired_at IS NULL AND k.id=ANY(%s::uuid[])
                AND ((k.unit_id=%s AND k.scope=%s) OR EXISTS (
                    SELECT 1 FROM office_runtime.knowledge_shares s
                    JOIN office_runtime.units u ON u.id=s.owner_unit AND u.active
                    WHERE s.knowledge_id=k.id AND s.owner_unit=k.unit_id AND s.owner_scope=k.scope
                    AND s.target_unit=%s AND s.target_scope=%s AND s.revoked_at IS NULL))""",
                (list(relevance),unit,scope,unit,scope)).fetchall()
            if {r["id"] for r in visible}!=set(relevance):
                raise ValueError("Judgments must refer to authorized current knowledge")
            def lexical(q,n):
                return [r["id"] for r in self.list_knowledge(issuer,subject,unit,role,scope,q)[:n]]
            def semantic(q,n):
                return [r["id"] for r in search_context(db,unit,scope,self.model,q,n)]
            result=compare(lexical,semantic,query,relevance,k)
            ident=str(uuid4())
            protocol="partial relevance judgments; unjudged treated as nonrelevant"
            evidence={**result,"relevance":relevance,"protocol":protocol,"rrf_constant":60,
                      "lexical_method":"case-insensitive substring, creation order","schema_version":1}
            db.execute("""INSERT INTO office_runtime.retrieval_experiments
                (id,unit_id,scope,actor,model,query_sha256,evidence)
                VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                (ident,unit,scope,issuer+"#"+subject,self.model.model_id,digest(query),Jsonb(evidence)))
            return {"id":ident,"k":k,"judged":result["judged"],"methods":result["methods"],
                    "model":self.model.model_id,"protocol":protocol}

    def experiments(self,issuer,subject,unit,role,scope):
        with self.repository.transaction() as db:
            unit=self._authorize(db,issuer,subject,unit,role,scope,"brain.approve")
            # Historical metrics only: do not disclose IDs of formerly shared records.
            return db.execute("""SELECT id::text,model,created_at::text,
                evidence->'methods' AS methods,evidence->'k' AS k,
                evidence->'judged' AS judged,evidence->>'protocol' AS protocol
                FROM office_runtime.retrieval_experiments WHERE unit_id=%s AND scope=%s
                ORDER BY created_at DESC,id LIMIT 50""",(unit,scope)).fetchall()


    def experiment_summary(self,issuer,subject,unit,role,scope):
        from .experiment import summarize_runs
        rows=self.experiments(issuer,subject,unit,role,scope)
        return {"groups":summarize_runs(rows),"window":len(rows),
                "interpretation":"descriptive run means; corpus and judgments may differ"}

    def benchmark_queries(self,issuer,subject,unit,role,scope):
        from pathlib import Path
        import json
        with self.repository.transaction() as db:
            self._authorize(db,issuer,subject,unit,role,scope,"brain.approve")
            data=json.loads((Path(__file__).parent/"benchmarks"/"queries-v1.json").read_text(encoding="utf-8"))
            return {"version":data["version"],"synthetic":True,
                    "queries":[q for q in data["queries"] if q["scope"]==scope]}

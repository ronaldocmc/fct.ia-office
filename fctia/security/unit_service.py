"""Experimental unit-bound service. Requires verified issuer and subject from trusted caller.
No unrestricted local API or Paperclip credentials should be exposed through this service.
"""
from uuid import UUID, uuid4
from .policy import Principal, authorize
from fctia.runtime.tasks import TaskEngine
from fctia.runtime.skills import execute
from datetime import datetime, timezone

class UnitService:
    def __init__(self, repository, model=None):
        self.repository=repository
        self.model=model

    def _authorize(self, db, issuer, subject, unit, role, scope, action):
        unit=str(UUID(unit))
        rows=db.execute("""SELECT m.scope FROM office_runtime.memberships m
            JOIN office_runtime.principals p ON p.id=m.principal_id
            JOIN office_runtime.units u ON u.id=m.unit_id
            WHERE p.issuer=%s AND p.subject=%s AND p.active AND u.active
            AND u.id=%s AND m.role=%s FOR SHARE OF p,u,m""",
            (issuer,subject,unit,role)).fetchall()
        authorize(Principal(issuer,subject,role,frozenset(r["scope"] for r in rows)),action,scope)
        db.execute("SELECT set_config('fctia.mode','institutional',true), set_config('fctia.unit',%s,true), set_config('fctia.scope',%s,true)",(unit,scope))
        return unit

    def contexts(self,issuer,subject):
        with self.repository.transaction() as db:
            return db.execute("""SELECT u.id::text AS unit,u.name,u.kind,m.role,m.scope
                FROM office_runtime.memberships m JOIN office_runtime.principals p ON p.id=m.principal_id
                JOIN office_runtime.units u ON u.id=m.unit_id
                WHERE p.issuer=%s AND p.subject=%s AND p.active AND u.active
                ORDER BY u.name,u.id,m.role,m.scope""",(issuer,subject)).fetchall()

    def list_tasks(self,issuer,subject,unit,role,scope):
        with self.repository.transaction() as db:
            unit=self._authorize(db,issuer,subject,unit,role,scope,"task.read")
            return db.execute("""SELECT id::text,title,skill,state,agent,result,review
            FROM office_runtime.tasks WHERE unit_id=%s AND agent=%s ORDER BY created_at,id""",(unit,scope)).fetchall()

    def list_knowledge(self,issuer,subject,unit,role,scope,query=""):
        with self.repository.transaction() as db:
            unit=self._authorize(db,issuer,subject,unit,role,scope,"brain.read")
            return db.execute("""SELECT k.id::text,k.content,k.source,k.reviewer,k.unit_id::text AS owner_unit,k.scope AS owner_scope,k.supersedes::text,k.reviewed_at::text
            FROM office_runtime.knowledge k WHERE ((k.unit_id=%s AND k.scope=%s) OR EXISTS (SELECT 1 FROM office_runtime.knowledge_shares s JOIN office_runtime.units u ON u.id=s.owner_unit AND u.active WHERE s.knowledge_id=k.id AND s.owner_unit=k.unit_id AND s.owner_scope=k.scope AND s.target_unit=%s AND s.target_scope=%s AND s.revoked_at IS NULL)) AND state='approved' AND k.retired_at IS NULL
            AND strpos(lower(content),lower(%s))>0 ORDER BY created_at,id LIMIT 100""",(unit,scope,unit,scope,query)).fetchall()

    def propose(self,issuer,subject,unit,role,scope,content,synthetic=False):
        if synthetic is not True or not isinstance(content,str) or not content.strip() or len(content)>16000:
            raise ValueError("Synthetic content required")
        ident=str(uuid4())
        with self.repository.transaction() as db:
            unit=self._authorize(db,issuer,subject,unit,role,scope,"brain.propose")
            db.execute("""INSERT INTO office_runtime.knowledge(id,unit_id,scope,content,source,state,created_at)
            VALUES (%s,%s,%s,%s,%s,'pending',now())""",(ident,unit,scope,content,issuer+"#"+subject))
        return ident

    def approve(self,issuer,subject,unit,role,scope,ident):
        with self.repository.transaction() as db:
            unit=self._authorize(db,issuer,subject,unit,role,scope,"brain.approve")
            ident=str(UUID(ident))
            pending=db.execute("""SELECT supersedes::text FROM office_runtime.knowledge
                WHERE unit_id=%s AND scope=%s AND id=%s AND state='pending' FOR UPDATE""",
                (unit,scope,ident)).fetchone()
            if not pending:
                raise LookupError("Knowledge not found")
            if pending["supersedes"]:
                if db.execute("""UPDATE office_runtime.knowledge SET retired_at=now(),retired_by=%s
                    WHERE id=%s AND unit_id=%s AND scope=%s AND state='approved' AND retired_at IS NULL""",
                    (issuer+"#"+subject,pending["supersedes"],unit,scope)).rowcount!=1:
                    raise ValueError("Predecessor not current")
            if db.execute("""UPDATE office_runtime.knowledge SET state='approved',reviewer=%s,reviewed_at=now()
                WHERE unit_id=%s AND scope=%s AND id=%s AND state='pending'""",
                (issuer+"#"+subject,unit,scope,str(UUID(ident)))).rowcount!=1:
                raise LookupError("Knowledge not found")

    def create(self,issuer,subject,unit,role,scope,title,skill,payload):
        from psycopg.types.json import Jsonb
        engine=TaskEngine()
        if scope not in engine.profiles or skill not in engine.profiles[scope]["skills"]:
            raise ValueError("Skill outside assigned scope")
        task=engine.create(title,skill,payload)
        with self.repository.transaction() as db:
            unit=self._authorize(db,issuer,subject,unit,role,scope,"task.create")
            # Scope is fixed at creation; unit is immutable.
            db.execute("""INSERT INTO office_runtime.tasks(id,unit_id,title,skill,payload,state,agent)
                VALUES (%s,%s,%s,%s,%s,'created',%s)""",(task["id"],unit,title,skill,Jsonb(payload),scope))
            self._event(db,task["id"],issuer+"#"+subject,"created","created")
        return task["id"]

    def _event(self,db,ident,actor,action,state,evidence=None):
        from psycopg.types.json import Jsonb
        db.execute("""INSERT INTO office_runtime.events(task_id,actor,action,state,occurred_at,evidence)
            VALUES (%s,%s,%s,%s,now(),%s)""",(ident,actor,action,state,Jsonb(evidence or {})))

    def transition(self,issuer,subject,unit,role,scope,ident,operation,approve=None,comment=None):
        from psycopg.types.json import Jsonb
        actions={"assign":"task.assign","run":"task.run","review":"task.review"}
        if operation not in actions:
            raise PermissionError("Unknown operation")
        with self.repository.transaction() as db:
            unit=self._authorize(db,issuer,subject,unit,role,scope,actions[operation])
            ident=str(UUID(ident))
            row=db.execute("""SELECT state,skill,payload FROM office_runtime.tasks
                WHERE id=%s AND unit_id=%s AND agent=%s FOR UPDATE""",(ident,unit,scope)).fetchone()
            if row is None:
                raise LookupError("Task not found")
            actor=issuer+"#"+subject
            if operation=="assign" and row["state"]=="created":
                state="assigned"; result=None; review=None
            elif operation=="run" and row["state"]=="assigned":
                refs=db.execute("""SELECT id::text,source,content FROM office_runtime.knowledge k
                    WHERE ((k.unit_id=%s AND k.scope=%s) OR EXISTS (SELECT 1 FROM office_runtime.knowledge_shares s JOIN office_runtime.units u ON u.id=s.owner_unit AND u.active WHERE s.knowledge_id=k.id AND s.owner_unit=k.unit_id AND s.owner_scope=k.scope AND s.target_unit=%s AND s.target_scope=%s AND s.revoked_at IS NULL)) AND state='approved' AND k.retired_at IS NULL
                    AND strpos(lower(content),lower(%s))>0 ORDER BY created_at,id LIMIT 5""",
                    (unit,scope,unit,scope,row["skill"])).fetchall()
                if self.model is not None:
                    from fctia.brain.institutional import search_context
                    import json
                    query=(row["skill"]+" "+json.dumps(row["payload"],ensure_ascii=False))[:16000]
                    semantic=search_context(db,unit,scope,self.model,query,5)
                    if semantic:
                        refs=semantic
                result=execute(row["skill"],row["payload"],context=refs)
                state="awaiting_review"; review=None
            elif operation=="review" and row["state"]=="awaiting_review":
                if type(approve) is not bool or not isinstance(comment,str) or not comment.strip():
                    raise ValueError("Review decision and justification required")
                state="approved" if approve else "revision_requested"
                result=None; review={"approved":approve,"comment":comment,"reviewer":actor}
            else:
                raise ValueError("Invalid transition")
            db.execute("""UPDATE office_runtime.tasks SET state=%s, result=COALESCE(%s,result),
                review=%s,updated_at=now() WHERE id=%s AND unit_id=%s""",
                (state,Jsonb(result) if result is not None else None,Jsonb(review),ident,unit))
            self._event(db,ident,actor,operation,state,{"result":result,"review":review})
        return {"id":ident,"state":state}

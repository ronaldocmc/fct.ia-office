"""Office-authoritative Paperclip mapping; no external calls inside DB transactions."""
from uuid import UUID
from .unit_service import UnitService

class PaperclipService(UnitService):
    def bind(self,issuer,subject,unit,role,scope,task_id,company_id,issue_id,agent_id):
        task_id,company_id,issue_id,agent_id=map(lambda v:str(UUID(v)),(task_id,company_id,issue_id,agent_id))
        with self.repository.transaction() as db:
            unit=self._authorize(db,issuer,subject,unit,role,scope,"task.assign")
            row=db.execute("""SELECT state FROM office_runtime.tasks
                WHERE id=%s AND unit_id=%s AND agent=%s FOR UPDATE""",(task_id,unit,scope)).fetchone()
            if not row or row["state"]!="assigned":
                raise LookupError("Assigned task required")
            db.execute("""INSERT INTO office_runtime.paperclip_links(task_id,company_id,issue_id,agent_id)
                VALUES (%s,%s,%s,%s) ON CONFLICT(task_id) DO NOTHING""",(task_id,company_id,issue_id,agent_id))
            link=db.execute("""SELECT company_id::text,issue_id::text,agent_id::text
                FROM office_runtime.paperclip_links WHERE task_id=%s""",(task_id,)).fetchone()
            if link!={"company_id":company_id,"issue_id":issue_id,"agent_id":agent_id}:
                raise ValueError("Existing mapping differs")
            self._event(db,task_id,issuer+"#"+subject,"paperclip_bound",row["state"],link)
            return {"task_id":task_id,**link}

    def observe(self,issuer,subject,unit,role,scope,task_id):
        with self.repository.transaction() as db:
            unit=self._authorize(db,issuer,subject,unit,role,scope,"task.read")
            row=db.execute("""SELECT t.id::text AS task_id,t.state,p.company_id::text,
                p.issue_id::text,p.agent_id::text
                FROM office_runtime.tasks t JOIN office_runtime.paperclip_links p ON p.task_id=t.id
                WHERE t.id=%s AND t.unit_id=%s AND t.agent=%s""",(str(UUID(task_id)),unit,scope)).fetchone()
            if not row:
                raise LookupError("Linked task not found")
            db.execute("""INSERT INTO office_runtime.paperclip_sync(task_id,actor,office_state)
                VALUES (%s,%s,%s)""",(row["task_id"],issuer+"#"+subject,row["state"]))
            return row

    def resolve_issue(self,issuer,subject,unit,role,scope,company_id,issue_id,agent_id):
        company_id,issue_id,agent_id=map(lambda v:str(UUID(v)),(company_id,issue_id,agent_id))
        with self.repository.transaction() as db:
            unit=self._authorize(db,issuer,subject,unit,role,scope,"task.run")
            row=db.execute("""SELECT t.id::text AS task_id,t.state
                FROM office_runtime.tasks t JOIN office_runtime.paperclip_links p ON p.task_id=t.id
                WHERE t.unit_id=%s AND t.agent=%s AND p.company_id=%s AND p.issue_id=%s AND p.agent_id=%s""",
                (unit,scope,company_id,issue_id,agent_id)).fetchone()
            if not row:
                raise LookupError("Linked task not found")
            return row

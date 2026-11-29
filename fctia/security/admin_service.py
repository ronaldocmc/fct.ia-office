"""Directory operations with explicit administrator authorization and atomic audit."""
from uuid import UUID
from .directory import Directory

class AdminService:
    def __init__(self, repository):
        self.repository=repository
        self.directory=Directory(repository)

    def _admin(self,db,issuer,subject):
        row=db.execute("""SELECT p.id::text FROM office_runtime.principals p
            JOIN office_runtime.directory_admins a ON a.principal_id=p.id
            WHERE p.issuer=%s AND p.subject=%s AND p.active FOR SHARE OF p,a""",
            (issuer,subject)).fetchone()
        if not row:
            raise PermissionError("Directory administrator required")
        return row["id"]

    def snapshot(self,issuer,subject):
        with self.repository.transaction() as db:
            self._admin(db,issuer,subject)
            return {
                "units":db.execute("SELECT id::text,code,name,kind,active FROM office_runtime.units ORDER BY code").fetchall(),
                "users":db.execute("SELECT id::text,issuer,subject,display_name,active FROM office_runtime.principals ORDER BY display_name").fetchall(),
                "memberships":db.execute("SELECT principal_id::text,unit_id::text,role,scope FROM office_runtime.memberships ORDER BY principal_id,unit_id,role,scope").fetchall(),
                "audit":db.execute("SELECT seq,actor::text,action,object_id::text,details,occurred_at::text FROM office_runtime.directory_audit ORDER BY seq DESC LIMIT 100").fetchall()
            }

    def mutate(self,issuer,subject,operation,data):
        from psycopg.types.json import Jsonb
        with self.repository.transaction() as db:
            actor=self._admin(db,issuer,subject)
            d=self.directory
            details={}
            if operation=="create-unit":
                ident=d.create_unit(data["code"],data["name"],data["kind"])
            elif operation=="create-user":
                ident=d.create_user(data["issuer"],data["subject"],data["name"])
            elif operation in ("grant","revoke"):
                ident=str(UUID(data["user"]))
                unit=str(UUID(data["unit"]))
                role,scope=data["role"],data["scope"]
                if role in ("agente","indexador"):
                    # Separate service identity provisioning is deliberately out of this UI.
                    raise PermissionError("Service identities require separate provisioning")
                getattr(d,operation)(ident,unit,role,scope)
                details={"unit":unit,"role":role,"scope":scope}
            elif operation=="user-active":
                ident=str(UUID(data["user"]))
                if ident==actor or db.execute("SELECT 1 FROM office_runtime.directory_admins WHERE principal_id=%s",(ident,)).fetchone():
                    raise PermissionError("Administrator lifecycle requires separate provisioning")
                d.set_user_active(ident,data["active"])
                details={"active":data["active"]}
            elif operation=="unit-active":
                ident=str(UUID(data["unit"]))
                active=data["active"]
                if type(active) is not bool:
                    raise ValueError("Boolean required")
                if db.execute("UPDATE office_runtime.units SET active=%s WHERE id=%s",(active,ident)).rowcount!=1:
                    raise LookupError("Unit not found")
                details={"active":active}
            else:
                raise LookupError("Unknown administrative operation")
            db.execute("INSERT INTO office_runtime.directory_audit(actor,action,object_id,details) VALUES (%s,%s,%s,%s)",
                       (actor,operation,ident,Jsonb(details)))
        return {"id":ident}

"""Administrative repository; callable only by a separately authorized administrator.
Not an HTTP route. No self-registration or implicit privilege assignment.
"""
from uuid import uuid4
from .policy import Principal, ROLE_ACTIONS

class Directory:
    def __init__(self, repository):
        self.repository=repository

    def create_unit(self,code,name,kind):
        ident=str(uuid4())
        with self.repository.transaction() as db:
            db.execute("INSERT INTO office_runtime.units(id,code,name,kind) VALUES (%s,%s,%s,%s)",(ident,code,name,kind))
        return ident

    def create_user(self,issuer,subject,name):
        if not all(isinstance(x,str) and x.strip() for x in (issuer,subject,name)):
            raise ValueError("Identity required")
        ident=str(uuid4())
        with self.repository.transaction() as db:
            db.execute("INSERT INTO office_runtime.principals(id,issuer,subject,display_name) VALUES (%s,%s,%s,%s)",(ident,issuer,subject,name))
        return ident

    def grant(self,user,unit,role,scope):
        if role not in ROLE_ACTIONS:
            raise ValueError("Unknown role")
        with self.repository.transaction() as db:
            db.execute("INSERT INTO office_runtime.memberships(principal_id,unit_id,role,scope) VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING",(user,unit,role,scope))

    def revoke(self,user,unit,role,scope):
        with self.repository.transaction() as db:
            db.execute("DELETE FROM office_runtime.memberships WHERE principal_id=%s AND unit_id=%s AND role=%s AND scope=%s",(user,unit,role,scope))

    def set_user_active(self,user,active):
        if type(active) is not bool:
            raise ValueError("Boolean required")
        with self.repository.transaction() as db:
            if db.execute("UPDATE office_runtime.principals SET active=%s WHERE id=%s",(active,user)).rowcount!=1:
                raise LookupError("User not found")

    def resolve(self,issuer,subject,unit,role):
        # Caller must have verified issuer and subject. Never union across roles or units.
        with self.repository.transaction() as db:
            rows=db.execute("""SELECT m.scope FROM office_runtime.memberships m
                JOIN office_runtime.principals p ON p.id=m.principal_id
                JOIN office_runtime.units u ON u.id=m.unit_id
                WHERE p.issuer=%s AND p.subject=%s AND p.active AND u.active
                AND u.id=%s AND m.role=%s""",(issuer,subject,unit,role)).fetchall()
        if not rows:
            raise PermissionError("No active membership")
        return Principal(issuer,subject,role,frozenset(r["scope"] for r in rows))

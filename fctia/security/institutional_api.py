"""Experimental authenticated dispatcher. No use of the unrestricted local API."""
from .admin_service import AdminService
from .unit_service import UnitService
from .paperclip_service import PaperclipService

class InstitutionalAPI:
    def __init__(self, verifier, repository):
        self.verifier=verifier
        self.admin=AdminService(repository)
        self.units=UnitService(repository)
        self.paperclip=PaperclipService(repository)

    def dispatch(self, token, method, path, data=None):
        if not token:
            raise PermissionError("Authentication required")
        issuer,subject=self.verifier.verify_identity(token)
        data={} if data is None else data
        if not isinstance(data,dict):
            raise ValueError("Object required")
        if method=="GET" and path=="/api/admin":
            return self.admin.snapshot(issuer,subject)
        if method=="POST" and path=="/api/admin":
            return self.admin.mutate(issuer,subject,data["operation"],data)
        if method!="POST":
            raise LookupError("Unknown route")
        args=(issuer,subject,data["unit"],data["role"],data["scope"])
        if path=="/api/paperclip/resolve":
            return self.paperclip.resolve_issue(*args,data["company_id"],data["issue_id"],data["agent_id"])
        if path=="/api/paperclip/bind":
            return self.paperclip.bind(*args,data["id"],data["company_id"],data["issue_id"],data["agent_id"])
        if path=="/api/paperclip/observe":
            return self.paperclip.observe(*args,data["id"])
        if path=="/api/unit/tasks":
            return self.units.list_tasks(*args)
        if path=="/api/unit/knowledge":
            return self.units.list_knowledge(*args,data.get("query",""))
        if path=="/api/unit/create":
            return {"id":self.units.create(*args,data["title"],data["skill"],data["payload"])}
        if path=="/api/unit/transition":
            return self.units.transition(*args,data["id"],data["operation"],data.get("approve"),data.get("comment"))
        if path=="/api/unit/propose":
            return {"id":self.units.propose(*args,data["content"],data.get("synthetic",False))}
        if path=="/api/unit/approve":
            self.units.approve(*args,data["id"])
            return {"approved":True}
        raise LookupError("Unknown route")

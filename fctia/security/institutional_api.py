"""Experimental authenticated dispatcher. No use of the unrestricted local API."""
from .admin_service import AdminService
from .unit_service import UnitService
from .paperclip_service import PaperclipService
from fctia.brain.institutional import InstitutionalBrain

class InstitutionalAPI:
    def __init__(self, verifier, repository, model=None):
        self.verifier=verifier
        self.admin=AdminService(repository)
        self.units=UnitService(repository, model=model)
        self.brain=InstitutionalBrain(repository, model)
        self.paperclip=PaperclipService(repository)

    def dispatch(self, token, method, path, data=None):
        if not token:
            raise PermissionError("Authentication required")
        issuer,subject=self.verifier.verify_identity(token)
        data={} if data is None else data
        if not isinstance(data,dict):
            raise ValueError("Object required")
        if method=="GET" and path=="/api/contexts":
            return self.units.contexts(issuer,subject)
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
        if path=="/api/brain/experiment-summary":
            return self.brain.experiment_summary(*args)
        if path=="/api/brain/benchmark-queries":
            return self.brain.benchmark_queries(*args)
        if path=="/api/brain/experiments":
            return self.brain.experiments(*args)
        if path=="/api/brain/evaluate":
            return self.brain.evaluate_retrieval(*args,data["query"],data["relevance"],data.get("k",5))
        if path=="/api/brain/dashboard":
            return self.brain.dashboard(*args)
        if path=="/api/brain/revise":
            return self.brain.revise(*args,data["id"],data["content"],data.get("synthetic",False))
        if path=="/api/brain/history":
            return self.brain.history(*args)
        if path=="/api/brain/share":
            return self.brain.share(*args,data["id"],data["target_unit"],data["target_scope"],data["operation"])
        if path=="/api/brain/shares":
            return self.brain.shares(*args)
        if path=="/api/brain/learn":
            return self.brain.learn(*args,data["id"],data["content"])
        if path=="/api/brain/pending":
            return self.brain.pending(*args)
        if path=="/api/brain/semantic":
            return self.brain.semantic(*args,data["query"],data.get("limit",10))
        if path=="/api/brain/index":
            return self.brain.index_batch(*args,data.get("limit",25))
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

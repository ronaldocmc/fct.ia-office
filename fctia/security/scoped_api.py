"""Scoped API facade. Never expose the unrestricted laboratory API.
Use a request-local repository connection and a verified Principal.
Institutional deployment remains disabled until identity and DB isolation are qualified.
"""
from urllib.parse import urlsplit, parse_qs
from .policy import authorize

class ScopedAPI:
    def __init__(self, office):
        if not office.postgres:
            raise ValueError("PostgreSQL required")
        self.office=office

    def dispatch(self, principal, method, path, data=None):
        url=urlsplit(path)
        parts=url.path.strip("/").split("/")
        data={} if data is None else data
        if not isinstance(data,dict):
            raise ValueError("JSON object required")
        if method=="GET" and parts in (["api","brain"],["api","brain","graph"],["api","brain","pending"]):
            scope=parse_qs(url.query).get("scope",[""])[0]
            authorize(principal,"brain.read",scope)
            if parts[-1]=="pending":
                authorize(principal,"brain.approve",scope)
                return self.office.brain.pending(scope)
            return self.office.dispatch(method,path,data)
        if method=="GET" and parts==["api","tasks"]:
            scope=parse_qs(url.query).get("scope",[""])[0]
            authorize(principal,"task.read",scope)
            return [t for t in self.office.engine.list_tasks() if t["agent"]==scope]
        if method=="GET" and parts==["api","events"]:
            scope=parse_qs(url.query).get("scope",[""])[0]
            authorize(principal,"audit.read",scope)
            ids={t["id"] for t in self.office.engine.list_tasks() if t["agent"]==scope}
            return [e for e in self.office.engine.list_events() if e["task_id"] in ids]
        if method=="POST" and parts==["api","brain","approve"]:
            scope=data["scope"]
            authorize(principal,"brain.approve",scope)
            self.office.brain.approve(scope,data["id"],principal.issuer+"#"+principal.subject)
            return {"approved":True}
        if method=="POST" and parts==["api","brain","propose"]:
            scope=data["scope"]
            authorize(principal,"brain.propose",scope)
            if data.get("synthetic") is not True:
                raise ValueError("Synthetic knowledge only")
            return {"id":self.office.brain.propose(scope,data["content"],"principal:"+principal.issuer+"#"+principal.subject)}
        # Task mutations deliberately blocked until immutable ownership and
        # transactional authorization checks are installed.
        raise PermissionError("Route not enabled for institutional access")

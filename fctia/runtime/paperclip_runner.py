"""One-shot Paperclip process adapter. Only explicitly linked synthetic tasks.
No credentials in adapter configuration; no Paperclip status mutation.
"""
import json
import os
from uuid import UUID
from urllib.request import Request, build_opener, ProxyHandler
from urllib.parse import urlsplit
from .institutional_agent import NoRedirect, PROFILES

def call(base,token,path,data=None):
    u=urlsplit(base)
    if u.scheme!="http" or u.hostname!="127.0.0.1" or u.username or u.password or u.path not in ("","/") or u.query or u.fragment:
        raise ValueError("Trusted loopback required")
    if not token or len(token)>16384:
        raise ValueError("Service credential required")
    req=Request(base.rstrip("/")+path,method="GET" if data is None else "POST",
        headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},
        data=None if data is None else json.dumps(data).encode())
    with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=30) as res:
        return json.load(res)

def execute_issue(office,paperclip,unit,profile,company,issue,agent):
    unit,company,issue,agent=map(lambda v:str(UUID(v)),(unit,company,issue,agent))
    if profile not in PROFILES:
        raise ValueError("Unknown profile")
    remote=paperclip("/api/issues/"+issue)
    if (remote.get("id"),remote.get("companyId"),remote.get("assigneeAgentId"))!=(issue,company,agent):
        raise PermissionError("Paperclip assignment mismatch")
    args={"unit":unit,"role":"agente","scope":profile,"company_id":company,"issue_id":issue,"agent_id":agent}
    linked=office("/api/paperclip/resolve",args)
    task=str(UUID(linked["task_id"]))
    if linked["state"]=="assigned":
        if remote.get("status") not in ("todo","in_progress"):
            raise ValueError("Paperclip issue not runnable")
        result=office("/api/unit/transition",{**args,"id":task,"operation":"run"})
        if result.get("id")!=task or result.get("state")!="awaiting_review":
            raise RuntimeError("Unexpected execution outcome")
    elif linked["state"] not in ("awaiting_review","approved"):
        raise ValueError("Office task not runnable")
    observed=office("/api/paperclip/observe",{**args,"id":task})
    if observed.get("task_id")!=task or observed.get("state") not in ("awaiting_review","approved"):
        raise RuntimeError("Unexpected observed state")
    return {"task_id":task,"issue_id":issue,"office_state":observed["state"],
        "paperclip_state":remote.get("status"),"requires_human_review":observed["state"]!="approved",
        "sync_mode":"observe_only"}

def main():
    # Explicit issue UUID from a reviewed launcher, not free-form issue text.
    office=lambda p,d:call(os.environ["FCTIA_INSTITUTIONAL_BASE"],os.environ["FCTIA_AGENT_ACCESS_TOKEN"],p,d)
    paperclip=lambda p:call(os.environ["FCTIA_PAPERCLIP_BASE"],os.environ["PAPERCLIP_API_KEY"],p)
    result=execute_issue(office,paperclip,os.environ["FCTIA_AGENT_UNIT"],os.environ["FCTIA_AGENT_PROFILE"],
        os.environ["FCTIA_PAPERCLIP_COMPANY"],os.environ["FCTIA_PAPERCLIP_ISSUE"],os.environ["PAPERCLIP_AGENT_ID"])
    print(json.dumps(result))
if __name__=="__main__":
    main()

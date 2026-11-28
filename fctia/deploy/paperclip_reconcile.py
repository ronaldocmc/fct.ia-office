"""One-shot reconciliation by a board operator, not by an agent.
Dry run by default. Only terminal approved Office tasks may become done.
Paperclip does not expose a general compare-and-swap status update in the pinned
revision; apply is restricted to an isolated, quiescent experimental instance.
"""
import argparse
import json
import os
from uuid import UUID
from fctia.deploy.provision import API
from fctia.runtime.paperclip_runner import call

def plan(link,remote):
    if (remote.get("id"),remote.get("companyId"),remote.get("assigneeAgentId")) != (
        link["issue_id"],link["company_id"],link["agent_id"]):
        raise PermissionError("Remote assignment mismatch")
    state=link["state"]
    status=remote.get("status")
    if state=="approved" and status=="in_review":
        target="done"
    elif state=="awaiting_review" and status=="in_progress":
        # Board must establish a valid human review path first.
        target="in_review"
    else:
        target=None
    return {"task_id":link["task_id"],"issue_id":link["issue_id"],
            "office_state":state,"current":status,"target":target}

def reconcile(office,remote,task_id,apply=False,quiescent=False):
    task_id=str(UUID(task_id))
    link=office(task_id)
    if link["task_id"]!=task_id:
        raise ValueError("Unexpected task")
    path="/issues/"+str(UUID(link["issue_id"]))
    before=remote.call("GET",path)
    result=plan(link,before)
    result["applied"]=False
    if not apply or result["target"] is None:
        return result
    if not quiescent:
        raise PermissionError("Isolated quiescent instance required")
    # Review handoff is intentionally manual until the reviewer contract is homologated.
    if result["target"]!="done":
        result["reason"]="Human reviewer must establish the review path"
        return result
    latest=office(task_id)
    current=remote.call("GET",path)
    if latest!=link or current.get("statusVersion")!=before.get("statusVersion") or plan(latest,current).get("target")!="done":
        raise RuntimeError("State changed; reconcile manually")
    updated=remote.call("PATCH",path,{"status":"done"})
    if updated.get("id")!=link["issue_id"] or updated.get("status")!="done":
        raise RuntimeError("Unconfirmed remote write; inspect before retry")
    result["applied"]=True
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--task-id",required=True)
    p.add_argument("--apply",action="store_true")
    p.add_argument("--confirm-isolated-quiescent",action="store_true")
    a=p.parse_args()
    def office(task):
        return call(os.environ["FCTIA_INSTITUTIONAL_BASE"],os.environ["FCTIA_OPERATOR_ACCESS_TOKEN"],
            "/api/paperclip/observe",{"id":task,"unit":os.environ["FCTIA_OPERATOR_UNIT"],
            "scope":os.environ["FCTIA_OPERATOR_SCOPE"],"role":"direcao"})
    remote=API(os.environ.get("FCTIA_PAPERCLIP_BASE","http://127.0.0.1:3100"),os.environ["FCTIA_BOARD_COOKIE"])
    print(json.dumps(reconcile(office,remote,a.task_id,a.apply,a.confirm_isolated_quiescent)))
if __name__=="__main__":
    main()

"""Draft-only agent client. No direct database credentials or external writes."""
import argparse
import json
import os
from uuid import UUID
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit
from urllib.error import HTTPError

PROFILES=("coordenador","executivo","documental","operacional")

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def run_task(base,token,unit,profile,task_id):
    url=urlsplit(base)
    if url.scheme!="http" or url.hostname!="127.0.0.1" or url.username or url.password or url.path not in ("","/") or url.query or url.fragment:
        raise ValueError("Only trusted loopback API supported")
    if profile not in PROFILES or not token or len(token)>16384:
        raise ValueError("Invalid service identity configuration")
    data={"unit":str(UUID(unit)),"role":"agente","scope":profile,
          "id":str(UUID(task_id)),"operation":"run"}
    req=Request(base.rstrip("/")+"/api/unit/transition",
        data=json.dumps(data).encode(),method="POST",
        headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
    try:
        with build_opener(NoRedirect()).open(req,timeout=30) as response:
            result=json.load(response)
    except HTTPError as exc:
        raise RuntimeError("Execution refused: HTTP "+str(exc.code)) from None
    if result.get("id")!=data["id"] or result.get("state")!="awaiting_review":
        raise RuntimeError("Unexpected execution state; inspect audit before retry")
    return {"id":data["id"],"state":"awaiting_review","requires_human_review":True}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--task-id",required=True)
    args=parser.parse_args()
    # Trusted per-agent configuration; never derive identity from issue text.
    result=run_task(os.getenv("FCTIA_INSTITUTIONAL_BASE","http://127.0.0.1:8766"),
        os.environ["FCTIA_AGENT_ACCESS_TOKEN"],os.environ["FCTIA_AGENT_UNIT"],
        os.environ["FCTIA_AGENT_PROFILE"],args.task_id)
    print(json.dumps(result))

if __name__=="__main__":
    main()

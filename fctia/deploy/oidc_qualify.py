"""Read-only qualification of the configured service token and explicit memberships."""
import json
import os
from pathlib import Path
from uuid import UUID
from fctia.runtime.institutional_agent import PROFILES

def qualify(request,targets):
    if not isinstance(targets,list) or not 1<=len(targets)<=50:
        raise ValueError("Explicit targets required")
    expected=set()
    for target in targets:
        unit=str(UUID(target["unit"]))
        scope=target["scope"]
        if scope not in PROFILES:
            raise ValueError("Invalid profile")
        expected.add((unit,scope))
    if len(expected)!=len(targets):
        raise ValueError("Duplicate targets")
    contexts=request("/api/contexts",None)
    available={(str(UUID(row["unit"])),row["scope"]) for row in contexts if row["role"]=="direcao"}
    if not expected.issubset(available):
        raise PermissionError("Missing authorized contexts")
    # Dashboard access proves the actual role and scope check without indexing data.
    for unit,scope in sorted(expected):
        result=request("/api/brain/dashboard",{"unit":unit,"role":"direcao","scope":scope})
        if not isinstance(result,dict) or "current" not in result:
            raise RuntimeError("Unexpected dashboard response")
    return {"passed":True,"authorized_targets":len(expected),"token_verified":True,
            "credential_renewal_tested":False}

def main():
    from fctia.runtime.paperclip_runner import call
    try:
        token=(Path(os.environ["CREDENTIALS_DIRECTORY"])/"access-token").read_text(encoding="utf-8").strip()
        base=os.environ["FCTIA_INSTITUTIONAL_BASE"]
        targets=json.loads(os.environ["FCTIA_INDEX_TARGETS"])
        result=qualify(lambda path,data:call(base,token,path,data),targets)
    except Exception as exc:
        result={"passed":False,"error_type":type(exc).__name__}
    print(json.dumps(result))
    return 0 if result["passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())

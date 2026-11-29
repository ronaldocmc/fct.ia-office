"""One-shot bounded index worker, suitable for an administrator-managed timer.
No credentials in arguments or logs. Every batch rechecks authorization.
"""
import os
import json
from uuid import UUID
from fctia.runtime.paperclip_runner import call
from fctia.runtime.institutional_agent import PROFILES

def run(request, targets, batch_size=10, max_batches=5):
    if type(batch_size) is not int or not 1<=batch_size<=25:
        raise ValueError("Invalid batch size")
    if type(max_batches) is not int or not 1<=max_batches<=20:
        raise ValueError("Invalid batch count")
    if not isinstance(targets,list) or not 1<=len(targets)<=50:
        raise ValueError("Explicit targets required")
    normalized=[]
    for t in targets:
        if t["scope"] not in PROFILES:
            raise ValueError("Invalid scope")
        normalized.append((str(UUID(t["unit"])),t["scope"]))
    if len(set(normalized))!=len(normalized):
        raise ValueError("Duplicate targets")
    results=[]
    for unit,scope in normalized:
        count=0
        for _ in range(max_batches):
            response=request({"unit":unit,"scope":scope,"role":"indexador","limit":batch_size})
            n=response["indexed"]
            if type(n) is not int or not 0<=n<=batch_size:
                raise RuntimeError("Invalid index response")
            count+=n
            if n<batch_size:
                break
        results.append({"unit":unit,"scope":scope,"indexed":count})
    return results

def main():
    from fctia.security.service_credentials import provider
    from fctia.deploy.oidc_qualify import qualify
    try:
        base=os.environ["FCTIA_INSTITUTIONAL_BASE"]
        targets=json.loads(os.environ["FCTIA_INDEX_TARGETS"])
        token=provider()
        qualify(lambda path,data:call(base,token(),path,data),targets)
        print(json.dumps(run(lambda data:call(base,token(),"/api/brain/index",data),targets)))
    except Exception as exc:
        print(json.dumps({"passed":False,"error_type":type(exc).__name__}))
        return 1
    return 0

if __name__=="__main__":
    raise SystemExit(main())

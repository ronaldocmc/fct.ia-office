"""Generate a setup-only adapter plan; never activate agents or store credentials."""
import argparse
import json
from pathlib import PurePosixPath
from uuid import UUID, uuid5
from fctia.runtime.institutional_agent import PROFILES

def build_plan(company,unit,root,python):
    company,unit=str(UUID(company)),str(UUID(unit))
    for path in (root,python):
        p=PurePosixPath(path)
        if not p.is_absolute() or ".." in p.parts:
            raise ValueError("Approved absolute paths required")
    return {"companyId":company,"mode":"review-only","agents":[
        {"id":str(uuid5(UUID(company),"fctia:"+profile)),
         "profile":profile,"adapterType":"process","runner":"legacy",
         "adapterConfig":{"command":python,"args":["-m","fctia.runtime.paperclip_runner"],
             "cwd":root,"timeoutSec":90,"env":{"FCTIA_AGENT_PROFILE":profile,
             "FCTIA_AGENT_UNIT":unit,"FCTIA_PAPERCLIP_COMPANY":company}},
         "runtimeConfig":{"heartbeat":{"enabled":False,"intervalSec":0}},
         "requiredProtectedEnvironment":["FCTIA_AGENT_ACCESS_TOKEN","FCTIA_INSTITUTIONAL_BASE","FCTIA_PAPERCLIP_BASE","FCTIA_PAPERCLIP_ISSUE"],
         "activationAllowed":False}
        for profile in PROFILES]}

def main():
    p=argparse.ArgumentParser()
    for key in ("company","unit","root","python"):
        p.add_argument("--"+key,required=True)
    a=p.parse_args()
    print(json.dumps(build_plan(a.company,a.unit,a.root,a.python),indent=2))
if __name__=="__main__":
    main()

"""Read-only host readiness diagnostic; never installs or starts services."""
import argparse
import importlib.util
import json
import os
import platform
import shutil
import socket
import sys
from pathlib import Path

def inspect(model_dir=None,revision=None,port=8766):
    from fctia.brain.model_integrity import verify_model
    checks={}
    checks["linux"]=platform.system()=="Linux"
    checks["python"]=sys.version_info>=(3,10)
    checks["systemd"]=bool(shutil.which("systemctl")) and Path("/run/systemd/system").is_dir()
    for module in ("psycopg","alembic","jwt","sentence_transformers","huggingface_hub"):
        checks["dependency_"+module]=importlib.util.find_spec(module) is not None
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as sock:
        sock.settimeout(1)
        checks["loopback_port_free"]=sock.connect_ex(("127.0.0.1",port))!=0
    checks["model_manifest"]=False
    if model_dir and revision:
        try:
            verify_model(model_dir,revision)
            checks["model_manifest"]=True
        except (OSError,ValueError,TypeError):
            pass
    # Advisory only: neither port probing nor manifest verification establishes deployment authorization.
    return {"checks":checks,"ready":all(checks.values()),
            "free_disk_bytes":shutil.disk_usage(Path(model_dir).parent if model_dir and Path(model_dir).parent.is_dir() else Path.cwd()).free,
            "database_checked":False,"oidc_checked":False}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--model-dir",default=os.getenv("FCTIA_EMBEDDING_DIR"))
    p.add_argument("--revision",default=os.getenv("FCTIA_EMBEDDING_REVISION"))
    p.add_argument("--port",type=int,default=8766)
    args=p.parse_args()
    if not 1<=args.port<=65535:
        p.error("Invalid port")
    report=inspect(args.model_dir,args.revision,args.port)
    print(json.dumps(report,indent=2))
    return 0 if report["ready"] else 1

if __name__=="__main__":
    raise SystemExit(main())

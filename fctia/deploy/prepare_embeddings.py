"""Explicit administrator-run download of reviewed E5 revision into a dedicated directory."""
import argparse
import hashlib
import json
import re
import tempfile
from pathlib import Path

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--revision",required=True)
    parser.add_argument("--destination",required=True,type=Path)
    args=parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}",args.revision):
        parser.error("Full reviewed commit SHA required")
    dest=args.destination.absolute()
    if dest.exists() or dest.is_symlink() or not dest.parent.is_dir():
        parser.error("Destination must be new and parent must exist")
    from huggingface_hub import snapshot_download
    from fctia.brain.embeddings import LocalEmbeddings
    with tempfile.TemporaryDirectory(prefix=".e5-",dir=dest.parent) as temp:
        root=Path(temp)/"model"
        snapshot_download(repo_id="intfloat/multilingual-e5-small",revision=args.revision,
            local_dir=root,allow_patterns=["*.json","*.safetensors","*.txt","*.model","README.md","1_Pooling/*"])
        model=LocalEmbeddings(root,args.revision)
        for kind in ("query","passage"):
            if len(model.encode("Procedimento institucional fictício",kind))!=384:
                raise RuntimeError("Unexpected embedding dimension")
        manifest={str(p.relative_to(root)):hashlib.file_digest(p.open("rb"),"sha256").hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file() and ".cache" not in p.relative_to(root).parts}
        (root/"fctia-manifest.json").write_text(json.dumps({"revision":args.revision,"files":manifest},indent=2))
        root.rename(dest)
    print(json.dumps({"model":model.model_id,"dimensions":384,"path":str(dest)}))

if __name__=="__main__":
    main()

"""Verify the local model against the administrator-reviewed manifest."""
import hashlib
import json
import re
from pathlib import Path

def verify_model(directory,revision):
    root=Path(directory).resolve(strict=True)
    if not root.is_dir() or not re.fullmatch(r"[0-9a-f]{40}",revision):
        raise ValueError("Invalid model location or revision")
    manifest=root/"fctia-manifest.json"
    if manifest.is_symlink():
        raise ValueError("Manifest symlink denied")
    data=json.loads(manifest.read_text(encoding="utf-8"))
    files=data.get("files")
    if data.get("revision")!=revision or not isinstance(files,dict) or not files:
        raise ValueError("Manifest revision or file list invalid")
    actual=set()
    for path in root.rglob("*"):
        relative=path.relative_to(root)
        if ".cache" in relative.parts:
            continue
        if path.is_symlink():
            raise ValueError("Model symlink denied")
        if path.is_file() and path!=manifest:
            actual.add(relative.as_posix())
    if actual!=set(files) or not any(p.endswith(".safetensors") for p in actual):
        raise ValueError("Model file set differs from manifest")
    for name in sorted(actual):
        expected=files[name]
        if not isinstance(expected,str) or not re.fullmatch(r"[0-9a-f]{64}",expected):
            raise ValueError("Invalid checksum")
        with (root/name).open("rb") as stream:
            observed=hashlib.file_digest(stream,"sha256").hexdigest()
        if observed!=expected:
            raise ValueError("Model checksum mismatch")
    return {"revision":revision,"verified_files":len(actual)}

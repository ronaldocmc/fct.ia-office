"""Offline multilingual embedding provider. Model must be installed and reviewed locally."""
from pathlib import Path
import re
from .postgres_store import vector_literal

class LocalEmbeddings:
    def __init__(self, model_dir, revision):
        if not re.fullmatch(r"[0-9a-f]{40}", revision):
            raise ValueError("Immutable model revision required")
        path=Path(model_dir).resolve(strict=True)
        if not path.is_dir():
            raise ValueError("Local model directory required")
        from sentence_transformers import SentenceTransformer
        self.model=SentenceTransformer(str(path), device="cpu", local_files_only=True, trust_remote_code=False, model_kwargs={"use_safetensors":True})
        self.model_id="multilingual-e5-small:"+revision
        if self.model.get_sentence_embedding_dimension()!=384:
            raise ValueError("Expected 384 dimensions")
    def encode(self,text,kind="query"):
        if kind not in ("query","passage") or not isinstance(text,str) or not text.strip() or len(text)>16000:
            raise ValueError("Invalid embedding input")
        values=self.model.encode(kind+": "+text,normalize_embeddings=True,convert_to_numpy=True).tolist()
        vector_literal(values)
        return values

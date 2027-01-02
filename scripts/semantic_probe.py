"""Optional synthetic-only evaluation adapter for a dedicated local embedding server."""
from dataclasses import dataclass
import json
import math
import re

import httpx
from backend.app.rag.embeddings import unit_vector

URL = "http://127.0.0.1:8082/v1/embeddings"


@dataclass(frozen=True, slots=True)
class LocalSemanticProbe:
    model: str
    dimensions: int

    def __post_init__(self):
        if not isinstance(self.model, str) or not re.fullmatch(r"[A-Za-z0-9._:/-]{1,120}", self.model):
            raise ValueError("Invalid embedding model identifier")
        if type(self.dimensions) is not int or not 1 <= self.dimensions <= 4096:
            raise ValueError("Invalid embedding dimensions")

    @property
    def model_id(self):
        return f"local-semantic-probe-v1:{self.model}:{self.dimensions}"

    def embed(self, text):
        if not isinstance(text, str) or not 1 <= len(text) <= 4000:
            raise ValueError("Invalid synthetic embedding input")
        with httpx.Client(trust_env=False, follow_redirects=False, timeout=30) as client:
            with client.stream("POST", URL, json={"model":self.model,"input":text}) as response:
                response.raise_for_status()
                body = bytearray()
                for chunk in response.iter_bytes():
                    body.extend(chunk)
                    if len(body) > 1024*1024:
                        raise ValueError("Embedding response exceeds size limit")
        data = json.loads(body)
        if data.get("model") != self.model or len(data.get("data", [])) != 1:
            raise ValueError("Embedding model or batch mismatch")
        item = data["data"][0]
        vector = item.get("embedding")
        if (item.get("index") != 0 or not isinstance(vector, list) or len(vector) != self.dimensions
                or any(type(v) not in (float, int) or not math.isfinite(v) for v in vector)
                or not any(vector)):
            raise ValueError("Invalid embedding vector")
        return unit_vector(tuple(float(v) for v in vector))

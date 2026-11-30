import os
import tempfile

import numpy as np
import pytest

os.environ.setdefault("LLM_API_KEY", "test-key")
os.environ["RUNTIME_DIR"] = tempfile.mkdtemp(prefix="ciq-test-")

from app.llm import set_llm  # noqa: E402
from app.models import Usage  # noqa: E402


class FakeLLM:
    """Deterministic stand-in: embeddings are hashed bag-of-words; judgements are scripted."""

    def __init__(self, script=None):
        self.script = script or {}
        self.calls = []

    async def embed(self, texts):
        out = []
        for t in texts:
            v = np.zeros(64, dtype=np.float32)
            for w in t.lower().split():
                v[hash(w.strip(".,;:()")) % 64] += 1
            n = np.linalg.norm(v) or 1.0
            out.append((v / n).tolist())
        return out

    async def complete_json(self, system, user, schema, *, fast=False):
        self.calls.append(schema.__name__)
        fn = self.script.get(schema.__name__)
        obj = fn(user) if fn else schema()
        return obj, Usage(prompt_tokens=100, completion_tokens=20, llm_calls=1, cost_usd=0.0001)


@pytest.fixture
def fake_llm():
    llm = FakeLLM()
    set_llm(llm)
    yield llm
    set_llm(None)

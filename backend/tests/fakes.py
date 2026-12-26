"""Stand-ins for Gemini. They test the workflow around the model, not the quality of its answers."""

import re
import zlib

from app.ai.gemini import Usage
from app.ai.rag.graph import Draft, GuardDecision


class FakeEmbedder:
    """Similar words give similar vectors, which is enough to test search."""

    name = "fake-embedder"

    def __init__(self, fail_after=None):
        self.calls, self.fail_after, self.fail_with = 0, fail_after, None

    def _vector(self, text):
        vector = [0.0] * 768
        for word in re.findall(r"\w{3,}", text.lower()):
            vector[zlib.crc32(word.encode()) % 768] += 1
        return vector if any(vector) else [1.0] * 768

    def embed_documents(self, title, texts):
        if self.fail_after is not None and self.calls >= self.fail_after:
            raise self.fail_with
        self.calls += 1
        return [self._vector(t) for t in texts]

    def embed_question(self, text):
        return self._vector(text)


class FakeLlm:
    """Returns scripted drafts in turn. An exception in the script is raised."""

    name = "fake-llm"

    def __init__(self, *drafts, decision="allowed", language="en"):
        self.drafts, self.guard, self.prompts = list(drafts), GuardDecision(decision=decision, language=language), []

    def generate(self, instructions, content, schema):
        self.prompts.append((instructions, content))
        reply = self.guard if schema is GuardDecision else self.drafts.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply, Usage(10, 5)


def draft(*statements, answerable=True):
    return Draft(answerable=answerable, statements=[{"text": t, "evidence": e} for t, e in statements])

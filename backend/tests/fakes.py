"""Stand-ins for Gemini. They test the workflow around the model, not the quality of its answers."""

import re
import zlib

from app.ai.gemini import Usage
from app.ai.ingestion.scanner import ScanIncomplete, ScanResult
from app.ai.rag.graph import Draft, GuardDecision, Verdict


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

    unsupported = ()  # what the second check objects to; an exception makes that check fail

    name = "fake-llm"

    def __init__(self, *drafts, decision="allowed", language="en", verdicts=()):
        self.verdicts = list(verdicts)  # one for each check, in turn; afterwards "unsupported" applies
        self.drafts, self.guard, self.prompts = list(drafts), GuardDecision(decision=decision, language=language), []

    def generate(self, instructions, content, schema):
        self.prompts.append((instructions, content))
        if schema is GuardDecision:
            reply = self.guard
        elif schema is Verdict:
            reply = self.verdicts.pop(0) if self.verdicts else self.unsupported
            if not isinstance(reply, Exception):
                reply = Verdict(unsupported=reply)
        else:
            reply = self.drafts.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply, Usage(10, 5)


def draft(*statements, answerable=True, **fields):
    """Each statement is (text, [(passage, quote), ...])."""
    return Draft(
        answerable=answerable,
        statements=[{"text": t, "sources": [{"passage": n, "quote": q} for n, q in c]} for t, c in statements],
        **fields,
    )


class FakeScanner:
    signature = problem = None

    def version(self):
        if self.problem:
            raise ScanIncomplete(self.problem)
        return "FakeAV 1.0/1/today"

    def scan(self, path):
        return ScanResult(self.signature, self.version())

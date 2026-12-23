"""Guide vectors built on the user's machine, stamped with what made them.

Vectors from one endpoint, model or guide are meaningless next to those of
another, and comparing them raises nothing: search just ranks badly. So each
store records what produced it, and is rebuilt when any of that differs.
"""
import hashlib
import json
from dataclasses import dataclass

from hpc_agent_core.rag.store import chunk_text

#: Bump when the layout of the store file or the meaning of a stamp changes.
FORMAT = 1


@dataclass(frozen=True)
class Stamp:
    format: int
    base_url: str
    model: str
    dimension: int  # 0 until the endpoint has answered
    sections: int
    guide_hash: str


def guide_hash(chunks: list[dict]) -> str:
    # JSON keeps section boundaries: plain concatenation would not change
    # when text moves from one section to the next.
    texts = json.dumps([chunk_text(c) for c in chunks])
    return hashlib.sha256(texts.encode()).hexdigest()


def describe_changes(stored: Stamp, expected: Stamp) -> list[str]:
    """Why vectors stamped `stored` cannot serve `expected`; empty if they can."""
    if stored.format != expected.format:
        # The other fields may not mean the same thing across formats.
        return ["the stored index has an older format"]
    changes = []
    if stored.base_url != expected.base_url:
        changes.append(f"endpoint changed from {stored.base_url} to {expected.base_url}")
    if stored.model != expected.model:
        changes.append(f"model changed from {stored.model} to {expected.model}")
    if (stored.guide_hash, stored.sections) != (expected.guide_hash, expected.sections):
        count = f"{expected.sections}"
        if stored.sections != expected.sections:
            count = f"{stored.sections} → {expected.sections}"
        changes.append(f"the guide changed, {count} sections")
    if expected.dimension and stored.dimension != expected.dimension:
        changes.append(f"vector size changed from {stored.dimension} to {expected.dimension}")
    return changes

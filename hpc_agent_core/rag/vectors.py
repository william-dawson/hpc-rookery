"""Guide vectors built on the user's machine, stamped with what made them.

Vectors from one endpoint, model or guide are meaningless next to those of
another, and comparing them raises nothing: search just ranks badly. So each
store records what produced it, and is rebuilt when any of that differs.
"""
import contextlib
import hashlib
import json
import os
import tempfile
import threading
import time
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import httpx
import numpy as np

from hpc_agent_core.rag.embed import UnusableAddress

#: Bump when the layout of the store file or the meaning of a stamp changes.
FORMAT = 1
BATCH = 32
RETRY_SECONDS = 300
# Below this, the model behind a name is not the one that made the store.
SAME_MODEL_COSINE = 0.99
# Statuses the query text alone can cause, so the next query may well succeed.
_QUERY_STATUSES = {400, 413, 422}

_UNREADABLE = "the stored index was unreadable"
_clock = time.monotonic


def chunk_text(chunk: dict) -> str:
    """The searchable text of a chunk, shared by keyword and vector search so
    that both index the same representation."""
    return chunk["breadcrumb"] + "\n" + chunk["text"]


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
        return ["the stored index has a different format"]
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


class VectorsUnavailable(Exception):
    """No vector search this time; `reason` is safe to show."""

    def __init__(self, reason: str, pause: bool = True):
        super().__init__(reason)
        self.reason = reason
        self.pause = pause  # whether to hold off before the next attempt


def describe_error(exc: BaseException) -> str:
    """Name the kind of endpoint failure, never quoting `exc`: HTTP libraries
    put the Authorization header, key included, in some exception texts."""
    if isinstance(exc, httpx.TimeoutException):
        return "the embedding endpoint timed out"
    if isinstance(exc, httpx.HTTPStatusError):
        return f"the embedding endpoint answered HTTP {exc.response.status_code}"
    # These two kinds fail before anything is sent, so the endpoint is not at
    # fault. UnicodeEncodeError is also a ValueError, like a bad answer.
    if isinstance(exc, (httpx.LocalProtocolError, UnicodeEncodeError)):
        return "the request could not be sent: check the value of the key variable"
    if isinstance(exc, (UnusableAddress, httpx.InvalidURL)):
        return ("the request could not be sent: check the endpoint address and "
                "proxy settings")
    if isinstance(exc, (httpx.TransportError, OSError)):
        return "cannot connect to the embedding endpoint"
    if isinstance(exc, (httpx.DecodingError, ValueError, KeyError, IndexError,
                        TypeError, AttributeError, OverflowError, RecursionError)):
        return "the embedding endpoint gave an unusable answer"
    return "the request to the embedding endpoint failed"


def embed_rows(client, texts: list[str]) -> np.ndarray:
    """One unit-length row per text, or VectorsUnavailable."""
    try:
        answers = []
        for start in range(0, len(texts), BATCH):
            batch = texts[start:start + BATCH]
            answer = client.embed(batch)
            if len(answer) != len(batch):
                raise ValueError("wrong number of vectors")
            answers.extend(answer)
        rows = np.asarray(answers, dtype="float64")  # ragged sizes raise here
        if rows.ndim != 2:
            raise ValueError("not a list of vectors")
        norms = np.linalg.norm(rows, axis=1, keepdims=True)
        if not (np.isfinite(norms).all() and (norms > 0).all()):
            raise ValueError("not finite, or all zero")
        return (rows / norms).astype("float32")
    except Exception as exc:
        reason = describe_error(exc)
        pause = not (isinstance(exc, httpx.HTTPStatusError)
                     and exc.response.status_code in _QUERY_STATUSES)
    # Raised outside the handler so the original is not kept as __context__.
    raise VectorsUnavailable(reason, pause)


def store_path(slug: str) -> Path:
    return Path.home() / ".hpc-agent" / "docs_index" / f"{slug}.npz"


def _expected(chunks: list[dict], base_url: str, model: str) -> Stamp:
    return Stamp(FORMAT, base_url.rstrip("/"), model, 0, len(chunks), guide_hash(chunks))


def _read(path: Path) -> tuple[Stamp, np.ndarray | None]:
    with np.load(path, allow_pickle=False) as data:
        fields = json.loads(str(data["stamp"]))
        if fields["format"] != FORMAT:
            return Stamp(fields["format"], "", "", 0, 0, ""), None
        stamp = Stamp(**fields)
        rows = data["vectors"].astype("float32")
    if rows.shape != (stamp.sections, stamp.dimension) or not np.isfinite(rows).all():
        raise ValueError("vectors do not fit the stamp")
    return stamp, rows


def _load(path: Path, expected: Stamp) -> tuple[str, Stamp | None, np.ndarray | None]:
    """(why the file cannot serve `expected`, its stamp, its vectors).

    Vectors come back only when they can be used; no file gives ("", None, None).
    """
    try:
        if not path.exists():
            return "", None, None
        stored, rows = _read(path)
    except Exception:  # a damaged file raises many types, all meaning rebuild
        return _UNREADABLE, None, None
    why = "; ".join(describe_changes(stored, expected))
    return why, stored, None if why else rows


def _save(path: Path, stamp: Stamp, rows: np.ndarray) -> bool:
    temp = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        # Parallel sessions share the store: each writes its own file, and the
        # rename leaves one complete winner.
        handle, temp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        with os.fdopen(handle, "wb") as f:
            np.savez(f, vectors=rows, stamp=json.dumps(asdict(stamp)))
        os.replace(temp, path)
    except Exception:  # the vectors are already in memory; search goes on
        if temp is not None:
            with contextlib.suppress(OSError):
                os.unlink(temp)
        return False
    return True


def inspect_store(slug: str, chunks: list[dict], base_url: str, model: str) -> str:
    """What the next search would do, without writing or calling anything.

    Offline, so a new vector size or a model swapped behind its name cannot show.
    """
    if not chunks:
        return "nothing to index"
    why, _, rows = _load(store_path(slug), _expected(chunks, base_url, model))
    if why:
        return f"rebuild: {why}"
    return "create" if rows is None else "reuse"


class VectorStore:
    """One facility's vectors, for the life of a session."""

    def __init__(self, slug: str, chunks: list[dict]):
        self.path = store_path(slug)
        self.chunks = chunks
        self._lock = threading.Lock()
        self._memory: tuple[Stamp, np.ndarray] | None = None
        self._failures: dict[tuple[str, str, str], tuple[float, str]] = {}

    def query(self, text: str, top_k: int, client) -> tuple[list[dict], str]:
        """(hits, notice) for `text`; the notice is empty when nothing changed."""
        if not self.chunks:
            return [], ""
        # A lone surrogate cannot be sent, and would read as a dead endpoint.
        text = text.encode(errors="replace").decode()
        attempt = (client.base_url, client.model, client.key_name)
        with self._lock:
            failed_at, reason = self._failures.get(attempt, (None, ""))
            if failed_at is not None and _clock() - failed_at < RETRY_SECONDS:
                raise VectorsUnavailable(
                    f"{reason}; the endpoint was not tried again, and will be "
                    f"after at most {RETRY_SECONDS // 60} minutes")
            try:
                q, rows, notice = self._vectors_for(text, client)
            except VectorsUnavailable as exc:
                if exc.pause:
                    self._failures[attempt] = (_clock(), exc.reason)
                raise
        scores = rows @ q
        hits = [
            {**self.chunks[i], "score": float(scores[i]), "method": "vector"}
            for i in np.argsort(-scores)[:top_k]
        ]
        return hits, notice

    def _vectors_for(self, text: str, client) -> tuple[np.ndarray, np.ndarray, str]:
        expected = _expected(self.chunks, client.base_url, client.model)
        if self._memory is not None:
            stamp, rows = self._memory
            if not describe_changes(stamp, expected):
                q = embed_rows(client, [text])[0]
                if len(q) == stamp.dimension:
                    return q, rows, ""
                return self._build(text, client, expected, stamp, "")
        why, stored, rows = _load(self.path, expected)
        if stored is None and not why and self._memory is not None:
            stored = self._memory[0]  # no file, yet this is not a first time
        if rows is not None:
            q, probe = embed_rows(client, [text, chunk_text(self.chunks[0])])
            if len(q) == stored.dimension:
                if float(rows[0] @ probe) >= SAME_MODEL_COSINE:
                    self._memory = (stored, rows)
                    return q, rows, ""
                why = (f"the server's answers for {client.model} "
                       "no longer match the stored ones")
        return self._build(text, client, expected, stored, why)

    def _build(self, text: str, client, expected: Stamp, old: Stamp | None,
               why: str) -> tuple[np.ndarray, np.ndarray, str]:
        answers = embed_rows(client, [chunk_text(c) for c in self.chunks] + [text])
        rows, q = answers[:-1], answers[-1]
        stamp = replace(expected, dimension=rows.shape[1])
        if old is not None:
            # Only now is the vector size known, so compare again to report it.
            why = "; ".join(describe_changes(old, stamp)) or why
        done = f"rebuilt; {why}" if why else (
            f"created for the first time, {stamp.sections} sections, model {stamp.model}")
        if not _save(self.path, stamp, rows):
            done += "; the index could not be saved"
        self._memory = (stamp, rows)
        return q, rows, f"[docs_index: {done}]"

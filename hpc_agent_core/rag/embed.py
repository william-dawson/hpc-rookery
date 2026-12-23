"""Client for an OpenAI-compatible `/v1/embeddings` endpoint (the shape exposed
by vLLM, text-embeddings-inference, llama.cpp server, etc.).

The client is given the *name* of the environment variable holding the key. The
value is read while the request header is built and kept nowhere.

Extending this: a facility cannot edit this file, and docs search builds its
client from the user's settings, so an endpoint has to speak this dialect.
"""
import ipaddress
import logging
import os
from urllib.parse import urlsplit

import httpx

from hpc_agent_core.config import EmbedSettings

# At DEBUG, httpcore logs the exception for a header it refuses to send, and
# that text quotes the key. Its level is held up, since we never look at keys.
logging.getLogger("httpcore").setLevel(logging.INFO)


def is_loopback(url: str) -> bool:
    """Whether `url` names this machine, so a request to it never leaves it."""
    host = urlsplit(url).hostname or ""
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class EmbeddingClient:
    def __init__(self, base_url: str, model: str, key_name: str = ""):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.key_name = key_name  # empty: no key is sent

    def embed(self, texts: list[str]) -> list[list[float]]:
        headers = {"Content-Type": "application/json"}
        if self.key_name:
            headers["Authorization"] = f"Bearer {os.environ[self.key_name]}"
        response = httpx.post(
            f"{self.base_url}/embeddings",
            json={"model": self.model, "input": texts},
            headers=headers,
            timeout=httpx.Timeout(connect=3.0, read=30.0, write=10.0, pool=5.0),
            # A proxy variable would otherwise carry a local request, key
            # included, to another machine.
            trust_env=not is_loopback(self.base_url),
        )
        response.raise_for_status()
        data = response.json()["data"]
        # The API may return items out of order; sort by index.
        data.sort(key=lambda item: item["index"])
        return [item["embedding"] for item in data]


def get_client(settings: EmbedSettings) -> EmbeddingClient:
    """A client for usable `settings` (no `problem`)."""
    return EmbeddingClient(settings.base_url, settings.model, settings.key_name)

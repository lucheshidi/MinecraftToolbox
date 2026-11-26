# -*- coding: utf-8 -*-
"""The single place that performs HTTP requests."""
import hashlib
import urllib.request
from typing import Callable, Optional

Fetch = Callable[[str], bytes]

USER_AGENT = "MinecraftToolbox/0.1"
CHUNK_SIZE = 256 * 1024


def http_get(url: str, timeout: float = 15) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def http_download(
    url: str,
    destination: str,
    timeout: float = 30,
    cancellation=None,
    progress: Optional[Callable[[int], None]] = None,
) -> str:
    """Stream a response directly to disk, avoiding whole-file memory buffering."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    received = 0
    digest = hashlib.sha1()
    with urllib.request.urlopen(req, timeout=timeout) as response:
        with open(destination, "wb") as file:
            while True:
                if cancellation is not None:
                    cancellation.check()
                chunk = response.read(CHUNK_SIZE)
                if not chunk:
                    break
                file.write(chunk)
                digest.update(chunk)
                received += len(chunk)
                if progress:
                    progress(received)
    return digest.hexdigest()

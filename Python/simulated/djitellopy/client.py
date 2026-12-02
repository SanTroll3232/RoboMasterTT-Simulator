"""Synchronous JSON-lines client for the Unity TT simulator.

Wire format: UTF-8 JSON + '\\n' per request/response. Each request has an id;
completed flight calls are only acknowledged when Unity finishes moving.
"""
from __future__ import annotations

import itertools
import json
import os
import socket
import threading
from typing import Any


class SimConnectionError(RuntimeError):
    pass


class SimClient:
    def __init__(self, host: str | None = None, port: int | None = None):
        self.host = host or os.getenv("TT_SIM_HOST", "127.0.0.1")
        self.port = int(port or os.getenv("TT_SIM_COMMAND_PORT", "9911"))
        self._socket: socket.socket | None = None
        self._stream = None
        self._lock = threading.RLock()
        self._ids = itertools.count(1)

    def connect(self):
        with self._lock:
            if self._socket is not None:
                return
            try:
                sock = socket.create_connection((self.host, self.port), timeout=6)
                sock.settimeout(180)
                self._socket = sock
                self._stream = sock.makefile("r", encoding="utf-8", newline="\n")
                reply = self.request("ping")
                if not reply.get("ok"):
                    raise SimConnectionError("Unity server did not respond to ping")
            except Exception as exc:
                self.close()
                raise SimConnectionError(
                    f"Cannot connect to TT Unity simulator at {self.host}:{self.port}. "
                    "Open Unity scene and press Play first."
                ) from exc

    def request(self, op: str, *, a: int = 0, b: int = 0, c: int = 0,
                d: int = 0, value: str = "") -> dict[str, Any]:
        with self._lock:
            if self._socket is None or self._stream is None:
                raise SimConnectionError("Not connected. Call tello.connect() first.")
            token = str(next(self._ids))
            request = {"id": token, "op": op, "a": a, "b": b, "c": c, "d": d, "value": value}
            try:
                self._socket.sendall((json.dumps(request, separators=(",", ":")) + "\n").encode("utf-8"))
                line = self._stream.readline()
                if not line:
                    raise SimConnectionError("Unity command channel closed")
                response = json.loads(line)
                if response.get("id") != token:
                    raise SimConnectionError("Unexpected request ID in response")
                return response
            except (OSError, ValueError) as exc:
                raise SimConnectionError(f"Command {op!r} failed: {exc}") from exc

    def close(self):
        with self._lock:
            try:
                if self._stream is not None:
                    self._stream.close()
            finally:
                self._stream = None
                if self._socket is not None:
                    self._socket.close()
                self._socket = None

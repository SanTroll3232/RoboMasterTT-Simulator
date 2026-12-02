"""Background length-prefixed JPEG client; exposes DJITelloPy-like .frame."""
from __future__ import annotations

import os
import socket
import struct
import threading
import time

import cv2
import numpy as np


class BackgroundFrameRead:
    def __init__(self, port: int, width: int = 640, height: int = 480, host: str | None = None):
        self.host = host or os.getenv("TT_SIM_HOST", "127.0.0.1")
        self.port = port
        self.frame = np.zeros((height, width, 3), dtype=np.uint8)
        self.stopped = False
        self.frame_count = 0
        self.last_frame_time = 0.0
        self.last_error = ""
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._sock: socket.socket | None = None

    def start(self):
        if self._thread is not None and self._thread.is_alive():
            return self
        self._stop.clear()
        self.stopped = False
        self._thread = threading.Thread(target=self._loop, name=f"TT JPEG {self.port}", daemon=True)
        self._thread.start()
        return self

    def _read_exact(self, sock: socket.socket, n: int) -> bytes:
        data = bytearray()
        while len(data) < n and not self._stop.is_set():
            try:
                part = sock.recv(n - len(data))
            except socket.timeout:
                continue
            if not part:
                raise ConnectionError("Video connection closed")
            data.extend(part)
        if len(data) != n:
            raise ConnectionError("Video stream stopped")
        return bytes(data)

    def _loop(self):
        while not self._stop.is_set():
            try:
                with socket.create_connection((self.host, self.port), timeout=2) as sock:
                    self._sock = sock
                    sock.settimeout(0.5)
                    while not self._stop.is_set():
                        (length,) = struct.unpack(">I", self._read_exact(sock, 4))
                        if not 0 < length <= 10_000_000:
                            raise ValueError(f"Invalid JPEG payload length {length}")
                        payload = self._read_exact(sock, length)
                        array = np.frombuffer(payload, dtype=np.uint8)
                        decoded = cv2.imdecode(array, cv2.IMREAD_COLOR)
                        if decoded is not None:
                            if os.getenv("TT_SIM_FLIP_VIDEO", "0") == "1":
                                decoded = cv2.flip(decoded, 0)
                            self.frame = decoded
                            self.frame_count += 1
                            self.last_frame_time = time.monotonic()
            except (OSError, ConnectionError, ValueError) as exc:
                self.last_error = str(exc)
                if not self._stop.is_set():
                    self._stop.wait(0.35)
            finally:
                self._sock = None
        self.stopped = True

    def wait_for_frame(self, timeout: float = 5.0) -> bool:
        deadline = time.monotonic() + timeout
        while self.frame_count == 0 and time.monotonic() < deadline and not self._stop.is_set():
            time.sleep(0.02)
        return self.frame_count > 0

    def stop(self):
        self._stop.set()
        try:
            if self._sock is not None:
                self._sock.shutdown(socket.SHUT_RDWR)
                self._sock.close()
        except OSError:
            pass
        if self._thread is not None and threading.current_thread() != self._thread:
            self._thread.join(timeout=2)
        self.stopped = True

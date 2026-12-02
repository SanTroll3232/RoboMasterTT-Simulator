"""Own one loopback relay and its camera worker, away from the Tk thread."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import json
import os
from pathlib import Path
import queue
import socket
import subprocess
import sys
import threading
import time
from urllib.request import urlopen
from uuid import uuid4

from websockets.asyncio.client import connect
from websockets.exceptions import WebSocketException

from .relay import HERE, REFERENCE, ROOT

LOGS = HERE / "logs"
WORKER_PYTHON = Path(sys.executable).with_name("python.exe") if os.name == "nt" else sys.executable


def check_unity(port: int = 9911) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.2):
            return True
    except OSError:
        return False


class Session:
    def __init__(self, mode: str, esp_url: str = ""):
        self.mode = mode
        self.esp_url = esp_url
        self.messages = queue.SimpleQueue()
        self.commands = queue.SimpleQueue()
        self.done = threading.Event()
        self.ws_ready = threading.Event()
        self.frame: tuple[float, bytes] | None = None
        self.port: int | None = None
        self.thread = threading.Thread(target=self._run, name="twin-session", daemon=True)
        self.thread.start()

    def send(self, command: str, **data) -> str | None:
        if not self.ws_ready.is_set() or self.done.is_set():
            return None
        command_id = uuid4().hex
        self.commands.put({"type": "cmd", "id": command_id, "cmd": command, **data})
        return command_id

    def close(self) -> None:
        self.done.set()

    def photo(self, path: str, callback: Callable[[bytes | None], None]) -> None:
        def fetch():
            payload = None
            if self.port and path.startswith("/incidents/") and path.endswith("/photo.jpg"):
                try:
                    with urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=3) as source:
                        raw = source.read(600_001)
                        if len(raw) <= 600_000:
                            payload = raw
                except OSError:
                    pass
            callback(payload)

        threading.Thread(target=fetch, daemon=True).start()

    def _report(self, message: str, level: str = "info"):
        self.messages.put({"type": "event", "message": message, "level": level})

    @staticmethod
    def _worker(name: str, args: list[str], cwd: Path, on_line=None) -> subprocess.Popen:
        LOGS.mkdir(exist_ok=True)
        env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
        proc = subprocess.Popen(
            [str(WORKER_PYTHON), "-u", *args], cwd=cwd, env=env, stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
            errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

        def record():
            with proc.stdout, (LOGS / f"{name}.log").open("w", encoding="utf-8") as log:
                for line in proc.stdout:
                    log.write(line)
                    log.flush()
                    if on_line is not None:
                        on_line(line)

        threading.Thread(target=record, name=f"{name}-log", daemon=True).start()
        return proc

    def _run(self):
        relay = bridge = unity = None
        try:
            LOGS.mkdir(exist_ok=True)
            if self.mode == "sim" and not check_unity():
                executable = ROOT / "UnityProject.exe"
                unity = subprocess.Popen(
                    [str(executable), "-screen-fullscreen", "0", "-screen-width", "960", "-screen-height", "600",
                     "-logFile", str(LOGS / "unity.log")],
                    cwd=ROOT,
                )
            ready = threading.Event()

            def on_relay_line(line):
                if line.startswith("TWIN_READY "):
                    self.port = int(line.split()[1])
                    ready.set()

            relay = self._worker("relay", ["-m", "DesktopTwin.relay", self.mode], ROOT, on_relay_line)
            deadline = time.monotonic() + 20
            while not ready.wait(0.15):
                if self.done.is_set():
                    return
                if relay.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError("중계 서버를 시작할 수 없습니다. logs/relay.log를 확인하세요.")
            if self.done.is_set():
                return
            args = ["-m", "DesktopTwin.camera", "--server", f"http://127.0.0.1:{self.port}",
                    "--synthetic", "off" if self.mode == "real" else "on"]
            if self.esp_url:
                args += ["--esp32-url", self.esp_url]
            bridge = self._worker("camera", args, ROOT)
            asyncio.run(self._connect(relay, bridge))
        except (OSError, RuntimeError) as exc:
            if not self.done.is_set():
                message = str(exc)
                if self.mode == "sim" and getattr(exc, "winerror", None) == 4551:
                    message = "Windows 앱 제어가 Unity 실행 파일을 차단했습니다. Unity Editor에서 Main을 실행하세요."
                self._report(message, "error")
                self.messages.put({"type": "session_failed"})
        finally:
            self.ws_ready.clear()
            if bridge is not None:
                bridge.stdin.close()
                try:
                    bridge.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    bridge.terminate()
                    bridge.wait()
            if relay is not None:
                relay.stdin.close()
                try:
                    relay.wait(timeout=6)
                except subprocess.TimeoutExpired:
                    if self.mode != "real":
                        relay.kill()
                        relay.wait()
            # Keep the existing 3D simulator usable after the desktop session relinquishes it.
            if unity is not None and unity.poll() not in (None, 0) and not self.done.is_set():
                self._report("Unity가 종료되었습니다. logs/unity.log를 확인하세요.", "warn")

    async def _connect(self, relay, bridge):
        video_task = asyncio.create_task(self._read_video())
        try:
            camera_reported = False
            async with connect(f"ws://127.0.0.1:{self.port}/ws", proxy=None,
                               open_timeout=3, close_timeout=0.4) as ws:
                self.ws_ready.set()
                next_ping = 0.0
                while not self.done.is_set():
                    if relay.poll() is not None:
                        raise RuntimeError("중계 서버 연결이 끊겼습니다. logs/relay.log를 확인하세요.")
                    if not camera_reported and bridge.poll() is not None:
                        self._report("카메라 모듈이 종료되었습니다. logs/camera.log를 확인하세요.", "warn")
                        camera_reported = True
                    now = time.monotonic()
                    if now >= next_ping:
                        await ws.send('{"type":"ping"}')
                        next_ping = now + 0.8
                    while not self.commands.empty():
                        await ws.send(json.dumps(self.commands.get_nowait(), allow_nan=False))
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=0.1)
                    except TimeoutError:
                        continue
                    message = json.loads(raw)
                    if message.get("type") != "pong":
                        self.messages.put(message)
        except (WebSocketException, OSError) as exc:
            raise RuntimeError(f"중계 서버 연결 종료: {exc}") from exc
        finally:
            self.ws_ready.clear()
            video_task.cancel()
            await asyncio.gather(video_task, return_exceptions=True)

    async def _read_video(self):
        while not self.done.is_set():
            try:
                async with connect(f"ws://127.0.0.1:{self.port}/ws/video", proxy=None,
                                   open_timeout=2, close_timeout=0.3) as ws:
                    async for message in ws:
                        if isinstance(message, bytes):
                            self.frame = time.monotonic(), message
                        else:
                            status = json.loads(message)
                            if not status.get("live", False):
                                self.frame = None
                        if self.done.is_set():
                            return
            except (WebSocketException, OSError):
                self.frame = None
            await asyncio.sleep(1)

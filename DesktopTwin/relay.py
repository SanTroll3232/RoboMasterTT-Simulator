"""Run the pinned drone-control-app relay as a local desktop worker."""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import replace
import logging
from math import isfinite
import os
from pathlib import Path
import socket
import sys
import threading
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REFERENCE = HERE / "reference"
SETTINGS = REFERENCE / "config" / "settings.toml"


def fresh_tello_state():
    """DJITelloPy 2.5 returns the same dictionary until another UDP packet arrives."""
    last = None
    changed_at = 0.0

    def read(tello):
        nonlocal last, changed_at
        state = tello.get_current_state()
        now = time.monotonic()
        if state is not last:
            last, changed_at = state, now
        if not state or now - changed_at > 1.0:
            raise OSError("RoboMaster TT 상태 패킷 수신 중단")
        return state

    return read


async def serve(mode: str, parent_closed: threading.Event, *, watch_parent=False) -> None:
    sys.path.insert(0, str(REFERENCE / "server"))
    from drone_server.app import create_app
    from drone_server.backends import create_backend
    from drone_server.serve import install_log_filters, make_server
    from drone_server.settings import load_settings, validate

    settings = load_settings(SETTINGS)
    if mode == "sim":
        settings = replace(settings, sim=replace(
            settings.sim, simulator_python_dir=str(ROOT / "Python"), pos_source="sim_truth",
        ))
    elif mode == "real":
        settings = replace(settings, real=replace(settings.real, pos_source="vision"))
    validate(settings)

    backend = create_backend(mode, settings)
    if mode == "real":
        backend._read_state = fresh_tello_state()
    app = create_app(settings, backend)
    controller = app.state.controller
    original_state = controller.state_message

    def state_message():
        message = original_state()
        raw = getattr(backend, "_raw", {}) if message["connected"] else {}
        message["sensors"] = {
            name: raw[key] for key, name in (
                ("vgx", "vx"), ("vgy", "vy"), ("vgz", "vz"),
                ("temph", "temp_c"), ("time", "flight_s"),
            ) if isinstance(raw.get(key), (int, float)) and isfinite(raw[key])
        }
        attitude = backend.attitude() if raw else None
        if attitude:
            message["sensors"].update(
                (key, value) for key, value in attitude.items()
                if key != "flying" and isfinite(value)
            )
        return message

    controller.state_message = state_message
    install_log_filters()
    if watch_parent:
        def wait_for_parent():
            os.read(sys.stdin.fileno(), 1)
            parent_closed.set()
        threading.Thread(target=wait_for_parent, daemon=True).start()

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        server = make_server(app, "127.0.0.1", port, lifespan="on", ws="websockets-sansio",
                             log_level="info")
        task = asyncio.create_task(server.serve(sockets=[listener]))
        while not server.started and not task.done():
            await asyncio.sleep(0.025)
        if server.started:
            print(f"TWIN_READY {port}", flush=True)
        while not task.done() and not parent_closed.is_set():
            await asyncio.sleep(0.1)
        if not task.done():
            # A crashed window must leave the real-flight watchdog running through loss of heartbeat.
            if mode == "real" and (backend.telemetry().flying or controller.busy):
                await asyncio.sleep(settings.limits.link_timeout_s + 10)
            server.should_exit = True
        await task


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("mock", "sim", "real"))
    options = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    asyncio.run(serve(options.mode, threading.Event(), watch_parent=True))


if __name__ == "__main__":
    main()

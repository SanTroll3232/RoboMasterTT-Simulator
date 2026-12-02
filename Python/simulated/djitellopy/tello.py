"""Subset of DJITelloPy.Tello mapped to Unity simulator.

Units match DJITelloPy wherever implemented: distances in centimeters, rotations
in degrees, RC velocities in signed -100..100, get_height() in centimeters.
An extra camera is NOT part of the standard Tello interface.
"""
from __future__ import annotations

import os
from .client import SimClient
from .frame_read import BackgroundFrameRead


class TelloException(Exception):
    """Raised for simulated SDK command rejection or invalid usage."""


class Tello:
    RESOLUTION_480P = "low"
    RESOLUTION_720P = "high"
    FPS_5 = "low"
    FPS_15 = "middle"
    FPS_30 = "high"
    CAMERA_FORWARD = 0
    CAMERA_DOWNWARD = 1

    def __init__(self, host: str | None = None, command_port: int | None = None):
        self._client = SimClient(host, command_port)
        self._reader: BackgroundFrameRead | None = None
        self._connected = False
        self._streaming = False
        self._front_port = int(os.getenv("TT_SIM_FRONT_PORT", "9913"))
        self._resolution = self.RESOLUTION_720P

    def connect(self, wait_for_state: bool = True):
        self._client.connect()
        self._connected = True
        if wait_for_state:
            self.get_current_state()

    def _request(self, op: str, *, a: int = 0, b: int = 0, c: int = 0,
                 d: int = 0, value: str = "") -> dict:
        response = self._client.request(op, a=a, b=b, c=c, d=d, value=value)
        if not response.get("ok", False):
            raise TelloException(response.get("error") or f"Unity rejected command {op}")
        return response

    @staticmethod
    def _integer(value: int, name: str):
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{name} must be an int")
        return value

    def takeoff(self): self._request("takeoff")
    def land(self): self._request("land")
    def emergency(self): self._request("emergency")

    def _move(self, direction: str, distance: int):
        distance = self._integer(distance, "distance")
        if not 20 <= distance <= 500:
            raise TelloException("Move distance must be 20..500 cm")
        self._request(direction, a=distance)

    def move_forward(self, x: int): self._move("forward", x)
    def move_back(self, x: int): self._move("back", x)
    def move_left(self, x: int): self._move("left", x)
    def move_right(self, x: int): self._move("right", x)
    def move_up(self, x: int): self._move("up", x)
    def move_down(self, x: int): self._move("down", x)

    def rotate_clockwise(self, x: int):
        x = self._integer(x, "degrees")
        if not 1 <= x <= 360: raise TelloException("Angle must be 1..360")
        self._request("cw", a=x)

    def rotate_counter_clockwise(self, x: int):
        x = self._integer(x, "degrees")
        if not 1 <= x <= 360: raise TelloException("Angle must be 1..360")
        self._request("ccw", a=x)

    def go_xyz_speed(self, x: int, y: int, z: int, speed: int):
        for n, v in (("x", x), ("y", y), ("z", z), ("speed", speed)):
            self._integer(v, n)
        if not all(-500 <= p <= 500 for p in (x, y, z)) or not 10 <= speed <= 100:
            raise TelloException("go xyz: -500..500 cm, speed: 10..100 cm/s")
        if x == y == z == 0: raise TelloException("go xyz destination cannot be zero")
        self._request("go", a=x, b=y, c=z, d=speed)

    def set_speed(self, x: int):
        x = self._integer(x, "speed")
        if not 10 <= x <= 100: raise TelloException("Speed must be 10..100 cm/s")
        self._request("set_speed", a=x)

    def send_rc_control(self, left_right_velocity: int, forward_backward_velocity: int,
                        up_down_velocity: int, yaw_velocity: int):
        args = [self._integer(v, "RC velocity") for v in
                (left_right_velocity, forward_backward_velocity, up_down_velocity, yaw_velocity)]
        args = [max(-100, min(100, x)) for x in args]
        self._request("rc", a=args[0], b=args[1], c=args[2], d=args[3])

    def streamon(self):
        if self._streaming: return
        self._request("stream_on")
        self._streaming = True

    def streamoff(self):
        if self._reader is not None:
            self._reader.stop()
            self._reader = None
        if self._connected:
            self._request("stream_off")
        self._streaming = False

    def get_frame_read(self, with_queue: bool = False, max_queue_len: int = 32):
        if with_queue: raise NotImplementedError("Queued frames are not implemented in the simulator")
        if not self._streaming: raise TelloException("Call tello.streamon() before get_frame_read()")
        if self._reader is None or self._reader.stopped:
            width, height = (1280, 720) if self._resolution == "high" else (640, 480)
            self._reader = BackgroundFrameRead(self._front_port, width, height, self._client.host).start()
        return self._reader

    def set_video_resolution(self, resolution: str):
        if resolution not in ("low", "high"):
            raise TelloException("Use Tello.RESOLUTION_480P or RESOLUTION_720P")
        self._request("set_video_resolution", value=resolution)
        self._resolution = resolution

    def set_video_fps(self, fps: str):
        if fps not in ("low", "middle", "high"):
            raise TelloException("Use Tello.FPS_5, FPS_15 or FPS_30")
        self._request("set_video_fps", value=fps)

    def set_video_direction(self, direction: int):
        raise NotImplementedError(
            "Built-in downward VPS feed is not emulated. The separately attached "
            "external bottom camera is accessed through tt_extra_camera.TTBottomCamera."
        )

    def get_current_state(self) -> dict:
        raw = self._request("get_state").get("state") or {}
        # Do not reveal simulator ground truth through DJITelloPy's sensor interface.
        sdk_fields = ("bat", "h", "tof", "yaw", "pitch", "roll", "vgx", "vgy", "vgz",
                      "agx", "agy", "agz", "templ", "temph", "time", "baro")
        return {key: raw[key] for key in sdk_fields if key in raw}

    def get_sim_debug_state(self) -> dict:
        """SIMULATION ONLY. Ground truth; must not be used for real-drone control."""
        return self._request("get_state").get("state") or {}

    def get_state_field(self, name: str):
        state = self.get_current_state()
        if name not in state: raise TelloException("Unknown telemetry field: " + name)
        return state[name]

    def get_battery(self) -> int: return int(self.get_state_field("bat"))
    def get_height(self) -> int: return int(self.get_state_field("h"))
    def get_distance_tof(self) -> int: return int(self.get_state_field("tof"))
    def get_yaw(self) -> int: return int(self.get_state_field("yaw"))
    def get_pitch(self) -> int: return int(self.get_state_field("pitch"))
    def get_roll(self) -> int: return int(self.get_state_field("roll"))
    def get_speed_x(self) -> int: return int(self.get_state_field("vgx"))
    def get_speed_y(self) -> int: return int(self.get_state_field("vgy"))
    def get_speed_z(self) -> int: return int(self.get_state_field("vgz"))
    def get_acceleration_x(self): return self.get_state_field("agx")
    def get_acceleration_y(self): return self.get_state_field("agy")
    def get_acceleration_z(self): return self.get_state_field("agz")
    def get_barometer(self): return self.get_state_field("baro")
    def get_temperature(self) -> int:
        return (int(self.get_state_field("templ")) + int(self.get_state_field("temph"))) // 2
    def get_flight_time(self) -> int: return int(self.get_state_field("time"))

    def send_overlay(self, annotation: str):
        """SIM ONLY: send a brief detection annotation to the Unity FPV UI."""
        self._request("overlay", value=annotation[:150])

    def send_command_with_return(self, command: str, timeout: int = 10) -> str:
        """Recognize the selected SDK 3.0 command subset; timeout handled by transport."""
        parts = command.lower().strip().split()
        if not parts: return "error"
        op = parts[0]
        try:
            if op == "command": self.connect(); return "ok"
            if op in ("takeoff", "land", "emergency"):
                getattr(self, op)(); return "ok"
            if op in ("forward", "back", "left", "right", "up", "down") and len(parts) == 2:
                self._move(op, int(parts[1])); return "ok"
            if op in ("cw", "ccw") and len(parts) == 2:
                self._request(op, a=int(parts[1])); return "ok"
            if op == "speed" and len(parts) == 2:
                self.set_speed(int(parts[1])); return "ok"
            if op == "go" and len(parts) == 5:
                self.go_xyz_speed(*map(int, parts[1:])); return "ok"
            if op == "rc" and len(parts) == 5:
                self.send_rc_control(*map(int, parts[1:])); return "ok"
            if op == "battery?": return str(self.get_battery())
            if op == "height?": return str(self.get_height())
            if op == "tof?": return str(self.get_distance_tof())
            if op == "time?": return str(self.get_flight_time())
            return "error Unsupported simulated raw SDK command"
        except (TelloException, ValueError) as exc:
            return "error " + str(exc)

    def send_control_command(self, command: str, timeout: int = 10):
        result = self.send_command_with_return(command, timeout)
        if not result.startswith("ok"):
            raise TelloException(result)

    def send_command_without_return(self, command: str):
        self.send_command_with_return(command)

    def end(self):
        try:
            if self._streaming: self.streamoff()
            if self._connected:
                try:
                    if self.get_sim_debug_state().get("flying"):
                        self.land()
                except Exception:
                    pass
        finally:
            self._client.close()
            self._connected = False

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.end()

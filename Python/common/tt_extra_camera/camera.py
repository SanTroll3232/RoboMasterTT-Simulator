"""Extra physical downward camera — deliberately NOT the built-in VPS camera.

Sim mode: the Unity JPEG stream, port 9914 by default.
Real mode: a separate USB/network camera accessible to OpenCV VideoCapture.
When the physical camera is selected, update the camera_source and calibrate FOV.
"""
from __future__ import annotations

import os
import cv2


class TTBottomCamera:
    def __init__(self, simulated: bool = True, camera_source: int | str = 0,
                 host: str | None = None, port: int | None = None):
        self.simulated = simulated
        self.camera_source = camera_source
        self.host = host or os.getenv("TT_SIM_HOST", "127.0.0.1")
        self.port = port or int(os.getenv("TT_SIM_BOTTOM_PORT", "9914"))
        self._reader = None
        self._capture = None

    def connect(self):
        if self.simulated:
            # Imported lazily: hardware-only usage does not require the simulator package.
            from djitellopy.frame_read import BackgroundFrameRead
            self._reader = BackgroundFrameRead(self.port, 640, 480, self.host).start()
        else:
            self._capture = cv2.VideoCapture(self.camera_source)
            if not self._capture.isOpened():
                raise RuntimeError(f"Could not open external camera: {self.camera_source}")
        return self

    def get_frame(self):
        if self.simulated:
            if self._reader is None: raise RuntimeError("Call bottom_camera.connect() first")
            return self._reader.frame
        if self._capture is None: raise RuntimeError("Call bottom_camera.connect() first")
        ok, frame = self._capture.read()
        return frame if ok else None

    def wait_for_frame(self, timeout: float = 5.0) -> bool:
        if self.simulated:
            return self._reader is not None and self._reader.wait_for_frame(timeout)
        return self.get_frame() is not None

    def close(self):
        if self._reader is not None: self._reader.stop(); self._reader = None
        if self._capture is not None: self._capture.release(); self._capture = None

    def __enter__(self): return self.connect()
    def __exit__(self, exc_type, exc, tb): self.close()

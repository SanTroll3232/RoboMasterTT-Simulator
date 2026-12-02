"""Check JPEG network framing and the independent external camera client."""
import socket
import struct
import sys
import threading
import unittest
from pathlib import Path

import cv2
import numpy as np

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "simulated"))
sys.path.insert(0, str(BASE / "common"))
from djitellopy.frame_read import BackgroundFrameRead
from tt_extra_camera import TTBottomCamera


def once_video_server():
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    port = listener.getsockname()[1]
    def worker():
        try:
            listener.settimeout(3)
            with listener.accept()[0] as client:
                image = np.zeros((60, 80, 3), np.uint8)
                image[:, :] = (30, 65, 220)
                ok, enc = cv2.imencode(".jpg", image)
                assert ok
                payload = enc.tobytes()
                client.sendall(struct.pack(">I", len(payload)) + payload)
                threading.Event().wait(0.2)
        finally:
            listener.close()
    t = threading.Thread(target=worker, daemon=True)
    t.start()
    return port, t


class StreamTests(unittest.TestCase):
    def test_front_jpeg_frame(self):
        port, server = once_video_server()
        video = BackgroundFrameRead(port=port, host="127.0.0.1").start()
        try:
            self.assertTrue(video.wait_for_frame(3))
            self.assertEqual(video.frame.shape, (60, 80, 3))
            self.assertGreater(int(video.frame[0, 0, 2]), 160)
        finally:
            video.stop()
            server.join(timeout=2)

    def test_external_bottom_separate_port(self):
        port, server = once_video_server()
        with TTBottomCamera(simulated=True, port=port) as bottom:
            self.assertTrue(bottom.wait_for_frame(3))
            self.assertEqual(bottom.get_frame().shape, (60, 80, 3))
        server.join(timeout=2)


if __name__ == "__main__": unittest.main()

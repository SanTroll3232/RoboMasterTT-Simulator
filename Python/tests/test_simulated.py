"""Unit tests do not require Unity; local fake TCP command server is used."""
import json
import socketserver
import sys
import threading
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "simulated"))
sys.path.insert(0, str(BASE / "common"))
sys.path.insert(0, str(BASE))

from djitellopy import Tello, TelloException
from control.pid import PID
from control.waypoints import RelativeWaypointNavigator


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        while True:
            line = self.rfile.readline()
            if not line: break
            request = json.loads(line)
            self.server.commands.append(request)
            state = {
                "bat": 87, "h": 112, "tof": 112, "yaw": 23, "pitch": 0, "roll": 0,
                "vgx": 0, "vgy": 0, "vgz": 0, "agx": 0, "agy": 0, "agz": 0,
                "templ": 35, "temph": 37, "time": 11, "baro": 1.12,
                "world_x": 1234.0, "flying": False
            }
            reply = {"id": request["id"], "ok": True, "value": "ok", "error": "",
                     "state": state if request["op"] == "get_state" else None}
            self.wfile.write((json.dumps(reply) + "\n").encode())


class MockServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


class TelloProtocolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = MockServer(("127.0.0.1", 0), Handler)
        cls.server.commands = []
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def setUp(self):
        self.tello = Tello(host="127.0.0.1", command_port=self.server.server_address[1])
        self.tello.connect()
        self.server.commands.clear()

    def tearDown(self):
        self.tello.end()

    def test_tello_movement_and_rc_mapping(self):
        self.tello.takeoff()
        self.tello.move_forward(100)
        self.tello.rotate_clockwise(90)
        self.tello.go_xyz_speed(20, 30, 40, 40)
        self.tello.send_rc_control(120, -25, 10, 5)
        self.assertEqual([x["op"] for x in self.server.commands],
                         ["takeoff", "forward", "cw", "go", "rc"])
        self.assertEqual(self.server.commands[-1]["a"], 100)

    def test_invalid_distance(self):
        with self.assertRaises(TelloException): self.tello.move_up(10)

    def test_sensor_state_filters_ground_truth(self):
        values = self.tello.get_current_state()
        self.assertEqual(values["bat"], 87)
        self.assertEqual(self.tello.get_height(), 112)
        self.assertNotIn("world_x", values)
        self.assertEqual(self.tello.get_sim_debug_state()["world_x"], 1234.0)

    def test_video_and_external_camera_are_separate(self):
        self.tello.streamon()
        self.assertEqual(self.server.commands[-1]["op"], "stream_on")
        self.tello.streamoff()
        self.assertEqual(self.server.commands[-1]["op"], "stream_off")

    def test_raw_sdk_compatibility(self):
        self.assertEqual(self.tello.send_command_with_return("forward 50"), "ok")
        self.assertEqual(self.tello.send_command_with_return("battery?"), "87")
        self.assertTrue(self.tello.send_command_with_return("flip f").startswith("error"))


class NavigationTests(unittest.TestCase):
    def test_pid_saturation(self):
        pid = PID(1, 0, 0, output_min=-20, output_max=20)
        self.assertEqual(pid.update(100, dt=.1), 20)
        self.assertEqual(pid.update(-100, dt=.1), -20)

    def test_waypoint_commands(self):
        class Dummy:
            calls = []
            def move_forward(self, n): self.calls.append(("forward", n))
            def rotate_clockwise(self, n): self.calls.append(("cw", n))
            def rotate_counter_clockwise(self, n): self.calls.append(("ccw", n))
        drone = Dummy()
        nav = RelativeWaypointNavigator(drone)
        nav.goto(0, 100)
        nav.goto(100, 100)
        self.assertIn(("forward", 100), drone.calls)
        self.assertIn(("cw", 90), drone.calls)


if __name__ == "__main__": unittest.main()

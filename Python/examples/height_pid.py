"""Closed-loop altitude PID, compatible with real Tello get_height() telemetry."""
import time
from djitellopy import Tello
from control.pid import PID


def main():
    tello = Tello()
    tello.connect()
    pid = PID(0.8, 0.01, 0.13, output_min=-25, output_max=25)
    try:
        tello.takeoff()
        target_cm = 140
        for _ in range(60):
            height = tello.get_height()
            command = int(pid.update(target_cm - height))
            tello.send_rc_control(0, 0, command, 0)
            print("height:", height, "cm; RC:", command)
            time.sleep(.1)
    finally:
        try: tello.send_rc_control(0, 0, 0, 0)
        except Exception: pass
        try: tello.land()
        finally: tello.end()


if __name__ == "__main__": main()

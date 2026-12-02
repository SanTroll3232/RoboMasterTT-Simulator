"""Red-object tracking with image-space PID and safe bounded RC commands.

Demo target is a red ball in the Unity scene. For real flights, tune all gains
and verify safe speeds/clearances. No obstacle avoidance is provided.
"""
import time
import cv2
from djitellopy import Tello
from control.pid import PID
from vision.colors import detect_red_target


def main():
    tello = Tello()
    tello.connect()
    tello.streamon()
    reader = tello.get_frame_read()
    pid_yaw = PID(45, 0.0, 4, output_min=-28, output_max=28)
    pid_vertical = PID(35, 0.0, 2.5, output_min=-25, output_max=25)
    pid_forward = PID(110, 0.0, 2, output_min=-20, output_max=20)
    airborne = False
    try:
        print("Battery:", tello.get_battery())
        if not reader.wait_for_frame(8):
            raise RuntimeError("No front camera frames: check Unity Play mode")
        tello.takeoff()
        airborne = True
        start = time.monotonic()
        while time.monotonic() - start < 90:
            frame = reader.frame
            box, center, area, overlay = detect_red_target(frame)
            h, w = frame.shape[:2]
            cv2.circle(overlay, (w // 2, h // 2), 6, (255, 255, 255), 2)
            if center is None:
                tello.send_rc_control(0, 0, 0, 0)
            else:
                horizontal_error = (center[0] - w / 2) / (w / 2)
                vertical_error = (h / 2 - center[1]) / (h / 2)
                target_area_fraction = 0.045
                current_area_fraction = area / (w * h)
                fb = int(pid_forward.update(target_area_fraction - current_area_fraction))
                yaw = int(pid_yaw.update(horizontal_error))
                ud = int(pid_vertical.update(vertical_error))
                tello.send_rc_control(0, fb, ud, yaw)
                if hasattr(tello, "send_overlay"):
                    tello.send_overlay(f"red cx={center[0]}, cy={center[1]}, area={area:.0f}")
            cv2.imshow("OpenCV / Object Tracking", overlay)
            if cv2.waitKey(1) & 0xFF == ord("q"): break
            time.sleep(0.06)  # ~15 Hz control; camera and Unity run independently.
    finally:
        if airborne:
            try: tello.send_rc_control(0, 0, 0, 0)
            except Exception: pass
            try: tello.land()
            except Exception as exc: print("Landing error:", exc)
        tello.streamoff()
        tello.end()
        cv2.destroyAllWindows()


if __name__ == "__main__": main()

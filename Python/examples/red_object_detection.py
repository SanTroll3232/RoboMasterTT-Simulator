"""RoboMaster TT / Unity: real-time red-object detection using OpenCV.

This program only reads camera frames; it never takes off or moves the drone.
Run from the project's Python directory:
    .\run_sim.bat examples\red_object_detection.py
Or, with a real RoboMaster TT connected over Wi-Fi:
    .\run_real.bat examples\red_object_detection.py

Controls: Q or Escape = quit; M = show/hide the binary red-color mask.
"""

import time

import cv2
import numpy as np
from djitellopy import Tello


# Adjust these values if red objects are not recognized in your scene.
MIN_AREA = 300  # minimum detected region size, in pixels
LOW_RED_1 = np.array([0, 80, 60], dtype=np.uint8)
HIGH_RED_1 = np.array([12, 255, 255], dtype=np.uint8)
LOW_RED_2 = np.array([168, 80, 60], dtype=np.uint8)
HIGH_RED_2 = np.array([179, 255, 255], dtype=np.uint8)


def detect_red_objects(frame):
    """Return (annotated BGR frame, binary mask, number of detected objects)."""
    annotated = frame.copy()
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

    # Red wraps around the HSV hue boundary, so two ranges are needed.
    mask1 = cv2.inRange(hsv, LOW_RED_1, HIGH_RED_1)
    mask2 = cv2.inRange(hsv, LOW_RED_2, HIGH_RED_2)
    mask = cv2.bitwise_or(mask1, mask2)

    # Remove small noise and fill small holes in the detected region.
    kernel = np.ones((5, 5), dtype=np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    objects = sorted(
        (contour for contour in contours if cv2.contourArea(contour) >= MIN_AREA),
        key=cv2.contourArea,
        reverse=True,
    )

    height, width = frame.shape[:2]
    cv2.drawMarker(
        annotated, (width // 2, height // 2), (255, 255, 255),
        markerType=cv2.MARKER_CROSS, markerSize=22, thickness=2,
    )

    for index, contour in enumerate(objects, start=1):
        x, y, w, h = cv2.boundingRect(contour)
        area = cv2.contourArea(contour)
        moments = cv2.moments(contour)
        if moments["m00"]:
            cx = round(moments["m10"] / moments["m00"])
            cy = round(moments["m01"] / moments["m00"])
        else:
            cx, cy = x + w // 2, y + h // 2

        cv2.rectangle(annotated, (x, y), (x + w, y + h), (0, 255, 0), 2)
        cv2.circle(annotated, (cx, cy), 5, (0, 255, 255), -1)
        label = f"Red #{index}: ({cx}, {cy}) area={int(area)}"
        cv2.putText(
            annotated, label, (x, max(25, y - 10)),
            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2,
        )

    return annotated, mask, len(objects)


def main():
    tello = Tello()
    streaming = False
    show_mask = False
    last_time = time.monotonic()
    smoothed_fps = 0.0

    try:
        tello.connect()
        print(f"Connected. Battery: {tello.get_battery()}%")
        tello.streamon()
        streaming = True
        reader = tello.get_frame_read()

        # The simulator supplies this helper; standard DJITelloPy may not.
        if hasattr(reader, "wait_for_frame") and not reader.wait_for_frame(8):
            raise RuntimeError("No video received. Check that Unity is in Play mode.")

        print("Detecting RED objects. Q/Esc: quit, M: toggle color mask.")
        while True:
            frame = reader.frame
            if frame is None or frame.size == 0:
                time.sleep(0.03)
                continue

            annotated, mask, count = detect_red_objects(frame)

            now = time.monotonic()
            elapsed = max(now - last_time, 1e-6)
            last_time = now
            instant_fps = 1.0 / elapsed
            smoothed_fps = instant_fps if smoothed_fps == 0 else (0.85 * smoothed_fps + 0.15 * instant_fps)

            cv2.putText(
                annotated, f"Objects: {count} | Loop FPS: {smoothed_fps:.1f}",
                (15, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 2,
            )
            cv2.imshow("RoboMaster TT - Red Object Detection", annotated)
            if show_mask:
                cv2.imshow("Red Color Mask", mask)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("m"):
                show_mask = not show_mask
                if not show_mask:
                    cv2.destroyWindow("Red Color Mask")

    finally:
        if streaming:
            try:
                tello.streamoff()
            except Exception as exc:
                print("Stream shutdown warning:", exc)
        try:
            tello.end()
        except Exception as exc:
            print("Connection shutdown warning:", exc)
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()

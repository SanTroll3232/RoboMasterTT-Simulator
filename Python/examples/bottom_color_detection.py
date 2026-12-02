"""Find red markings from the separately attached downward-facing camera."""
import os
import cv2
from tt_extra_camera import TTBottomCamera
from vision.colors import detect_red_target


def main():
    simulated = os.getenv("TT_MODE", "sim") != "real"
    source = os.getenv("TT_BOTTOM_CAMERA_SOURCE", "0")
    source = int(source) if source.isdigit() else source
    with TTBottomCamera(simulated=simulated, camera_source=source) as camera:
        while True:
            frame = camera.get_frame()
            if frame is None: continue
            _, _, _, annotated = detect_red_target(frame)
            cv2.imshow("Bottom Camera / Color Detection", annotated)
            if cv2.waitKey(20) & 0xFF == ord("q"): break
    cv2.destroyAllWindows()


if __name__ == "__main__": main()

"""Show two independent color streams: TT front + attached external bottom camera."""
import os
import cv2
from djitellopy import Tello
#from tt_extra_camera import TTBottomCamera


def main():
    simulated = os.getenv("TT_MODE", "sim") != "real"
    #extra_source = os.getenv("TT_BOTTOM_CAMERA_SOURCE", "0")
    #extra_source = int(extra_source) if extra_source.isdigit() else extra_source
    tello = Tello()
    tello.connect()
    tello.streamon()
    #bottom = TTBottomCamera(simulated=simulated, camera_source=extra_source)
    try:
        front = tello.get_frame_read()
        #bottom.connect()
        if simulated:
            print("Front frame received:", front.wait_for_frame(8))
            #print("Bottom frame received:", bottom.wait_for_frame(8))
        print("Press Q in an OpenCV window to quit.")
        while True:
            a = front.frame
            #b = bottom.get_frame()
            if a is not None: cv2.imshow("RoboMaster TT / Front", a)
            #if b is not None: cv2.imshow("External Bottom Camera", b)
            if cv2.waitKey(10) & 0xFF == ord("q"): break
    finally:
        #bottom.close()
        tello.streamoff()
        tello.end()
        cv2.destroyAllWindows()


if __name__ == "__main__": main()

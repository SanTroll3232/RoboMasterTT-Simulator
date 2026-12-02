import cv2
import time
from djitellopy import Tello


def main():
    tello = Tello()

    try:
        # 드론 연결
        tello.connect()
        print(f"Battery: {tello.get_battery()}%")

        # 영상 스트리밍 시작
        tello.streamon()
        frame_reader = tello.get_frame_read()

        print("Camera started. Press Q to quit.")

        while True:
            # 최신 프레임 가져오기
            frame = frame_reader.frame

            if frame is None:
                time.sleep(0.03)
                continue

            # 실시간 영상 출력
            cv2.imshow("RoboMaster TT Camera", frame)

            # Q 키를 누르면 종료
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    finally:
        tello.streamoff()
        tello.end()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
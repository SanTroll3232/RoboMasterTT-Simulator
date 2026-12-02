"""Unmodified Tello API: works in sim or on a physical RoboMaster TT.

WARNING for real mode: verify clearance around the drone, keep a safety pilot,
and follow the manufacturer's operating instructions. Do not run indoors near people.
"""
from djitellopy import Tello


def main():
    tello = Tello()
    tello.connect()
    print("Battery:", tello.get_battery(), "%")
    try:
        tello.takeoff()
        tello.move_up(40)
        tello.move_forward(70)
        tello.rotate_clockwise(90)
        tello.move_left(50)
    finally:
        try: tello.land()
        finally: tello.end()


if __name__ == "__main__": main()

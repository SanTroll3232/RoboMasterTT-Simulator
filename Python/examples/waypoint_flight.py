"""Open-loop waypoint demo (relative SDK commands; no ground-truth cheating).

Waypoints use estimated horizontal coordinates x=right, y=forward in cm.
Real TT cumulative positioning error will grow without camera-based corrections.
"""
from djitellopy import Tello
from control.waypoints import RelativeWaypointNavigator


def main():
    tello = Tello()
    tello.connect()
    nav = RelativeWaypointNavigator(tello)
    try:
        tello.takeoff()
        for waypoint in [(0, 100), (100, 100), (100, 0), (0, 0)]:
            print("Waypoint:", waypoint)
            nav.goto(*waypoint)
    finally:
        try: tello.land()
        finally: tello.end()


if __name__ == "__main__": main()

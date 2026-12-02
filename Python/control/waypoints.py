"""Waypoint flight using SDK relative moves + estimated pose.

This is open-loop dead reckoning, NOT GPS or ground-truth Unity pose. Drift is
expected, as on a real TT. A vision-based pose estimator can replace the estimate.
"""
from __future__ import annotations

import math


class RelativeWaypointNavigator:
    def __init__(self, tello):
        self.tello = tello
        self.x_cm = 0.0
        self.y_cm = 0.0  # local horizontal forward axis, NOT altitude
        self.yaw_deg = 0.0

    @staticmethod
    def _wrap(angle: float): return (angle + 180) % 360 - 180

    def goto(self, x_cm: float, y_cm: float):
        dx = x_cm - self.x_cm
        dy = y_cm - self.y_cm
        distance = math.hypot(dx, dy)
        if distance < 20:
            return
        heading = math.degrees(math.atan2(dx, dy))
        difference = self._wrap(heading - self.yaw_deg)
        angle = round(abs(difference))
        if angle >= 1:
            if difference >= 0: self.tello.rotate_clockwise(min(angle, 360))
            else: self.tello.rotate_counter_clockwise(min(angle, 360))
            self.yaw_deg = self._wrap(self.yaw_deg + (angle if difference >= 0 else -angle))
        remaining = round(distance)
        while remaining >= 20:
            step = min(500, remaining)
            self.tello.move_forward(step)
            remaining -= step
        self.x_cm = x_cm
        self.y_cm = y_cm

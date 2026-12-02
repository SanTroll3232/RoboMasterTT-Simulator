"""Time-aware PID with output limiting and integral windup guard."""
from __future__ import annotations

import time


class PID:
    def __init__(self, kp: float, ki: float, kd: float, *, output_min: float = -100,
                 output_max: float = 100, integral_limit: float = 200):
        self.kp, self.ki, self.kd = kp, ki, kd
        self.output_min, self.output_max = output_min, output_max
        self.integral_limit = abs(integral_limit)
        self.integral = 0.0
        self.prev_error = None
        self.prev_time = None

    def reset(self):
        self.integral = 0.0
        self.prev_error = None
        self.prev_time = None

    def update(self, error: float, dt: float | None = None) -> float:
        now = time.monotonic()
        if dt is None:
            dt = 0.05 if self.prev_time is None else max(0.001, now - self.prev_time)
        self.prev_time = now
        self.integral = max(-self.integral_limit,
                            min(self.integral_limit, self.integral + error * dt))
        derivative = 0.0 if self.prev_error is None else (error - self.prev_error) / dt
        self.prev_error = error
        result = self.kp * error + self.ki * self.integral + self.kd * derivative
        return max(self.output_min, min(self.output_max, result))

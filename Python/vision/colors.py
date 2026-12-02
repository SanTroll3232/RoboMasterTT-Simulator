"""OpenCV HSV segmentation for red demo targets, returns annotated frame."""
from __future__ import annotations

import cv2
import numpy as np


def detect_red_target(frame, minimum_area: int = 300):
    """Return (box, center, area, annotated) or (None, None, 0, image)."""
    if frame is None: return None, None, 0.0, None
    image = frame.copy()
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    lower_red = cv2.inRange(hsv, np.array([0, 85, 55]), np.array([12, 255, 255]))
    upper_red = cv2.inRange(hsv, np.array([168, 85, 55]), np.array([179, 255, 255]))
    mask = cv2.bitwise_or(lower_red, upper_red)
    kernel = np.ones((5, 5), dtype=np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    valid = [c for c in contours if cv2.contourArea(c) >= minimum_area]
    if not valid: return None, None, 0.0, image
    target = max(valid, key=cv2.contourArea)
    x, y, w, h = cv2.boundingRect(target)
    area = float(cv2.contourArea(target))
    center = (x + w // 2, y + h // 2)
    cv2.rectangle(image, (x, y), (x + w, y + h), (0, 255, 0), 2)
    cv2.circle(image, center, 5, (255, 0, 0), -1)
    cv2.putText(image, f"red target, area={area:.0f}", (x, max(20, y - 7)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 0), 2)
    return (x, y, w, h), center, area, image

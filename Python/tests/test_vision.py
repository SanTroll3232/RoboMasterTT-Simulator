import sys
import unittest
from pathlib import Path
import numpy as np
import cv2

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from vision.colors import detect_red_target


class VisionTests(unittest.TestCase):
    def test_red_rectangle(self):
        image = np.zeros((200, 300, 3), np.uint8)
        cv2.rectangle(image, (90, 60), (160, 130), (0, 0, 255), -1)
        box, center, area, annotated = detect_red_target(image)
        self.assertIsNotNone(box)
        self.assertTrue(120 <= center[0] <= 130)
        self.assertTrue(90 <= center[1] <= 100)
        self.assertGreater(area, 3000)
        self.assertEqual(annotated.shape, image.shape)

    def test_no_red(self):
        image = np.zeros((200, 300, 3), np.uint8)
        box, _, area, _ = detect_red_target(image)
        self.assertIsNone(box)
        self.assertEqual(area, 0)


if __name__ == "__main__": unittest.main()

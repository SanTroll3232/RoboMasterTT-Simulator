"""Guard the metric scene and the real sensor cache integration."""

from math import isclose
import unittest
from unittest.mock import patch

from DesktopTwin.geometry import AIRCRAFT, AIRCRAFT_MM, Campus, map_latlon, map_projection
from DesktopTwin.relay import fresh_tello_state


class GeometryTests(unittest.TestCase):
    def test_ground_screen_roundtrip_in_both_views(self):
        for plan in (False, True):
            view = map_projection((900, 600), (2.5, 2.5), plan)
            for x, y in ((0, 0), (2.5, 2.5), (1.532, 0.702)):
                actual_x, actual_y = view.ground(*view.screen((x, y, 0)))
                self.assertAlmostEqual(x, actual_x)
                self.assertAlmostEqual(y, actual_y)

    def test_body_uses_published_dimensions(self):
        vertices = [point for _, face in AIRCRAFT for point in face]
        for axis, dimension in enumerate(AIRCRAFT_MM):
            extent = max(p[axis] for p in vertices) - min(p[axis] for p in vertices)
            self.assertTrue(isclose(extent*1000, dimension))

    def test_main_gate_georeference_and_buildings_fit_the_print(self):
        campus = Campus()
        self.assertEqual(campus.dimensions, (2.5, 2.5))
        self.assertEqual(campus.original.size, (2500, 2500))
        lat, lon = map_latlon(campus.geo, 153.2, 70.2, 250, 250)
        self.assertAlmostEqual(lat, 36.3658066, places=6)
        self.assertAlmostEqual(lon, 127.3637787, delta=2e-6)
        self.assertGreater(len(campus.faces), 100)
        self.assertTrue(all(-1e-8 <= x <= 2.5+1e-8 and -1e-8 <= y <= 2.5+1e-8
                            for _, face in campus.faces for x, y, _ in face))


class SensorCacheTests(unittest.TestCase):
    def test_old_udp_snapshot_is_not_reported_as_fresh(self):
        class Tello:
            state = {"bat": 74}

            def get_current_state(self):
                return self.state

        tello = Tello()
        read = fresh_tello_state()
        with patch("DesktopTwin.relay.time.monotonic", side_effect=(1, 1.5, 2.1, 2.2)):
            self.assertEqual(read(tello), {"bat": 74})
            self.assertEqual(read(tello), {"bat": 74})
            with self.assertRaises(OSError):
                read(tello)
            tello.state = dict(tello.state)  # a status packet can have identical sensor values
            self.assertEqual(read(tello), {"bat": 74})

"""Simulator-side DJITelloPy-compatible subset.

To run unmodified scripts, place Python/simulated at the *front* of PYTHONPATH.
Do not install this module into the same site-packages as the real djitellopy.
"""
from .tello import Tello, TelloException

__all__ = ["Tello", "TelloException"]

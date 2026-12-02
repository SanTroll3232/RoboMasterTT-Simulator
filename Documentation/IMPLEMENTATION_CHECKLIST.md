# RoboMaster TT Simulator — v1 feature implementation checklist

`[x]` means there is project source implementing the described behavior, NOT that Unity
compilation, integrated behavior or real TT hardware equivalence was verified.

## A. Flight & physics
- [x] a1 simplified Unity primitive-based TT-like 3D model (Editor generator)
- [x] a2 takeoff and land
- [x] a3 relative displacement: fore/back, left/right, up/down
- [x] a4 clockwise/counterclockwise yaw
- [x] a5 RC commands
- [x] a6 acceleration, deceleration and inertial velocity response
- [x] a7 Rigidbody gravity and collisions
- [x] a11 rejected invalid takeoff/landing, emergency motor cut

## B. Python & communication
- [x] b1 drop-in `djitellopy.Tello` compatible subset
- [x] b2 connect(), end()
- [x] b3 movement and rotation API
- [x] b4 send_rc_control API
- [x] b5 completion acknowledgement and command response
- [x] b6 input validation and SDK-style errors
- [x] b7 localhost TCP server
- [x] b8 sim/real startup scripts

## C. Video
- [x] c1 forward Unity Camera
- [x] c2 independent attached external bottom Camera (NOT builtin VPS video)
- [x] c3 front/bottom TCP JPEG streaming
- [x] c4 BGR NumPy frames via cv2.imdecode
- [x] c5 480p/720p front settings, 5/15/30 fps; bottom Inspector settings
- [x] c6 front horizontal FOV parameter 82.6 degrees; calibration required
- [x] c10 Python CV bounding-box display, Unity text detection overlay

## D. Sensors
- [x] d1 Raycast height/ToF
- [x] d2 simulated acceleration, relative speed and yaw/pitch/roll
- [x] d3 battery/temperature/flight time (approximate; drain off by default)

## E. Autonomy
- [x] e1 HSV color detection and contour finding
- [x] e2 image-space PID target tracking and bounded RC commands
- [x] e7 waypoint dead reckoning via relative commands
- [x] e9 closed-loop PID for target image position and height; 2D waypoint absolute-position PID not available without a pose estimator

## F. World/UI
- [x] f1 simple indoor room
- [x] f2 obstacle room
- [x] f4 orbit/free follow camera
- [x] f5 front FPV in Unity GUI
- [x] f6 live telemetry HUD
- [x] f7 LineRenderer flight trail
- [x] f8 Play/Pause, Resume, Reset

## G. Examples and logging
- [x] g1 basic Python flight
- [x] g2 dual camera OpenCV example
- [x] g3 color object tracking example
- [x] g5 Unity command entry and flight console
- [x] g6 CSV flight and communication logs
- [x] g7 collision / command error event recording

## Excluded explicitly in v1
Mission Pad, built-in VPS camera emulation, YOLO, SLAM, motor aerodynamics, multi-drone,
auto obstacle avoidance, realistic video artifacts, real camera hardware driver.

## Validation status
- Python: 11 unit tests passing on development runtime.
- Unity: **UNTESTED — editor not available in development environment.**
- Hardware: **UNTESTED — TT not connected.**

using System;
using UnityEngine;

namespace TT.Simulator
{
    public enum FlightMode { Grounded, TakingOff, Flying, Landing, Emergency }

    [RequireComponent(typeof(Rigidbody))]
    public class DroneFlightController : MonoBehaviour
    {
        public DroneProfile profile;
        public Rigidbody body;
        public Transform visualRoot;
        [Header("Independently attached physical camera (optional mass tuning)")]
        public Transform externalBottomCamera;
        [Min(0f)] public float externalCameraMassKg = 0f; // unknown until the real attachment is chosen
        public DroneSensors sensors;
        public FlightTrail trail;
        public FlightMode Mode { get; private set; } = FlightMode.Grounded;
        public bool IsFlying => Mode == FlightMode.Flying || Mode == FlightMode.TakingOff || Mode == FlightMode.Landing;
        public bool HasCollided { get; private set; }

        private Vector3 homePosition;
        private Quaternion homeRotation;
        private Vector3 targetPosition;
        private float targetYaw;
        private float desiredHeight;
        private float commandSpeedMps = 0.5f;
        private float travelMaxTime;
        private float travelElapsed;
        private string operation;
        private Action<WireResponse> onComplete;
        private Vector4 rcControl; // right, forward, up, yaw; values -100..100
        private float rcLastTime;
        private bool usingRc;
        private bool goalActive;
        private const float PositionTolerance = 0.07f;
        private const float YawTolerance = 2.0f;

        void Awake()
        {
            if (body == null) body = GetComponent<Rigidbody>();
            if (profile != null) { body.mass = profile.massKg + externalCameraMassKg; commandSpeedMps = profile.defaultMoveSpeedCmps / 100f; }
            if (externalBottomCamera != null && externalCameraMassKg > 0f)
            {
                float totalMass = Mathf.Max(0.001f, body.mass);
                body.centerOfMass = externalBottomCamera.localPosition * (externalCameraMassKg / totalMass);
            }
            body.useGravity = true;
            body.isKinematic = true;
            body.interpolation = RigidbodyInterpolation.Interpolate;
            body.collisionDetectionMode = CollisionDetectionMode.ContinuousSpeculative;
            homePosition = transform.position;
            homeRotation = transform.rotation;
            desiredHeight = transform.position.y;
        }

        public bool TryStart(string op, int a, int b, int c, int d, Action<WireResponse> complete)
        {
            if (op == "emergency")
            {
                CancelGoal("Interrupted by emergency motor stop");
                Mode = FlightMode.Emergency;
                body.isKinematic = false;
                body.useGravity = true;
                usingRc = false;
                rcControl = Vector4.zero;
                FlightLogger.Instance?.Info("EMERGENCY", "Motors stopped; free-fall enabled");
                complete(WireResponse.Success());
                return true;
            }
            if (op == "reset")
            {
                ResetFlight();
                complete(WireResponse.Success());
                return true;
            }
            if (goalActive) { complete(WireResponse.Fail("Flight command already in progress")); return false; }
            if (Mode == FlightMode.Emergency) { complete(WireResponse.Fail("Emergency state: reset simulator first")); return false; }

            if (op == "set_speed")
            {
                if (a < 10 || a > 100) complete(WireResponse.Fail("Speed must be 10..100 cm/s"));
                else { commandSpeedMps = a / 100f; complete(WireResponse.Success()); }
                return true;
            }
            if (op == "rc")
            {
                if (Mode != FlightMode.Flying && (a != 0 || b != 0 || c != 0 || d != 0))
                { complete(WireResponse.Fail("RC movement requires airborne drone")); return false; }
                rcControl = new Vector4(Mathf.Clamp(a, -100, 100), Mathf.Clamp(b, -100, 100),
                    Mathf.Clamp(c, -100, 100), Mathf.Clamp(d, -100, 100));
                usingRc = Mode == FlightMode.Flying;
                rcLastTime = Time.realtimeSinceStartup;
                if (c == 0) desiredHeight = transform.position.y;
                complete(WireResponse.Success());
                return true;
            }
            if (op == "takeoff")
            {
                if (Mode != FlightMode.Grounded) { complete(WireResponse.Fail("Drone is not grounded")); return false; }
                if (sensors != null && sensors.Battery < 10) { complete(WireResponse.Fail("Low battery: takeoff refused")); return false; }
                usingRc = false;
                body.isKinematic = false;
                body.useGravity = true;
                Mode = FlightMode.TakingOff;
                targetPosition = new Vector3(transform.position.x, homePosition.y + (profile == null ? 1.2f : profile.takeoffHeightM), transform.position.z);
                BeginGoal(op, complete, 16f);
                return true;
            }
            if (op == "land")
            {
                if (Mode != FlightMode.Flying) { complete(WireResponse.Fail("Land requires flying state")); return false; }
                usingRc = false;
                Mode = FlightMode.Landing;
                targetPosition = new Vector3(transform.position.x, homePosition.y, transform.position.z);
                BeginGoal(op, complete, 16f);
                return true;
            }
            if (Mode != FlightMode.Flying) { complete(WireResponse.Fail(op + " requires airborne drone")); return false; }
            usingRc = false;
            rcControl = Vector4.zero;
            Vector3 offset = Vector3.zero;
            switch (op)
            {
                case "forward": offset = transform.forward * (a / 100f); break;
                case "back": offset = -transform.forward * (a / 100f); break;
                case "left": offset = -transform.right * (a / 100f); break;
                case "right": offset = transform.right * (a / 100f); break;
                case "up": offset = Vector3.up * (a / 100f); break;
                case "down": offset = Vector3.down * (a / 100f); break;
                case "go": offset = transform.right * (a / 100f) + transform.forward * (b / 100f) + Vector3.up * (c / 100f); break;
                case "cw": case "ccw":
                    if (a < 1 || a > 360) { complete(WireResponse.Fail("Rotate angle must be 1..360 degrees")); return false; }
                    targetYaw = transform.eulerAngles.y + (op == "cw" ? a : -a);
                    BeginGoal(op, complete, 12f + a / 30f);
                    return true;
                default: complete(WireResponse.Fail("Unsupported flight op: " + op)); return false;
            }
            if (op == "go")
            {
                if (Mathf.Abs(a) > 500 || Mathf.Abs(b) > 500 || Mathf.Abs(c) > 500 || d < 10 || d > 100)
                { complete(WireResponse.Fail("go xyz components must be within -500..500 cm and speed 10..100 cm/s")); return false; }
                if (offset.sqrMagnitude < 0.0001f) { complete(WireResponse.Fail("go destination cannot be zero")); return false; }
            }
            else if (a < 20 || a > 500)
            {
                complete(WireResponse.Fail("Move distance must be 20..500 cm")); return false;
            }
            targetPosition = transform.position + offset;
            if (targetPosition.y < homePosition.y + 0.18f) { complete(WireResponse.Fail("Target below minimum flight altitude")); return false; }
            float velocity = op == "go" ? d / 100f : commandSpeedMps;
            float timeout = Mathf.Max(8f, offset.magnitude / Mathf.Max(velocity, 0.1f) * 3f + 5f);
            BeginGoal(op, complete, timeout);
            return true;
        }

        private void BeginGoal(string op, Action<WireResponse> completion, float maxTime)
        {
            operation = op;
            goalActive = true;
            onComplete = completion;
            travelElapsed = 0f;
            travelMaxTime = maxTime;
            FlightLogger.Instance?.Info("COMMAND", op + " target=" + targetPosition.ToString("F2"));
        }

        private void FinishGoal(bool ok, string error = null)
        {
            string name = operation;
            goalActive = false;
            operation = null;
            Action<WireResponse> callback = onComplete;
            onComplete = null;
            FlightLogger.Instance?.Info(ok ? "COMPLETE" : "FAILED", name + (error == null ? "" : " — " + error));
            callback?.Invoke(ok ? WireResponse.Success() : WireResponse.Fail(error));
        }
        private void CancelGoal(string reason)
        {
            if (goalActive) FinishGoal(false, reason);
        }

        void FixedUpdate()
        {
            if (Mode == FlightMode.Grounded) return;
            if (Mode == FlightMode.Emergency) return; // gravity only, no hover assistance

            float dt = Time.fixedDeltaTime;
            Vector3 targetVelocity = Vector3.zero;
            float rate = profile == null ? 5f : profile.velocityResponse;
            float horizontalMax = profile == null ? 1f : profile.maxHorizontalSpeedMps;
            float verticalMax = profile == null ? 0.75f : profile.maxVerticalSpeedMps;
            float yawMax = profile == null ? 100f : profile.maxYawRateDegps;

            if (goalActive)
            {
                travelElapsed += dt;
                if (travelElapsed > travelMaxTime)
                {
                    if (Mode == FlightMode.TakingOff || Mode == FlightMode.Landing) Mode = FlightMode.Flying;
                    FinishGoal(false, "Flight command timed out (possibly obstructed)");
                }
                else if (operation == "cw" || operation == "ccw")
                {
                    float currentYaw = transform.eulerAngles.y;
                    // Track commanded angle as accumulated turn, including full 360-degree rotations.
                    float step = Mathf.Min(Mathf.Abs(remainingYaw), yawMax * dt) * Mathf.Sign(remainingYaw);
                    remainingYaw -= step;
                    body.MoveRotation(Quaternion.Euler(0, currentYaw + step, 0));
                    if (Mathf.Abs(remainingYaw) < YawTolerance) FinishGoal(true);
                }
                else
                {
                    Vector3 delta = targetPosition - transform.position;
                    float distance = delta.magnitude;
                    if (distance < PositionTolerance && body.linearVelocity.magnitude < 0.2f)
                    {
                        if (Mode == FlightMode.TakingOff) Mode = FlightMode.Flying;
                        if (Mode == FlightMode.Landing)
                        {
                            Mode = FlightMode.Grounded;
                            body.linearVelocity = Vector3.zero;
                            body.angularVelocity = Vector3.zero;
                            body.isKinematic = true;
                            transform.position = targetPosition;
                        }
                        desiredHeight = transform.position.y;
                        FinishGoal(true);
                        if (Mode == FlightMode.Grounded) return;
                    }
                    else
                    {
                        float speed = operation == "go" ? commandSpeedForGo : commandSpeedMps;
                        if (Mode == FlightMode.TakingOff || Mode == FlightMode.Landing) speed = verticalMax * 0.65f;
                        targetVelocity = delta.normalized * Mathf.Min(speed, Mathf.Max(0.06f, distance * 2.5f));
                    }
                }
            }
            else if (usingRc && Mode == FlightMode.Flying)
            {
                // Tello ceases continual RC motion when commands stop arriving.
                if (Time.realtimeSinceStartup - rcLastTime > 0.65f)
                {
                    usingRc = false;
                    desiredHeight = transform.position.y;
                }
                else
                {
                    targetVelocity = transform.right * (rcControl.x / 100f * horizontalMax) +
                                     transform.forward * (rcControl.y / 100f * horizontalMax);
                    targetVelocity += Vector3.up * (rcControl.z / 100f * verticalMax);
                    if (Mathf.Abs(rcControl.w) > 0.1f)
                        body.MoveRotation(Quaternion.Euler(0, transform.eulerAngles.y + rcControl.w / 100f * yawMax * dt, 0));
                    if (Mathf.Abs(rcControl.z) > 0.1f) desiredHeight = transform.position.y;
                }
            }
            if (!goalActive && (!usingRc || Mathf.Abs(rcControl.z) < 0.1f))
                targetVelocity.y = Mathf.Clamp((desiredHeight - transform.position.y) * (profile == null ? 4f : profile.altitudeResponse), -verticalMax, verticalMax);

            Vector3 correction = (targetVelocity - body.linearVelocity) * rate;
            correction += -Physics.gravity; // simulated autopilot compensates gravity while powered
            correction = Vector3.ClampMagnitude(correction, 35f);
            body.AddForce(correction, ForceMode.Acceleration);

            if (visualRoot != null)
            {
                Vector3 localVelocity = transform.InverseTransformDirection(targetVelocity);
                Vector3 lean = new Vector3(localVelocity.z * 8f, 0f, -localVelocity.x * 8f);
                visualRoot.localRotation = Quaternion.Slerp(visualRoot.localRotation, Quaternion.Euler(lean), 5f * dt);
            }
        }

        private float remainingYaw;
        private float commandSpeedForGo = 0.5f;

        // Called immediately after successful go/rotation request to configure its plan.
        public void ConfigurePlan(string op, int a, int b, int c, int d)
        {
            if (op == "go") commandSpeedForGo = d / 100f;
            if (op == "cw" || op == "ccw") remainingYaw = (op == "cw" ? a : -a);
        }

        void OnCollisionEnter(Collision collision)
        {
            if (Mode == FlightMode.Grounded) return;
            if (Mode == FlightMode.Emergency && collision.relativeVelocity.magnitude > 0.1f)
            {
                Mode = FlightMode.Emergency;
                FlightLogger.Instance?.Info("CRASH", "Emergency descent impact: " + collision.gameObject.name);
                return;
            }
            if (collision.gameObject.CompareTag("Untagged") && collision.gameObject.name.StartsWith("Floor")) return;
            if (collision.relativeVelocity.magnitude > (profile == null ? 0.4f : profile.collisionImpulseThreshold))
            {
                HasCollided = true;
                FlightLogger.Instance?.Info("COLLISION", collision.gameObject.name + " v=" + collision.relativeVelocity.magnitude.ToString("F2"));
            }
        }

        public void ResetFlight()
        {
            CancelGoal("Simulator reset");
            Mode = FlightMode.Grounded;
            goalActive = false;
            usingRc = false;
            rcControl = Vector4.zero;
            HasCollided = false;
            body.isKinematic = false;
            body.linearVelocity = Vector3.zero;
            body.angularVelocity = Vector3.zero;
            body.isKinematic = true;
            transform.SetPositionAndRotation(homePosition, homeRotation);
            if (visualRoot != null) visualRoot.localRotation = Quaternion.identity;
            desiredHeight = homePosition.y;
            sensors?.ResetSensors();
            trail?.ClearTrail();
            FlightLogger.Instance?.Info("RESET", "Drone reset to initial position");
        }
    }
}

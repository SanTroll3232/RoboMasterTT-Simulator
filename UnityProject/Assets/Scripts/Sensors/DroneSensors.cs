using UnityEngine;

namespace TT.Simulator
{
    public class DroneSensors : MonoBehaviour
    {
        public Rigidbody body;
        public DroneFlightController flight;
        public DroneProfile profile;
        public float distanceMaxMeters = 30f;
        [Tooltip("Height of simulated ToF sensor above floor while landed")]
        public float landedSensorClearanceMeters = 0.22f;
        private Vector3 previousVelocity;
        private int battery = 100;
        private float elapsed;
        private Vector3 acceleration;
        public int Battery => battery;

        void FixedUpdate()
        {
            if (body == null) return;
            Vector3 velocity = body.linearVelocity;
            acceleration = (velocity - previousVelocity) / Mathf.Max(Time.fixedDeltaTime, 0.001f);
            previousVelocity = velocity;
            if (flight != null && flight.IsFlying)
            {
                elapsed += Time.fixedDeltaTime;
                float drain = profile != null ? profile.simulatedBatteryDrainPerSecond : 0f;
                battery = Mathf.Max(0, 100 - Mathf.FloorToInt(elapsed * drain));
            }
        }

        private float GroundDistance()
        {
            float minDistance = distanceMaxMeters;
            RaycastHit[] hits = Physics.RaycastAll(transform.position, Vector3.down, distanceMaxMeters);
            foreach (var hit in hits)
            {
                if (hit.collider.transform == transform || hit.collider.transform.IsChildOf(transform)) continue;
                if (hit.distance < minDistance) minDistance = hit.distance;
            }
            return minDistance;
        }

        public DroneTelemetry Sample()
        {
            float groundDistance = Mathf.Max(0f, GroundDistance() - landedSensorClearanceMeters);
            Vector3 v = body == null ? Vector3.zero : body.linearVelocity;
            Vector3 localV = transform.InverseTransformDirection(v);
            Vector3 e = transform.eulerAngles;
            int temp = 35 + Mathf.FloorToInt(elapsed / 120f);
            return new DroneTelemetry
            {
                bat = battery,
                h = Mathf.RoundToInt(groundDistance * 100),
                tof = Mathf.RoundToInt(groundDistance * 100),
                yaw = Mathf.RoundToInt(NormalizeAngle(e.y)),
                pitch = Mathf.RoundToInt(NormalizeAngle(e.x)),
                roll = Mathf.RoundToInt(NormalizeAngle(e.z)),
                vgx = Mathf.RoundToInt(localV.x * 100),
                vgy = Mathf.RoundToInt(localV.z * 100),
                vgz = Mathf.RoundToInt(localV.y * 100),
                agx = Mathf.RoundToInt(acceleration.x * 100),
                agy = Mathf.RoundToInt(acceleration.z * 100),
                agz = Mathf.RoundToInt(acceleration.y * 100),
                baro = transform.position.y,
                templ = temp,
                temph = temp + 2,
                time = Mathf.FloorToInt(elapsed),
                world_x = transform.position.x,
                world_y = transform.position.y,
                world_z = transform.position.z,
                flying = flight != null && flight.IsFlying,
                collided = flight != null && flight.HasCollided,
                flight_mode = flight != null ? flight.Mode.ToString() : "Unknown",
                simulation_time = Time.time
            };
        }
        private static float NormalizeAngle(float a) => Mathf.Repeat(a + 180f, 360f) - 180f;
        public void ResetSensors() { battery = 100; elapsed = 0f; acceleration = Vector3.zero; previousVelocity = Vector3.zero; }
    }
}

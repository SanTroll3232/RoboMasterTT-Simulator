using UnityEngine;

namespace TT.Simulator
{
    [CreateAssetMenu(fileName = "TTFlightProfile", menuName = "RoboMaster TT/Flight Profile")]
    public class DroneProfile : ScriptableObject
    {
        [Header("Approximate flight model — tune against a physical TT")]
        [Min(0.01f)] public float massKg = 0.09f;
        [Min(0.1f)] public float maxHorizontalSpeedMps = 1.0f;
        [Min(0.1f)] public float maxVerticalSpeedMps = 0.75f;
        [Min(1f)] public float maxYawRateDegps = 100f;
        [Range(0.5f, 25f)] public float velocityResponse = 5f;
        [Range(0.5f, 20f)] public float altitudeResponse = 4f;
        [Range(0.2f, 3f)] public float takeoffHeightM = 1.2f;
        [Range(10, 100)] public int defaultMoveSpeedCmps = 50;
        [Range(0f, 1f)] public float simulatedBatteryDrainPerSecond = 0.0f;
        [Range(0f, 2f)] public float collisionImpulseThreshold = 0.4f;
    }
}

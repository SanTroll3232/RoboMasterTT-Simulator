using UnityEngine;

namespace TT.Simulator
{
    public class TrackingTarget : MonoBehaviour
    {
        public bool move = true;
        public float amplitudeMeters = 1.0f;
        public float frequencyHz = 0.07f;
        private Vector3 initialPosition;
        void Start() { initialPosition = transform.position; }
        void Update()
        {
            if (move) transform.position = initialPosition + Vector3.right * amplitudeMeters * Mathf.Sin(Time.time * frequencyHz * 2f * Mathf.PI);
        }
    }
}

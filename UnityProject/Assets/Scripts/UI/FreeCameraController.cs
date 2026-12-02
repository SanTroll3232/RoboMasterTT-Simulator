using UnityEngine;

namespace TT.Simulator
{
    public class FreeCameraController : MonoBehaviour
    {
        public Transform target;
        public float distance = 6f;
        public float azimuth = 30f;
        public float elevation = 25f;
        public float orbitSpeed = 3f;
        void LateUpdate()
        {
            if (target == null) return;
            if (Input.GetMouseButton(1))
            {
                azimuth += Input.GetAxis("Mouse X") * orbitSpeed;
                elevation = Mathf.Clamp(elevation - Input.GetAxis("Mouse Y") * orbitSpeed, -10f, 85f);
            }
            distance = Mathf.Clamp(distance - Input.mouseScrollDelta.y * 0.8f, 2f, 22f);
            Quaternion orbit = Quaternion.Euler(elevation, azimuth, 0);
            transform.position = target.position + orbit * new Vector3(0, 0, -distance);
            transform.LookAt(target.position);
        }
    }
}

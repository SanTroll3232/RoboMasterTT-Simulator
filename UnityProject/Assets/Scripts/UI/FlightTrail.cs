using System.Collections.Generic;
using UnityEngine;

namespace TT.Simulator
{
    [RequireComponent(typeof(LineRenderer))]
    public class FlightTrail : MonoBehaviour
    {
        public float pointIntervalSeconds = 0.1f;
        public float minimumDistanceMeters = 0.08f;
        public int maxPoints = 2000;

        public Color startColor = Color.red;
        public Color endColor = Color.yellow;

        private LineRenderer line;
        private readonly List<Vector3> points = new List<Vector3>();
        private float lastTime;
        void Awake()
        {
            line = GetComponent<LineRenderer>();
            line.useWorldSpace = true;
            line.startWidth = 0.035f;
            line.endWidth = 0.013f;
            line.positionCount = 0;

            Shader trailShader = Shader.Find("Universal Render Pipeline/Particles/Unlit");
            if (trailShader != null)
            {
                line.material = new Material(trailShader);
                line.material.SetColor("_BaseColor", Color.white);
            }
            else
            {
                Debug.LogError("Trail Shader not found!");
            }
            
            line.startColor = startColor;
            line.endColor = endColor;
        }
        void Update()
        {
            if (Time.time - lastTime < pointIntervalSeconds) return;
            if (points.Count > 0 && Vector3.Distance(points[points.Count - 1], transform.position) < minimumDistanceMeters) return;
            lastTime = Time.time;
            points.Add(transform.position);
            if (points.Count > maxPoints) points.RemoveAt(0);
            line.positionCount = points.Count;
            line.SetPositions(points.ToArray());
        }
        public void ClearTrail() { points.Clear(); if (line != null) line.positionCount = 0; }
    }
}

using System;
using UnityEngine;

namespace TT.Simulator
{
    [Serializable]
    public class WireRequest
    {
        public string id;
        public string op;
        public int a, b, c, d;
        public string value;
    }

    [Serializable]
    public class WireResponse
    {
        public string id;
        public bool ok;
        public string error;
        public string value;
        public DroneTelemetry state;

        public static WireResponse Success(string value = "ok") => new WireResponse { ok = true, value = value };
        public static WireResponse Fail(string error) => new WireResponse { ok = false, error = error ?? "unknown error" };
    }

    // Names and cm/degree units mirror Tello's UDP state dictionary when appropriate.
    [Serializable]
    public class DroneTelemetry
    {
        public int bat, h, tof, yaw, pitch, roll, vgx, vgy, vgz, agx, agy, agz, templ, temph, time;
        public float baro;
        public float world_x, world_y, world_z;
        public bool flying, collided;
        public string flight_mode;
        public float simulation_time;
    }
}

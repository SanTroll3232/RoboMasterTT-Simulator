using System;
using System.Linq;
using UnityEngine;

namespace TT.Simulator
{
    public class SimulatorGUI : MonoBehaviour
    {
        public static SimulatorGUI Instance { get; private set; }
        public DroneFlightController flight;
        public DroneSensors sensors;
        public CameraStreamer front;
        public CameraStreamer bottom;
        public string lastDetection = "none";
        private string command = "takeoff";
        private string commandResult = "Ready";
        private bool showCamera = true;
        private GUIStyle small;
        private GUIStyle heading;
        void Awake() { Instance = this; }
        void OnDestroy() { Time.timeScale = 1f; if (Instance == this) Instance = null; }
        void OnGUI()
        {
            if (small == null)
            {
                small = new GUIStyle(GUI.skin.label) { fontSize = 12, wordWrap = true };
                heading = new GUIStyle(GUI.skin.label) { fontSize = 15, fontStyle = FontStyle.Bold };
            }
            if (flight == null || sensors == null) return;
            DroneTelemetry s = sensors.Sample();
            GUILayout.BeginArea(new Rect(12, 10, 310, 265), GUI.skin.box);
            GUILayout.Label("RoboMaster TT Simulator", heading);
            GUILayout.Label("Mode: " + s.flight_mode + "  |  Battery: " + s.bat + "%", small);
            GUILayout.Label("Position: (" + s.world_x.ToString("F2") + ", " + s.world_y.ToString("F2") + ", " + s.world_z.ToString("F2") + ") m", small);
            GUILayout.Label("Height: " + s.h + " cm  |  ToF: " + s.tof + " cm", small);
            GUILayout.Label("Yaw/Pitch/Roll: " + s.yaw + " / " + s.pitch + " / " + s.roll, small);
            GUILayout.Label("Velocity: " + s.vgx + ", " + s.vgy + ", " + s.vgz + " cm/s", small);
            GUILayout.Label("Collision: " + s.collided + "  |  Detection: " + lastDetection, small);
            GUILayout.BeginHorizontal();
            if (GUILayout.Button(Time.timeScale < 0.5f ? "Resume" : "Pause")) Time.timeScale = Time.timeScale < 0.5f ? 1f : 0f;
            if (GUILayout.Button("Reset")) { Time.timeScale = 1f; flight.ResetFlight(); }
            if (GUILayout.Button("FPV " + (showCamera ? "Off" : "On"))) showCamera = !showCamera;
            GUILayout.EndHorizontal();
            GUILayout.Label("Local command (e.g., forward 100):", small);
            GUILayout.BeginHorizontal();
            command = GUILayout.TextField(command);
            if (GUILayout.Button("Send", GUILayout.Width(70))) ExecuteCommand();
            GUILayout.EndHorizontal();
            GUILayout.Label(commandResult, small);
            GUILayout.EndArea();

            if (showCamera)
            {
                float w = Mathf.Min(330, Screen.width * 0.28f);
                float h = w * 9f / 16f;
                DrawFeed(front, "FRONT FPV", new Rect(Screen.width - w - 12, 10, w, h));
                DrawFeed(bottom, "EXTERNAL BOTTOM CAMERA", new Rect(Screen.width - w - 12, 24 + h, w, h * 0.75f));
            }
            if (FlightLogger.Instance != null)
            {
                float y = Screen.height - 150;
                GUI.Box(new Rect(12, y, Mathf.Min(660, Screen.width - 24), 140), "Flight / Network Logs");
                int i = 0;
                foreach (string msg in FlightLogger.Instance.recent.Skip(Math.Max(0, FlightLogger.Instance.recent.Count - 7)))
                    GUI.Label(new Rect(18, y + 23 + 16 * i++, 635, 18), msg, small);
            }
        }
        void DrawFeed(CameraStreamer stream, string title, Rect rect)
        {
            GUI.Box(new Rect(rect.x - 3, rect.y - 3, rect.width + 6, rect.height + 22), "");
            if (stream != null && stream.Preview != null) GUI.DrawTexture(rect, stream.Preview, ScaleMode.ScaleToFit, false);
            GUI.Label(new Rect(rect.x + 3, rect.y + rect.height - 2, rect.width, 20), title, small);
        }
        void ExecuteCommand()
        {
            string[] args = command.Trim().Split(new [] { ' ' }, StringSplitOptions.RemoveEmptyEntries);
            if (args.Length == 0) return;
            try
            {
                string op = args[0].ToLowerInvariant();
                int a = args.Length > 1 ? int.Parse(args[1]) : 0;
                int b = args.Length > 2 ? int.Parse(args[2]) : 0;
                int c = args.Length > 3 ? int.Parse(args[3]) : 0;
                int d = args.Length > 4 ? int.Parse(args[4]) : 0;
                commandResult = "Running " + op + " ...";
                bool started = flight.TryStart(op, a, b, c, d, resp => commandResult = resp.ok ? "OK " + op : "ERROR " + resp.error);
                if (started) flight.ConfigurePlan(op, a, b, c, d);
            }
            catch (Exception ex) { commandResult = "Invalid command: " + ex.Message; }
        }
    }
}

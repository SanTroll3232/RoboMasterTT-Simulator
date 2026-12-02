using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;

namespace TT.Simulator
{
    public class FlightLogger : MonoBehaviour
    {
        public static FlightLogger Instance { get; private set; }
        public int maxDisplayLines = 14;
        public readonly List<string> recent = new List<string>();
        private string logPath;
        private StreamWriter writer;

        void Awake()
        {
            Instance = this;
            try
            {
                string dir = Path.Combine(Application.persistentDataPath, "TT_SimulatorLogs");
                Directory.CreateDirectory(dir);
                logPath = Path.Combine(dir, "flight_" + DateTime.Now.ToString("yyyyMMdd_HHmmss") + ".csv");
                writer = new StreamWriter(logPath, false) { AutoFlush = true };
                writer.WriteLine("local_time,simulation_time,event,description");
                Info("START", "Log: " + logPath);
            }
            catch (Exception ex) { Debug.LogWarning("Cannot create flight log: " + ex.Message); }
        }

        public void Info(string eventName, string description)
        {
            string line = "[" + Time.time.ToString("F1") + "] " + eventName + ": " + description;
            recent.Add(line);
            if (recent.Count > maxDisplayLines) recent.RemoveAt(0);
            try
            {
                if (writer != null) writer.WriteLine("\"" + DateTime.Now.ToString("O") + "\"," +
                    Time.time.ToString("F3", System.Globalization.CultureInfo.InvariantCulture) + ",\"" +
                    Escape(eventName) + "\",\"" + Escape(description) + "\"");
            }
            catch { /* Logging must never interrupt flight control. */ }
        }

        private static string Escape(string input) => (input ?? "").Replace("\"", "\"\"").Replace("\r", " ").Replace("\n", " ");
        public string LogPath => logPath;
        void OnDestroy() { if (Instance == this) Instance = null; try { writer?.Dispose(); } catch {} }
    }
}

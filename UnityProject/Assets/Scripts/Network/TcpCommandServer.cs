using System;
using System.Collections.Concurrent;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Threading;
using UnityEngine;

namespace TT.Simulator
{
    // Network threads never touch Unity objects. Unity-side callbacks execute in Update().
    public class TcpCommandServer : MonoBehaviour
    {
        public string bindAddress = "127.0.0.1"; // Localhost only, never bind publicly by default.
        public int commandPort = 9911;
        public DroneFlightController flight;
        public DroneSensors sensors;
        public CameraStreamer frontCamera;
        private TcpListener listener;
        private Thread acceptThread;
        private volatile bool running;
        private readonly ConcurrentQueue<Action> mainThreadActions = new ConcurrentQueue<Action>();

        void Start()
        {
            try
            {
                listener = new TcpListener(IPAddress.Parse(bindAddress), commandPort);
                listener.Start();
                running = true;
                acceptThread = new Thread(AcceptLoop) { IsBackground = true, Name = "TT command server" };
                acceptThread.Start();
                FlightLogger.Instance?.Info("NETWORK", "Command TCP listening on " + bindAddress + ":" + commandPort);
            }
            catch (Exception ex) { Debug.LogError("Cannot start TT command server: " + ex); }
        }
        void Update()
        {
            int count = 0;
            while (count++ < 100 && mainThreadActions.TryDequeue(out Action action))
            {
                try { action(); } catch (Exception ex) { Debug.LogError(ex); }
            }
        }
        void AcceptLoop()
        {
            while (running)
            {
                try
                {
                    TcpClient client = listener.AcceptTcpClient();
                    var worker = new Thread(() => ServeClient(client)) { IsBackground = true, Name = "TT request client" };
                    worker.Start();
                }
                catch (SocketException) { if (!running) return; }
                catch (ObjectDisposedException) { return; }
                catch (Exception ex) { if (running) Debug.LogWarning(ex); }
            }
        }
        void ServeClient(TcpClient client)
        {
            using (client)
            {
                try
                {
                    client.ReceiveTimeout = 0; // Allow long-running user algorithms between commands.
                    client.SendTimeout = 60000;
                    using (var reader = new StreamReader(client.GetStream(), new UTF8Encoding(false)))
                    using (var writer = new StreamWriter(client.GetStream(), new UTF8Encoding(false)) { AutoFlush = true })
                    {
                        while (running)
                        {
                            string line = reader.ReadLine();
                            if (line == null) return;
                            // Per-connection blocking keeps commands in program order.
                            var ready = new ManualResetEventSlim(false);
                            WireResponse response = null;
                            mainThreadActions.Enqueue(() =>
                            {
                                try
                                {
                                    WireRequest req = JsonUtility.FromJson<WireRequest>(line);
                                    if (req == null || string.IsNullOrWhiteSpace(req.op))
                                    { response = WireResponse.Fail("Malformed request"); ready.Set(); return; }
                                    Dispatch(req, result => { result.id = req.id; response = result; ready.Set(); });
                                }
                                catch (Exception ex) { response = WireResponse.Fail(ex.Message); ready.Set(); }
                            });
                            if (!ready.Wait(180000)) response = WireResponse.Fail("Simulator request timeout or paused physics");
                            writer.WriteLine(JsonUtility.ToJson(response ?? WireResponse.Fail("No response")));
                            ready.Dispose();
                        }
                    }
                }
                catch (Exception ex) { if (running) Debug.LogWarning("Client disconnected: " + ex.Message); }
            }
        }
        private void Dispatch(WireRequest request, Action<WireResponse> done)
        {
            string op = request.op;
            FlightLogger.Instance?.Info("RX", op + " " + request.a + " " + request.b + " " + request.c + " " + request.d);
            if (op == "ping") { done(WireResponse.Success("TT-SIM/1.0")); return; }
            if (op == "get_state") { done(new WireResponse { ok = true, value = "ok", state = sensors.Sample() }); return; }
            if (op == "stream_on" || op == "stream_off")
            {
                if (frontCamera != null) frontCamera.streamingEnabled = op == "stream_on";
                done(WireResponse.Success()); return;
            }
            if (op == "set_video_resolution")
            {
                if (frontCamera == null) { done(WireResponse.Fail("Front camera unavailable")); return; }
                if (request.value == "low") frontCamera.Configure(640, 480, frontCamera.fps);
                else if (request.value == "high") frontCamera.Configure(1280, 720, frontCamera.fps);
                else { done(WireResponse.Fail("Resolution must be low or high")); return; }
                done(WireResponse.Success()); return;
            }
            if (op == "set_video_fps")
            {
                if (frontCamera == null) { done(WireResponse.Fail("Front camera unavailable")); return; }
                if (request.value == "low") frontCamera.Configure(frontCamera.width, frontCamera.height, 5);
                else if (request.value == "middle") frontCamera.Configure(frontCamera.width, frontCamera.height, 15);
                else if (request.value == "high") frontCamera.Configure(frontCamera.width, frontCamera.height, 30);
                else { done(WireResponse.Fail("FPS must be low, middle or high")); return; }
                done(WireResponse.Success()); return;
            }
            if (op == "overlay")
            {
                if (SimulatorGUI.Instance != null) SimulatorGUI.Instance.lastDetection = request.value;
                done(WireResponse.Success()); return;
            }
            if (flight == null) { done(WireResponse.Fail("Flight controller unavailable")); return; }
            flight.TryStart(op, request.a, request.b, request.c, request.d, done);
            flight.ConfigurePlan(op, request.a, request.b, request.c, request.d);
        }
        void OnDestroy()
        {
            running = false;
            try { listener?.Stop(); } catch { }
            try { acceptThread?.Join(300); } catch { }
        }
    }
}

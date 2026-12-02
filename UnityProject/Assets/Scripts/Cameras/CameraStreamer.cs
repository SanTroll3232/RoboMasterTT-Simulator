using System;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Threading;
using UnityEngine;
using UnityEngine.Rendering;

namespace TT.Simulator
{
    [RequireComponent(typeof(Camera))]
    public class CameraStreamer : MonoBehaviour
    {
        [Header("Camera stream")]
        public int port = 9913;
        public int width = 1280;
        public int height = 720;
        [Range(1, 30)] public int fps = 30;
        [Range(20, 100)] public int jpegQuality = 75;
        public float horizontalFovDeg = 82.6f;
        public bool streamingEnabled = true;
        public bool keepPreviewActive = true;
        public string bindAddress = "127.0.0.1";

        private Camera targetCamera;
        private RenderTexture renderTarget;
        private Texture2D cpuTexture;
        private TcpListener listener;
        private Thread acceptThread;
        private volatile bool running;
        private bool requestPending;
        private bool deferredConfiguration;
        private int deferredWidth, deferredHeight, deferredFps;
        private float nextFrameAt;
        private readonly object frameLock = new object();
        private byte[] latestFrame;
        private int frameSequence;
        private int clientCount;
        private readonly AutoResetEvent frameAvailable = new AutoResetEvent(false);
        public RenderTexture Preview => renderTarget;

        void Start()
        {
            targetCamera = GetComponent<Camera>();
            targetCamera.enabled = false;
            Configure(width, height, fps);
            try
            {
                listener = new TcpListener(IPAddress.Parse(bindAddress), port);
                listener.Start();
                running = true;
                acceptThread = new Thread(AcceptLoop) { IsBackground = true, Name = "TT video server " + port };
                acceptThread.Start();
                FlightLogger.Instance?.Info("VIDEO", "Listening on " + bindAddress + ":" + port);
            }
            catch (Exception ex) { Debug.LogError("Cannot start TT video server: " + ex); }
        }
        public void Configure(int w, int h, int framesPerSecond)
        {
            if (requestPending)
            {
                deferredConfiguration = true;
                deferredWidth = w; deferredHeight = h; deferredFps = framesPerSecond;
                return;
            }
            width = Mathf.Clamp(w, 160, 1920);
            height = Mathf.Clamp(h, 120, 1080);
            fps = Mathf.Clamp(framesPerSecond, 1, 30);
            if (targetCamera == null) targetCamera = GetComponent<Camera>();
            if (renderTarget != null)
            {
                targetCamera.targetTexture = null;
                renderTarget.Release();
                Destroy(renderTarget);
            }
            if (cpuTexture != null) Destroy(cpuTexture);
            renderTarget = new RenderTexture(width, height, 16, RenderTextureFormat.ARGB32);
            renderTarget.name = name + "_VideoRT";
            renderTarget.Create();
            cpuTexture = new Texture2D(width, height, TextureFormat.RGB24, false);
            targetCamera.targetTexture = renderTarget;
            float fovRadians = horizontalFovDeg * Mathf.Deg2Rad;
            targetCamera.fieldOfView = 2f * Mathf.Atan(Mathf.Tan(fovRadians / 2f) * height / width) * Mathf.Rad2Deg;
            nextFrameAt = 0f;
        }
        void Update()
        {
            if (deferredConfiguration && !requestPending)
            {
                deferredConfiguration = false;
                Configure(deferredWidth, deferredHeight, deferredFps);
            }
            if (requestPending || !streamingEnabled) return;
            if (clientCount <= 0 && !keepPreviewActive) return;
            if (Time.realtimeSinceStartup < nextFrameAt) return;
            nextFrameAt = Time.realtimeSinceStartup + 1f / Mathf.Max(1, fps);
            targetCamera.Render();
            if (clientCount <= 0) return;
            requestPending = true;
            try
            {
                AsyncGPUReadback.Request(renderTarget, 0, TextureFormat.RGB24, request =>
                {
                    requestPending = false;
                    if (!running || request.hasError || cpuTexture == null) return;
                    try
                    {
                        cpuTexture.LoadRawTextureData(request.GetData<byte>());
                        cpuTexture.Apply(false);
                        byte[] jpg = cpuTexture.EncodeToJPG(jpegQuality);
                        lock (frameLock) { latestFrame = jpg; frameSequence++; }
                        frameAvailable.Set();
                    }
                    catch (Exception ex) { Debug.LogWarning("Video encode error: " + ex.Message); }
                });
            }
            catch (Exception ex) { requestPending = false; Debug.LogWarning("GPU video capture error: " + ex.Message); }
        }
        void AcceptLoop()
        {
            while (running)
            {
                try
                {
                    TcpClient client = listener.AcceptTcpClient();
                    var thread = new Thread(() => Serve(client)) { IsBackground = true, Name = "TT video client" };
                    thread.Start();
                }
                catch (SocketException) { if (!running) return; }
                catch (ObjectDisposedException) { return; }
                catch (Exception ex) { if (running) Debug.LogWarning("Video accept error: " + ex.Message); }
            }
        }
        void Serve(TcpClient client)
        {
            Interlocked.Increment(ref clientCount);
            using (client)
            {
                try
                {
                    client.SendTimeout = 3000;
                    using (NetworkStream output = client.GetStream())
                    {
                        int sentSequence = 0;
                        while (running && client.Connected)
                        {
                            frameAvailable.WaitOne(250);
                            byte[] frame;
                            int sequence;
                            lock (frameLock) { sequence = frameSequence; frame = latestFrame; }
                            if (frame == null || sentSequence == sequence) continue;
                            sentSequence = sequence;
                            int n = frame.Length;
                            byte[] header = { (byte)(n >> 24), (byte)(n >> 16), (byte)(n >> 8), (byte)n };
                            output.Write(header, 0, header.Length);
                            output.Write(frame, 0, frame.Length);
                        }
                    }
                }
                catch (IOException) { /* Client disconnected. */ }
                catch (SocketException) { /* Client disconnected. */ }
                catch (Exception ex) { if (running) Debug.LogWarning("Video stream error: " + ex.Message); }
                finally { Interlocked.Decrement(ref clientCount); }
            }
        }
        void OnDestroy()
        {
            running = false;
            frameAvailable.Set();
            try { listener?.Stop(); } catch { }
            try { acceptThread?.Join(300); } catch { }
            if (renderTarget != null) { renderTarget.Release(); Destroy(renderTarget); }
            if (cpuTexture != null) Destroy(cpuTexture);
            frameAvailable.Dispose();
        }
    }
}

#if UNITY_EDITOR
using System;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace TT.Simulator.Editor
{
    /// <summary>
    /// Constructs real editable .unity scenes, .prefab assets, .mat files and URP settings
    /// on first project import. Also available manually from the Tools menu.
    /// The generator is idempotent and does NOT run again if Main.unity exists.
    /// </summary>
    public static class TTProjectBuilder
    {
        private const string MainScene = "Assets/Scenes/Main.unity";
        private const string PrefabPath = "Assets/Prefabs/RoboMasterTT.prefab";
        private const string ProfilePath = "Assets/ScriptableObjects/TTFlightProfile.asset";
        private static Material white, dark, blue, red, yellow, green, gray, floorMaterial;
        private static DroneProfile profile;

        [InitializeOnLoadMethod]
        private static void SetupOnFirstImport()
        {
            EditorApplication.delayCall += () =>
            {
                if (EditorApplication.isPlayingOrWillChangePlaymode || BuildPipeline.isBuildingPlayer) return;
                if (!File.Exists(MainScene))
                {
                    try { BuildAll(); }
                    catch (Exception e) { Debug.LogError("TT scene setup failed: " + e); }
                }
            };
        }

        [MenuItem("Tools/RoboMaster TT/Rebuild All Scenes and Prefabs")]
        public static void RebuildWithConfirmation()
        {
            if (EditorUtility.DisplayDialog("Rebuild TT Simulator",
                "This will OVERWRITE Main, TestRoom, ObstacleRoom scenes and RoboMasterTT/Obstacle/TrackingTarget prefabs. Continue?",
                "Rebuild", "Cancel")) BuildAll();
        }

        public static void BuildAll()
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode)
            { Debug.LogWarning("Stop Play Mode before rebuilding scenes."); return; }
            string[] folders = { "Assets/Scenes", "Assets/Prefabs", "Assets/Materials", "Assets/ScriptableObjects" };
            foreach (string p in folders) Directory.CreateDirectory(p);
            AssetDatabase.Refresh();
            ConfigureURP();
            CreateMaterials();
            profile = AssetDatabase.LoadAssetAtPath<DroneProfile>(ProfilePath);
            if (profile == null)
            {
                profile = ScriptableObject.CreateInstance<DroneProfile>();
                AssetDatabase.CreateAsset(profile, ProfilePath);
            }
            GameObject drone = CreateDrone();
            PrefabUtility.SaveAsPrefabAsset(drone, PrefabPath);
            UnityEngine.Object.DestroyImmediate(drone);
            AssetDatabase.SaveAssets();

            CreateScene("Main", 1);
            CreateScene("TestRoom", 0);
            CreateScene("ObstacleRoom", 2);
            EditorBuildSettings.scenes = new []
            {
                new EditorBuildSettingsScene("Assets/Scenes/Main.unity", true),
                new EditorBuildSettingsScene("Assets/Scenes/TestRoom.unity", true),
                new EditorBuildSettingsScene("Assets/Scenes/ObstacleRoom.unity", true)
            };
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
            EditorSceneManager.OpenScene(MainScene);
            Debug.Log("RoboMaster TT Simulator: generated Main, TestRoom and ObstacleRoom scenes, drone/obstacle/target prefabs, URP configuration. Press Play.");
        }

        private static void ConfigureURP()
        {
            string root = "Assets/ScriptableObjects/";
            string rpPath = root + "TTRenderPipeline.asset";
            string rendererPath = root + "TTRenderer.asset";
            var renderer = AssetDatabase.LoadAssetAtPath<UniversalRendererData>(rendererPath);
            if (renderer == null)
            {
                renderer = ScriptableObject.CreateInstance<UniversalRendererData>();
                AssetDatabase.CreateAsset(renderer, rendererPath);
            }
            var rp = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(rpPath);
            if (rp == null)
            {
                rp = UniversalRenderPipelineAsset.Create(renderer);
                AssetDatabase.CreateAsset(rp, rpPath);
            }
            // Unity serializes renderer references privately on UniversalRenderPipelineAsset.
            SerializedObject settings = new SerializedObject(rp);
            SerializedProperty rendererList = settings.FindProperty("m_RendererDataList");
            if (rendererList != null)
            {
                rendererList.arraySize = 1;
                rendererList.GetArrayElementAtIndex(0).objectReferenceValue = renderer;
            }
            SerializedProperty defaultRenderer = settings.FindProperty("m_DefaultRendererIndex");
            if (defaultRenderer != null) defaultRenderer.intValue = 0;
            settings.ApplyModifiedPropertiesWithoutUndo();
            EditorUtility.SetDirty(rp);
            GraphicsSettings.defaultRenderPipeline = rp;
            QualitySettings.renderPipeline = rp;
        }

        private static Material MaterialAsset(string name, Color color)
        {
            string path = "Assets/Materials/" + name + ".mat";
            var material = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (material == null)
            {
                Shader shader = Shader.Find("Universal Render Pipeline/Lit") ?? Shader.Find("Standard");
                material = new Material(shader) { name = name };
                AssetDatabase.CreateAsset(material, path);
            }
            if (material.HasProperty("_BaseColor")) material.SetColor("_BaseColor", color);
            else if (material.HasProperty("_Color")) material.SetColor("_Color", color);
            EditorUtility.SetDirty(material);
            return material;
        }
        private static void CreateMaterials()
        {
            white = MaterialAsset("TT_White", new Color(.92f, .93f, .96f));
            dark = MaterialAsset("TT_Dark", new Color(.13f, .16f, .20f));
            blue = MaterialAsset("TT_Blue", new Color(.04f, .46f, .83f));
            red = MaterialAsset("Target_Red", new Color(.95f, .1f, .07f));
            yellow = MaterialAsset("Target_Yellow", new Color(.95f, .67f, .04f));
            green = MaterialAsset("Obstacle_Green", new Color(.25f, .6f, .42f));
            gray = MaterialAsset("Room_Gray", new Color(.49f, .55f, .60f));
            floorMaterial = MaterialAsset("Floor", new Color(.68f, .73f, .75f));
        }

        private static GameObject Primitive(PrimitiveType primitive, string name, Transform parent,
            Vector3 position, Vector3 scale, Material material, bool keepCollider = false)
        {
            GameObject go = GameObject.CreatePrimitive(primitive);
            go.name = name;
            if (parent != null) go.transform.SetParent(parent, false);
            go.transform.localPosition = position;
            go.transform.localScale = scale;
            var renderer = go.GetComponent<MeshRenderer>();
            if (renderer != null) renderer.sharedMaterial = material;
            Collider collider = go.GetComponent<Collider>();
            if (!keepCollider && collider != null) UnityEngine.Object.DestroyImmediate(collider);
            return go;
        }

        private static GameObject CreateDrone()
        {
            GameObject root = new GameObject("RoboMasterTT");
            root.transform.position = new Vector3(0, 0.22f, 0);
            Rigidbody rb = root.AddComponent<Rigidbody>();
            rb.mass = profile.massKg;
            rb.useGravity = true;
            rb.isKinematic = true;
            BoxCollider box = root.AddComponent<BoxCollider>();
            box.size = new Vector3(.27f, .15f, .27f);
            var flight = root.AddComponent<DroneFlightController>();
            var sensors = root.AddComponent<DroneSensors>();
            var trail = root.AddComponent<FlightTrail>();
            flight.body = rb; flight.sensors = sensors; flight.profile = profile; flight.trail = trail;
            sensors.body = rb; sensors.flight = flight; sensors.profile = profile;
            GameObject visual = new GameObject("DroneVisual");
            visual.transform.SetParent(root.transform, false);
            flight.visualRoot = visual.transform;

            Primitive(PrimitiveType.Cube, "Body", visual.transform, Vector3.zero, new Vector3(.27f, .085f, .18f), white);
            Primitive(PrimitiveType.Cube, "UpperShell", visual.transform, new Vector3(0, .055f, 0), new Vector3(.17f, .018f, .15f), blue);
            for (int ix = -1; ix <= 1; ix += 2)
            for (int iz = -1; iz <= 1; iz += 2)
            {
                Vector3 p = new Vector3(ix * .17f, .007f, iz * .14f);
                var arm = Primitive(PrimitiveType.Cube, "RotorArm", visual.transform,
                    p * .55f, new Vector3(.19f, .025f, .025f), white);
                arm.transform.localRotation = Quaternion.Euler(0, ix * iz * 39f, 0);
                Primitive(PrimitiveType.Cylinder, "RotorHub", visual.transform, p, new Vector3(.045f, .01f, .045f), dark);
                Primitive(PrimitiveType.Cube, "Propeller", visual.transform, p + Vector3.up * .018f, new Vector3(.20f, .006f, .018f), dark);
            }
            Primitive(PrimitiveType.Cube, "FrontCameraLens", visual.transform, new Vector3(0, -.005f, .098f), new Vector3(.05f, .036f, .022f), dark);
            Primitive(PrimitiveType.Cube, "ExternalBottomCameraHousing", visual.transform, new Vector3(0, -.083f, 0), new Vector3(.085f, .032f, .080f), yellow);
            var frontObject = new GameObject("FrontCamera");
            frontObject.transform.SetParent(root.transform, false);
            frontObject.transform.localPosition = new Vector3(0, 0f, .137f);
            Camera frontCam = frontObject.AddComponent<Camera>();
            frontCam.nearClipPlane = .02f;
            frontCam.farClipPlane = 100f;
            frontCam.clearFlags = CameraClearFlags.Skybox;
            var front = frontObject.AddComponent<CameraStreamer>();
            front.port = 9913; front.width = 1280; front.height = 720; front.fps = 30; front.horizontalFovDeg = 82.6f;

            var bottomObject = new GameObject("ExternalBottomCamera");
            bottomObject.transform.SetParent(root.transform, false);
            bottomObject.transform.localPosition = new Vector3(0, -.10f, 0);
            bottomObject.transform.localRotation = Quaternion.Euler(90, 0, 0);
            Camera bottomCam = bottomObject.AddComponent<Camera>();
            bottomCam.nearClipPlane = .01f;
            bottomCam.farClipPlane = 30f;
            bottomCam.clearFlags = CameraClearFlags.SolidColor;
            bottomCam.backgroundColor = new Color(.14f, .16f, .18f);
            var bottom = bottomObject.AddComponent<CameraStreamer>();
            bottom.port = 9914; bottom.width = 640; bottom.height = 480; bottom.fps = 30; bottom.horizontalFovDeg = 75f;
            flight.externalBottomCamera = bottomObject.transform;
            return root;
        }

        private static GameObject SaveSimplePrefab(string name, PrimitiveType shape, Vector3 scale, Material material)
        {
            GameObject go = Primitive(shape, name, null, Vector3.zero, scale, material, true);
            string path = "Assets/Prefabs/" + name + ".prefab";
            PrefabUtility.SaveAsPrefabAsset(go, path);
            UnityEngine.Object.DestroyImmediate(go);
            return AssetDatabase.LoadAssetAtPath<GameObject>(path);
        }

        private static void CreateScene(string name, int obstacles)
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            RenderSettings.ambientLight = Color.white * 0.75f;
            var floor = Primitive(PrimitiveType.Cube, "Floor", null, new Vector3(0, -.15f, 0), new Vector3(10f, .3f, 10f), floorMaterial, true);
            floor.isStatic = true;
            // 10 m square, with visible walls and colliders.
            CreateWall("Wall_Left", new Vector3(-5f, 1.1f, 0), new Vector3(.18f, 2.2f, 10f));
            CreateWall("Wall_Right", new Vector3(5f, 1.1f, 0), new Vector3(.18f, 2.2f, 10f));
            CreateWall("Wall_Rear", new Vector3(0, 1.1f, -5f), new Vector3(10f, 2.2f, .18f));
            CreateWall("Wall_Front", new Vector3(0, 1.1f, 5f), new Vector3(10f, 2.2f, .18f));

            // Flat colored fiducial-like squares for exercising the extra bottom camera.
            Primitive(PrimitiveType.Cube, "FloorColorMarker_Red", null,
                new Vector3(0.5f, .012f, -0.8f), new Vector3(.65f, .024f, .65f), red, true);
            Primitive(PrimitiveType.Cube, "FloorColorMarker_Yellow", null,
                new Vector3(-1.5f, .012f, 1.1f), new Vector3(.65f, .024f, .65f), yellow, true);

            var dronePrefab = AssetDatabase.LoadAssetAtPath<GameObject>(PrefabPath);
            var drone = (GameObject)PrefabUtility.InstantiatePrefab(dronePrefab);
            drone.transform.position = new Vector3(0, .22f, -2.5f);
            drone.name = "RoboMasterTT";
            var flight = drone.GetComponent<DroneFlightController>();
            var sensors = drone.GetComponent<DroneSensors>();
            var cameras = drone.GetComponentsInChildren<CameraStreamer>();

            GameObject redTargetPrefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Prefabs/TrackingTarget.prefab");
            if (redTargetPrefab == null)
            {
                GameObject targetGO = Primitive(PrimitiveType.Sphere, "TrackingTarget", null, Vector3.zero, new Vector3(.55f, .55f, .55f), red);
                targetGO.AddComponent<TrackingTarget>();
                PrefabUtility.SaveAsPrefabAsset(targetGO, "Assets/Prefabs/TrackingTarget.prefab");
                UnityEngine.Object.DestroyImmediate(targetGO);
                redTargetPrefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Prefabs/TrackingTarget.prefab");
            }
            var target = (GameObject)PrefabUtility.InstantiatePrefab(redTargetPrefab);
            target.transform.position = new Vector3(0, 1.2f, 2.4f);
            var tracking = target.GetComponent<TrackingTarget>();
            if (tracking != null) tracking.move = true;

            var obstaclePrefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Prefabs/Obstacle.prefab");
            if (obstaclePrefab == null) obstaclePrefab = SaveSimplePrefab("Obstacle", PrimitiveType.Cube, Vector3.one, green);
            if (obstacles >= 1)
            {
                PutObstacle(obstaclePrefab, "Obstacle_A", new Vector3(-2.1f, .6f, .5f), new Vector3(.9f, 1.2f, .8f));
                PutObstacle(obstaclePrefab, "Obstacle_B", new Vector3(2.1f, .5f, .2f), new Vector3(.9f, 1f, .9f));
            }
            if (obstacles >= 2)
            {
                PutObstacle(obstaclePrefab, "Obstacle_C", new Vector3(0f, .75f, -.2f), new Vector3(.9f, 1.5f, .75f));
                PutObstacle(obstaclePrefab, "Obstacle_D", new Vector3(-1.5f, .9f, 2.7f), new Vector3(.65f, 1.8f, .65f));
                PutObstacle(obstaclePrefab, "Obstacle_E", new Vector3(1.5f, .9f, 2.7f), new Vector3(.65f, 1.8f, .65f));
            }

            var lightGO = new GameObject("Directional Light");
            var light = lightGO.AddComponent<Light>();
            light.type = LightType.Directional;
            light.intensity = 1.6f;
            lightGO.transform.rotation = Quaternion.Euler(48f, -35f, 0);
            var view = new GameObject("Scene Camera");
            view.tag = "MainCamera";
            Camera mainCam = view.AddComponent<Camera>();
            mainCam.depth = 1f;
            mainCam.nearClipPlane = 0.1f;
            mainCam.farClipPlane = 100f;
            view.AddComponent<AudioListener>();
            var orbit = view.AddComponent<FreeCameraController>();
            orbit.target = drone.transform;
            orbit.distance = 6.5f;
            orbit.azimuth = 45f;
            orbit.elevation = 28f;

            var sys = new GameObject("Simulation Systems");
            sys.AddComponent<FlightLogger>();
            var network = sys.AddComponent<TcpCommandServer>();
            network.flight = flight;
            network.sensors = sensors;
            if (cameras.Length > 0) network.frontCamera = cameras[0];
            var gui = sys.AddComponent<SimulatorGUI>();
            gui.flight = flight; gui.sensors = sensors;
            foreach (var camera in cameras)
            {
                if (camera.port == 9913) { gui.front = camera; network.frontCamera = camera; }
                if (camera.port == 9914) gui.bottom = camera;
            }
            EditorSceneManager.SaveScene(scene, "Assets/Scenes/" + name + ".unity");
        }
        private static void CreateWall(string name, Vector3 position, Vector3 scale)
        {
            GameObject wall = Primitive(PrimitiveType.Cube, name, null, position, scale, gray, true);
            wall.isStatic = true;
        }
        private static void PutObstacle(GameObject prefab, string name, Vector3 position, Vector3 scale)
        {
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            go.name = name;
            go.transform.position = position;
            go.transform.localScale = scale;
        }
    }
}
#endif

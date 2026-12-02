// Put this file in your Unity project under Assets/Editor/KAISTMapSetup.cs
// Editor utility for the exported KAIST_map.obj, Unity 6 / URP.
using System;
using System.IO;
using UnityEditor;
using UnityEngine;

public static class KAISTMapSetup
{
    private const string Root = "Assets/KAIST_Map";
    private const string ModelPath = Root + "/KAIST_map.obj";
    private const string PrefabPath = Root + "/KAIST_Map_WithColliders.prefab";
    private const string MaterialFolder = Root + "/UnityMaterials";

    [MenuItem("Tools/KAIST Map/Create Map Prefab With Colliders")]
    public static void CreateMapPrefab()
    {
        var source = AssetDatabase.LoadAssetAtPath<GameObject>(ModelPath);
        if (source == null)
        {
            EditorUtility.DisplayDialog("KAIST Map", "No OBJ at " + ModelPath + ". Copy the OBJ and MTL there, wait for import, and retry.", "OK");
            return;
        }
        if (!AssetDatabase.IsValidFolder(MaterialFolder))
            AssetDatabase.CreateFolder(Root, "UnityMaterials");

        GameObject instance = null;
        int colliders = 0, meshes = 0;
        try
        {
            instance = (GameObject)PrefabUtility.InstantiatePrefab(source);
            if (instance == null)
                instance = UnityEngine.Object.Instantiate(source);
            instance.name = "KAIST_Map";
            instance.transform.position = Vector3.zero;
            instance.transform.rotation = Quaternion.identity;
            instance.transform.localScale = Vector3.one;
            foreach (var filter in instance.GetComponentsInChildren<MeshFilter>(true))
            {
                if (filter.sharedMesh == null) continue;
                meshes++;
                string name = filter.gameObject.name;
                var renderer = filter.GetComponent<MeshRenderer>();
                string fallback = (renderer != null && renderer.sharedMaterial != null) ? renderer.sharedMaterial.name : "";
                string category = GuessCategory(name + " " + fallback);
                if (renderer != null)
                    renderer.sharedMaterial = GetMaterial(category);

                // Static collision only on building roofs/walls and the ground plane.
                // Roads, grass and water are visual decals and do not get colliders.
                if (name.Contains("Building_") || name.Contains("Ground") || category == "Ground" || category == "Buildings" || category == "Roofs")
                {
                    var collider = filter.GetComponent<MeshCollider>();
                    if (collider == null) collider = filter.gameObject.AddComponent<MeshCollider>();
                    collider.sharedMesh = filter.sharedMesh;
                    collider.convex = false;
                    colliders++;
                }
                filter.gameObject.isStatic = true;
            }
            PrefabUtility.SaveAsPrefabAsset(instance, PrefabPath);
            AssetDatabase.SaveAssets();
            EditorUtility.DisplayDialog("KAIST Map", $"Prefab created: {PrefabPath}\nMesh objects: {meshes}\nMeshColliders: {colliders}\n\nDrag the prefab into your scene. Disable any old test-room floor or obstacle objects that overlap it.", "OK");
            Debug.Log($"KAIST map prefab created; meshes={meshes}, colliders={colliders}");
        }
        catch (Exception error)
        {
            Debug.LogException(error);
            EditorUtility.DisplayDialog("KAIST Map", "Map creation failed: " + error.Message, "OK");
        }
        finally
        {
            if (instance != null) UnityEngine.Object.DestroyImmediate(instance);
        }
    }

    private static string GuessCategory(string s)
    {
        if (s.Contains("_Roof")) return "Roofs";
        if (s.Contains("Building_")) return "Buildings";
        foreach (var v in new[] { "Ground", "Grass", "Roads", "Footpaths", "Parking", "Water", "Sports", "Roofs", "Buildings", "Trees" })
            if (s.Contains(v, StringComparison.OrdinalIgnoreCase)) return v;
        return "Buildings";
    }

    private static Material GetMaterial(string name)
    {
        string path = MaterialFolder + "/KAIST_" + name + ".mat";
        var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
        if (mat != null) return mat;
        var shader = Shader.Find("Universal Render Pipeline/Lit") ?? Shader.Find("Standard");
        if (shader == null) throw new InvalidOperationException("No URP/Lit or Standard shader available");
        mat = new Material(shader) { name = "KAIST_" + name };
        var color = ColorFor(name);
        if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", color);
        if (mat.HasProperty("_Color")) mat.SetColor("_Color", color);
        if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", 0.12f);
        AssetDatabase.CreateAsset(mat, path);
        return mat;
    }

    private static Color ColorFor(string category)
    {
        switch (category)
        {
            case "Ground": return RGB(187, 191, 163);
            case "Grass": return RGB(121, 163, 102);
            case "Roads": return RGB(80, 85, 93);
            case "Footpaths": return RGB(190, 180, 157);
            case "Parking": return RGB(130, 138, 141);
            case "Water": return RGB(63, 132, 172);
            case "Sports": return RGB(150, 151, 115);
            case "Trees": return RGB(79, 126, 65);
            case "Roofs": return RGB(113, 130, 140);
            default: return RGB(195, 205, 207);
        }
    }

    private static Color RGB(int r, int g, int b) => new Color(r / 255f, g / 255f, b / 255f);
}

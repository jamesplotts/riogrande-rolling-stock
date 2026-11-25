using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using Model;
using RollingStock;
using UnityEngine;
using Object = UnityEngine.Object;

namespace RioGrandeStock
{
    // The D&RGW stock cars, single deck (39000 series, built 1937) and double deck (36000
    // series, 1939-40), modelled from their folio diagrams (blender/stockcar.py). Each is defined
    // on the game's 1937 AAR 40 ft boxcar for the end gear; the boxcar's own meshes are switched off
    // and the stock car body is hung on the car in their place, painted from the car's scheme by
    // style class ("body", "roof", "frame", plus unpainted weathered "floor" interior timber) with
    // seamless wood/steel/iron BaseColor and tangent-space Normal textures.
    // The lettering is the car definition's own decals, which project onto this mesh. The
    // boxcar's brake gear (its "Brakerig", which the game animates as the brakes apply and
    // release, and the fixed "Brake Rigging": cylinder, reservoir, valve and pipes) stays on,
    // fitted under the stock car; see FitBrakeGear.
    internal static class StockCar
    {
        // The boxcar's truck centres and the top of its brake gear, in metres.
        private const float BoxcarTruckSeparation = 9.25f;
        private const float BoxcarBrakeGearTop = 1.16f;

        // Each car's top of floor (from its diagram), which the brake gear has to stay under.
        private static readonly Dictionary<string, float> Floors = new Dictionary<string, float>
        {
            ["stockcar"] = 1.1367f,
            ["stockcar-double"] = 1.0573f,
        };

        // Car identifier -> its model in Models/.
        public static readonly Dictionary<string, string> Models = new Dictionary<string, string>
        {
            ["jamesplotts/rgw-stock-car"] = "stockcar",
            ["jamesplotts/rgw-stock-car-double"] = "stockcar-double",
        };

        private readonly struct MaterialSpec
        {
            public readonly string StyleClass;
            public readonly Color Colour;
            public readonly string TexPrefix;
            public readonly float Smoothness;
            public readonly float Metallic;
            public readonly float BumpScale;

            public MaterialSpec(string styleClass, Color colour, string texPrefix, float smoothness, float metallic, float bumpScale)
            {
                StyleClass = styleClass;
                Colour = colour;
                TexPrefix = texPrefix;
                Smoothness = smoothness;
                Metallic = metallic;
                BumpScale = bumpScale;
            }
        }

        private static readonly Dictionary<string, MaterialSpec> Paints =
            new Dictionary<string, MaterialSpec>
            {
                ["paint_body"] = new MaterialSpec("body", new Color(0.05f, 0.05f, 0.05f), "wood_body", 0.08f, 0.00f, 0.90f),
                ["roof"] = new MaterialSpec("roof", new Color(0.05f, 0.05f, 0.05f), "roof_steel", 0.12f, 0.08f, 0.75f),
                ["frame"] = new MaterialSpec("frame", new Color(0.04f, 0.04f, 0.04f), "frame_iron", 0.16f, 0.22f, 0.85f),
                ["wood_floor"] = new MaterialSpec("floor", Color.white, "wood_floor", 0.06f, 0.00f, 1.00f),
            };

        private static readonly AccessTools.FieldRef<Car, Renderer[]> BodyRenderers =
            AccessTools.FieldRefAccess<Car, Renderer[]>("_bodyRenderers");
        private static readonly PropertyInfo ComponentHostProperty =
            AccessTools.Property(typeof(Car), "ComponentHost");
        private static readonly MethodInfo LoadImage = Type.GetType("UnityEngine.ImageConversion, UnityEngine.ImageConversionModule")
            ?.GetMethod("LoadImage", new[] { typeof(Texture2D), typeof(byte[]), typeof(bool) });

        private static string _directory;
        private static string _texturesDirectory;
        private static readonly Dictionary<string, ObjMesh> Meshes = new Dictionary<string, ObjMesh>();
        private static readonly Dictionary<string, Texture2D> Textures = new Dictionary<string, Texture2D>();

        public static void Load(string modDirectory)
        {
            _directory = Path.Combine(modDirectory, "Models");
            _texturesDirectory = Path.Combine(modDirectory, "Textures");
            if (Directory.Exists(_texturesDirectory))
            {
                int count = 0;
                foreach (var spec in Paints.Values)
                {
                    if (GetTexture(spec.TexPrefix + "_base.png", linear: false) != null)
                        count++;
                    if (GetTexture(spec.TexPrefix + "_normal.png", linear: true) != null)
                        count++;
                }
                ModEntry.Log?.Info($"RioGrandeStock: loaded {count} surface textures.");
            }
        }

        public static void Unload()
        {
            foreach (Texture2D tex in Textures.Values)
                if (tex != null)
                    Object.Destroy(tex);
            Textures.Clear();
            foreach (ObjMesh mesh in Meshes.Values)
                if (mesh?.Mesh != null)
                    Object.Destroy(mesh.Mesh);
            Meshes.Clear();
            if (_brakeGear != null)
            {
                Object.Destroy(_brakeGear);
                _brakeGear = null;
            }
        }

        private static Texture2D GetTexture(string file, bool linear)
        {
            if (string.IsNullOrEmpty(_texturesDirectory))
                return null;
            if (Textures.TryGetValue(file, out Texture2D cached))
                return cached;
            string path = Path.Combine(_texturesDirectory, file);
            if (!File.Exists(path) || LoadImage == null)
            {
                Textures[file] = null;
                return null;
            }
            var tex = new Texture2D(2, 2, TextureFormat.RGBA32, true, linear)
            {
                name = "RioGrandeStock " + file,
                wrapMode = TextureWrapMode.Repeat,
                filterMode = FilterMode.Trilinear,
                anisoLevel = 8,
            };
            if (!(bool)LoadImage.Invoke(null, new object[] { tex, File.ReadAllBytes(path), false }))
            {
                Object.Destroy(tex);
                ModEntry.Log?.Error("RioGrandeStock: couldn't read texture " + path);
                Textures[file] = null;
                return null;
            }
            tex.Apply(true, true);
            Textures[file] = tex;
            return tex;
        }

        public static void Fit(Car car)
        {
            string name = Models[car.DefinitionInfo.Identifier];
            if (!Meshes.TryGetValue(name, out ObjMesh mesh))
            {
                mesh = ObjMesh.Read(Path.Combine(_directory, name + ".obj"), "RGW " + name);
                Meshes[name] = mesh;
                ModEntry.Log?.Info($"RioGrandeStock: loaded {name} ({mesh.Mesh.vertexCount} vertices).");
            }
            Renderer[] boxcar = BodyRenderers(car) ?? new Renderer[0];
            Material template = boxcar.Select(r => r.sharedMaterial).FirstOrDefault(m => m != null && m.HasProperty("_BaseColor"));
            if (template == null)
            {
                ModEntry.Log?.Error("RioGrandeStock: no car material to start the stock car from on " + car.DisplayName);
                return;
            }
            int layer = boxcar.First(r => r.sharedMaterial == template).gameObject.layer;
            // forceRenderingOff survives the game turning the car's renderers on and off.
            foreach (Renderer r in boxcar)
            {
                r.forceRenderingOff = !IsBrakeGear(r.transform);
                if (!r.forceRenderingOff)
                    r.sharedMaterial = BrakeGearMaterial(r.sharedMaterial);
            }
            FitBrakeGear(car, boxcar, Floors[name]);

            var go = new GameObject("RGW Stock Car");
            go.SetActive(false);
            go.layer = layer;
            go.transform.SetParent(car.BodyTransform, false);
            go.AddComponent<MeshFilter>().sharedMesh = mesh.Mesh;
            var materials = new Material[mesh.Materials.Count];
            var classes = new string[materials.Length];
            for (int i = 0; i < materials.Length; i++)
            {
                string matName = mesh.Materials[i];
                var m = new Material(template) { name = "RGW Stock Car " + matName };
                m.DisableKeyword("_PAINTMAP_ENABLE");
                foreach (int id in m.GetTexturePropertyNameIDs())
                    m.SetTexture(id, null);

                MaterialSpec spec = Paints.TryGetValue(matName, out var p)
                    ? p
                    : new MaterialSpec("body", Color.gray, "wood_body", 0.08f, 0f, 0.85f);

                m.SetColor("_BaseColor", spec.Colour);
                Weather(m, spec.Smoothness, spec.Metallic);

                Texture2D baseTex = GetTexture(spec.TexPrefix + "_base.png", linear: false);
                if (baseTex != null)
                {
                    if (m.HasProperty("_MainTex"))
                        m.SetTexture("_MainTex", baseTex);
                    if (m.HasProperty("_BaseMap"))
                        m.SetTexture("_BaseMap", baseTex);
                }

                Texture2D normalTex = GetTexture(spec.TexPrefix + "_normal.png", linear: true);
                if (normalTex != null && m.HasProperty("_BumpMap"))
                {
                    m.SetTexture("_BumpMap", normalTex);
                    if (m.HasProperty("_BumpScale"))
                        m.SetFloat("_BumpScale", spec.BumpScale);
                }

                materials[i] = m;
                classes[i] = spec.StyleClass;
            }
            var renderer = go.AddComponent<MeshRenderer>();
            renderer.sharedMaterials = materials;
            if (StyleSourceOf(car) is StyleSource source)
                go.AddComponent<StylePainter>().Setup(car.DisplayName, source, renderer, classes);
            CarShaderHelper.ApplyCarLayer(new[] { renderer });
            BodyRenderers(car) = boxcar.Concat(new[] { renderer }).ToArray();
            go.SetActive(true);
        }

        private static Material _brakeGear;

        // The boxcar's underframe texture renders the brake gear flat black, so it's given plain
        // weathered steel instead (keeping the normal map for its detail) that catches the light.
        private static Material BrakeGearMaterial(Material underframe)
        {
            if (_brakeGear != null)
                return _brakeGear;
            _brakeGear = new Material(underframe) { name = "RGW Stock Car brake gear" };
            _brakeGear.DisableKeyword("_PAINTMAP_ENABLE");
            _brakeGear.DisableKeyword("_METALLICSPECGLOSSMAP");
            foreach (string texture in new[] { "_MainTex", "_BaseMap", "_MetallicGlossMap" })
                if (_brakeGear.HasProperty(texture))
                    _brakeGear.SetTexture(texture, null);
            _brakeGear.SetColor("_BaseColor", new Color(0.24f, 0.22f, 0.20f));
            Weather(_brakeGear, 0.18f, 0.2f);
            return _brakeGear;
        }

        // Weathered paint and iron, not plastic: little gloss, so a soft, broad highlight, and
        // the sky's reflection only as faint as the gloss allows.
        private static void Weather(Material m, float smoothness, float metallic)
        {
            if (m.HasProperty("_Smoothness"))
                m.SetFloat("_Smoothness", smoothness);
            if (m.HasProperty("_Glossiness"))
                m.SetFloat("_Glossiness", smoothness);
            if (m.HasProperty("_Metallic"))
                m.SetFloat("_Metallic", metallic);
            if (m.HasProperty("_SpecColor"))
                m.SetColor("_SpecColor", new Color(0.04f, 0.04f, 0.04f));
            m.DisableKeyword("_METALLICSPECGLOSSMAP");
            m.DisableKeyword("_SPECGLOSSMAP");
        }

        private static bool IsBrakeGear(Transform t)
        {
            if (t.name == "Brake Rigging")
                return true;
            for (; t != null; t = t.parent)
                if (t.name == "Brakerig")
                    return true;
            return false;
        }

        // The boxcar's parts all hang from one node ("empty"), which also holds the animator, so
        // the brake gear is fitted by moving that node: squeezed lengthwise so the rods reach this
        // car's trucks, mirrored end for end so its hand brake connection comes to the B end
        // (the boxcar's is at the other end), and lowered where its top would show through the floor.
        private static void FitBrakeGear(Car car, Renderer[] boxcar, float floor)
        {
            Transform rig = boxcar.Select(r => r.transform).FirstOrDefault(t => t.name == "Brake Rigging");
            Transform node = rig != null ? rig.parent : null;
            if (node == null)
            {
                ModEntry.Log?.Warning("RioGrandeStock: no boxcar brake gear on " + car.DisplayName);
                return;
            }
            float k = car.Definition.TruckSeparation / BoxcarTruckSeparation;
            Vector3 p = node.localPosition;
            Vector3 s = node.localScale;
            node.localPosition = new Vector3(p.x, p.y + Mathf.Min(0f, floor - BoxcarBrakeGearTop), -k * p.z);
            node.localScale = new Vector3(s.x, s.y, -k * s.z);
        }

        private static StyleSource StyleSourceOf(Car car)
        {
            object host = ComponentHostProperty?.GetValue(car);
            return host == null ? null : AccessTools.Property(host.GetType(), "StyleSource")?.GetValue(host) as StyleSource;
        }
    }

    [HarmonyPatch(typeof(Car), "HandleModelsLoaded")]
    internal static class StockCarPatch
    {
        private static void Postfix(Car __instance)
        {
            if (__instance == null || __instance.BodyTransform == null
                || !StockCar.Models.ContainsKey(__instance.DefinitionInfo.Identifier))
                return;
            try
            {
                StockCar.Fit(__instance);
            }
            catch (Exception ex)
            {
                ModEntry.Log?.Error("RioGrandeStock: couldn't fit the stock car body to " + __instance.DisplayName + ": " + ex);
            }
        }
    }
}

using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using HarmonyLib;
using Model;
using RollingStock;
using UnityEngine;

namespace RioGrandeStock
{
    // The D&RGW stock cars, single deck (39000 series, built 1937) and double deck (36000
    // series, 1939-40), modelled from their folio diagrams (blender/stockcar.py). Each is defined
    // on the game's 1937 AAR 40 ft boxcar for the end gear; the boxcar's own meshes are switched off and the stock car body is hung on the car
    // in their place, painted from the car's scheme by style class: "body", "roof", "frame".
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

        // Car identifier → its model in Models/.
        public static readonly Dictionary<string, string> Models = new Dictionary<string, string>
        {
            ["jamesplotts/rgw-stock-car"] = "stockcar",
            ["jamesplotts/rgw-stock-car-double"] = "stockcar-double",
        };

        private static readonly Dictionary<string, (string styleClass, Color colour)> Paints =
            new Dictionary<string, (string styleClass, Color colour)>
            {
                ["paint_body"] = ("body", new Color(0.05f, 0.05f, 0.05f)),
                ["roof"] = ("roof", new Color(0.05f, 0.05f, 0.05f)),
                ["frame"] = ("frame", new Color(0.04f, 0.04f, 0.04f)),
            };

        private static readonly AccessTools.FieldRef<Car, Renderer[]> BodyRenderers =
            AccessTools.FieldRefAccess<Car, Renderer[]>("_bodyRenderers");
        private static readonly System.Reflection.PropertyInfo ComponentHostProperty =
            AccessTools.Property(typeof(Car), "ComponentHost");

        private static string _directory;
        private static readonly Dictionary<string, ObjMesh> Meshes = new Dictionary<string, ObjMesh>();

        public static void Load(string modDirectory)
        {
            _directory = Path.Combine(modDirectory, "Models");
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
                var m = new Material(template) { name = "RGW Stock Car " + mesh.Materials[i] };
                // The mesh carries no texture coordinates: plain paint, no paint map or textures.
                m.DisableKeyword("_PAINTMAP_ENABLE");
                foreach (int id in m.GetTexturePropertyNameIDs())
                    m.SetTexture(id, null);
                (string styleClass, Color colour) paint = Paints.TryGetValue(mesh.Materials[i], out var p) ? p : ("body", Color.gray);
                m.SetColor("_BaseColor", paint.colour);
                Weather(m, paint.styleClass == "frame" ? 0.12f : 0.06f, 0f);
                materials[i] = m;
                classes[i] = paint.styleClass;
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

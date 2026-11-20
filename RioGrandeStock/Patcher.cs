using System;
using Effects.Decals;
using HarmonyLib;
using Model.ComponentBuilders;
using UnityEngine;

namespace RioGrandeStock
{
    internal static class Patcher
    {
        private static Harmony _harmony;

        public static void Patch(string id)
        {
            _harmony = new Harmony(id);
            try
            {
                _harmony.PatchAll(typeof(Patcher).Assembly);
                ModEntry.Log?.Info("RioGrandeStock: patched Car.HandleModelsLoaded, decal pictures and the stock car type.");
            }
            catch (Exception ex)
            {
                // A game update renamed something: leave the game untouched.
                _harmony.UnpatchAll(id);
                _harmony = null;
                ModEntry.Log?.Error("RioGrandeStock: patching failed, mod inactive: " + ex.Message);
            }
        }

        public static void Unpatch()
        {
            _harmony?.UnpatchAll(_harmony.Id);
            _harmony = null;
        }
    }

    // When a paint scheme gives an image decal one of our pictures, put it on the decal the
    // way the game's own loader would; anything else goes through the game as usual.
    [HarmonyPatch(typeof(DecalComponentBuilder), "ApplyImage")]
    internal static class ApplyImagePatch
    {
        private static readonly AccessTools.FieldRef<ImageDecalProjectorHelper, Material> HelperMaterial =
            AccessTools.FieldRefAccess<ImageDecalProjectorHelper, Material>("_material");
        private static readonly AccessTools.FieldRef<ImageDecalProjectorHelper, int> TextureProperty =
            AccessTools.FieldRefAccess<ImageDecalProjectorHelper, int>("_seedTextureProperty");
        private static readonly AccessTools.FieldRef<ImageDecalProjectorHelper, IDisposable> ImageHandle =
            AccessTools.FieldRefAccess<ImageDecalProjectorHelper, IDisposable>("_imageHandle");
        private static readonly Action<ImageDecalProjectorHelper> RecomputeFit =
            AccessTools.MethodDelegate<Action<ImageDecalProjectorHelper>>(AccessTools.Method(typeof(ImageDecalProjectorHelper), "RecomputeFit"));

        private static bool Prefix(ImageDecalProjectorHelper helper, string styleReference)
        {
            Texture2D texture = DecalImages.Find(styleReference);
            if (texture == null || helper == null)
                return true;
            Material material = HelperMaterial(helper);
            if (material == null)
                return false;
            // Drop whatever the game had loaded or was still loading for this decal.
            ImageHandle(helper).Dispose();
            material.SetTexture(TextureProperty(helper), texture);
            RecomputeFit(helper);
            return false;
        }
    }

    // The game stretches a decal's picture to fill the decal unless the scheme crops it, which
    // would squash the lettering into whatever box a car has room for. Keep each picture's own
    // proportions, centred in its box.
    [HarmonyPatch(typeof(ImageDecalProjectorHelper), "RecomputeFit")]
    internal static class RecomputeFitPatch
    {
        private static readonly int DestRect = Shader.PropertyToID("_UVDestRect");
        private static readonly AccessTools.FieldRef<ImageDecalProjectorHelper, Material> HelperMaterial =
            AccessTools.FieldRefAccess<ImageDecalProjectorHelper, Material>("_material");
        private static readonly AccessTools.FieldRef<ImageDecalProjectorHelper, int> TextureProperty =
            AccessTools.FieldRefAccess<ImageDecalProjectorHelper, int>("_seedTextureProperty");
        private static readonly Func<ImageDecalProjectorHelper, Vector3> DefinitionSize =
            AccessTools.MethodDelegate<Func<ImageDecalProjectorHelper, Vector3>>(AccessTools.PropertyGetter(typeof(ImageDecalProjectorHelper), "DefinitionSize"));

        private static void Postfix(ImageDecalProjectorHelper __instance)
        {
            Material material = HelperMaterial(__instance);
            if (material == null)
                return;
            Texture texture = material.GetTexture(TextureProperty(__instance));
            if (!DecalImages.KeepsProportions(texture))
                return;
            Vector3 size = DefinitionSize(__instance);
            if (size.x <= 0f || size.y <= 0f)
                return;
            float picture = (float)texture.width / texture.height;
            float box = size.x / size.y;
            float w = picture >= box ? 1f : picture / box;
            float h = picture >= box ? box / picture : 1f;
            material.SetVector(DestRect, new Vector4((1f - w) * 0.5f, (1f - h) * 0.5f, w, h));
        }
    }

}

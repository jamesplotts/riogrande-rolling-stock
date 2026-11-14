using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using UnityEngine;
using Object = UnityEngine.Object;

namespace RioGrandeStock
{
    // The lettering pictures, read from the mod's Images folder. The game only loads decal
    // pictures out of Unity asset bundles, which a mod can't make without Unity itself, so a
    // scheme names a picture as "jamesplotts-stock/<file>.png" and ApplyImagePatch serves it from
    // here. The domain and texture prefix are this mod's own, so Rio Grande Liveries (which serves
    // "jamesplotts/" the same way) and this mod each leave the other's pictures alone.
    internal static class DecalImages
    {
        public const string Domain = "jamesplotts-stock/";
        private const string TexturePrefix = "RioGrandeStock ";

        private static string _directory;
        private static readonly Dictionary<string, Texture2D> Loaded = new Dictionary<string, Texture2D>();

        // ImageConversion.LoadImage(Texture2D, byte[], bool), found at run time: its module
        // also declares a Span overload this project's compiler target can't see.
        private static readonly MethodInfo LoadImage = Type.GetType("UnityEngine.ImageConversion, UnityEngine.ImageConversionModule")
            ?.GetMethod("LoadImage", new[] { typeof(Texture2D), typeof(byte[]), typeof(bool) });

        public static void Load(string modDirectory)
        {
            _directory = Path.Combine(modDirectory, "Images");
            // Read every picture now, at startup: reading one while a car was being painted
            // could hang the game.
            int count = 0;
            foreach (string path in Directory.GetFiles(_directory, "*.png"))
            {
                if (Find(Domain + Path.GetFileName(path)) != null)
                    count++;
            }
            ModEntry.Log?.Info("RioGrandeStock: loaded " + count + " lettering pictures.");
        }

        // The picture a scheme names, or null if it isn't one of ours.
        public static Texture2D Find(string reference)
        {
            if (_directory == null || string.IsNullOrEmpty(reference) || !reference.StartsWith(Domain))
                return null;
            string file = reference.Substring(Domain.Length);
            if (Loaded.TryGetValue(file, out Texture2D texture) && texture != null)
                return texture;
            string path = Path.Combine(_directory, file);
            if (file.Contains("/") || file.Contains("\\") || !File.Exists(path))
                return null;

            texture = new Texture2D(2, 2, TextureFormat.RGBA32, true)
            {
                name = TexturePrefix + file,
                wrapMode = TextureWrapMode.Clamp,
                filterMode = FilterMode.Trilinear,
                anisoLevel = 4,
            };
            if (LoadImage == null || !(bool)LoadImage.Invoke(null, new object[] { texture, File.ReadAllBytes(path), false }))
            {
                Object.Destroy(texture);
                ModEntry.Log?.Error("RioGrandeStock: couldn't read " + path);
                return null;
            }
            // Mipmaps for distance, then let go of the CPU copy.
            texture.Apply(true, true);
            Loaded[file] = texture;
            return texture;
        }

        // One of our pictures, as opposed to a game picture or another mod's.
        public static bool KeepsProportions(Texture texture)
        {
            return texture != null && texture.name.StartsWith(TexturePrefix);
        }

        public static void Unload()
        {
            foreach (Texture2D texture in Loaded.Values)
            {
                if (texture != null)
                    Object.Destroy(texture);
            }
            Loaded.Clear();
            _directory = null;
        }
    }
}

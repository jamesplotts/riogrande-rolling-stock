using Railroader.Modding;

namespace RioGrandeStock
{
    // Entry point for Railroader's built-in mod loader (0.6+). The cars themselves are data
    // (Definitions.json); this assembly fits their bodies onto them and hands the game their
    // lettering's pictures.
    // This class must not touch Harmony types: they only resolve after HarmonyResolver is installed.
    public sealed class ModEntry : IModEntryPoint
    {
        internal static IModLogger Log;

        public void OnModLoad(IModContext context)
        {
            Log = context.Log;
            HarmonyResolver.Install(context.ModDirectory);
            DecalImages.Load(context.ModDirectory);
            StockCar.Load(context.ModDirectory);
            CarTypes.Register();
            Patcher.Patch(context.ModIdentifier);
        }

        public void OnModUnload()
        {
            Patcher.Unpatch();
            CarTypes.Unregister();
            StockCar.Unload();
            DecalImages.Unload();
            Log = null;
        }
    }
}

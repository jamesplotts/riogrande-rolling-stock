using Railroader.Modding;

namespace RioGrandeStock
{
    // Entry point for Railroader's built-in mod loader (0.6+). The cars themselves are data
    // (Definitions.json); this assembly fits their bodies onto them. Their lettering's pictures
    // come from the Rio Grande Liveries mod, which this one requires.
    // This class must not touch Harmony types: they only resolve after HarmonyResolver is installed.
    public sealed class ModEntry : IModEntryPoint
    {
        internal static IModLogger Log;

        public void OnModLoad(IModContext context)
        {
            Log = context.Log;
            HarmonyResolver.Install(context.ModDirectory);
            StockCar.Load(context.ModDirectory);
            Patcher.Patch(context.ModIdentifier);
        }

        public void OnModUnload()
        {
            Patcher.Unpatch();
            Log = null;
        }
    }
}

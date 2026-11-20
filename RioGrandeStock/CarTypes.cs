using HarmonyLib;
using Model;
using UI;

namespace RioGrandeStock
{
    // The stock cars are type "SM" (AAR stock car), not "XM", so industries that order boxcars
    // (the saw mill's lumber, for one) never get them. The game only counts X, H, T, F and G
    // as freight, so register "S" too: the cars still take waybills, repairs and sales. The
    // game clears this list (and the type names) when a save loads, after mods have loaded,
    // so put it back each time.
    internal static class CarTypes
    {
        private const string Prefix = "S";

        public static void Register()
        {
            if (!CarType.FreightCarTypePrefixes.Contains(Prefix))
                CarType.FreightCarTypePrefixes.Add(Prefix);
            CarTypeDisplayRegistry.Register(Prefix, "Stock Car", 65);
        }

        public static void Unregister()
        {
            CarType.FreightCarTypePrefixes.Remove(Prefix);
        }
    }

    [HarmonyPatch(typeof(UI.Menu.GlobalGameManager), "ClearModRegistries")]
    internal static class ClearModRegistriesPatch
    {
        private static void Postfix() => CarTypes.Register();
    }
}

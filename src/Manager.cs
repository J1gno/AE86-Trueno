using System.Runtime.CompilerServices;
using ModManagerPlus.Api;

namespace AE86Trueno
{
    /// <summary>
    /// The page in ModManagerPlus, which is optional. Every type of it stays in Register, so that the mod runs without it.
    /// </summary>
    internal static class Manager
    {
        /// <summary>The number of the page on Nexus Mods, where ModManagerPlus looks for a newer version.</summary>
        internal const string NexusId = "3609";
        internal const string Icon = "icon.png", About = "A drivable AE86 for Schedule I. Deliver in it, drift it, and make it yours. Jeremy sells it.";

        [MethodImpl(MethodImplOptions.NoInlining)]
        internal static void Register()
        {
            var mod = Mmp.Register(new MmpModInfo("j1gno.ae86trueno", "AE86 Trueno")
            {
                NexusModId = int.Parse(NexusId), DescriptionEn = About, IconResource = Icon, AccentColor = "#F0A030",
                PreferenceCategories = new[] { "AE86Trueno" },
            });
            if (mod == null) { Core.Log.Warning("ModManagerPlus did not take the page of this mod."); return; }
            var s = mod.MainPage.AddSection("general", "General", null);
            s.Setting("drift_key", Core.DriftKey).Applies(MmpApplies.Live);
            s.Setting("speed_chime", Core.ChimeOn).Applies(MmpApplies.Live);
        }
    }
}

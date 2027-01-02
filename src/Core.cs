using System;
using System.Linq;
using System.Runtime.CompilerServices;
using Chassis.Api;
using Il2CppScheduleOne;
using Il2CppScheduleOne.DevUtilities;
using Il2CppScheduleOne.UI;
using MelonLoader;
using UnityEngine;

[assembly: MelonInfo(typeof(AE86Trueno.Core), "AE86 Trueno", "1.0.5", "J1gno")]
[assembly: MelonGame("TVGS", "Schedule I")]
[assembly: MelonAdditionalDependencies("Chassis", "S1API")]
[assembly: MelonOptionalDependencies("MarcosBodyshop", "ModManagerPlusCore", "DealerSubmenu")]
// ModManagerPlus reads these from the file, also while the mod is turned off.
[assembly: System.Reflection.AssemblyMetadata("MMP.NexusId", AE86Trueno.Manager.NexusId)]
[assembly: System.Reflection.AssemblyMetadata("MMP.Description", AE86Trueno.Manager.About)]
[assembly: System.Reflection.AssemblyMetadata("MMP.Icon", AE86Trueno.Manager.Icon)]

namespace AE86Trueno
{
    public sealed class Core : MelonMod
    {
        /// <summary>How far a pop-up turns between raised and folded, in degrees; FOLD in tools/prepare.py.</summary>
        internal const float FoldAngle = 66f;

        internal static MelonLogger.Instance Log;
        /// <summary>Marco's Bodyshop is installed: the one place where the car is changed.</summary>
        internal static bool HasShop;
        /// <summary>Chassis's own speed steering, which it reads once at the start.</summary>
        internal static bool ChassisSteers = true;
        internal static MelonPreferences_Entry<KeyCode> DriftKey;
        internal static MelonPreferences_Entry<bool> ChimeOn;

        public override void OnInitializeMelon()
        {
            Log = LoggerInstance;
            var prefs = MelonPreferences.CreateCategory("AE86Trueno", "AE86 Trueno");
            DriftKey = prefs.CreateEntry("DriftKey", KeyCode.B, "Drift mode key");
            ChimeOn = prefs.CreateEntry("SpeedChime", true, "Speed chime above 105 km/h");

            // J opens the game's journal; the first version of this mod saved it as the drift key.
            if (DriftKey.Value == KeyCode.J) DriftKey.Value = KeyCode.B;

            CarModel.Load();
            Signals.Install(HarmonyInstance);
            Ignition.Install(HarmonyInstance);
            CarType.Register();
            ChassisApi.TuningChanged += (v, _) => Cars.Refresh(v);
            ChassisApi.AddKeyHint("ae86.drift", "Drift Mode", c => Drives(c) && !CarType.Drifts(c.Vehicle), () => DriftKey.Value);
            ChassisApi.AddKeyHint("ae86.casual", "Casual Mode", c => Drives(c) && CarType.Drifts(c.Vehicle), () => DriftKey.Value);
            ChassisSteers = MelonPreferences.GetCategory("Chassis")?.GetEntry<bool>("SpeedSteering")?.Value ?? true;

            HasShop = RegisteredMelons.Any(m => m.MelonAssembly.Assembly.GetName().Name == "MarcosBodyshop");
            if (HasShop) Shop.Register();
            Log.Msg(HasShop ? "Livery is under Paint and body parts are under Lights & Looks at Marco's." : "Marco's Bodyshop is not installed; the car stays plain white.");
        }

        public override void OnLateInitializeMelon()
        {
            if (Installed("DealerSubmenu"))
                try { SellInSubmenu(); }
                catch (Exception e) { Log.Warning("Dealer Submenu did not take the cars: " + e.Message); }
            if (!Installed("ModManagerPlusCore")) return;
            try { Manager.Register(); }
            catch (Exception e) { Log.Warning("No page in ModManagerPlus: " + e.Message); }
        }

        private static bool Installed(string name) => AppDomain.CurrentDomain.GetAssemblies().Any(a => a.GetName().Name == name);

        /// <summary>Dealer Submenu is optional, so its type stays in this method. Without it, ListAtDealer sells the cars.</summary>
        [MethodImpl(MethodImplOptions.NoInlining)]
        private static void SellInSubmenu()
        {
            foreach (string code in CarType.Codes) DealerSubmenu.DealerApi.AddVehicle(code);
            Log.Msg("The AE86 is in Dealer Submenu's menu at Jeremy's.");
        }

        private static bool Drives(KeyHintContext c) => c.Driver && CarType.Is(c.Vehicle);

        public override void OnSceneWasUnloaded(int buildIndex, string sceneName) => Cars.Reset();

        public override void OnUpdate()
        {
            Cars.Update();
            if (GameInput.IsTyping || Singleton<PauseMenu>.InstanceExists && Singleton<PauseMenu>.Instance.IsPaused) return;
            if (Input.GetKeyDown(DriftKey.Value) && Cars.Mine is { } car && car.V.LocalPlayerIsDriver) car.SwitchMode();
        }

        public override void OnFixedUpdate() => Cars.FixedUpdate();

        public override void OnLateUpdate() => Cars.LateUpdate();
    }
}

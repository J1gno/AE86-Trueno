using System;
using System.Linq;
using Chassis.Api;
using Il2CppScheduleOne;
using MelonLoader;
using UnityEngine;

[assembly: MelonInfo(typeof(AE86Trueno.Core), "AE86 Trueno", "1.0.0", "J1gno")]
[assembly: MelonGame("TVGS", "Schedule I")]
[assembly: MelonAdditionalDependencies("Chassis", "S1API")]
[assembly: MelonOptionalDependencies("MarcosBodyshop")]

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
            CarType.Register();
            ChassisApi.TuningChanged += (v, _) => Cars.Refresh(v);
            ChassisApi.AddKeyHint("ae86.drift", "Drift Mode", c => Drives(c) && !Drifts(c), () => DriftKey.Value);
            ChassisApi.AddKeyHint("ae86.casual", "Casual Mode", c => Drives(c) && Drifts(c), () => DriftKey.Value);
            ChassisSteers = MelonPreferences.GetCategory("Chassis")?.GetEntry<bool>("SpeedSteering")?.Value ?? true;

            HasShop = RegisteredMelons.Any(m => m.MelonAssembly.Assembly.GetName().Name == "MarcosBodyshop");
            if (HasShop) Shop.Register();
            Log.Msg(HasShop ? "Livery is under Paint and body parts are under Lights & Looks at Marco's." : "Marco's Bodyshop is not installed; the car stays plain white.");
        }

        private static bool Drives(KeyHintContext c) => c.Driver && c.Vehicle != null && c.Vehicle.VehicleCode == CarType.Code;

        private static bool Drifts(KeyHintContext c) => ChassisApi.InstalledPart(c.Vehicle, CarType.DriftSlot) == CarType.DriftPart;

        public override void OnSceneWasUnloaded(int buildIndex, string sceneName) => Cars.Reset();

        public override void OnUpdate()
        {
            Cars.Update();
            if (GameInput.IsTyping) return;
            if (Input.GetKeyDown(DriftKey.Value) && Cars.Mine is { } car && car.V.LocalPlayerIsDriver)
            {
                if (car.Drift) ChassisApi.RemovePart(car.V, CarType.DriftSlot);
                else ChassisApi.InstallPart(car.V, CarType.DriftPart);
            }
        }

        public override void OnFixedUpdate() => Cars.FixedUpdate();

        public override void OnLateUpdate() => Cars.LateUpdate();
    }
}

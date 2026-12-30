using System;
using System.Collections.Generic;
using System.Linq;
using Chassis.Api;
using HarmonyLib;
using Il2CppScheduleOne.Vehicles;
using MarcosBodyshop.Api;
using UnityEngine;

namespace AE86Trueno
{
    /// <summary>
    /// The AE86's livery and body parts, as sub-lists of the Bodyshop's own Paint and Lights &amp; Looks, only for this car.
    /// Only touch this class when the Bodyshop is installed: its types live there.
    /// </summary>
    internal static class Shop
    {
        private static readonly string[] TrunkParts = { "bodyshop_trunk_1", "bodyshop_trunk_2", "bodyshop_trunk_3" };
        private const string StockText = "Back to stock. Free, no refund.";
        private const string Panda = "242427," + TuningFinish.Classic;

        /// <summary>Takumi's car: white over black, black bonnet, tofu shop lettering on the right door.</summary>
        private static readonly (string Key, string Value)[] Takumi = { ("paint", ""), ("paint2", Panda), (Options.Hood, "black"), (Options.Livery, "on") };

        internal static void Register()
        {
            Trunk();
            Join("paint", _ => new[]
            {
                Look("Livery", "ae86_plain", "Stock", StockText, 0, Door,
                    // A second paint the player bought stays.
                    v => ChassisApi.GetTuning(v, "paint2") == Panda ? new[] { (Options.Livery, ""), (Options.Hood, ""), ("paint2", "") } : new[] { (Options.Livery, ""), (Options.Hood, "") }),
                Look("Livery", "ae86_takumi", "Tofu Shop", "White over black, shop name on the right door.", 0, Door, _ => Takumi),
            });
            Join("looks", _ => new[]
            {
                Part("Bonnet", "ae86_hood_body", "Stock", StockText, 0, Options.Hood, "", Front),
                Part("Bonnet", "ae86_hood_black", "Black", "A black bonnet.", 250, Options.Hood, "black", Front),
                Part("Spoiler", "ae86_spoiler_none", "Stock", StockText, 0, Options.Spoiler, "", Rear),
                Part("Spoiler", "ae86_spoiler_ducktail", "Ducktail", "A small lip on the hatch.", 600, Options.Spoiler, "1", Rear),
                Part("Spoiler", "ae86_spoiler_wing", "Wing", "A wing on two stands.", 1200, Options.Spoiler, "2", Rear),
                Part("Front Lip", "ae86_lip_none", "Stock", StockText, 0, Options.Lip, "", Front),
                Part("Front Lip", "ae86_lip_front", "Splitter", "A splitter under the bumper.", 400, Options.Lip, "1", Front),
            });
        }

        /// <summary>
        /// The Bodyshop offers bigger trunks only on the cars in its own list, so this one goes on it. The load the upgrade
        /// ties to the roof starts out hidden, to keep the car's look; the Bodyshop's own Roof Load switch shows it.
        /// </summary>
        private static void Trunk()
        {
            var stock = AccessTools.Field(typeof(BodyshopApi).Assembly.GetType("MarcosBodyshop.Builtin.Trunk"), "Stock")?.GetValue(null) as Dictionary<string, int>;
            var c = BodyshopApi.Category("trunk");
            if (stock == null || c == null) { Core.Log.Warning("Marco's Bodyshop changed its trunk upgrades; the AE86 goes without them."); return; }
            foreach (string code in CarType.Codes) stock[code] = CarType.TrunkSlots;
            foreach (string id in TrunkParts) if (ChassisApi.TuningPartById(id) is { } p) foreach (string code in CarType.Codes) p.Fits[code] = new PartFit();
            var own = c.Entries;
            c.Entries = v => !CarType.Is(v) ? own(v) : own(v).Select(e =>
            {
                if (!TrunkParts.Contains(e.Id)) return e;
                var fit = e.Apply;
                e.Apply = x =>
                {
                    bool first = ChassisApi.InstalledPart(x, "trunk") == null;
                    string refused = fit(x);
                    if (refused == null && first) ChassisApi.SetTuning(x, "bodyshop.trunkload", "hidden");
                    return refused;
                };
                return e;
            });
        }

        /// <summary>Adds entries to one of the Bodyshop's own categories when an AE86 is in the garage.</summary>
        private static void Join(string id, Func<LandVehicle, IEnumerable<BodyshopEntry>> mine)
        {
            var c = BodyshopApi.Category(id);
            if (c == null) { Core.Log.Warning("Marco's Bodyshop has no category '" + id + "'; the AE86's own parts for it are missing."); return; }
            var own = c.Entries;
            c.Entries = v => CarType.Is(v) ? own(v).Concat(mine(v)) : own(v);
        }

        private static BodyshopEntry Part(string group, string id, string label, string text, int price, string key, string value, Func<LandVehicle, CameraShot?> camera)
            => Look(group, id, label, text, price, camera, _ => new[] { (key, value) });

        private static BodyshopEntry Look(string group, string id, string label, string text, int price, Func<LandVehicle, CameraShot?> camera, Func<LandVehicle, (string Key, string Value)[]> set) => new()
        {
            Id = id, Group = group, Label = label, Text = text, Price = price, Camera = camera,
            Installed = v => set(v).All(k => string.Equals(ChassisApi.GetTuning(v, k.Key) ?? "", k.Value, StringComparison.OrdinalIgnoreCase)),
            Preview = v => { foreach (var k in set(v)) ChassisApi.PreviewTuning(v, k.Key, k.Value); },
            EndPreview = v => { foreach (string k in new[] { "paint", "paint2", Options.Hood, Options.Livery, Options.Spoiler, Options.Lip }) ChassisApi.EndPreview(v, k); },
            Apply = v => set(v).All(k => ChassisApi.SetTuning(v, k.Key, k.Value)) ? null : "The garage could not fit it.",
        };

        // Points from the car's root, which sits 0.63 m above the road. The lettering is on the right.
        private static CameraShot? Door(LandVehicle v) => CameraShot.Around(v, new Vector3(4.2f, 0.45f, 2.2f), new Vector3(0f, 0.05f, 0.1f), 52f);
        private static CameraShot? Front(LandVehicle v) => CameraShot.Around(v, new Vector3(-2.4f, 0.95f, 4.9f), new Vector3(0f, 0f, 1.2f), 50f);
        private static CameraShot? Rear(LandVehicle v) => CameraShot.Around(v, new Vector3(-2.4f, 1.0f, -4.9f), new Vector3(0f, 0.2f, -1.2f), 50f);
    }
}

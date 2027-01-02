using System;
using System.Collections.Generic;
using System.Linq;
using Chassis.Api;
using Il2CppInterop.Runtime.InteropTypes.Arrays;
using Il2CppScheduleOne.Dialogue;
using Il2CppScheduleOne.NPCs.CharacterClasses;
using Il2CppScheduleOne.Vehicles;
using Il2CppScheduleOne.Vehicles.Modification;
using S1API.Vehicles;
using UnityEngine;
using UnityEngine.Localization;
using UnityEngine.Localization.Settings;
using LandVehicle = Il2CppScheduleOne.Vehicles.LandVehicle;
using VehicleColor = Il2CppScheduleOne.Vehicles.VehicleColor;
using Object = UnityEngine.Object;

namespace AE86Trueno
{
    /// <summary>The vehicle type: a Shitbox underneath (same size, four seats), the AE86 on top.</summary>
    internal static class CarType
    {
        internal const string DriftPart = "ae86_drift", DriftSlot = "ae86_mode", DriftKey = "part." + DriftSlot, Fog = "fog", FogBeam = "fog_beam";
        /// <summary>Right-hand drive, as in Japan, and left-hand drive. Two cars to the game, so dealer, saves and co-op know which one it is.</summary>
        private const string Right = "ae86_trueno", Left = "ae86_trueno_left";
        internal static readonly string[] Codes = { Right, Left };
        private static string NameOf(string code) => code == Left ? "AE86 LHD" : "AE86";
        internal static bool Is(LandVehicle v) => v != null && Codes.Contains(v.VehicleCode);
        /// <summary>The mode as this machine shows it, which for a borrowed car is the driver's own choice.</summary>
        internal static bool Drifts(LandVehicle v) => ChassisApi.ShownTuning(v, DriftKey) == DriftPart;
        private const float Price = 18000f;
        /// <summary>The Shitbox's own, which this car inherits.</summary>
        internal const int TrunkSlots = 5;
        /// <summary>Height of the road below the Shitbox's root, from its wheels: -0.221 - 0.0675 - 0.3375.</summary>
        private const float Ground = -0.626f;

        internal static void Register()
        {
            foreach (string code in Codes)
            {
                VehicleRegistry.RegisterType(new VehicleTypeDefinition { Code = code, BaseCode = "shitbox", Name = NameOf(code), Price = Price, TopSpeed = 85f, OnBuild = root => Dress(root, code) });
                ChassisApi.SetPaintTargets(code, v => PaintSlots(v.transform));
            }
            VehicleRegistry.OnTypesRegistered += NameIt;

            ChassisApi.RegisterTuningPart(new TuningPart
            {
                Id = DriftPart, Slot = DriftSlot, Label = "Drift Mode", Stats = new TuningStats { Torque = 1.15f, Steer = 1.45f },
                Fits = Codes.ToDictionary(c => c, _ => new PartFit()),
            });
            Gears.Register();
        }

        private static void Dress(GameObject root, string code)
        {
            var file = code == Left ? CarModel.Left : CarModel.File;
            var v = root.GetComponent<LandVehicle>();
            var lights = root.GetComponent<VehicleLights>();
            var old = root.transform.Find("Shitbox");
            Material paint = v.Color.BodyMeshes[0].Renderer.sharedMaterials[v.Color.BodyMeshes[0].MaterialIndex];
            foreach (var g in root.GetComponentsInChildren<LODGroup>(true)) Object.DestroyImmediate(g);
            foreach (var r in root.GetComponentsInChildren<MeshRenderer>(true)) r.enabled = false;

            var model = new GameObject(CarModel.Root) { layer = root.layer };
            model.transform.SetParent(root.transform, false);
            model.transform.localPosition = new Vector3(0f, Ground, 0f);
            // Chassis takes the first LOD group it finds for the body, and the wheels have their own.
            model.transform.SetAsFirstSibling();
            var node = CarModel.Build(file, model.transform, root.layer, paint);
            EngineSound.Mute(root);

            Wheels(v, node);
            Lamps(lights, node);
            Colliders(root, old);

            v.Storage.StorageEntityName = "Trunk";
            // What lies in the trunk shows while it is open: onto this car's boot floor, which is higher and a little narrower.
            var shelf = old.Find("TrunkGrid");
            shelf.localPosition = new Vector3(0.531f, Ground + 0.69f, 1.80f);
            shelf.localScale = new Vector3(0.85f, 1f, 1f);

            var slots = PaintSlots(root.transform).Where(s => !s.Secondary).ToArray();
            var meshes = new Il2CppReferenceArray<VehicleColor.BodyMesh>(slots.Length);
            for (int i = 0; i < slots.Length; i++) meshes[i] = new VehicleColor.BodyMesh { Renderer = slots[i].Renderer.Cast<MeshRenderer>(), MaterialIndex = slots[i].MaterialIndex };
            // The Bodyshop paints through Chassis. The game's own colour would show whenever that paint comes off, and the
            // Shitbox's is a dull red.
            v.Color.BodyMeshes = Core.HasShop ? new Il2CppReferenceArray<VehicleColor.BodyMesh>(0) : meshes;
            v.Color.DefaultColor = EVehicleColor.White;

            // Rear-wheel drive. Every stock car has a drag of 0.2, which holds even the fastest below 70 on the speedometer;
            // this one is slipperier instead of brutally strong, so it glides and still reaches the speed chime.
            v._driveWheels = v._handbrakeWheels;
            v.motorTorque = new AnimationCurve(new Il2CppStructArray<Keyframe>(new[] { new Keyframe(0f, 280f), new Keyframe(40f, 255f), new Keyframe(85f, 195f), new Keyframe(105f, 0f) }));
            v.maxSteeringAngle = DriftMath.StockLock;
            // The Shitbox has the weakest brakes of all cars (0.6, the Coupe 1.1), and the game fades them below the top speed.
            v.BrakeForceMultiplier = 1.15f;
            v.handBrakeForce = 2000f;
            v.Rb.mass = 1000f;
            v.Rb.drag = 0.12f;
            v.Rb.angularDrag = 0.3f;
            v.centerOfMass.localPosition = new Vector3(0f, -0.30f, 0.02f);

            foreach (var ps in root.GetComponentsInChildren<ParticleSystem>(true))
                if (ps.gameObject.name == "SmokeParticles") ps.transform.position = root.transform.TransformPoint(-0.40f, Ground + 0.32f, -2.32f);

            Lods(model, node);
            // Bare until Car looks up what this one has.
            foreach (var n in node)
                if (n.Key is "spoiler_1" or "spoiler_2" or "lip_1" or "livery" or "bay" or "hood_under" or "hood_black" or "nose_black" or "lid_black_l" or "lid_black_r") n.Value.gameObject.SetActive(false);
            ChassisApi.Register(Profile(code, file, v, model.transform, node));
            Core.Log.Msg(NameOf(code) + " built: " + node.Count + " parts.");
        }

        private static void Wheels(LandVehicle v, Dictionary<string, Transform> node)
        {
            foreach (var w in v.GetComponentsInChildren<Wheel>(true))
            {
                Vector3 at = v.transform.InverseTransformPoint(w.transform.position);
                var mine = node["wheel_" + (at.z > 0f ? "f" : "r") + (at.x < 0f ? "l" : "r")];
                float radius = mine.localPosition.y;
                var wc = w.wheelCollider;
                float scale = w.transform.lossyScale.y;
                wc.radius = radius / scale;
                // The Shitbox's springs carry 1200 kg; softer ones ride over kerbs and expansion joints more calmly.
                var spring = wc.suspensionSpring;
                spring.spring = 40000f; spring.damper = 5000f;
                wc.suspensionSpring = spring;
                // The wheel hangs this far below its mount when the car stands (see Wheel.ApplyDefaultWheelModelPosition).
                float hang = wc.suspensionDistance * (1f - wc.suspensionSpring.targetPosition) * scale;
                w.transform.position = mine.position + v.transform.up * hang;
                w.DriftParticles.transform.position = mine.position - v.transform.up * radius;
                w.wheelModel.localPosition = new Vector3(0f, -hang / scale, 0f);
                mine.SetParent(w.wheelModel, true);
                mine.localPosition = Vector3.zero;
                mine.rotation = v.transform.rotation;
                // The old tyre keeps its collider for the parked car.
                w.staticCollider.transform.localScale = Vector3.Scale(w.staticCollider.transform.localScale, Vector3.one * (radius / 0.3375f));
            }
        }

        private static void Lamps(VehicleLights l, Dictionary<string, Transform> node)
        {
            l.headLightMeshes = Renderers(node, "lamp_head_l", "lamp_head_r");
            l.brakeLightMeshes = Renderers(node, "lamp_brake");
            l.reverseLightMeshes = Renderers(node, "lamp_reverse");
            // Lit lamps keep the game's glowing materials; unlit ones look like the model's own glass.
            l.headLightMat_Off = CarModel.Mat("lens");
            l.brakeLightMat_Off = l.reverseLightMat_Off = CarModel.Mat("atlas");
            for (int i = 0; i < l.headLightSources.Length && i < 2; i++)
            {
                var t = l.headLightSources[i].transform;
                t.SetParent(node[i == 0 ? "lamp_head_l" : "lamp_head_r"], true);
                t.position = Center(l.headLightMeshes[i], out _) + l.transform.forward * 0.05f;
            }
            // One wide, short beam for both fog lamps, without shadows: cheap, and close to the ground nobody can tell.
            var beam = new GameObject(FogBeam) { layer = l.gameObject.layer };
            beam.transform.SetParent(node["lamp_fog"], false);
            beam.transform.position = Center(node["lamp_fog"].GetComponent<MeshRenderer>(), out _) + l.transform.forward * 0.15f;
            beam.transform.rotation = l.transform.rotation * Quaternion.Euler(12f, 0f, 0f);
            var fog = beam.AddComponent<Light>();
            fog.type = LightType.Spot; fog.spotAngle = 130f; fog.innerSpotAngle = 70f; fog.range = 14f; fog.intensity = 4f;
            fog.color = new Color(1f, 0.86f, 0.55f); fog.shadows = LightShadows.None; fog.enabled = false;
            Spread(l.brakeLightSources, l.brakeLightMeshes[0]);
            Spread(l.reverseLightSources, l.reverseLightMeshes[0]);
        }

        /// <summary>Puts the two lights of a lamp pair at the ends of the one mesh that shows both.</summary>
        private static void Spread(Il2CppReferenceArray<Light> lights, MeshRenderer mesh)
        {
            var at = Center(mesh, out var half);
            for (int i = 0; i < lights.Length; i++)
                lights[i].transform.position = at + mesh.transform.TransformVector((i % 2 == 0 ? -0.8f : 0.8f) * half.x, 0f, -half.z - 0.1f);
        }

        /// <summary>The template is inactive, and Renderer.bounds is wrong on inactive objects; the mesh's own bounds are not.</summary>
        private static Vector3 Center(MeshRenderer r, out Vector3 half)
        {
            var b = r.GetComponent<MeshFilter>().sharedMesh.bounds;
            half = b.extents;
            return r.transform.TransformPoint(b.center);
        }

        private static Il2CppReferenceArray<MeshRenderer> Renderers(Dictionary<string, Transform> node, params string[] names)
            => new(names.Select(n => node[n].GetComponent<MeshRenderer>()).ToArray());

        /// <summary>The Shitbox's own colliders, stretched from its 4.0 x 1.77 m to the model's 4.6 x 1.79 m.</summary>
        private static void Colliders(GameObject root, Transform old)
        {
            foreach (string name in new[] { "Main Collider", "Roof Collider" })
            {
                var t = old.Find(name);
                // Turned a quarter about x, so the mesh's own y is the car's length.
                t.localScale = Vector3.Scale(t.localScale, new Vector3(1.01f, 1.15f, 1.02f));
            }
            var box = root.transform.Find("BoundingBox");
            box.localScale = new Vector3(1.80f, 1.48f, 4.66f);
            box.localPosition = new Vector3(0f, Ground + 0.74f, 0f);
        }

        private static void Lods(GameObject model, Dictionary<string, Transform> node)
        {
            // Chassis and the Bodyshop swap and colour wheels through a group of their own on each wheel, like the game's cars have.
            // A wheel is a seventh of the car, so it reaches the same distances at a seventh of the screen height.
            var wheels = new[] { "wheel_", "rim_" };
            foreach (string w in new[] { "fl", "fr", "rl", "rr" })
                Group(node["wheel_" + w].gameObject, node.Where(n => wheels.Any(p => n.Key.StartsWith(p + w))), 1f / 7f);
            Group(model, node.Where(n => !wheels.Any(p => n.Key.StartsWith(p + "f") || n.Key.StartsWith(p + "r"))), 1f);
        }

        private static void Group(GameObject on, IEnumerable<KeyValuePair<string, Transform>> parts, float size)
        {
            var node = parts.ToDictionary(n => n.Key, n => n.Value);
            var levels = new List<Renderer>[] { new(), new(), new() };
            foreach (var n in node)
            {
                var r = n.Value.GetComponent<MeshRenderer>();
                if (r == null) continue;
                int at = n.Key.IndexOf('@');
                if (at >= 0) { levels[n.Key[at + 1] - '0'].Add(r); continue; }
                // A part without a simpler version shows at every distance (lamps, livery); others hand over to theirs.
                levels[0].Add(r);
                // Nobody can read the gauges and the clock, or see the gear lever, the glovebox lid, the cup and small engine parts, from a distance.
                if (n.Key.StartsWith("needle") || n.Key is "clock" or "ignition_key" or "gear_stick" or "glovebox_lid" or "cup" or "water" or "bay_side" or "rod" or "belt" or "belt_ac" or "fan" or "hood_under" || n.Key.StartsWith("pulley")) continue;
                if (!node.ContainsKey(n.Key + "@1")) levels[1].Add(r);
                if (!node.ContainsKey(n.Key + "@2")) levels[2].Add(r);
            }
            var heights = new[] { 0.18f, 0.06f, 0.008f };
            var lods = new Il2CppReferenceArray<LOD>(3);
            for (int i = 0; i < 3; i++) lods[i] = new LOD { screenRelativeTransitionHeight = heights[i] * size, renderers = new Il2CppReferenceArray<Renderer>(levels[i].ToArray()) };
            var group = on.AddComponent<LODGroup>();
            group.SetLODs(lods);
            group.RecalculateBounds();
        }

        private static ChassisProfile Profile(string code, CarFile file, LandVehicle v, Transform model, Dictionary<string, Transform> node)
        {
            var p = new ChassisProfile { Code = code, Frame = CarModel.Root, Lamps = new LampProfile() };
            // Without names Chassis still handles the switch and leaves the lamps to this mod.
            if (!Signals.Own) { p.Lamps.Left.Add("lamp_ind_l"); p.Lamps.Right.Add("lamp_ind_r"); }
            // The model's wheel lies flat in its pivot, so the column is the up axis; Chassis expects forward otherwise.
            // It turns the hands with the wheel up to 90 degrees; past that they let go and the arms cross.
            p.Steering = new SteeringProfile { Path = "steering", Axis = Vector3.up, Ratio = 2.5f, Max = 70f };
            // Only the glass of the side mirrors; cabin and windows are the model's own.
            p.Interior = new InteriorProfile { Lining = false, Glass = null, Parts = { MirrorPlate(-1), MirrorPlate(1) } };
            // A lid that does not move: Chassis tells every player whether it is open, whoever drives, and that is the fog lamps' switch.
            p.Parts.Add(new PartProfile { Name = Fog, Path = "lamp_fog", Angle = 0f, Sign = 1f });
            p.Parts.Add(new PartProfile { Name = Bay.Lid, Path = "hood", Angle = Bay.HoodAngle, Seconds = 1.1f, Sign = -1f });
            // The ignition lock, Chassis's own. The key stands between off and on in the model file and turns clockwise about the lock.
            p.Controls.Add(new ControlProfile
            {
                Name = Ignition.Key, Label = "Ignition", Kind = "toggle", Path = "ignition_lock", Action = Ignition.Key, Source = Ignition.Key,
                Axis = Ignition.Axis, Angle = 0.04f, BoxCenter = Ignition.Axis * 0.02f, BoxSize = Vector3.one * 0.05f,
            });
            // Chassis wants this second switch too. The car has no such button, so it sits on a lamp nobody reaches from inside, and does not move.
            p.Controls.Add(new ControlProfile { Name = Ignition.Auto, Kind = "toggle", Path = "lamp_reverse", Action = Ignition.Auto, Source = Ignition.Auto, Angle = 0f });
            // Chassis's own glovebox: it swings the lid, opens the slots, and saves and shares what is inside.
            p.Controls.Add(new ControlProfile { Name = "glovebox", Label = "Glovebox", Kind = "button", Path = "glovebox_lid", Action = "glovebox", Axis = Vector3.forward, Press = 0.004f });
            for (int i = 0; i < v.Seats.Length; i++)
            {
                var spot = file.Find("seat_" + i);
                if (spot != null) v.Seats[i].transform.position = model.TransformPoint(spot.Pos[0], spot.Pos[1], spot.Pos[2]);
                var seat = ChassisApi.FitSeat(v, i, model, i == 0 ? node["steering"] : null);
                if (spot != null) Fit(seat, new Vector3(spot.Pos[0], spot.Pos[1], spot.Pos[2]), i < 2);
                p.Seats.Add(seat);
            }
            return p;
        }

        /// <summary>An invisible plate Chassis lays its live mirror on. It finds the two by these names, as on the game's own cars.</summary>
        private static KitPart MirrorPlate(int side) => new()
        {
            Kind = "mirror", Name = side < 0 ? "Chassis_SideMirrorL" : "Chassis_SideMirrorR",
            Position = new Vector3(side * SideMirror.X, SideMirror.Y, SideMirror.Z), Rotation = new Vector3(SideMirror.Pitch, side * SideMirror.Yaw, 0f),
            Size = new Vector3(SideMirror.Width, SideMirror.Height, SideMirror.Depth),
        };

        /// <summary>
        /// FitSeat is made for cars whose floor lies lower. Measured in game, the neck sits 0.85 m above the seat point:
        /// the eyes go above it instead of below, and the feet onto this car's floor instead of through it.
        /// </summary>
        private static void Fit(SeatProfile seat, Vector3 at, bool front)
        {
            seat.Eyes = at + new Vector3(0f, 1.0f, 0.05f);
            float legs = front ? 0.78f : 0.52f;
            seat.Feet.Position = at + new Vector3(0.12f, 0.17f, legs);
            seat.Feet.Knee = at + new Vector3(0.18f, 0.75f, legs * 0.55f);
        }

        /// <summary>The slots that take the body colour ("paint") and the second colour ("paint2").</summary>
        private static List<PaintTarget> PaintSlots(Transform car)
        {
            var list = new List<PaintTarget>();
            foreach (var r in car.GetComponentsInChildren<MeshRenderer>(true))
            {
                var n = CarModel.File.Find(r.gameObject.name);
                if (n == null) continue;
                for (int i = 0; i < n.Subs.Count; i++)
                    if (n.Subs[i].Mat is "paint" or "paint2") list.Add(new PaintTarget(r, i, n.Subs[i].Mat == "paint2"));
            }
            return list;
        }

        private static Locale _named;

        /// <summary>
        /// The game reads the name through a getter that native code inlines, so a patch on it can stay silent. An
        /// entry in the game's own text table works everywhere: dealer, map and menus.
        /// </summary>
        private static void NameIt()
        {
            try
            {
                _named = LocalizationSettings.SelectedLocale;
                foreach (var p in Il2CppScheduleOne.DevUtilities.NetworkSingleton<VehicleManager>.Instance.VehiclePrefabs)
                {
                    if (!Is(p)) continue;
                    var donor = Il2CppScheduleOne.DevUtilities.NetworkSingleton<VehicleManager>.Instance.GetVehiclePrefab("shitbox");
                    var table = donor._localizedName.TableReference;
                    var strings = LocalizationSettings.StringDatabase.GetTable(table);
                    if (strings.GetEntry(p.VehicleCode) == null) strings.AddEntry(p.VehicleCode, NameOf(p.VehicleCode));
                    p._localizedName = new LocalizedString { TableReference = table, TableEntryReference = p.VehicleCode };
                }
            }
            catch (Exception e) { Core.Log.Error("The car keeps the Shitbox's name: " + e); }
        }

        /// <summary>Every language has a text table of its own, so the name goes into the new one when the player changes it.</summary>
        internal static void KeepName() { if (LocalizationSettings.SelectedLocale != _named) NameIt(); }

        /// <summary>Puts both cars on Jeremy's list. True once they are there.</summary>
        internal static bool ListAtDealer()
        {
            var talk = Object.FindObjectOfType<DialogueHandler_VehicleSalesman>(true);
            if (talk == null || talk.Salesman == null) return false;
            foreach (string code in Codes)
            {
                bool there = false;
                foreach (var l in talk.Salesman.Listings) there |= l.vehicleCode == code;
                if (!there) talk.Salesman.Listings.Add(new Jeremy.DealershipListing { vehicleCode = code });
            }
            Core.Log.Msg("Jeremy sells the AE86 now.");
            return true;
        }
    }
}

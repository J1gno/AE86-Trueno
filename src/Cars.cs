using System;
using System.Collections.Generic;
using Chassis.Api;
using Il2CppScheduleOne;
using Il2CppScheduleOne.DevUtilities;
using Il2CppScheduleOne.GameTime;
using Il2CppScheduleOne.Vehicles;
using UnityEngine;
using Object = UnityEngine.Object;

namespace AE86Trueno
{
    /// <summary>One AE86 in the world: pop-ups, bonnet, indicators, engine note, drift mode and options.</summary>
    internal sealed class Car
    {
        private const float HatchAngle = 62f;
        internal readonly LandVehicle V;
        private readonly Dictionary<string, MeshRenderer> _meshes;
        private readonly Transform _popL, _popR, _speedo, _revs, _hatch;
        private readonly Quaternion _restL, _restR, _restNeedle, _restHatch;
        private float _speed, _rpm, _open;
        private readonly VehicleLights _lights;
        private readonly EngineSound _engine;
        private readonly Signals _signals;
        private float _up;
        private readonly float _rate;
        private float _slip, _slipRate, _grip = 1f;
        private bool _loose, _previewed, _drives, _wasLit, _fog, _press;
        private float _hand;
        private readonly MeshRenderer _fogLamp;
        private readonly Light _fogBeam;
        private string _shown;
        private readonly Cup _cup;
        private readonly Bay _bay;
        private readonly Ignition _key;

        internal Car(LandVehicle v)
        {
            V = v;
            var model = v.transform.Find(CarModel.Root);
            _meshes = Options.Meshes(v);
            _rate = v.steerRate;
            _popL = model.Find("popup_l"); _popR = model.Find("popup_r");
            _restL = _popL.localRotation; _restR = _popR.localRotation;
            _speedo = model.Find("needle_speed"); _revs = model.Find("needle_rpm");
            _restNeedle = _speedo.localRotation;
            _hatch = model.Find("hatch"); _restHatch = _hatch.localRotation;
            _lights = v.GetComponent<VehicleLights>();
            _up = _lights.HeadlightsOn ? 1f : 0f;
            _wasLit = _lights.HeadlightsOn;
            _fogLamp = _meshes["lamp_fog"];
            _fogBeam = _fogLamp.transform.Find(CarType.FogBeam).GetComponent<Light>();
            Pose();
            Refresh();
            _engine = new EngineSound(v);
            _cup = new Cup(model);
            _bay = new Bay(v, model);
            _key = new Ignition(v, model);
            if (Signals.Own) _signals = new Signals(model, v);
        }

        internal void Tidy() => _key.Tidy();

        internal void Signal(int side) => _signals?.Set(side);

        internal bool Drift => CarType.Drifts(V);

        /// <summary>Chassis lets only the owner change a car. Whoever borrows it chooses for as long as they drive, on their own machine, which is the one that simulates it.</summary>
        internal void SwitchMode()
        {
            bool drift = !Drift;
            if (!ChassisApi.IsMine(V)) ChassisApi.PreviewTuning(V, CarType.DriftKey, drift ? CarType.DriftPart : "");
            else if (drift) ChassisApi.InstallPart(V, CarType.DriftPart);
            else ChassisApi.RemovePart(V, CarType.DriftSlot);
        }

        internal void Refresh() { _shown = Options.Shown(V); Options.Apply(_meshes, V); }

        internal void Update()
        {
            _bay.Update(_engine.Rpm);
            _key.Update();
            _engine.Update(_key.On);
            // One look after the preview ended too, to take it back.
            bool preview = ChassisApi.IsPreviewing(V);
            if ((preview || _previewed) && Options.Shown(V) != _shown) Refresh();
            _previewed = preview;
            _signals?.Update(V.LocalPlayerIsInVehicle);
            // After you get out they still fall back to zero.
            if (V.LocalPlayerIsInVehicle || _speed > 0.1f || _rpm > 0.1f) Needles();
            Hatch();
            Steer();
            _press = V.LocalPlayerIsDriver && V.State.IsActive && GameInput.GetButtonDown(GameInput.ButtonCode.VehicleToggleLights);
            float to = _lights.HeadlightsOn ? 1f : 0f;
            if (_up == to) return;
            _up = Mathf.MoveTowards(_up, to, Time.deltaTime / 0.55f);
            Pose();
        }

        /// <summary>
        /// The headlight key goes round: headlights, fog lamps too, all off. The game has flipped the headlights by now, so
        /// this counts from what was on last frame and puts them right before anything is drawn.
        /// </summary>
        internal void LateUpdate()
        {
            _cup.LateUpdate();
            if (_press)
            {
                _press = false;
                var (head, fog) = Lamps.Next(_wasLit, _fog);
                if (_lights.HeadlightsOn != head) { _lights.HeadlightsOn = head; _lights.UpdateVisuals(); }
                SetFog(fog);
            }
            bool lit = _lights.HeadlightsOn;
            // Everyone else follows the synced switch; only the driver's machine has it without a detour.
            if (!V.LocalPlayerIsDriver) _fog = ChassisApi.PartOpen(V, CarType.Fog);
            else if (!lit && _fog) SetFog(false);
            _wasLit = lit;
            bool on = lit && _fog;
            if (_fogBeam.enabled == on) return;
            _fogBeam.enabled = on;
            _fogLamp.sharedMaterial = on ? _lights.headlightMat_On : CarModel.Mat("lens");
        }

        /// <summary>The needles follow the speed the game displays and the revs you hear, a little lazily like real ones.</summary>
        private void Needles()
        {
            float ease = 1f - Mathf.Exp(-12f * Time.deltaTime);
            _speed = Mathf.Lerp(_speed, Gauges.Speed(Mathf.Abs(V.Speed_Kmh) * LandVehicle.SPEED_DISPLAY_MULTIPLIER), ease);
            _rpm = Mathf.Lerp(_rpm, Gauges.Revs(_engine.Rpm), ease);
            _speedo.localRotation = _restNeedle * Quaternion.AngleAxis(_speed, Vector3.up);
            _revs.localRotation = _restNeedle * Quaternion.AngleAxis(_rpm, Vector3.up);
        }

        /// <summary>Follows the lid of the Shitbox underneath: the game opens it, with its sound, for whoever looks inside and at police searches.</summary>
        private void Hatch()
        {
            var lid = V.Trunk;
            float to = lid != null && lid.IsOpen ? 1f : 0f;
            if (_open == to) return;
            _open = Mathf.MoveTowards(_open, to, Time.deltaTime / 0.7f);
            _hatch.localRotation = _restHatch * Quaternion.Euler(HatchAngle * Mathf.SmoothStep(0f, 1f, _open), 0f, 0f);
        }

        private void SetFog(bool on)
        {
            if (_fog == on) return;
            _fog = on;
            ChassisApi.SetPart(V, CarType.Fog, on);
        }

        /// <summary>The model file holds the pop-ups raised, the way they were modelled; folded turns them down into the nose.</summary>
        private void Pose()
        {
            var fold = Quaternion.Euler(Core.FoldAngle * (1f - Mathf.SmoothStep(0f, 1f, _up)), 0f, 0f);
            _popL.localRotation = _restL * fold;
            _popR.localRotation = _restR * fold;
        }

        /// <summary>
        /// The game steers toward a largest angle at a fixed rate; both follow the speed here, through the game's own
        /// override. The stock cars are slow enough to do without.
        /// </summary>
        private void Steer()
        {
            if (V.LocalPlayerIsDriver != _drives)
            {
                _drives = V.LocalPlayerIsDriver;
                _slip = _slipRate = 0f; _grip = 1f;
                if (!_drives) { V.ResetMaxSteerAngle(); V.steerRate = _rate; ChassisApi.EndPreview(V, CarType.DriftKey); }
            }
            if (!_drives) return;
            float kmh = Mathf.Abs(V.Speed_Kmh);
            float most = DriftMath.Lock(kmh, V.maxSteeringAngle, Drift ? _slip : 0f, GameInput.MotionAxis.x);
            V.OverrideMaxSteerAngle(most / (Core.ChassisSteers ? DriftMath.ChassisShare(kmh, V.TopSpeed) : 1f));
            V.steerRate = DriftMath.Rate(most);
        }

        /// <summary>Only the driver's machine simulates the car, so only there the tyres change and slides are steadied.</summary>
        internal void FixedUpdate()
        {
            _cup.FixedUpdate(V);
            // Chassis reads the stock car the first time a part changes it, a frame after the mode does. The part's wider steering shows
            // that it has; a handbrake loosened before then would pass for the stock one until the game restarts.
            bool drives = V.LocalPlayerIsDriver, drift = drives && Drift && V.maxSteeringAngle > DriftMath.StockLock + 1f, lever = V.HandbrakeApplied;
            Vector3 go = V.transform.InverseTransformDirection(V.Rb.velocity);
            float kmh = go.magnitude * 3.6f, slip = kmh > 5f && go.z > 0f ? DriftMath.Slip(go.x, go.z) : 0f;
            float steer = Mathf.Clamp(V.CurrentSteerAngle / DriftMath.Lock(kmh, V.maxSteeringAngle, drift ? slip : 0f, V.CurrentSteerAngle), -1f, 1f);
            // The slide is only pushed along by an engine that pulls.
            float throttle = drift && !Gears.Pulls(V) ? 0f : V.currentThrottle;
            // Pulling the handbrake in drift mode asks for a slide just like the throttle does.
            float gas = drift && lever ? 1f : throttle;
            if (drift || _loose)
            {
                if (V.handBrakeForce != DriftMath.DriftHandbrake) _hand = V.handBrakeForce;
                V.handBrakeForce = drift ? DriftMath.DriftHandbrake : _hand;
                _loose = drift;
                // Eased, because a key throttle is all or nothing and the tyres would let go with a jerk.
                _grip = Mathf.MoveTowards(_grip, drift ? DriftMath.RearGrip(gas, steer, lever) : 1f, 1.5f * Time.fixedDeltaTime);
                foreach (var w in V.Wheels)
                {
                    if (w.IsSteerWheel) continue;
                    // Writes the game's grip for rain, handbrake and tuning first; drift mode only scales it.
                    w.ApplyFriction();
                    if (!drift) continue;
                    var side = w.wheelCollider.sidewaysFriction;
                    side.stiffness *= _grip;
                    w.wheelCollider.sidewaysFriction = side;
                }
            }
            if (!drives) return;

            _slipRate = Mathf.Lerp(_slipRate, (slip - _slip) / Time.fixedDeltaTime, 0.2f);
            _slip = slip;
            // In casual mode the handbrake may turn the car around, and in the air there is nothing to steer against.
            if (lever && !drift || !V._driveWheels[0].IsWheelGrounded()) return;
            float turn = DriftMath.Hold(drift, slip, _slipRate, steer, gas, kmh);
            if (turn != 0f) V.Rb.AddRelativeTorque(new Vector3(0f, turn, 0f), ForceMode.Acceleration);
            if (drift) V.Rb.AddForce(V.Rb.velocity.normalized * DriftMath.Carry(slip, throttle, kmh), ForceMode.Acceleration);
        }
    }

    internal static class Cars
    {
        private static readonly List<Car> _all = new();
        private static readonly HashSet<int> _broken = new();
        private static float _nextScan;
        private static bool _listed;

        internal static void Reset() { _all.Clear(); _broken.Clear(); _listed = false; }

        internal static void Signal(LandVehicle v, int side) => _all.Find(c => c.V == v)?.Signal(side);

        internal static Car Mine => _all.Find(c => c.V != null && c.V.LocalPlayerIsInVehicle);

        internal static LandVehicle ById(int net) => _all.Find(c => c.V != null && c.V.ObjectId == net)?.V;

        internal static void Refresh(LandVehicle v) => _all.Find(c => c.V == v)?.Refresh();

        internal static void Update()
        {
            if (Time.time >= _nextScan) { _nextScan = Time.time + 0.5f; Scan(); }
            foreach (var c in _all) if (c.V != null) c.Update();
            if (_all.Count > 0 && NetworkSingleton<TimeManager>.InstanceExists) CarModel.SetClock(NetworkSingleton<TimeManager>.Instance.CurrentTime);
            var mine = Mine;
            Hud.Show(mine);
            Cabin.Chime(mine != null && !Clips.Paused && Core.ChimeOn.Value && Mathf.Abs(mine.V.Speed_Kmh) * LandVehicle.SPEED_DISPLAY_MULTIPLIER >= 105f);
        }

        internal static void LateUpdate()
        {
            foreach (var c in _all) if (c.V != null) c.LateUpdate();
        }

        internal static void FixedUpdate()
        {
            foreach (var c in _all) if (c.V != null) c.FixedUpdate();
        }

        private static void Scan()
        {
            if (!NetworkSingleton<VehicleManager>.InstanceExists) return;
            CarType.KeepName();
            if (!_listed) _listed = CarType.ListAtDealer();
            _all.RemoveAll(c => c.V == null);
            foreach (var v in NetworkSingleton<VehicleManager>.Instance.AllVehicles)
            {
                if (!CarType.Is(v) || _all.Exists(c => c.V == v) || _broken.Contains(v.GetInstanceID())) continue;
                try { _all.Add(new Car(v)); }
                catch (Exception e) { Core.Log.Error("An AE86 could not be set up: " + e); _broken.Add(v.GetInstanceID()); }
            }
            foreach (var c in _all) c.Tidy();
        }
    }
}

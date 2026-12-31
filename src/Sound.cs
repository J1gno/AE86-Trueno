using System;
using System.Collections.Generic;
using Il2CppInterop.Runtime.InteropTypes.Arrays;
using Il2CppScheduleOne.Audio;
using Il2CppScheduleOne.Core.Audio;
using Il2CppScheduleOne.DevUtilities;
using Il2CppScheduleOne.Vehicles;
using Il2CppScheduleOne.Vehicles.Sound;
using UnityEngine;

namespace AE86Trueno
{
    internal static class Clips
    {
        private static readonly Dictionary<string, AudioClip> _clips = new();

        /// <summary>An embedded .pcm file (16 bit, mono, 22050 Hz) as a clip, made once.</summary>
        internal static AudioClip Get(string name)
        {
            if (_clips.TryGetValue(name, out var clip) && clip != null) return clip;
            using var s = CarModel.Resource(name + ".pcm");
            var raw = new byte[s.Length];
            s.Read(raw, 0, raw.Length);
            var data = new Il2CppStructArray<float>(raw.Length / 2);
            for (int i = 0; i < data.Length; i++) data[i] = BitConverter.ToInt16(raw, i * 2) / 32768f;
            return _clips[name] = Make(name, data);
        }

        internal static AudioClip Silence() => _clips.TryGetValue("", out var c) && c != null ? c : _clips[""] = Make("silence", new Il2CppStructArray<float>(2205));

        private static AudioClip Make(string name, Il2CppStructArray<float> data)
        {
            var clip = AudioClip.Create("ae86_" + name, data.Length, 1, 22050, false);
            clip.SetData(data, 0);
            clip.hideFlags = HideFlags.DontUnloadUnusedAsset;
            return clip;
        }

        internal static float Volume => Singleton<AudioManager>.Instance.GetVolume(EAudioType.FX);
        /// <summary>The pause menu stops time only when you play alone; in co-op the cars drive on behind it.</summary>
        internal static bool Paused => Time.timeScale <= 0f;
    }

    /// <summary>
    /// The engine note. The game's own idle and drive loops keep running with a silent clip: their volume says whether
    /// the engine is on (also when Chassis switches the ignition). The game plays the starter, with this car's clip.
    /// </summary>
    internal sealed class EngineSound
    {
        private readonly LandVehicle _v;
        private readonly AudioSourceController _on;
        private readonly AudioSource _starter;
        private AudioSource[] _loops;
        private AudioSource _stop;
        private readonly VehicleSound _sound;
        private float _rpm, _load, _lastKmh, _gain, _in, _alone, _at = -1f;
        private bool _running, _cranked;
        private int _gear;

        /// <summary>For the template: every car cloned from it starts out with these clips.</summary>
        internal static void Mute(GameObject root)
        {
            var s = root.GetComponentInChildren<VehicleSound>(true);
            s.EngineIdleSource.GetComponent<AudioSource>().clip = Clips.Silence();
            s.EngineLoopSource.GetComponent<AudioSource>().clip = Clips.Silence();
            s.EngineStartSource.GetComponent<AudioSource>().clip = Clips.Get("start");
        }

        /// <summary>What the engine turns now, 0 when it is off.</summary>
        internal float Rpm => _rpm;

        internal EngineSound(LandVehicle v)
        {
            _v = v;
            var sound = v.GetComponentInChildren<VehicleSound>(true);
            _sound = sound;
            _on = sound.EngineIdleSource;
            _starter = sound.EngineStartSource.GetComponent<AudioSource>();
        }

        /// <summary>With the key <paramref name="on"/> the engine idles without a driver too.</summary>
        internal void Update(bool on)
        {
            bool paused = Clips.Paused;
            float own = _on.VolumeMultiplier;
            if (!paused)
            {
                // The game cranks for whoever gets in, and by mistake for the other players when the driver gets out. Neither
                // has anything to start on an engine that runs already.
                float at = _starter.isPlaying ? _starter.time : -1f;
                if (at >= 0f && (_at < 0f || at < _at) && (_in > 0.5f || !_v.IsOccupied)) { _starter.Stop(); at = -1f; }
                // Only who sits in the car can turn the key; a car that is found running, after loading or joining, does not start again.
                if (on && !_cranked && own <= 0.01f && _v.IsOccupied) { _sound.EngineStartSource.VolumeMultiplier = _sound.EngineVolumeMultiplier; _sound.EngineStartSource.Play(); at = 0f; }
                _at = at;
            }
            _cranked = on;
            _alone = Mathf.MoveTowards(_alone, on ? _sound.EngineVolumeMultiplier : 0f, Time.deltaTime * 2f);
            float gain = Mathf.Max(own, _alone);
            if (!paused)
            {
                // The volume only falls when the engine goes off.
                if (gain > _gain) _running = true;
                else if (_running && gain < _gain) { _running = false; if (_loops != null) _stop.PlayOneShot(_stop.clip, Gearbox.Stop * Clips.Volume); }
                _gain = gain;
            }
            if (gain <= 0.01f || paused)
            {
                if (_rpm > 0f) foreach (var s in _loops) s.Stop();
                _rpm = 0f;
                if (!paused) _in = 0f;
                return;
            }
            if (_loops == null) Make();

            // The dashboard's speed, not the physics one, so revs and speedometer belong together.
            float kmh = Mathf.Abs(_v.Speed_Kmh) * LandVehicle.SPEED_DISPLAY_MULTIPLIER, load, shown = kmh;
            if (_v.LocalPlayerIsDriver)
            {
                bool braking = Mathf.Abs(_v.Speed_Kmh) > 4f && _v.currentThrottle * _v.Speed_Kmh < 0f;
                load = braking ? 0f : Mathf.Abs(_v.currentThrottle);
                // Spinning rear wheels make the revs flare in a drift; only the driver's machine knows them.
                var wheel = _v._driveWheels[0].wheelCollider;
                float spin = Mathf.Abs(wheel.rpm) * wheel.radius * wheel.transform.lossyScale.y * 2f * Mathf.PI * 0.06f * LandVehicle.SPEED_DISPLAY_MULTIPLIER;
                if (!_v.HandbrakeApplied) kmh = Mathf.Clamp(spin, kmh, kmh + 40f);
            }
            else load = Mathf.Clamp01((kmh - _lastKmh) / Mathf.Max(Time.deltaTime, 0.001f) / 12f);
            _lastKmh = kmh;

            _load = Mathf.MoveTowards(_load, load, Time.deltaTime * 5f);
            _gear = Gearbox.Shift(_gear, kmh, _load);
            float to = Gearbox.Target(_gear, kmh, _load);
            // With gears of its own the car sounds like the one that is in, and still flares with the wheels.
            if (Gears.Driven(_v)) to = Mathf.Min(Gearbox.Limit, Gears.Rpm(_v) * (Gears.Neutral(_v) ? 1f : Mathf.Clamp(kmh / Mathf.Max(shown, 5f), 1f, 1.6f)));
            _rpm = _rpm <= 0f ? Gearbox.Idle : Mathf.MoveTowards(_rpm, to, Time.deltaTime * 9000f);

            // The starter clip cranks, catches and settles by itself; the loops take over from it, at once on throttle.
            bool cranking = _starter.isPlaying && _starter.time < 1.6f && _load < 0.1f;
            _in = cranking ? 0f : Mathf.MoveTowards(_in, 1f, Time.deltaTime * (_load < 0.1f && _starter.isPlaying ? 0.7f : 3f));

            float level = _in * gain * Clips.Volume * Gearbox.Loudness(_rpm, _load);
            for (int i = 0; i < _loops.Length; i++)
            {
                float share = Gearbox.Share(i, _rpm);
                var s = _loops[i];
                if (share <= 0.01f) { if (s.isPlaying) s.Stop(); continue; }
                s.volume = level * share;
                s.pitch = _rpm / Gearbox.Loops[i];
                if (!s.isPlaying) s.Play();
            }
        }

        private void Make()
        {
            _loops = Array.ConvertAll(Gearbox.Loops, rpm => Source("engine_" + rpm, true));
            _stop = Source("stop", false);
        }

        /// <summary>A source that is heard as far as the game's own engine sound.</summary>
        private AudioSource Source(string clip, bool loop)
        {
            var donor = _on.GetComponent<AudioSource>();
            var go = new GameObject("AE86 " + clip);
            go.transform.SetParent(donor.transform, false);
            var s = go.AddComponent<AudioSource>();
            s.clip = Clips.Get(clip);
            s.loop = loop;
            s.playOnAwake = false;
            s.dopplerLevel = 0f;
            s.spatialBlend = donor.spatialBlend;
            s.rolloffMode = donor.rolloffMode;
            s.minDistance = donor.minDistance;
            s.maxDistance = donor.maxDistance;
            s.outputAudioMixerGroup = donor.outputAudioMixerGroup;
            if (donor.rolloffMode == AudioRolloffMode.Custom) s.SetCustomCurve(AudioSourceCurveType.CustomRolloff, donor.GetCustomCurve(AudioSourceCurveType.CustomRolloff));
            return s;
        }
    }

    /// <summary>Sounds inside the cabin, for whoever sits in the car: the speed warning and the indicator relay.</summary>
    internal static class Cabin
    {
        // One source each: stopping the chime also cuts whatever else its source plays.
        private static AudioSource _chime, _relay;

        internal static void Chime(bool on)
        {
            if (!on) { if (_chime != null && _chime.isPlaying) _chime.Stop(); return; }
            if (_chime == null) { _chime = Source("chime"); _chime.clip = Clips.Get("chime"); _chime.loop = true; }
            _chime.volume = Gearbox.Chime * Clips.Volume;
            if (!_chime.isPlaying) _chime.Play();
        }

        internal static void Click(bool lit)
        {
            if (_relay == null) _relay = Source("relay");
            _relay.volume = Gearbox.Relay * Clips.Volume;
            _relay.PlayOneShot(Clips.Get(lit ? "tick" : "tock"));
        }

        private static AudioSource Source(string name)
        {
            var s = new GameObject("AE86 " + name).AddComponent<AudioSource>();
            s.playOnAwake = false;
            s.spatialBlend = 0f;
            return s;
        }
    }
}

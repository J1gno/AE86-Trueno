using System;

namespace AE86Trueno
{
    /// <summary>The revs the engine would turn: the AE86's own five gears, shifted by speed and throttle. Sound only, for
    /// a car no player drives and a Chassis without gears; otherwise see Gears. No Unity types.</summary>
    internal static class Gearbox
    {
        internal const float Idle = 1050f, Limit = 7700f;
        /// <summary>The speeds of the recorded loops, assets/engine_*.pcm.</summary>
        internal static readonly int[] Loops = { 1050, 2000, 3500, 5200, 7200 };
        internal static readonly float[] Ratios = { 3.587f, 2.022f, 1.384f, 1f, 0.861f };
        private const float Final = 4.3f, Tyre = 1.85f;

        internal static float Rpm(int gear, float kmh) => kmh / 3.6f / Tyre * 60f * Ratios[gear] * Final;

        /// <summary>Easy driving shifts early, full throttle runs out every gear. The gap between up and down keeps it from hunting.</summary>
        internal static int Shift(int gear, float kmh, float load)
        {
            if (gear < Ratios.Length - 1 && Rpm(gear, kmh) > 4200f + 3200f * load) return gear + 1;
            if (gear > 0 && Rpm(gear, kmh) < 1700f + 1900f * load) return gear - 1;
            return gear;
        }

        /// <summary>What the engine turns: the wheels' share, or more while the clutch slips when pulling away.</summary>
        internal static float Target(int gear, float kmh, float load)
            => Math.Clamp(Math.Max(Rpm(gear, kmh), Idle + 2100f * load), Idle, Limit);

        // The game plays its own engines at 0.05 to 0.1. This one stands out a bit, by 7 dB idling and 9 dB flat out, as the recordings
        // get louder with the revs by themselves. The rest is set to sit with it.
        internal const float Chime = 0.19f, Relay = 0.5f, Stop = 0.24f;
        internal static float Loudness(float rpm, float load) => 0.18f + 0.06f * load + 0.075f * rpm / Limit;

        /// <summary>How loud loop <paramref name="i"/> is at these revs: two neighbours cross over, everything else is silent.</summary>
        internal static float Share(int i, float rpm)
        {
            float at = Loops[i];
            if (rpm <= at) { if (i == 0) return 1f; float low = Loops[i - 1]; return rpm <= low ? 0f : MathF.Sin((rpm - low) / (at - low) * MathF.PI / 2f); }
            if (i == Loops.Length - 1) return 1f;
            float high = Loops[i + 1];
            return rpm >= high ? 0f : MathF.Cos((rpm - at) / (high - at) * MathF.PI / 2f);
        }
    }
}

using System;

namespace AE86Trueno
{
    /// <summary>How far the needles turn from zero, in degrees: the dials drawn by tools/cabin.py. No Unity types.</summary>
    internal static class Gauges
    {
        internal const float SpeedSweep = 230f, SpeedLast = 180f, RevsSweep = 210f, RevsLast = 8000f;

        internal static float Speed(float kmh) => SpeedSweep * Math.Clamp(kmh / SpeedLast, 0f, 1.02f);
        internal static float Revs(float rpm) => RevsSweep * Math.Clamp(rpm / RevsLast, 0f, 1.02f);
    }
}

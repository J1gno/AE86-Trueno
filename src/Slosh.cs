using System;

namespace AE86Trueno
{
    /// <summary>
    /// How the water in the cup leans: a weight on a spring, pulled by what the car does and swinging on a while after.
    /// X and Z are how steep its surface is, in metres up per metre right and forward. No Unity types.
    /// </summary>
    internal sealed class Slosh
    {
        /// <summary>Steepest surface. Any more and it would run over the rim, and Bunta said not to spill a drop.</summary>
        internal const float Most = 0.23f;
        // Swings twice a second and calms down in about a second and a half. Real water in a cup is faster, too fast to follow.
        private const float Swing = 2f * MathF.PI * 2f, Calm = 0.17f, Tick = 0.01f;

        internal float X { get; private set; }
        internal float Z { get; private set; }
        private float _vx, _vz, _left;

        /// <summary>The car's acceleration in m/s2; the water piles up on the other side.</summary>
        internal void Step(float ax, float az, float dt)
        {
            float g = MathF.Sqrt(ax * ax + az * az) / 9.81f;
            // Follows gentle driving truly and hard driving less and less, so that there is always room left to swing.
            float lean = -1f / 9.81f / (1f + g / 0.22f);
            // Fixed steps, because a spring over one long frame would blow up; a hitch is cut short.
            for (_left = MathF.Min(_left + dt, 0.1f); _left >= Tick; _left -= Tick)
            {
                _vx += (Swing * Swing * (ax * lean - X) - 2f * Calm * Swing * _vx) * Tick;
                _vz += (Swing * Swing * (az * lean - Z) - 2f * Calm * Swing * _vz) * Tick;
                X += _vx * Tick; Z += _vz * Tick;
                float steep = MathF.Sqrt(X * X + Z * Z);
                if (steep <= Most) continue;
                X *= Most / steep; Z *= Most / steep;
                _vx *= 0.5f; _vz *= 0.5f;
            }
        }
    }
}

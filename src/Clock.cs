namespace AE86Trueno
{
    /// <summary>The clock in the dash: four digits of seven bars each and a colon, built by tools/prepare.py. No Unity types.</summary>
    internal static class Clock
    {
        /// <summary>Where the lit and the dark colour lie across the texture.</summary>
        internal const float Lit = 480f / 1024f, Dark = 608f / 1024f;
        private const int Corners = 6;

        /// <summary>The bars of 0 to 9 and blank: bit 0 is the top one, then clockwise, bit 6 the middle.</summary>
        private static readonly int[] Bars = { 0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07, 0x7F, 0x6F, 0 };

        /// <summary>The game counts 1632 for 4:32 in the afternoon; 10 is blank.</summary>
        internal static int[] Digits(int time)
        {
            int h = time / 100 % 12, m = time % 100;
            if (h == 0) h = 12;
            return new[] { h > 9 ? 1 : 10, h % 10, m / 10, m % 10 };
        }

        internal static float[] Uvs(CarFile.Node n, int time)
        {
            var show = Digits(time);
            var uv = (float[])n.Uvs.Clone();
            for (int i = 0; i < uv.Length / 2; i++)
            {
                int bar = i / Corners;
                uv[i * 2] = bar >= 28 || (Bars[show[bar / 7]] >> bar % 7 & 1) == 1 ? Lit : Dark;
            }
            return uv;
        }
    }
}

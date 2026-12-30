namespace AE86Trueno
{
    /// <summary>
    /// Where the model's two mirror faces are: metres in the model's space, right side, the left is the same mirrored. Chassis puts
    /// its live glass there. The faces lie 1 cm inside their frames, so the frame trims the glass to its rounded shape.
    /// No Unity types, so tests can compare it with the model.
    /// </summary>
    internal static class SideMirror
    {
        internal const float X = 0.925f, Y = 0.978f, Z = 0.433f;
        /// <summary>Degrees the face looks up and in towards the cabin.</summary>
        internal const float Pitch = -1f, Yaw = 23.2f;
        /// <summary>Chassis draws the glass 8 mm smaller than the plate on every side and 1 mm behind the plate's back.</summary>
        internal const float Width = 0.166f + 0.016f, Height = 0.096f + 0.016f, Depth = 0.004f;
    }
}

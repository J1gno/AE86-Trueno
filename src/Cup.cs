using Il2CppScheduleOne.DevUtilities;
using Il2CppScheduleOne.FX;
using Il2CppScheduleOne.Vehicles;
using MelonLoader;
using UnityEngine;
using UnityEngine.Rendering;

namespace AE86Trueno
{
    /// <summary>
    /// The cup of water on the dash, drawn by the liquid shader of the game's beakers. The game's own component for it only
    /// makes waves on a level surface, so this sets the shader itself: one wave much wider than the cup is a leaning surface.
    /// </summary>
    internal sealed class Cup
    {
        /// <summary>How full, from the middle of the cup's inside, and how thin the brighter layer on top is, in metres.</summary>
        internal const float Level = 0.0498f, Skin = 0.0012f;
        /// <summary>The shader takes the colours a little too dark; this makes up for it.</summary>
        private const float Lift = 1.1f;
        private const float Wave = 10f;

        private static readonly int Center = Shader.PropertyToID("_Center"), Rot = Shader.PropertyToID("_Rot"), LevelPos = Shader.PropertyToID("_LevelPos"),
            FoamMaxPos = Shader.PropertyToID("_FoamMaxPos"), Turbulence = Shader.PropertyToID("_Turbulence"), LightColor = Shader.PropertyToID("_LightColor");
        private static bool _warned;

        private readonly MeshRenderer _shown;
        private readonly Transform _water;
        private readonly Material _mat;
        private readonly float _height;
        private readonly Slosh _slosh = new();
        private Vector3 _speed, _pull;

        internal Cup(Transform model)
        {
            _water = model.Find("water");
            _shown = _water.GetComponent<MeshRenderer>();
            var size = _water.GetComponent<MeshFilter>().sharedMesh.bounds.size;
            _height = size.y;
            var game = Resources.Load<Material>("Materials/LiquidVolumeDefaultNoFlask");
            if (game == null)
            {
                _shown.enabled = false;
                if (!_warned) MelonLogger.Warning("The game's liquid shader is missing, so the cup stays empty.");
                _warned = true;
                return;
            }
            // Where the water is belongs to the material, so every car needs its own.
            _mat = new Material(game) { name = "ae86_water", renderQueue = (int)RenderQueue.Transparent - 1 };
            _mat.EnableKeyword("LIQUID_VOLUME_CYLINDER");
            _mat.EnableKeyword("LIQUID_VOLUME_NON_AABB");
            _mat.SetVector("_Size", new Vector4(size.x, size.y, size.z, size.x / 2f));
            _mat.SetVector("_FlaskThickness", Vector4.one);
            _mat.SetFloat("_UpperLimit", 1f); _mat.SetFloat("_LowerLimit", -1f);
            // Both colours cover once per ray step, however deep the water is. Together they have to hide the empty cup below the
            // surface; the depth shows in the colour instead, which _DeepAtten darkens on the way down.
            _mat.SetColor("_Color1", new Color(0.79f, 0.88f, 0.92f, 0.24f));
            _mat.SetColor("_Color2", new Color(0.79f, 0.88f, 0.92f, 0.24f));
            _mat.SetColor("_FoamColor", new Color(0.80f, 0.92f, 0.98f, 0.10f));
            _mat.SetColor("_EmissionColor", Color.black);
            _mat.SetVector("_LightDir", Vector3.up);
            _mat.SetFloat("_Muddy", 0f); _mat.SetFloat("_DeepAtten", 0.8f); _mat.SetFloat("_SparklingIntensity", 0f);
            _mat.SetFloat("_LiquidRaySteps", 5f); _mat.SetFloat("_FoamRaySteps", 3f);
            _mat.SetFloat("_FoamDensity", 0.5f); _mat.SetFloat("_FoamWeight", 10f); _mat.SetFloat("_FoamTurbulence", 1f);
            _mat.SetFloat("_TurbulenceSpeed", 0f);
            _shown.sharedMaterial = _mat;
            _shown.shadowCastingMode = ShadowCastingMode.Off;
        }

        internal void FixedUpdate(LandVehicle v)
        {
            if (_mat == null) return;
            var now = v.Velocity;
            // A crash or a teleport is no reason to spill.
            _pull = Vector3.Lerp(_pull, Vector3.ClampMagnitude((now - _speed) / Time.fixedDeltaTime, 20f), 0.2f);
            _speed = now;
        }

        /// <summary>
        /// After the car has moved for this frame, or the water would trail behind its cup. Also while the cup is out of sight:
        /// isVisible tells about the last frame, so the first one with the cup back in view would show it empty.
        /// </summary>
        internal void LateUpdate()
        {
            if (_mat == null) return;
            _slosh.Step(_pull.x, _pull.z, Time.deltaTime);
            var lean = _water.InverseTransformDirection(new Vector3(_slosh.X, 0f, _slosh.Z));
            float level = _water.TransformPoint(0f, Level, 0f).y;
            _mat.SetVector(Center, _water.position);
            _mat.SetMatrix(Rot, Matrix4x4.TRS(Vector3.zero, _water.rotation, Vector3.one).inverse);
            _mat.SetFloat(LevelPos, level);
            _mat.SetFloat(FoamMaxPos, level + Skin);
            // The shader lifts the surface by sin(z * x + w * z) * y * height / 20.
            float steep = new Vector2(lean.x, lean.z).magnitude;
            var way = steep > 1e-4f ? new Vector2(lean.x, lean.z) / steep : Vector2.zero;
            _mat.SetVector(Turbulence, new Vector4(0f, steep / Wave * 20f / _height, way.x * Wave, way.y * Wave));
            // The shader knows no lamps, so without this the water would glow at night.
            var sun = Singleton<EnvironmentFX>.Instance?.SunLight;
            var light = RenderSettings.ambientSkyColor.linear;
            if (sun != null && sun.isActiveAndEnabled) light += sun.color.linear * (sun.intensity * 0.4f);
            light = light.gamma;
            _mat.SetColor(LightColor, new Color(Lift * Mathf.Min(light.r, 1f), Lift * Mathf.Min(light.g, 1f), Lift * Mathf.Min(light.b, 1f)).gamma);
        }
    }
}

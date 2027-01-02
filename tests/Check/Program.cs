// Run from the project folder: dotnet run --project tests/Check
using System;
using System.IO;
using System.Linq;
using AE86Trueno;

int failed = 0;
void Ok(bool ok, string what) { if (!ok) failed++; Console.WriteLine((ok ? "ok    " : "FAIL  ") + what); }

Ok(DriftMath.RearGrip(1f, 1f, false) < DriftMath.RearGrip(0f, 1f, false) && DriftMath.RearGrip(1f, 0f, false) == DriftMath.RearGrip(0f, 0f, false), "throttle loosens the rear, but only while steering");
Ok(DriftMath.RearGrip(9f, 1f, false) >= 0.44f, "rear grip has a floor");
Ok(DriftMath.Lock(0f, 32f, 0f, 1f) == 32f && DriftMath.Lock(60f, 32f, 0f, 1f) < 8f, "full lock to park, a little at speed");
Ok(DriftMath.Lock(60f, 46f, 30f, 1f) > 30f && DriftMath.Lock(60f, 46f, 30f, -1f) < 12f, "only steering against the slide gets the big angle");
Ok(DriftMath.Hold(true, 3f, 0f, 0f, 1f, 60f) == 0f && DriftMath.Hold(true, 40f, 0f, 0f, 1f, 5f) == 0f, "no help when straight or slow");
Ok(MathF.Abs(DriftMath.Hold(true, 170f, 900f, 0f, 1f, 60f)) <= DriftMath.MaxAssist, "help is limited");

// How the car drives, in the simulator.
string cs = File.ReadAllText("src/CarType.cs");
var car0 = CarFile.Read(File.OpenRead("assets/ae86.bin"));
Ok(Sim.Curve.All(k => cs.Contains($"new Keyframe({k.At}f, {k.Torque}f)")) && cs.Contains("drag = 0.12f"), "the simulator has the car's own torque and drag");
(float Seconds, float Metres, float Top) Run(float torque, float gearing, float mass)
{
    var c = new Sim { Torque = torque, Gearing = gearing, Mass = 1000f * mass }; float at = 0f, m = 0f;
    while (c.Time < 90f) { c.Step(1f, 0f); if (at == 0f && c.Shown >= 105f) { at = c.Time; m = c.Metres; } }
    return (at, m, c.Shown);
}
var stock = Run(1f, 1f, 1f); var full = Run(1.35f * 1.15f, 1.3f, 0.8f);
Console.WriteLine($"stock: chime after {stock.Seconds:F1} s and {stock.Metres:F0} m, top {stock.Top:F0}; every upgrade: {full.Seconds:F1} s, {full.Metres:F0} m, top {full.Top:F0}");
Ok(stock.Seconds is > 0f and < 14f && stock.Metres < 220f, "the stock car reaches the chime on a normal road");
Ok(stock.Top is > 110f and < 130f && full.Top > stock.Top + 20f && full.Top < 172f && full.Seconds > 3f, "upgrades are worth it and stay sane");
// Each performance upgrade alone, with the factors Chassis and the Bodyshop give it.
float before = stock.Seconds;
foreach (float torque in new[] { 1.10f, 1.20f, 1.35f }) { var r = Run(torque, 1f, 1f); Ok(r.Seconds < before && r.Top > stock.Top, $"engine x{torque:F2}: chime after {r.Seconds:F1} s, top {r.Top:F0}"); before = r.Seconds; }
{ var r = Run(1.15f, 1f, 1f); Ok(r.Seconds < stock.Seconds && r.Top > stock.Top, $"turbo: chime after {r.Seconds:F1} s, top {r.Top:F0}"); }
before = stock.Top;
foreach (float gearing in new[] { 1.1f, 1.2f, 1.3f }) { var r = Run(1f, gearing, 1f); Ok(r.Top > before, $"transmission x{gearing:F1}: chime after {r.Seconds:F1} s, top {r.Top:F0}"); before = r.Top; }
before = stock.Seconds;
foreach (float mass in new[] { 0.9f, 0.8f }) { var r = Run(1f, 1f, mass); Ok(r.Seconds < before, $"weight x{mass:F1}: chime after {r.Seconds:F1} s, top {r.Top:F0}"); before = r.Seconds; }
foreach (float steer in new[] { 1.15f, 1.3f }) Ok(DriftMath.Lock(60f, 32f * steer, 0f, 1f) > DriftMath.Lock(60f, 32f, 0f, 1f) * (steer - 0.02f), $"steering x{steer:F2} turns tighter at speed too");
Ok(!car0.Nodes.Any(n => new[] { "engine", "turbo", "gearbox", "carbon", "skirts", "nitro", "caliper", "band", "disc", "wheel_trim" }.Any(n.Name.StartsWith)), "no upgrade changes the look of the car");
foreach (float kmh in new[] { 25f, 45f, 65f })
{
    var c = new Sim { V = kmh / 3.6f }; float over = 0f, slide = 0f, settled = 0f;
    for (int i = 0; i < 100; i++) { c.Step(0.4f, 1f); over = MathF.Max(over, c.Yaw); slide = MathF.Max(slide, MathF.Abs(c.Slip)); }
    settled = c.Yaw; float g = c.Yaw * c.V / 9.81f; int back = 0;
    while (back < 100 && MathF.Abs(c.Yaw) > 0.05f) { c.Step(0.4f, 0f); back++; }
    Console.WriteLine($"casual {kmh} km/h: {g:F2} g, slide {slide:F1} deg, overshoot {over / settled - 1f:P0}, straight again after {back * 0.02f:F2} s");
    Ok(slide < 12f && over < settled * 1.25f && back < 50, $"casual at {kmh} km/h turns in and out without a wobble");
}
// The stock car, and one with every upgrade the way a player really has it.
foreach (var (what, torque, gearing, mass, steering, brakes) in new[] { ("stock", 1f, 1f, 1f, 1f, 1f), ("tuned", 1.35f, 1.3f, 0.9f, 1.3f, 1.6f) })
    foreach (float kmh in new[] { 30f, 40f, 50f, 70f })
        foreach (bool pull in new[] { true, false })
        {
            var c = new Sim { V = kmh / 3.6f, Drift = true, Full = 32f * 1.45f * steering, Torque = torque * 1.15f, Gearing = gearing, Mass = 1000f * mass, Brakes = brakes };
            float begun = 0f;
            for (int i = 0; i < 100; i++) { c.Step(1f, 1f, pull && i < 20); if (begun == 0f && -c.Slip > 15f) begun = c.Time; }
            float lo = 99f, hi = 0f, most = 0f, slow = 999f;
            for (int i = 0; i < 150; i++) { c.Step(1f, 0.0f + (i % 50 < 25 ? 1f : 0f)); lo = MathF.Min(lo, -c.Slip); hi = MathF.Max(hi, -c.Slip); slow = MathF.Min(slow, c.V * 3.6f); }
            for (int i = 0; i < 60; i++) { c.Step(0.5f, -c.Slip > 6f ? -1f : 0f); most = MathF.Max(most, c.Slip); }
            Console.WriteLine($"drift {what} {kmh} km/h{(pull ? " handbrake" : "")}: slides after {begun:F2} s, angle {lo:F0} to {hi:F0} deg, slowest {slow:F0} km/h, after {most:F0} the other way, {c.Slip:F0} at the end");
            // The stock engine is too weak to keep a slide going after a handbrake pull this slow; it only has to stay tame.
            Ok(begun is > 0f and < 1f && lo > 8f && (slow > 18f || what == "stock" && pull && kmh < 35f) && hi < 55f, $"{what}: starts and holds a drift from {kmh} km/h{(pull ? " with the handbrake" : "")}");
            Ok(most < 14f && MathF.Abs(c.Slip) < 8f, "and comes out of it straight");
        }
{ var c = new Sim { V = 14f, Drift = true, Full = 46f }; for (int i = 0; i < 300; i++) c.Step(0f, 1f, true); Console.WriteLine($"handbrake alone in drift mode, from 50 km/h: {c.V * 3.6f:F0} km/h after 6 s"); Ok(c.V < 3f, "the handbrake alone stops a drifting car"); }
Ok(DriftMath.Hold(false, 0f, 0f, 1f, 1f, 60f) == 0f, "casual mode never starts a slide");

// Brakes: the game's factor for the Shitbox was 0.6; the Coupe, the best stock car, has 1.1 and a top speed of 60.
float brake = 1.15f, before100 = Sim.Stop(100f, 0.6f, 85f), last = Sim.Stop(100f, brake, 85f);
Console.WriteLine($"stops from 100 on the display: before {before100:F0} m, now {last:F0} m, Coupe {Sim.Stop(100f, 1.1f, 60f):F0} m");
Ok(cs.Contains("BrakeForceMultiplier = 1.15f") && cs.Contains("handBrakeForce = 2000f") && last < before100 * 0.6f, "brakes far better than before");
foreach (float factor in new[] { 1.2f, 1.4f, 1.6f }) { float m = Sim.Stop(100f, brake * factor, 85f); Ok(m < last, $"brake upgrade x{factor:F1}: {m:F0} m"); last = m; }

var key = (Head: false, Fog: false);
var seen = new System.Collections.Generic.List<(bool, bool)>();
for (int i = 0; i < 4; i++) seen.Add(key = Lamps.Next(key.Head, key.Fog));
Ok(seen.SequenceEqual(new[] { (true, false), (true, true), (false, false), (true, false) }), "headlight key: headlights, fog lamps too, off, and round again");

Ok(!Lamps.Blinks(0f) && !Lamps.Blinks(0.1f) && Lamps.Blinks(0.2f) && !Lamps.Blinks(0.6f) && Lamps.Blinks(0.9f), "the indicators wait for the relay, then flash");

// The clock shows the game's time.
string Shows(int t) => string.Concat(Clock.Digits(t).Select(i => i == 10 ? " " : i.ToString()));
Ok(Shows(1632) == " 432" && Shows(0) == "1200" && Shows(1205) == "1205" && Shows(2359) == "1159" && Shows(700) == " 700", "the clock reads like the game's own");
Ok(cs.Contains("StorageEntityName = \"Trunk\""), "the trunk is called Trunk");

foreach (float load in new[] { 0f, 0.5f, 1f })
{
    int gear = 0, shifts = 0; float top = 0f;
    for (float kmh = 0f; kmh <= 161f; kmh += 0.25f)
    {
        int next = Gearbox.Shift(gear, kmh, load);
        if (next != gear) { shifts++; Ok(next == gear + 1 && Gearbox.Shift(next, kmh, load) == next, $"load {load}: gear {gear + 1} to {next + 1} at {kmh} km/h and stays there"); }
        gear = next; top = MathF.Max(top, Gearbox.Target(gear, kmh, load));
    }
    Ok(shifts == gear && top <= Gearbox.Limit, $"load {load}: never hunts between gears, {top:F0} rpm at most");
}
Ok(Gearbox.Target(0, 0f, 0f) == Gearbox.Idle, "stands at idle");
for (float rpm = Gearbox.Idle; rpm <= 7700f; rpm += 50f)
{
    float power = 0f; for (int i = 0; i < Gearbox.Loops.Length; i++) power += Gearbox.Share(i, rpm) * Gearbox.Share(i, rpm);
    if (MathF.Abs(power - 1f) > 0.001f) Ok(false, $"engine loops leave a hole at {rpm} rpm");
}
foreach (string n in Gearbox.Loops.Select(l => "engine_" + l).Concat(new[] { "start", "stop", "chime", "tick", "tock" }))
{
    var b = File.Exists($"assets/{n}.pcm") ? File.ReadAllBytes($"assets/{n}.pcm") : Array.Empty<byte>();
    Ok(b.Length > 1000 && b.Length % 2 == 0, $"has the sound {n}");
    if (!n.StartsWith("engine_") && n != "chime" || b.Length == 0) continue;
    int At(int i) => BitConverter.ToInt16(b, i * 2);
    int most = 0; for (int i = 1; i < b.Length / 2; i++) most = Math.Max(most, Math.Abs(At(i) - At(i - 1)));
    Ok(Math.Abs(At(0) - At(b.Length / 2 - 1)) <= most, $"{n} loops without a click");
}

var car = CarFile.Read(File.OpenRead(args.Length > 0 ? args[0] : "assets/ae86.bin"));
foreach (string n in new[] { "body", "popup_l", "popup_r", "lamp_head_l", "lamp_head_r", "lamp_brake", "lamp_reverse", "lamp_ind_l", "lamp_ind_r", "lamp_fog",
    "wheel_fl", "wheel_fr", "wheel_rl", "wheel_rr", "steering", "livery", "hood_black", "hood_paint", "spoiler_1", "spoiler_2", "lip_1", "lid_black_l", "lid_paint_r", "seat_0", "seat_3", "gear_stick", "glovebox_lid", "cup", "water" })
    Ok(car.Find(n) != null, "has " + n);
Ok(car.Nodes.All(n => n.Subs.All(s => s.Tris.Length % 3 == 0 && s.Tris.All(i => i >= 0 && i < n.Verts.Length / 3))), "every triangle points at real vertices");
Ok(car.Nodes.All(n => n.Verts.All(float.IsFinite) && n.Normals.All(float.IsFinite)), "no broken numbers");
Ok(car.Nodes.All(n => n.Subs.All(s => car.Mats.Any(m => m.Name == s.Mat))), "every material exists");
Ok(car.Mats.All(m => m.Texture == "" || car.Textures.ContainsKey(m.Texture)), "every texture exists");
foreach (string p in new[] { "popup_l", "popup_r" })
    Ok(car.Nodes.Any(n => n.Name.StartsWith("lamp_head") && n.Parent >= 0 && car.Nodes[n.Parent].Name == p), p + " carries its lamp");
Ok(car.Find("wheel_fl")?.Pos[0] < 0 && car.Find("wheel_fr")?.Pos[0] > 0 && car.Find("wheel_fl")?.Pos[2] > car.Find("wheel_rl")?.Pos[2], "left is left and front is front");
foreach (string w in new[] { "fl", "fr", "rl", "rr" })
{
    int at = car.Nodes.IndexOf(car.Find("wheel_" + w));
    Ok(car.Find("rim_" + w)?.Parent == at, "wheel " + w + " carries its rim");
}
var text = car.Find("livery").Verts; Ok(text.Where((_, i) => i % 3 == 0).Min() > 0.6f, "lettering on the right door only");
var rimAt = car.Find("steering").Verts; float Size(int a) => rimAt.Where((_, i) => i % 3 == a).Max() - rimAt.Where((_, i) => i % 3 == a).Min();
Ok(MathF.Abs(Size(0) - Size(2)) < 0.01f && Size(1) < Size(0) * 0.7f && cs.Contains("Path = \"steering\", Axis = Vector3.up"), "the steering wheel turns about its column");
var white = car.Mats.First(m => m.Name == "paint"); var second = car.Mats.First(m => m.Name == "paint2");
Ok(white.R > 0.9f && second.R == white.R && second.B == white.B, "a new car is white all over");
foreach (string p in new[] { "livery", "hood", "bay", "lip_1", "hatch", "clock", "popup_l", "popup_r" })
    Ok(car.Find(p)?.Parent == -1, p + " sits directly under the car, where the mod looks for it");
foreach (string l in new[] { "lamp_head_l", "lamp_head_r", "lamp_brake", "lamp_reverse", "lamp_ind_l", "lamp_ind_r", "lamp_fog" })
    Ok(car.Find(l)?.Subs.Count == 1, l + " has the one material the game swaps");
foreach (string m in new[] { "lens", "atlas", "rim", "paint", "paint2", "bonnet", "glass" }) Ok(car.Mats.Any(x => x.Name == m), "has material " + m);
Ok(System.Text.RegularExpressions.Regex.Match(File.ReadAllText("tools/prepare.py"), @"FOLD = (\d+)").Groups[1].Value
    == System.Text.RegularExpressions.Regex.Match(File.ReadAllText("src/Core.cs"), @"FoldAngle = (\d+)").Groups[1].Value, "model and mod fold the pop-ups by the same angle");
// The bonnet and what is under it.
{
    string bayCs = File.ReadAllText("src/Bay.cs"); float opens = float.Parse(System.Text.RegularExpressions.Regex.Match(bayCs, @"HoodAngle = (\d+)f").Groups[1].Value);
    Ok(System.Text.RegularExpressions.Regex.Match(File.ReadAllText("tools/prepare.py"), @"OPEN = (\d+)").Groups[1].Value == opens.ToString("F0"), "model and mod open the bonnet by the same angle");
    foreach (var (part, on) in new[] { ("hood_black", "hood"), ("hood_paint", "hood"), ("hood_under", "hood"), ("hood_hook", "hood"), ("rod", "bay"), ("bay_side", "bay"), ("motor", "bay"), ("belt", "motor"), ("belt_ac", "motor"), ("pulley_ac", "motor"), ("fan", "motor"), ("pulley_crank", "motor"), ("pulley_alt", "motor") })
        Ok(car.Find(part) is { } n && n.Parent >= 0 && car.Nodes[n.Parent].Name == on && n.Rot[3] == 1f, part + " hangs on the " + on);
    System.Numerics.Vector3 At(string n) => new(car.Find(n).Pos[0], car.Find(n).Pos[1], car.Find(n).Pos[2]);
    var up = System.Numerics.Quaternion.CreateFromAxisAngle(System.Numerics.Vector3.UnitX, -opens * MathF.PI / 180f);
    var tip = At("hood") + System.Numerics.Vector3.Transform(At("hood_hook"), up); float rodLong = car.Find("rod").Verts.Where((_, i) => i % 3 == 0).Max();
    Ok(MathF.Abs((tip - At("rod")).Length() - rodLong) < 0.003f, $"the {rodLong * 100:F0} cm prop rod reaches the open bonnet at {tip.Y:F2} m");
    var lid = car.Find("hood_paint"); float front = Enumerable.Range(0, lid.Verts.Length / 3).Max(i => System.Numerics.Vector3.Transform(new(lid.Verts[i * 3], lid.Verts[i * 3 + 1], lid.Verts[i * 3 + 2]), up).Y) + At("hood").Y;
    Ok(front is > 1.6f and < 2.1f, $"the open bonnet stands {front:F2} m high");
    // Closed, nothing pokes through: every point of the bay lies below the bonnet's skin above it.
    var skin = car.Find("hood_paint"); var hinge = At("hood"); float worst = 9f; string who = "";
    foreach (string part in new[] { "bay", "bay_side", "motor", "fan", "rod", "belt", "belt_ac", "pulley_alt" })
    {
        var n = car.Find(part); var at = At(part); for (int p = n.Parent; p >= 0; p = car.Nodes[p].Parent) at += new System.Numerics.Vector3(car.Nodes[p].Pos[0], car.Nodes[p].Pos[1], car.Nodes[p].Pos[2]);
        for (int i = 0; i < n.Verts.Length; i += 3)
        {
            float x = n.Verts[i] + at.X - hinge.X, y = n.Verts[i + 1] + at.Y - hinge.Y, z = n.Verts[i + 2] + at.Z - hinge.Z;
            foreach (var sub in skin.Subs)
                for (int t = 0; t < sub.Tris.Length; t += 3)
                {
                    int a = sub.Tris[t] * 3, b = sub.Tris[t + 1] * 3, c = sub.Tris[t + 2] * 3; float[] s = skin.Verts;
                    float d = (s[b + 2] - s[c + 2]) * (s[a] - s[c]) + (s[c] - s[b]) * (s[a + 2] - s[c + 2]); if (MathF.Abs(d) < 1e-9f) continue;
                    float u = ((s[b + 2] - s[c + 2]) * (x - s[c]) + (s[c] - s[b]) * (z - s[c + 2])) / d, w = ((s[c + 2] - s[a + 2]) * (x - s[c]) + (s[a] - s[c]) * (z - s[c + 2])) / d;
                    if (u < 0f || w < 0f || u + w > 1f) continue;
                    float gap = u * s[a + 1] + w * s[b + 1] + (1f - u - w) * s[c + 1] - y; if (gap < worst) { worst = gap; who = part; }
                }
        }
    }
    Ok(worst > 0f, $"nothing under the closed bonnet pokes through it; the closest, on the {who}, is {worst * 1000f:F0} mm below");
    int Tris(string n) => car.Find(n).Subs.Sum(s => s.Tris.Length / 3);
    int bay = new[] { "bay", "bay_side", "motor", "belt", "belt_ac", "fan", "pulley_crank", "pulley_alt", "pulley_ac", "rod", "hood_under" }.Sum(Tris);
    Ok(bay < 60000 && Tris("bay@2") + Tris("motor@2") < 3000, bay + " triangles under the open bonnet, none while it is closed");
}
string dials = File.ReadAllText("tools/cabin.py");
Ok(dials.Contains($"sweep={Gauges.SpeedSweep:F0}, last={Gauges.SpeedLast:F0})") && dials.Contains($"sweep={Gauges.RevsSweep:F0}, last={Gauges.RevsLast / 1000f:F0})"), "needles and dials use the same scale");
Ok(Gauges.Speed(0f) == 0f && Gauges.Speed(90f) == 115f && Gauges.Revs(4000f) == 105f && Gauges.Speed(500f) < 240f, "needles point at the right numbers");
foreach (string n in new[] { "needle_speed", "needle_rpm" }) Ok(car.Find(n)?.Parent == -1 && car.Find(n).Rot.SequenceEqual(car.Find("needle_speed").Rot), n + " is there and lies on the dial");
// Where a needle's tip points from the hub after turning about its own up, as Unity does it: +x is the driver's right, +y up the dial.
System.Numerics.Vector3 Tip(string n, float degrees)
{
    var node = car.Find(n); var q = new System.Numerics.Quaternion(node.Rot[0], node.Rot[1], node.Rot[2], node.Rot[3]);
    var turn = System.Numerics.Quaternion.CreateFromAxisAngle(System.Numerics.Vector3.UnitY, degrees * MathF.PI / 180f);
    var tip = Enumerable.Range(0, node.Verts.Length / 3).Select(i => new System.Numerics.Vector3(node.Verts[i * 3], 0f, node.Verts[i * 3 + 2])).OrderByDescending(v => v.Length()).First();
    return System.Numerics.Vector3.Normalize(System.Numerics.Vector3.Transform(tip, q * turn));
}
foreach (var (n, mid, end) in new[] { ("needle_speed", Gauges.Speed(90f), Gauges.Speed(180f)), ("needle_rpm", Gauges.Revs(4000f), Gauges.Revs(8000f)) })
    Ok(Tip(n, 0f) is { X: < -0.8f, Y: < -0.3f } && Tip(n, mid) is { Y: > 0.9f } && Tip(n, end) is { X: > 0.9f }, n + " sweeps clockwise for the driver, from lower left over the top to the right");
Ok(car.Mats.Where(m => m.Emission > 0f && m.Texture != "").Select(m => m.Name).OrderBy(n => n).SequenceEqual(new[] { "clock", "gauges" }), "only the gauges and the clock glow through their picture");
foreach (string p in new[] { "spoiler_1", "spoiler_2" }) Ok(car.Nodes[car.Find(p).Parent].Name == "hatch", p + " opens with the trunk");
Ok(car.Find("hatch").Pos[2] < -1f && car.Find("hatch").Verts.Where((_, i) => i % 3 == 2).Max() < 0.03f, "the hatch hangs on its front edge");
var gate = car.Find("hatch"); var swing = new System.Numerics.Quaternion(gate.Rot[0], gate.Rot[1], gate.Rot[2], gate.Rot[3])
    * System.Numerics.Quaternion.CreateFromAxisAngle(System.Numerics.Vector3.UnitX, float.Parse(System.Text.RegularExpressions.Regex.Match(File.ReadAllText("src/Cars.cs"), @"HatchAngle = (\d+)f").Groups[1].Value) * MathF.PI / 180f);
var open = Enumerable.Range(0, gate.Verts.Length / 3).Select(i => System.Numerics.Vector3.Transform(new(gate.Verts[i * 3], gate.Verts[i * 3 + 1], gate.Verts[i * 3 + 2]), swing)).ToArray();
Ok(open.Max(v => v.Y) > 0.6f && open.Min(v => v.Y) > -0.15f, $"the open hatch stands {gate.Pos[1] + open.Max(v => v.Y):F1} m high and clears the car");
var digits = car.Find("clock");
Ok(digits.Verts.Length == 30 * 6 * 3 && Clock.Uvs(digits, 1632).Zip(digits.Uvs, (a, b) => MathF.Abs(a - b)).Max() < 1e-5f, "the mod lights the same bars as the model for 4:32");
int Bars(int t) => Clock.Uvs(digits, t).Where((_, i) => i % 12 == 0).Count(u => u == Clock.Lit) - 2;
Ok(Bars(1200) == 2 + 5 + 6 + 6 && Bars(1111) == 8 && Bars(888) == 21 && Bars(1632) == 4 + 5 + 5, "every clock digit lights its own bars");
float Span(float[] v, int a) => v.Where((_, i) => i % 3 == a).Max() - v.Where((_, i) => i % 3 == a).Min();
Ok(Span(digits.Verts, 0) > 0.15f && Span(digits.Verts, 1) > 0.027f, $"the clock's digits are {Span(digits.Verts, 1) * 1000:F0} mm high");

// The lever Chassis moves: upright on the tunnel, its foot below the boot's top, left of the driver.
var stick = car.Find("gear_stick"); float knob = stick.Verts.Where((_, i) => i % 3 == 1).Max();
Ok(stick.Parent == -1 && stick.Rot[3] == 1f && stick.Subs.Count == 1 && MathF.Abs(stick.Pos[0]) < 0.01f && car.Find("seat_0").Pos[0] > 0.3f, "the gear lever stands in the middle, on the driver's left");
Ok(stick.Verts.Where((_, i) => i % 3 == 1).Min() is > -0.02f and < 0.01f && knob is > 0.15f and < 0.25f && stick.Pos[1] < 0.384f * 1.1f, $"it turns about its foot inside the boot, the knob {knob * 100:F0} cm above");
Ok(File.ReadAllText("src/Gears.cs").Contains("Path = \"gear_stick\""), "and the mod names it to Chassis");

// The ignition key: a part of its own in both cabins, on the right of the column, standing out of the lock along the axis it turns about.
{
    string ign = File.ReadAllText("src/Ignition.cs"); var a = System.Text.RegularExpressions.Regex.Match(ign, @"Axis = new Vector3\((-?[\d.]+)f, (-?[\d.]+)f, (-?[\d.]+)f\)");
    var axis = System.Numerics.Vector3.Normalize(new(float.Parse(a.Groups[1].Value), float.Parse(a.Groups[2].Value), float.Parse(a.Groups[3].Value)));
    foreach (var cabinFile in new[] { car0, CarFile.Read(File.OpenRead("assets/ae86_left.bin"), car0) })
    {
        var key_ = cabinFile.Find("ignition_key"); var wheel = cabinFile.Find("steering"); float along = -9f, off = 0f;
        for (int i = 0; i < key_.Verts.Length; i += 3) { var p = new System.Numerics.Vector3(key_.Verts[i], key_.Verts[i + 1], key_.Verts[i + 2]); float d = System.Numerics.Vector3.Dot(p, axis); along = MathF.Max(along, d); off = MathF.Max(off, (p - axis * d).Length()); }
        Ok(key_.Parent == -1 && cabinFile.Find("ignition_lock").Pos.SequenceEqual(key_.Pos) && key_.Pos[0] - wheel.Pos[0] is > 0.1f and < 0.17f && along is > 0.04f and < 0.06f && off < 0.02f, $"the key is {(key_.Pos[0] - wheel.Pos[0]) * 100:F0} cm right of the wheel's middle and turns in the lock without wobbling");
    }
}

// The cup of water on the dash: left of the clock, the water inside it, and it swings without running over.
var cup = car.Find("cup"); var water = car.Find("water");
float Top(CarFile.Node n) => n.Pos[1] + n.Verts.Where((_, i) => i % 3 == 1).Max(); float Low(CarFile.Node n) => n.Pos[1] + n.Verts.Where((_, i) => i % 3 == 1).Min();
float Wide(CarFile.Node n) => n.Verts.Where((_, i) => i % 3 == 0).Max();
Ok(cup.Pos[0] + Wide(cup) < digits.Pos[0] + digits.Verts.Where((_, i) => i % 3 == 0).Min() - 0.02f && cup.Pos[2] == water.Pos[2] && cup.Pos[0] == water.Pos[0], "the cup stands clear of the clock");
Ok(Top(water) < Top(cup) && Low(water) > Low(cup) && Wide(water) < Wide(cup) && MathF.Abs(Top(water) - water.Pos[1] - (water.Pos[1] - Low(water))) < 1e-4f, $"the water fits the {(Top(cup) - Low(cup)) * 100:F0} cm cup and turns about its middle");
string cupCs = File.ReadAllText("src/Cup.cs"); float level = float.Parse(System.Text.RegularExpressions.Regex.Match(cupCs, @"Level = ([\d.]+)f").Groups[1].Value);
// The paper hides the near part of the surface from the driver, whose eyes are 1 m above the seat point.
{ var eye = car.Find("seat_0").Pos; float away = MathF.Sqrt(MathF.Pow(eye[0] - cup.Pos[0], 2) + MathF.Pow(eye[2] + 0.05f - cup.Pos[2], 2)), inView = 1f - (Top(cup) - water.Pos[1] - level) * away / (eye[1] + 1f - Top(cup)) / (2f * Wide(water));
  Ok(inView > 0.5f, $"the driver sees {inView * 100:F0}% of the water over the rim"); }
float Set(string what) => float.Parse(System.Text.RegularExpressions.Regex.Match(cupCs, what).Groups[1].Value);
float through = MathF.Pow((1f - Set(@"_Color1"", new Color\([^)]*, ([\d.]+)f\)")) * (1f - Set(@"_Color2"", new Color\([^)]*, ([\d.]+)f\)")), Set(@"_LiquidRaySteps"", (\d+)f"));
Ok(through < 0.1f, $"only {through * 100:F0}% of the empty cup shows through the water");
Ok(water.Pos[1] + level + Slosh.Most * Wide(water) < Top(cup), $"at its steepest it stays {(Top(cup) - water.Pos[1] - level - Slosh.Most * Wide(water)) * 1000:F0} mm under the rim");
{
    var s = new Slosh(); float most = 0f, back = 0f;
    for (int i = 0; i < 300; i++) { s.Step(0f, -6f, 1f / 60f); most = MathF.Max(most, s.Z); }
    float held = s.Z;
    for (int i = 0; i < 300; i++) { s.Step(0f, 0f, 1f / 60f); back = MathF.Min(back, s.Z); }
    Console.WriteLine($"water: braking leans it {MathF.Atan(held) * 57.3f:F0} deg, first swing {MathF.Atan(most) * 57.3f:F0}, back to {MathF.Atan(back) * 57.3f:F0} after");
    Ok(held > 0.15f && most > held * 1.2f && back < -0.08f && MathF.Abs(s.Z) < 0.005f && s.X == 0f, "braking throws the water forward, it swings back and comes to rest");
    s.Step(8f, 0f, 0.1f); Ok(s.X < 0f, "speeding off to the right leaves it on the left");
    var r = new Random(1); bool sane = true;
    foreach (float dt in new[] { 0.004f, 0.016f, 0.05f, 2f })
        for (int i = 0; i < 2000; i++) { s.Step(r.NextSingle() * 60f - 30f, r.NextSingle() * 60f - 30f, dt); sane &= s.X * s.X + s.Z * s.Z <= Slosh.Most * Slosh.Most * 1.001f; }
    Ok(sane, "no crash and no hitch spills a drop");
}

// Loudness beside the game's own cars, measured from its files: 0.022 idling and 0.035 flat out in the Shitbox.
float Rms(string n) { var b = File.ReadAllBytes($"assets/{n}.pcm"); double sum = 0; for (int i = 0; i < b.Length; i += 2) { double v = BitConverter.ToInt16(b, i) / 32768.0; sum += v * v; } return (float)Math.Sqrt(sum / (b.Length / 2)); }
float idling = Rms("engine_1050") * Gearbox.Loudness(Gearbox.Idle, 0f), flat = Rms("engine_7200") * Gearbox.Loudness(Gearbox.Limit, 1f), warning = Rms("chime") * Gearbox.Chime;
Console.WriteLine($"loudness: idling {idling:F3}, flat out {flat:F3}, chime {warning:F3}");
Ok(idling is > 0.022f and < 0.035f && flat is > 0.05f and < 0.08f, "the engine is a bit louder than the game's own and grows with the revs");
Ok(warning < flat && warning > idling, "the chime is heard over the engine without drowning it");

int cabin = car.Nodes.Where(n => n.Name is "interior" or "gear_stick" or "glovebox_lid" or "cup" or "water" or "steering" or "needle_speed" or "needle_rpm").Sum(n => n.Subs.Sum(s => s.Tris.Length / 3));
Ok(cabin < 16000 && car.Find("interior").Subs.Count <= 2, cabin + " triangles in the cabin");

// The live glass lies on the model's mirror faces: each corner of its middle part is on the plane of the face, 1 to 3 mm in front of it.
{
    var body = car0.Find("body");
    foreach (int side in new[] { -1, 1 })
    {
        float yaw = side * SideMirror.Yaw / 57.29578f, pitch = SideMirror.Pitch / 57.29578f;
        var fwd = new System.Numerics.Vector3(MathF.Sin(yaw) * MathF.Cos(pitch), -MathF.Sin(pitch), MathF.Cos(yaw) * MathF.Cos(pitch));
        var right = new System.Numerics.Vector3(MathF.Cos(yaw), 0f, -MathF.Sin(yaw)); var up = System.Numerics.Vector3.Cross(fwd, right);
        var glass = new System.Numerics.Vector3(side * SideMirror.X, SideMirror.Y, SideMirror.Z) - fwd * (SideMirror.Depth / 2f + 0.001f);
        float near = 1f, far_ = -1f;
        foreach (var (a, b) in new[] { (-1, -1), (1, -1), (-1, 1), (1, 1) })
        {
            var from = glass + right * (a * 0.055f) + up * (b * 0.04f); float hit = 1f;
            foreach (var sub in body.Subs)
                for (int t = 0; t < sub.Tris.Length; t += 3)
                {
                    System.Numerics.Vector3 P(int k) { int v = sub.Tris[t + k] * 3; return new(body.Verts[v], body.Verts[v + 1], body.Verts[v + 2]); }
                    var p0 = P(0); var e1 = P(1) - p0; var e2 = P(2) - p0; var h = System.Numerics.Vector3.Cross(fwd, e2); float det = System.Numerics.Vector3.Dot(e1, h);
                    if (MathF.Abs(det) < 1e-9f) continue;
                    var o = from - fwd * 0.02f - p0; float u = System.Numerics.Vector3.Dot(o, h) / det; var q = System.Numerics.Vector3.Cross(o, e1); float w = System.Numerics.Vector3.Dot(fwd, q) / det;
                    if (u >= 0f && w >= 0f && u + w <= 1f) { float d = System.Numerics.Vector3.Dot(e2, q) / det; if (d > 0f) hit = MathF.Min(hit, d - 0.02f); }
                }
            near = MathF.Min(near, hit); far_ = MathF.Max(far_, hit);
        }
        Ok(near > 0f && far_ < 0.004f, $"{(side < 0 ? "left" : "right")} mirror glass lies {near * 1000f:F1} to {far_ * 1000f:F1} mm in front of the mirror face");
    }
}

// The left-hand-drive car: the same parts, with the driver, wheel, gauges and pedals on the other side.
var left = CarFile.Read(File.OpenRead("assets/ae86_left.bin"), car0);
Ok(left.Nodes.Select(n => (n.Name, n.Parent)).SequenceEqual(car0.Nodes.Select(n => (n.Name, n.Parent))), "both cabins are made of the same parts");
Ok(left.Nodes.Zip(car0.Nodes).All(p => p.First.Subs.Select(s => s.Mat).SequenceEqual(p.Second.Subs.Select(s => s.Mat))), "with the same materials");
Ok(!ReferenceEquals(left.Find("bay_side"), car0.Find("bay_side")), "the brake servo changes sides with the driver");
Ok(new[] { "steering", "seat_0", "needle_speed", "needle_rpm" }.All(n => car0.Find(n).Pos[0] > 0.1f && left.Find(n).Pos[0] < -0.1f), "the driver sits on the left");
Ok(new[] { "body", "gear_stick", "wheel_fl", "livery", "bay", "motor" }.All(n => ReferenceEquals(left.Find(n), car0.Find(n))), "the outside is shared, not stored twice");
Ok(car0.Find("glovebox_lid").Pos[0] < -0.3f && left.Find("glovebox_lid").Pos[0] > 0.3f && cs.Contains("Path = \"glovebox_lid\""), "the glovebox is in front of the passenger, and the mod names it to Chassis");
Ok(left.Nodes.All(n => n.Subs.All(s => s.Tris.All(i => i >= 0 && i < n.Verts.Length / 3)) && n.Verts.All(float.IsFinite)), "its triangles are sound");
int far = car.Nodes.Where(n => !n.Name.StartsWith("needle") && n.Name is not ("clock" or "ignition_key" or "gear_stick" or "glovebox_lid" or "cup" or "water" or "bay_side" or "rod" or "belt" or "belt_ac" or "fan" or "hood_under" or "bay@2" or "motor@2") && !n.Name.StartsWith("pulley")).Where(n => n.Name.EndsWith("@2") || !n.Name.Contains('@') && car.Find(n.Name + "@2") == null).Sum(n => n.Subs.Sum(s => s.Tris.Length / 3));
Ok(far < 7000, far + " triangles from afar, with the bonnet closed");
int lod0 = car.Nodes.Where(n => !n.Name.Contains('@')).Sum(n => n.Subs.Sum(s => s.Tris.Length / 3));
Console.WriteLine($"{lod0} triangles up close, {car.Nodes.Count} nodes, {car.Textures.Sum(t => t.Value.Length) / 1024} KB textures");
return failed;

<p align="center">
  <img src="release/images/1-cover.jpg" alt="AE86 Trueno by J1gno, a car mod for Schedule I" width="100%" />
</p>

# AE86 Trueno

[![Download](https://img.shields.io/github/v/release/J1gno/AE86-Trueno?label=Download&color=f0a030)](https://github.com/J1gno/AE86-Trueno/releases/latest)
[![Code license: GPL v3](https://img.shields.io/badge/Code%20license-GPLv3-blue.svg)](#license)
![Author: J1gno](https://img.shields.io/badge/Author-J1gno-58c4ff)
![Game: Schedule I](https://img.shields.io/badge/Game-Schedule%20I%20(IL2CPP)-2fc4b2)
![Loader: MelonLoader](https://img.shields.io/badge/Loader-MelonLoader%200.7.5-79e2b6)

*Don't spill the water.*

A drivable AE86 for **Schedule I**. Deliver in it, drift it, and make it yours. Jeremy sells it for **$18,000**, with the wheel on the right or on the left.

---

## What you get

- **Two ways to drive:** casual mode is smooth and easy to park, drift mode lets the back end go
- **Five gears:** let the automatic shift, or shift by hand and watch the driver's hand move the lever
- **Pop-up headlights** that rise and fold away, plus fog lamps on the same key
- **A full interior:** striped cloth seats, a wheel that turns, a working speedometer and rev counter, and a clock that shows the game's time
- **Two cabins:** right-hand drive like the real car (`AE86`), or left-hand drive (`AE86 LHD`). They drive and customize the same
- **Side mirrors that work** in both cabins. Chassis's Mirrors setting turns them on or off
- **The paper cup of water** on the dash, which sloshes as you drive
- **A trunk that opens** and shows what's inside
- **A glovebox that opens**, with 3 slots of its own
- **A key in the ignition:** turn it to start or stop the engine. Get out with the key on and the engine keeps running
- **A hood that opens** on a detailed twin cam engine with turning belts, pulleys and fan. The hood closes when you drive off
- **Sounds from Initial D:** engine, starter and the speed chime above 105 km/h
- **Easy on your PC:** about 35,000 triangles up close, 52,000 more only while the hood is open, simpler versions further away, and less than 1 MB of textures

## Gallery

| | |
|:---:|:---:|
| ![Front, at sunset](release/images/2-front.jpg) | ![Rear](release/images/5-rear.jpg) |
| ![Hood open](release/images/12-hood.jpg) | ![The engine, running](release/images/11-engine.jpg) |
| ![Driver's view, wheel on the right](release/images/6-inside.jpg) | ![Driver's view, wheel on the left](release/images/13-left-hand.jpg) |
| ![Pop-up headlights and fog lamps](release/images/4-popups.jpg) | ![Trunk open](release/images/8-trunk.jpg) |
| ![At night](release/images/9-night.jpg) | ![Water cup](release/images/7-cup.jpg) |

## Installation

1. Install what the mod needs:

   | Needs | Version |
   |:---|:---|
   | Schedule I, the normal (IL2CPP) version | |
   | [MelonLoader](https://melonwiki.xyz/) | 0.7.5 |
   | [S1API (Forked)](https://www.nexusmods.com/schedule1/mods/1194) | 3.3.0 or newer |
   | [Chassis](https://www.nexusmods.com/schedule1/mods/2918) | 1.17.1 or newer |
   | *Optional:* [Marco's Bodyshop](https://www.nexusmods.com/schedule1/mods/2987), for customizing | 1.5.1 or newer |
   | *Optional:* [Sideload](https://www.nexusmods.com/schedule1/mods/2360), needed by the Bodyshop | 1.37.0 or newer |
   | *Optional:* [ModManagerPlus](https://www.nexusmods.com/schedule1/mods/3416), to change the settings in the game and see when an update is out | 1.6.0 or newer |
   | *Optional:* [Dealer Submenu](https://www.nexusmods.com/schedule1/mods/3624), gives modded cars their own menu at Jeremy's | 1.0.0 or newer |

2. Download the zip from the [latest release](https://github.com/J1gno/AE86-Trueno/releases/latest).
3. Put `AE86Trueno.dll` in the game's `Mods` folder.
4. Start the game and visit Jeremy. With Dealer Submenu, both AE86s are under **Modded vehicles**.

> [!WARNING]
> Back up your save before you remove the mod. Without it the game can't load your AE86 or what's in its trunk and glovebox.
> Chassis keeps the glovebox: if you remove Chassis and save, what's in there is gone.

## Controls

| Key | Action |
|:---|:---|
| **`I`**, or click the key | Start or stop the engine. The car doesn't start by itself |
| **Click the glovebox** | Open it from the seat, in first person |
| **`B`** | Switch between casual and drift mode. The mode shows under your speed |
| **`U`** | Switch between automatic and manual shifting |
| **`Left Shift`** / **`C`** | Shift up / down in manual |
| **Your headlight key** | Headlights, then fog lamps too, then all off |
| **Handbrake** | Starts a slide in drift mode |

To drift, hold the throttle and steer into the corner, then let go of the steering to straighten out.
In manual, shift into R to go backwards: the forward key then drives backwards and the other one brakes.

The drift key and the chime can be changed in the game with ModManagerPlus, or in `UserData\MelonPreferences.cfg`, under `AE86Trueno`. The ignition and gear keys belong to Chassis and are in the same file, under `Chassis`.

## Customizing

<p align="center">
  <img src="release/images/10-stock.jpg" alt="The AE86 in plain white, as Jeremy sells it" width="70%" />
</p>

The car comes in plain white. With Marco's Bodyshop installed, everything is in Marco's own menus:

- **Paint > Livery:** the black and white Tofu Shop look
- **Lights & Looks:** bonnet, spoilers and front lip
- Paint, underglow, trunk upgrades and performance upgrades

Performance upgrades change how the car drives, never how it looks.

## Good to know

- **Co-op:** tested with two players on one PC, driving each other's cars and riding along, but not yet over the internet. Every player needs the same version.
- **Borrowed cars:** a friend who drives your AE86 can pick the drive mode too. It goes back to yours when they get out.
- **Updates:** ModManagerPlus tells you when a new version is on Nexus Mods, if you turn on its update check. It never downloads anything by itself.
- **Found a bug?** [Open an issue](https://github.com/J1gno/AE86-Trueno/issues) and attach `MelonLoader\Latest.log`.

## Building

<details>
<summary>For developers</summary>

```
dotnet run --project tests/Check
dotnet build -c Release
```

You need the .NET 10 SDK and the game with MelonLoader, S1API, Chassis, Marco's Bodyshop, ModManagerPlus and Dealer Submenu installed. If the game isn't in the
default Steam folder, add `-p:GameDir="<your Schedule I folder>"`.

The car and its sounds are already in `assets/`. To make them again:

```
python tools/cabin.py
blender -b --factory-startup -P tools/prepare.py -- assets/ae86.bin
blender -b --factory-startup -P tools/prepare.py -- assets/ae86_left.bin --left
python tools/chime.py
blender -b --factory-startup -P tools/clips.py
```

`tools/clips.py` reads the original recordings from a `sounds/` folder, which is not included here.

</details>

## Credits

- **Car model:** based on [Toyota Corolla AE86 Trueno](https://sketchfab.com/3d-models/toyota-corolla-ae86-trueno-fe02fba6302e450ea8424591493341ea)
  by **Lexyc16**, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes: scaled, split into moving parts,
  new interior, engine bay and engine, tyres, spoilers and front lip, taller cabin, lettering turned into geometry, textures reduced, simpler versions for distance.
- **Engine, starter, engine stop and speed chime:** from the anime **Initial D** (Studio Comet and Studio Gallop), after the manga by
  **Shuichi Shigeno** (Kodansha). All rights belong to them and their partners, and the clips state no licence. They were uploaded to the
  [Initial D Wiki](https://initiald.fandom.com/wiki/Takumi_Fujiwara%27s_Toyota_AE86) by **MrGuardrail**. According to the wiki, the
  engine is that of Hot Version's AE86 demo car. Changes: cut, evened out in speed and loudness, looped.
- **DooDesch** for Chassis, Marco's Bodyshop and Sideload.
- **V4LEXL** for ModManagerPlus.
- **ifBars** for S1API (Forked), and **KaBooMa** for the original S1API.

This mod uses the APIs of those mods and includes none of their files.

## License

The code in `src/`, `tools/` and `tests/` is licensed under the [GNU GPL v3.0](LICENSE).

**The GPL does not cover the car model or the sounds:**

- **Car model** (`assets/ae86.bin`, `assets/ae86_left.bin`, `assets/source/`): based on Lexyc16's model, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- **Initial D sounds** (`assets/engine_*.pcm`, `start.pcm`, `stop.pcm`, `chime.pcm`): belong to their owners, and no license is given for them here

The same goes for the copies of them inside `AE86Trueno.dll`.

Fan-made. Not affiliated with or endorsed by Toyota, the makers of Initial D, or TVGS.

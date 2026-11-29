# Animations ASCII

A collection of 3D TrueColor ASCII animations — **zero dependencies** in pure Python (Linux, macOS, and Windows PowerShell/CMD) paired with interactive 60 FPS HTML5 `<canvas>` versions for the browser and GitHub Pages.

## Structure

```text
animations_ascii/
├── tulip_bouquet/
│   ├── tulip_bouquet.py              # Terminal version (Python 3, zero dependencies)
│   └── index.html                    # Browser version (60 FPS, keyboard + touch/mouse)
├── sakura_moonlight/
│   ├── sakura_moonlight.py           # Terminal version (Python 3, zero dependencies)
│   └── index.html                    # Browser version (60 FPS, keyboard + touch/mouse)
├── bioluminescent_jellyfish/
│   ├── bioluminescent_jellyfish.py   # Terminal version (Python 3, zero dependencies)
│   └── index.html                    # Browser version (60 FPS, keyboard + touch/mouse)
├── saturn_cosmos/
│   ├── saturn_cosmos.py              # Terminal version (Python 3, zero dependencies)
│   └── index.html                    # Browser version (60 FPS, keyboard + touch/mouse)
└── deep_sea/
    ├── deep_sea.py                   # Terminal version (Python 3, zero dependencies)
    └── index.html                    # Browser & transparent embed version (60/30 FPS)
```

---

## 🌷 Tulip Bouquet (`tulip_bouquet/`)

A 3D bouquet of 12 tulips with 16 blooming stages, translucent wrapping paper, a self-tying satin ribbon, breeze gusts, smooth 3D orbit, a butterfly landing on the blossoms, floating `<3` hearts, fireflies, and shooting stars.

### Run in the terminal

**Linux / macOS:**
```bash
python3 tulip_bouquet/tulip_bouquet.py
python3 tulip_bouquet/tulip_bouquet.py --fps 60 --theme lavender
python3 tulip_bouquet/tulip_bouquet.py --msg "F O R   Y O U|W I T H   L O V E" --no-hud
```

**Windows (PowerShell / CMD):**
```powershell
python tulip_bouquet\tulip_bouquet.py
python tulip_bouquet\tulip_bouquet.py --fps 60 --theme sunset
```

#### CLI Options
* `--msg "TEXT"` — custom caption (use `|` to cycle through multiple phrases)
* `--theme {pink,red,lavender,yellow,sunset,ivory}` — initial color theme
* `--hearts` / `--no-hearts` — enable or disable floating 3D `<3` hearts and caption hearts *(enabled by default)*
* `--no-hud` — start in clean mode without the corner HUD
* `--fps N` — target FPS (default `60`)
* `--snapshot T` — render a single frame at timestamp `T` seconds and exit

### Run in the browser / GitHub Pages

Open `tulip_bouquet/index.html` directly in your browser (or deploy the repository to GitHub Pages and visit `/tulip_bouquet/`).

Supported URL parameters (use `-` between words and `|` between phrases; aesthetic letter spacing is applied automatically):
```text
tulip_bouquet/?theme=lavender
tulip_bouquet/?msg=FOR-YOU|WITH-LOVE&nohud=1
tulip_bouquet/?hearts=0
```

### Interactive controls (terminal & browser)

| Key / Action | Effect |
| --- | --- |
| `Space` *(or click/tap in HTML)* | Trigger a breeze gust + falling petal shower |
| `c` | Cycle color theme with smooth crossfade |
| `v` | Toggle `<3` hearts live |
| `←` / `→` or `a` / `d` *(or drag in HTML)* | Orbit the bouquet in 3D |
| `o` / `0` | Recenter camera / toggle auto-orbit |
| `h` | Toggle HUD (clean / gift mode) |
| `r` | Replay the animation from the start |
| `q` / `Esc` *(terminal)* | Quit |

---

## 🌸 Sakura Moonlight (`sakura_moonlight/`)

An arching 3D Japanese cherry blossom tree growing over a moonlit lake under a full moon, with 5-petal flowers blooming in cascade, real-time rippling lake reflections, drifting petal snow (*hanafubuki*) creating water ripples on impact, fireflies, shooting stars, and optional floating paper lanterns.

### Run in the terminal

**Linux / macOS:**
```bash
python3 sakura_moonlight/sakura_moonlight.py
python3 sakura_moonlight/sakura_moonlight.py --theme midnight --lanterns
python3 sakura_moonlight/sakura_moonlight.py --msg "S A K U R A   M O O N|U N D E R   M O O N L I G H T" --no-hud
```

**Windows (PowerShell / CMD):**
```powershell
python sakura_moonlight\sakura_moonlight.py
python sakura_moonlight\sakura_moonlight.py --theme autumn --lanterns
```

#### CLI Options
* `--msg "TEXT"` — custom caption (use `|` to cycle through multiple phrases)
* `--theme {sakura,midnight,autumn,sunset,winter}` — initial atmospheric theme *(shifts blossoms, moon, bark, water, and particles)*
* `--lanterns` — enable floating paper lanterns reflected on the lake
* `--no-hud` — start in clean mode without the corner HUD
* `--fps N` — target FPS (default `60`)
* `--snapshot T` — render a single frame at timestamp `T` seconds and exit

### Run in the browser / GitHub Pages

Open `sakura_moonlight/index.html` directly in your browser (or visit `/sakura_moonlight/` on GitHub Pages).

Supported URL parameters:
```text
sakura_moonlight/?theme=midnight&lanterns=1
sakura_moonlight/?msg=UNDER-MOONLIGHT|SAKURA&theme=sunset&nohud=1
```

### Interactive controls (terminal & browser)

| Key / Action | Effect |
| --- | --- |
| `Space` *(or click/tap in HTML)* | Trigger a *hanafubuki* wind gust + sakura petal storm |
| `c` | Cycle atmospheric theme with smooth crossfade (`sakura`, `midnight`, `autumn`, `sunset`, `winter`) |
| `l` | Toggle floating paper lanterns live |
| `←` / `→` or `a` / `d` *(or drag in HTML)* | Orbit the scene in 3D |
| `o` / `0` | Recenter camera / toggle auto-orbit |
| `h` | Toggle HUD (clean mode) |
| `r` | Replay the animation from the start |
| `q` / `Esc` *(terminal)* | Quit |

---

## 🪼 Bioluminescent Jellyfish (`bioluminescent_jellyfish/`)

A translucent 3D Fresnel-lit jellyfish with a glowing 4-leaf clover inner core and 8 bioluminescent ribs pulsing in a travelling light wave from the crown down through 4 frilly oral arms and 16 undulating 3D tentacles — surrounded by schools of deep-sea fish, a gliding abyssal manta ray, swaying sea kelp, spiraling plankton, rising bubbles, and overhead sunbeams.

### Run in the terminal

**Linux / macOS:**
```bash
python3 bioluminescent_jellyfish/bioluminescent_jellyfish.py
python3 bioluminescent_jellyfish/bioluminescent_jellyfish.py --theme violet
python3 bioluminescent_jellyfish/bioluminescent_jellyfish.py --msg "D E E P   A B Y S S|L I V I N G   L I G H T" --no-hud
```

**Windows (PowerShell / CMD):**
```powershell
python bioluminescent_jellyfish\bioluminescent_jellyfish.py
python bioluminescent_jellyfish\bioluminescent_jellyfish.py --theme coral
```

#### CLI Options
* `--msg "TEXT"` — custom caption (use `|` to cycle through multiple phrases)
* `--theme {abyss,violet,emerald,coral,ghost}` — initial bioluminescent theme
* `--no-rays` — disable subtle light rays descending from the surface
* `--no-hud` — start in clean mode without the corner HUD
* `--fps N` — target FPS (default `60`)
* `--snapshot T` — render a single frame at timestamp `T` seconds and exit

### Run in the browser / GitHub Pages

Open `bioluminescent_jellyfish/index.html` directly in your browser (or visit `/bioluminescent_jellyfish/` on GitHub Pages).

Supported URL parameters:
```text
bioluminescent_jellyfish/?theme=violet
bioluminescent_jellyfish/?msg=DEEP-ABYSS|LIVING-LIGHT&theme=emerald&nohud=1
```

### Interactive controls (terminal & browser)

| Key / Action | Effect |
| --- | --- |
| `Space` *(or click/tap in HTML)* | Trigger a strong bioluminescent pulse + swim surge + 3D spark cloud |
| `c` | Cycle color theme with smooth crossfade (`abyss`, `violet`, `emerald`, `coral`, `ghost`) |
| `←` / `→` or `a` / `d` *(or drag in HTML)* | Orbit around the jellyfish in 3D (continuous 360°) |
| `o` / `0` | Recenter camera / toggle auto-orbit |
| `h` | Toggle HUD (clean mode) |
| `r` | Replay the animation from the start |
| `q` / `Esc` *(terminal)* | Quit |

---

## 🪐 Saturn Cosmos (`saturn_cosmos/`)

Saturn sculpted in true 3D as an oblate gas giant with rotating atmospheric bands and concentric tilted rings (C ring, B ring, **Cassini Division**, and A ring) rendered with an analytical z-buffer — with front rings crossing in front of the planet, back rings sweeping behind it, realistic planet-on-ring and ring-on-planet shadows, 3 orbiting moons with planetary eclipses (Titan, Enceladus with an icy trail, and Rhea), Keplerian sparkling ice dust, a diagonal Milky Way dust band, 3D parallax stars, and meteor showers.

### Run in the terminal

**Linux / macOS:**
```bash
python3 saturn_cosmos/saturn_cosmos.py
python3 saturn_cosmos/saturn_cosmos.py --theme eclipse
python3 saturn_cosmos/saturn_cosmos.py --msg "S A T U R N   C O S M O S|A D R I F T   I N   S T A R S" --no-hud
```

**Windows (PowerShell / CMD):**
```powershell
python saturn_cosmos\saturn_cosmos.py
python saturn_cosmos\saturn_cosmos.py --theme ice
```

#### CLI Options
* `--msg "TEXT"` — custom caption (use `|` to cycle through multiple phrases)
* `--theme {gold,ice,nebula,crimson,eclipse}` — initial cosmic theme *(includes `eclipse` mode with a dark silhouette and glowing emerald/silver corona rim)*
* `--no-hud` — start in clean mode without the corner HUD
* `--fps N` — target FPS (default `60`)
* `--snapshot T` — render a single frame at timestamp `T` seconds and exit

### Run in the browser / GitHub Pages

Open `saturn_cosmos/index.html` directly in your browser (or visit `/saturn_cosmos/` on GitHub Pages).

Supported URL parameters:
```text
saturn_cosmos/?theme=eclipse
saturn_cosmos/?msg=SATURN-COSMOS|ADRIFT-IN-STARS&theme=nebula&nohud=1
```

### Interactive controls (terminal & browser)

| Key / Action | Effect |
| --- | --- |
| `Space` *(or click/tap in HTML)* | Trigger a meteor shower + shimmering light wave expanding across the rings |
| `c` | Cycle cosmic theme with smooth crossfade (`gold`, `ice`, `nebula`, `crimson`, `eclipse`) |
| `←` / `→` or `a` / `d` *(or drag in HTML)* | Orbit the camera around Saturn in 3D (continuous 360°) |
| `o` / `0` | Recenter camera / toggle auto-orbit |
| `h` | Toggle HUD (clean mode) |
| `r` | Replay the animation from the start |
| `q` / `Esc` *(terminal)* | Quit |

---

## 🐟 Deep Sea (`deep_sea/`)

A calm 3D abyssal ecosystem rendered with an analytical z-buffer — featuring a sleek sculpted bioluminescent lanternfish with lateral photophores and a soft glowing lure, 3 slow fish schools orbiting on 3D ellipses, layered seabed ridges with swaying kelp fronds spanning any aspect ratio, drifting marine snow, rising micro-bubbles, subtle overhead light rays, and expanding bioluminescent ripples. Includes a dedicated transparent embed mode (`?embed=1&theme=portfolio`) with adaptive portrait/widescreen framing, `prefers-reduced-motion` support, and automatic tab-visibility pausing.

### Run in the terminal

**Linux / macOS:**
```bash
python3 deep_sea/deep_sea.py
python3 deep_sea/deep_sea.py --theme portfolio
python3 deep_sea/deep_sea.py --msg "D E E P   S E A|M I D N I G H T   Z O N E" --no-hud
python3 deep_sea/deep_sea.py --snapshot 6.0 --theme portfolio
```

**Windows (PowerShell / CMD):**
```powershell
python deep_sea\deep_sea.py
python deep_sea\deep_sea.py --theme twilight
```

#### CLI Options
* `--msg "TEXT"` — custom caption (use `|` to cycle through multiple phrases)
* `--theme {portfolio,abyss,twilight,emerald,thermal}` — initial color theme *(default `abyss`; `portfolio` is strictly monochromatic deep indigo → periwinkle → pale ice-blue)*
* `--no-rays` — disable subtle overhead ocean light rays
* `--no-hud` — start in clean mode without the corner HUD
* `--fps N` — target FPS (default `60`)
* `--snapshot T` — render a single frame at timestamp `T` seconds and exit

### Run in the browser / GitHub Pages / Embed

Open `deep_sea/index.html` directly in your browser (or visit `/deep_sea/` on GitHub Pages).

Supported URL parameters:
```text
deep_sea/?theme=portfolio
deep_sea/?embed=1&theme=portfolio
deep_sea/?embed=1&theme=portfolio&fps=30
deep_sea/?msg=DEEP-SEA|MIDNIGHT-ZONE&theme=twilight&nohud=1&rays=0
```

* `?embed=1` — transparent canvas background (`clearRect`), hides HUD, restore button, and caption text, softens drag into subtle parallax tilt, and defaults to `theme=portfolio` and `fps=30`.

### Interactive controls (terminal & browser)

| Key / Action | Effect |
| --- | --- |
| `Space` *(or click/tap in HTML)* | Emit an expanding bioluminescent ripple wave (wakes marine snow, pulses lure, gently parts nearby fish) |
| `c` | Cycle color theme with smooth crossfade (`portfolio`, `abyss`, `twilight`, `emerald`, `thermal`) |
| `←` / `→` or `a` / `d` *(or drag in HTML)* | Orbit the camera in 3D *(gentle parallax tilt in embed mode)* |
| `o` / `0` | Recenter camera / toggle auto-orbit |
| `h` | Toggle HUD (clean mode; disabled in `embed=1`) |
| `r` | Replay the animation from the start |
| `q` / `Esc` *(terminal)* | Quit |

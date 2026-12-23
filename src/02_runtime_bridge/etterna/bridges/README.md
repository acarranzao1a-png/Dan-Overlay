# Etterna Integration Guide for DanOverlay

DanOverlay connects universally and **theme-independently** with Etterna through 3 lightweight Lua integration actors that emit state updates to the game's `Save/` directory.

---

## 1. How the Etterna Bridge Works

Etterna communicates with DanOverlay via **non-invasive file-based IPC** — no memory reading and no external process required (unlike osu!mania, which uses `tosu.app`):

```mermaid
flowchart LR
    subgraph ETTERNA["Etterna Client (Lua Engine)"]
        SSM["ScreenSelectMusic<br/>(dan_overlay_bridge.lua)"]
        SGP["ScreenGameplay<br/>(dan_overlay_gameplay.lua)"]
        SEV["ScreenEvaluation<br/>(dan_overlay_eval.lua)"]
    end

    subgraph SAVE["Etterna/Save/ Directory"]
        F_BR["DanOverlayBridge.txt<br/>(Song, Chart, Rate, Pack, MSD)"]
        F_MN["DanOverlayMenu.txt<br/>(Preview Position)"]
        F_GP["DanOverlayGameplay.txt<br/>(Play State, Music Time)"]
        F_EV["DanOverlayEval.txt<br/>(Accuracy, Grade, Failed)"]
    end

    subgraph OVERLAY["DanOverlay Engine"]
        ES["etterna_source.py<br/>(16 Hz Polling Loop)"]
        UI["Overlay UI & Graph Generator<br/>(Dan Rating, MSD, Grade Badges)"]
    end

    SSM -->|On Chart / Rate Change| F_BR
    SSM -->|Preview starts, loops, moved, paused| F_MN
    SGP -->|On Song Start / End| F_GP
    SEV -->|On Score Screen| F_EV
    F_BR & F_MN & F_GP & F_EV --> ES --> UI
```

### The Three Lua Bridge Actors:
1. **`dan_overlay_bridge.lua`** (`ScreenSelectMusic`):
   - Triggers whenever a song, difficulty, or rate is changed on the song wheel.
   - Extracts metadata: Song Title, Artist, Song Directory, Step File Path, Difficulty, Meter, Rate Multiplier, Background Image, and native Etterna MSD skillset ratings.
   - Writes `Save/DanOverlayBridge.txt`.
   - Follows the preview of the selected song, the theme's chart preview included: it writes the position to `Save/DanOverlayMenu.txt` only when it starts, loops, is moved by hand, is paused, changes speed or stops. In between, DanOverlay counts from the time of the file.

2. **`dan_overlay_gameplay.lua`** (`ScreenGameplay`):
   - **Zero In-Game Overhead**: Writes when the screen opens, once when the song starts to sound (in the lead-in) and at the end (or when you leave with Esc) — **0 CPU work and 0 disk writes** while notes are actively falling.
   - Emits live play status, music timestamp, and active playback rate.
   - Writes `Save/DanOverlayGameplay.txt`.

3. **`dan_overlay_eval.lua`** (`ScreenEvaluation`):
   - Triggers when entering the end-of-song score evaluation screen.
   - Extracts the official Wife% accuracy directly from `SCOREMAN` / `PlayerStageStats` (rescoring replay vectors to the active Judge level), pass/fail status, and official Etterna grade (`F` through `AAAAA`).
   - Writes `Save/DanOverlayEval.txt`.

---

## 2. Installation: Automatic & Manual Fallback

### A. Automatic Installation (Recommended)
DanOverlay includes a built-in **automatic installer**:
- Whenever you launch DanOverlay while Etterna is installed or running, it automatically detects your active theme (e.g. `Til Death`, `Rebirth`, `Simply Love`, `_fallback`, etc.), copies the Lua bridge scripts into your theme directories, and safely injects the actor loader lines into `default.lua`.
- Automatic backups (`default.lua.dan_backup`) are created before any modifications.
- **No manual file copying is required under standard setups.**

---

### B. Manual Installation (Fallback for Custom / Modified Themes)
If you are using a heavily modified or non-standard custom theme where automatic detection did not inject the bridge lines, you can install the scripts manually:

> Only the three Lua files below are required — one per screen (`ScreenSelectMusic`, `ScreenGameplay`, `ScreenEvaluation`). No other actor is needed.

#### 1. Song Selection Bridge (`ScreenSelectMusic`)
1. Copy `dan_overlay_bridge.lua` to:
   ```text
   Etterna/Themes/[YOUR_THEME]/BGAnimations/ScreenSelectMusic decorations/
   ```
   *(or `ScreenSelectMusic overlay/` / `underlay/` depending on the theme structure)*

2. Open `default.lua` in that directory and add the following line before `return t`:
   ```lua
   -- [DanOverlay Integration]
   t[#t+1] = LoadActor("dan_overlay_bridge.lua")
   ```

#### 2. Gameplay Bridge (`ScreenGameplay`)
1. Copy `dan_overlay_gameplay.lua` to:
   ```text
   Etterna/Themes/[YOUR_THEME]/BGAnimations/ScreenGameplay overlay/
   ```
   *(or `ScreenGameplay decorations/` / `underlay/` depending on the theme structure)*

2. Open `default.lua` in that directory and add the following line before `return t`:
   ```lua
   -- [DanOverlay Integration]
   t[#t+1] = LoadActor("dan_overlay_gameplay.lua")
   ```

#### 3. Evaluation Bridge (`ScreenEvaluation`)
1. Copy `dan_overlay_eval.lua` to:
   ```text
   Etterna/Themes/[YOUR_THEME]/BGAnimations/ScreenEvaluation overlay/
   ```
   *(or `ScreenEvaluation decorations/` / `underlay/` depending on the theme structure)*

2. Open `default.lua` in that directory and add the following line before `return t`:
   ```lua
   -- [DanOverlay Integration]
   t[#t+1] = LoadActor("dan_overlay_eval.lua")
   ```

---

## 3. Universal Compatibility & Features

* **Supported Themes**: Rebirth, Til Death, Simply Love, Cyberia, Default, and all standard Etterna themes.
* **Supported Formats**: Simfiles `.sm` and `.ssc` (including split timing, custom BPMs, STOPS, and DELAYS) as well as `.osu`.
* **Automatic Rate Detection**: Smoothly scales difficulty ratings across all custom rates ($0.5\times \to 2.0\times$).
* **Evaluation Screen Capture**: Real-time Wife% accuracy computation, pass/fail detection, and grade badges (`F` to `AAAAA`).
* **Overlay Adaptation**: Omission of osu!-specific fields ($SR$, $OD$) when running under Etterna; audio visualizer disabled; density graph skin is not supported in Etterna mode.

---

## 4. Troubleshooting & Bug Reporting

> [!IMPORTANT]
> **Bug Reporting & Support:**  
> If you experience any theme-specific integration issues, if the automatic installer didn't inject the lines into your custom theme, or if you find any parsing anomalies with specific `.sm`/`.ssc` charts, please report them directly via Discord DM to **`agent_ale`** (or open an issue on the GitHub repository) with:
> - Your active Etterna theme name.
> - The song / simfile `.sm` / `.ssc` name.
> - Any relevant logs from DanOverlay or the Etterna console.

---

## 5. Acknowledgements & Credits

- **[JoseMGS3/DanielEtterna](https://github.com/JoseMGS3/DanielEtterna) by JoseMGS3** — Special thanks and credits for sharing his codebase, providing valuable knowledge, and serving as the primary architectural reference and inspiration for the Etterna Lua theme bridge connection mechanism.



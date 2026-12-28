# Etterna Integration Guide for DanOverlay

DanOverlay connects universally and **theme-independently** with Etterna through 3 lightweight Lua integration actors that emit state updates to the game's `Save/` directory.

---

## 1. How the Etterna Bridge Works

Etterna communicates with DanOverlay via **non-invasive file-based IPC**: small text files in the game's `Save/` folder. There is no memory reading and no external process (osu!mania needs `tosu.app` for that).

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
        F_WT["DanOverlayWants.txt<br/>(Is the live performance on?)"]
        F_GP["DanOverlayGameplay.txt<br/>(Play State, Music Time)"]
        F_HT["DanOverlayHits.txt<br/>(Judgements of the play)"]
        F_EV["DanOverlayEval.txt<br/>(Accuracy, Grade, Judge)"]
    end

    subgraph OVERLAY["DanOverlay Engine"]
        ES["etterna_source.py<br/>(16 Hz Polling Loop)"]
        UI["Overlay UI & Graph Generator<br/>(Dan Rating, Live Performance, Results)"]
    end

    SSM -->|On Chart / Rate Change| F_BR
    SSM -->|Preview starts, loops, moved, paused| F_MN
    UI -->|Live performance on / off| ES
    ES --> F_WT
    F_WT -.->|Read when a song starts| SGP
    SGP -->|On Song Start / End| F_GP
    SGP -->|While playing, if wanted| F_HT
    SEV -->|On Score Screen / Judge Change| F_EV
    F_BR & F_MN & F_GP & F_HT & F_EV --> ES
    ES --> UI
```

### The Three Lua Bridge Actors:
1. **`dan_overlay_bridge.lua`** (`ScreenSelectMusic`):
   - Triggers whenever a song, difficulty, or rate is changed on the song wheel.
   - Extracts metadata: Song Title, Artist, Song Directory, Step File Path, Difficulty, Meter, Rate Multiplier, Background Image, and native Etterna MSD skillset ratings.
   - Writes `Save/DanOverlayBridge.txt`.
   - Follows the preview of the selected song, the theme's chart preview included: it writes the position to `Save/DanOverlayMenu.txt` only when it starts, loops, is moved by hand, is paused, changes speed or stops. In between, DanOverlay counts from the time of the file.

2. **`dan_overlay_gameplay.lua`** (`ScreenGameplay`):
   - Writes when the screen opens, once when the song starts to sound (in the lead-in) and at the end, or when you leave with Esc: `Save/DanOverlayGameplay.txt`.
   - If a page of DanOverlay shows the **live performance**, it also counts the judgements: `Save/DanOverlayHits.txt` (see [Live performance](#4-live-performance)). If nobody shows it, there is **0 CPU work and 0 disk writes** while notes are falling, because the game is not even asked to call the bridge for each note.

3. **`dan_overlay_eval.lua`** (`ScreenEvaluation`):
   - Triggers on the score screen, and again if you change the judge there.
   - Writes the Wife% counted with the active judge, pass or fail, the grade **the game itself gives** to that percentage (with midgrades if you use them) and the same hits as osu!mania would judge them: `Save/DanOverlayEval.txt`.

### The files

| File in `Save/` | Written by | When | What it says |
| :--- | :--- | :--- | :--- |
| `DanOverlayBridge.txt` | Etterna | Chart or rate changes | Title, artist, simfile, difficulty, rate, MSD |
| `DanOverlayMenu.txt` | Etterna | The preview starts, loops, moves or stops | Position of the song preview |
| `DanOverlayWants.txt` | DanOverlay | Live performance on or off | `until=<unix time>`: count the judgements until then |
| `DanOverlayGameplay.txt` | Etterna | A play starts and ends | `playing`, `started`, `music_seconds`, `rate`, `play` |
| `DanOverlayHits.txt` | Etterna | While you play, if wanted | One line at most every 0.35 s |
| `DanOverlayEval.txt` | Etterna | Score screen | `accuracy`, `wife_grade`, `judge`, `osu`, `failed` |

`DanOverlayHits.txt` starts with `hits play=<id> judge=<4-9>`; the `play` is the same as in `DanOverlayGameplay.txt`, so the counts of an old play are never taken for the new one. Then each line has the six counts so far (300g, 300, 200, 100, 50, miss) and Etterna's percentage:

```text
hits play=1798500000-4821 judge=5
12 5 0 0 0 0 99.1204
31 11 1 0 0 0 97.8841
```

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
* **Results**: Wife% with the active judge (J4 to J9), pass or fail, the grade of the game (`D` to `AAAAA`) and, in the skins *Pulse* and *Course*, the dan you played at. If you change the judge on the score screen, the result follows it.
* **Live performance**: the skin *Course* shows your percentage, grade, judge and the dan you are playing at during the song.
* **Overlay Adaptation**: $OD$ is left out under Etterna, and the star rating is Sunny's. The density graph, the pulses and the audio visualizer work as in osu!.
* **After an update of DanOverlay**, restart Etterna once: the game reads the Lua files when it loads the theme.

---

## 4. Live performance

Turn it on in *Settings > Visual > Live performance* (skin 14, *Course*). It is on by default.

### The same dan as in osu!

Etterna's percentage cannot be compared with osu!'s: Wife3 takes points away from the first milliseconds, and every judge is stricter than the one before. The **same play**, measured on 142 real replays, is worth:

| osu!mania (OD 8) | J4 | J5 | J6 | J7 |
| :---: | :---: | :---: | :---: | :---: |
| 95% | 88.5% | 85.2% | 79.6% | 69.5% |
| **96%** | **91.0%** | **88.1%** | **82.4%** | **72.8%** |
| 97% | 93.5% | 91.5% | 87.5% | 80.0% |
| 98% | 95.5% | 93.9% | 90.5% | 84.6% |

So the percentage is only shown. For the dan, each note is judged again by its **milliseconds**, with the windows of osu!mania at OD 8, which is also the OD that DanOverlay gives to a simfile:

| Offset | Up to 16 ms | 40 ms | 73 ms | 103 ms | 127 ms | More, or missed |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Counts as | 300g | 300 | 200 | 100 | 50 | miss |

The result goes through the same formula as in osu!. The same hits are worth the same dan in both games, and changing the judge changes your percentage but not your dan.

**Long notes** are the exception: Etterna judges the start of a hold and whether you let it go, and osu!mania also how you release it. A hold that was let go counts as a 50 here. On charts full of long notes the dan is less exact.

### What it costs

| | |
| :--- | :--- |
| For each note | A few comparisons and six numbers, about 2 millionths of a second. Nothing is kept of a note |
| On the disk | One line of about 25 bytes added to a file that stays open, at most every 0.35 s. No copies and no renames |
| Memory in Etterna | Less than 20 KB of Lua, and the 64 KB buffer of the open file, until the song ends |
| In DanOverlay | Only the new bytes are read, and only the last line is kept |
| With the option off | Nothing: the bridge does not listen to the notes |

Etterna has no pauses, so the live view does not show any.

---

## 5. Troubleshooting & Bug Reporting

> [!IMPORTANT]
> **Bug Reporting & Support:**  
> If you experience any theme-specific integration issues, if the automatic installer didn't inject the lines into your custom theme, or if you find any parsing anomalies with specific `.sm`/`.ssc` charts, please report them directly via Discord DM to **`agent_ale`** (or open an issue on the GitHub repository) with:
> - Your active Etterna theme name.
> - The song / simfile `.sm` / `.ssc` name.
> - Any relevant logs from DanOverlay or the Etterna console.

---

## 6. Acknowledgements & Credits

- **[JoseMGS3/DanielEtterna](https://github.com/JoseMGS3/DanielEtterna) by JoseMGS3** — Special thanks and credits for sharing his codebase, providing valuable knowledge, and serving as the primary architectural reference and inspiration for the Etterna Lua theme bridge connection mechanism.



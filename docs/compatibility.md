# DanOverlay without a window: OBS, tosu and Linux

DanOverlay can show its skins anywhere a web page can be shown: an OBS
**Browser source**, the **tosu** overlay system (including tosu's in-game
overlay on Windows), or a normal browser tab. The same program runs on
**Windows and Linux**, and the estimation engine is exactly the same one the
window uses.

To connect tosu, OBS or the window step by step, with pictures, see the
[guide](../src/01_overlay_ui/web_compat/README.md). This page has the details.

## How it works

```
tosu ──► DanOverlay (Python engine, unchanged) ──► local web server :24051
                                                    ├─► the window (Windows and Linux)
                                                    ├─► OBS Browser source
                                                    ├─► tosu overlay (tosu_overlay/DanOverlay)
                                                    └─► any browser tab
```

* The web server is started by the app itself, with the window (the default on
  Linux) or without it (`--no-window`).
* It serves the same skin files the window loads. A small script,
  `src/01_overlay_ui/web_compat/shim.js`, is injected into each page so the
  skins see the same `pywebview.api` and receive the same payloads as in the
  window, over Server-Sent Events. The skins are not modified.
* Every connected page gets the same data at the same time.

## For users: one click

* **Windows:** double-click `DanOverlay.exe`, as always. The first time, the
  setup page opens in the browser (`http://127.0.0.1:24051/__compat/panel.html`).
  At the top, the selected map with its dan and a button for its chart. Below,
  one tab each for **tosu**, **OBS** and the **window**, with what it is doing
  now ("Showing now" comes from the pages that are really open), and
  **Settings** (starting, updates). Only the chosen tab is on screen; its three
  connection steps fold once it has shown DanOverlay. `#tosu`, `#obs`,
  `#startup` (the window), `#settings` and `#updates` open a tab directly.
  It has:
  * the OBS link, built from three choices (skin, background, scaling), with a Copy button;
  * **Install in tosu**: copies the overlay into tosu's `static` folder, found
    with tosu's own rules (next to the running `tosu.exe`, `STATIC_FOLDER_PATH`
    in `tosu.env`, else `./static`). It turns into "Update" when a newer
    version is bundled, and the program renews that copy by itself the next
    time it runs next to tosu (tosu keeps your choices in its own `settings`
    folder, so they stay);
  * **Show DanOverlay in**: the window, OBS / tosu, or both. It changes at once,
    without restarting, and is kept for the next start. The window's own
    settings have the same three buttons and **Open the control panel**, which
    turns OBS / tosu on again (`src/01_overlay_ui/live_session.py`);
  * **Start DanOverlay automatically when I log in**: a per-user startup entry
    (`HKCU\...\Run`; nothing system-wide), started with `--autostart`, which
    never opens the browser;
  * **Open this page when DanOverlay starts without a window**.
* **Linux:** extract `DanOverlay-<version>-linux-x64.tar.gz` and double-click
  `DanOverlay`. Its window opens and, the first time, the same page, with an extra button: **Add DanOverlay to
  the applications menu** (`~/.local/share/applications`). "Start when I log
  in" uses `~/.config/autostart`. On Linux, tosu's overlays live in
  `~/.local/share/tosu/static` unless `~/.config/tosu/tosu.env` says otherwise.

These choices are kept in `compat.json`, next to `settings.json`. overlay.js
rewrites `settings.json` as a whole, so extra keys there would be lost.

## Size and scaling in OBS / tosu

In the app every skin lives in a window of its own size. In a browser source
the same happens: the page is a "stage" that holds the skin in a window-sized
frame instead of laying it out again over the whole source
(`web_compat/stage.html`). The OBS menu and tosu offer two sizes, Locked and
Free:

| Mode | URL | What happens |
|---|---|---|
| Locked (OBS default) | `?scale=locked` | the aspect ratio is fixed and the window grows to fit the source, centred; overlay.js raises its own zoom, as when you press the resize key in the app, so the layout stays the same and gains resolution |
| Free | `?scale=fill` | the Locked picture stretched to the whole source, like stretching an image: the layout never changes, only its proportions |
| (a plain browser tab) | (nothing) | the window has the size the skin asks for (`set_window_size`, the sizes in `skin_dimensions.json`), in the top-left corner, exactly as in the app |

The source's size is set in OBS with the Browser source's Width and Height.
Dragging its red frame in OBS scales the finished picture, whatever the mode.

Pressing the resize key inside the page still switches modes, as in the app.

### tosu: changes made in Interact reach every copy, live

tosu can show the overlay in several places at once: in-game, in its dashboard,
and in the Interact window. A skin or scaling picked inside one of them (right
click → settings, the resize key, or the FREE/LOCKED button on hover) goes to
all the others without reloading by hand:

* the page tells the loader (`tosu_overlay/DanOverlay/index.html`), which
  stores it as the overlay's tosu setting (`saveSettings` on tosu's commands
  socket); tosu saves it and relays it (`updateSettings`) to every other copy;
* with "Same as DanOverlay", the skin follows the app's own setting instead,
  pushed by DanOverlay to every open page as soon as it is saved;
* a scaling change is applied in place; a skin change reloads that copy
  without its intro screens.

Outside drop shadows and glows (skins 10 and 11) are removed in every browser
source (`web_compat/browser.css`): over the game they looked like a dark halo.
The desktop window keeps them.

## Running it

| | Command |
|---|---|
| Windows, as chosen in the setup page (no window at first) | `DanOverlay.exe` |
| Windows, with the window | `DanOverlay.exe --window` |
| Windows, no window | `DanOverlay.exe --no-window` |
| Linux | `./DanOverlay` |
| From source | `python src/01_overlay_ui/main.py [--no-window]` |

With no option, a launch follows the setup page's choice (Windows default:
no window; Linux: window). Options: `--port N` (default 24051, or
`DANOVERLAY_PORT`), `--host ADDR` (default `127.0.0.1`; use `0.0.0.0` only to
reach it from another PC), `--no-server` (window only), `--open` / `--no-open`
(the setup page), `--autostart` (used by the login entry: never opens it).
Without a window and without a console (double-click), the setup page opens
unless that option is off.

Without a window, stop it with Ctrl+C or the **Stop** button of the panel. If
the port is already taken, the `.exe` says so in a message box.

## URLs

| URL | Shows |
|---|---|
| `http://127.0.0.1:24051/` | the skin chosen in DanOverlay, and it keeps following it when you change it (from the window, the panel or a tab) |
| `http://127.0.0.1:24051/ui-9/index.html` | a fixed skin (`/index.html` is skin 1, `/ui-N/index.html` skin N) |
| add `?transparent=text` | text only: no map background, and the skins' panels and glows are removed too (`?transparent=1`, without the map but with the panels, still works for old links) |
| `http://127.0.0.1:24051/__compat/panel.html` | every skin with its URLs and OBS size |

Two OBS sources can show two different skins at once.

### OBS

Add a **Browser source**, paste a URL from the table, and set the width and
height shown in the panel (the skin's largest layout; smaller layouts leave the
rest of the source transparent). OBS draws transparent pages over the scene.
The setup page's OBS tab has a live preview (only the open tab's runs, and it
pauses while the page is hidden; in the OBS dock it is off until you turn it
on) and, under **Fine-tune**, the overlay's own settings for the chosen skin:
background blur and brightness, logo, dan size and that skin's extras. They are
the same settings as the window's. The skin pictures are in
`src/01_overlay_ui/web_compat/skins/N.webp` (a new skin needs its own).

### tosu

Copy `tosu_overlay/DanOverlay` (shipped as `dist/tosu_overlay/DanOverlay`) into
tosu's `static` folder. By default its setting **Settings from** is "DanOverlay's
setup page": it shows `/tosu`, which follows the tosu menu of the setup page
(skin, background, format, size, when it shows, live preview, the skin's own
settings), live, like `/obs` follows the OBS menu. With "These settings" it
uses the ones in tosu's dashboard instead:
skin (or "Same as DanOverlay"), background (text only or map background; an
older "Transparent" choice shows as text only), and the DanOverlay address/port. It is a small
loader: it shows the overlay served by the DanOverlay app and, when the app is
not running, a short message until it is.

* tosu's in-game overlay exists on Windows only (a tosu limitation).
* On Linux, play with DanOverlay's own window (below) and stream with OBS.

## Linux

Which distributions work, and from which version, is in
[the README](../README.md#windows-and-linux).

* The window is a small Qt program carried by the build
  (`src/01_overlay_ui/qt_window.py`), in a process of its own that shows the
  local server's pages one to one. **Tab** pins it: on X11 and XWayland it
  leaves the window manager's care, because a full-screen game covers windows
  that only ask to stay above. It then has no title bar; a small bar with Unpin
  and Close shows under the mouse. Its place and the pin are remembered.
  Closing it closes DanOverlay. Opening DanOverlay again brings it forward.
  On a Wayland session without XWayland it works as a normal window, but
  nothing can put itself on top.
* If the graphics driver brings the window down it opens again without the
  graphics card; if that fails too, a Chrome / Chromium / Brave / Edge app
  window is used, and otherwise the setup page opens. The reason is in
  `~/.config/DanOverlay/window.log`.
* osu! data comes from tosu, which runs on Linux (osu!stable through Wine /
  osu-winello, osu!lazer AppImage or Flatpak).
* The selected `.osu` is read from the path tosu reports. When that path is
  not readable from DanOverlay (an unusual Wine prefix, a sandboxed folder),
  the same file is fetched from tosu (`/files/beatmap/file`), checked against
  the map's md5 and cached in the temp folder; the engine reads identical bytes.
* QSR (display only) uses the portable `qsr.dll` with an installed .NET 8
  runtime, like on Windows. `./build_linux.sh --qsr-self-contained` bundles a
  self-contained QSR instead (+~70 MB, no .NET needed); `--no-qsr` leaves it out.
* The engine binaries are built natively: `tools/msd` (the engine's MinaCalc,
  source of `tools/bin/msd.exe`), `tools/msd527` and QSR. `build_linux.sh`
  builds everything into one executable.
* From source on Linux, run `./build_linux.sh` once: it also builds the
  binaries into `tools/bin/linux-x64/`, where `python src/01_overlay_ui/main.py`
  finds them (they are not tracked: a binary built on a newer glibc would not
  run on older distributions).
* Settings live in `~/.config/DanOverlay/settings.json`.
* Memory: 12 s after the last map, DanOverlay pages itself out (`memory_saver.py`),
  like it empties its working set on Windows. With zram, or swap on an SSD, "OBS /
  tosu" rests at about 30 MB instead of about 90; what is needed comes back by
  itself. Without swap, or with it on a hard disk, only the program's code leaves
  the memory. `DANOVERLAY_PAGE_OUT=0` turns it off, `1` forces it.
* The audio visualizer, and the pulses that follow the audio, use the system `ffmpeg`:
  the download does not carry one.
* Etterna is looked for in `~/.etterna*`, portable folders and Wine, and its themes
  are bridged by themselves when the folder can be written.
* Build on an older distribution (for example Ubuntu 22.04) so the executable
  runs on Ubuntu/Pop!_OS 22.04+, Debian 12+, Fedora/Nobara, Arch/CachyOS and
  Mint 21+: an executable runs on the glibc it was built with or newer. A build
  made on WSL with Ubuntu 26.04 needs glibc 2.38 (Ubuntu 24.04, Mint 22, Fedora 39,
  Debian 13 or newer). `build_linux.sh` prints the oldest glibc the result runs
  on, and stops when a library would ask for more than 2.38.
* The window needs Qt's system libraries on the building computer: the script
  lists the missing ones. It makes the download about 190 MB.

## Proving that nothing moved

`tools/compat/` holds the checks used for this work. They observe the engine and
never change it.

* `engine_reference.py run` runs `pipeline.analyze_map` over a list of charts
  and stores every returned field at full precision, with hashes of the
  engine, config and binaries that produced it. `compare` diffs two snapshots
  field by field.
* `msd_parity.py` feeds every chart to two MinaCalc binaries and compares their
  raw output byte for byte (used to rebuild `msd.exe` and to check Linux).
* `mock_tosu.py` stands in for tosu (maps, mods, overlay folder, settings
  socket) to test without osu!.

Results on the 1382 benchmark charts (ISOR and Legacy, every field):

| Check | Result |
|---|---|
| Windows, two runs | 1382 / 1382 identical (the engine is deterministic) |
| Rebuilt `msd` vs `msd.exe` (1390 charts × 3 rates) | 4170 / 4170 byte-identical |
| Linux vs Windows, NM | 1382 / 1382 identical |
| Linux vs Windows, HT and DT | 1378 / 1382 identical; in the other 4 only the raw `skillsets.stamina` value differs, in the 7th significant digit (e.g. 24.787634 vs 24.78763). DP, dan, sublevel and every other field are identical. |

The 4 differences come from MinaCalc itself: it calls the C math library
(`pow`, `log`, `erf`), whose last bit is not the same on Windows (MSVC) and
Linux (glibc). No Linux build can reproduce the Windows library bit for bit:
glibc's `powf` differs from Windows' on 0.07 % of all floats. None of these
differences reached an estimate on the 2 × 1382 HT/DT runs.

When the engine changes, regenerate the reference before comparing.

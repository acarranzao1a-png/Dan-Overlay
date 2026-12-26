# DanOverlay in tosu, in OBS and in its window

How to put DanOverlay on screen, step by step, and how to change how it looks.

**You connect each place once. After that, everything is changed in DanOverlay's own panel** and shows up right away: nothing to reinstall, nothing to restart, and no need to open the settings of tosu or OBS.

| | Best for | Windows | Linux |
| :--- | :--- | :---: | :---: |
| [**tosu**](#tosu-while-you-play) | Playing osu! | ✅ inside the game | ✅ reads osu! for the window and OBS |
| [**OBS**](#obs-while-you-stream) | Streaming and recording | ✅ | ✅ |
| [**Window**](#window-on-your-desktop) | Etterna, a second monitor, playing on Linux | ✅ | ✅ |

You can use one, two or all of them at the same time.

- [The control panel](#the-control-panel)
- [tosu, while you play](#tosu-while-you-play)
- [OBS, while you stream](#obs-while-you-stream)
- [Window, on your desktop](#window-on-your-desktop)
- [Changing how it looks](#changing-how-it-looks)
- [If something does not work](#if-something-does-not-work)

## The control panel

It opens in your browser the first time you run DanOverlay. It is always at this address while DanOverlay runs:

```
http://127.0.0.1:24051/__compat/panel.html
```

At the top you see the selected map and its dan. Below, a card for each place, which also says what it is doing. Click one to see its steps and its options.

## tosu, while you play

DanOverlay shows **inside osu!**. You need [tosu](https://tosu.app), the program that reads osu!.

<p align="center">
  <img src="../../../docs/assets/screens/panel-tosu.webp" alt="Control panel, tosu tab, with its three steps" width="820">
</p>

1. **Open tosu** next to osu!. The panel finds it by itself and marks the step as done.
2. **Press Install in tosu.** That is all: DanOverlay keeps that copy up to date from then on.
3. **Put it over the game.**
   - Press **Open tosu's dashboard** (`http://127.0.0.1:24050`).
   - Turn on **Settings → Overlay → In-Game Overlay**.
   - In osu!, press <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>Space</kbd> to open tosu's editor, add **DanOverlay** and place it where you like.

This is how it looks in tosu's own list once it is installed:

<p align="center">
  <img src="../../../docs/assets/screens/tosu-dashboard.webp" alt="DanOverlay in tosu's dashboard" width="720">
</p>

**You can leave its Settings button alone.** DanOverlay takes its look from the panel, not from there.

**On Linux**, do steps 1 and 2 only if you want it in tosu's own pages. tosu's in-game overlay is [Windows only for now](https://github.com/tosuapp/tosu#in-game-overlay), so to play use the [window](#window-on-your-desktop) over the game. tosu still has to be open: it tells DanOverlay which map you are on.

## OBS, while you stream

<p align="center">
  <img src="../../../docs/assets/screens/panel-obs.webp" alt="Control panel, OBS tab, with its three steps" width="820">
</p>

1. **Press Copy.** The link is always the same: `http://127.0.0.1:24051/obs`
2. **Add a Browser source.** In OBS, under **Sources**, press **+**, choose **Browser** and paste the link in **URL**.
3. **Give it its size:** Width **800** and Height **450**. That fits every skin. Press OK, then move it and resize it as you like.

When OBS is showing it, the panel says so and folds the steps:

<p align="center">
  <img src="../../../docs/assets/screens/panel-connected.webp" alt="The panel says that OBS is showing DanOverlay" width="820">
</p>

From here on you do not need the properties of the source again, not even to change the skin while you are live.

**Do you want the options inside OBS?** At the end of the OBS tab, open **Want these choices inside OBS?** and copy its link. In OBS, go to **Docks → Custom Browser Docks**, write any name, paste the link and press Apply.

## Window, on your desktop

A normal window that you can move anywhere. It is the one for **Etterna**, which has no in-game overlay yet, and for playing on **Linux**.

<p align="center">
  <img src="../../../docs/assets/screens/panel-window.webp" alt="Control panel, Window tab: what is on, and the keys of the window" width="820">
</p>

1. In the **Window** tab, choose **Everything** (window, tosu and OBS) or **Only the window**. It opens at once.
2. Press <kbd>Tab</kbd> on it to keep it on top of the game. Press it again to let it go.
3. Play in **windowed or borderless** mode: in exclusive full screen a window cannot be seen over the game.

To close it, choose **Only tosu and OBS**, the lightest option.

## Changing how it looks

All of this is in the panel, below the steps. tosu and OBS each have their tab, so they can look different, and there is a live preview.

<p align="center">
  <img src="../../../docs/assets/screens/panel-options.webp" alt="Live preview, background, when it shows, format, size and dan scale" width="820">
</p>

| Option | What it does |
| :--- | :--- |
| **Background** | Only the text over the game, or a card with the map's picture |
| **When it shows** | Always, choosing songs and playing, or only while playing |
| **Format** | The skin's normal or wide format, in the skins that have both |
| **Size** | **Locked** keeps its shape, **Free** fills the whole source |
| **Dan scale** | Reform, Celestial or Signicial. It is the same everywhere |

These are the three looks of the Course skin over a game:

<table>
  <tr>
    <td align="center"><img src="../../../docs/assets/screens/obs-text-only.webp" alt="Text only, over a game" width="820"><br><sub><b>Text only</b>: letters and numbers, with the game behind</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="../../../docs/assets/screens/obs-map.webp" alt="With the map's picture, over a game" width="820"><br><sub><b>Map</b>: a card with the map's own picture</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="../../../docs/assets/screens/obs-wide.webp" alt="Wide format, over a game" width="820"><br><sub><b>Wide</b> format</sub></td>
  </tr>
</table>

### Skins

Click one and it changes at once. **Same as the window** follows the skin of the window.

<p align="center">
  <img src="../../../docs/assets/screens/panel-skins.webp" alt="The 15 skins in the panel" width="820">
</p>

### Extra options

Each skin has its own. Press **Show options** above the skins. These are shared by the window, OBS and tosu: change them once and they change everywhere.

<table>
  <tr>
    <td align="center"><img src="../../../docs/assets/screens/panel-extra.webp" alt="Extra options of the Course skin" width="820"><br><sub><b>Course</b></sub></td>
  </tr>
  <tr>
    <td align="center"><img src="../../../docs/assets/screens/panel-extra-josh.webp" alt="Extra options of Josh type shit v2" width="820"><br><sub><b>Josh type shit v2</b>: sizes, pulse, drop effect and marathon mode</sub></td>
  </tr>
</table>

With **Map** as background, some skins add more, such as its blur and brightness.

## If something does not work

- **tosu or OBS shows nothing:** DanOverlay has to be running. In the **Window** tab, check that **Only the window** is not chosen: with it, tosu and OBS are blank.
- **The panel does not find tosu:** open tosu first, and wait a few seconds.
- **A change does not reach tosu:** in tosu's dashboard, open the settings of DanOverlay and leave **Settings from** on **DanOverlay's setup page**, as it comes.
- **The window is black (Windows):** DanOverlay notices it and tries another way by itself. If it stays black, use **Is the window black?** at the end of the Window tab.
- **Still stuck?** Ask `agent_ale` on Discord or open an [issue](https://github.com/acarranzao1a-png/Dan-Overlay/issues).

Fixed links for one skin, sizes, command line and how it works inside: [docs/compatibility.md](../../../docs/compatibility.md).

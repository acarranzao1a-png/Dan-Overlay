<!--
  Template for every changelog after 4.0. Copy it to docs/changelog-X.Y.Z.md; the same text is the body of the release on GitHub.

  HOW IT IS READ
  - DanOverlay shows the first part inside the program ("Update available"). It leaves out lines that start with "# ",
    tables and everything inside <details>, so the causes and the code go there and never fill that window.
  - GitHub already lists the files to download: no table with them.
  - The logo and the title stay at the top. The program leaves them out by itself.

  HOW TO WRITE IT
  - First part: one line for each change, what the player notices, no names of files or functions. 10 lines at most.
  - Delete the groups that have nothing. Small versions may only have "Fixed".
  - One <details> for each problem, always in this order: Problem, Cause, Solution, Code, Checked.
      Problem   what was seen, and when
      Cause     why it happened, in our code or in another program (say which, and its version)
      Solution  what it does now
      Code      the lines that were wrong and the ones that fix them, only the few that matter, with the file's path
      Checked   how, with figures. If it was not tried in the real game, say so
  - Leave an empty line after <summary> and before </details>, or GitHub does not draw the text.
  - Do not write <details>, <table> or <picture> inside a <details>.
  - Never the names of the people who reported something.
-->

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-light.png">
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-dark.png">
    <img alt="DanOverlay" src="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-dark.png" width="380">
  </picture>
</p>

# DanOverlay X.Y.Z

One or two sentences: what this version is about, and whether the dan of the maps changes.

## New

- **Feature.** What it does and where it is

## Fixed

- **What failed.** How it is now

## Improved

- **What is better.** With a figure, if there is one

---

# Causes and solutions

<details>
<summary><b>1. Short name of the problem</b></summary>

**Problem.** 

**Cause.** 

**Solution.** 

**Code.** `src/path/file.py`

```diff
- the line that was wrong
+ the line that fixes it
```

**Checked.** 

</details>

# Known limits

<details>
<summary><b>What this version does not do yet</b></summary>

- 

</details>

[Every change in the code](https://github.com/acarranzao1a-png/Dan-Overlay/compare/PREVIOUS...X.Y.Z) · Questions or problems: `agent_ale` on Discord, or an [issue](https://github.com/acarranzao1a-png/Dan-Overlay/issues) · **By 8DOUL**

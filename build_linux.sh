#!/usr/bin/env bash
# build_linux.sh -- single-file Linux build of DanOverlay.
#
# The overlay runs as a small local server; the skins are shown in its own
# window (Qt, src/01_overlay_ui/qt_window.py), by OBS (Browser source), by tosu
# (tosu_overlay/DanOverlay) or by any browser.
#
#   ./build_linux.sh                  build dist/DanOverlay-<version>-linux-x64
#   ./build_linux.sh --no-qsr         build without QSR (QSR is display-only)
#   ./build_linux.sh --qsr-self-contained
#                                     bundle a self-contained QSR (+~70 MB, needs the
#                                     .NET 8 SDK to build, no .NET needed to run)
#   FFMPEG_BIN=/path/to/ffmpeg ./build_linux.sh
#                                     bundle a static ffmpeg binary (no system ffmpeg needed)
#   QT_SYSLIBS=/folder ./build_linux.sh
#                                     where the system libraries Qt needs are, when
#                                     they are not installed (see "Qt" below)
#
# QSR by default: the portable qsr.dll, used when the user has a .NET 8
# runtime, exactly like the Windows build.
#
# Portability: the executable runs on distributions whose glibc is the same
# age or newer than the one it was built on.  Build on an older base (for
# example Ubuntu 22.04) to cover
# Ubuntu/Pop!_OS 22.04+, Debian 12+, Fedora/Nobara, Arch/CachyOS, Mint 21+.
#
# Needs: python3 (3.10+) with venv, a Rust toolchain (cargo) and a C++
# compiler + libclang for the MinaCalc binaries, and optionally the .NET 8 SDK
# for QSR.  Nothing in the engine is changed: msd is built from tools/msd,
# which reproduces tools/bin/msd.exe byte for byte (tools/compat/msd_parity.py).

set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
ROOT="$(pwd)"

# The version lives in src/platform_compat.py: the updater compares it with the release tag.
APP_VERSION="$(sed -n 's/^APP_VERSION = "\(.*\)".*/\1/p' src/platform_compat.py)"
[[ -n "$APP_VERSION" ]] || { echo "APP_VERSION not found in src/platform_compat.py"; exit 1; }
TAG="linux-$(uname -m | sed 's/x86_64/x64/;s/aarch64/arm64/')"
NAME="DanOverlay-${APP_VERSION}-${TAG}"
BIN_DIR="tools/bin/${TAG}"
VENV=".venv-linux"
WITH_QSR=1
QSR_SELF_CONTAINED=0
for arg in "$@"; do
  case "$arg" in
    --no-qsr) WITH_QSR=0 ;;
    --qsr-self-contained) QSR_SELF_CONTAINED=1 ;;
    *) echo "unknown option: $arg"; exit 2 ;;
  esac
done

[[ "$(uname -s)" == "Linux" ]] || { echo "This script is for Linux."; exit 1; }
# The interpreter to build with; PYTHON=python3.13 ./build_linux.sh picks another one.
PY="${PYTHON:-python3}"
command -v "$PY" >/dev/null || { echo "$PY is required"; exit 1; }
"$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' || {
  echo "Python 3.11 or newer is required (numpy 2.4.2, the version the engine was verified with)."
  echo "Example: PYTHON=python3.13 ./build_linux.sh"
  exit 1
}

echo "== Python environment ($VENV)"
if [[ ! -x "$VENV/bin/python" ]]; then
  "$PY" -m venv "$VENV" || { echo "Install the venv module (e.g. sudo apt install python3-venv)"; exit 1; }
fi
"$VENV/bin/python" -m pip install -q --upgrade pip
"$VENV/bin/python" -m pip install -q -r src/04_packaging_and_launch/requirements-linux.txt

echo "== Qt (the window)"
QT_DIR="$("$VENV/bin/python" -c 'import PySide6, os; print(os.path.dirname(PySide6.__file__))')"
[[ -n "${QT_SYSLIBS:-}" ]] && export LD_LIBRARY_PATH="$QT_SYSLIBS${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
# What the window needs from this system has to be here to go into the build.
QT_MISSING="$(ldd "$QT_DIR/Qt/lib/libQt6WebEngineCore.so.6" "$QT_DIR/Qt/plugins/platforms/libqxcb.so" \
  | awk '/not found/ {print $1}' | sort -u | tr '\n' ' ')"
if [[ -n "$QT_MISSING" ]]; then
  echo "Missing system libraries for the window: $QT_MISSING"
  echo "On Ubuntu / Debian: sudo apt install libxcb-cursor0 libnss3 libxkbcommon-x11-0 libasound2t64 \\"
  echo "  libxcomposite1 libxdamage1 libxrandr2 libxtst6 libxkbfile1 libegl1 libgl1 libgbm1 \\"
  echo "  libxcb-icccm4 libxcb-keysyms1 libxcb-shape0 libxcb-image0 libxcb-render-util0 libxcb-randr0 \\"
  echo "  libxcb-xkb1 libdbus-1-3 libfontconfig1   (libasound2 before Ubuntu 24.04)"
  exit 1
fi
# Not used by the window: developer tools, other languages, QML modules, the
# plugins for other kinds of screens, printing and GTK.
rm -rf -- "$QT_DIR/Qt/qml" "$QT_DIR"/Qt/plugins/{egldeviceintegrations,generic,printsupport,qmltooling,position,networkinformation}
rm -f -- "$QT_DIR"/Qt/plugins/platformthemes/libqgtk3.so \
  "$QT_DIR"/Qt/plugins/platforms/libq{eglfs,linuxfb,minimal,minimalegl,vkkhrdisplay,vnc}.so
rm -f -- "$QT_DIR"/Qt/resources/qtwebengine_devtools_resources*.pak "$QT_DIR"/Qt/translations/*.qm
find "$QT_DIR/Qt/translations/qtwebengine_locales" -name '*.pak' ! -name 'en-US.pak' -delete

echo "== Native binaries (MinaCalc + ISOR Rewrite core) -> $BIN_DIR"
mkdir -p "$BIN_DIR"
if command -v cargo >/dev/null || [[ -x "$HOME/.cargo/bin/cargo" ]]; then
  CARGO="$(command -v cargo || echo "$HOME/.cargo/bin/cargo")"
  "$CARGO" build --release --quiet --manifest-path tools/msd/Cargo.toml
  cp tools/msd/target/release/msd "$BIN_DIR/msd"
  "$CARGO" build --release --quiet --manifest-path tools/msd527/Cargo.toml
  cp tools/msd527/target/release/msd527 "$BIN_DIR/msd527"
  if [[ -f src/08_isor_engine/isor_core/rust_core/Cargo.toml ]]; then
    "$CARGO" build --release --quiet --manifest-path src/08_isor_engine/isor_core/rust_core/Cargo.toml
    cp src/08_isor_engine/isor_core/rust_core/target/release/libisor_v4_core.so "$BIN_DIR/libisor_v4_core.so"
  fi
elif [[ -x "$BIN_DIR/msd" ]]; then
  echo "   cargo not found: using the prebuilt binaries already in $BIN_DIR"
else
  echo "cargo (Rust) is required to build the native binaries (https://rustup.rs)"
  exit 1
fi
chmod +x "$BIN_DIR"/msd "$BIN_DIR"/msd527 2>/dev/null || true

ISOR_NATIVE_ARGS=()
if [[ -f "$BIN_DIR/libisor_v4_core.so" ]]; then
  ISOR_NATIVE_ARGS+=(--add-binary "$ROOT/$BIN_DIR/libisor_v4_core.so:isor_core")
fi

FFMPEG_ARGS=()
BUNDLED_FFMPEG="${FFMPEG_BIN:-}"
if [[ -z "$BUNDLED_FFMPEG" && -f "$BIN_DIR/ffmpeg" ]]; then
  BUNDLED_FFMPEG="$BIN_DIR/ffmpeg"
fi
if [[ -n "$BUNDLED_FFMPEG" && -f "$BUNDLED_FFMPEG" ]]; then
  chmod 755 "$BUNDLED_FFMPEG" 2>/dev/null || true
  echo "== Bundling static ffmpeg: $BUNDLED_FFMPEG"
  FFMPEG_ARGS+=(--add-binary "$BUNDLED_FFMPEG:.")
  FFMPEG_NOTE="ffmpeg is bundled inside this build (no system install required)."
else
  FFMPEG_NOTE="Optional: install ffmpeg from your distribution for the audio visualizer."
fi

QSR_NOTE="Optional: install a .NET 8 runtime for Quaver Skill Rating (QSR)."
if [[ "$WITH_QSR" == 1 && "$QSR_SELF_CONTAINED" == 1 ]]; then
  QSR_NOTE="Quaver Skill Rating (.NET 8) is bundled inside this build (no .NET install required)."
fi

QSR_ARGS=()
if [[ "$WITH_QSR" == 1 ]]; then
  if [[ "$QSR_SELF_CONTAINED" == 1 ]]; then
    command -v dotnet >/dev/null && dotnet --list-sdks 2>/dev/null | grep -q '^8\.' || {
      echo "--qsr-self-contained needs the .NET 8 SDK"; exit 1; }
    echo "== QSR (self-contained)"
    dotnet publish tools/qsr/qsr.csproj -c Release -r "${TAG}" --self-contained true \
      -p:PublishSingleFile=true -p:IncludeNativeLibrariesForSelfExtract=true \
      -o "$BIN_DIR/qsr" >/dev/null
    rm -f "$BIN_DIR/qsr/qsr.pdb"
  fi
  if [[ "$QSR_SELF_CONTAINED" == 1 && -x "$BIN_DIR/qsr/qsr" ]]; then
    # Self-contained Linux build: runs without .NET installed.
    chmod 755 "$BIN_DIR/qsr/qsr" 2>/dev/null || true
    QSR_ARGS+=(--add-binary "$ROOT/$BIN_DIR/qsr/qsr:qsr")
  else
    # Only the portable .NET files (no Windows qsr.exe): used through an
    # installed .NET 8 runtime, exactly like the Windows build.
    echo "   no self-contained QSR: bundling the portable qsr.dll (needs a .NET 8 runtime)"
    for f in qsr.dll Quaver.API.dll DeepCloner.dll qsr.deps.json qsr.runtimeconfig.json; do
      QSR_ARGS+=(--add-data "$ROOT/tools/bin/qsr/$f:qsr")
    done
  fi
fi

echo "== PyInstaller"
SEP=":"
# Pieces of the libraries that come along and nothing calls (the same in build.bat).
UNUSED=(
  setuptools _distutils_hack pkg_resources PyInstaller altgraph pefile
  ordlookup win32ctypes jinja2 markupsafe pydoc pydoc_data
  doctest pdb unittest _pyrepl curses asyncio
  multiprocessing psutil threadpoolctl charset_normalizer PIL.AvifImagePlugin PIL._avif
  PIL.ImageCms PIL._imagingcms PIL.ImageFont PIL._imagingft PIL.ImageTk PIL._imagingtk
  PIL.ImageDraw numpy.f2py numpy.testing numpy.random
)
SPEC_DIR="$ROOT/build/spec-linux"
mkdir -p "$SPEC_DIR"
# --runtime-tmpdir: it unpacks about 450 MB while it runs, and /tmp is memory on
# many distributions; /var/tmp is on disk.
"$VENV/bin/python" -m PyInstaller.utils.cliutils.makespec \
  --onefile \
  --name "$NAME" \
  --specpath "$SPEC_DIR" --runtime-tmpdir /var/tmp \
  --optimize 1 \
  --add-data "$ROOT/src/01_overlay_ui/web${SEP}web" \
  --add-data "$ROOT/src/01_overlay_ui/web_compat${SEP}web_compat" \
  --add-data "$ROOT/tosu_overlay/DanOverlay${SEP}tosu_overlay/DanOverlay" \
  --add-data "$ROOT/config${SEP}config" \
  --add-data "$ROOT/src/02_runtime_bridge/etterna/bridges${SEP}bridges" \
  --add-data "$ROOT/src/02_runtime_bridge/etterna/bridges${SEP}src/02_runtime_bridge/etterna/bridges" \
  --add-binary "$ROOT/$BIN_DIR/msd${SEP}." \
  --add-binary "$ROOT/$BIN_DIR/msd527${SEP}." \
  "${ISOR_NATIVE_ARGS[@]}" \
  "${FFMPEG_ARGS[@]}" \
  "${QSR_ARGS[@]}" \
  --paths "$ROOT/src" --paths "$ROOT/src/01_overlay_ui" --paths "$ROOT/src/02_runtime_bridge" \
  --paths "$ROOT/src/02_runtime_bridge/etterna" --paths "$ROOT/src/03_engine_reference" \
  --paths "$ROOT/src/07_model" --paths "$ROOT/src/08_isor_engine" --paths "$ROOT/src/09_isor_7k_engine" --paths "$ROOT/src/10_chart_type" \
  --hidden-import sr_core --hidden-import sr_core.algorithm --hidden-import sr_core.osu_file_parser \
  --hidden-import events --hidden-import contracts --hidden-import tosu_source --hidden-import osu_clients \
  --hidden-import analysis_coordinator --hidden-import extra_scores --hidden-import map_pace --hidden-import map_format --hidden-import bridge --hidden-import audio_service \
  --hidden-import chart_export --hidden-import web_server --hidden-import headless_host --hidden-import live_session --hidden-import memory_saver --hidden-import cover_watch --hidden-import app_window --hidden-import qt_window \
  --hidden-import audio_visualizer --hidden-import course_data --hidden-import live_levels \
  --hidden-import platform_compat --hidden-import error_report --hidden-import updater --hidden-import shortcuts --hidden-import stage_marks --hidden-import parser --hidden-import validator \
  --hidden-import feature_extractor --hidden-import primary_sr_bridge --hidden-import classifier \
  --hidden-import rhythm_profile --hidden-import rank_engine --hidden-import minacalc_estimator \
  --hidden-import minacalc_bridge --hidden-import celestial_estimator \
  --hidden-import signicial_estimator --hidden-import shoegazer_estimator \
  --hidden-import ln_course_estimator --hidden-import display_scores --hidden-import resource_path \
  --hidden-import isor_engine --hidden-import isor_core --hidden-import isor_core.engine \
  --hidden-import isor_core.chart_parser --hidden-import isor_core.motor_physics \
  --hidden-import isor_core.residual_encoder --hidden-import isor_core.power_duration \
  --hidden-import isor_core.native_bridge \
  --hidden-import isor_7k_engine --hidden-import isor_7k_core --hidden-import isor_7k_core.engine \
  --hidden-import isor_7k_core.chart_parser --hidden-import isor_7k_core.motor_physics \
  --hidden-import isor_7k_core.native_bridge \
  --hidden-import chart_type --hidden-import chart_patterns \
  --hidden-import etterna --hidden-import etterna.sm_parser \
  --hidden-import etterna.etterna_source --hidden-import etterna.etterna_installer \
  --collect-binaries numpy \
  --hidden-import PySide6.QtWebEngineWidgets --hidden-import PySide6.QtWebChannel \
  --exclude-module webview --exclude-module pythonnet --exclude-module clr_loader \
  --exclude-module pandas --exclude-module scipy --exclude-module sklearn \
  --exclude-module matplotlib --exclude-module IPython --exclude-module pytest \
  --exclude-module tkinter \
  "${UNUSED[@]/#/--exclude-module=}" \
  "$ROOT/src/01_overlay_ui/main.py"
# Never ours, always those of each computer: the graphics libraries (they belong
# to its driver) and the base of any desktop (glib, sound, dbus).  Ours would
# also ask for a system as new as the one this was built on.
"$VENV/bin/python" - "$SPEC_DIR/$NAME.spec" <<'EOF'
import sys
path = sys.argv[1]
spec = open(path, encoding="utf-8").read()
drop = """import os as _os
_SYSTEM = ("libgbm.so", "libdrm", "libGL", "libEGL", "libOpenGL", "libva.so", "libva-", "libvulkan", "libwayland-",
           "libglib-2", "libgobject-2", "libgio-2", "libgmodule-2", "libgthread-2", "libpcre2-8", "libmount.", "libblkid.",
           "libselinux.", "libasound.", "libdbus-1", "libsystemd.", "libudev.", "libtinfo", "libreadline", "readline.", "termios.")
a.binaries = [b for b in a.binaries if not _os.path.basename(b[0]).startswith(_SYSTEM)]
pyz = PYZ("""
assert spec.count("pyz = PYZ(") == 1, "PyInstaller writes its spec files differently now"
open(path, "w", encoding="utf-8").write(spec.replace("pyz = PYZ(", drop))
EOF
"$VENV/bin/python" -m PyInstaller --noconfirm --clean \
  --workpath "$ROOT/build/linux" --distpath "$ROOT/dist" "$SPEC_DIR/$NAME.spec"

# The oldest system it can run on (glibc).  2.38 = Ubuntu 24.04, Mint 22,
# Fedora 39, Debian 13.  Built on an older system it asks for less.
GLIBC_MIN="$("$VENV/bin/python" - "$ROOT/dist/$NAME" <<'EOF'
import os, re, subprocess, sys, tempfile
from PyInstaller.archive.readers import CArchiveReader
arc, top = CArchiveReader(sys.argv[1]), (0, "")
with tempfile.TemporaryDirectory() as d:
    path = os.path.join(d, "lib")
    for name in arc.toc:
        if ".so" not in os.path.basename(name):
            continue
        data = arc.extract(name)
        if data[:4] == b"\x7fELF":
            with open(path, "wb") as fh:
                fh.write(data)
            out = subprocess.run(["objdump", "-p", path], capture_output=True, text=True).stdout
            top = max(top, (max((int(v) for v in re.findall(r"GLIBC_2\.(\d+)", out)), default=0), os.path.basename(name)))
print(top[0], top[1])
EOF
)"
if (( ${GLIBC_MIN%% *} > ${GLIBC_LIMIT:-38} )); then
  echo "It would only start on very new systems: ${GLIBC_MIN#* } needs glibc 2.${GLIBC_MIN%% *}."
  echo "Leave that library out (above), or build on an older system. GLIBC_LIMIT=${GLIBC_MIN%% *} accepts it."
  exit 1
fi

mkdir -p dist/tosu_overlay/DanOverlay
cp tosu_overlay/DanOverlay/* dist/tosu_overlay/DanOverlay/

echo "== Release package"
# A .tar.gz keeps the executable bit (a bare download would lose it), so users
# extract it and double-click DanOverlay: nothing to type.
STAGE="dist/package-${TAG}"
rm -rf -- "$STAGE"
mkdir -p "$STAGE/DanOverlay"
cp "dist/$NAME" "$STAGE/DanOverlay/DanOverlay"
chmod 755 "$STAGE/DanOverlay/DanOverlay"
cat > "$STAGE/DanOverlay/README.txt" <<EOF
DanOverlay ${APP_VERSION} for Linux

1. Double-click "DanOverlay" (if your file manager only opens it as text:
   right-click -> Run, or "Allow executing file as program" in its properties).
2. The DanOverlay window opens. Move it anywhere, resize it by its border.
   Click it and press:
     Tab  keep it on top of the game, full screen too. It loses its title bar
          then: put the mouse on it to drag it, "Unpin" it or close it.
     R    lock its proportions
   Closing the window closes DanOverlay.
3. The first time, your browser also opens the setup page. From there:
   - copy the link for OBS (Sources -> + -> Browser),
   - "Add DanOverlay to the applications menu" and "Start when I log in"
     make it one click from then on,
   - pick "OBS / tosu" to run it without the window.

While playing, use the window: tosu's own in-game overlay exists on Windows
only. That is a limit of tosu, not a problem of your computer.

If the window does not open, the reason is in ~/.config/DanOverlay/window.log

Needs tosu running (https://tosu.app) for osu!.
${FFMPEG_NOTE}
${QSR_NOTE}
EOF
tar -C "$STAGE" -czf "dist/${NAME}.tar.gz" DanOverlay
rm -rf -- "$STAGE"

echo
echo "Build complete:"
echo "  dist/${NAME}.tar.gz   <- what users download (extract, double-click DanOverlay)"
echo "  dist/$NAME            (the same program, unpacked)"
echo "  size: $(du -h "dist/${NAME}.tar.gz" | cut -f1)"
echo "  runs on glibc 2.${GLIBC_MIN%% *} and newer"
echo "  OBS:  Browser source -> http://127.0.0.1:24051/   (the setup page builds the link)"
echo "  tosu: the setup page installs it with one button"

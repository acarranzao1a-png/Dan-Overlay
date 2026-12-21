#!/usr/bin/env bash
# build_linux.sh -- single-file Linux build of DanOverlay (no window).
#
# The overlay runs as a small local server; the skins are shown by OBS
# (Browser source), by tosu (tosu_overlay/DanOverlay) or by any browser.
#
#   ./build_linux.sh                  build dist/DanOverlay-<version>-linux-x64
#   ./build_linux.sh --no-qsr         build without QSR (QSR is display-only)
#   ./build_linux.sh --qsr-self-contained
#                                     bundle a self-contained QSR (+~70 MB, needs the
#                                     .NET 8 SDK to build, no .NET needed to run)
#   FFMPEG_BIN=/path/to/ffmpeg ./build_linux.sh
#                                     bundle a static ffmpeg binary (no system ffmpeg needed)
#
# QSR by default: the portable qsr.dll, used when the user has a .NET 8
# runtime, exactly like the Windows build.
#
# Portability: the executable runs on distributions whose glibc is the same
# age or newer than the one it was built on.  Build on an older base (for
# example Ubuntu 22.04, or the GitHub workflow in .github/workflows) to cover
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
"$VENV/bin/python" -m PyInstaller \
  --noconfirm --clean --onefile \
  --name "$NAME" \
  --specpath "$ROOT/build/spec-linux" --workpath "$ROOT/build/linux" --distpath "$ROOT/dist" \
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
  --paths "$ROOT/src/07_model" --paths "$ROOT/src/08_isor_engine" \
  --hidden-import sr_core --hidden-import sr_core.algorithm --hidden-import sr_core.osu_file_parser \
  --hidden-import events --hidden-import contracts --hidden-import tosu_source \
  --hidden-import analysis_coordinator --hidden-import bridge --hidden-import audio_service \
  --hidden-import chart_export --hidden-import web_server --hidden-import headless_host --hidden-import live_session --hidden-import app_window \
  --hidden-import audio_visualizer --hidden-import course_data \
  --hidden-import platform_compat --hidden-import error_report --hidden-import updater --hidden-import parser --hidden-import validator \
  --hidden-import feature_extractor --hidden-import primary_sr_bridge --hidden-import classifier \
  --hidden-import rhythm_profile --hidden-import rank_engine --hidden-import minacalc_estimator \
  --hidden-import minacalc_bridge --hidden-import celestial_estimator \
  --hidden-import signicial_estimator --hidden-import shoegazer_estimator \
  --hidden-import ln_course_estimator --hidden-import display_scores --hidden-import resource_path \
  --hidden-import isor_engine --hidden-import isor_core --hidden-import isor_core.engine \
  --hidden-import isor_core.chart_parser --hidden-import isor_core.motor_physics \
  --hidden-import isor_core.residual_encoder --hidden-import isor_core.power_duration \
  --hidden-import isor_core.native_bridge \
  --hidden-import etterna --hidden-import etterna.sm_parser \
  --hidden-import etterna.etterna_source --hidden-import etterna.etterna_installer \
  --collect-binaries numpy \
  --exclude-module webview --exclude-module pythonnet --exclude-module clr_loader \
  --exclude-module pandas --exclude-module scipy --exclude-module sklearn \
  --exclude-module matplotlib --exclude-module IPython --exclude-module pytest \
  --exclude-module tkinter \
  "$ROOT/src/01_overlay_ui/main.py"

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
2. Your browser opens the DanOverlay setup page. From there:
   - copy the link for OBS (Sources -> + -> Browser),
   - or press "Install in tosu",
   - "Add DanOverlay to the applications menu" and "Start when I log in"
     make it one click from then on.
3. To stop it, use "Stop DanOverlay" on that page.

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
echo "  OBS:  Browser source -> http://127.0.0.1:24051/   (the setup page builds the link)"
echo "  tosu: the setup page installs it with one button"

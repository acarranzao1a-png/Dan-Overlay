#!/usr/bin/env bash
# build_ffmpeg.sh -- the ffmpeg.exe that goes inside DanOverlay (Windows).
#
# DanOverlay only asks ffmpeg for one thing: a song, as mono 16-bit samples
# (src/01_overlay_ui/audio_visualizer.py).  The usual builds bring video, screens,
# network and hundreds of formats for it: 100 MB, unpacked at every start.  This one
# reads the audio of the files that songs come in and nothing else.  No GPL parts:
# it is LGPL 2.1 or later.
#
# Needs MSYS2 with the mingw-w64 gcc and make, and the source from
# https://ffmpeg.org/releases/ (8.1 is the one in use):
#
#   MSYSTEM=MINGW64 C:/msys64/usr/bin/bash -l tools/ffmpeg/build_ffmpeg.sh <source folder> <build folder>
#
# and copy <build folder>/ffmpeg.exe to src/01_overlay_ui/ffmpeg/.
set -euo pipefail
SRC="$(cygpath -u "$1")"; OUT="$(cygpath -u "$2")"
mkdir -p "$OUT"; cd "$OUT"

list() { local IFS=,; echo "$*"; }
# what a song may be inside: also the containers of a video used as a song
DEMUXERS=$(list mp3 ogg wav w64 aiff flac aac mov matroska flv avi asf mpegts mpegps ape wv tta au caf ac3)
DECODERS=$(list mp3float mp3 mp2float mp2 mp1float mp1 vorbis opus flac aac aac_latm alac ape wavpack tta wmav1 wmav2 wmapro ac3 eac3 \
  pcm_s16le pcm_s16be pcm_s24le pcm_s24be pcm_s32le pcm_s32be pcm_u8 pcm_s8 pcm_f32le pcm_f32be pcm_f64le pcm_alaw pcm_mulaw \
  adpcm_ms adpcm_ima_wav)
PARSERS=$(list mpegaudio vorbis opus flac aac aac_latm ac3)

"$SRC/configure" --arch=x86_64 --target-os=mingw64 \
  --disable-everything --disable-autodetect --disable-network --disable-doc --disable-debug \
  --disable-ffplay --disable-ffprobe --disable-avdevice --disable-swscale --disable-x86asm \
  --enable-w32threads --extra-ldflags=-static \
  --enable-protocol=file,pipe --enable-demuxer="$DEMUXERS" --enable-decoder="$DECODERS" --enable-parser="$PARSERS" \
  --enable-muxer=pcm_s16le --enable-encoder=pcm_s16le \
  --enable-filter=aresample,aformat,anull,atrim,abuffer,abuffersink
make -j"$(( $(nproc) / 2 ))" ffmpeg.exe
strip ffmpeg.exe
ls -la ffmpeg.exe

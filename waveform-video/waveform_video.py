#!/usr/bin/env python3
"""
waveform_video.py -- turn a WAV file into a waveform music video.

Reads a WAV file with the standard-library `wave` module, computes the
peak amplitude for each horizontal pixel column, renders PNG frames
(using its own tiny PNG encoder -- no third-party code) showing a
mirrored waveform on a dark background where the already-played part
is highlighted in a bright color, and finally stitches the frames
into an MP4 with ffmpeg (if available), muxing the original WAV in as
the audio track.

Standard library only. Requires Python 3.9+. ffmpeg is only needed
for the final MP4 step; if it is not found, the PNG frames are kept
and the exact ffmpeg command to run later is printed instead.

Usage:
    python3 waveform_video.py input.wav [output.mp4] [options]
"""

import argparse
import shutil
import struct
import subprocess
import sys
import wave
import zlib
from array import array
from pathlib import Path

# ---------------------------------------------------------------------------
# Color schemes: dark background, dim color for the unplayed waveform,
# bright color for the already-played part, a playhead line and a faint
# center axis.
# ---------------------------------------------------------------------------
SCHEMES = {
    "neon": {
        "bg": (7, 9, 22),
        "dim": (18, 62, 79),
        "bright": (0, 229, 255),
        "playhead": (255, 64, 170),
        "axis": (32, 36, 58),
    },
    "sunset": {
        "bg": (18, 9, 14),
        "dim": (84, 36, 44),
        "bright": (255, 145, 60),
        "playhead": (255, 220, 110),
        "axis": (48, 28, 38),
    },
    "mono": {
        "bg": (10, 10, 10),
        "dim": (55, 55, 55),
        "bright": (238, 238, 238),
        "playhead": (255, 84, 84),
        "axis": (30, 30, 30),
    },
}


# ---------------------------------------------------------------------------
# Minimal PNG writer (8-bit RGB, no filtering, zlib-compressed IDAT).
# ---------------------------------------------------------------------------
def _png_chunk(tag, data):
    chunk = struct.pack(">I", len(data)) + tag + data
    chunk += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    return chunk


def write_png(path, width, height, rows):
    """Write an 8-bit RGB PNG file.

    `rows` is a list of `height` bytes objects, each `width * 3` long
    (R, G, B triplets, left to right).
    """
    raw = bytearray()
    for row in rows:
        raw.append(0)  # filter type 0 (None) for every scanline
        raw += row
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + _png_chunk(b"IEND", b"")
    )
    Path(path).write_bytes(png)


# ---------------------------------------------------------------------------
# WAV loading and peak computation.
# ---------------------------------------------------------------------------
def load_wav(path):
    """Load a WAV file.

    Returns (channels, fullscale, framerate, nframes) where `channels`
    is a list of integer sample arrays (one per channel, deinterleaved)
    and `fullscale` is the absolute value of a full-scale sample.
    Supports 8/16/24/32-bit PCM.
    """
    with wave.open(str(path), "rb") as wf:
        nchannels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)

    if sampwidth == 2:
        data = array("h")
        data.frombytes(raw)
        fullscale = 32768.0
        needs_swap = True
    elif sampwidth == 1:
        # 8-bit WAV samples are unsigned.
        data = array("h", [(b - 128) << 8 for b in raw])
        fullscale = 32768.0
        needs_swap = False
    elif sampwidth == 4:
        data = array("i")
        data.frombytes(raw)
        fullscale = 2147483648.0
        needs_swap = True
    elif sampwidth == 3:
        data = array(
            "i",
            (
                int.from_bytes(raw[i : i + 3], "little", signed=True)
                for i in range(0, len(raw) - 2, 3)
            ),
        )
        fullscale = 8388608.0
        needs_swap = False
    else:
        raise ValueError(f"unsupported sample width: {sampwidth} bytes")

    if needs_swap and sys.byteorder == "big":
        data.byteswap()

    if nchannels > 1:
        channels = [data[ch::nchannels] for ch in range(nchannels)]
    else:
        channels = [data]
    return channels, fullscale, framerate, nframes


def column_peaks(channels, fullscale, nframes, columns):
    """Peak amplitude (0.0-1.0) for each of `columns` horizontal slices
    of the audio, taking the loudest channel. The result is normalized
    so the loudest column reaches 1.0."""
    peaks = [0.0] * columns
    for col in range(columns):
        start = col * nframes // columns
        end = max(start + 1, (col + 1) * nframes // columns)
        peak = 0
        for chan in channels:
            seg = chan[start:end]
            if len(seg):
                peak = max(peak, max(seg), -min(seg))
        peaks[col] = peak / fullscale
    top = max(peaks) if peaks else 0.0
    if top > 0:
        peaks = [p / top for p in peaks]
    return peaks


# ---------------------------------------------------------------------------
# Frame rendering.
#
# Two "base" images are pre-rendered once: the whole waveform in the dim
# color and the whole waveform in the bright color. Each video frame is
# then just the bright rows up to the playhead column spliced with the
# dim rows after it, plus a playhead line -- which makes rendering fast
# enough in pure Python.
# ---------------------------------------------------------------------------
def build_base_rows(width, height, peaks, scheme, played):
    """Return the scanlines (list of bytes) of the full waveform drawn
    in the bright color (played=True) or the dim color (played=False)."""
    color = bytes(scheme["bright"] if played else scheme["dim"])
    bg = bytes(scheme["bg"])
    axis = bytes(scheme["axis"])
    cy = height // 2
    max_half = (height // 2) * 0.92
    halves = [int(round(p * max_half)) for p in peaks]
    rows = []
    for y in range(height):
        d = abs(y - cy)
        row = bytearray((axis if y == cy else bg) * width)
        for x in range(width):
            h = halves[x]
            if h > 0 and d <= h:
                row[x * 3 : x * 3 + 3] = color
        rows.append(bytes(row))
    return rows


def render_frames(peaks, scheme, width, height, fps, total_frames, frames_dir):
    print("pre-rendering waveform layers...")
    bright_rows = build_base_rows(width, height, peaks, scheme, played=True)
    dim_rows = build_base_rows(width, height, peaks, scheme, played=False)
    playhead = bytes(scheme["playhead"])

    frames_dir.mkdir(parents=True, exist_ok=True)
    for i in range(total_frames):
        playhead_x = min(width - 1, int(i / total_frames * width))
        split = playhead_x * 3
        rows = []
        for y in range(height):
            row = bytearray(bright_rows[y][:split] + dim_rows[y][split:])
            row[split : split + 3] = playhead
            rows.append(bytes(row))
        write_png(frames_dir / f"frame_{i:05d}.png", width, height, rows)
        if (i + 1) % 50 == 0 or i + 1 == total_frames:
            print(f"  frame {i + 1}/{total_frames}")
    return frames_dir


# ---------------------------------------------------------------------------
# ffmpeg stitching.
# ---------------------------------------------------------------------------
def ffmpeg_command(frames_dir, wav_path, output, fps):
    return [
        "ffmpeg",
        "-y",
        "-framerate",
        str(fps),
        "-i",
        str(frames_dir / "frame_%05d.png"),
        "-i",
        str(wav_path),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-shortest",
        str(output),
    ]


def stitch(frames_dir, wav_path, output, fps):
    """Stitch frames + audio into an MP4. Returns True on success,
    False if ffmpeg is not installed."""
    if shutil.which("ffmpeg") is None:
        return False
    cmd = ffmpeg_command(frames_dir, wav_path, output, fps)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        tail = "\n".join(proc.stderr.splitlines()[-15:])
        raise RuntimeError(f"ffmpeg failed (exit {proc.returncode}):\n{tail}")
    return True


# ---------------------------------------------------------------------------
# Main.
# ---------------------------------------------------------------------------
def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Turn a WAV file into a waveform music video (MP4).",
    )
    parser.add_argument("input", help="input WAV file")
    parser.add_argument(
        "output",
        nargs="?",
        default=None,
        help="output MP4 file (default: input name with .mp4 extension)",
    )
    parser.add_argument("--width", type=int, default=1280, help="video width (default: 1280)")
    parser.add_argument("--height", type=int, default=720, help="video height (default: 720)")
    parser.add_argument("--fps", type=int, default=25, help="frames per second (default: 25)")
    parser.add_argument(
        "--scheme",
        choices=sorted(SCHEMES),
        default="neon",
        help="color scheme (default: neon)",
    )
    parser.add_argument(
        "--frames-dir",
        default=None,
        help="where to write PNG frames (default: a 'frames' folder next to the output)",
    )
    parser.add_argument(
        "--keep-frames",
        action="store_true",
        help="keep the PNG frames after a successful encode",
    )
    args = parser.parse_args(argv)

    if args.width <= 0 or args.height <= 0 or args.fps <= 0:
        parser.error("--width, --height and --fps must be positive")
    if args.width % 2 or args.height % 2:
        parser.error("--width and --height must be even (required by yuv420p)")

    wav_path = Path(args.input)
    if not wav_path.is_file():
        print(f"error: input file not found: {wav_path}", file=sys.stderr)
        return 1
    output = Path(args.output) if args.output else wav_path.with_suffix(".mp4")
    output.parent.mkdir(parents=True, exist_ok=True)
    frames_dir = (
        Path(args.frames_dir) if args.frames_dir else output.parent / "frames"
    )
    scheme = SCHEMES[args.scheme]

    print(f"reading {wav_path} ...")
    channels, fullscale, framerate, nframes = load_wav(wav_path)
    duration = nframes / framerate if framerate else 0.0
    total_frames = max(1, int(round(duration * args.fps)))
    print(
        f"  {duration:.2f}s, {framerate} Hz, {len(channels)} channel(s) -> "
        f"{total_frames} frames at {args.fps} fps, {args.width}x{args.height}, "
        f"scheme '{args.scheme}'"
    )

    peaks = column_peaks(channels, fullscale, nframes, args.width)
    render_frames(peaks, scheme, args.width, args.height, args.fps, total_frames, frames_dir)

    if stitch(frames_dir, wav_path, output, args.fps):
        size_mb = output.stat().st_size / 1_000_000
        print(f"done: {output} ({size_mb:.2f} MB)")
        if not args.keep_frames:
            shutil.rmtree(frames_dir)
            print(f"removed intermediate frames in {frames_dir} (use --keep-frames to keep them)")
    else:
        cmd = ffmpeg_command(frames_dir, wav_path, output, args.fps)
        print()
        print("ffmpeg was not found on PATH, so no MP4 was created.")
        print(f"The {total_frames} PNG frames were kept in: {frames_dir}")
        print("Install ffmpeg, then run this command to finish the video:")
        print()
        print("  " + " ".join(cmd))
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())

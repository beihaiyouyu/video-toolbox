# waveform-video

Turn a WAV file into a waveform music video: a mirrored waveform on a
dark background, with the already-played part highlighted in a bright
color and a playhead line sweeping across — rendered frame by frame
and stitched into an MP4 with the original audio muxed in.

Pure Python standard library — no dependencies, not even for the PNG
frames (they are written by a small built-in PNG encoder). The only
external tool is **ffmpeg**, used solely for the final MP4 step.

## Requirements

- Python 3.9+
- ffmpeg on `PATH` (only for MP4 output — without it, the tool still
  renders all PNG frames, keeps them, and prints the exact ffmpeg
  command to run later)

## Usage

```bash
# Basic: creates song.mp4 next to song.wav (1280x720, 25 fps, neon scheme)
python3 waveform_video.py song.wav

# Explicit output and options
python3 waveform_video.py song.wav out/video.mp4 --width 1920 --height 1080 --fps 30 --scheme sunset

# Keep the intermediate PNG frames after encoding
python3 waveform_video.py song.wav video.mp4 --keep-frames
```

## Options

| Option | Default | Description |
| --- | --- | --- |
| `output` | input name with `.mp4` | Output MP4 path |
| `--width` | `1280` | Video width in pixels (must be even) |
| `--height` | `720` | Video height in pixels (must be even) |
| `--fps` | `25` | Frames per second |
| `--scheme` | `neon` | Color scheme: `neon`, `sunset`, or `mono` |
| `--frames-dir` | `frames/` next to the output | Where PNG frames are written |
| `--keep-frames` | off | Keep PNG frames after a successful encode |

## Demo

A demo clip is included and can be regenerated from scratch:

```bash
python3 make_demo_wav.py            # synthesizes demo/demo.wav (10 s)
python3 waveform_video.py demo/demo.wav demo/demo.mp4
```

`make_demo_wav.py` builds the demo audio with the standard library
only: a 120 Hz → 1400 Hz sine sweep, four chord stabs, a noise burst,
and a soft closing chord swell — chosen so each section has a
distinctive waveform shape.

## How it works

1. The WAV is read with the stdlib `wave` module (8/16/24/32-bit PCM,
   any channel count; channels are mixed by taking the loudest peak).
2. The peak amplitude is computed for each horizontal pixel column
   and normalized so the loudest column reaches full height.
3. Two base images are pre-rendered — the full waveform in the dim
   color and in the bright color. Each frame is then a splice of the
   two at the playhead position, plus a playhead line, written as a
   PNG by the built-in encoder.
4. ffmpeg stitches the frames and muxes the original WAV in as an
   AAC audio track (`libx264`, `yuv420p`).

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 beihaiyouyu.

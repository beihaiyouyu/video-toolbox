# media-inventory

A tiny, zero-dependency command-line tool that inventories a folder of
video files and reports each file's duration, resolution, frame rate,
codecs and size — as a Markdown table or CSV.

Handy for quickly answering "what's actually in this folder of footage?"
before an edit, an upload, or an archive run.

## Features

- Recursively scans a directory for `.mp4`, `.mkv`, `.mov`, `.webm`,
  `.avi` and `.m4v` files
- Per file: duration (mm:ss), resolution (WxH), fps, video codec,
  audio codec, file size (MB)
- Markdown table output to stdout, optionally saved to a file; or CSV
- Ends with a summary: file count, total size, total duration
- Graceful degradation: if `ffprobe` is missing or a file can't be
  probed, the file is still listed with its size and the probe fields
  marked `n/a` — the tool never crashes on a bad file

## Requirements

- Python 3.9+
- Optional: `ffprobe` (part of [FFmpeg](https://ffmpeg.org/)) on your
  `PATH` for the metadata columns. Without it, only file names and
  sizes are reported.

## Usage

```bash
# Markdown table to stdout
python3 media_inventory.py ~/Videos

# Also save the report to a file
python3 media_inventory.py ~/Videos -o report.md

# CSV instead of Markdown (summary line goes to stderr)
python3 media_inventory.py ~/Videos --csv

# CSV saved to a file
python3 media_inventory.py ~/Videos --csv -o inventory.csv

# Help
python3 media_inventory.py --help
```

## Example output

| File | Duration | Resolution | FPS | Video Codec | Audio Codec | Size (MB) |
| --- | --- | --- | --- | --- | --- | --- |
| clip_a.mp4 | 00:02 | 320x240 | 25 | h264 | aac | 0.03 |
| sub/clip_b.mp4 | 00:03 | 640x360 | 30 | h264 | aac | 0.06 |

**Summary:** 2 file(s), 0.09 MB total, total duration 00:05

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 beihaiyouyu.

#!/usr/bin/env python3
"""media-inventory — inventory a folder of video files.

Recursively scans a directory for common video files and prints a
Markdown table report (or CSV) with duration, resolution, fps, codecs
and file size for each file. Metadata is read with ffprobe when it is
available; files that cannot be probed are still listed, with the
probe fields marked as n/a.

Standard library only. Requires Python 3.9+; ffprobe (from FFmpeg) is
optional but needed for the metadata columns.
"""

import argparse
import csv
import io
import json
import os
import shutil
import subprocess
import sys

VIDEO_EXTENSIONS = {".mp4", ".mkv", ".mov", ".webm", ".avi", ".m4v"}
NA = "n/a"


def format_duration(seconds):
    """Format a duration in seconds as mm:ss (minutes may exceed 59)."""
    if seconds is None:
        return NA
    total = int(round(seconds))
    minutes, secs = divmod(total, 60)
    return "{:02d}:{:02d}".format(minutes, secs)


def parse_fps(rate):
    """Parse an ffprobe frame-rate fraction like '30000/1001' into a string."""
    if not rate:
        return NA
    try:
        num, _, den = rate.partition("/")
        fps = float(num) / float(den) if den else float(num)
    except (ValueError, ZeroDivisionError):
        return NA
    if fps <= 0:
        return NA
    if fps == int(fps):
        return str(int(fps))
    return "{:.2f}".format(fps)


def probe_file(path, ffprobe):
    """Return probe info for one file; any failure yields n/a fields."""
    info = {"duration": None, "resolution": NA, "fps": NA,
            "vcodec": NA, "acodec": NA}
    if not ffprobe:
        return info
    try:
        result = subprocess.run(
            [ffprobe, "-v", "error", "-show_format", "-show_streams",
             "-of", "json", path],
            capture_output=True, text=True, timeout=60,
        )
        if result.returncode != 0:
            return info
        data = json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        return info

    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)

    if video:
        width, height = video.get("width"), video.get("height")
        if width and height:
            info["resolution"] = "{}x{}".format(width, height)
        info["fps"] = parse_fps(video.get("avg_frame_rate")
                                or video.get("r_frame_rate"))
        if video.get("codec_name"):
            info["vcodec"] = video["codec_name"]
    if audio and audio.get("codec_name"):
        info["acodec"] = audio["codec_name"]

    duration = None
    raw = data.get("format", {}).get("duration")
    if raw is None and video:
        raw = video.get("duration")
    if raw is not None:
        try:
            duration = float(raw)
        except (TypeError, ValueError):
            duration = None
    info["duration"] = duration
    return info


def scan(root):
    """Recursively collect video files under root, sorted by relative path."""
    found = []
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            if os.path.splitext(name)[1].lower() in VIDEO_EXTENSIONS:
                found.append(os.path.join(dirpath, name))
    found.sort(key=lambda p: os.path.relpath(p, root))
    return found


def collect_rows(root, ffprobe):
    rows = []
    total_size = 0
    total_duration = 0.0
    any_duration = False
    for path in scan(root):
        try:
            size_bytes = os.path.getsize(path)
        except OSError:
            size_bytes = 0
        info = probe_file(path, ffprobe)
        total_size += size_bytes
        if info["duration"] is not None:
            total_duration += info["duration"]
            any_duration = True
        rows.append({
            "file": os.path.relpath(path, root),
            "duration": format_duration(info["duration"]),
            "resolution": info["resolution"],
            "fps": info["fps"],
            "vcodec": info["vcodec"],
            "acodec": info["acodec"],
            "size_mb": size_bytes / (1024 * 1024),
        })
    summary = {
        "count": len(rows),
        "total_size_mb": total_size / (1024 * 1024),
        "total_duration": format_duration(total_duration) if any_duration else NA,
    }
    return rows, summary


def render_markdown(rows, summary):
    def esc(text):
        return text.replace("|", "\\|")

    lines = [
        "| File | Duration | Resolution | FPS | Video Codec | Audio Codec | Size (MB) |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        lines.append("| {} | {} | {} | {} | {} | {} | {:.2f} |".format(
            esc(r["file"]), r["duration"], r["resolution"], r["fps"],
            r["vcodec"], r["acodec"], r["size_mb"]))
    lines.append("")
    lines.append("**Summary:** {} file(s), {:.2f} MB total, "
                 "total duration {}".format(summary["count"],
                                            summary["total_size_mb"],
                                            summary["total_duration"]))
    return "\n".join(lines) + "\n"


def render_csv(rows):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["file", "duration", "resolution", "fps",
                     "video_codec", "audio_codec", "size_mb"])
    for r in rows:
        writer.writerow([r["file"], r["duration"], r["resolution"], r["fps"],
                         r["vcodec"], r["acodec"],
                         "{:.2f}".format(r["size_mb"])])
    return buf.getvalue()


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="media-inventory",
        description="Inventory a folder of video files into a "
                    "Markdown table or CSV report.")
    parser.add_argument("directory", help="directory to scan recursively")
    parser.add_argument("-o", "--output", metavar="FILE",
                        help="also write the report to FILE")
    parser.add_argument("--csv", action="store_true",
                        help="output CSV instead of a Markdown table")
    args = parser.parse_args(argv)

    if not os.path.isdir(args.directory):
        parser.error("not a directory: {}".format(args.directory))

    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        print("warning: ffprobe not found on PATH; "
              "metadata fields will be n/a", file=sys.stderr)

    rows, summary = collect_rows(args.directory, ffprobe)

    if args.csv:
        report = render_csv(rows)
        # Keep stdout valid CSV: the summary line goes to stderr.
        print("Summary: {} file(s), {:.2f} MB total, "
              "total duration {}".format(summary["count"],
                                          summary["total_size_mb"],
                                          summary["total_duration"]),
              file=sys.stderr)
    else:
        report = render_markdown(rows, summary)

    sys.stdout.write(report)
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="") as fh:
            fh.write(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())

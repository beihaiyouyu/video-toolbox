#!/usr/bin/env python3
"""bilingual-subs: a zero-dependency CLI for bilingual subtitle work.

Features:
  * Merge two SRT files (e.g. Chinese + English) into one bilingual SRT,
    aligning cues by overlapping time ranges (primary language on top).
  * Convert SRT -> VTT and VTT -> SRT.
  * Shift all timestamps by an offset in seconds (may be negative).

Standard library only. Requires Python 3.9+.
"""

import argparse
import re
import sys

# --------------------------------------------------------------------------
# Timestamp helpers
# --------------------------------------------------------------------------

_TS_LONG = re.compile(r"(\d+):(\d{2}):(\d{2})[,.](\d{3})")
_TS_SHORT = re.compile(r"(\d{1,2}):(\d{2})[,.](\d{3})")


def parse_timestamp(text):
    """Parse 'HH:MM:SS,mmm' / 'HH:MM:SS.mmm' / 'MM:SS.mmm' into seconds."""
    m = _TS_LONG.search(text)
    if m:
        h, mi, se, ms = (int(g) for g in m.groups())
        return ((h * 60 + mi) * 60 + se) + ms / 1000.0
    m = _TS_SHORT.search(text)
    if m:
        mi, se, ms = (int(g) for g in m.groups())
        return mi * 60 + se + ms / 1000.0
    raise ValueError("not a timestamp: %r" % text)


def format_timestamp(seconds, sep=","):
    """Format seconds as 'HH:MM:SS<sep>mmm'. Negative values clamp to 0."""
    if seconds < 0:
        seconds = 0.0
    total_ms = int(round(seconds * 1000))
    hours, rem = divmod(total_ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return "%02d:%02d:%02d%s%03d" % (hours, minutes, secs, sep, ms)


# --------------------------------------------------------------------------
# Parsing (one tolerant parser handles both SRT and VTT cue blocks)
# --------------------------------------------------------------------------

def parse_subtitles(text):
    """Parse SRT or VTT content into a list of cue dicts.

    Each cue: {'start': float, 'end': float, 'lines': [str, ...]}.
    Cue index numbers / VTT cue identifiers are ignored.
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    cues = []
    for block in re.split(r"\n\s*\n", text):
        block = block.strip("\n")
        if not block.strip():
            continue
        lines = block.split("\n")
        timing_idx = None
        for i, line in enumerate(lines):
            if "-->" in line:
                timing_idx = i
                break
        if timing_idx is None:
            continue  # e.g. the WEBVTT header block or NOTE blocks
        timing = lines[timing_idx]
        start_s, _, rest = timing.partition("-->")
        end_token = rest.strip().split()[0] if rest.strip() else ""
        try:
            start = parse_timestamp(start_s)
            end = parse_timestamp(end_token)
        except ValueError:
            continue
        text_lines = [ln.rstrip() for ln in lines[timing_idx + 1:] if ln.strip()]
        if text_lines:
            cues.append({"start": start, "end": end, "lines": text_lines})
    cues.sort(key=lambda c: (c["start"], c["end"]))
    return cues


def read_cues(path):
    with open(path, "r", encoding="utf-8-sig") as fh:
        return parse_subtitles(fh.read())


# --------------------------------------------------------------------------
# Writing
# --------------------------------------------------------------------------

def cues_to_srt(cues):
    out = []
    for i, cue in enumerate(cues, 1):
        out.append(str(i))
        out.append("%s --> %s" % (format_timestamp(cue["start"], ","),
                                  format_timestamp(cue["end"], ",")))
        out.extend(cue["lines"])
        out.append("")
    return "\n".join(out)


def cues_to_vtt(cues):
    out = ["WEBVTT", ""]
    for cue in cues:
        out.append("%s --> %s" % (format_timestamp(cue["start"], "."),
                                  format_timestamp(cue["end"], ".")))
        out.extend(cue["lines"])
        out.append("")
    return "\n".join(out)


def write_output(text, path):
    if path:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)


# --------------------------------------------------------------------------
# Operations
# --------------------------------------------------------------------------

def overlaps(a, b):
    return a["start"] < b["end"] and b["start"] < a["end"]


def merge_cues(primary, secondary):
    """Merge secondary cues into primary cues by time overlap.

    Primary lines come first, matched secondary lines below them.
    Secondary cues that overlap nothing are kept as their own cues.
    """
    used = set()
    merged = []
    for p in primary:
        matches = [i for i, s in enumerate(secondary) if overlaps(p, s)]
        lines = list(p["lines"])
        starts = [p["start"]]
        ends = [p["end"]]
        for i in matches:
            used.add(i)
            lines.extend(secondary[i]["lines"])
            starts.append(secondary[i]["start"])
            ends.append(secondary[i]["end"])
        merged.append({"start": min(starts), "end": max(ends), "lines": lines})
    for i, s in enumerate(secondary):
        if i not in used:
            merged.append({"start": s["start"], "end": s["end"],
                           "lines": list(s["lines"])})
    merged.sort(key=lambda c: (c["start"], c["end"]))
    return merged


def shift_cues(cues, offset):
    shifted = []
    for cue in cues:
        start = cue["start"] + offset
        end = cue["end"] + offset
        if end <= 0:
            continue  # cue moved entirely before zero; drop it
        shifted.append({"start": max(start, 0.0), "end": end,
                        "lines": list(cue["lines"])})
    return shifted


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def build_parser():
    parser = argparse.ArgumentParser(
        prog="bilingual-subs",
        description="Bilingual subtitle tool: merge two SRT files into one "
                    "bilingual SRT, convert SRT <-> VTT, shift timestamps.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_merge = sub.add_parser(
        "merge",
        help="merge two SRT files into one bilingual SRT "
             "(primary language on top, aligned by time overlap)")
    p_merge.add_argument("primary", help="primary SRT file (printed first, e.g. Chinese)")
    p_merge.add_argument("secondary", help="secondary SRT file (printed below, e.g. English)")
    p_merge.add_argument("-o", "--output", help="output file (default: stdout)")

    p_conv = sub.add_parser(
        "convert",
        help="convert SRT -> VTT or VTT -> SRT (format chosen by output extension)")
    p_conv.add_argument("input", help="input .srt or .vtt file")
    p_conv.add_argument("output", help="output file; use .srt or .vtt extension")

    p_shift = sub.add_parser(
        "shift",
        help="shift all timestamps by OFFSET seconds (may be negative)")
    p_shift.add_argument("input", help="input .srt or .vtt file")
    p_shift.add_argument("offset", type=float,
                         help="offset in seconds, e.g. 1.5 or -2.0")
    p_shift.add_argument("-o", "--output",
                         help="output file (default: same format to stdout)")

    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)

    if args.command == "merge":
        primary = read_cues(args.primary)
        secondary = read_cues(args.secondary)
        merged = merge_cues(primary, secondary)
        write_output(cues_to_srt(merged), args.output)

    elif args.command == "convert":
        cues = read_cues(args.input)
        if args.output.lower().endswith(".vtt"):
            text = cues_to_vtt(cues)
        elif args.output.lower().endswith(".srt"):
            text = cues_to_srt(cues)
        else:
            print("error: output file must end in .srt or .vtt", file=sys.stderr)
            return 2
        write_output(text, args.output)

    elif args.command == "shift":
        cues = read_cues(args.input)
        shifted = shift_cues(cues, args.offset)
        if args.input.lower().endswith(".vtt"):
            text = cues_to_vtt(shifted)
        else:
            text = cues_to_srt(shifted)
        write_output(text, args.output)

    return 0


if __name__ == "__main__":
    sys.exit(main())

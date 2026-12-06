# bilingual-subs

A tiny, zero-dependency command-line tool for bilingual subtitle work:
merge two SRT files into one bilingual SRT, convert between SRT and
WebVTT, and shift subtitle timestamps.

Written in pure Python 3 standard library — no `pip install` needed.

## Requirements

- Python 3.9 or newer

## Features

### 1. Merge two SRT files into one bilingual SRT

Cues from the two files are aligned by **overlapping time ranges** (the
timestamps do not need to match exactly). The primary file's line is
printed first and the secondary file's line below it in each merged cue.

```bash
python3 bilingual_subs.py merge examples/zh.srt examples/en.srt -o merged.srt
```

Output:

```srt
1
00:00:01,000 --> 00:00:03,500
大家好，欢迎来到我的频道
Hello everyone, welcome to my channel
```

Secondary-language cues that overlap nothing in the primary file are kept
as standalone cues, so no lines are lost.

### 2. Convert SRT <-> VTT

The output format is chosen by the output file extension (`.srt` or `.vtt`).

```bash
# SRT -> VTT
python3 bilingual_subs.py convert merged.srt merged.vtt

# VTT -> SRT
python3 bilingual_subs.py convert merged.vtt back.srt
```

### 3. Shift timestamps

Shift every cue by an offset in seconds; the offset may be negative.
Cues that would end before `00:00:00,000` are dropped, and start times
never go below zero.

```bash
# Move everything 1.5 seconds later
python3 bilingual_subs.py shift examples/en.srt 1.5 -o en_shifted.srt

# Move everything 2 seconds earlier (prints to stdout)
python3 bilingual_subs.py shift examples/en.srt -2.0
```

## Help

```bash
python3 bilingual_subs.py --help
python3 bilingual_subs.py merge --help
```

## Examples

The `examples/` folder contains a tiny 4-cue Chinese SRT (`zh.srt`) and a
matching English SRT (`en.srt`, with slightly different timestamps) so the
merge can be tried immediately.

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 beihaiyouyu.

# Video Toolbox

A collection of small, dependency-free Python tools for video production workflows. Every tool uses only the Python standard library (Python 3.9+); `ffmpeg`/`ffprobe` are used where noted.

## Tools

| Folder | What it does |
| --- | --- |
| [bilingual-subs](bilingual-subs/) | Merge a Chinese and an English SRT into one bilingual SRT (Chinese line above English), convert SRT ↔ VTT, shift timestamps. |
| [media-inventory](media-inventory/) | Recursively scan a folder of video files and print a Markdown/CSV inventory: duration, resolution, fps, codecs, size (via ffprobe). |
| [waveform-video](waveform-video/) | Turn a WAV file into a waveform music video (MP4) with a progress-highlighted waveform. |
| [codefilm](codefilm/) | A mini code-animation engine: layered scenes with keyframed motion rendered to PNG frames and MP4. Includes two demos (sunrise, orbit). |

Each folder has its own README with usage and examples.

## License

MIT — see [LICENSE](LICENSE). Copyright 2026 beihaiyouyu.

#!/usr/bin/env python3
"""
make_demo_wav.py -- synthesize demo/demo.wav, a 10-second demo clip
designed to look interesting as a waveform:

    0.0 - 4.0 s   sine sweep, 120 Hz -> 1400 Hz (exponential), gently
                  pulsing amplitude
    4.0 - 7.0 s   four chord stabs with fast exponential decay
    7.0 - 8.5 s   noise burst with a swell envelope (lightly smoothed)
    8.5 - 10.0 s  soft three-note chord swell, fading out

Standard library only. Output: 44100 Hz, mono, 16-bit PCM WAV written
to demo/demo.wav next to this script.
"""

import math
import random
import sys
import wave
from array import array
from pathlib import Path

SR = 44100
DURATION = 10.0


def main():
    n = int(SR * DURATION)
    buf = [0.0] * n

    # --- 0.0-4.0 s: exponential sine sweep 120 Hz -> 1400 Hz ---------------
    sweep_end = int(4.0 * SR)
    phase = 0.0
    for i in range(sweep_end):
        t = i / SR
        frac = t / 4.0
        freq = 120.0 * (1400.0 / 120.0) ** frac
        phase += 2.0 * math.pi * freq / SR
        env = 0.55 * (0.75 + 0.25 * math.sin(2.0 * math.pi * 2.0 * t))
        buf[i] += env * math.sin(phase)

    # --- 4.0-7.0 s: four chord stabs ---------------------------------------
    chords = [
        (261.63, 329.63, 392.00),  # C major
        (220.00, 261.63, 329.63),  # A minor
        (246.94, 293.66, 369.99),  # B minor
        (261.63, 329.63, 392.00),  # C major
    ]
    for k, chord in enumerate(chords):
        start = int((4.0 + 0.75 * k) * SR)
        length = int(0.6 * SR)
        for j in range(length):
            if start + j >= n:
                break
            t = j / SR
            env = 0.55 * math.exp(-6.0 * t)
            tone = sum(math.sin(2.0 * math.pi * f * t) for f in chord) / len(chord)
            buf[start + j] += env * tone * 1.5

    # --- 7.0-8.5 s: noise burst --------------------------------------------
    rng = random.Random(42)
    nstart = int(7.0 * SR)
    nend = int(8.5 * SR)
    prev = 0.0
    for i in range(nstart, nend):
        t = (i - nstart) / SR
        env = 0.5 * math.sin(math.pi * t / 1.5) ** 2
        white = rng.uniform(-1.0, 1.0)
        prev = 0.6 * prev + 0.4 * white  # slight smoothing so it is not harsh
        buf[i] += env * prev * 1.8

    # --- 8.5-10.0 s: soft chord swell --------------------------------------
    sstart = int(8.5 * SR)
    for i in range(sstart, n):
        t = (i - sstart) / SR
        env = 0.32 * math.sin(math.pi * t / 1.5) ** 2
        tone = (
            math.sin(2.0 * math.pi * 220.0 * t)
            + 0.6 * math.sin(2.0 * math.pi * 330.0 * t)
            + 0.4 * math.sin(2.0 * math.pi * 440.0 * t)
        ) / 2.0
        buf[i] += env * tone

    # --- soft-clip and convert to 16-bit PCM --------------------------------
    out = array("h")
    for v in buf:
        v = max(-1.0, min(1.0, v))
        out.append(int(v * 32767))
    if sys.byteorder == "big":
        out.byteswap()

    dest = Path(__file__).resolve().parent / "demo" / "demo.wav"
    dest.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(dest), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(out.tobytes())
    print(f"wrote {dest} ({DURATION:.1f}s, {SR} Hz, mono, 16-bit)")


if __name__ == "__main__":
    main()

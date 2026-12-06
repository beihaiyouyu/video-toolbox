# codefilm

A tiny toolkit for **code-generated animation**: define a scene in pure
Python — layered shapes, gradients and sprites with keyframed motion — and
render it to PNG frames or an MP4. Zero dependencies: the engine is one
file (`codefilm.py`) built only on the Python standard library, including
a hand-written PNG encoder.

It is the distilled core of a "film by code" workflow: static layers are
pre-rendered once, per-frame work is reduced to fast scanline span fills
and slice blits, so even 1280×720 renders at a reasonable speed in pure
Python.

## Requirements

- Python 3.9+
- Optional: `ffmpeg` on PATH — used only to stitch frames into MP4.
  Without it, you can still render PNG frame sequences.

## Quick start

```python
from codefilm import Scene, Sprite, SpriteElement, Keyframes, ease_in_out

scene = Scene(640, 360, duration=2.0, background=(16, 18, 40))

glow = Sprite.radial_glow(160, (255, 180, 80))
scene.add(SpriteElement(
    glow,
    x=Keyframes([(0.0, 80), (2.0, 560)], easing=ease_in_out),
    y=180,
    opacity=Keyframes([(0.0, 0.0), (0.4, 1.0), (2.0, 1.0)]),
))

scene.render_mp4("out.mp4")          # via ffmpeg
scene.render_preview("frame.png")    # one PNG at mid-scene
scene.render_frames("frames/")       # or a PNG sequence
```

## The scene API

- **`Scene(width, height, duration, fps=25, background=...)`** — the
  background can be a solid `(r, g, b)` color, a `(top, bottom)` pair of
  colors for a vertical gradient, or a callable `fn(canvas, t)` for full
  control (e.g. a gradient that shifts with time, or a pre-rendered
  static layer copied in per frame).
- **`Keyframes([(t, value), ...], easing=...)`** — animates a scalar
  (position, scale, opacity, anything). Values interpolate between
  keyframes; easings provided: `linear`, `ease_in`, `ease_out`,
  `ease_in_out`. Outside the keyed range the value clamps.
- **Elements** are drawn in the order added. An element is any object
  with `draw(canvas, t)` or any plain callable `fn(canvas, t)` — custom
  draw functions are the escape hatch for anything the built-ins don't
  cover.
- **`SpriteElement(sprite, x=, y=, scale=, opacity=, anchor=)`** — stamps
  an RGBA sprite with keyframed position, scale and opacity.
- **`Sprite`** — RGBA stamps built once and reused: `Sprite.radial_glow`,
  `Sprite.disc` (shaded spheres), or `Sprite.from_function`.
- **`RowSprite`** — opaque sprites stored as pre-rendered RGB rows and
  stamped with a single slice assignment per row; the fastest way to
  draw a detailed object (like the planet in the orbit demo) every frame.
- **`Canvas`** — the framebuffer: span fills, circles, gradients,
  per-pixel blending, sprite blits.

### Performance notes

- Precompute anything static (backgrounds, silhouettes, shaded sprites)
  once, outside the per-frame draw path.
- Prefer span fills and `RowSprite` blits over per-pixel loops.
- Alpha-blended sprites are the main per-frame cost — keep glow sprites
  as small as the shot allows.

## Demos

Both demos are 3 s, 1280×720, 25 fps.

| Demo | What it shows | Run |
| --- | --- | --- |
| `demo_sunrise.py` | Layered mountain silhouettes with parallax drift, a rising sun (glow sprite + core), a sky gradient that shifts from dawn to day, fading stars | `python3 demo_sunrise.py` |
| `demo_orbit.py` | A shaded planet (RowSprite) with two moons on z-ordered orbits, pre-rendered starfield/nebula background, pulsing atmosphere ring | `python3 demo_orbit.py` |

Outputs land in `demos/`: `sunrise.mp4`, `orbit.mp4`, plus a mid-scene
preview frame from each (`sunrise_preview.png`, `orbit_preview.png`).

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 beihaiyouyu.

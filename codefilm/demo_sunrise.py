"""Demo: sunrise over layered mountain ridges (3 s, 1280x720, 25 fps).

Shows off gradient backgrounds, precomputed silhouette span layers with
parallax drift, a keyframed glow sprite for the sun, and stars that fade
as the sky brightens.  Run:

    python3 demo_sunrise.py

Outputs demos/sunrise.mp4 and demos/sunrise_preview.png.
"""

import math
import os
import random
import time

from codefilm import (Canvas, Keyframes, Scene, Sprite, SpriteElement,
                      ease_out, lerp_color)

W, H = 1280, 720
DURATION = 3.0
HERE = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------------------
# Ridge silhouettes: one "top edge" height per column, converted once into
# fill spans per row so each frame is just fast slice fills.
# ---------------------------------------------------------------------------

def make_ridge_tops(base_y, amp, seed):
    rnd = random.Random(seed)
    step = 110
    cps = [base_y + rnd.uniform(-amp, amp)
           for _ in range(W // step + 3)]
    tops = []
    for x in range(W):
        f = x / step
        i = int(f)
        u = f - i
        u = (1.0 - math.cos(u * math.pi)) / 2.0  # smooth cosine blend
        tops.append(int(cps[i] * (1.0 - u) + cps[i + 1] * u))
    return tops


def tops_to_spans(tops):
    """Convert per-column top edges into (y, x0, x1) fill spans."""
    spans = []
    y_start = min(tops)
    for y in range(y_start, H):
        x = 0
        while x < W:
            if tops[x] <= y:
                x0 = x
                while x < W and tops[x] <= y:
                    x += 1
                spans.append((y, x0, x - 1))
            else:
                x += 1
    return spans


class Ridge:
    """A mountain layer: precomputed spans, parallax drift, dawn->day color."""

    def __init__(self, base_y, amp, seed, dawn, day, drift):
        self.spans = tops_to_spans(make_ridge_tops(base_y, amp, seed))
        self.dawn = dawn
        self.day = day
        self.drift = drift  # total horizontal drift over the scene, px

    def draw(self, canvas, t):
        p = t / DURATION
        dx = int(round(self.drift * p))
        canvas.draw_spans(self.spans, lerp_color(self.dawn, self.day, p), dx=dx)


# ---------------------------------------------------------------------------
# Scene assembly
# ---------------------------------------------------------------------------

def build_scene():
    rnd = random.Random(42)
    stars = [(rnd.randrange(W), rnd.randrange(int(H * 0.55)),
              rnd.choice((1, 1, 1, 2))) for _ in range(140)]

    sky_top = ((30, 36, 82), (86, 156, 244))
    sky_bot = ((252, 128, 74), (255, 199, 130))

    def background(canvas, t):
        p = t / DURATION
        canvas.fill_vertical_gradient(lerp_color(*sky_top, p),
                                      lerp_color(*sky_bot, p))
        star_alpha = max(0.0, 1.0 - p * 1.7)
        if star_alpha > 0.0:
            for sx, sy, s in stars:
                canvas.blend_pixel(sx, sy, (220, 230, 255), star_alpha)
                if s == 2:
                    canvas.blend_pixel(sx + 1, sy, (220, 230, 255),
                                       star_alpha * 0.6)

    scene = Scene(W, H, DURATION, fps=25, background=background)

    far = Ridge(500, 55, seed=7, dawn=(84, 72, 112), day=(118, 128, 158),
                drift=0)
    mid = Ridge(560, 65, seed=13, dawn=(56, 47, 84), day=(82, 92, 124),
                drift=-14)
    near = Ridge(625, 60, seed=29, dawn=(32, 28, 52), day=(50, 55, 82),
                 drift=-30)

    # The sun: a soft glow sprite on an ease-out rise, plus a solid core.
    sun_y = Keyframes([(0.0, 668), (DURATION, 318)], easing=ease_out)
    sun_x = 815
    glow = Sprite.radial_glow(320, (255, 150, 70), power=2.2)
    scene.add(far.draw)
    scene.add(SpriteElement(
        glow, x=sun_x, y=sun_y,
        opacity=Keyframes([(0.0, 0.55), (DURATION, 0.9)])))

    def sun_core(canvas, t):
        p = t / DURATION
        color = lerp_color((255, 176, 96), (255, 240, 205), p)
        canvas.fill_circle(sun_x, int(round(sun_y.value(t))), 47, color)

    scene.add(sun_core)
    scene.add(mid.draw)
    scene.add(near.draw)
    return scene


def main():
    scene = build_scene()
    out_dir = os.path.join(HERE, "demos")
    os.makedirs(out_dir, exist_ok=True)
    t0 = time.time()
    scene.render_mp4(os.path.join(out_dir, "sunrise.mp4"))
    scene.render_preview(os.path.join(out_dir, "sunrise_preview.png"), t=1.5)
    print("sunrise: rendered in %.1fs" % (time.time() - t0))


if __name__ == "__main__":
    main()

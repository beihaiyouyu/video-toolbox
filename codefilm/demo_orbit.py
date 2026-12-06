"""Demo: a glowing planet with two orbiting moons (3 s, 1280x720, 25 fps).

Shows off pre-rendered static layers (starfield + nebula + planet glow are
composited exactly once), an opaque RowSprite planet stamped per frame at
memcpy speed, and alpha sprites for the moons with simple z-ordering
(moons pass behind and in front of the planet).  Run:

    python3 demo_orbit.py

Outputs demos/orbit.mp4 and demos/orbit_preview.png.
"""

import math
import os
import random
import time

from codefilm import Canvas, RowSprite, Scene, Sprite, clamp, lerp

W, H = 1280, 720
DURATION = 3.0
CX, CY = 640, 360          # planet center
PLANET_R = 150
HERE = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------------------
# Static background: built once, copied into every frame.
# ---------------------------------------------------------------------------

def build_background():
    canvas = Canvas(W, H)
    canvas.fill((5, 7, 18))

    # Faint nebula washes.
    neb1 = Sprite.radial_glow(760, (96, 54, 168), power=2.6)
    neb2 = Sprite.radial_glow(640, (28, 108, 142), power=2.6)
    canvas.blit_alpha(neb1, 60, -160, opacity=0.34)
    canvas.blit_alpha(neb2, 760, 300, opacity=0.30)

    # Starfield: mostly 1px, a few brighter with a cross sparkle.
    rnd = random.Random(2026)
    for _ in range(650):
        x = rnd.randrange(W)
        y = rnd.randrange(H)
        b = rnd.random()
        tint = rnd.choice(((255, 255, 255), (255, 255, 255),
                           (190, 210, 255), (255, 236, 200)))
        bright = 90 + int(165 * b * b)
        color = tuple(int(c * bright / 255) for c in tint)
        canvas.set_pixel(x, y, color)
        if b > 0.965:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                canvas.blend_pixel(x + dx, y + dy, color, 0.45)

    # Halo glow behind the planet (static, so it lives in the background).
    halo = Sprite.radial_glow(580, (74, 122, 224), power=2.4)
    canvas.blit_alpha(halo, CX - 290, CY - 290, opacity=0.55)
    return bytes(canvas.data)


# ---------------------------------------------------------------------------
# Planet: shaded sphere as an opaque RowSprite (built once).
# ---------------------------------------------------------------------------

def build_planet():
    def shade(x, y):
        nx = (x - PLANET_R) / PLANET_R
        ny = (y - PLANET_R) / PLANET_R
        if nx * nx + ny * ny > 1.0:
            return None
        nz = math.sqrt(max(0.0, 1.0 - nx * nx - ny * ny))
        # Light from the upper left.
        diffuse = max(0.0, nx * -0.50 + ny * -0.62 + nz * 0.60)
        light = 0.20 + 0.80 * diffuse
        # Cheap "continents": layered sine noise.
        v = (math.sin(nx * 6.3 + 1.7) * math.sin(ny * 4.9 - 0.6)
             + 0.5 * math.sin(nx * 13.0 + 0.4) * math.sin(ny * 11.0 - 1.2))
        if abs(ny) > 0.80:                       # polar caps
            base = (226, 236, 244)
        elif v > 0.38:                           # land
            base = (74, 158, 104)
        else:                                    # ocean
            base = (44, 104, 188)
        return tuple(min(255, int(c * light)) for c in base)

    return RowSprite.from_function(PLANET_R * 2, PLANET_R * 2, shade)


def build_moon(diameter, tint, seed):
    """A small shaded sphere sprite with darker 'maria' patches."""
    rnd = random.Random(seed)
    patches = [(rnd.uniform(-0.7, 0.7), rnd.uniform(-0.7, 0.7),
                rnd.uniform(0.18, 0.42)) for _ in range(7)]

    def shade(nx, ny):
        nz = math.sqrt(max(0.0, 1.0 - nx * nx - ny * ny))
        diffuse = max(0.0, nx * -0.50 + ny * -0.62 + nz * 0.60)
        light = 0.16 + 0.84 * diffuse
        dark = 1.0
        for px, py, pr in patches:
            if (nx - px) ** 2 + (ny - py) ** 2 < pr * pr:
                dark = 0.62
        return tuple(min(255, int(c * light * dark)) for c in tint)

    return Sprite.disc(diameter, shade)


# ---------------------------------------------------------------------------
# Orbit system: paths, moons (z-ordered around the planet), atmosphere ring.
# ---------------------------------------------------------------------------

class OrbitSystem:
    def __init__(self):
        self.planet = build_planet()
        self.moon1 = build_moon(52, (198, 204, 214), seed=5)
        self.moon2 = build_moon(34, (216, 190, 158), seed=11)
        # (sprite, rx, ry, start_angle, angular_speed)
        self.orbits = [
            (self.moon1, 248, 248, -0.5, 2.0 * math.pi / 3.0),
            (self.moon2, 348, 148, 2.1, 2.0 * math.pi / 6.0),
        ]
        self.paths = []
        for _, rx, ry, _, _ in self.orbits:
            pts = []
            steps = 360
            for i in range(steps + 1):
                a = i / steps * 2.0 * math.pi
                pts.append((int(CX + rx * math.cos(a)),
                            int(CY + ry * math.sin(a))))
            self.paths.append(pts)

    def _moon_pos(self, orbit, t):
        _, rx, ry, a0, speed = orbit
        a = a0 + speed * t
        return (CX + rx * math.cos(a), CY + ry * math.sin(a), math.sin(a))

    def draw(self, canvas, t):
        for pts in self.paths:
            for x, y in pts:
                canvas.blend_pixel(x, y, (120, 150, 200), 0.16)

        positions = [(orbit[0], self._moon_pos(orbit, t))
                     for orbit in self.orbits]
        # Behind the planet first (sin(angle) < 0 = far side).
        for spr, (mx, my, z) in positions:
            if z < 0:
                canvas.blit_alpha(spr, int(mx - spr.width / 2),
                                  int(my - spr.height / 2))
        canvas.blit_rows(self.planet, CX - PLANET_R, CY - PLANET_R)
        # Pulsing atmosphere ring.
        ring_a = 0.22 + 0.10 * math.sin(t * 2.0)
        rr = PLANET_R + 7
        for i in range(720):
            a = i / 720 * 2.0 * math.pi
            canvas.blend_pixel(int(CX + rr * math.cos(a)),
                               int(CY + rr * math.sin(a)),
                               (140, 180, 255), ring_a)
        for spr, (mx, my, z) in positions:
            if z >= 0:
                canvas.blit_alpha(spr, int(mx - spr.width / 2),
                                  int(my - spr.height / 2))


# ---------------------------------------------------------------------------
# Scene assembly
# ---------------------------------------------------------------------------

def build_scene():
    bg_bytes = build_background()

    def background(canvas, t):
        canvas.set_background(bg_bytes)

    scene = Scene(W, H, DURATION, fps=25, background=background)
    scene.add(OrbitSystem().draw)
    return scene


def main():
    scene = build_scene()
    out_dir = os.path.join(HERE, "demos")
    os.makedirs(out_dir, exist_ok=True)
    t0 = time.time()
    scene.render_mp4(os.path.join(out_dir, "orbit.mp4"))
    scene.render_preview(os.path.join(out_dir, "orbit_preview.png"), t=1.5)
    print("orbit: rendered in %.1fs" % (time.time() - t0))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Bake per-section 1920x1080 background sheets (colored paper/texture/gradients) + cool dark board."""
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
W, H = 1920, 1080
rng = np.random.default_rng(20261228)

# theme: (top-left rgb, bottom-right rgb, optional glow rgb, glow strength, mottle amp, fiber amp)
THEMES = {
    "cream":   ((238, 231, 215), (229, 220, 202), (255, 246, 226), 0.20, 0.050, 0.020),
    "sunrise": ((248, 213, 172), (239, 231, 216), (255, 236, 196), 0.55, 0.050, 0.020),
    "sage":    ((190, 203, 172), (163, 181, 144), (226, 234, 206), 0.30, 0.055, 0.022),
    "rose":    ((220, 171, 156), (201, 147, 133), (245, 214, 200), 0.28, 0.055, 0.022),
    "sky":     ((188, 210, 226), (217, 229, 237), (246, 250, 252), 0.45, 0.050, 0.020),
    "sun":     ((243, 197, 78), (231, 174, 52), (255, 224, 128), 0.40, 0.055, 0.022),
    "tomato":  ((214, 48, 30), (190, 33, 20), (244, 92, 62), 0.35, 0.060, 0.024),
    "ink":     ((22, 28, 36), (11, 14, 19), (54, 66, 84), 0.30, 0.060, 0.020),
}


def periodic_noise(h, w, rng, base_freq=4, octaves=4, aniso=1.0):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    x = x / w; y = y / h
    out = np.zeros((h, w), np.float32)
    for o in range(octaves):
        amp = 0.5 ** o
        k = base_freq * (2 ** o)
        for _ in range(5):
            fx = rng.uniform(1, k); fy = rng.uniform(1, k) * aniso
            ph = rng.uniform(0, 2 * math.pi); a = rng.uniform(0, 2 * math.pi)
            out += amp * np.sin(2 * math.pi * (fx * x * math.cos(a) + fy * y * math.sin(a)) + ph)
    out -= out.min(); out /= out.max()
    return out


def make_theme(name, p):
    tl, br, glow, gs, mamp, famp = p
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    u = (x / W) * 0.45 + (y / H) * 0.55
    base = np.zeros((H, W, 3), np.float32)
    for c in range(3):
        base[..., c] = tl[c] + (br[c] - tl[c]) * u
    # soft glow top-right (morning light)
    d = np.sqrt(((x / W - 0.82) / 0.55) ** 2 + ((y / H - 0.14) / 0.60) ** 2)
    g = np.clip(1 - d, 0, 1) ** 1.6 * gs
    for c in range(3):
        base[..., c] = base[..., c] * (1 - g) + glow[c] * g
    # paper mottle + fibers + fine grain
    mott = periodic_noise(H, W, rng, 4, 4)
    fib = periodic_noise(H, W, rng, 18, 3, aniso=0.45)
    fine = rng.normal(0, 1, (H, W)).astype(np.float32)
    lum = 1 + (mott - 0.5) * mamp * 2 + (fib - 0.5) * famp * 2 + fine * 0.012
    for c in range(3):
        base[..., c] *= lum
    # soft vignette (edges darker slightly)
    vx = (x / W - 0.5) * 2; vy = (y / H - 0.5) * 2
    vig = 1 - 0.10 * np.clip((vx ** 2 + vy ** 2) * 0.75, 0, 1)
    base *= vig[..., None]
    img = Image.fromarray(base.clip(0, 255).astype(np.uint8))
    img.save(ASSETS / f"bg_{name}.jpg", quality=90)


def make_board():
    S = 1024
    base = np.array([26, 28, 32], np.float32) / 255.0
    mott = periodic_noise(S, S, rng, 4, 4)
    n = rng.normal(0, 1, (S // 8, S)).astype(np.float32)
    n = np.asarray(Image.fromarray(((n * 28) + 128).clip(0, 255).astype(np.uint8)).resize((S, S), Image.BICUBIC), np.float32)
    n = (n - 128) / 28.0
    fine = rng.normal(0, 1, (S, S)).astype(np.float32) * 0.02
    lum = 1.0 + (mott - 0.5) * 0.5 + n * 0.10 + fine
    img = np.zeros((S, S, 3), np.float32)
    for c in range(3):
        img[..., c] = base[c] * lum * (1.0 + (0.04 if c == 2 else 0.0) * (mott - 0.5))
    Image.fromarray((img.clip(0, 1) * 255).astype(np.uint8)).save(ASSETS / "board.jpg", quality=90)


if __name__ == "__main__":
    for name, p in THEMES.items():
        make_theme(name, p)
        print("bg", name)
    make_board()
    print("board ok")

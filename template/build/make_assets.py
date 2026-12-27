#!/usr/bin/env python3
"""Generate paper/board textures, grain, and torn halftone cutouts from the cover art."""
import math, random, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageChops

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
ART_JPG = Path("/tmp/opencode/lagu/art.jpg") if Path("/tmp/opencode/lagu/art.jpg").exists() else ASSETS / "art-src.jpg"
COVER_JPG = Path("/tmp/opencode/lagu/cover.jpg")
INK = (22, 19, 15)
CREAM = (236, 227, 210)

rng = np.random.default_rng(20261227)
random.seed(20261227)


def periodic_noise(size, freqs, rng, octaves=4):
    """Seamless tileable smooth noise via random-phase sinusoids."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / size
    out = np.zeros((size, size), np.float32)
    for o in range(octaves):
        amp = 0.5 ** o
        k = 1 + o * 2
        for _ in range(6):
            fx, fy = rng.integers(1, k + 2, 2)
            ph = rng.uniform(0, 2 * math.pi)
            a = rng.uniform(0, 2 * math.pi)
            out += amp * np.sin(2 * math.pi * (fx * x * np.cos(a) + fy * y * np.sin(a)) + ph)
    out -= out.min(); out /= out.max()
    return out


def make_paper():
    S = 1024
    base = np.array([232, 223, 207], np.float32) / 255.0
    mott = periodic_noise(S, None, rng, 4)
    fine = rng.normal(0, 1, (S, S)).astype(np.float32)
    # soften fine noise
    fine = np.asarray(Image.fromarray(((fine * 30) + 128).clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6)), np.float32)
    fine = (fine - 128) / 30.0
    # fibers: sparse directional streaks
    fib = np.zeros((S, S), np.float32)
    for _ in range(420):
        x0, y0 = rng.integers(0, S, 2)
        ln = rng.integers(10, 60)
        ang = rng.normal(0.0, 0.5)
        for i in range(ln):
            x = int(x0 + i * math.cos(ang)) % S; y = int(y0 + i * math.sin(ang)) % S
            fib[y, x] += rng.normal(0, 0.5)
    fib = np.asarray(Image.fromarray(((fib * 40) + 128).clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.1)), np.float32)
    fib = (fib - 128) / 40.0
    lum = 1.0 + (mott - 0.5) * 0.055 + fine * 0.022 + fib * 0.018
    img = np.zeros((S, S, 3), np.float32)
    for c in range(3):
        img[..., c] = base[c] * lum + (0.012 * (mott - 0.5)) * (1 if c == 2 else -0.4)
    out = Image.fromarray((img.clip(0, 1) * 255).astype(np.uint8))
    # specks
    d = ImageDraw.Draw(out, "RGBA")
    for _ in range(240):
        x, y = rng.integers(0, S, 2)
        r = rng.choice([0, 0, 1, 1, 2])
        d.ellipse([x, y, x + int(r), y + int(r)], fill=(70, 55, 40, int(rng.integers(18, 55))))
    out.save(ASSETS / "paper.jpg", quality=92)


def make_board():
    S = 1024
    base = np.array([30, 24, 19], np.float32) / 255.0
    mott = periodic_noise(S, None, rng, 4)
    # vertical-ish wood streaks: stretch noise along y
    n = rng.normal(0, 1, (S // 8, S)).astype(np.float32)
    n = np.asarray(Image.fromarray(((n * 28) + 128).clip(0, 255).astype(np.uint8)).resize((S, S), Image.BICUBIC), np.float32)
    n = (n - 128) / 28.0
    fine = rng.normal(0, 1, (S, S)).astype(np.float32) * 0.018
    lum = 1.0 + (mott - 0.5) * 0.30 + n * 0.085 + fine
    img = np.zeros((S, S, 3), np.float32)
    for c in range(3):
        img[..., c] = base[c] * lum
    Image.fromarray((img.clip(0, 1) * 255).astype(np.uint8)).save(ASSETS / "board.jpg", quality=90)


def make_grain():
    S = 512
    r = rng.normal(0.5, 0.18, (S, S)).clip(0, 1)
    a = (np.abs(rng.normal(0, 1, (S, S))).clip(0, 3) / 3 * 46).astype(np.uint8)
    arr = np.zeros((S, S, 4), np.uint8)
    arr[..., :3] = (r * 255).astype(np.uint8)[..., None]
    arr[..., 3] = a
    Image.fromarray(arr, "RGBA").save(ASSETS / "grain.png")


def halftone(gray, cell=6.0, angle=32.0, dot=0.62, paper=CREAM, ink=INK, seed=1):
    """gray: PIL L image. Returns RGB halftone image."""
    W, H = gray.size
    g = np.asarray(gray.filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 255.0
    # rotate sampling grid: iterate over rotated lattice covering image
    out = Image.new("RGB", (W, H), paper)
    d = ImageDraw.Draw(out)
    th = math.radians(angle)
    ct, st = math.cos(th), math.sin(th)
    diag = int(math.hypot(W, H) / cell) + 4
    rr = random.Random(seed)
    for j in range(-diag, diag):
        for i in range(-diag, diag):
            u = i * cell; v = j * cell
            x = u * ct - v * st + W / 2; y = u * st + v * ct + H / 2
            if x < -cell or y < -cell or x > W + cell or y > H + cell:
                continue
            xi = int(round(x)); yi = int(round(y))
            # average luminance in small neighborhood
            x0, x1 = max(0, xi - 2), min(W, xi + 3); y0, y1 = max(0, yi - 2), min(H, yi + 3)
            if x0 >= x1 or y0 >= y1: continue
            lum = float(g[y0:y1, x0:x1].mean())
            dark = 1.0 - lum
            r = (dark ** 0.92) * cell * dot * (0.94 + rr.random() * 0.12)
            if r > 0.35:
                d.ellipse([x - r, y - r, x + r, y + r], fill=ink)
    return out


def torn_polygon(w, h, jitter=7.0, seed=0, corner=18):
    """Return list of points around a w x h rectangle with a torn/ripped edge."""
    r = random.Random(seed)
    pts = []
    def edge(p0, p1, amp):
        n = max(3, int(math.hypot(p1[0] - p0[0], p1[1] - p0[1]) / 26))
        for i in range(n):
            t = i / n
            x = p0[0] + (p1[0] - p0[0]) * t
            y = p0[1] + (p1[1] - p0[1]) * t
            # normal
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]
            L = math.hypot(dx, dy) or 1
            nx, ny = -dy / L, dx / L
            off = r.uniform(-amp, amp) + (r.uniform(-amp * 0.9, amp * 0.9) if i % 3 == 0 else 0)
            pts.append((x + nx * off, y + ny * off))
    edge((corner, 0), (w - corner, 0), jitter)
    edge((w, corner), (w, h - corner), jitter * 0.9)
    edge((w - corner, h), (corner, h), jitter)
    edge((0, h - corner), (0, corner), jitter * 0.9)
    return pts


def make_cutout(src, box, out_name, out_h, border=26, seed=1, cell=5.5, angle=35, flip=False, paper=CREAM, ink=INK, extra_pad=None):
    img = src.crop(box).convert("L")
    if flip: img = ImageOps.mirror(img)
    img = ImageOps.autocontrast(img, cutoff=1)
    if extra_pad:
        img = ImageOps.expand(img, border=extra_pad, fill=0)
    out_w = int(round(out_h * img.width / img.height))
    img = img.resize((out_w, out_h), Image.LANCZOS)
    ht = halftone(img, cell=cell, angle=angle, paper=paper, ink=ink, seed=seed)
    # uneven border
    r = random.Random(seed + 7)
    ml, mt = int(border * r.uniform(0.75, 1.3)), int(border * r.uniform(0.75, 1.35))
    mr, mb = int(border * r.uniform(0.9, 1.7)), int(border * r.uniform(1.0, 2.2))
    W, H = ht.width + ml + mr, ht.height + mt + mb
    sheet = Image.new("RGB", (W, H), paper)
    # subtle paper fiber noise on border
    arr = np.asarray(sheet, np.float32) + rng.normal(0, 3.2, (H, W, 1)).astype(np.float32)
    sheet = Image.fromarray(arr.clip(0, 255).astype(np.uint8))
    sheet.paste(ht, (ml, mt))
    # soft crease/dirt along inner photo edge
    d = ImageDraw.Draw(sheet, "RGBA")
    d.rectangle([ml - 1, mt - 1, ml + out_w, mt + out_h], outline=(40, 32, 24, 120), width=2)
    # torn mask
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(torn_polygon(W, H, jitter=6.5, seed=seed, corner=int(min(W, H) * 0.05)), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(0.45))
    rgba = sheet.convert("RGBA")
    rgba.putalpha(mask)
    rgba.save(ASSETS / out_name)
    return rgba.size


def main():
    make_paper(); make_board(); make_grain()
    art = Image.open(ART_JPG)  # 790 x 768 (window, cup, curtain)
    print("art", art.size)
    crops = {
        # name: (box, out_h, border, seed, flip)
        "ph_window":  ((0, 0, 790, 768), 620, 30, 11, False),
        "ph_pane":    ((120, 0, 470, 560), 700, 28, 12, False),
        "ph_tree":    ((150, 10, 440, 370), 640, 26, 13, False),
        "ph_curtain": ((410, 0, 705, 730), 760, 28, 14, False),
        "ph_cup":     ((225, 520, 465, 690), 520, 30, 15, False),
        "ph_sill":    ((0, 455, 575, 768), 500, 30, 16, False),
        "ph_pane2":   ((120, 0, 470, 560), 700, 28, 17, True),
    }
    for name, (box, h, b, seed, flip) in crops.items():
        size = make_cutout(art, box, name + ".png", h, border=b, seed=seed, flip=flip)
        print(name, size)
    # color cover polaroid (keeps original sepia art, torn white border)
    full = Image.open(COVER_JPG).convert("RGB")
    # trim nothing: 1408x768 whole cover incl. rose bands; convert bands? keep as is.
    out_h = 760
    out_w = int(round(out_h * full.width / full.height))
    full = full.resize((out_w, out_h), Image.LANCZOS)
    border = 34; ml = 34; mt = 34; mr = 42; mb = 88
    W, H = out_w + ml + mr, out_h + mt + mb
    sheet = Image.new("RGB", (W, H), CREAM)
    arr = np.asarray(sheet, np.float32) + rng.normal(0, 3.0, (H, W, 1)).astype(np.float32)
    sheet = Image.fromarray(arr.clip(0, 255).astype(np.uint8))
    sheet.paste(full, (ml, mt))
    d = ImageDraw.Draw(sheet, "RGBA")
    d.rectangle([ml - 1, mt - 1, ml + out_w, mt + out_h], outline=(40, 32, 24, 120), width=2)
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(torn_polygon(W, H, jitter=7.0, seed=21, corner=26), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(0.5))
    rgba = sheet.convert("RGBA"); rgba.putalpha(mask)
    rgba.save(ASSETS / "ph_cover.png")
    print("ph_cover", rgba.size)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Generate Nuru OS wallpapers (1366x768, the Surface RT screen) and their thumbnails."""
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = sys.argv[1] if len(sys.argv) > 1 else "overlay/usr/share/nuru/wallpapers"
W, H = 1366, 768
os.makedirs(OUT, exist_ok=True)


def vgrad(stops):
    """Vertical gradient from a list of (position 0..1, (r,g,b))."""
    y = np.linspace(0, 1, H)[:, None]
    img = np.zeros((H, W, 3))
    for c in range(3):
        xs = [p for p, _ in stops]
        ys = [col[c] for _, col in stops]
        img[:, :, c] = np.interp(y, xs, ys) * np.ones((1, W))
    return img


def glow(img, cx, cy, radius, color, strength):
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / radius
    a = np.clip(1 - d, 0, 1) ** 2 * strength
    for c in range(3):
        img[:, :, c] = img[:, :, c] * (1 - a) + color[c] * a
    return img


def to_image(arr):
    return Image.fromarray(np.clip(arr, 0, 255).astype("uint8"))


def acacia(draw, x, ground, s, color):
    draw.line([(x, ground), (x + 4 * s, ground - 55 * s)], fill=color, width=max(3, int(5 * s)))
    draw.line([(x + 4 * s, ground - 55 * s), (x - 20 * s, ground - 75 * s)], fill=color, width=max(2, int(3 * s)))
    draw.line([(x + 4 * s, ground - 55 * s), (x + 30 * s, ground - 78 * s)], fill=color, width=max(2, int(3 * s)))
    draw.ellipse([x - 70 * s, ground - 95 * s, x + 80 * s, ground - 70 * s], fill=color)


walls = {}

# 1. Kilimanjaro sunrise
a = vgrad([(0, (40, 22, 70)), (0.45, (190, 80, 70)), (0.62, (250, 170, 90)), (1, (60, 35, 30))])
a = glow(a, 900, 470, 420, (255, 210, 120), 0.6)
im = to_image(a)
d = ImageDraw.Draw(im)
d.polygon([(250, 560), (560, 360), (640, 330), (700, 335), (760, 360), (1100, 560)], fill=(52, 34, 48))
d.polygon([(560, 360), (640, 330), (700, 335), (760, 360), (715, 372), (690, 360), (660, 375), (620, 362)], fill=(235, 235, 245))
d.rectangle([0, 560, W, H], fill=(38, 26, 22))
for x, s in ((140, 1.3), (1180, 1.0), (1290, 0.7)):
    acacia(d, x, 565, s, (25, 16, 14))
walls["kilimanjaro"] = im

# 2. Zanzibar ocean
a = vgrad([(0, (120, 200, 235)), (0.5, (205, 235, 245)), (0.52, (20, 160, 170)), (0.75, (40, 200, 190)), (0.76, (240, 225, 190)), (1, (225, 205, 165))])
a = glow(a, 300, 230, 260, (255, 250, 225), 0.7)
im = to_image(a)
d = ImageDraw.Draw(im)
for i in range(9):
    y = 420 + i * 18
    d.line([(0, y), (W, y + 6)], fill=(255, 255, 255), width=1)
im = im.filter(ImageFilter.GaussianBlur(1.2))
walls["zanzibar"] = im

# 3. Savannah sunset
a = vgrad([(0, (60, 20, 50)), (0.4, (200, 60, 40)), (0.7, (250, 150, 50)), (1, (30, 15, 10))])
a = glow(a, 683, 520, 300, (255, 220, 120), 0.85)
im = to_image(a)
d = ImageDraw.Draw(im)
d.ellipse([583, 420, 783, 620], fill=(255, 205, 110))
d.rectangle([0, 600, W, H], fill=(28, 14, 10))
for x, s in ((260, 1.6), (980, 1.2), (1150, 0.8), (90, 0.7)):
    acacia(d, x, 605, s, (28, 14, 10))
walls["savannah"] = im

# 4. Night sky over the bush
a = vgrad([(0, (6, 8, 25)), (0.7, (18, 28, 60)), (1, (8, 10, 18))])
im = to_image(a)
d = ImageDraw.Draw(im)
rnd = random.Random(7)
for _ in range(700):
    x, y, r = rnd.randint(0, W), rnd.randint(0, 560), rnd.choice((0.6, 0.8, 1, 1, 1.5, 2))
    b = rnd.randint(150, 255)
    d.ellipse([x - r, y - r, x + r, y + r], fill=(b, b, min(255, b + 20)))
band = Image.new("L", (W, H), 0)
bd = ImageDraw.Draw(band)
bd.polygon([(0, 520), (W, 60), (W, 220), (0, 680)], fill=70)
band = band.filter(ImageFilter.GaussianBlur(70))
im = Image.composite(Image.new("RGB", (W, H), (150, 150, 200)), im, band)
d = ImageDraw.Draw(im)
d.rectangle([0, 640, W, H], fill=(5, 6, 12))
acacia(d, 1100, 645, 1.3, (5, 6, 12))
walls["night-sky"] = im

# 5. Midnight minimal
a = vgrad([(0, (20, 24, 32)), (1, (8, 10, 14))])
a = glow(a, 1200, 100, 700, (60, 50, 30), 0.35)
walls["midnight"] = to_image(a)

# 6. Rainforest green
a = vgrad([(0, (10, 45, 30)), (1, (5, 20, 15))])
im = to_image(a)
bok = Image.new("RGB", (W, H), (0, 0, 0))
bd = ImageDraw.Draw(bok)
rnd = random.Random(3)
for _ in range(45):
    x, y, r = rnd.randint(0, W), rnd.randint(0, H), rnd.randint(20, 90)
    g = rnd.randint(60, 140)
    bd.ellipse([x - r, y - r, x + r, y + r], fill=(g // 3, g, g // 2))
bok = bok.filter(ImageFilter.GaussianBlur(25))
walls["rainforest"] = Image.blend(im, Image.fromarray(np.maximum(np.array(im), np.array(bok))), 0.6)

# 7. Aurora waves
a = vgrad([(0, (15, 10, 35)), (1, (5, 5, 15))])
yy, xx = np.mgrid[0:H, 0:W]
for k, (col, ph, amp, base) in enumerate((((40, 220, 170), 0.0, 60, 300), ((150, 80, 230), 1.3, 80, 380), ((245, 166, 35), 2.4, 40, 470))):
    curve = base + amp * np.sin(xx / 210 + ph) + 25 * np.sin(xx / 77 + ph * 2)
    dist = np.abs(yy - curve)
    al = np.clip(1 - dist / 70, 0, 1) ** 2 * 0.75
    for c in range(3):
        a[:, :, c] = a[:, :, c] * (1 - al) + col[c] * al
walls["aurora"] = to_image(a).filter(ImageFilter.GaussianBlur(6))

# 8. Nuru glow (the original)
src = os.path.join(os.path.dirname(OUT.rstrip("/")), "wallpaper.png")
if os.path.exists(src):
    walls["nuru-glow"] = Image.open(src).convert("RGB")

for name, im in walls.items():
    im = im.resize((W, H))
    im.save(os.path.join(OUT, name + ".jpg"), quality=88, optimize=True)
    im.resize((240, 135), Image.LANCZOS).save(os.path.join(OUT, name + ".thumb.jpg"), quality=85)
print("wallpapers:", ", ".join(sorted(walls)))

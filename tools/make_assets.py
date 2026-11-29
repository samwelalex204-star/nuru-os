#!/usr/bin/env python3
"""Generate Nuru OS icons (SVG), logo and wallpaper. Run once; output is committed."""
import math, os, sys
OUT = sys.argv[1] if len(sys.argv) > 1 else "overlay/usr/share/nuru"
os.makedirs(f"{OUT}/icons", exist_ok=True)
S = 'fill="none" stroke="#FFFFFF" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"'
ICONS = {
 "play": f'<rect x="5" y="10" width="38" height="28" rx="8" {S}/><path d="M20 17 L31 24 L20 31 Z" fill="#FFFFFF"/>',
 "globe": f'<circle cx="24" cy="24" r="18" {S}/><ellipse cx="24" cy="24" rx="8" ry="18" {S}/><path d="M6 24 H42 M9 14 H39 M9 34 H39" {S}/>',
 "music": f'<path d="M18 36 V10 L38 6 V30" {S}/><circle cx="13" cy="36" r="5" {S}/><circle cx="33" cy="31" r="5" {S}/>',
 "film": f'<rect x="7" y="8" width="34" height="32" rx="4" {S}/><path d="M15 8 V40 M33 8 V40 M7 16 H15 M7 24 H15 M7 32 H15 M33 16 H41 M33 24 H41 M33 32 H41" {S}/>',
 "image": f'<rect x="6" y="9" width="36" height="30" rx="5" {S}/><circle cx="17" cy="19" r="3.5" {S}/><path d="M8 36 L20 25 L28 32 L33 27 L41 35" {S}/>',
 "folder": f'<path d="M6 14 a3 3 0 0 1 3-3 H19 l4 5 H39 a3 3 0 0 1 3 3 V36 a3 3 0 0 1 -3 3 H9 a3 3 0 0 1 -3-3 Z" {S}/>',
 "gear": f'<circle cx="24" cy="24" r="6" {S}/>' + "".join(
     f'<path d="M{24+13*math.cos(a):.1f} {24+13*math.sin(a):.1f} L{24+18*math.cos(a):.1f} {24+18*math.sin(a):.1f}" {S}/>'
     for a in [i*math.pi/4 for i in range(8)]) + f'<circle cx="24" cy="24" r="13" {S}/>',
 "terminal": f'<rect x="5" y="9" width="38" height="30" rx="5" {S}/><path d="M13 19 L19 24 L13 29 M23 30 H33" {S}/>',
 "home": f'<path d="M7 22 L24 8 L41 22 M12 18 V40 H36 V18" {S}/><path d="M20 40 V29 H28 V40" {S}/>',
 "apps": f'<rect x="8" y="8" width="13" height="13" rx="3" {S}/><rect x="27" y="8" width="13" height="13" rx="3" {S}/><rect x="8" y="27" width="13" height="13" rx="3" {S}/><rect x="27" y="27" width="13" height="13" rx="3" {S}/>',
 "close": f'<path d="M13 13 L35 35 M35 13 L13 35" {S}/>',
 "keyboard": f'<rect x="4" y="12" width="40" height="24" rx="4" {S}/><path d="M10 19 H12 M17 19 H19 M24 19 H26 M31 19 H33 M38 19 H38.5 M10 25 H12 M17 25 H19 M24 25 H26 M31 25 H33 M15 31 H33" {S}/>',
 "power": f'<path d="M24 6 V22" {S}/><path d="M15 12 a15 15 0 1 0 18 0" {S}/>',
 "wifi": f'<path d="M6 18 a26 26 0 0 1 36 0 M12 25 a17 17 0 0 1 24 0 M18 32 a8 8 0 0 1 12 0" {S}/><circle cx="24" cy="38" r="2.5" fill="#FFFFFF"/>',
 "search": f'<circle cx="21" cy="21" r="12" {S}/><path d="M30 30 L41 41" {S}/>',
 "sound": f'<path d="M8 19 H15 L25 10 V38 L15 29 H8 Z" {S}/><path d="M31 17 a9 9 0 0 1 0 14 M36 12 a16 16 0 0 1 0 24" {S}/>',
 "display": f'<circle cx="24" cy="24" r="8" {S}/>' + "".join(
     f'<path d="M{24+13*math.cos(a):.1f} {24+13*math.sin(a):.1f} L{24+18*math.cos(a):.1f} {24+18*math.sin(a):.1f}" {S}/>'
     for a in [i*math.pi/4 for i in range(8)]),
 "language": f'<path d="M6 12 H26 M16 8 V12 M10 12 a14 14 0 0 0 14 14 M22 12 a14 14 0 0 1 -14 14" {S}/><path d="M26 40 L33 22 L40 40 M28.5 34 H37.5" {S}/>',
 "update": f'<path d="M38 18 a15 15 0 1 0 1 10" {S}/><path d="M39 8 V18 H29" {S}/>',
 "storage": f'<ellipse cx="24" cy="12" rx="15" ry="5" {S}/><path d="M9 12 V36 a15 5 0 0 0 30 0 V12 M9 24 a15 5 0 0 0 30 0" {S}/>',
 "info": f'<circle cx="24" cy="24" r="18" {S}/><path d="M24 22 V34" {S}/><circle cx="24" cy="15" r="2" fill="#FFFFFF"/>',
 "doc": f'<path d="M12 5 H29 L37 13 V43 H12 Z" {S}/><path d="M29 5 V13 H37 M17 21 H32 M17 27 H32 M17 33 H27" {S}/>',
 "sheet": f'<rect x="7" y="8" width="34" height="32" rx="4" {S}/><path d="M7 18 H41 M7 28 H41 M19 8 V40 M30 8 V40" {S}/>',
 "slides": f'<rect x="6" y="8" width="36" height="26" rx="3" {S}/><path d="M24 34 V41 M16 41 H32" {S}/><path d="M14 27 L20 20 L25 24 L33 15" {S}/>',
 "notes": f'<path d="M10 6 H32 L38 12 V42 H10 Z" {S}/><path d="M16 18 H32 M16 25 H32 M16 32 H26" {S}/>',
 "calc": f'<rect x="10" y="5" width="28" height="38" rx="4" {S}/><rect x="15" y="10" width="18" height="8" rx="1.5" {S}/><path d="M16 25 H18 M23 25 H25 M30 25 H32 M16 31 H18 M23 31 H25 M30 31 H32 M16 37 H18 M23 37 H25 M30 37 H32" {S}/>',
 "brightness": f'<circle cx="24" cy="24" r="7" fill="#FFFFFF"/>' + "".join(
     f'<path d="M{24+12*math.cos(a):.1f} {24+12*math.sin(a):.1f} L{24+17*math.cos(a):.1f} {24+17*math.sin(a):.1f}" {S}/>'
     for a in [i*math.pi/4 for i in range(8)]),
 "camera": f'<path d="M6 16 a3 3 0 0 1 3-3 H15 l3-4 H30 l3 4 H39 a3 3 0 0 1 3 3 V37 a3 3 0 0 1 -3 3 H9 a3 3 0 0 1 -3-3 Z" {S}/><circle cx="24" cy="26" r="7" {S}/>',
 "rotate": f'<rect x="14" y="6" width="20" height="36" rx="3" {S}/><path d="M38 14 a16 16 0 0 1 2 18" {S}/><path d="M36 30 L40 33 L43 28" {S}/>',
 "moon": f'<path d="M33 8 a17 17 0 1 0 7 26 a13 13 0 0 1 -7 -26 Z" {S}/>',
 "lock": f'<rect x="10" y="21" width="28" height="21" rx="4" {S}/><path d="M16 21 V15 a8 8 0 0 1 16 0 V21" {S}/><circle cx="24" cy="31" r="2.5" fill="#FFFFFF"/>',
 "install": f'<path d="M24 6 V28 M15 20 L24 29 L33 20" {S}/><rect x="7" y="32" width="34" height="10" rx="3" {S}/>',
}
for name, body in ICONS.items():
    with open(f"{OUT}/icons/{name}.svg", "w") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="48" height="48">{body}</svg>\n')

# Logo: a rising sun (nuru = light) over the wordmark-free mark
rays = "".join(
    f'<path d="M{64+38*math.cos(a):.1f} {74-38*math.sin(a):.1f} L{64+52*math.cos(a):.1f} {74-52*math.sin(a):.1f}" stroke="#F5A623" stroke-width="7" stroke-linecap="round"/>'
    for a in [math.pi*i/6 for i in range(0, 7)])
logo = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128">
<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFD36B"/><stop offset="1" stop-color="#F5A623"/></linearGradient></defs>
<path d="M34 74 a30 30 0 0 1 60 0 Z" fill="url(#g)"/>{rays}
<path d="M18 86 H110" stroke="#F5A623" stroke-width="7" stroke-linecap="round"/>
<path d="M36 100 H92" stroke="#F5A623" stroke-width="6" stroke-linecap="round" opacity="0.6"/>
</svg>
'''
open(f"{OUT}/icons/logo.svg", "w").write(logo)

# Wallpaper 1366x768: deep night blue to warm horizon glow
from PIL import Image, ImageDraw, ImageFilter
W, H = 1366, 768
img = Image.new("RGB", (W, H))
px = img.load()
for y in range(H):
    t = y / H
    r = int(14 + 30 * t**3); g = int(17 + 18 * t**3); b = int(26 + 10 * t)
    for x in range(W):
        px[x, y] = (r, g, b)
glow = Image.new("L", (W, H), 0)
d = ImageDraw.Draw(glow)
d.ellipse((W*0.15, H*0.62, W*0.85, H*1.45), fill=150)
glow = glow.filter(ImageFilter.GaussianBlur(120))
gold = Image.new("RGB", (W, H), (245, 166, 35))
img = Image.composite(gold, img, glow.point(lambda v: int(v * 0.55)))
img.save(f"{OUT}/wallpaper.png", optimize=True)
print("assets written to", OUT)

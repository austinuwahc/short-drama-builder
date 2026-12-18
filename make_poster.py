#!/usr/bin/env python3
"""make_poster.py - a 1080x1920 drama poster / cover image.

Usage:
  python make_poster.py ART out.jpg BADGE SUBTITLE ["TITLE LINE 1|TITLE LINE 2"]

  ART       one picture -> single close-up poster;
            2-5 pictures joined with "+" -> slanted-panel collage, one character per panel.
            Optional face position per picture as fractions of its width/height:
            "a.png@0.5:0.4+b.png+c.png@0.53:0.55" (default 0.5:0.45).
            Collage layout: 2 = 1+1, 3 = 1 wide + 2, 4 = 2+2, 5 = 2+3.
            The words sit on their own dark band across the middle, so they never cover a face.
  BADGE     e.g. "EPISODE ONE", "FINAL EPISODE", "FULL STORY" (a bare number N -> "EPISODE <N in words>")
  SUBTITLE  one short teaser line (about 26 characters max)
  TITLE     the drama name, big and yellow; "|" splits it over two lines

Fonts: Anton (title) and Archivo Black (badge), from Google Fonts; falls back to Poppins Bold.
"""
import sys, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

art, out, part, tagline = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
title = sys.argv[5] if len(sys.argv) > 5 else "SHORT DRAMA"

def font_path(*cands):
    for c in cands:
        if os.path.exists(c):
            return c
    return "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf"
GF = "/usr/share/fonts/truetype/google-fonts"
ANTON = font_path(f"{GF}/ofl/anton/Anton-Regular.ttf", f"{GF}/Anton-Regular.ttf")
BLACK = font_path(f"{GF}/ofl/archivoblack/ArchivoBlack-Regular.ttf", f"{GF}/Poppins-Bold.ttf")
W, H = 1080, 1920
SIDE = 70
YELLOW, RED, WHITE = (255, 214, 0), (214, 20, 28), (255, 255, 255)
WORDS = {1: "ONE", 2: "TWO", 3: "THREE", 4: "FOUR", 5: "FIVE", 6: "SIX", 7: "SEVEN", 8: "EIGHT", 9: "NINE", 10: "TEN"}

def punch(im):
    im = ImageEnhance.Contrast(im).enhance(1.15)
    im = ImageEnhance.Color(im).enhance(1.18)
    return ImageEnhance.Sharpness(im).enhance(1.3)

def parse(spec):
    if "@" in spec:
        path, pos = spec.rsplit("@", 1)
        fx, fy = (float(v) for v in pos.split(":"))
    else:
        path, fx, fy = spec, 0.5, 0.45
    return path, fx, fy

specs = [parse(s) for s in art.split("+") if s.strip()]
COLLAGE = len(specs) >= 2

if not COLLAGE:
    img = punch(Image.open(specs[0][0]).convert("RGB"))
    s = max(W / img.width, H / img.height)
    img = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    l, t = (img.width - W) // 2, (img.height - H) // 2
    img = img.crop((l, t, l + W, t + H))
    shade = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(shade)
    for y in range(H):
        if y < 760:
            a = int(225 * (1 - y / 760) ** 1.3)
        elif y > 1060:
            a = int(240 * ((y - 1060) / (H - 1060)) ** 0.9)
        else:
            a = 0
        d.line([(0, y), (W, y)], fill=a)
    img = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), img, shade)
else:
    BAND_TOP, BAND_BOT = 690, 1230
    SLANT, ZOOM = 46, 1.22
    n = min(len(specs), 5)
    rows = {2: [1, 1], 3: [1, 2], 4: [2, 2], 5: [2, 3]}[n]
    row_box = [(0, BAND_TOP + 40), (BAND_BOT - 40, H)]
    face_y = [420, 1500]
    img = Image.new("RGB", (W, H), (0, 0, 0))
    lines = []
    k = 0
    for r, count in enumerate(rows):
        y0, y1 = row_box[r]
        ph = y1 - y0
        cuts = [round(W * i / count) for i in range(count + 1)]
        for c in range(count):
            path, fx, fy = specs[k]; k += 1
            xl_t = cuts[c] + (SLANT if c > 0 else 0); xl_b = cuts[c] - (SLANT if c > 0 else 0)
            xr_t = cuts[c + 1] + (SLANT if c < count - 1 else 0); xr_b = cuts[c + 1] - (SLANT if c < count - 1 else 0)
            poly = [(xl_t, y0), (xr_t, y0), (xr_b, y1), (xl_b, y1)]
            bx0, bx1 = min(xl_t, xl_b), max(xr_t, xr_b)
            bw = bx1 - bx0
            src = punch(Image.open(path).convert("RGB"))
            sc = max(bw / src.width, ph / src.height) * ZOOM
            src = src.resize((round(src.width * sc), round(src.height * sc)), Image.LANCZOS)
            ox = (bx0 + bw / 2) - fx * src.width
            oy = face_y[r] - fy * src.height
            ox = min(bx0, max(bx1 - src.width, ox))
            oy = min(y0, max(y1 - src.height, oy))
            canvas = Image.new("RGB", (W, H), (0, 0, 0))
            canvas.paste(src, (round(ox), round(oy)))
            mask = Image.new("L", (W, H), 0)
            ImageDraw.Draw(mask).polygon(poly, fill=255)
            img = Image.composite(canvas, img, mask)
            if c > 0:
                lines.append(((xl_t, y0), (xl_b, y1)))
    d = ImageDraw.Draw(img)
    for a, b in lines:
        d.line([a, b], fill=(0, 0, 0), width=16)
        d.line([a, b], fill=YELLOW, width=5)
    shade = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(shade)
    FADE = 120
    for y in range(BAND_TOP - FADE, BAND_BOT + FADE):
        if y < BAND_TOP:
            a = int(255 * ((y - (BAND_TOP - FADE)) / FADE) ** 1.5)
        elif y > BAND_BOT:
            a = int(255 * (1 - (y - BAND_BOT) / FADE) ** 1.5)
        else:
            a = 245
        sd.line([(0, y), (W, y)], fill=a)
    for y in range(H - 160, H):
        sd.line([(0, y), (W, y)], fill=int(200 * (y - (H - 160)) / 160))
    img = Image.composite(Image.new("RGB", (W, H), (8, 6, 6)), img, shade)

vig = Image.new("L", (W, H), 0)
vd = ImageDraw.Draw(vig)
for x in range(140):
    a = int(130 * (1 - x / 140) ** 2)
    vd.line([(x, 0), (x, H)], fill=a)
    vd.line([(W - 1 - x, 0), (W - 1 - x, H)], fill=a)
img = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), img, vig)

layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
draw = ImageDraw.Draw(layer)

def fit(text, path, max_w, start, min_size=40):
    size = start
    while size > min_size:
        f = ImageFont.truetype(path, size)
        if draw.textlength(text, font=f) <= max_w:
            return f
        size -= 4
    return ImageFont.truetype(path, min_size)

def shadowed(text, y, f, fill, stroke):
    w = draw.textlength(text, font=f)
    x = (W - w) / 2
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((x + 8, y + 10), text, font=f, fill=(0, 0, 0, 200), stroke_width=stroke, stroke_fill=(0, 0, 0, 200))
    layer.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
    draw.text((x, y), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0))

def box_line(text, y, f, fg, bg, pad_x=28, pad_y=14):
    w = draw.textlength(text, font=f)
    asc, _ = f.getmetrics()
    top = f.getbbox(text)[1]
    x = (W - w) / 2
    draw.rounded_rectangle([(x - pad_x, y + top - pad_y), (x + w + pad_x, y + asc + pad_y)], radius=14, fill=bg + (255,))
    draw.text((x, y), text, font=f, fill=fg)

tl = [x.strip().upper() for x in title.split("|") if x.strip()]
sub = [x.strip().upper() for x in tagline.split("|") if x.strip()][:2]
p = str(part).strip()
badge = f"EPISODE {WORDS.get(int(p), p)}" if p.isdigit() else p.upper()
fb = ImageFont.truetype(BLACK, 50 if COLLAGE else 54)
name_max = 150 if COLLAGE else 200
common = ImageFont.truetype(ANTON, min(fit(ln, ANTON, W - 2 * SIDE, name_max).size for ln in tl))
subf = [fit(ln, ANTON, W - 2 * SIDE - 60, 70 if COLLAGE else 76) for ln in sub]
block = len(tl) * (common.size + 6) + 22 + sum(f.size + 12 for f in subf) + 26 + 70
y = (BAND_TOP + BAND_BOT - block) / 2 - 10 if COLLAGE else 300
for ln in tl:
    shadowed(ln, y, common, YELLOW, 9)
    y += common.size + 6
y += 22
for ln, f in zip(sub, subf):
    shadowed(ln, y, f, WHITE, 5)
    y += f.size + 12
y += 26
box_line(badge, y, fb, WHITE, RED, pad_x=30, pad_y=16)
text_bottom = int(y + 70)
if COLLAGE:
    draw.line([(0, BAND_TOP - 4), (W, BAND_TOP - 4)], fill=RED + (255,), width=6)
    draw.line([(0, BAND_BOT + 4), (W, BAND_BOT + 4)], fill=RED + (255,), width=6)

img = Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")
img.save(out, "JPEG", quality=93)
print("saved", out, "text ends at", text_bottom)

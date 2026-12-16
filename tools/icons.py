"""Kreye ikòn Android yo apati yon imaj (PNG/JPG/WEBP). Itilize pa prepare.py."""
from PIL import Image, ImageDraw
import os

SIZES = {'mdpi': 48, 'hdpi': 72, 'xhdpi': 96, 'xxhdpi': 144, 'xxxhdpi': 192}
NOTIF = {'mdpi': 24, 'hdpi': 36, 'xhdpi': 48, 'xxhdpi': 72, 'xxxhdpi': 96}

def square(im, bg=None):
    im = im.convert('RGBA')
    w, h = im.size
    s = max(w, h)
    out = Image.new('RGBA', (s, s), bg or (0, 0, 0, 0))
    out.paste(im, ((s - w) // 2, (s - h) // 2), im)
    return out

def launcher(src, res, bg='#FFFFFF', scale=70):
    """Ikòn app la. scale = gwosè logo a an % nan pati vizib ikòn nan (40-100).
    - mipmap-*/ic_launcher(.round).png: ikòn klasik (Android < 8)
    - mipmap-*/ic_launcher_foreground.png + mipmap-anydpi-v26: ikòn adaptif (Android 8+), pou logo a pa vin piti nan yon sèk blan
    """
    im = square(Image.open(src))
    scale = max(40, min(100, int(scale))) / 100.0
    for d, px in SIZES.items():
        folder = os.path.join(res, 'mipmap-' + d)
        os.makedirs(folder, exist_ok=True)
        inner = max(1, int(round(px * scale)))
        logo = im.resize((inner, inner), Image.LANCZOS)
        for name, rnd in (('ic_launcher.png', px // 5), ('ic_launcher_round.png', px // 2)):
            base = Image.new('RGBA', (px, px), (0, 0, 0, 0))
            mask = Image.new('L', (px, px), 0)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, px - 1, px - 1), radius=rnd, fill=255)
            fill = Image.new('RGBA', (px, px), bg)
            base.paste(fill, (0, 0), mask)
            off = (px - inner) // 2
            layer = Image.new('RGBA', (px, px), (0, 0, 0, 0))
            layer.alpha_composite(logo, (off, off))
            base.paste(layer, (0, 0), Image.composite(layer.split()[3], Image.new('L', (px, px), 0), mask))
            base.save(os.path.join(folder, name))
        # Adaptif: kanva 108dp, pati vizib la se 72dp nan mitan
        fpx = px * 3 // 2
        fg = Image.new('RGBA', (fpx, fpx), (0, 0, 0, 0))
        fg.alpha_composite(logo, ((fpx - inner) // 2, (fpx - inner) // 2))
        fg.save(os.path.join(folder, 'ic_launcher_foreground.png'))
    any26 = os.path.join(res, 'mipmap-anydpi-v26')
    os.makedirs(any26, exist_ok=True)
    xml = ('<?xml version="1.0" encoding="utf-8"?>\n<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
           '    <background android:drawable="@color/icon_bg" />\n    <foreground android:drawable="@mipmap/ic_launcher_foreground" />\n</adaptive-icon>\n')
    for n in ('ic_launcher.xml', 'ic_launcher_round.xml'):
        with open(os.path.join(any26, n), 'w', encoding='utf-8') as f:
            f.write(xml)

def splash(src, res):
    folder = os.path.join(res, 'drawable-nodpi')
    os.makedirs(folder, exist_ok=True)
    im = square(Image.open(src)).resize((432, 432), Image.LANCZOS)
    im.save(os.path.join(folder, 'splash_logo.png'))

def splash_full(src, res):
    """Imaj splash plen ekran (stil "image"): WebP, maksimòm 1080x2400."""
    folder = os.path.join(res, 'drawable-nodpi')
    os.makedirs(folder, exist_ok=True)
    im = Image.open(src).convert('RGB')
    im.thumbnail((1080, 2400), Image.LANCZOS)
    im.save(os.path.join(folder, 'splash_full.webp'), 'WEBP', quality=85, method=6)

def notification(src, res):
    """Ikòn notifikasyon: silwèt blan sou fon transparan (règ Android)."""
    im = square(Image.open(src))
    alpha = im.split()[3]
    if alpha.getextrema()[0] == 255:  # pa gen transparans: nou itilize klète a kòm mask
        alpha = im.convert('L').point(lambda v: 255 if v < 200 else 0)
    white = Image.new('RGBA', im.size, (255, 255, 255, 255))
    white.putalpha(alpha)
    xml = os.path.join(res, 'drawable', 'ic_stat_notify.xml')
    if os.path.exists(xml):
        os.remove(xml)
    for d, px in NOTIF.items():
        folder = os.path.join(res, 'drawable-' + d)
        os.makedirs(folder, exist_ok=True)
        white.resize((px, px), Image.LANCZOS).save(os.path.join(folder, 'ic_stat_notify.png'))

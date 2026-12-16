"""Render the Meshkeep icon set from docs/brand/logo.svg. Needs rsvg-convert and ImageMagick 7. Usage: python3 render.py docs/brand"""
import os, re, subprocess, sys
brand = sys.argv[1]
out = os.path.join(brand, 'icons')
logo = open(os.path.join(brand, 'logo.svg')).read()
MARK = re.search(r'<path fill="#FFB39B" fill-rule="evenodd" d="([^"]+)"', logo).group(1)
PLUM, PEACH = '#36283D', '#FFB39B'
BX, BY, BW = 512, 520, 640  # mark bbox centre and width in logo units

def mark(c, frac, fill, cx=None, cy=None):
    s = frac * c / BW
    cx = c / 2 if cx is None else cx
    cy = c / 2 if cy is None else cy
    return f'<path fill="{fill}" fill-rule="evenodd" transform="translate({cx - BX*s:.3f} {cy - BY*s:.3f}) scale({s:.6f})" d="{MARK}"/>'

def svg(c, body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {c} {c}" width="{c}" height="{c}">{body}</svg>\n'

C = 1024
SRC = {
    # Full-bleed square, the logo itself (iOS, maskable web, store listing).
    'full-bleed': svg(C, f'<rect width="{C}" height="{C}" fill="{PLUM}"/>' + mark(C, 0.625, PEACH)),
    # Android adaptive foreground: transparent 108dp canvas, mark inside the 66dp safe circle.
    'adaptive-foreground': svg(C, mark(C, 0.44, PEACH)),
    # Android 13 themed icon: same geometry, alpha only.
    'adaptive-monochrome': svg(C, mark(C, 0.44, '#000000')),
    # Legacy square launcher and generic rounded tile (web "any", Windows, Linux).
    'rounded': svg(C, f'<rect width="{C}" height="{C}" rx="{C*0.22:.0f}" fill="{PLUM}"/>' + mark(C, 0.625, PEACH)),
    # Legacy round launcher.
    'round': svg(C, f'<circle cx="{C/2}" cy="{C/2}" r="{C/2}" fill="{PLUM}"/>' + mark(C, 0.56, PEACH)),
    # Web maskable: mark inside the 80% safe circle.
    'maskable': svg(C, f'<rect width="{C}" height="{C}" fill="{PLUM}"/>' + mark(C, 0.54, PEACH)),
    # macOS: 824px body on a 1024 canvas, radius 185, per the macOS icon grid.
    'macos': svg(C, f'<rect x="100" y="100" width="824" height="824" rx="185" fill="{PLUM}"/>' + mark(C, 0.625 * 824 / 1024, PEACH)),
    # Android notification: white silhouette, 20dp live area in 24dp.
    'notification': svg(C, mark(C, 20 / 24, '#FFFFFF')),
    # Splash mark: peach on transparent; Android 12 splash icon canvas (288dp, 192dp circle).
    'splash-mark': svg(C, mark(C, 0.46, PEACH)),
}
os.makedirs(os.path.join(out, 'src'), exist_ok=True)
for k, v in SRC.items():
    open(os.path.join(out, 'src', f'{k}.svg'), 'w').write(v)

def render(src, px, dest, flatten=False):
    dest = os.path.join(out, dest)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    subprocess.run(['rsvg-convert', '-w', str(px), '-h', str(px), '-o', dest, os.path.join(out, 'src', f'{src}.svg')], check=True)
    if flatten:  # iOS app icons must have no alpha channel
        subprocess.run(['magick', dest, '-background', PLUM, '-alpha', 'remove', '-alpha', 'off', dest], check=True)

dens = {'mdpi': 1, 'hdpi': 1.5, 'xhdpi': 2, 'xxhdpi': 3, 'xxxhdpi': 4}
for d, m in dens.items():
    render('adaptive-foreground', int(108*m), f'android/drawable-{d}/ic_launcher_foreground.png')
    render('adaptive-monochrome', int(108*m), f'android/drawable-{d}/ic_launcher_monochrome.png')
    render('rounded', int(48*m), f'android/mipmap-{d}/ic_launcher.png')
    render('round', int(48*m), f'android/mipmap-{d}/ic_launcher_round.png')
    render('notification', int(24*m), f'android/drawable-{d}/ic_stat_notification.png')
    render('splash-mark', int(288*m), f'android/drawable-{d}/splash_icon.png')
render('full-bleed', 512, 'android/play-store-512.png')

ios = [(20,[1,2,3]),(29,[1,2,3]),(40,[1,2,3]),(50,[1,2]),(57,[1,2]),(60,[2,3]),(72,[1,2]),(76,[1,2]),(83.5,[2]),(1024,[1])]
for pt, scales in ios:
    for sc in scales:
        name = f'{pt:g}x{pt:g}@{sc}x'
        render('full-bleed', int(round(pt*sc)), f'ios/Icon-App-{name}.png', flatten=True)
for sc in (1, 2, 3):
    render('splash-mark', 160*sc, f'ios/LaunchImage@{sc}x.png' if sc > 1 else 'ios/LaunchImage.png')

for px in (16, 32, 64, 128, 256, 512, 1024):
    render('macos', px, f'macos/app_icon_{px}.png')

render('rounded', 32, 'web/favicon.png')
render('rounded', 192, 'web/Icon-192.png')
render('rounded', 512, 'web/Icon-512.png')
render('maskable', 192, 'web/Icon-maskable-192.png')
render('maskable', 512, 'web/Icon-maskable-512.png')
render('rounded', 180, 'web/apple-touch-icon.png', flatten=True)

win = []
for px in (16, 24, 32, 48, 64, 128, 256):
    render('rounded', px, f'windows/tmp-{px}.png'); win.append(os.path.join(out, f'windows/tmp-{px}.png'))
subprocess.run(['magick', *win, os.path.join(out, 'windows/app_icon.ico')], check=True)
for f in win: os.remove(f)
render('rounded', 256, 'linux/meshkeep-256.png')
render('rounded', 512, 'linux/meshkeep-512.png')

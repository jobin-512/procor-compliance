"""Regenerate every raster brand asset from the logo SVGs in public/assets/.

    pip install pillow cairosvg      (pdftoppm from poppler-utils for the PDF covers)
    python3 scripts/brand_assets.py           # logos, favicon, OG + article images, print logo
    python3 scripts/brand_assets.py covers    # after rebuilding the PDFs in pdf-source/

Sources (vector, traced from the 2026 Procor logo):
  public/assets/procor-logo.svg          horizontal lockup  (header, footer)
  public/assets/procor-logo-stacked.svg  stacked mark + wordmark
  public/assets/procor-mark.svg          the "P" mark only (favicon)
"""
import io, os, re, subprocess, sys, tempfile
import cairosvg
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, 'public', 'assets')
NAVY = (2, 44, 98); ON_NAVY = (61, 139, 255); KICK = (125, 179, 255); SUB = (201, 214, 236)
FB = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'; FR = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'


def svg(name, width):
    png = cairosvg.svg2png(url=os.path.join(A, name), output_width=width)
    return Image.open(io.BytesIO(png)).convert('RGBA')


def on_white(im, pad=0):
    bg = Image.new('RGB', (im.width + 2 * pad, im.height + 2 * pad), 'white')
    bg.paste(im, (pad, pad), im); return bg


def logos():
    svg('procor-logo-stacked.svg', 960).save(os.path.join(A, 'procor-logo.png'), optimize=True)  # JSON-LD logo
    on_white(svg('procor-logo.svg', 1600), 40).save(os.path.join(ROOT, 'pdf-source', 'logo-print.jpg'), quality=92)
    # favicon: mark on a white rounded tile so it reads on light and dark tabs
    def tile(size):
        s = size * 4; t = Image.new('RGBA', (s, s), (0, 0, 0, 0))
        ImageDraw.Draw(t).rounded_rectangle((0, 0, s - 1, s - 1), radius=s // 5, fill='white')
        m = svg('procor-mark.svg', int(s * .80)); m.thumbnail((int(s * .80), int(s * .84)))
        t.alpha_composite(m, ((s - m.width) // 2, (s - m.height) // 2))
        return t.resize((size, size), Image.LANCZOS)
    tile(64).save(os.path.join(ROOT, 'public', 'favicon.ico'), sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])
    tile(180).convert('RGB').save(os.path.join(ROOT, 'public', 'apple-touch-icon.png'), optimize=True)
    tile(512).save(os.path.join(A, 'icon-512.png'), optimize=True)


def wrap(d, text, font, maxw):
    words, lines, cur = text.split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if d.textlength(t, font=font) <= maxw or not cur: cur = t
        else: lines.append(cur); cur = w
    return lines + [cur]


def card(W, H, kicker=None, title=None, tagline=None, cover=None):
    s = W / 1200
    im = Image.new('RGB', (W, H), NAVY); d = ImageDraw.Draw(im)
    big = kicker is None
    lw = int((430 if big else 300) * s)
    logo = svg('procor-logo.svg', lw)
    px, py = int(26 * s), int(22 * s); x0, y0 = int(80 * s), int(64 * s)
    d.rounded_rectangle((x0, y0, x0 + logo.width + 2 * px, y0 + logo.height + 2 * py), radius=int(18 * s), fill='white')
    im.paste(logo, (x0 + px, y0 + py), logo)
    if not cover:  # bracket motif, top right
        bw = int(10 * s); bx, by = W - int(54 * s), int(54 * s)
        d.rectangle((bx - int(86 * s), by, bx, by + bw), fill=ON_NAVY); d.rectangle((bx - bw, by, bx, by + int(86 * s)), fill=ON_NAVY)
    maxw = (W - x0 - int(80 * s)) if not cover else int(620 * s)
    if big:
        f = ImageFont.truetype(FB, int(60 * s)); y = int(360 * s)
        for ln in title: d.text((x0, y), ln, font=f, fill='white'); y += int(72 * s)
        d.text((x0, y + int(14 * s)), tagline, font=ImageFont.truetype(FR, int(29 * s)), fill=SUB)
        return im
    fk = ImageFont.truetype(FB, int(26 * s)); d.text((x0, int(250 * s)), kicker.upper(), font=fk, fill=KICK)
    size = 54
    while True:
        ft = ImageFont.truetype(FB, int(size * s)); lines = wrap(d, title, ft, maxw)
        if len(lines) <= 4 or size <= 38: break
        size -= 4
    y = int(296 * s)
    for ln in lines: d.text((x0, y), ln, font=ft, fill='white'); y += int(size * 1.2 * s)
    d.text((x0, H - int(62 * s)), 'procor.co.in', font=ImageFont.truetype(FR, int(24 * s)), fill=SUB)
    if cover:
        c = Image.open(cover).convert('RGB'); ch = int(500 * s); c = c.resize((int(c.width * ch / c.height), ch), Image.LANCZOS)
        fx, fy = W - int(60 * s) - c.width, int(70 * s); fw = int(10 * s)
        d.rectangle((fx - fw, fy - fw, fx + c.width + fw, fy + c.height + fw), fill='white'); im.paste(c, (fx, fy))
    return im


def front(path):
    t = open(path, encoding='utf-8').read().split('---')[1]
    g = lambda k: re.search(rf'^{k}:\s*"?(.*?)"?\s*$', t, re.M).group(1)
    return g('slug'), g('title'), g('category')


RES = [('compliance-calendar', 'Statutory Compliance Calendar, Oct 2026 – Sep 2027'),
       ('payroll-compliance-health-check', 'Payroll Compliance Health Check: a 30-point self-assessment')]


def social():
    card(1200, 630, title=['The deadlines are ours.', 'The business is yours.'],
         tagline='Payroll · Compliance · HR · Accounting · Advisory').save(os.path.join(A, 'og-image.png'), optimize=True)
    d = os.path.join(ROOT, 'content', 'insights')
    for f in sorted(os.listdir(d)):
        if not f.endswith('.md'): continue
        slug, title, cat = front(os.path.join(d, f))
        card(1200, 630, cat, title).save(os.path.join(A, 'og', slug + '.png'), optimize=True)
        card(800, 420, cat, title).save(os.path.join(A, 'insights', slug + '.webp'), quality=88)
    for slug, title in RES:
        card(1200, 630, 'Free download', title, cover=os.path.join(A, 'covers', slug + '.webp')).save(os.path.join(A, 'og', slug + '.png'), optimize=True)


def covers():
    for slug, pdf in [('compliance-calendar', 'procor-compliance-calendar-2026-27.pdf'), ('payroll-compliance-health-check', 'procor-payroll-compliance-health-check.pdf')]:
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(['pdftoppm', '-f', '1', '-l', '1', '-png', '-scale-to-x', '600', '-scale-to-y', '-1',
                            os.path.join(ROOT, 'public', 'downloads', pdf), os.path.join(t, 'p')], check=True)
            Image.open(os.path.join(t, sorted(os.listdir(t))[0])).convert('RGB').save(os.path.join(A, 'covers', slug + '.webp'), quality=88)


if __name__ == '__main__':
    if 'covers' in sys.argv[1:]: covers(); social()
    else: logos(); social()

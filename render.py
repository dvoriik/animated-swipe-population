"""Animated 'swipe' 50% population line for Czechia, from ČSÚ RSO building points."""
import json, sys, os, math
import numpy as np, pandas as pd
from scipy.ndimage import gaussian_filter
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1080
FPS = 30
SS = 2                       # supersampling for map raster
OUT = sys.argv[1] if len(sys.argv) > 1 else 'frames'
STILL = '--still' in sys.argv

BG = (5, 6, 10)
CYAN = np.array([70, 205, 255], float)
PINK = np.array([255, 70, 200], float)
CYAN_T = (110, 215, 245)
PINK_T = (245, 140, 210)
WHITE = (245, 245, 245)

FD = os.environ.get('INTER_DIR', '/usr/share/fonts/opentype/inter/').rstrip('/') + '/'  # Inter font (rsms.me/inter)
def F(w, s): return ImageFont.truetype(FD + f'Inter-{w}.otf', s)

# ---------------- projection ----------------
LON0, LON1 = 11.95, 19.05
LAT0, LAT1 = 48.50, 51.10
K = math.cos(math.radians(49.8))
MAP_L, MAP_R = 24, W - 24
S = (MAP_R - MAP_L) / ((LON1 - LON0) * K)       # px per degree lat
MAP_T = 314
MAP_B = MAP_T + (LAT1 - LAT0) * S
def px(lon, lat):
    return MAP_L + (np.asarray(lon) - LON0) * K * S, MAP_T + (LAT1 - np.asarray(lat)) * S
def lon_at(x): return LON0 + (x - MAP_L) / (K * S)

# ---------------- data ----------------
pts = pd.read_parquet('data/pts.parquet')
lon, lat, pop = pts.lon.values, pts.lat.values, pts.budobyev.values.astype(np.int64)
order = np.argsort(lon); slon = lon[order]; cpop = np.cumsum(pop[order]); TOT = int(cpop[-1])
MED = float(slon[np.searchsorted(cpop, TOT / 2)])
def west_pop(L):
    i = np.searchsorted(slon, L, side='left')
    return int(cpop[i - 1]) if i > 0 else 0

# ---------------- population raster ----------------
R_L, R_R, R_T, R_B = 0, W, int(MAP_T - 60), int(MAP_B + 12)
mw, mh = (R_R - R_L) * SS, (R_B - R_T) * SS
x, y = px(lon, lat)
xi = ((x - R_L) * SS).astype(int); yi = ((y - R_T) * SS).astype(int)
ok = (xi >= 0) & (xi < mw) & (yi >= 0) & (yi < mh)
Hp = np.zeros((mh, mw)); np.add.at(Hp, (yi[ok], xi[ok]), pop[ok])
Hb = np.zeros((mh, mw)); np.add.at(Hb, (yi[ok], xi[ok]), 1)   # all buildings (faint texture)

def norm(a, q=99.7):
    v = np.percentile(a[a > 0], q) if (a > 0).any() else 1
    return np.clip(a / v, 0, 1)
core = norm(np.log1p(Hp), 99.9) ** 1.1
g1 = norm(np.log1p(gaussian_filter(Hp, 2.0 * SS)), 99.9) ** 1.6
g2 = norm(gaussian_filter(Hp, 10 * SS), 99.95) ** 0.8
g3 = norm(gaussian_filter(Hp, 30 * SS), 99.95) ** 0.9
tex = norm(np.log1p(Hb), 99.5) * 0.10
inten = np.clip(1.0 * core + 0.45 * g1 + 0.75 * g2 + 0.30 * g3 + tex, 0, 1.8)
hot = np.clip((inten - 0.85) / 0.75, 0, 1)[..., None]          # city cores go whitish

# land mask (country polygon) for dark fill
def polys(path):
    d = json.load(open(path)); out = []
    for f in d['features']:
        g = f['geometry']; rings = g['coordinates'] if g['type'] == 'Polygon' else [r for p in g['coordinates'] for r in p]
        out += [np.array(r) for r in rings]
    return out
state = polys('data/stat.geojson'); kraje = polys('data/kraje.geojson')
mask_img = Image.new('L', (mw, mh), 0); md = ImageDraw.Draw(mask_img)
for r in state:
    X, Y = px(r[:, 0], r[:, 1]); md.polygon(list(zip((X - R_L) * SS, (Y - R_T) * SS)), fill=255)
land = (np.asarray(mask_img) / 255.0)[..., None]

def colorize(col):
    base = np.array([14, 20, 32], float) * land + np.array(BG, float) * (1 - land)
    c = base + col * inten[..., None] * 1.35 + (255 - col) * hot * 0.6
    c = np.clip(c, 0, 255).astype(np.uint8)
    return Image.fromarray(c).resize((R_R - R_L, R_B - R_T), Image.LANCZOS)
mapC, mapP = colorize(CYAN), colorize(PINK)
MW, MH = mapC.size

# ---------------- static overlay (borders, labels, ticks) ----------------
ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
for r in kraje:
    X, Y = px(r[:, 0], r[:, 1]); od.line(list(zip(X, Y)), fill=(255, 255, 255, 22), width=1)
for r in state:
    X, Y = px(r[:, 0], r[:, 1]); od.line(list(zip(X, Y)), fill=(255, 255, 255, 70), width=2)
cities = {'Praha': (0, -16), 'Brno': (0, 14), 'Ostrava': (0, -16), 'Plzeň': (0, -16), 'Liberec': (-34, -16),
          'Olomouc': (0, 14), 'České Budějovice': (0, 14), 'Hradec Králové': (0, -16), 'Ústí nad Labem': (0, -16),
          'Zlín': (0, 14), 'Jihlava': (0, 14)}
cdf = pd.read_csv('data/cities.csv', index_col=0)
fc = F('SemiBold', 15)
for name, (dx, dy) in cities.items():
    if name not in cdf.index: continue
    cx, cy = px(cdf.loc[name, 'lon'], cdf.loc[name, 'lat'])
    tw = od.textlength(name, font=fc)
    tx, ty = cx - tw / 2 + dx, cy + dy - 8
    od.text((tx, ty), name, font=fc, fill=(255, 255, 255, 235), stroke_width=3, stroke_fill=(0, 0, 0, 170))
ft = F('Medium', 14)
for L in range(12, 19):
    tx, _ = px(L, LAT0)
    lab = f'{L}° E'; tw = od.textlength(lab, font=ft)
    od.text((tx - tw / 2, MAP_B + 8), lab, font=ft, fill=(150, 155, 165, 255))
    od.line([(tx, MAP_B - 2), (tx, MAP_B + 4)], fill=(120, 125, 135, 255), width=1)

# ---------------- timeline ----------------
X_START = MAP_L - 2
X_END = float(px(MED, 50)[0])
T_HOLD0, T_SWEEP, T_HOLD1 = 0.7, 5.6, 3.7
N = int((T_HOLD0 + T_SWEEP + T_HOLD1) * FPS)
def ease(t):  # easeInOutCubic but with longer, slower landing
    return 1 - (1 - t) ** 3 if t > 0.0 else 0.0
def ease_io(t):
    return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2

fT = F('Black', 52); fH = F('ExtraBold', 21); fP = F('Black', 86); fN = F('Bold', 28)
fBox = F('Bold', 17); fC1 = F('Black', 34); fC2 = F('Medium', 18); fSrc = F('Regular', 13)

def ctext(d, y, s, font, fill):
    d.text(((W - d.textlength(s, font=font)) / 2, y), s, font=font, fill=fill)

def frame(i):
    t = i / FPS
    if t < T_HOLD0: u = 0.0
    elif t < T_HOLD0 + T_SWEEP:
        v = (t - T_HOLD0) / T_SWEEP
        u = 0.55 * ease_io(min(v / 0.45, 1)) if v < 0.45 else 0.55 + 0.45 * ease((v - 0.45) / 0.55)
    else: u = 1.0
    lx = X_START + (X_END - X_START) * u
    L = lon_at(lx) if u < 1 else MED
    wp = west_pop(L) if u > 0 else 0
    ep = TOT - wp
    im = Image.new('RGB', (W, H), BG)
    cut = int(round(lx - R_L))
    m = mapP.copy()
    if cut > 0: m.paste(mapC.crop((0, 0, min(cut, MW), MH)), (0, 0))
    im.paste(m, (R_L, R_T))
    im.paste(ov, (0, 0), ov)
    d = ImageDraw.Draw(im)
    # header
    ctext(d, 40, "CZECHIA'S 50% LINE", fT, WHITE)
    d.text((40, 124), 'WEST OF THE LINE', font=fH, fill=CYAN_T)
    s = 'EAST OF THE LINE'; d.text((W - 40 - d.textlength(s, font=fH), 124), s, font=fH, fill=PINK_T)
    pw = f'{100 * wp / TOT:.1f}%'; pe = f'{100 - float(pw[:-1]):.1f}%'
    if u >= 1: pw, pe = '50.0%', '50.0%'
    d.text((34, 146), pw, font=fP, fill=CYAN_T)
    d.text((W - 34 - d.textlength(pe, font=fP), 146), pe, font=fP, fill=PINK_T)
    d.text((40, 240), f"{wp:,}", font=fN, fill=WHITE)
    s = f'{ep:,}'; d.text((W - 40 - d.textlength(s, font=fN), 240), s, font=fN, fill=WHITE)
    # sweep line + label box
    lxi = int(round(lx))
    glow = Image.new('RGBA', (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
    gd.line([(lxi, MAP_T - 6), (lxi, MAP_B + 2)], fill=(255, 255, 255, 120), width=8)
    glow = glow.filter(ImageFilter.GaussianBlur(5)); im.paste(glow, (0, 0), glow)
    d = ImageDraw.Draw(im)
    d.line([(lxi, MAP_T - 6), (lxi, MAP_B + 2)], fill=(255, 255, 255), width=3)
    lab = f'{L:.2f}° E'; tw = d.textlength(lab, font=fBox)
    bx = min(max(lxi - tw / 2 - 10, 8), W - tw - 28)
    d.rounded_rectangle([bx, MAP_T - 40, bx + tw + 20, MAP_T - 10], radius=6, fill=(0, 0, 0), outline=(255, 255, 255), width=2)
    d.text((bx + 10, MAP_T - 37), lab, font=fBox, fill=WHITE)
    # end caption fade-in
    tc = t - (T_HOLD0 + T_SWEEP) + 0.25
    a = max(0.0, min(1.0, tc / 0.8))
    if a > 0:
        cap = Image.new('RGBA', (W, H), (0, 0, 0, 0)); cd = ImageDraw.Draw(cap)
        A = int(255 * a)
        y0 = MAP_B + 36
        for k, s in enumerate(['50% OF CZECHS LIVE', 'EAST OF THIS LINE']):
            cd.text(((W - cd.textlength(s, font=fC1)) / 2, y0 + k * 40), s, font=fC1, fill=(255, 255, 255, A))
        s = f'Median longitude of registered residents: {MED:.2f}° E'
        cd.text(((W - cd.textlength(s, font=fC2)) / 2, y0 + 86), s, font=fC2, fill=(200, 200, 205, A))
        im.paste(cap, (0, 0), cap)
    d = ImageDraw.Draw(im)
    s = 'Data: ČSÚ, Registr sčítacích obvodů a budov (RSO), residents per building, 1 Jul 2026'
    d.text(((W - d.textlength(s, font=fSrc)) / 2, H - 22), s, font=fSrc, fill=(110, 112, 120))
    return im

os.makedirs(OUT, exist_ok=True)
print('total', TOT, 'median', MED, 'frames', N, 'map', MAP_T, MAP_B)
if STILL:
    for i in [int(T_HOLD0 * FPS) + int(T_SWEEP * FPS * 0.5), N - 1]:
        frame(i).save(f'{OUT}/still_{i:04d}.png')
else:
    for i in range(N):
        frame(i).save(f'{OUT}/f{i:04d}.png')

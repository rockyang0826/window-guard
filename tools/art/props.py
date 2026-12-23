# 窗口守門人：窗口場景的小物件（飲水機、紙杯、兩杯手搖飲）
# 做法：程式畫有明暗的底稿 → 本機模型重畫（低 controlnet）→ 從四邊灌背景去背、調色 → 縮到 4 倍邏輯座標、外圈補深色描邊
# 用法（先開 ComfyUI）：
#   py -3.10 tools/art/props.py sketch
#   py -3.10 tools/art/props.py final     輸出採用的四張到 tools/art/out/
#   py -3.10 tools/art/props.py gen <輪次> <名稱> <重畫幅度> <控制強度> <種子…>
import sys, pathlib, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import make_manga as mm, make_portraits as mp
B = ROOT / 'build' / 'art' / 'props'; OUT = ROOT / 'art' / 'out'
INK, PAPER, SHADE = (45, 42, 38), (255, 253, 248), (222, 214, 202)
TEAL, TEAL2, RED, RED2 = (88, 139, 139), (63, 108, 108), (200, 85, 61), (160, 60, 44)
BG = (150, 140, 130)
# 名稱：(邏輯寬, 高, 生成畫布, 每邏輯像素幾點)
SPEC = dict(dispenser=(48, 132, (704, 1408), 10), papercup=(32, 37, (1024, 1024), 24),
            boba=(28, 44, (832, 1216), 24))

class Pen:
    """用邏輯座標畫底稿（2 倍超取樣）"""
    def __init__(s, n):
        w, h, s.size, s.k = SPEC[n]; s.S = 2
        s.ox, s.oy = (s.size[0] - w * s.k) / 2, (s.size[1] - h * s.k) / 2
        s.im = Image.new('RGB', (s.size[0] * 2, s.size[1] * 2), BG); s.d = ImageDraw.Draw(s.im)
    def p(s, x, y): return ((x * s.k + s.ox) * 2, (y * s.k + s.oy) * 2)
    def lw(s, w): return max(1, int(w * s.k * 2))
    def poly(s, pts, fill, ol=None, w=.9):
        q = [s.p(*a) for a in pts]; s.d.polygon(q, fill=fill)
        if ol: s.d.line(q + [q[0], q[1]], fill=ol, width=s.lw(w), joint='curve')
    def rr(s, x0, y0, x1, y1, r, fill, ol=INK, w=.9):
        s.d.rounded_rectangle([*s.p(x0, y0), *s.p(x1, y1)], r * s.k * 2, fill=fill, outline=ol, width=s.lw(w) if ol else 0)
    def el(s, x0, y0, x1, y1, fill, ol=INK, w=.9):
        s.d.ellipse([*s.p(x0, y0), *s.p(x1, y1)], fill=fill, outline=ol, width=s.lw(w) if ol else 0)
    def done(s): return s.im.resize(s.size, Image.LANCZOS)

def arc(cx, cy, rx, ry, a0, a1, n=40):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]

IVORY, IVORY2, IVORY3 = (240, 236, 224), (200, 192, 172), (214, 207, 189)
def sk_dispenser():
    """和漫畫格 fill.png 同一台：機頭比機身寬、圓鈕有淺灰外圈、兩節灰色出水嘴、圓形接水盤；右側有厚度。正面以 x=24 為中心"""
    p = Pen('dispenser')
    # 倒放的水桶
    p.poly([(12, 1.5), (36, 1.5), (39, 4), (39, 29), (36, 34), (30, 37.5), (30, 42), (18, 42), (18, 37.5), (12, 34), (9, 29), (9, 4)], (150, 205, 226), INK, .8)
    p.poly([(34, 3), (38.2, 5), (38.2, 28.5), (35, 33), (31, 34), (34, 28)], (104, 168, 196)); p.poly([(10, 2.4), (38, 2.4), (38, 8), (10, 8)], (206, 234, 242))
    p.rr(12.5, 11, 15.6, 27, 1.5, (228, 245, 249), None)
    for y in (15.5, 23): p.poly([(10, y), (38, y), (38, y + .8), (10, y + .8)], (94, 156, 184))
    # 機身：右側面、正面兩根柱子、凹槽
    p.poly([(42, 74), (46.3, 73), (46.3, 129.5), (42, 131.4)], IVORY2, INK, .7)
    p.rr(5.2, 70, 42.8, 131.5, 2, IVORY, INK, .8); p.poly([(38, 80), (42, 80), (42, 130.8), (38, 130.8)], IVORY3)
    p.rr(9.4, 74, 38.6, 126, 1.6, (150, 139, 122), INK, .7); p.poly([(10, 79), (38, 79), (38, 85), (10, 85)], (112, 102, 90)); p.poly([(34.5, 80), (38, 80), (38, 125), (34.5, 125)], (118, 108, 95))
    # 機頭：頂面、右側面、正面
    p.poly([(43.6, 42.5), (47.4, 41.4), (47.4, 76), (43.6, 78.6)], IVORY2, INK, .8)
    p.poly([(5, 43), (8, 40.6), (46.8, 40.6), (44, 43)], (250, 248, 240), INK, .7)
    p.rr(3.4, 42, 44.4, 79, 2.6, IVORY, INK, .9); p.poly([(5, 75.2), (43, 75.2), (43, 78), (5, 78)], IVORY3); p.rr(6, 45, 7.6, 60, .8, (255, 254, 250), None)
    p.el(16, 38.8, 32, 43.4, (118, 116, 118), INK, .7)
    p.rr(12, 50, 36, 58, 1.6, TEAL, INK, .7); p.el(15, 52.4, 18.2, 55.6, (246, 212, 140), None)
    # 圓鈕
    for x, c, c2 in ((15.8, (58, 124, 186), (150, 196, 230)), (32.2, RED, (240, 170, 150))):
        p.el(x - 5.3, 66.4, x + 5.3, 77, (190, 188, 180), INK, .6); p.el(x - 3.9, 67.8, x + 3.9, 75.6, c, INK, .5); p.el(x - 2.4, 69, x - .6, 70.6, c2, None)
    # 出水嘴、接水盤
    p.rr(19.2, 75.8, 28.8, 79.4, .6, (110, 110, 116), INK, .7); p.poly([(20.6, 79.2), (27.4, 79.2), (26.6, 82.6), (21.4, 82.6)], (92, 92, 98), INK, .7)
    p.el(8, 121.4, 40, 129.6, (96, 96, 100), INK, .8); p.el(10.4, 122.3, 37.6, 127.4, (142, 142, 144), INK, .5)
    return p.done()

def sk_papercup():
    """略俯視的白紙杯：橢圓杯口、杯內陰影、稍有弧度的色帶"""
    p = Pen('papercup'); x = lambda y: 2 + 5 * (y - 3) / 32
    foot = arc(16, 34.6, 16 - x(34.6), 1.6, 0, 180)
    p.poly([(x(4.5), 4.5), (32 - x(4.5), 4.5)] + foot, PAPER, INK, .8)
    def patch(a, b, y0, y1, c, sag=1.6):
        f = lambda t, y: (x(y) + .5 + t * (31 - 2 * x(y)), y + sag * (1 - (2 * t - 1) ** 2)); T = [a + (b - a) * i / 20 for i in range(21)]
        p.poly([f(t, y0) for t in T] + [f(t, y1) for t in T[::-1]], c)
    patch(.79, 1, 6, 34.4, SHADE); patch(0, 1, 14, 21.4, TEAL); patch(.79, 1, 14, 21.4, TEAL2)
    p.el(.5, .5, 31.5, 9, PAPER, INK, .8); p.el(2.6, 1.7, 29.4, 7.7, (206, 199, 188), INK, .5)
    p.poly(arc(16, 4.7, 12.8, 2.6, 20, 160) + arc(16, 3.9, 11, 2, 160, 20), (240, 236, 228))
    return p.done()

def bx(y): return 1.6 + 2.6 * (y - 14) / 29      # 飲料杯左緣；圖框上緣 = Y-14
TEA, TEA2, TEA3 = (205, 160, 118), (172, 124, 84), (232, 198, 160)
def sk_boba(op):
    p = Pen('boba')
    p.poly([(bx(15), 15), (28 - bx(15), 15)] + arc(14, 41.6, 14 - bx(41.6), 1.8, 0, 180), TEA, INK, .8)
    def strip(a, b, y0, y1, c): f = lambda t, y: bx(y) + .5 + t * (27 - 2 * bx(y)); p.poly([(f(a, y0), y0), (f(b, y0), y0), (f(b, y1), y1), (f(a, y1), y1)], c)
    strip(.8, 1, 17, 41.6, TEA2)
    for y, xs in ((35.4, (9.2, 14.1, 18.9)), (39.6, (6.9, 11.6, 16.4, 21.1))):      # 珍珠沉在杯底：兩排
        for x in xs: p.el(x - 2.4, y - 2.4, x + 2.4, y + 2.4, (62, 40, 36), INK, .3); p.el(x - 1.4, y - 1.6, x - .3, y - .5, (170, 130, 116), None)
    strip(.09, .19, 22, 32, (250, 236, 218))
    p.el(.5, 11, 27.5, 19.8, (246, 241, 232), INK, .8)
    if op:      # 杯口開著：看得到裡面的奶茶液面與反光
        p.el(2.3, 12.2, 25.7, 18.6, (222, 206, 186), INK, .5); p.el(3.2, 13.8, 24.8, 18.4, (150, 98, 60), None)
        p.poly(arc(14, 16.1, 8.8, 1.6, 150, 250) + arc(14, 16.3, 7.4, .9, 250, 150), (226, 184, 142))
    else:       # 封膜：橢圓頂面，紅色吸管插在中間
        p.el(2.1, 12.1, 25.9, 18.2, (255, 253, 248), (190, 182, 172), .35); p.poly(arc(14, 15.2, 11, 2.6, -40, 60) + arc(14, 15.2, 6.5, 1.6, 60, -40), (226, 220, 210))
        p.poly([(13.2, 15.4), (17.6, .8), (21.2, 1.6), (17, 15.8)], RED, INK, .8); p.poly([(16.2, 15), (19.6, 2.3), (20.4, 2.5), (16.9, 15)], RED2)
    return p.done()
SK = dict(dispenser=sk_dispenser, papercup=sk_papercup, open=lambda: sk_boba(True), closed=lambda: sk_boba(False))

STY = 'masterpiece, best quality, amazing quality, anime screencap, anime coloring, cel shading, clean bold lineart, thick outlines, no humans, still life, object focus, single object, simple grey background, flat background, straight-on, from side, muted warm palette'
NEG = 'person, hands, face, text, letters, logo, watermark, signature, label, brand name, pixel art, blurry, jpeg artifacts, 3d, photo, realistic, glossy, sketch, monochrome, table, multiple views, drop shadow, worst quality, low quality'
P = dict(dispenser=('countertop water dispenser machine, upside-down translucent blue water jug on top, ivory white plastic body, overhanging head, recessed alcove, round blue push button and round red push button with silver rings, dark grey water tap nozzle, round metal drip tray, visible right side', 'cup, glass, bottle on side, screen, square buttons'),
         papercup=('empty plain white paper cup, disposable cup, slightly from above, elliptical open rim, empty inside, single teal stripe around cup', 'lid, straw, coffee, steam, handle, pattern, sleeve'),
         open=('open cup of bubble milk tea, transparent plastic cup without lid, elliptical open rim, brown milk tea surface with light reflection, big black tapioca pearls at bottom', 'floating pearls, straw, lid, sealed, ice cream, cream, foam, handle, coffee, sleeve'),
         closed=('sealed cup of bubble milk tea, transparent plastic cup, elliptical flat white sealing film on top, one red straw stuck through the film, big black tapioca pearls at bottom', 'open top, whipped cream, ice cream, dome lid, handle, two straws, sleeve'))
def gen(rd, n, dn, cn, seeds, init=None):
    init = init or SK[n](); fs = []
    for s in seeds:
        im = mm.sample_cn(init, mm.lineart(init), f'{STY}, {P[n][0]}', f'{NEG}, {P[n][1]}', s, dn, Image.new('L', init.size, 255), cn)
        f = B / f'r{rd}_{n}_{int(dn*100)}_{int(cn*100)}_{s}.png'; im.save(f); fs.append(f); print(f.name, flush=True)
    return fs
def on(n, im):
    """在生成圖上接著畫：回傳邏輯座標的筆"""
    p = Pen('boba' if n in ('open', 'closed') else n); p.im = im.convert('RGB').resize((im.width * 2, im.height * 2), Image.LANCZOS); p.d = ImageDraw.Draw(p.im); return p
def touch(n, im):
    """第二階段的底稿：補上模型漏掉的陰影和線，再用低幅度重畫融合"""
    if n == 'open':       # 杯身右側的硬邊陰影
        p = on(n, im); a = np.array(p.im).astype(float); h, w = a.shape[:2]; k = 48
        X = (np.arange(w)[None] - (w - 28 * k) / 2) / k; Y = (np.arange(h)[:, None] - (h - 44 * k) / 2) / k; L = 1.6 + 2.6 * (Y - 14) / 29
        rim = ((X - 14) / 13.6) ** 2 + ((Y - 15.4) / 4.5) ** 2 > 1; e = rim & (Y > 15) & (Y < 43) & (X > L + .78 * (28 - 2 * L)) & (X < 28 - L - .3) & (a.mean(2) > 60)
        a[e] = np.minimum(a[e], (205, 160, 118)) * (.84, .79, .73); return Image.fromarray(a.astype(np.uint8)).resize(im.size, Image.LANCZOS)
    p = on(n, im)
    if n == 'papercup':   # 杯內：左上暗、右下亮，看得出是空的
        p.el(2.6, 1.7, 29.4, 7.7, (226, 219, 207), INK, .5); inn = Image.new('L', p.im.size, 0); q = ImageDraw.Draw(inn)
        q.ellipse([*p.p(3, 2.1), *p.p(29, 7.3)], fill=255); q.ellipse([*p.p(6.5, 3.5), *p.p(33, 9.6)], fill=0); p.im.paste((182, 174, 162), (0, 0), inn)
    if n == 'dispenser':  # 凹槽左右的線、右側內壁陰影、水桶下緣
        p.poly([(33.6, 85), (37.9, 85), (37.9, 121.5), (33.6, 121.5)], (112, 102, 88)); p.poly([(10, 80), (38, 80), (38, 85.4), (10, 85.4)], (100, 90, 78))
        for x in (9.6, 38.2): p.d.line([p.p(x, 79.6), p.p(x, 123.5)], fill=INK, width=p.lw(.6))
        p.poly([(39.2, 80), (42, 80), (42, 130.6), (39.2, 130.6)], IVORY3)
        p.el(8, 121.4, 40, 129.6, (96, 96, 100), INK, .8); p.el(10.4, 122.3, 37.6, 127.4, (150, 152, 156), INK, .5); p.poly(arc(24, 124.8, 11.8, 1.9, 190, 250) + arc(24, 124.8, 9, 1.2, 250, 190), (206, 210, 214))
    return p.done()
def touch2(n, im):
    """第三階段的修補：出水嘴下半截、珍珠上的雜線、杯內加深"""
    p = on(n, im)
    if n == 'dispenser':
        p.rr(18.8, 75.8, 29.2, 79.6, .6, (104, 104, 112), INK, .7); p.poly([(20.2, 79.4), (27.8, 79.4), (26.8, 83), (21.2, 83)], (84, 84, 92), INK, .7)
        p.poly([(20.4, 76.6), (22, 76.6), (22, 78.9), (20.4, 78.9)], (170, 172, 180)); p.poly([(22, 80.1), (23.2, 80.1), (23.4, 82.3), (22.5, 82.3)], (150, 152, 160))
    if n == 'open':
        for y, xs in ((35.4, (9.2, 14.1, 18.9)), (39.6, (6.9, 11.6, 16.4, 21.1))):
            for x in xs: p.el(x - 2.4, y - 2.4, x + 2.4, y + 2.4, (62, 40, 36), INK, .3); p.el(x - 1.4, y - 1.6, x - .3, y - .5, (170, 130, 116), None)
    if n == 'papercup':
        p.el(2.6, 1.7, 29.4, 7.7, (206, 197, 184), INK, .5); inn = Image.new('L', p.im.size, 0); q = ImageDraw.Draw(inn)
        q.ellipse([*p.p(3, 2.1), *p.p(29, 7.3)], fill=255); q.ellipse([*p.p(6.5, 3.5), *p.p(33, 9.6)], fill=0); p.im.paste((158, 149, 137), (0, 0), inn)
    return p.done()
def refine2(rd, n, f, dn, cn, sd):
    im = touch2(n, Image.open(B / f).convert('RGB')); im.save(B / f'r{rd}_{n}_init.png'); return gen(rd, n, dn, cn, [sd], im)
def refine(rd, n, f, dn, cn, sd):
    im = touch(n, Image.open(B / f).convert('RGB')); im.save(B / f'r{rd}_{n}_init.png'); return gen(rd, n, dn, cn, [sd], im)

def gen_closed(rd, f, seeds, dn=.7, cn=.4):
    """有封膜的那杯：杯身直接用沒蓋的那張，只重畫杯口以上 → 杯身完全一樣"""
    base = Image.open(B / f).convert('RGB'); q = Pen('boba')       # 只換杯口橢圓和吸管，杯身不動
    def shape(g):
        q.im = Image.new('RGB', q.im.size, 0); q.d = ImageDraw.Draw(q.im); q.el(.5 - g, 11 - g, 27.5 + g, 19.8 + g, (255,) * 3, None)
        q.poly([(12.8 - g, 15.4), (17.2 - g, .4 - g), (21.7 + g, 1.2 - g), (17.4 + g, 15.8)], (255,) * 3); return q.done().convert('L')
    init = base.copy(); init.paste(SK['closed'](), (0, 0), shape(.1)); m = shape(.5).filter(ImageFilter.GaussianBlur(5))
    for s in seeds:
        im = mm.sample_cn(init, mm.lineart(init), f'{STY}, {P["closed"][0]}', f'{NEG}, {P["closed"][1]}', s, dn, m, cn)
        im = Image.composite(im, base, m); im.save(B / f'r{rd}_closed_{s}.png'); print('closed', s, flush=True)
def sheet(ims, path, h=620):
    ims = [i.resize((int(i.width * h / i.height), h), Image.LANCZOS) for i in ims]; o = Image.new('RGB', (sum(i.width for i in ims), h)); x = 0
    for i in ims: o.paste(i, (x, 0)); x += i.width
    o.save(path)

# ---------- 去背、對位、縮小 ----------
# 成品：檔名 → (邏輯寬, 高, 物件實際外框 x0,y0,x1,y1〔圖框內的邏輯座標〕)
FIN = dict(dispenser=(48, 132, (3, .25, 47.75, 132)), papercup=(32, 37, (.25, .25, 31.75, 36.75)),
           open=(28, 33, (.25, .25, 27.75, 32)), closed=(28, 44, (.25, .25, 27.75, 43)))
NAME = dict(dispenser='dispenser', papercup='papercup', open='boba_open', closed='boba_closed')
def tone(im):
    """模型的純黑提到描邊色；太鮮的紅色拉向 #C8553D"""
    a = np.array(im.convert('RGB')).astype(float); m = (np.clip((.62 - a[..., 1:].max(2) / np.maximum(a[..., 0], 1)) / .08, 0, 1) * np.clip((a[..., 0] - 90) / 30, 0, 1))[..., None]
    lum = a.max(2, keepdims=True) / 205; a = a * (1 - m) + np.array(RED) * lum * m
    return Image.fromarray(np.clip(np.maximum(a, INK), 0, 255).astype(np.uint8))
def cut(im):
    """去背：從四邊灌背景，碰到深色描邊就停（BiRefNet 會把取水凹槽挖空、咬掉杯底，所以不用）"""
    f = im.convert('RGB').filter(ImageFilter.MedianFilter(5)); w, h = f.size; key = (255, 0, 255)
    for q in [(x, y) for x in range(4, w, 60) for y in (4, h - 5)] + [(x, y) for y in range(4, h, 60) for x in (4, w - 5)]:
        if f.getpixel(q) != key: ImageDraw.floodfill(f, q, key, thresh=75)
    return 1 - (np.array(f) == key).all(2).astype(float)
def fix(n, im):
    """重畫後的調色：敞口的奶茶液面加深（縮小後才和白色封膜分得開）、透明杯底和取水凹槽去掉背景的灰綠"""
    a = np.array(im.convert('RGB')).astype(float); w, h, _, k = SPEC['boba' if n in ('open', 'closed') else n]
    H, W = a.shape[:2]; X = (np.arange(W)[None] - (W - w * k) / 2) / k; Y = (np.arange(H)[:, None] - (H - h * k) / 2) / k
    sat = a.max(2) - a.min(2); lum = a.mean(2)
    if n == 'open':
        e = (((X - 14) / 11.6) ** 2 + ((Y - 15.4) / 3.1) ** 2 < 1) & (sat > 45) & (lum > 95); a[e] = a[e] * [.74, .66, .58]
    if n in ('open', 'closed'):
        e = (Y > 40) & (Y < 43.4) & (X > 3) & (X < 25) & (sat < 32) & (lum > 95) & (lum < 200); a[e] = a[e] * [1.28, 1.2, 1.16]
    if n == 'dispenser':
        e = (Y > 78) & (Y < 121) & (X > 6) & (X < 42) & (sat < 45) & (lum > 75) & (lum < 165); a[e] = a[e] * [.98, .92, .85]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
def finish(n, im, out, ring=.45, al=None):
    """al＝現成的 alpha（局部重畫後共用）；ring＝外圈補成描邊色的寬度（邏輯座標）"""
    w, h, (x0, y0, x1, y1) = FIN[n]
    a = cut(im) if al is None else al; im = fix(n, im)
    m = Image.fromarray(((a > .5) * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(9))
    m = m.filter(ImageFilter.GaussianBlur(2.5)).point(lambda v: 255 if v > 127 else 0)
    bx0, by0, bx1, by1 = m.getbbox(); S = 24      # 先對到每邏輯像素 24 點的大畫布，再縮成 4 點
    T = (round((x1 - x0) * S), round((y1 - y0) * S)); at = (round(x0 * S), round(y0 * S))
    col = tone(im).crop((bx0, by0, bx1, by1)).resize(T, Image.LANCZOS)
    mk = Image.new('L', (w * S, h * S), 0); mk.paste(m.crop((bx0, by0, bx1, by1)).resize(T, Image.LANCZOS).point(lambda v: 255 if v > 127 else 0), at)
    base = Image.new('RGB', mk.size, INK); base.paste(col, at)
    inner = mk
    for _ in range(max(1, round(ring * S / 4))): inner = inner.filter(ImageFilter.MinFilter(9))     # 每次內縮 4 點
    edge = Image.new('L', mk.size, 0); g = round(ring * S); edge.paste(inner.crop((g, g, mk.width - g, mk.height - g)), (g, g))
    c = Image.composite(base, Image.new('RGB', mk.size, INK), edge.filter(ImageFilter.GaussianBlur(2)))
    size = (w * 4, h * 4); r = c.resize(size, Image.LANCZOS).convert('RGBA'); r.putalpha(mk.resize(size, Image.BOX)); r.save(out); return r
def fin_file(n, f, out): return finish(n, Image.open(B / f).convert('RGB'), out)

# ---------- 放回畫面檢查 ----------
DOCK = r"""
window.__fr=function(drink,step,p,d){const c={lk:'zhihao',name:'測試',anom:null,decoy:null,mood:'normal',drink:drink};
 const v=document.createElement('canvas');v.width=1280;v.height=560;const g=v.getContext('2d');g.setTransform(2,0,0,2,0,0);
 const sv={cx,mc,W,phase,react,level,walkT,curO,day};
 try{cx=g;mc=document.createElement('canvas').getContext('2d');curO=c;day=d;phase=step<0?'doc':'swallow';level=0;walkT=5;react=null;
  W={step:step,p:p,ready:true,res:false,occ:false,rf:false,paused:false,opened:false,fin:false,said:{},sw:[],hd:null,let:0};drawScene(0)}
 finally{cx=sv.cx;mc=sv.mc;W=sv.W;phase=sv.phase;react=sv.react;level=sv.level;walkT=sv.walkT;curO=sv.curO;day=sv.day}
 return v.toDataURL()};
"""
def scene(files, out):
    """在記憶體裡把遊戲的畫法換成新圖（不改 index.html），畫出平常、加水、喝飲料幾格"""
    import base64, io
    from playwright.sync_api import sync_playwright
    s = (ROOT.parent / 'index.html').read_text(encoding='utf-8')
    sp = 'window.SP={};' + ''.join(f"SP.{n}=new Image();SP.{n}.src='data:image/png;base64,{base64.b64encode(pathlib.Path(f).read_bytes()).decode()}';" for n, f in files.items())
    dr = lambda n, x, y: f"cx.imageSmoothingEnabled=true;cx.imageSmoothingQuality='high';cx.drawImage(SP.{n},{x},{y},{FIN[n][0]},{FIN[n][1]});"
    def rep(a, b):
        nonlocal s; assert a in s, a; s = s.replace(a, b, 1)
    rep('function drawDispenser(pour){', 'function drawDispenser(pour){' + dr('dispenser', 438, 90) + 'return;')
    rep('function boba(X,Y,op){', 'function boba(X,Y,op){if(op){' + dr('open', 'X-3', 'Y-3') + '}else{' + dr('closed', 'X-3', 'Y-14') + '}return;')
    rep('const cup=(X,Y,liq)=>{const H=32,lv=liq?Math.round(H*liq[0]):0;', 'const cup=(X,Y,liq)=>{const H=32,lv=liq?Math.round(H*liq[0]):0;' + dr('papercup', 'X-2', 'Y-3') +
        "if(lv){cx.save();cx.beginPath();cx.moveTo(X+.8,Y+3);cx.lineTo(X+27.2,Y+3);cx.lineTo(X+22.6,Y+31.6);cx.lineTo(X+5.4,Y+31.6);cx.clip();cx.fillStyle=liq[1];cx.fillRect(X,Y+H-1-lv,28,lv+1);cx.fillStyle='rgba(255,253,248,.7)';cx.fillRect(X+3,Y+H-1-lv,22,1);cx.restore()}return;")
    e = "setActs('doc');titleScreen();requestAnimationFrame(loop);"; rep(e, sp + DOCK + e)
    tmp = B / '_page.html'; tmp.write_text(s, encoding='utf-8'); fr = []
    with sync_playwright() as p:
        br = p.chromium.launch(); pg = br.new_page(); pg.goto(tmp.as_uri()); pg.wait_for_timeout(1500)
        for a in (['open', -1, 0, 0], ['closed', -1, 0, 0], ['closed', 2, 1.4, 1], ['open', 0, .1, 1]):
            fr.append(Image.open(io.BytesIO(base64.b64decode(pg.evaluate('a=>__fr(...a)', a).split(',')[1]))).convert('RGB'))
        br.close()
    o = Image.new('RGB', (2 * 1280, 2 * 560))
    for i, f in enumerate(fr): o.paste(f, (i % 2 * 1280, i // 2 * 560))
    o.save(out); return fr
def review(files, tag):
    """場景、iPhone SE 大小（0.47 倍，再放大 5 倍看）、疊在現況截圖三種檢查"""
    fr = scene(files, B / f'{tag}_scene.png')
    se = [f.resize((301, 132), Image.LANCZOS) for f in fr]
    o = Image.new('RGB', (4 * 301, 132)); [o.paste(f, (i * 301, 0)) for i, f in enumerate(se)]; o.save(B / f'{tag}_se.png')
    ref = Image.open(ROOT / 'build/ref/現況_窗口.png').convert('RGBA'); z, off = 888 / 640, 11      # 截圖裡 1 邏輯像素 = 1.3875 點
    # 舊飲料的位置先用衣服色蓋掉（第 1 晚換成 x=346 的位置，另外放紙杯在 396,190）
    for n, x, y in (('dispenser', 438, 90), ('closed', 255, 179), ('open', 343, 190), ('papercup', 394, 187)):
        im = Image.open(files[n]).convert('RGBA'); w, h = FIN[n][:2]; im = im.resize((round(w * z), round(h * z)), Image.LANCZOS)
        lay = Image.new('RGBA', ref.size); lay.paste(im, (round(off + x * z), round(off + y * z))); ref.alpha_composite(lay)
    ref.convert('RGB').save(B / f'{tag}_ref.png')
    # 和標準圖並排
    st = Image.open(ROOT / 'panels/xiaoqing_drink.png').convert('RGB').resize((594, 360)); a = Image.new('RGB', (594 + 1000, 360), (84, 64, 56)); a.paste(st, (0, 0))
    x = 620
    for n in ('dispenser', 'papercup', 'open', 'closed'):
        im = Image.open(files[n]).convert('RGBA'); im = im.resize((int(im.width * .66), int(im.height * .66)), Image.LANCZOS) if n == 'dispenser' else im.resize((im.width * 3 // 2, im.height * 3 // 2), Image.LANCZOS)
        a.paste(im, (x, 350 - im.height), im); x += im.width + 30
    a.save(B / f'{tag}_std.png')

def lid(rd, f, dn, cn, sd):
    """封膜那杯的蓋子：補上蓋緣側面（約 2 邏輯像素＝成品 8px）、吸管孔和陰影；只重畫蓋子，杯身不動"""
    base = Image.open(B / f).convert('RGB'); p = on('closed', base); T = 2.1      # T＝蓋緣厚度
    side = arc(14, 14.9, 13.1, 3.6, 180, 0)[:1] + arc(14, 14.9 + T, 13.1, 3.6, 180, 0) + [(27.1, 14.9)]
    p.poly(side, (205, 200, 192), INK, .8)
    x = lambda a: (14 + 13 * math.cos(math.radians(a)), 14.9 + 3.6 * math.sin(math.radians(a)))
    dn_ = lambda a0, a1, c: p.poly([x(a) for a in range(a0, a1 + 1, 3)] + [(x(a)[0], x(a)[1] + T - .35) for a in range(a1, a0 - 1, -3)], c)
    dn_(12, 60, (176, 170, 162)); dn_(128, 146, (236, 233, 226))
    p.el(.5, 11, 27.5, 18.8, (252, 250, 245), INK, .75); p.el(2.3, 11.9, 25.7, 17.8, (255, 253, 248), (196, 190, 182), .3)
    p.poly([(16, 15.6), (18.5, 14.7), (24, 15.6), (22.4, 16.7), (18, 16.6)], (214, 208, 199))      # 吸管落在蓋面的影子
    p.el(12, 13.9, 18.6, 16.7, (92, 80, 72), INK, .4)                                             # 插孔
    p.poly([(13.4, 15.3), (17.7, .85), (21.2, 1.65), (17, 15.5)] + arc(15.2, 15.4, 1.8, .7, 0, 180), RED, INK, .75)
    p.poly([(16, 15.4), (19.7, 2.4), (20.5, 2.6), (16.8, 15.2)], RED2); p.el(17.9, .75, 21.1, 2.1, (120, 44, 34), INK, .4)
    init = p.done(); init.save(B / f'r{rd}_closed_init.png')
    q = Pen('boba'); q.im = Image.new('RGB', q.im.size, 0); q.d = ImageDraw.Draw(q.im); w = (255,) * 3
    q.el(0, 10.6, 28, 19.2, w, None); q.el(0, 12.6, 28, 21.4, w, None); q.poly([(12, 16), (17, 0), (22, 1), (18.5, 16)], w); m = q.done().convert('L').filter(ImageFilter.GaussianBlur(4))
    pos = P['closed'][0].replace('elliptical flat white sealing film on top', 'thick round white plastic lid with visible side rim')
    im = mm.sample_cn(init, mm.lineart(init), f'{STY}, {pos}, straw hole', f'{NEG}, {P["closed"][1]}, foam', sd, dn, m, cn)
    Image.composite(im, init, m).save(B / f'r{rd}_closed_{sd}.png')

# ---------- 採用的版本 ----------
# 四件都是三段：底稿重畫（r5）→ 補陰影和線後低幅度重畫（r6）→ 修補後再融合（r7）；closed 的杯身直接用 r7 的 open
def chain():
    if all((B / f).exists() for f in PICK.values()): return
    for n, dn, cn in (('open', .58, .4), ('papercup', .58, .4), ('dispenser', .55, .45)):
        a = gen(5, n, dn, cn, [31])[0]; b = refine(6, n, a.name, .38, .45, 41)[0]; refine2(7, n, b.name, .25, .5, 51)
    gen_closed(7, PICK['open'], [51], .4, .5); lid(8, 'r7_closed_51.png', .25, .5, 61)
PICK = dict(dispenser='r7_dispenser_25_50_51.png', papercup='r7_papercup_25_50_51.png', open='r7_open_25_50_51.png', closed='r8_closed_61.png')
def final():
    """過程圖還在就直接用，不在就照同樣的參數重新生成，再輸出成品到 tools/art/out/"""
    chain()
    for n, f in PICK.items(): r = fin_file(n, f, OUT / f'{NAME[n]}.png'); print(NAME[n], r.size, r.getbbox())
def real(out):
    """用遊戲自己的畫法（只在記憶體裡換掉內嵌圖）看實際大小：加水各階段、兩杯飲料、喝飲料"""
    import base64, io, re
    from playwright.sync_api import sync_playwright
    s = (ROOT.parent / 'index.html').read_text(encoding='utf-8')
    for n in NAME.values():
        b = io.BytesIO(); Image.open(OUT / f'{n}.png').save(b, 'WEBP', lossless=True); s, k = re.subn(rf"(\b{n}:')[A-Za-z0-9+/=]+'", lambda m: m[1] + base64.b64encode(b.getvalue()).decode() + "'", s); assert k == 1, (n, k)
    e = "setActs('doc');titleScreen();requestAnimationFrame(loop);"; s = s.replace(e, DOCK + e, 1); t = B / '_real.html'; t.write_text(s, encoding='utf-8'); fr = []
    with sync_playwright() as p:
        br = p.chromium.launch(); pg = br.new_page(); pg.goto(t.as_uri()); pg.wait_for_timeout(1500)
        for a in (['open', 2, .5, 0], ['closed', 2, 1.0, 0], ['closed', 2, 1.5, 0], ['open', 2, 1.7, 1], [None, 2, 5, 1], ['open', 0, .1, 0]):
            fr.append(Image.open(io.BytesIO(base64.b64decode(pg.evaluate('a=>__fr(...a)', a).split(',')[1]))).convert('RGB').crop((480, 260, 1040, 480)))
        br.close()
    o = Image.new('RGB', (1680, 440)); [o.paste(f, (i % 3 * 560, i // 3 * 220)) for i, f in enumerate(fr)]; o.save(out)

if __name__ == '__main__':
    c, a = sys.argv[1], sys.argv[2:]
    if c == 'sketch': sheet([f() for f in SK.values()], B / 'r0_sketch.png')
    if c == 'gen': gen(a[0], a[1], float(a[2]), float(a[3]), [int(v) for v in a[4:]])
    if c == 'sheet': sheet([Image.open(B / f).convert('RGB') for f in a[1:]], B / a[0])
    if c == 'fin': fin_file(a[0], a[1], B / a[2])
    if c == 'review': review({n: (B / f if (B / f).exists() else OUT / f) for n, f in zip(('dispenser', 'papercup', 'open', 'closed'), a[1:])}, a[0])
    if c == 'closed': gen_closed(a[0], a[1], [int(v) for v in a[2:]])
    if c == 'final': final()
    if c == 'refine': refine(a[0], a[1], a[2], float(a[3]), float(a[4]), int(a[5]))
    if c == 'refine2': refine2(a[0], a[1], a[2], float(a[3]), float(a[4]), int(a[5]))
    if c == 'closed2': gen_closed(a[0], a[1], [int(a[2])], float(a[3]), float(a[4]))
    if c == 'real': real(B / a[0])
    if c == 'lid': lid(a[0], a[1], float(a[2]), float(a[3]), int(a[4]))

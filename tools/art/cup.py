# 漫畫格「看杯底」：杯子與手用本機模型畫，剩藥那一灘用程式疊上（四張圖除了藥以外像素完全相同）
# 用法：先開 ComfyUI；py -3.10 tools/art/cup.py r1a（種子 5211＝採用的手）→ r2（種子 6237、denoise 0.55、控制圖 0.5＝採用的底圖 r2_1.png，要保留）→ final（修外壁與袖子、疊藥輸出，不需模型）。第二版（3D 投影）備份在 build/art/cup/v2_final2
import sys, pathlib
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import make_manga as mm, make_panels as mpn
B = HERE.parent / 'build' / 'art' / 'cup'; OUT = HERE / 'out'
B.mkdir(parents=True, exist_ok=True); OUT.mkdir(exist_ok=True)
W, H = 1216, 736
INK, SKIN, SLEEVE, WALL = (45, 42, 38), (246, 226, 214), (88, 139, 139), (84, 64, 56)
STY = 'masterpiece, best quality, amazing quality, anime screencap, anime coloring, cel shading, clean thin lineart, muted warm palette, simple dark brown background'
NEG = mpn.NEG + ', face, head, 2 cups, handle, mug, plate, saucer, bowl, lid, straw, coffee, tea, full cup'
POS = ('no humans, hand focus, close-up, from above, high angle, looking down into an empty white disposable paper cup, cup interior, '
       'deep cup, inside of cup, round paper rim, one hand holding the cup from the right side, pale skin, teal sweater sleeve')

def ell(d, cx, cy, a, b, **k): d.ellipse([cx - a, cy - b, cx + a, cy + b], **k)

def sketch():
    """斜上方看進紙杯：杯口橢圓、偏下的杯底、露一點外壁"""
    S = 2; im = Image.new('RGB', (W * S, H * S), WALL); d = ImageDraw.Draw(im); s = lambda *v: [x * S for x in v]
    cx, cy = 560, 310
    # 袖子與手背（杯子後面）
    d.polygon(s(1216, 380, 1216, 736, 1010, 736, 850, 560, 940, 400), fill=SLEEVE, outline=INK, width=8)
    d.polygon(s(800, 270, 870, 290, 950, 390, 930, 520, 860, 600, 760, 590), fill=SKIN, outline=INK, width=8)
    # 外壁
    d.polygon(s(cx - 290, cy + 10, cx + 290, cy + 10, cx + 205, cy + 270, cx - 205, cy + 270), fill=(240, 234, 224), outline=INK, width=8)
    ell(d, *s(cx, cy + 270, 205, 95), fill=(240, 234, 224), outline=INK, width=8)
    d.polygon(s(cx - 280, cy + 10, cx + 280, cy + 10, cx + 200, cy + 270, cx - 200, cy + 270), fill=(240, 234, 224))
    # 杯口捲邊、內壁、杯底
    ell(d, *s(cx, cy, 300, 238), fill=(255, 253, 248), outline=INK, width=9)
    ell(d, *s(cx, cy + 2, 274, 214), fill=(226, 214, 198), outline=INK, width=6)
    ell(d, *s(cx, cy + 62, 172, 134), fill=(250, 245, 236), outline=(150, 134, 118), width=5)
    # 手指包住外壁
    for i, (x, y) in enumerate([(700, 500), (690, 556), (700, 610)]):
        for r, c in ((35, INK), (31, SKIN)):
            d.line(s(860, y - 40, x, y), fill=c, width=r * 2 * S); ell(d, *s(x, y, r, r), fill=c); ell(d, *s(860, y - 40, r, r), fill=c)
    return im.resize((W, H), Image.LANCZOS)

def sheet(fs, path, t=(608, 368), n=3):
    o = Image.new('RGB', (t[0] * n, t[1] * -(-len(fs) // n)), 'white')
    for i, f in enumerate(fs): o.paste(Image.open(f).convert('RGB').resize(t, Image.LANCZOS), (i % n * t[0], i // n * t[1]))
    o.save(path)

FULL = Image.new('L', (W, H), 255)
def r1a():
    """第 1 輪 a：灰底純文字找構圖"""
    fs = []
    for i in range(6):
        f = B / f'r1a_{i}.png'; fs.append(f)
        mm.sample(Image.new('RGB', (W, H), (128, 118, 110)), f'{STY}, {POS}', NEG, 5100 + i * 37, 1.0).save(f)
    sheet(fs, B / 'r1a_sheet.png')
def r1b():
    """第 1 輪 b：底稿＋低強度控制圖"""
    sk = sketch(); sk.save(B / 'r1_sketch.png'); fs = [B / 'r1_sketch.png']
    for i, (dn, cn) in enumerate([(.7, .4), (.8, .4), (.8, .3), (.88, .4), (.9, .55)]):
        f = B / f'r1b_{i}.png'; fs.append(f)
        mm.sample_cn(sk, mm.lineart(sk), f'{STY}, {POS}', NEG, 5300 + i * 37, dn, FULL, cn).save(f)
    sheet(fs, B / 'r1b_sheet.png')

# ---------- 第 2 輪：取 r1a_3 右手＋重畫的紙杯 ----------
CUP = dict(c=(590, 300), R=271)            # 杯口中心與半徑（1216×736 座標）
BOT = dict(c=(588, 398), a=150, b=128)     # 看得到的杯底橢圓
def hand_layer():
    """從 r1a_3 取出右手與袖子（含描邊），縮成 0.9 倍後對齊新杯口；袖子補到畫面右緣"""
    im = Image.open(B / 'r1a_3.png').convert('RGB'); w = im.copy()
    for xy in ((900, 300), (1100, 380), (1190, 400), (1180, 595), (780, 225), (960, 440), (1080, 325), (1080, 425), (1080, 470), (1100, 350), (1075, 486), (909, 430), (629, 219)):
        if w.getpixel(xy) != (255, 0, 255): ImageDraw.floodfill(w, xy, (255, 0, 255), thresh=60)
    a = np.array(im).astype(int); m = (np.array(w) == (255, 0, 255)).all(2); m[:, :590] = False
    grow = np.array(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(11))) > 0
    m = m | (grow & (a.sum(2) < 330))
    # 補滿內部小洞（指甲、皺褶線）
    t = Image.fromarray(np.pad((m * 255).astype(np.uint8), 1)).copy(); ImageDraw.floodfill(t, (0, 0), 128); m = np.array(t)[1:-1, 1:-1] != 128
    teal = m & (a[..., 1] > a[..., 0] + 25); a[teal] = (a[teal] * (.89, .815, .86)).astype(int)   # 袖子調成 #588B8B
    a = np.dstack([a.clip(0, 255), m * 255]).astype(np.uint8); a = np.concatenate([a, np.repeat(a[:, -3:-2], 120, 1)], 1)
    L = Image.fromarray(a, 'RGBA'); k = .9; L = L.resize((int(L.width * k), int(L.height * k)), Image.LANCZOS)
    o = Image.new('RGBA', (W, H)); o.paste(L, (CUP['c'][0] - int(565 * k), CUP['c'][1] - int(347 * k))); return o

def hull(P):
    """凸包：杯口圓和杯底圓的外切輪廓"""
    P = sorted(P); out = []
    for Q in (P, P[::-1]):
        h = []
        for p in Q:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0: h.pop()
            h.append(p)
        out += h[:-1]
    return out

def draw_cup():
    S = 3; im = Image.new('RGB', (W * S, H * S), WALL); d = ImageDraw.Draw(im); s = lambda *v: [x * S for x in v]
    (cx, cy), R = CUP['c'], CUP['R']; (bx, by), ba, bb = BOT['c'], BOT['a'], BOT['b']; ink = (34, 26, 24)
    def clip(paint, shape):          # 只畫在某個橢圓裡面
        lay = im.copy(); paint(ImageDraw.Draw(lay)); m = Image.new('L', im.size, 0); ell(ImageDraw.Draw(m), *s(*shape), fill=255); im.paste(lay, (0, 0), m)
    # 外壁：往下收窄，露出一段才看得出是杯子
    ex, ey, er = cx - 8, cy + 212, 176
    ext = hull([(cx + (R - 6) * np.cos(t), cy + 4 + (R - 6) * np.sin(t)) for t in np.linspace(0, 6.283, 240)] + [(ex + er * np.cos(t), ey + (er - 8) * np.sin(t)) for t in np.linspace(0, 6.283, 240)])
    ext = [(x * S, y * S) for x, y in ext]; d.polygon(ext, fill=(236, 230, 220)); d.line(ext + ext[:2], fill=ink, width=18, joint='curve')
    lay = im.copy(); ld = ImageDraw.Draw(lay); m = Image.new('L', im.size, 0); md = ImageDraw.Draw(m); md.polygon(ext, fill=255); md.line(ext + ext[:2], fill=0, width=18, joint='curve')
    ell(ld, *s(cx + 6, cy + 24, R, R), fill=(200, 188, 176)); ld.polygon(s(cx + 90, H, cx + 170, cy, W, cy, W, H), fill=(200, 188, 176)); im.paste(lay, (0, 0), m); d = ImageDraw.Draw(im)
    # 捲邊、內壁
    ell(d, *s(cx, cy, R + 3, R + 3), fill=ink); ell(d, *s(cx, cy, R - 4, R - 4), fill=(253, 250, 244))
    ell(d, *s(cx, cy + 1, R - 22, R - 22), fill=ink); inn = (cx, cy + 1, R - 27, R - 27); ell(d, *s(*inn), fill=(196, 183, 170))
    clip(lambda q: ell(q, *s(cx + 46, cy + 70, R - 30, R - 24), fill=(228, 218, 205)), inn)
    clip(lambda q: (q.line(s(cx - 178, cy - 170, bx - ba * .72, by - bb * .70), fill=(150, 134, 122), width=9), q.line(s(cx - 162, cy - 186, bx - ba * .64, by - bb * .77), fill=(214, 203, 190), width=9)), inn)
    # 杯底：凹下去的圓底，邊緣有一圈壓痕
    d = ImageDraw.Draw(im); ell(d, *s(bx, by, ba + 3, bb + 3), fill=(92, 76, 68)); bot = (bx, by, ba, bb); ell(d, *s(*bot), fill=(222, 211, 198))
    clip(lambda q: ell(q, *s(bx + 14, by + 20, ba, bb), fill=(250, 245, 236)), bot)
    return im.resize((W, H), Image.LANCZOS)

def comp():
    im = draw_cup().convert('RGBA'); im.alpha_composite(hand_layer()); return im.convert('RGB')
POS2 = ('no humans, hand focus, close-up, from above, looking down into an empty white disposable paper cup, paper cup interior, deep cup, '
        'inner wall shading, round rolled paper rim, pale hand holding the cup from the right side, thumb over the rim, teal sweater sleeve')
def keep_hand():
    """白＝重畫；手的內部保留，只讓邊緣和杯子融合"""
    a = hand_layer().getchannel('A').filter(ImageFilter.MinFilter(13)).filter(ImageFilter.GaussianBlur(3)); return a.point(lambda v: 255 - v)
def r2():
    c = comp(); c.save(B / 'r2_comp.png'); fs = [B / 'r2_comp.png']; m = keep_hand()
    for i, (dn, cn) in enumerate([(.4, .5), (.55, .5), (.7, .45)]):
        f = B / f'r2_{i}.png'; fs.append(f)
        mm.sample_cn(c, mm.lineart(c), f'{STY}, {POS2}', NEG, 6200 + i * 37, dn, m, cn).save(f); print(i, flush=True)
    sheet(fs, B / 'r2_sheet.png', n=2)

# ---------- 第一版定稿修正：外壁縮短＋色帶、平滑袖子 ----------
def smooth(P, n=14):
    """通過各點的平滑曲線（Catmull-Rom）"""
    P = np.array([P[0]] + list(P) + [P[-1]], float); o = []
    for k in range(1, len(P) - 2):
        a, b, c, d = P[k - 1:k + 3]
        for u in np.linspace(0, 1, n, endpoint=False): o.append(.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3))
    return np.array(o + [P[-2]])
def fix_outer(im):
    S = 4; (cx, cy), R = CUP['c'], CUP['R']; ink = (22, 19, 17); wall = im.getpixel((300, 640)); big = im.resize((W * S, H * S), Image.LANCZOS)
    al = np.linspace(0, 2 * np.pi, 720, endpoint=False)
    def body(t, g=0):                      # t：從杯口 0 到杯底 1 的外輪廓
        ex, ey, a, b = cx - 6 * t, cy + 152 * t, R + 1 - 90 * t + g, R + 1 - 108 * t + g; r = R - 2 + min(g, 0)
        return hull([(cx + r * np.cos(x), cy + r * np.sin(x)) for x in al] + [(ex + a * np.cos(x), ey + b * np.sin(x)) for x in al])
    def mk(P): m = Image.new('L', big.size, 0); ImageDraw.Draw(m).polygon([(x * S, y * S) for x, y in P], fill=255); return np.array(m) > 0
    yy, xx = np.mgrid[0:H * S, 0:W * S] / S; out = ((xx - cx) ** 2 + (yy - cy) ** 2 > (R + 1) ** 2) & (yy > 425)
    a = np.array(big); a[out & (yy < 705) & (xx > 330) & (xx < 850)] = wall                                  # 擦掉舊外壁
    a[out & mk(body(1, 3))] = ink; a[out & mk(body(1, -3))] = (247, 245, 234)
    a[out & mk(body(.72)) & ~mk(body(.34)) & mk(body(1, -3))] = (88, 139, 139)                               # 藍綠色帶
    sh = out & mk(body(1, -3)) & (mk(body(.14)) | (xx + (yy - 500) * .5 > 748)); a[sh] = (a[sh] * (.80, .77, .76)).astype(np.uint8)
    rr = (xx - cx + .8) ** 2 + (yy - cy) ** 2; ring = (rr > (R - 3) ** 2) & (rr < (R + 2.8) ** 2) & (yy > 425); a[ring] = ink    # 重描杯緣外框
    # 袖子：擦掉羅紋袖口，改畫平滑的
    A = np.array(im).astype(int); t = (A[..., 1] - A[..., 0] > 12) & (np.mgrid[0:H, 0:W][1] > 985)
    t = np.array(Image.fromarray((t * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(17))) > 0; t &= A[..., 0] < 170
    a[np.array(Image.fromarray((t * 255).astype(np.uint8)).resize(big.size, Image.NEAREST)) > 0] = wall
    big = Image.fromarray(a); d = ImageDraw.Draw(big); q = lambda P: [tuple(x * S) for x in smooth(P)]
    top = [(1070, 251), (1110, 246), (1160, 258), (1250, 290)]; cuff = [(1070, 251), (1031, 292), (1005, 350), (993, 405), (997, 434)]; bot = [(997, 434), (1060, 468), (1130, 515), (1250, 600)]
    d.polygon(q(top) + q(bot)[::-1] + q(cuff)[::-1], fill=(88, 139, 139))
    d.polygon(q([(997, 434), (994, 406), (1070, 434), (1140, 462), (1250, 510)]) + q(bot)[::-1], fill=(60, 97, 100))
    d.polygon(q([(1250, 400), (1190, 372), (1130, 350), (1160, 392), (1186, 440), (1250, 480)]), fill=(60, 97, 100))
    for l, w in ((top, 6), (cuff, 6), (bot, 6), ([(1026, 265), (1036, 269), (1046, 272)], 5), ([(1062, 300), (1086, 312), (1102, 336)], 4), ([(1100, 272), (1124, 280), (1142, 296)], 4)):
        l = q(l); d.line(l, fill=ink, width=w * S, joint='curve')
        for x, y in (l[0], l[-1]): d.ellipse([x - w * S / 2, y - w * S / 2, x + w * S / 2, y + w * S / 2], fill=ink)
    return big.resize((W, H), Image.LANCZOS)

# ---------- 第 3 輪：定稿底圖＋程式疊上半透明藥水（在 660×400 上疊，藥以外像素不變） ----------
BASE = 'r2_1.png'
FB = (319.3, 216.0, 80.5, 68.5)            # 660×400 座標的杯底橢圓（中心、半軸）
Q = 6                                      # 疊圖的超取樣倍率
def cov(fn):
    """fn(x, y) >= 0 的範圍 → 660×400 的覆蓋率（邊緣平滑）"""
    y, x = np.mgrid[0:400 * Q, 0:660 * Q]; m = fn((x + .5) / Q, (y + .5) / Q) >= 0
    return m.reshape(400, Q, 660, Q).mean((1, 3))
def over(a, m, col, k): m = (m * k)[..., None]; return a * (1 - m) + np.array(col, float) * m
def mult(a, m, col, k):                    # 透明染色：像色片，不蓋掉底下的陰影
    m = (m * k)[..., None]; return a * (1 - m) + a * np.array(col, float) / 255 * m
bx, by, ba, bb = FB
def inb(x, y, d=0): return 1 - ((x - bx) / (ba - d)) ** 2 - ((y - by) / (bb - d)) ** 2
def drop(a, x0, y0, r, k=1.):
    e = lambda q, dx=0, dy=0: cov(lambda x, y: 1 - ((x - x0 - dx) / (q * 1.15)) ** 2 - ((y - y0 - dy) / q) ** 2)
    a = mult(a, e(r + .8), (214, 140, 80), .7 * k); a = over(a, e(r - .4), (253, 208, 152), .85 * k)
    return over(a, e(r * .32, -r * .35, -r * .35), (255, 250, 240), .9 * k)
def residue(a, drops=True):
    """正常喝完：貼著杯底下緣一道很淡的殘痕，加幾滴"""
    film = cov(lambda x, y: np.minimum(inb(x, y, 2), -(1 - ((x - bx - 3) / (ba - 1)) ** 2 - ((y - by + 5) / (bb - 1)) ** 2)))
    a = mult(a, film, (246, 200, 148), .6)
    if drops:
      for x, y, r in ((338, 176, 2.9), (350, 185, 1.8), (373, 206, 2.4), (304, 254, 2.6)): a = drop(a, x, y, r)
    return a
# 三晚的量：液面最高處離杯底下緣的高度、液面弧度、液面往右偏
POOL = dict(left1=(54, -6, 2), left2=(36, -5, 2), left3=(18, -3, 2))
def pool(a, clean, name):
    """順著杯底下緣積著的一灘：下緣＝杯底圓弧，上緣＝略彎的液面"""
    h, bow, sk = POOL[name]; y0 = by + bb - h
    top = lambda x: y0 + bow * ((x - bx) / 60) ** 2 - sk * (x - bx) / 80
    dy = 2.5 + h * .05                               # 越過底圓線、貼上下側杯壁的量
    low = lambda x, y, d: 1 - ((x - bx) / (ba + 1.5 - d)) ** 2 - ((y - by - dy) / (bb - d)) ** 2
    f = lambda d, t: cov(lambda x, y: np.where(np.minimum(low(x, y, d) * 60, y - top(x) - t) >= 0, 1, -1))
    body, inner, core = f(-.8, 0), f(.9, 1.5), f(5.5, 5)
    m = body[..., None]; a = a * (1 - m) + clean * m; a0 = clean      # 被淹到的水滴不再看得到
    a = mult(a, body, (206, 122, 58), .9)            # 液面邊緣（表面張力那圈較深）
    # 液體本身是透明染色：靠液面處薄而淡，靠杯底下緣處較深；底下的陰影照樣透出來
    yy, xx = np.mgrid[0:400, 0:660]; dep = np.clip((yy - top(xx)) / max(h, 30), 0, 1)[..., None]
    tint = np.array((255, 206, 140)) * (1 - dep) + np.array((246, 164, 84)) * dep
    m = inner[..., None]; a = a * (1 - m) + a0 * tint / 255 * m
    light = cov(lambda x, y: np.where((((x - bx + 6) / (h * .62)) ** 2 + ((y - by - bb + h * .36) / (h * .13)) ** 2 < 1) & (inb(x, y, 8) > 0), 1, -1))
    a = over(a, light, (255, 222, 168), .5)          # 光穿過藥水落在杯底的亮斑
    glint = cov(lambda x, y: np.where((np.abs(y - top(x) - 5.0) < 1.25 * (1 - ((x - bx + 14) / 24) ** 2)) & (inb(x, y, 7) > 0), 1, -1))
    a = over(a, glint, (255, 248, 234), .95)
    g2 = cov(lambda x, y: np.where((np.abs(inb(x, y) - .17) < .035) & (x > bx + 8) & (x < bx + 40) & (y > top(x) + 8), 1, -1))
    return over(a, g2, (255, 226, 178), .8)
def base():
    im = Image.open(B / BASE).convert('RGB'); ImageDraw.Draw(im).line([(705, 308), (715, 288)], fill=im.getpixel((722, 325)), width=9)   # 擦掉模型多畫的一條短線
    im = fix_outer(im)
    # 手：膚色對齊標準圖，加一層賽璐璐陰影；手的影子落在杯子內壁
    a = np.array(im).astype(float); hl = np.array(hand_layer()).astype(int); hand = hl[..., 3] > 128
    skin = hand & ~(hl[..., 1] > hl[..., 0] + 12) & (a[..., 0] > 140) & (a[..., 0] > a[..., 1]); sh = lambda m, dx, dy: np.roll(m, (dy, dx), (0, 1))
    soft = lambda m: (np.array(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))) / 255.)
    smooth = lambda m, r: np.array(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r))) > 127
    a = mult(a, soft(skin), (248, 241, 238), 1); core = smooth(hand, 9)
    a = mult(a, soft(skin & ~sh(core, -10, -20)), (234, 213, 207), 1)
    yy, xx = np.mgrid[0:H, 0:W]; (cx, cy), r = CUP['c'], CUP['R'] - 27
    wall = ((xx - cx) ** 2 + (yy - cy - 1) ** 2 < r * r) & ~hand
    a = mult(a, soft(wall & sh(core, -12, 22)), (226, 219, 214), 1); im = Image.fromarray(a.round().clip(0, 255).astype(np.uint8))
    return np.array(im.resize((660, 400), Image.LANCZOS)).astype(float)
def final(tag='v1c'):
    b0 = base(); c = residue(b0); clean = residue(b0, False); im = {'cup': c}
    for n in POOL: im[n] = pool(c, clean, n)
    for n, a in im.items():
        i = Image.fromarray(a.round().clip(0, 255).astype(np.uint8)); i.save(OUT / f'{n}.png'); i.save(B / f'{tag}_{n}.png'); im[n] = i
    # 評分用拼圖：420×265、手機小格 110×84，和標準圖並排
    std = Image.open(HERE.parent / 'panels' / 'xiaoqing_drink.png').convert('RGB'); L = [std] + list(im.values())
    o = Image.new('RGB', (1270, 850), 'white')
    for k, i in enumerate(L):
        o.paste(i.resize((420, 255), Image.LANCZOS), (k % 3 * 424, k // 3 * 259)); o.paste(i.crop((68, 0, 592, 400)).resize((110, 84), Image.LANCZOS), (k * 116, 524))
    o.crop((0, 0, 1270, 612)).save(B / f'{tag}_sheet.png')
    c = np.array(im['cup']).astype(int)
    for n in POOL:
        ys, xs = np.where(np.abs(np.array(im[n]).astype(int) - c).sum(2) > 0); print(n, '範圍', xs.min(), ys.min(), xs.max(), ys.max(), '中心', round(xs.mean()), round(ys.mean()))

if __name__ == '__main__':
    for n in sys.argv[1:]: globals()[n]()

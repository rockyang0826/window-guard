# 漫畫格「加水」（組名 fill）
import sys, pathlib, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
R = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
import make_manga as mm, make_panels as pn
B = R / 'build' / 'art' / 'fill'; OUT = R / 'art' / 'out'; W, H = pn.W, pn.H
STY = 'masterpiece, best quality, amazing quality, anime screencap, anime coloring, cel shading, clean thin lineart, muted warm palette, dark brown wall background'
NEG = pn.NEG + ', face, head, coffee, steam, two cups, bottle, lid, cup handle, kitchen sink, faucet'
POS = 'no humans, close-up, countertop water dispenser machine, white rounded plastic body, spout nozzle, drip tray, blue button and red button, water stream pouring into a white paper cup, teal stripe on cup, open cup, water surface, pale hand holding the cup from the right, teal sweater sleeve'

def r1():
    """第 1 輪：純文字生成，找構圖"""
    g = Image.new('RGB', (W, H), (128, 118, 110)); fs = []
    for i in range(6):
        im = mm.sample(g, f'{STY}, {POS}', NEG, 5100 + i * 37, 1.0); im.save(B / f'r1_{i}.png'); fs.append(im); print(i, flush=True)
    sheet(fs, 'r1_sheet.png')

# ---- 底稿：有圓角、明暗兩層的飲水機；手與袖子取自標準圖（drinkh_2）----
S = 3                                   # 超取樣
INK = (38, 32, 30); BODY = (240, 235, 224); BODY2 = (208, 199, 185); BAY = (170, 160, 148); BAY2 = (134, 124, 114)
BLUE, RED, TEAL = (74, 144, 196), (200, 85, 61), (88, 139, 139)
CX = 600; TOP = 398; DX, DY = 95, 40    # 杯子中心、杯口高度、手的位移
HANDP = [(490, 446), (525, 439), (592, 441), (620, 448), (700, 464), (726, 487), (748, 489), (764, 517), (1216, 687), (1216, 736),
         (815, 736), (670, 682), (655, 666), (590, 654), (520, 638), (490, 630), (490, 598), (520, 590), (490, 574), (490, 500), (520, 492), (490, 478)]
TIPS = [(449, 462, 15), (440, 516, 15), (440, 559, 14), (454, 612, 15)]     # 四個指尖：左緣、中心高度、半徑
def sketch():
    im = Image.new('RGB', (W * S, H * S), pn.WALL); d = ImageDraw.Draw(im)
    q = lambda b: [v * S for v in b]
    def rr(b, r, c, w=6, corners=None): d.rounded_rectangle(q(b), r * S, fill=c, outline=INK if w else None, width=w * S, corners=corners)
    def el(b, c, w=5): d.ellipse(q(b), fill=c, outline=INK if w else None, width=w * S)
    def poly(ps, c, w=5):
        ps = [(x * S, y * S) for x, y in ps]; d.polygon(ps, fill=c)
        if w: d.line(ps + ps[:2], fill=INK, width=w * S, joint='curve')
    d.rectangle(q([0, 640, W, H]), fill=(120, 88, 66)); d.line(q([0, 640, W, 640]), fill=INK, width=5 * S)      # 檯面
    rr([300, 120, 900, 716], 30, BODY); rr([838, 130, 894, 708], 22, BODY2, 0)                                 # 機身與右側陰影
    rr([358, 190, 836, 668], 26, BAY); rr([364, 196, 830, 262], 20, BAY2, 0)                                  # 凹槽與頂部陰影
    rr([276, -60, 924, 206], 46, BODY); rr([284, 158, 916, 199], 30, BODY2, 0); d.rectangle(q([284, 150, 916, 172]), fill=BODY)   # 機頭
    d.rounded_rectangle(q([310, -20, 330, 130]), 10 * S, fill=(255, 253, 248))
    for x, c, c2 in ((455, BLUE, (50, 108, 156)), (745, RED, (152, 58, 42))):                                  # 冷、熱水鈕
        el([x - 62, 26, x + 62, 150], (190, 180, 168)); el([x - 47, 38, x + 47, 134], c2); el([x - 42, 38, x + 42, 122], c, 0); el([x - 26, 48, x + 2, 66], (255, 253, 248), 0)
    poly([(CX - 62, 196), (CX + 62, 196), (CX + 50, 236), (CX - 50, 236)], (112, 106, 102)); poly([(CX - 34, 236), (CX + 34, 236), (CX + 26, 282), (CX - 26, 282)], (150, 144, 138))
    d.rectangle(q([CX - 48, 204, CX - 30, 230]), fill=(176, 170, 164)); d.rectangle(q([CX - 20, 242, CX - 10, 276]), fill=(200, 196, 190))
    rr([330, 672, 866, 760], 24, (92, 86, 82)); el([372, 648, 828, 728], (124, 117, 112)); el([400, 658, 800, 716], (78, 72, 69), 3)      # 接水盤
    # 杯子
    r, b = 132, 92; bot = 696
    side = [(CX - r, TOP), (CX - b, bot)] + [(CX - b * math.cos(t), bot + 13 * math.sin(t)) for t in [i * math.pi / 20 for i in range(21)]] + [(CX + r, TOP)]
    poly(side, (252, 250, 246)); poly([(CX + r - 34, TOP), (CX + b - 26, bot + 8), (CX + b - 3, bot), (CX + r - 3, TOP)], (218, 214, 214), 0)
    def ring(y):
        w = r + (b - r) * (y - TOP) / (bot - TOP) - 2; return [(CX - w * math.cos(t), y + 18 * math.sin(t)) for t in [i * math.pi / 30 for i in range(31)]]
    poly(ring(492) + ring(556)[::-1], TEAL, 0)
    el([CX - 143, TOP - 38, CX + 143, TOP + 38], (255, 254, 250), 6); el([CX - 124, TOP - 27, CX + 124, TOP + 27], (222, 216, 208), 4)
    d.chord(q([CX - 116, TOP - 14, CX + 116, TOP + 26]), 0, 360, fill=(142, 204, 230)); el([CX - 62, TOP - 5, CX + 62, TOP + 17], (196, 232, 244), 0); el([CX - 40, TOP, CX + 40, TOP + 13], (142, 204, 230), 0)
    # 水流
    poly([(CX - 19, 283), (CX + 19, 283), (CX + 14, 340), (CX + 17, TOP + 6), (CX - 17, TOP + 6), (CX - 13, 340)], (142, 208, 236), 4)
    d.rectangle(q([CX - 8, 286, CX - 1, TOP + 2]), fill=(245, 252, 255))
    for x, y, rad in ((-44, -26, 6), (40, -34, 7), (58, -8, 5), (-30, -6, 5)): el([CX + x - rad, TOP + y - rad * 1.3, CX + x + rad, TOP + y + rad * 1.3], (196, 232, 244), 2)
    im = im.resize((W, H), Image.LANCZOS)
    # 手：取自標準圖
    src = Image.open(R / 'build' / 'panels' / 'drinkh_2.png').convert('RGB'); a = np.array(src).astype(int)
    blue = (a[..., 2] - a[..., 0] > 40) & (a[..., 2] > a[..., 1] + 15); a[blue] = TEAL
    m = Image.new('L', (W * S, H * S), 0); md = ImageDraw.Draw(m); md.polygon([((x + DX) * S, (y + DY) * S) for x, y in HANDP], fill=255)
    for x, y, t in TIPS: md.rounded_rectangle([(x + DX) * S, (y + DY - t) * S, (520 + DX) * S, (y + DY + t) * S], t * S, fill=255)
    edge = m.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MaxFilter(9))     # 往外 4 點的深色描邊
    im.paste(INK, (0, 0), edge.resize((W, H), Image.LANCZOS))
    lay = Image.new('RGB', (W, H), TEAL); lay.paste(Image.fromarray(a.astype('uint8')), (DX, DY)); im.paste(lay, (0, 0), m.resize((W, H), Image.LANCZOS))
    return im
POS2 = 'no humans, hand focus, close-up of a countertop water dispenser, rounded cream plastic machine, metal nozzle, round blue button and round red button, drip tray, clear water stream pouring into an open white paper cup, water surface inside cup, small splash, teal stripe on paper cup, pale hand gripping the cup, teal sweater sleeve'
def r2():
    """第 2 輪：底稿＋不同重畫幅度，controlnet 放低"""
    sk = sketch(); sk.save(B / 'r2_sketch.png'); fs = [sk]; full = Image.new('L', (W, H), 255)
    for i, (dn, cn) in enumerate(((.4, .35), (.5, .35), (.6, .4), (.7, .4), (.5, .3))):
        im = mm.sample_cn(sk, mm.lineart(sk), f'{STY}, {POS2}', NEG, 6200 + i * 41, dn, full, cn); im.save(B / f'r2_{i}.png'); fs.append(im); print(i, flush=True)
    sheet(fs, 'r2_sheet.png')

def r3():
    """第 3 輪：採用 r2_1（種子 6241、重畫幅度 .5、controlnet .35），校正顏色、去掉指節斑點"""
    im = Image.open(B / 'r2_1.png').convert('RGB'); a = np.array(im).astype(float); yy, xx = np.mgrid[:H, :W]
    lum = a @ [.299, .587, .114]; sat = a.max(2) - a.min(2)
    def tint(reg, ref, col):
        """依亮度換成指定顏色，保留明暗；太亮（反光）與太暗（線條）不動"""
        k = np.clip((sat - 25) / 40, 0, 1) * reg; new = np.clip(np.array(col) * (lum / ref)[..., None], 0, 255)
        a[:] = a * (1 - k[..., None]) + new * k[..., None]
    tint((xx - 455) ** 2 + (yy - 87) ** 2 < 49 ** 2, 158, (66, 138, 206))
    band = (xx > 470) & (xx < 740) & (yy > 480) & (yy < 580) & (a[..., 1] - a[..., 0] > 30)
    tint(band, 172, (96, 156, 154))
    for x, y, rx, ry in ((679, 494, 10, 13), (660, 549, 11, 14), (651, 601, 10, 14), (661, 664, 9, 13)):     # 指節斑點 → 旁邊的膚色
        skin = np.median(a[y - 4:y + 5, x + 16:x + 26].reshape(-1, 3), 0); k = np.clip((1.15 - np.hypot((xx - x) / rx, (yy - y) / ry)) / .15, 0, 1)[..., None]
        a[:] = a * (1 - k) + skin * k
    im = Image.fromarray(a.clip(0, 255).astype('uint8')); im.save(B / 'r3.png'); OUT.mkdir(exist_ok=True)
    f = im.resize(pn.SAVE, Image.LANCZOS); f.save(OUT / 'fill.png'); compare(f, 'r3_compare.png')
def compare(f, name):
    """和標準圖並排：大格 1.1:1、1.6:1，小格 110×84，手機 52×40（下排為放大 4 倍檢視）"""
    ref = Image.open(pn.OUT / 'xiaoqing_drink.png').convert('RGB'); o = Image.new('RGB', (1130, 860), 'white')
    def crop(im, r): w = min(660, round(400 * r)); return im.crop(((660 - w) // 2, 0, (660 + w) // 2, 400))
    for i, im in enumerate((f, ref)):
        y = i * 430; o.paste(crop(im, 1.1).resize((440, 400), Image.LANCZOS), (0, y)); o.paste(crop(im, 1.6).resize((352, 220), Image.LANCZOS), (450, y))
        t = crop(im, 1.3); o.paste(t.resize((110, 84), Image.LANCZOS), (450, y + 240)); s = t.resize((52, 40), Image.LANCZOS); o.paste(s, (580, y + 240)); o.paste(s.resize((208, 160), Image.NEAREST), (820, y + 240)); o.paste(t.resize((110, 84), Image.LANCZOS).resize((275, 210), Image.BICUBIC), (820, y))
    o.save(B / name)

# ---- 審查後修改（r4 起）：機器沿用 r3，只重做杯子內部與手 ----
SK1, SK2, NAIL = (251, 234, 226), (218, 184, 174), (244, 204, 192)
# 每根手指：掌指關節 → 近端指節 → 遠端指節 → 指尖（x, y, 半寬）；由小指往食指畫，上面的蓋住下面的
FING = [[(752, 662, 23), (680, 652, 22), (632, 657, 19), (604, 671, 16)],
        [(752, 622, 26), (658, 602, 25), (602, 609, 22), (570, 628, 18)],
        [(756, 574, 27), (652, 548, 26), (594, 556, 23), (560, 577, 19)],
        [(768, 526, 27), (680, 498, 26), (622, 505, 23), (586, 526, 19)]]
def curve(ps, n=60):
    """通過各關節的平滑曲線（Catmull-Rom）"""
    P = [np.array(p, float) for p in ps]; P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]; o = []
    for i in range(1, len(P) - 2):
        for t in np.linspace(0, 1, n):
            a, b, c, e = P[i - 1:i + 3]; o.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - e) * t ** 2 + (3 * b - a - 3 * c + e) * t ** 3))
    return o
def sketch2():
    base = Image.open(B / 'r3.png').convert('RGB'); im = base.resize((W * S, H * S), Image.LANCZOS); d = ImageDraw.Draw(im)
    q = lambda b: [v * S for v in b]
    def el(b, c, w=0): d.ellipse(q(b), fill=c, outline=INK if w else None, width=w * S)
    def poly(ps, c, w=0):
        ps = [(x * S, y * S) for x, y in ps]; d.polygon(ps, fill=c)
        if w: d.line(ps + ps[:2], fill=INK, width=w * S, joint='curve')
    r, b, bot, top = 134, 92, 696, 398; ry = 54; oy = top - 4
    d.rectangle(q([440, 288, 770, 420]), fill=(162, 152, 136))                                       # 擦掉舊水流與杯口
    # 杯身
    bott = [(CX - b * math.cos(t), bot + 12 * math.sin(t)) for t in np.linspace(0, math.pi, 21)]
    poly([(CX - r, top)] + bott + [(CX + r, top)], (246, 247, 247), 5)
    poly([(CX + r - 30, top), (CX + b - 24, bot + 7), (CX + b - 3, bot), (CX + r - 3, top)], (186, 197, 206))
    def ring(y):
        w = r + (b - r) * (y - top) / (bot - top) - 2; return [(CX - w * math.cos(t), y + 20 * math.sin(t)) for t in np.linspace(0, math.pi, 31)]
    poly(ring(496) + ring(560)[::-1], (88, 146, 144))
    # 杯口：看得到內壁，水面在深處
    el([CX - 143, oy - ry - 9, CX + 143, oy + ry + 9], (250, 250, 249), 5)
    inner = [CX - 125, oy - ry + 2, CX + 125, oy + ry - 2]
    lay = Image.new('RGB', im.size, (214, 208, 201)); l = ImageDraw.Draw(lay)
    l.pieslice(q([CX - 125, top - ry - 60, CX + 125, top + ry + 60]), -50, 90, fill=(188, 182, 177))    # 內壁右側陰影
    wy = 432; l.ellipse(q([CX - 98, wy - 16, CX + 98, wy + 56]), fill=(130, 194, 222), outline=(52, 104, 136), width=4 * S)   # 水面
    l.ellipse(q([CX - 46, wy - 9, CX + 46, wy + 9]), outline=(222, 242, 250), width=4 * S)                # 一圈漣漪
    m = Image.new('L', im.size, 0); ImageDraw.Draw(m).ellipse(q(inner), fill=255); im.paste(lay, (0, 0), m); d.ellipse(q(inner), outline=INK, width=4 * S)
    # 水柱：落進杯裡，碰到水面為止
    e = wy - 4; poly([(CX - 18, 286), (CX + 18, 286), (CX + 13, 330), (CX + 13, e), (CX, e + 5), (CX - 13, e), (CX - 13, 330)], (150, 210, 234)); 
    for sg in (-1, 1): d.line(q([CX + sg * 18, 286, CX + sg * 13, 330, CX + sg * 13, e]), fill=(48, 96, 126), width=4 * S, joint='curve')
    d.rectangle(q([CX - 7, 288, CX - 1, e - 6]), fill=(242, 251, 254))
    # 手
    back = [(844, 540), (822, 524), (800, 506), (770, 499), (742, 503), (728, 530), (722, 580), (722, 630), (728, 684), (752, 700), (776, 712), (800, 694), (820, 660), (836, 610)]
    for f in FING:
        c = curve(f)
        for grow, col in ((4.5, INK), (0, SK1)):
            for x, y, w in c: w += grow; d.ellipse(q([x - w, y - w, x + w, y + w]), fill=col)
        for x, y, w in c[:-25]: d.ellipse(q([x - 5, y + w - 9, x + 5, y + w - .5]), fill=SK2)            # 指腹下緣陰影
        x, y, w = f[-1]; n = Image.new('RGBA', (60 * S, 60 * S)); ImageDraw.Draw(n).rounded_rectangle([14 * S, 20 * S, 46 * S, 40 * S], 9 * S, fill=NAIL + (255,), outline=(150, 104, 96, 255), width=2 * S)
        n = n.rotate(33, Image.BICUBIC); im.paste(n, (int((x + 1 - 30) * S), int((y - 5 - 30) * S)), n)
        x, y, w = f[1]; d.arc(q([x - 9, y - 16, x + 5, y + 8]), 110, 250, fill=(196, 156, 146), width=2 * S)   # 指節
    bc = [tuple(v[:2]) for v in curve([p + (0,) for p in back + back[:1]], 12)]; poly(bc, SK1)
    d.line([(x * S, y * S) for x, y in bc[12:12 * 4]], fill=INK, width=int(4.5 * S), joint='curve'); d.line([(x * S, y * S) for x, y in bc[12 * 8:12 * 10 + 1]], fill=INK, width=int(4.5 * S), joint='curve')
    poly([(742, 690), (776, 708), (800, 690), (826, 640), (800, 668), (774, 684)], SK2)
    for x, y in ((740, 546), (736, 596), (735, 645)): d.line(q([721, y - 4, x, y]), fill=INK, width=int(3.5 * S)); d.ellipse(q([x - 2, y - 2, x + 2, y + 2]), fill=INK)
    im = im.resize((W, H), Image.LANCZOS)
    sl = Image.new('L', (W, H), 0); ImageDraw.Draw(sl).polygon([(822, 526), (840, 522), (1216, 520), (1216, 736), (764, 736), (770, 714), (800, 690), (824, 650), (838, 600), (840, 560)], fill=255); im.paste(base, (0, 0), sl)
    return im
POS4 = 'no humans, hand focus, close-up, pale hand holding a white paper cup, relaxed curved bent fingers wrapped around cup, open paper cup, inner wall of cup visible, thin water stream falling into cup, small amount of water at the bottom, smooth calm water surface, single ripple, teal stripe on cup, teal sweater sleeve, water dispenser'
NEG4 = NEG + ', splash, ice, ice cubes, full cup, overflowing, straight stiff fingers, long fingers'
def r4():
    """第 4 輪：只重畫杯子與手的範圍，其餘保留 r3"""
    sk = sketch2(); sk.save(B / 'r4_sketch.png'); fs = [sk]
    m = Image.new('L', (W, H), 0); ImageDraw.Draw(m).polygon([(560, 280), (640, 280), (650, 330), (760, 340), (770, 480), (850, 520), (855, 700), (770, 725), (500, 720), (440, 420), (445, 340), (550, 330)], fill=255); m = m.filter(ImageFilter.GaussianBlur(6))
    for i, (dn, cn) in enumerate(((.35, .4), (.45, .4), (.55, .4), (.5, .25))):
        im = mm.sample_cn(sk, mm.lineart(sk), f'{STY}, {POS4}', NEG4, 7300 + i * 43, dn, m, cn); im.save(B / f'r4_{i}.png'); fs.append(im); print(i, flush=True)
    sheet(fs, 'r4_sheet.png')

def r5():
    """第 5、6 輪（第 6 輪清掉舊水滴殘影）：手與杯身採用 r4_1（種子 7343、重畫幅度 .45、controlnet .4），杯口內與水柱用底稿，其餘還原成 r3"""
    old = Image.open(B / 'r3.png').convert('RGB'); sk = sketch2(); a = np.array(Image.open(B / 'r4_1.png').convert('RGB')).astype(float); yy, xx = np.mgrid[:H, :W]
    for x, y in ((676, 491), (647, 546), (651, 597), (673, 649)):              # 指節記號淡化
        dy, dx = np.hypot((xx - x) / 9, (yy - y) / 14), 18; k = np.clip((1.15 - dy) / .2, 0, .75)[..., None]
        a = a * (1 - k) + np.median(a[y - 3:y + 4, x + dx - 4:x + dx + 5].reshape(-1, 3), 0) * k
    band = (xx > 478) & (xx < 640) & (yy > 495) & (yy < 620) & (a[..., 1] - a[..., 0] > 22); lum = a @ [.299, .587, .114]
    k = (np.clip((a[..., 1] - a[..., 0] - 15) / 25, 0, 1) * band)[..., None]; a = a * (1 - k) + np.array((88, 146, 144)) * (lum / 158)[..., None] * k
    new = Image.fromarray(a.clip(0, 255).astype('uint8'))
    def mask(fn, f=1): m = Image.new('L', (W * S, H * S), 0); fn(ImageDraw.Draw(m)); return m.resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(f))
    q = lambda b: [v * S for v in b]
    new.paste(sk, (0, 0), mask(lambda d: (d.ellipse(q([472, 340, 728, 449]), fill=255), d.rectangle(q([578, 287, 622, 420]), fill=255))))
    im = old.copy()
    im.paste(new, (0, 0), mask(lambda d: d.polygon([(x * S, y * S) for x, y in [(572, 288), (628, 288), (632, 322), (755, 345), (765, 470), (846, 520), (846, 600), (820, 680), (775, 716), (700, 716), (505, 716), (440, 420), (445, 345), (548, 334), (548, 300)]], fill=255), 2))
    im.save(B / 'r6.png'); f = im.resize(pn.SAVE, Image.LANCZOS); f.save(OUT / 'fill.png'); compare(f, 'r6_compare.png')

def r7():
    """第 7 輪：只用程式修圖。水面再低一點、杯底弧度加大；手與機器的像素不動"""
    old = Image.open(B / 'r6.png').convert('RGB'); im = old.resize((W * S, H * S), Image.LANCZOS); d = ImageDraw.Draw(im); q = lambda b: [v * S for v in b]
    oy = 394; ry = 54; inner = [CX - 123, oy - ry + 4, CX + 123, oy + ry - 4]; wt = 429       # wt＝水面後緣
    lay = Image.new('RGB', im.size, (214, 208, 201)); l = ImageDraw.Draw(lay)
    l.pieslice(q([CX - 125, oy - ry - 56, CX + 125, oy + ry + 64]), -50, 90, fill=(188, 182, 177))
    l.ellipse(q([CX - 92, wt, CX + 92, wt + 68]), fill=(120, 188, 220), outline=(42, 92, 124), width=4 * S)
    l.arc(q([CX - 40, wt + 6, CX + 40, wt + 22]), 0, 360, fill=(228, 245, 252), width=3 * S)
    e = wt + 12; l.polygon([(x * S, y * S) for x, y in [(CX - 13, 330), (CX + 13, 330), (CX + 13, e), (CX, e + 4), (CX - 13, e)]], fill=(150, 210, 234))
    for sg in (-1, 1): l.line(q([CX + sg * 13, 330, CX + sg * 13, e]), fill=(48, 96, 126), width=4 * S)
    l.rectangle(q([CX - 7, 330, CX - 1, e - 5]), fill=(242, 251, 254))
    m = Image.new('L', im.size, 0); ImageDraw.Draw(m).ellipse(q(inner), fill=255); im.paste(lay, (0, 0), m); d.ellipse(q([CX - 125, oy - ry + 2, CX + 125, oy + ry - 2]), outline=(24, 24, 32), width=4 * S)
    st = ImageDraw.Draw(im); st.rectangle(q([CX - 13, 334, CX + 13, 400]), fill=(150, 210, 234)); st.rectangle(q([CX - 7, 334, CX - 1, 400]), fill=(242, 251, 254))      # 水柱蓋在內緣線前面
    for sg in (-1, 1): st.line(q([CX + sg * 13, 334, CX + sg * 13, 400]), fill=(48, 96, 126), width=4 * S)
    # 杯底：角落上移、弧度加深；露出的地方補接水盤的灰
    ink = (24, 24, 32); by, br, hw = 678, 31, 95.5
    pat = im.copy(); p = ImageDraw.Draw(pat); arc = [(CX - hw * math.cos(t), by + br * math.sin(t)) for t in np.linspace(0, math.pi, 61)]
    p.rectangle(q([490, 660, 600, 720]), fill=old.getpixel((494, 692))); [p.rectangle(q([600, y, 710, y + 1]), fill=old.getpixel((702, min(y, 704)))) for y in range(684, 716)]
    p.polygon([(x * S, y * S) for x, y in [(CX - hw - 1.5, by - 9)] + arc + [(CX + hw + 1.5, by - 9)]], fill=old.getpixel((560, 690)))
    sh = [v for v in arc if v[0] > 669]; p.polygon([(x * S, y * S) for x, y in [(669, by - 8)] + sh + [(CX + hw + 2, by - 8)]], fill=old.getpixel((676, 688)))
    p.line([(x * S, y * S) for x, y in [(CX - hw - 1.5, by - 9)] + arc + [(CX + hw + 1.5, by - 9)]], fill=ink, width=5 * S, joint='curve')
    m = Image.new('L', im.size, 0); ImageDraw.Draw(m).polygon([(x * S, y * S) for x, y in BOTM], fill=255); im.paste(pat, (0, 0), m)
    im = im.resize((W, H), Image.LANCZOS); keep = Image.new('L', (W, H), 0); k = ImageDraw.Draw(keep); k.ellipse([CX - 126, oy - ry + 1, CX + 126, oy + ry - 1], fill=255); k.polygon(BOTM, fill=255)
    o = old.copy(); o.paste(im, (0, 0), keep); o.save(B / 'r7.png'); f = o.resize(pn.SAVE, Image.LANCZOS); f.save(B / 'r7_small.png'); compare(f, 'r7_compare.png')
BOTM = [(498, 677), (580, 677), (586, 692), (612, 693), (640, 688), (668, 685), (700, 688), (698, 700), (692, 707), (660, 711), (600, 712.5), (540, 711), (510, 707), (503, 702)]     # 杯底可改的範圍（避開小指，只含舊杯底）

def sheet(fs, name):
    o = Image.new('RGB', (608 * 2, 368 * ((len(fs) + 1) // 2)), 'white')
    for i, f in enumerate(fs): o.paste(f.resize((608, 368), Image.LANCZOS), (i % 2 * 608, i // 2 * 368))
    o.save(B / name)
if __name__ == '__main__': globals()[sys.argv[1]](*sys.argv[2:])

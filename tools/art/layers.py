# 漫畫特寫格的共用「手與物品」圖層（喝藥、喝自己的飲料、咳嗽、抓頭、打哈欠）
# 做法：本機模型在臉上局部重畫找出自然的手勢 → 照線條描成向量 → 色塊與遮罩同時輸出（喝藥直接描已核准的 drinkh_2.png）
# 用法：py -3.10 tools/art/layers.py vec          輸出喝藥、喝飲料（舊畫布 660×400，不需模型）
#       py -3.10 tools/art/layers.py big cough shuhao   大圖檢查
#       v2   輸出新畫布 660×500 的咳嗽、抓頭、哈欠與總覽；big2 動作:病人 … 大圖檢查
#       gen1、gen2、gen3   重新生成描圖用的參考圖（要先開 ComfyUI）
# 採用的參考圖：咳嗽＝r1 種子 33（denoise .82）、哈欠＝r3 種子 93、抓頭＝r3 種子 71（denoise .62）；*_v 是第一版，*2 是採用的第二版
import sys, pathlib, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import make_manga as mm, make_panels as mpn
B = HERE.parent / 'build' / 'art' / 'layers'; OUT = HERE / 'layers'
B.mkdir(parents=True, exist_ok=True); OUT.mkdir(exist_ok=True)
W, H = 1216, 736; SAVE = (660, 400)
MOUTH = (608, 410)
WALL = (84, 64, 56)
SKIN, SKIN2 = (246, 226, 214), (214, 180, 168)
SLV, SLV2 = (88, 139, 139), (66, 106, 106)
INK = (38, 30, 28)

def face(k, w=100):
    """病人立繪裁臉，嘴巴中心對到 (608,410)；w＝畫面寬相當於立繪幾格（160 座標）"""
    im = Image.open(mm.OUT / f'{k}.png').convert('RGBA'); z = im.width / 160; m = mm.face_meta(k); s = W / w
    x0, y0 = m['mx'] - MOUTH[0] / s, m['my'] - MOUTH[1] / s
    P = 200; bg = Image.new('RGBA', (im.width + 2 * P, im.height + 2 * P), WALL + (255,)); bg.alpha_composite(im, (P, P))
    b = [v * z + P for v in (x0, y0, x0 + w, y0 + H / s)]
    return bg.convert('RGB').resize((W, H), Image.LANCZOS, box=b)

# ---------- 生圖：在一張臉的底稿上用粗略色塊定位，再局部重畫 ----------
STY = 'masterpiece, best quality, amazing quality, anime screencap, anime coloring, cel shading, flat color, clean thin lineart, face close-up, (perfect hands:1.3), five fingers, detailed fingers, fingernails, simple dark brown background'
NEG = 'nsfw, lowres, bad anatomy, bad hands, extra fingers, missing fingers, fused fingers, extra arms, extra hands, deformed, text, watermark, signature, logo, speech bubble, multiple people, blurry, 3d, photorealistic, gradient, glossy, jewelry, ring, bracelet, gloves, nail polish, long nails, claws'
BOY = '1boy, short brown hair, brown eyes, pale skin, plain teal sweater, long sleeves'
G = dict(  # 名稱：(底臉, 提示詞, 負面, 遮罩多邊形)
    cough=('zonghan', 'coughing, (clenched fist in front of mouth:1.4), hand covering own mouth, closed eyes, forearm raised, teal sweater sleeve', 'cup, food, microphone, open hand, waving',
           [(-60, 800), (-60, 420), (250, 330), (430, 290), (760, 290), (800, 600), (640, 800)]),
    yawn=('zonghan', '(yawning:1.4), wide open mouth, sleepy, closed eyes, tears, (one open hand raised beside open mouth:1.3), palm, fingers together, teal sweater sleeve', 'cup, food, microphone, fist, sharp teeth, fangs',
          [(-60, 800), (-60, 420), (240, 330), (420, 250), (790, 270), (800, 600), (640, 800)]),
    scratch=('zonghan', '(scratching own head:1.4), hand on own head, one arm up, fingers bent touching hair, forearm raised at the left side, teal sweater sleeve, troubled', 'cup, two arms up, hat',
             [(-60, 800), (-60, -60), (470, -60), (430, 200), (330, 420), (330, 800)]),
)
def tube(d, pts, w, c):
    for ww, cc in ((w + 10, INK), (w, c)):
        d.line(pts, fill=cc, width=ww, joint='curve')
        for x, y in pts: d.ellipse([x - ww / 2, y - ww / 2, x + ww / 2, y + ww / 2], fill=cc)
def sketch(n):
    im = face(G[n][0]); d = ImageDraw.Draw(im)
    if n == 'cough':
        tube(d, [(-60, 760), (330, 560)], 210, SLV); tube(d, [(440, 500), (560, 440)], 190, SKIN)
        for i in range(4): tube(d, [(520, 380 + i * 46), (640, 375 + i * 46)], 42, SKIN)
        tube(d, [(470, 420), (600, 350)], 46, SKIN)
    if n == 'yawn':
        d.ellipse([540, 350, 676, 500], fill=(130, 50, 50), outline=INK, width=6)
        tube(d, [(-60, 780), (290, 620)], 200, SLV); tube(d, [(380, 570), (450, 520)], 170, SKIN)
        for i in range(4): tube(d, [(440, 470 + i * 44), (590 - abs(i - 1) * 16, 400 + i * 44)], 44, SKIN)
        tube(d, [(380, 520), (440, 390)], 46, SKIN)
    if n == 'scratch':
        tube(d, [(-20, 800), (90, 400)], 190, SLV); tube(d, [(130, 270), (170, 190)], 150, SKIN)
        for i in range(4): tube(d, [(150 + i * 38, 150 + i * 14), (215 + i * 34, 70 + i * 20), (290 + i * 14, 110 + i * 26)], 40, SKIN)
        tube(d, [(200, 230), (290, 230)], 42, SKIN)
    return im
def gmask(n):
    m = Image.new('L', (W, H), 0); ImageDraw.Draw(m).polygon(G[n][3], fill=255); return m.filter(ImageFilter.GaussianBlur(16))
def sheet(fs, path, t=(608, 368), col=3):
    o = Image.new('RGB', (t[0] * col, t[1] * math.ceil(len(fs) / col)), 'white')
    for i, f in enumerate(fs): o.paste((Image.open(f) if not isinstance(f, Image.Image) else f).convert('RGB').resize(t, Image.LANCZOS), ((i % col) * t[0], (i // col) * t[1]))
    o.save(path)
def gen1(n, seeds=(11, 22, 33)):
    """第 1 輪：上列＝粗底稿局部重畫、下列＝純文字生成"""
    _, pos, neg, _ = G[n]; fs = []; sketch(n).save(B / f'r1_{n}_sk.png')
    for s in seeds:
        f = B / f'r1_{n}_i{s}.png'; mm.sample(sketch(n), f'{STY}, {BOY}, {pos}', f'{NEG}, {neg}', s, .82, gmask(n)).save(f); fs.append(f)
    for s in seeds:
        f = B / f'r1_{n}_t{s}.png'; mm.sample(Image.new('RGB', (W, H), (128, 120, 114)), f'{STY}, {BOY}, {pos}, looking at viewer, facing viewer', f'{NEG}, {neg}', s, 1.0).save(f); fs.append(f)
    sheet(fs, B / f'r1_{n}_sheet.png'); print('完成', n, flush=True)

# ---------- 向量描圖：照已核准的圖或生成圖的線條描成平滑曲線，色塊與遮罩同時產生（邊緣乾淨、顏色固定） ----------
SS = 3
NAIL, NAIL2, WHITE, WSH = (240, 206, 186), (222, 180, 162), (247, 247, 245), (206, 209, 214)
R, Gn, Bl, K0 = (255, 0, 0), (0, 255, 0), (0, 0, 255), (0, 0, 0)
def crv(pts, n=14):
    """通過各點的平滑曲線（向心 Catmull-Rom，不會打圈）"""
    P = [np.array(p, float) for p in pts]
    if len(P) < 3: return [tuple(p) for p in P]
    P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]; o = []
    for i in range(1, len(P) - 2):
        a, b, c, d = P[i - 1:i + 3]; t = [0.]
        for u, v in ((a, b), (b, c), (c, d)): t.append(t[-1] + max(np.hypot(*(v - u)), 1e-3) ** .5)
        for x in np.linspace(t[1], t[2], n, endpoint=False):
            f = lambda p, q, s0, s1: (s1 - x) / (s1 - s0) * p + (x - s0) / (s1 - s0) * q
            A, B_, C = f(a, b, t[0], t[1]), f(b, c, t[1], t[2]), f(c, d, t[2], t[3])
            o.append(tuple(f(f(A, B_, t[0], t[2]), f(B_, C, t[1], t[3]), t[1], t[2])))
    return o + [tuple(P[-2])]

class Vec:
    """顏色圖與標籤圖一起畫；tf 把描圖座標換成 1216×736 畫布座標"""
    def __init__(s, tf=lambda x, y: (x, y), k=1., h=H):
        s.tf, s.k, s.h = tf, k, h                                   # k＝線條加粗倍率、h＝畫布高
        s.c = Image.new('RGBA', (W * SS, h * SS), INK + (0,)); s.l = Image.new('RGB', s.c.size, 0)
    def t(s, pts): return [tuple(v * SS for v in s.tf(*p)) for p in pts]
    def fill(s, pts, col, lab, clip=None):
        """clip：只畫在這個標籤的範圍內（陰影不會超出皮膚或袖子）"""
        m = Image.new('L', s.c.size, 0); ImageDraw.Draw(m).polygon(s.t(pts), fill=255)
        if clip is not None:
            m = Image.fromarray((np.array(m) & ((np.array(s.l) == clip).all(2) * 255).astype(np.uint8)))
        s.c.paste(col + (255,), (0, 0), m); s.l.paste(lab, (0, 0), m)
    def ink(s, pts, w=5, taper=(0, 0), col=INK):
        """描邊；taper＝頭尾各收細的比例"""
        p = s.t(pts); d, e = ImageDraw.Draw(s.c), ImageDraw.Draw(s.l)
        L = np.concatenate([[0], np.cumsum([math.dist(a, b) for a, b in zip(p, p[1:])])]); T = max(L[-1], 1)
        for (a, b, l0, l1) in zip(p, p[1:], L, L[1:]):
            n = max(1, int((l1 - l0) / 2))
            for j in range(n + 1):
                x, y = a[0] + (b[0] - a[0]) * j / n, a[1] + (b[1] - a[1]) * j / n; u = (l0 + (l1 - l0) * j / n) / T; q = 1.
                if taper[0]: q = min(q, .25 + .75 * u / taper[0])
                if taper[1]: q = min(q, .25 + .75 * (1 - u) / taper[1])
                r = w * s.k * SS / 2 * q; d.ellipse([x - r, y - r, x + r, y + r], fill=col + (255,)); e.ellipse([x - r, y - r, x + r, y + r], fill=R if col in ((120, 84, 72), (196, 158, 146), (150, 116, 106)) else K0)   # 淡色的皮膚紋路算皮膚，才會跟著換色
    def done(s, size=None):
        size = size or (W, s.h)
        a = np.array(s.c).astype(float); al = a[..., 3:] / 255
        pm = Image.fromarray(np.dstack([a[..., :3] * al, a[..., 3]]).astype(np.uint8), 'RGBA').resize(size, Image.BOX if size == (W, s.h) else Image.LANCZOS)
        p = np.array(pm).astype(float); q = np.maximum(p[..., 3:], 1) / 255
        c = np.where(p[..., 3:] > 0, np.clip(p[..., :3] / q, 0, 255), 0)
        return Image.fromarray(np.dstack([c, p[..., 3]]).astype(np.uint8), 'RGBA'), s.l.resize(size, Image.BOX)

# ---- 握杯的手：描自 drinkh_2.png（座標＝(原圖 − (360,340)) × 3）----
GRIP = 1.4      # 手與袖子的線條加粗倍率（接近臉的輪廓線）
D_IDX_T = crv([(262, 372), (272, 344), (302, 328), (390, 314), (500, 291), (600, 291), (690, 297), (770, 320), (920, 352), (1020, 370), (1085, 428), (1145, 510)])
D_BACK = crv([(1145, 510), (1156, 580), (1148, 670), (1112, 795), (1060, 900), (1005, 980), (955, 1006)])
D_PNK_B = crv([(955, 1006), (885, 982), (790, 960), (700, 947), (500, 920), (375, 888), (308, 852), (282, 826), (280, 800), (312, 774)])
D_PNK_T = crv([(312, 774), (350, 766), (420, 773), (540, 787), (700, 790)])
D_RNG_B = crv([(240, 700), (270, 722), (340, 742), (480, 757), (600, 765), (700, 786), (830, 800), (882, 784)])
D_RNG_E = crv([(252, 603), (228, 622), (222, 655), (240, 700)])
D_MR = crv([(252, 603), (330, 606), (450, 605), (590, 606), (700, 620), (830, 634), (888, 630), (902, 620)])
D_MID_E = crv([(252, 603), (226, 575), (216, 535), (226, 500), (250, 480)])
D_MID_T = crv([(250, 480), (290, 467), (420, 463), (640, 456)])
D_IDX_B = crv([(262, 372), (268, 392), (290, 412), (325, 432), (400, 442), (560, 438), (700, 460), (830, 470), (900, 460), (946, 440)])

def hand_grip(v):
    """前面的手與袖子（杯子先畫好再呼叫）"""
    sl_t = crv([(1090, 440), (1140, 428), (1186, 450), (1215, 520), (1270, 560), (1590, 662), (1970, 806), (2568, 1035)])
    sl_b = crv([(935, 1000), (1040, 1072), (1260, 1140), (1500, 1205)])
    v.fill(sl_t + [(2568, 1300), (1500, 1300)] + sl_b[::-1], SLV, Gn)
    v.fill(crv([(960, 1005), (1040, 975), (1200, 1015), (1330, 1048), (1400, 1045), (1432, 1000), (1425, 950), (1390, 885), (1364, 830), (1378, 817), (1420, 838), (1500, 915), (1560, 1005), (1690, 1190)]) + [(1690, 1300), (900, 1300)], SLV2, Gn, Gn)
    v.ink(sl_t, 5.5); v.ink(sl_b, 5.5)
    v.ink(crv([(1216, 520), (1200, 545), (1192, 580)]), 3.5, (0, .8)); v.ink(crv([(1185, 757), (1205, 772), (1228, 798)]), 3.2, (.2, .9)); v.ink(crv([(1108, 920), (1140, 932), (1175, 955)]), 3.2, (.2, .9))
    skin = D_IDX_T + D_BACK + D_PNK_B[:-1] + D_PNK_T + [(882, 784)] + D_RNG_B[::-1] + D_RNG_E[::-1] + D_MID_E + D_MID_T + D_IDX_B[::-1][-1:]
    # 食指下緣與中指之間露出杯子：食指下緣走到和中指相接的地方
    i = min(range(len(D_IDX_B)), key=lambda j: math.dist(D_IDX_B[j], (640, 456)))
    skin = D_IDX_T + D_BACK + D_PNK_B[1:] + D_PNK_T + D_RNG_B[:next(j for j, p in enumerate(D_RNG_B) if p[0] > 700)][::-1] + D_RNG_E[::-1] + D_MID_E + D_MID_T + D_IDX_B[:i][::-1]
    v.fill(skin, SKIN, R)
    sh = lambda a, b: v.fill(crv(a) + crv(b)[::-1], SKIN2, R, R)
    sh([(420, 446), (560, 419), (700, 436), (810, 458), (880, 440), (925, 424), (952, 432)], [(420, 446), (560, 440), (700, 462), (830, 472), (900, 462), (952, 440)])
    sh([(800, 632), (850, 618), (890, 611), (908, 620)], [(800, 632), (850, 637), (890, 634), (908, 620)])
    sh([(340, 742), (480, 742), (600, 741), (700, 762), (800, 778), (860, 766), (886, 776)], [(340, 748), (480, 760), (600, 770), (700, 790), (830, 804), (886, 786)])
    sh([(470, 918), (600, 912), (740, 922), (865, 938), (905, 926), (945, 952), (1015, 962)], [(470, 925), (700, 955), (885, 990), (955, 1015), (1015, 985)])
    sh([(978, 524), (1010, 514), (1040, 528), (1060, 562)], [(978, 524), (1015, 540), (1060, 562)])
    sh([(972, 692), (995, 684), (1020, 706)], [(972, 692), (995, 708), (1020, 706)])
    for q in ([(708, 326), (710, 345), (706, 368)], [(588, 484), (590, 500), (588, 516)], [(580, 650), (577, 670), (581, 692)], [(640, 838), (634, 868), (642, 896)]): v.ink(crv(q), 3.2, (.5, .5), (196, 158, 146))
    for x0, y0, x1, y1 in ((274, 336, 398, 404), (232, 490, 336, 566), (236, 620, 332, 694), (290, 781, 405, 855)):
        nail(v, x0, y0, x1, y1)
    v.ink(D_IDX_T, 5); v.ink(D_BACK, 5); v.ink(D_PNK_B, 5); v.ink(D_PNK_T, 4, (0, .4)); v.ink(D_IDX_B, 4, (0, .3)); v.ink(D_MID_E, 4); v.ink(D_MID_T, 4)
    v.ink(D_RNG_E, 4); v.ink(D_RNG_B, 4, (0, .3)); v.ink(D_MR, 3.6, (0, .3))
def nail(v, x0, y0, x1, y1, r=.42, flip=False):
    """指甲：指尖那端圓、指根那端略方"""
    cx, cy, a, b = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    p = [(cx + a * np.sign(math.cos(t)) * abs(math.cos(t)) ** .62, cy + b * np.sign(math.sin(t)) * abs(math.sin(t)) ** .62) for t in np.linspace(0, 2 * math.pi, 60)]
    v.fill(p, NAIL, R); v.ink(p, 2, col=(120, 84, 72))

def drink_v():
    v = Vec(lambda x, y: (464 + x / 3, 378 + y / 3 - 0)); body = [(72, 130), (165, 955)] + crv([(165, 955), (430, 970), (700, 956)]) + [(796, 130)]
    v.fill(body, WHITE, Bl)
    v.fill([(60, 140), (800, 140), (800, 166), (60, 166)], WSH, Bl, Bl)
    e = lambda y: (72 + (y - 130) * 93 / 825, 796 - (y - 130) * 96 / 825)
    v.fill([(e(430)[0], 430), (e(430)[1], 436), (e(592)[1], 598), (e(592)[0], 592)], SLV, Bl, Bl)
    v.fill(crv([(262, 700), (330, 752), (480, 778), (640, 790), (720, 800)]) + [(720, 740), (300, 700)], WSH, Bl, Bl)
    v.fill(crv([(300, 850), (380, 910), (450, 950), (500, 975)]) + [(760, 975), (760, 900), (400, 850)], WSH, Bl, Bl)
    v.ink([(72, 130), (165, 955)], 5.5); v.ink(crv([(165, 955), (430, 970), (700, 956)]), 5.5); v.ink([(700, 956), (796, 130)], 5.5)
    x0, y0, x1, y1, q = 30, 55, 836, 142, 30
    rim = [(cx + q * math.cos(t), cy + q * math.sin(t)) for cx, cy, t0 in ((x1 - q, y0 + q, -90), (x1 - q, y1 - q, 0), (x0 + q, y1 - q, 90), (x0 + q, y0 + q, 180)) for t in np.radians(np.linspace(t0, t0 + 90, 12))]
    v.fill(rim, WHITE, Bl); v.ink(rim + rim[:1], 5.5)
    v.k = GRIP; hand_grip(v); return v

def cough_v(v=None, thumb=False):
    """描自 r1_cough_i33.png（局部重畫 denoise .82、種子 33），拿掉多出來的拇指尖、整理手腕的皺褶"""
    v = v or Vec(lambda x, y: (x + 14, y))
    if thumb:       # 虎口朝嘴：拇指收在食指後面，只露出一截指節
        t = crv([(474, 350), (490, 329), (522, 319), (566, 317), (604, 324), (626, 342)]); v.fill(t + [(620, 380), (480, 380)], SKIN, R); v.fill(crv([(500, 336), (550, 330), (600, 334), (622, 344)]) + [(600, 360), (500, 360)], SKIN2, R, R); v.ink(t, 5)
    # 手：四指彎進掌心，看到的是手背與指節
    top = crv([(262, 498), (335, 436), (402, 378), (424, 350), (442, 339), (470, 343), (530, 337), (600, 335), (636, 340), (655, 356), (666, 392), (671, 424), (666, 446)])
    r1 = crv([(666, 446), (675, 464), (668, 492), (654, 512), (638, 522)]); r2 = crv([(638, 522), (634, 544), (612, 572), (588, 588), (562, 594)])
    r3 = crv([(562, 594), (552, 612), (520, 634), (496, 646), (478, 643), (462, 634)]); r4 = crv([(462, 634), (446, 640), (430, 648), (400, 640)])
    v.fill(top + r1 + r2 + r3 + r4 + [(300, 560)], SKIN, R)
    sh = lambda a, b: v.fill(crv(a) + crv(b)[::-1], SKIN2, R, R)
    sh([(656, 360), (658, 395), (652, 418), (641, 424)], [(656, 360), (672, 400), (675, 445), (641, 424)])
    sh([(634, 512), (622, 545), (596, 566), (575, 570), (548, 562)], [(642, 516), (622, 560), (590, 590), (566, 600), (548, 562)])
    sh([(556, 594), (545, 612), (520, 626), (500, 627), (480, 612)], [(558, 606), (524, 640), (496, 652), (470, 640), (466, 620)])
    sh([(404, 594), (420, 590), (436, 597)], [(404, 594), (420, 660), (462, 640)])
    for a in ([(480, 351), (500, 354), (516, 368), (522, 375)], [(466, 400), (480, 400), (494, 414), (502, 428)], [(450, 468), (460, 466), (474, 486), (482, 502)], [(420, 556), (427, 556), (434, 574), (441, 588)]):
        v.fill(crv(a) + [(a[0][0] + 6, a[0][1] + 10)], SKIN2, R, R)
    # 每根手指下緣一條陰影（和喝藥圖的手一樣），拳頭才有厚度，也不會和臉混在一起
    sh([(530, 372), (605, 392), (648, 408), (668, 424)], [(530, 377), (605, 405), (645, 428), (666, 448)]); sh([(520, 433), (600, 466), (634, 492), (650, 498)], [(520, 437), (600, 482), (630, 506), (640, 526)])
    sh([(495, 517), (540, 552), (560, 578), (566, 592)], [(495, 521), (538, 562), (554, 584), (558, 600)]); sh([(520, 608), (505, 621), (484, 612), (462, 603), (470, 640)], [(552, 610), (520, 636), (496, 648), (478, 645), (460, 634)])
    for q, w in (([(482, 353), (518, 374), (560, 386), (605, 403), (645, 426), (666, 446)], 4.4), ([(470, 405), (500, 429), (550, 449), (600, 480), (630, 504), (638, 522)], 4.4), ([(453, 476), (478, 505), (510, 533), (540, 562), (557, 584), (558, 598)], 4.4)):
        v.ink(crv(q), w, (.25, 0))
    v.ink(crv([(428, 570), (440, 590), (462, 601), (490, 606)]), 4, (.3, .5)); v.ink(crv([(443, 594), (446, 614), (462, 634)]), 3.6, (.3, 0))
    v.ink(crv([(376, 427), (396, 411), (410, 406), (425, 415)]), 3.2, (.4, .4), (150, 116, 106))
    v.ink(top, 5.5); v.ink(r1 + r2 + r3 + r4, 5.5)
    # 袖口與袖子
    c_top = crv([(-80, 640), (-30, 612), (15, 594), (50, 588), (86, 592), (120, 570), (160, 546), (196, 505), (220, 484), (242, 480), (270, 490), (300, 506), (350, 550), (400, 598), (450, 654), (480, 694), (484, 714), (470, 736), (440, 760)])
    v.fill(c_top + [(440, 900), (-80, 900)], SLV, Gn)
    v.fill(crv([(72, 616), (110, 636), (150, 680), (185, 745)]) + [(120, 745), (88, 700), (74, 660)], SLV2, Gn, Gn)
    v.fill(crv([(424, 618), (420, 640), (395, 660), (350, 690), (320, 750)]) + [(500, 760), (500, 690)], SLV2, Gn, Gn)
    v.ink(c_top, 5.5)
    for q in ([(252, 500), (230, 516), (200, 545), (160, 570), (125, 598)], [(308, 530), (290, 536), (245, 575), (205, 602), (172, 626)], [(357, 577), (330, 606), (290, 638), (246, 675)], [(412, 633), (400, 652), (350, 686), (325, 715), (306, 732)], [(454, 674), (450, 696), (425, 718), (396, 738)]): v.ink(crv(q), 3.8, (.25, .25))
    v.ink(crv([(113, 612), (165, 640), (210, 673), (250, 706), (292, 740)]), 3.8, (.2, 0)); v.ink(crv([(71, 610), (76, 660), (95, 705), (125, 740)]), 4.4, (.3, 0))
    return v

TEA, TEA2, PEARL = (203, 154, 108), (178, 126, 84), (62, 40, 36)
def own_v():
    """左側伸入的同一隻手（握杯的手左右翻轉），杯子換成沒有蓋子和吸管的透明珍珠奶茶"""
    v = Vec(); cx = 608; y0, y1 = 414, 716; rx0, rx1, ry = 150, 116, 19
    ex = lambda y, k=0: rx0 + (rx1 - rx0) * (y - y0) / (y1 - y0) - k
    ell = lambda y, rx, r, a, b, n=60: [(cx + rx * math.cos(t), y + r * math.sin(t)) for t in np.radians(np.linspace(a, b, n))]
    side = lambda k, a, b: [(cx - ex(a, k), a)] + ell(b, ex(b, k), 12, 180, 0) + [(cx + ex(a, k), a)]
    v.fill(side(0, y0, y1), (238, 226, 210), Bl)                       # 透明杯壁
    v.fill(side(9, y0 + 14, y1 - 1), TEA, Bl)                          # 奶茶
    v.fill([(cx + ex(y0, 9) - 34, y0), (cx + ex(y0, 9), y0), (cx + ex(y1, 9), y1 + 2), (cx + ex(y1, 9) - 28, y1 + 6)], TEA2, Bl, Bl)
    r = 17                                                             # 珍珠沉底：三排，錯開
    for j, (y, n, sh) in enumerate(((y1 - 48, 5, 4), (y1 - 25, 6, 0), (y1 - 10, 5, -3))):
        for i in range(n):
            x = cx + (i - (n - 1) / 2) * 36 + sh; yy = y + 5 * (1 - ((x - cx) / 100) ** 2)
            c = [(x + r * math.cos(t), yy + r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 40)]; v.fill(c, PEARL, Bl); v.ink(c, 2.4)
            v.fill([(x - 6 + 5 * math.cos(t), yy - 7 + 3.5 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 24)], (164, 126, 112), Bl)
    v.fill([(cx + ex(470) - 26, 470), (cx + ex(470) - 16, 470), (cx + ex(640) - 16, 640), (cx + ex(640) - 26, 640)], (250, 236, 218), Bl)
    v.ink(side(0, y0, y1), 5.5)
    rim = ell(y0, rx0 + 6, ry + 4, 0, 360, 90); v.fill(rim, (246, 241, 232), Bl); v.ink(rim, 5.5)
    v.fill(ell(y0 + 1, rx0 - 8, ry - 6, 0, 360, 90), (150, 98, 60), Bl); v.fill(ell(y0 + 5, rx0 - 22, ry - 11, 0, 360, 90), (190, 138, 94), Bl); v.ink(ell(y0 + 1, rx0 - 8, ry - 6, 0, 360, 90), 2.6)
    v.tf = lambda x, y: (1216 - (464 + x / 3), 350 + y / 3); v.k = GRIP; hand_grip(v); return v

def nailr(v, cx, cy, ln, wd, ang):
    """斜的指甲：中心、長、寬、指尖方向（度，0＝向右、負＝向上）"""
    c, q = math.cos(math.radians(ang)), math.sin(math.radians(ang)); p = []
    for t in np.linspace(0, 2 * math.pi, 60):
        e = .62 if math.cos(t) < 0 else .8                     # 指根那端略方、指尖略圓
        x, y = ln / 2 * np.sign(math.cos(t)) * abs(math.cos(t)) ** e, wd / 2 * np.sign(math.sin(t)) * abs(math.sin(t)) ** .7
        p.append((cx + x * c - y * q, cy + x * q + y * c))
    v.fill(p, NAIL, R); v.ink(p, 2.2, col=(120, 84, 72))
def rot(pts, c, deg, near=70):
    """手指繞指根轉一點（離指根越近轉越少，手背不會斷開）"""
    o = []
    for x, y in pts:
        u = min(1, math.hypot(x - c[0], y - c[1]) / near); t = math.radians(deg) * u * u * (3 - 2 * u); dx, dy = x - c[0], y - c[1]
        o.append((c[0] + dx * math.cos(t) - dy * math.sin(t), c[1] + dx * math.sin(t) + dy * math.cos(t)))
    return o
def yawn_v(tf=None, sleeve=True):
    """描自 r1_yawn_i22.png（種子 22）：手背朝外、指尖朝右上，只遮住嘴巴左下"""
    v = Vec(tf or (lambda x, y: ((x - 640) * .92 + 638, (y - 480) * .92 + 488)))
    F4 = lambda p: rot(p, (402, 578), -7); F5 = lambda p: rot(p, (430, 640), -15)     # 無名指、小指往上併攏，像真的掩嘴
    th = crv([(165, 580), (190, 545), (212, 525), (220, 500), (226, 475), (235, 457), (248, 452), (262, 461), (271, 480), (270, 505), (256, 537)])
    v.fill(th + [(240, 600), (165, 600)], SKIN, R)
    v.fill(crv([(222, 505), (228, 506), (222, 520), (210, 530)]) + [(212, 520)], SKIN2, R, R); v.fill(crv([(195, 565), (225, 552), (258, 532)]) + [(258, 575), (195, 575)], SKIN2, R, R)
    nailr(v, 249, 470, 27, 15, -86); v.ink(th, 5.2)
    idx = crv([(205, 575), (265, 532), (300, 503), (345, 457), (400, 402), (433, 360), (447, 333), (461, 320), (474, 320), (482, 333), (477, 352)])
    mid = crv([(477, 352), (498, 320), (511, 303), (526, 297), (540, 306), (542, 326), (530, 360), (505, 400), (478, 432), (460, 449)])
    rng = crv([(460, 449), (500, 419), (532, 394), (557, 370), (575, 360), (591, 364), (597, 381), (587, 408), (550, 452), (500, 500), (447, 537), (420, 553), (402, 561)])
    fth = crv([(402, 561)] + F4([(455, 544), (500, 526), (550, 505), (600, 483), (622, 477), (637, 484), (637, 501), (615, 526), (570, 551), (520, 577), (470, 600)]) + [(441, 616)])
    pnk = crv([(441, 616)] + F5([(485, 611), (530, 600), (570, 588), (597, 581), (610, 588), (609, 603), (590, 621), (550, 639), (500, 653)]) + [(455, 661), (435, 675), (418, 694)])
    v.fill(idx + mid + rng + fth + pnk + [(330, 700), (205, 600)], SKIN, R)
    sh = lambda p, q: v.fill(crv(p) + crv(q)[::-1], SKIN2, R, R)
    sh([(322, 526), (345, 516), (380, 498), (420, 470)], [(322, 528), (350, 526), (385, 502), (420, 474)])
    sh([(378, 553), (400, 551), (430, 540), (450, 530)], [(378, 554), (398, 565), (430, 552), (455, 536)])
    sh([(423, 606), (445, 603), (480, 586)], [(423, 607), (440, 620), (480, 596)])
    sh([(595, 372), (590, 392), (560, 430), (505, 482)], [(600, 380), (590, 412), (555, 455), (505, 498)])
    sh(F4([(638, 490), (622, 512), (575, 538)]), F4([(640, 502), (618, 530), (575, 552)])); sh(F5([(610, 594), (590, 610), (520, 636)]) + [(455, 650), (430, 652), (424, 668), (412, 680)], F5([(612, 602), (590, 625), (520, 652)]) + [(455, 670), (435, 680), (420, 700), (412, 690)])
    sh([(538, 312), (530, 345), (505, 385), (470, 425)], [(545, 324), (533, 362), (507, 402), (470, 442)])
    sh([(265, 548), (276, 535), (291, 531)], [(265, 548), (280, 543), (291, 531)])
    for a in ((459, 337, 27, 16, -62), (521, 317, 29, 18, -58), (574, 380, 30, 19, -45), (*F4([(617, 492)])[0], 30, 17, -33), (*F5([(590, 595)])[0], 27, 15, -31)): nailr(v, *a)
    for q in ([(492, 372), (500, 376), (506, 383)], [(520, 432), (527, 438), (531, 446)], F4([(541, 519), (547, 526), (549, 533)]), F5([(538, 607), (543, 614), (544, 621)])): v.ink(crv(q), 3, (.5, .5), (196, 158, 146))
    v.ink(idx, 5.2); v.ink(mid, 5); v.ink(rng, 5); v.ink(fth, 5); v.ink(pnk, 5)
    v.ink(crv([(295, 518), (340, 487), (380, 448), (424, 407), (455, 375), (477, 352)]), 3.8, (.4, 0)); v.ink(crv([(322, 526), (350, 524), (400, 489), (460, 449)]), 4.2, (.3, 0))
    v.ink(crv([(383, 556), (393, 561), (402, 561)]), 4, (.5, 0)); v.ink(crv([(423, 607), (431, 615), (441, 616)]), 4, (.5, 0))
    if not sleeve: return v
    # 袖口與袖子
    c = crv([(-140, 760), (-60, 735), (0, 708), (30, 676), (60, 659), (86, 653), (110, 615), (132, 583), (155, 570), (200, 567), (250, 577), (300, 597), (350, 628), (400, 670), (428, 704), (436, 725), (430, 745), (410, 775)])
    v.fill(c + [(410, 900), (-140, 900)], SLV, Gn)
    v.fill(crv([(412, 684), (408, 700), (380, 725), (350, 760)]) + [(460, 780), (460, 700)], SLV2, Gn, Gn); v.fill(crv([(84, 657), (70, 690), (30, 712), (-20, 730), (-80, 765)]) + [(60, 765), (110, 712)], SLV2, Gn, Gn)
    v.ink(c, 5.5); v.ink(crv([(86, 653), (72, 684), (48, 705), (10, 716), (-10, 730)]), 4.6, (0, .3))
    for q in ([(154, 576), (128, 608), (104, 640), (84, 664)], [(190, 576), (160, 612), (125, 660), (94, 700)], [(239, 583), (205, 622), (170, 668), (138, 711)], [(287, 607), (250, 646), (215, 692), (186, 729)], [(336, 633), (300, 672), (270, 706), (240, 745)], [(380, 671), (350, 706), (320, 740), (300, 765)]): v.ink(crv(q), 3.8, (.25, .25))
    v.ink(crv([(82, 708), (115, 712), (150, 724), (190, 742), (230, 765)]), 3.6, (.25, 0))
    return v
def sk_scratch2(k='shuhao'):
    """抓頭的第 2 輪底稿：打哈欠的手（已描好的線）把手指往頭這側彎，放到頭側；手臂從左下往上"""
    def tf(x, y, sc=.8, tilt=-20, bend=54, at=(86, 312), jt=(24, -168)):
        x, y = (x - 330) * sc, (y - 640) * sc; t = math.radians(tilt); x, y = x * math.cos(t) - y * math.sin(t), x * math.sin(t) + y * math.cos(t)
        e, n = (.19, -.982), (.982, .19); dx, dy = x - jt[0], y - jt[1]; al, q = dx * e[0] + dy * e[1], dx * n[0] + dy * n[1]     # 沿手指、橫跨手指的距離
        t = math.radians(bend - .12 * q) * max(0, min(1, (al + 25) / 90)); u, w = al * e[0], al * e[1]                             # 每根手指各自繞自己的關節彎
        return at[0] + jt[0] + q * n[0] + u * math.cos(t) - w * math.sin(t), at[1] + jt[1] + q * n[1] + u * math.sin(t) + w * math.cos(t)
    f = face(k); d = ImageDraw.Draw(f); tube(d, [(-30, 800), (50, 410)], 190, SLV); tube(d, [(0, 330), (140, 360)], 60, SLV)
    f = f.convert('RGBA'); f.alpha_composite(yawn_v(tf, False).done()[0]); return f.convert('RGB')
def gen2(seeds=(41, 52, 63), dns=(.6,)):
    m = Image.new('L', (W, H), 0); ImageDraw.Draw(m).polygon([(-60, 800), (-60, -60), (420, -60), (440, 190), (330, 420), (300, 800)], fill=255); m = m.filter(ImageFilter.GaussianBlur(14)); i = sk_scratch2(); i.save(B / 'r2_scratch_sk.png'); fs = []
    for dn in dns:
        for sd in seeds:
            f = B / f'r2_scratch_{int(dn * 100)}_{sd}.png'
            mm.sample(i, f'{STY}, 1boy, short black hair, plain teal sweater, long sleeves, (back of hand in front of hair:1.3), (fingers curled scratching side of head:1.4), hand in foreground, forearm raised, ribbed cuff', f'{NEG}, cup, hair over hand, hidden fingers', sd, dn, m).save(f); fs.append(f)
    sheet(fs, B / 'r2_scratch_sheet.png'); print('完成 r2 scratch', flush=True)
def scratch_v():
    """描自 r2_scratch_60_41.png（種子 41、denoise .6）：手背朝外、四指彎著抓頭側，拇指在手後面看不到；拿掉多畫的一條指縫"""
    v = Vec(lambda x, y: (x - 30, y - 45))
    # 袖子：前臂從左下往上，先畫袖身再蓋上袖口
    arm = crv([(150, 470), (186, 486), (196, 530), (184, 600), (160, 690), (140, 800)])
    v.fill(arm + [(-60, 800), (-60, 440)], SLV, Gn)
    v.fill(crv([(168, 492), (166, 560), (142, 640), (96, 720), (70, 800)]) + [(200, 800), (240, 500)], SLV2, Gn, Gn)
    v.fill(crv([(20, 480), (70, 492), (120, 488), (170, 474)]) + crv([(180, 486), (120, 512), (60, 510), (20, 480)]), SLV2, Gn, Gn)
    v.ink(arm, 5.5); v.ink(crv([(168, 560), (140, 575), (104, 580)]), 3.8, (0, .8)); v.ink(crv([(178, 622), (150, 640), (120, 646)]), 3.6, (0, .8)); v.ink(crv([(60, 520), (64, 560), (56, 610)]), 3.6, (.2, .7))
    # 手
    i1 = crv([(-70, 300), (-30, 262), (0, 240), (22, 221), (38, 192), (54, 152), (66, 126), (80, 117), (115, 111), (150, 103), (165, 98), (197, 95), (222, 86), (238, 81), (249, 88), (251, 99), (243, 107)])
    i2 = crv([(243, 107), (258, 101), (270, 104), (274, 115), (268, 126), (257, 132)])
    i3 = crv([(257, 132), (270, 124), (283, 123), (293, 133), (294, 146), (284, 160), (262, 172)])
    i4 = crv([(262, 172), (262, 190), (250, 212), (232, 235), (210, 262), (194, 282), (175, 297), (172, 315), (170, 360)])
    v.fill(i1 + i2 + i3 + i4 + [(170, 400), (-70, 400)], SKIN, R)
    sh = lambda p, q: v.fill(crv(p) + crv(q)[::-1], SKIN2, R, R)
    sh([(262, 180), (246, 206), (206, 256), (176, 284), (158, 304), (150, 330), (148, 365)], [(268, 186), (252, 216), (210, 268), (180, 300), (178, 312), (176, 330), (176, 365)])
    sh([(292, 140), (280, 154), (262, 164)], [(298, 146), (284, 164), (262, 176)])
    sh([(243, 100), (215, 108), (185, 111), (150, 119), (134, 124)], [(243, 109), (215, 116), (185, 119), (155, 127), (134, 131)])
    sh([(257, 126), (232, 128), (210, 138), (188, 143)], [(257, 134), (232, 136), (210, 146), (188, 151)])
    sh([(236, 164), (214, 192), (196, 218), (180, 238), (158, 260)], [(240, 170), (216, 201), (200, 226), (182, 247), (158, 266)])
    for a, b in (([(52, 279), (54, 266), (68, 255)], [(52, 279), (62, 272), (68, 255)]), ([(106, 292), (110, 279), (125, 272)], [(106, 292), (117, 287), (125, 272)])): sh(a, b)
    nailr(v, 233, 94, 26, 12, -20); nailr(v, 256, 114, 25, 14, -16); nailr(v, 277, 138, 27, 17, -24); nailr(v, 248, 181, 27, 16, -60)
    for q in ([(76, 134), (84, 126), (94, 123)], [(196, 158), (206, 156), (214, 160)], [(196, 243), (203, 246), (206, 253)]): v.ink(crv(q), 3, (.5, .5), (196, 158, 146))
    v.ink(i1, 5.2); v.ink(i2, 5); v.ink(i3, 5); v.ink(i4, 5.2)
    v.ink(crv([(47, 230), (62, 225), (72, 218), (100, 174), (132, 131), (155, 126), (187, 117), (215, 114), (243, 107)]), 4.6, (.2, 0))
    v.ink(crv([(98, 236), (114, 233), (126, 227), (160, 186), (187, 149), (210, 144), (232, 134), (257, 132)]), 4.6, (.2, 0))
    v.ink(crv([(146, 270), (158, 267), (176, 251), (191, 230), (201, 222), (222, 194), (240, 169), (248, 167), (262, 172)]), 4.6, (.2, 0))
    # 袖口（羅紋）
    cuff = crv([(-70, 312), (0, 326), (50, 340), (110, 349), (160, 354), (180, 362), (184, 380), (178, 412), (170, 450), (162, 478), (148, 490), (100, 494), (40, 488), (-70, 466)])
    v.fill(cuff, SLV, Gn); v.fill(crv([(160, 356), (164, 390), (150, 440), (136, 494)]) + [(170, 500), (200, 370)], SLV2, Gn, Gn)
    v.ink(cuff, 5.5)
    for q in ([(56, 352), (46, 385), (40, 430), (38, 472)], [(98, 358), (90, 395), (84, 440), (80, 478)], [(138, 362), (134, 395), (126, 440), (118, 478)]): v.ink(crv(q), 3.8, (.25, .25))
    return v
VEC = dict(scratch=scratch_v, drink=drink_v, own=own_v, cough=cough_v, yawn=yawn_v)

# ---------- 換色與疊圖（遊戲裡也用同樣的算法：依遮罩把基準色乘成目標色） ----------
def recolor(img, mask, skin=None, slv=None):
    a = np.array(img).astype(float); m = np.array(mask).astype(float) / 255; c = a[..., :3]
    for i, (base, to) in enumerate(((SKIN, skin), (SLV, slv))):
        if to is None: continue
        w = m[..., i:i + 1]; c = c * (1 - w) + np.clip(c * np.array(to, float) / np.array(base, float), 0, 255) * w
    return Image.fromarray(np.dstack([c, a[..., 3]]).astype(np.uint8), 'RGBA')
WHO = dict(xiaoqing=((249, 229, 213), (76, 145, 147)), zhihao=((172, 184, 112), (150, 105, 85)), jiahao=((165, 192, 100), (232, 139, 76)), wenbin=((248, 221, 195), (124, 128, 97)), shuhao=((251, 212, 188), (53, 64, 92)))   # 膚色、衣服色（取自立繪）
def _med(k, box):
    a = np.array(face(k).crop(box)).reshape(-1, 3); q, c = np.unique(a // 6, axis=0, return_counts=True); t = q[c.argmax()]
    return tuple(int(x) for x in np.median(a[(a // 6 == t).all(1)], 0))
def mouth(f, k):
    """檢查用：在臉上畫一張打哈欠的嘴（正式的嘴由表情圖負責）"""
    d = ImageDraw.Draw(f); d.ellipse([548, 345, 668, 497], fill=(122, 52, 52), outline=INK, width=6); d.chord([560, 410, 656, 510], 190, 350, fill=(214, 122, 112)); d.ellipse([566, 418, 650, 488], fill=(214, 122, 112)); return f
def put(n, k):
    im = Image.open(OUT / f'{n}.png'); m = Image.open(OUT / f'{n}_mask.png'); f = (mouth(face(k), k) if n == 'yawn' else face(k)).resize(SAVE, Image.LANCZOS).convert('RGBA')
    f.alpha_composite(recolor(im, m, *WHO[k])); return f.convert('RGB')
def out(n):
    v = VEC[n](); im, m = v.done(SAVE); im.save(OUT / f'{n}.png'); m.save(OUT / f'{n}_mask.png'); return v
def overview(path=None):
    ns = [n for n in ('drink', 'own', 'cough', 'scratch', 'yawn') if (OUT / f'{n}.png').exists()]
    sheet([put(n, k) for n in ns for k in WHO], path or B / 'overview.png', (440, 267), 5)

# ---------- 第二版（咳嗽、抓頭、哈欠）：畫布往上補 100 列＝660×500（1216×921），嘴的中心在 (608,595) ----------
TH, TSAVE, DY = 921, (660, 500), 185
def tall(k, exp=None):
    """高畫布的臉：上面 185 px 取自立繪，下面用臉部組的表情圖（沒有就用立繪）"""
    im = Image.open(mm.OUT / f'{k}.png').convert('RGBA'); z = im.width / 160; m = mm.face_meta(k); s = W / 100; P = 200
    x0, y0 = m['mx'] - MOUTH[0] / s, m['my'] - (MOUTH[1] + DY) / s
    bg = Image.new('RGBA', (im.width + 2 * P, im.height + 2 * P), WALL + (255,)); bg.alpha_composite(im, (P, P))
    f = bg.convert('RGB').resize((W, TH), Image.LANCZOS, box=[v * z + P for v in (x0, y0, x0 + 100, y0 + TH / s)]); q = HERE / 'faces' / f'{k}_{exp}.png'
    if exp and q.exists():
        g = Image.open(q)
        if g.size == TSAVE: f = g.convert('RGB').resize((W, TH), Image.LANCZOS)      # 臉部組已換成新畫布
        else: f.paste(g.convert('RGB').resize((W, H), Image.LANCZOS), (0, DY))
    return f
EXP = dict(cough='yawn', scratch='glance', yawn='yawn')
def sk3(n):
    f = tall('shuhao', dict(cough='yawn', yawn='yawn').get(n)); d = ImageDraw.Draw(f)
    if n == 'cough':
        v = cough_v().done()[0]; f = f.convert('RGBA'); v = v.resize((int(W * 1.12), int(H * 1.12)), Image.LANCZOS); o = Image.new('RGBA', f.size, (0, 0, 0, 0)); o.paste(v, (-12, 137)); f = f.convert('RGB'); d = ImageDraw.Draw(f)
        tube(d, [(560, 545), (650, 535)], 56, SKIN); f = f.convert('RGBA'); f.alpha_composite(o); f = f.convert('RGB')
    if n == 'yawn':
        tube(d, [(200, 960), (320, 865)], 180, SLV); tube(d, [(415, 760), (432, 655)], 48, SKIN); tube(d, [(385, 820), (450, 765)], 160, SKIN)
        for (a, b), (x, y) in zip(((445, 680), (478, 712), (505, 750), (520, 795)), ((552, 580), (596, 605), (620, 645), (616, 695))): tube(d, [(a, b), (x, y)], 50, SKIN)
    if n == 'scratch':
        tube(d, [(-80, 470), (30, 290)], 170, SLV); tube(d, [(60, 230), (110, 170)], 130, SKIN); tube(d, [(60, 150), (70, 80)], 40, SKIN)
        for (a, b) in ((82, 89), (114, 116), (146, 144), (178, 171)): tube(d, [(a, b), (a + 39, b - 46), (a + 90, b - 28)], 42, SKIN)
    return f
P3 = dict(cough=('coughing, (fist held to mouth:1.4), clenched right hand covering own mouth, thumb on top of fist, closed eyes, forearm raised, teal sweater sleeve, ribbed cuff', [(-60, 1000), (-60, 700), (280, 540), (470, 470), (800, 470), (800, 760), (640, 1000)]),
          yawn=('yawning, wide open mouth, closed eyes, (hand covering half of open mouth:1.3), back of hand, (short plump fingers:1.3), fingers together, thumb, teal sweater sleeve, ribbed cuff', [(-60, 1000), (-60, 760), (330, 600), (500, 500), (720, 530), (720, 780), (600, 1000)]),
          scratch=('troubled, (scratching own head:1.4), hand on top side of head, (fingers bent digging into hair:1.4), back of hand, elbow raised, forearm coming from the left, teal sweater sleeve, ribbed cuff', [(-60, 640), (-60, -60), (330, -60), (330, 200), (230, 330), (160, 640)]))
def gen3(n, seeds=(71, 82, 93), dn=.62):
    g = 920; i = sk3(n); i.save(B / f'r3_{n}_sk.png'); i = i.crop((0, 0, W, g)); m = Image.new('L', (W, g), 0); ImageDraw.Draw(m).polygon(P3[n][1], fill=255); m = m.filter(ImageFilter.GaussianBlur(14)); fs = [B / f'r3_{n}_sk.png']
    for sd in seeds:
        f = B / f'r3_{n}_{sd}.png'; mm.sample(i, f'{STY}, 1boy, short black hair, pale skin, plain teal sweater, long sleeves, {P3[n][0]}', f'{NEG}, cup, two hands, thin fingers, slender fingers', sd, dn, m).save(f); fs.append(f)
    sheet(fs, B / f'r3_{n}_sheet.png', (760, 575), 2); print('完成 r3', n, flush=True)

BOLD = 1.3
LINE = (255, 246, 226)
def burst(v, *qs, w=11):
    """漫畫動作線：米白色加深色邊，在牆面、頭髮、鬍子上都看得到；不進遮罩"""
    k, v.k = v.k, 1
    for q in qs: v.ink(crv(q), w + 9, (.15, .75))
    for q in qs: v.ink(crv(q), w, (.15, .75), LINE)
    v.k = k
def cough2():
    v = cough_v(Vec(lambda x, y: ((x + 14) * 1.14 - 2, y * 1.14 + 136), BOLD, TH)); v.tf = lambda x, y: (x, y)
    burst(v, [(1000, 556), (1052, 526), (1100, 492)], [(1016, 622), (1074, 618), (1140, 608)], [(1000, 686), (1048, 706), (1098, 722)], w=14)     # 咳嗽線：在臉的右側背景上
    return v
YX, YY, YB = 6, -16, 1.8      # 位置、線條加粗倍率
def yawn2():
    """描自 r3_yawn_93.png（種子 93、denoise .62）：四指併攏、短而圓，斜斜遮住嘴的左下半"""
    v = Vec(lambda x, y: (x + YX, y + YY), YB, TH); sh = lambda p, q: v.fill(crv(p) + crv(q)[::-1], SKIN2, R, R)
    sl = crv([(-60, 985), (40, 940), (110, 914), (180, 866), (222, 826), (262, 780), (296, 757), (335, 760), (400, 850), (438, 888), (449, 912), (446, 960)])
    v.fill(sl + [(446, 1100), (-60, 1100)], SLV, Gn); v.fill(crv([(436, 890), (400, 912), (330, 930), (300, 980)]) + [(470, 1000), (470, 900)], SLV2, Gn, Gn); v.fill(crv([(178, 872), (190, 890), (170, 920), (120, 960)]) + [(60, 960), (110, 918)], SLV2, Gn, Gn)
    v.ink(sl, 5)
    for q in ([(296, 776), (262, 792), (226, 834), (192, 874), (176, 900)], [(300, 826), (276, 842), (244, 880), (214, 918)], [(312, 868), (292, 886), (268, 914), (258, 930)]): v.ink(crv(q), 3.4, (.25, .3))
    th = crv([(384, 716), (399, 686), (407, 655), (412, 633), (422, 621), (435, 620), (447, 629), (452, 645)]); v.fill(th + [(440, 720)], SKIN, R); sh([(440, 632), (430, 665), (405, 700)], [(456, 640), (446, 680), (412, 712)]); v.ink(th, 4.6)
    top = crv([(303, 787), (340, 757), (386, 713), (402, 700), (421, 674), (438, 648), (452, 635), (490, 602), (522, 574), (543, 556), (559, 549), (573, 554), (582, 567), (578, 583)])
    mid = crv([(578, 583), (589, 575), (603, 576), (616, 586), (621, 601), (616, 615)]); rin = crv([(616, 615), (628, 613), (640, 622), (645, 640), (641, 657), (633, 671)])
    pin = crv([(633, 671), (639, 688), (633, 711), (616, 735), (600, 751), (562, 789), (540, 807), (502, 829), (478, 846), (455, 870), (424, 898), (400, 914)])
    bk = crv([(400, 914), (360, 901), (332, 882), (313, 858), (305, 828), (302, 806), (303, 787)])
    v.fill(top + mid + rin + pin + bk, SKIN, R)
    sh([(628, 700), (604, 728), (555, 775), (500, 812), (466, 838), (430, 872), (396, 896)], [(642, 704), (606, 750), (560, 796), (500, 836), (470, 860), (430, 900), (396, 920)])
    sh([(576, 572), (545, 600), (508, 632), (470, 662), (446, 692), (428, 700)], [(582, 583), (547, 614), (511, 646), (476, 675), (454, 701), (430, 711)])
    sh([(616, 603), (588, 630), (550, 662), (515, 692), (486, 718), (460, 727)], [(622, 614), (592, 643), (554, 675), (521, 704), (491, 731), (464, 738)])
    sh([(611, 664), (578, 694), (548, 723), (512, 746), (484, 753)], [(614, 670), (582, 707), (552, 738), (516, 762), (488, 767)])
    sh([(392, 733), (400, 722), (417, 719)], [(392, 733), (406, 729), (417, 719)]); sh([(422, 774), (430, 762), (443, 758)], [(422, 774), (434, 769), (443, 758)])
    nailr(v, 558, 570, 28, 22, -44); nailr(v, 598, 596, 28, 22, -46); nailr(v, 623, 635, 27, 21, -50); nailr(v, 617, 688, 26, 20, -52)
    for q in ([(505, 598), (513, 606), (516, 616)], [(536, 634), (543, 641), (546, 651)], [(565, 676), (572, 684), (574, 692)], [(566, 734), (573, 741), (574, 750)]): v.ink(crv(q), 2.6, (.5, .5), (196, 158, 146))
    v.ink(top, 4.8); v.ink(mid, 4.6); v.ink(rin, 4.6); v.ink(pin, 4.8); v.ink(bk, 4.8)
    v.ink(crv([(430, 709), (453, 698), (475, 672), (510, 643), (545, 612), (578, 583)]), 3.8, (.2, 0)); v.ink(crv([(466, 736), (490, 728), (520, 701), (553, 672), (590, 640), (616, 615)]), 3.8, (.2, 0))
    v.ink(crv([(490, 764), (515, 759), (550, 736), (581, 705), (598, 682), (611, 669), (622, 666), (633, 671)]), 3.8, (.2, 0))
    return v
def scratch2():
    """描自 r3_scratch_71.png（種子 71、denoise .62）；第三輪：手移到頭的側上方，四指彎曲、指腹貼著頭（完整輪廓、不透明），手臂有手肘（彎角在畫面左緣）並接到左下的肩膀"""
    U = W / 660; v = Vec(None, 1.6, TH); sh = lambda p, q: v.fill(crv(p) + crv(q)[::-1], SKIN2, R, R)
    hand = lambda x, y: ((114 + .345 * (x - 250)) * U, (22 + .345 * (y - 100)) * U); arm = lambda x, y: (x * U, y * U)
    v.tf = hand
    a = crv([(-84, 470), (-76, 410), (-50, 356), (0, 306), (34, 262), (52, 225), (66, 160), (84, 92), (104, 62), (140, 47), (186, 42), (232, 50), (262, 72), (272, 98)])
    b = crv([(272, 98), (300, 86), (330, 92), (350, 112), (354, 136), (346, 152)]); c = crv([(346, 152), (370, 150), (390, 164), (396, 186), (390, 200)])
    d = crv([(390, 200), (412, 200), (430, 214), (436, 238), (428, 258), (408, 264), (390, 254), (366, 244), (334, 240), (314, 262), (290, 290), (250, 318), (228, 338), (196, 402), (166, 468), (134, 528)])
    v.fill(a + b + c + d + [(100, 560), (-60, 560)], SKIN, R)
    sh([(428, 240), (412, 252), (392, 240), (340, 224), (306, 250), (262, 296), (216, 328), (184, 392), (150, 450), (118, 500)], [(438, 246), (412, 268), (386, 256), (336, 242), (318, 266), (254, 322), (230, 344), (198, 408), (168, 474), (130, 535)])
    sh([(268, 90), (238, 82), (208, 90), (170, 140), (124, 206), (92, 226)], [(272, 100), (240, 92), (218, 98), (180, 152), (134, 216), (96, 238)]); sh([(338, 132), (304, 118), (272, 124), (236, 148), (172, 214), (130, 246)], [(344, 142), (308, 130), (276, 134), (242, 158), (182, 224), (134, 256)])
    sh([(376, 172), (346, 160), (314, 168), (286, 196), (240, 244), (200, 262)], [(382, 182), (350, 170), (320, 178), (294, 206), (248, 254), (204, 272)])
    for q in ([(74, 292), (80, 280), (96, 272)], [(134, 314), (142, 302), (158, 296)]): sh(q, [q[0], (q[1][0] + 8, q[1][1] + 8), q[2]])
    v.ink(a, 5); v.ink(b, 4.8); v.ink(c, 4.8); v.ink(d, 5)
    v.ink(crv([(78, 248), (104, 236), (128, 214), (176, 146), (212, 92), (240, 84), (272, 98)]), 4, (.2, 0)); v.ink(crv([(116, 264), (140, 250), (176, 218), (238, 152), (274, 126), (306, 124), (330, 134), (346, 152)]), 4, (.2, 0))
    v.ink(crv([(182, 276), (212, 266), (244, 248), (290, 200), (318, 174), (350, 172), (374, 182), (390, 200)]), 4, (.2, 0))
    v.ink(crv([(418, 218), (424, 232), (420, 246)]), 3, (.4, .4), (120, 84, 72))      # 小指指甲只露一條邊
    # 手臂：袖口 → 前臂往左下 → 手肘彎在畫面左緣 → 上臂往右下接到肩膀
    v.tf = arm
    body = crv([(-60, 140), (-10, 148), (32, 168), (64, 198), (80, 222), (84, 246), (81, 268), (74, 288)]) + crv([(74, 288), (75, 312), (77, 340), (78, 370), (88, 402), (114, 440), (144, 474), (172, 512)])
    low = crv([(-12, 392), (0, 424), (10, 464), (16, 520)])
    v.fill(body + low[::-1] + [(-60, 300)], SLV, Gn)
    v.fill(crv([(62, 206), (68, 236), (62, 264), (50, 286)]) + [(74, 288), (100, 260), (90, 200)], SLV2, Gn, Gn)                      # 前臂下側
    v.fill(crv([(-20, 372), (8, 398), (30, 440), (56, 480), (76, 520)]) + [(0, 530), (-30, 420)], SLV2, Gn, Gn)                      # 上臂下側
    v.fill(crv([(74, 288), (52, 288), (24, 280)]) + crv([(24, 280), (50, 300), (76, 304)]), SLV2, Gn, Gn)                           # 肘彎的陰影
    v.ink(body, 5); v.ink(low, 5)
    for q in ([(74, 288), (52, 287), (20, 278)], [(77, 312), (60, 318), (44, 330)], [(98, 414), (86, 422), (76, 438)]): v.ink(crv(q), 3.8, (0, .8))
    cuff = crv([(-60, 124), (0, 130), (34, 135), (54, 142), (72, 156), (85, 176), (87, 190), (80, 206), (68, 219)]) + crv([(68, 219), (54, 199), (32, 181), (2, 167), (-60, 158)])
    v.fill(cuff, SLV, Gn); v.fill(crv([(74, 161), (74, 181), (60, 203)]) + [(70, 223), (94, 197), (86, 167)], SLV2, Gn, Gn); v.ink(cuff, 5)
    for q in ([(6, 137), (0, 150), (-6, 160)], [(30, 141), (23, 155), (15, 167)], [(51, 148), (44, 163), (36, 177)], [(69, 162), (63, 177), (54, 192)]): v.ink(crv(q), 3.4, (.2, .2))
    burst(v, [(31, 88), (26, 62), (32, 34)], [(13, 96), (5, 62), (13, 26)], w=8)
    return v
V2 = dict(cough=cough2, scratch=scratch2, yawn=yawn2); VEC.update(V2)
import json
KS = ['zhihao', 'zhiwei', 'jiahao', 'wenbin', 'boyu', 'yawen', 'xiaoqing', 'yating', 'junhong', 'shuhao', 'zonghan']
def newface(k, n):
    """和遊戲一樣：done 當底，依動作貼上表情小塊"""
    f = Image.open(HERE / 'faces' / f'{k}_done.png').convert('RGB'); bx = json.loads((HERE / 'faces' / 'boxes.json').read_text(encoding='utf-8'))[k]
    for e in dict(cough=['shut'], yawn=['shut', 'yawn'], scratch=['glance']).get(n, []):
        x, y, w, h = bx[e]; f.paste(Image.open(HERE / 'faces' / f'{k}_{e}.png').convert('RGB').crop((x, y, x + w, y + h)), (x, y))
    return f
def mode(im, box):
    a = np.array(im.crop(box)).reshape(-1, 3); q, c = np.unique(a // 8, axis=0, return_counts=True); return tuple(int(x) for x in np.median(a[(a // 8 == q[c.argmax()]).all(1)], 0))
def look(k):
    f = newface(k, ''); sk = dict(jiahao=(166, 185, 126), wenbin=(246, 223, 203)).get(k) or mode(f, (285, 262, 375, 292))
    return sk, mode(f, (90, 478, 190, 500))
def put2(n, k):
    f = newface(k, n).convert('RGBA'); im = recolor(Image.open(OUT / f'{n}.png'), Image.open(OUT / f'{n}_mask.png'), *look(k)); f.alpha_composite(im, (0, 500 - im.height)); return f.convert('RGB')
def out2(ns=None):
    for n in ns or V2: im, m = VEC[n]().done(SAVE if n in ('drink', 'own') else TSAVE); im.save(OUT / f'{n}.png'); m.save(OUT / f'{n}_mask.png')
def over2():
    ims = [put2(n, k) for n in ('scratch', 'yawn', 'cough', 'drink', 'own') for k in KS]
    sheet(ims, B / 'overview.png', (330, 250), 11); sheet(ims, B / 'small200.png', (200, 152), 11)

if __name__ == '__main__':
    cmd, a = sys.argv[1], sys.argv[2:]
    if cmd == 'gen1':
        for n in a or list(G): gen1(n)
    if cmd == 'vec':
        for n in a or ('drink', 'own'): out(n)
    if cmd == 'v2': out2(a); over2()
    if cmd == 'big2': sheet([put2(n, k) for n, k in (x.split(':') for x in a)], B / 'z.png', (900, 682), 2)
    if cmd == 'big':        # 大圖檢查：名稱 病人
        v = VEC[a[0]](); im, m = v.done(); f = (mouth(face(a[1]), 0) if a[0] == 'yawn' else face(a[1])).convert('RGBA'); f.alpha_composite(recolor(im, m, *WHO[a[1]])); f.convert('RGB').save(B / 'z.png')
    if cmd == 'grid':       # 描圖用：檔名 x0 y0 x1 y1
        x0, y0, x1, y1 = map(int, a[1:5]); k = 1480 / (x1 - x0); im = Image.open(B / a[0]).convert('RGB').crop((x0, y0, x1, y1)).resize((1480, int((y1 - y0) * k)), Image.LANCZOS); d = ImageDraw.Draw(im)
        for i in range(-(-x0 // 50) * 50, x1, 50): d.line([((i - x0) * k, 0), ((i - x0) * k, 9999)], fill=(255, 0, 0) if i % 100 == 0 else (255, 160, 160)); d.text(((i - x0) * k + 3, 2), str(i), fill=(255, 255, 0), font_size=18)
        for i in range(-(-y0 // 50) * 50, y1, 50): d.line([(0, (i - y0) * k), (9999, (i - y0) * k)], fill=(255, 0, 0) if i % 100 == 0 else (255, 160, 160)); d.text((3, (i - y0) * k + 2), str(i), fill=(255, 255, 0), font_size=18)
        im.save(B / 'z.png')
    if cmd == 'gen2': gen2()
    if cmd == 'gen3':
        for n in a or list(P3): gen3(n)

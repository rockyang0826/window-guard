# 漫畫格「看杯底」定稿：構圖照使用者 115/12/23 提供的示範照片（把杯子拿給人看：杯口正對看的人、
# 手從側面包住杯子外側、後面看得到身體），左右翻轉讓手和其他格一樣從畫面右側來。照片本身不放進專案。
#   py -3.10 tools/art/cup3.py sketch        底稿
#   py -3.10 tools/art/cup3.py gen           模型上色（只有手、袖子、身體），輸出 g0–g3
#   py -3.10 tools/art/cup3.py final 編號     疊上程式畫的杯子與藥，輸出 cup、left1–3
import sys, pathlib, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
T = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(T))
B = T / 'build' / 'art' / 'cup3'; OUT = T / 'art' / 'out'
W, H, S = 1216, 736, 3
INK = (32, 26, 26); SKIN = (246, 226, 214); SK2 = (226, 190, 176); TEAL = (88, 139, 139); T2 = (66, 106, 106); BODY = (76, 122, 122); B2 = (56, 92, 93)
C = (610, 366); R = (229, 231); RI = (212, 214); BC = (596, 402); BR = (142, 141)     # 杯口、內緣、杯底
def smooth(p, n=14, close=True):
    """Catmull-Rom 平滑"""
    q = []; m = len(p)
    for i in range(m if close else m - 1):
        a, b, c, d = (p[(i + k) % m] if close else p[min(max(i + k, 0), m - 1)] for k in (-1, 0, 1, 2))
        for t in np.linspace(0, 1, n, endpoint=False):
            q.append(tuple(.5 * (2 * b[j] + (c[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t * t + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * t ** 3) for j in (0, 1)))
    return q
HAND = [(320, 264), (330, 291), (362, 299), (420, 285), (520, 300), (640, 420), (560, 560), (492, 598), (464, 616), (470, 648), (505, 662), (566, 676), (606, 694), (660, 690), (716, 676), (790, 676), (842, 662), (868, 618), (890, 574), (926, 534), (944, 476), (950, 390), (958, 300), (1010, 220), (1050, 60), (1010, -30), (880, -20), (770, 6), (690, 30), (600, 54), (530, 88), (452, 118), (420, 150), (398, 198), (352, 228)]
def scene():
    im = Image.new('RGB', (W * S, H * S), BODY); d = ImageDraw.Draw(im); P = lambda q: [(x * S, y * S) for x, y in q]
    d.polygon(P(smooth([(-40, -40), (170, -40), (120, 140), (40, 300), (-40, 330)])), fill=B2)                      # 另一隻袖子的陰影
    d.polygon(P(smooth([(230, 330), (360, 480), (470, 610), (420, 640), (300, 520)])), fill=B2)                     # 衣服皺褶
    d.polygon(P(smooth([(700, 700), (960, 560), (1010, 420), (1216, 520), (1240, 760), (700, 760)])), fill=B2)      # 手下方的陰影
    for q in ([(150, -10), (130, 120), (60, 270), (-10, 330)], [(210, 320), (250, 430), (330, 560), (350, 740)], [(60, 480), (110, 600), (120, 740)]):
        d.line(P(smooth(q, close=False)), fill=INK, width=5 * S)
    d.polygon(P(smooth(HAND)), fill=SKIN); d.line(P(smooth(HAND)) + P(smooth(HAND))[:2], fill=INK, width=6 * S, joint='curve')
    d.polygon(P(smooth([(840, 200), (944, 300), (940, 470), (880, 572), (820, 640), (760, 660), (840, 560), (880, 420)])), fill=SK2)   # 手背陰影
    for q in ([(640, 652), (700, 640), (770, 610), (850, 560)], [(606, 694), (640, 668), (650, 650)], [(890, 574), (840, 610), (790, 640), (716, 676)]):
        d.line(P(smooth(q, close=False)), fill=INK, width=5 * S)                                                      # 指縫
    d.polygon(P(smooth([(322, 262), (334, 286), (356, 280), (350, 246)])), fill=(240, 186, 172))                      # 拇指指甲
    sl = [(1000, -40), (985, 60), (968, 170), (948, 278), (1010, 300), (1100, 330), (1180, 400), (1280, 470), (1280, -40)]
    d.polygon(P(smooth(sl)), fill=TEAL); d.line(P(smooth(sl)), fill=INK, width=6 * S, joint='curve')
    d.polygon(P(smooth([(975, 240), (1090, 280), (1200, 370), (1280, 440), (1280, 500), (1180, 402), (1090, 330), (955, 285)])), fill=T2)
    return im.resize((W, H), Image.LANCZOS)
def cup(im, lv=0):
    """杯子與藥：lv 0＝喝完，1–3＝第 1–3 晚剩的藥（由多到少）"""
    im = im.convert('RGBA').resize((W * S, H * S), Image.LANCZOS); el = lambda d, c, r, **k: d.ellipse([(c[0] - r[0]) * S, (c[1] - r[1]) * S, (c[0] + r[0]) * S, (c[1] + r[1]) * S], **k)
    def lay(): l = Image.new('RGBA', im.size, (0, 0, 0, 0)); return l, ImageDraw.Draw(l)
    def mask(c, r): m = Image.new('L', im.size, 0); el(ImageDraw.Draw(m), c, r, fill=255); return m
    l, d = lay(); el(d, (C[0] + 8, C[1] + 10), (R[0] + 4, R[1] + 4), fill=(40, 24, 24, 70)); im.alpha_composite(l)      # 杯子落在手上的影子
    d = ImageDraw.Draw(im); el(d, C, (R[0] + 3, R[1] + 3), fill=INK); el(d, C, (R[0] - 3, R[1] - 3), fill=(255, 254, 250)); el(d, C, (RI[0] + 2, RI[1] + 2), fill=INK)
    inner = mask(C, (RI[0] - 3, RI[1] - 3))
    wall = Image.new('RGBA', im.size, (236, 229, 217, 255)); w = ImageDraw.Draw(wall)
    el(w, (C[0] - 40, C[1] - 44), (R[0] + 20, R[1] + 16), fill=(205, 191, 174, 255)); el(w, (C[0] + 14, C[1] + 34), (RI[0] - 2, RI[1] - 14), fill=(228, 219, 204, 255)); el(w, (C[0] + 26, C[1] + 60), (RI[0] - 20, RI[1] - 40), fill=(240, 234, 223, 255))
    im.paste(wall, (0, 0), inner)
    l, d = lay(); d.line([(C[0] + 150) * S, (C[1] - 150) * S, (BC[0] + 101) * S, (BC[1] - 99) * S], fill=(120, 100, 88, 255), width=int(2.5 * S))       # 紙杯接縫
    el(d, BC, BR, fill=(120, 100, 88, 255)); el(d, BC, (BR[0] - 3, BR[1] - 3), fill=(253, 249, 240, 255)); im.alpha_composite(l)
    l, d = lay()                                                                       # 杯底的淡影與殘痕
    el(d, (BC[0] - 5, BC[1] - 8), (BR[0] - 5, BR[1] - 7), fill=(255, 253, 247, 255)); im.alpha_composite(l)
    l, d = lay()
    for x, y, r in ((632, 330, 6), (650, 345, 4), (676, 384, 5)): el(d, (x, y), (r + 1.6, r + 1.6), fill=(196, 122, 66, 255)); el(d, (x, y), (r, r), fill=(247, 190, 128, 255)); el(d, (x - 1.5, y - 1.5), (r * .35, r * .35), fill=(255, 244, 226, 255))
    im.alpha_composite(l)
    # 藥：杯口朝人、略往上斜，剩的藥積在杯底下緣，漫過底圓線、貼著下側杯壁；兩端圓潤地順著杯壁收掉
    top = {0: 520, 1: 436, 2: 466, 3: 494}[lv]; ac, ar, sg = (606, 378), 194, 46
    ys, xs = np.mgrid[0:H * S, 0:W * S] / S; edge = top + sg * (1 - np.clip(np.abs(xs - ac[0]) / 165, 0, 1.2) ** 2)
    a = (((xs - ac[0]) ** 2 + (ys - ac[1]) ** 2 < ar ** 2) & (ys > edge)).astype('uint8') * 255
    m = Image.fromarray(a).filter(ImageFilter.GaussianBlur(5 * S)).point(lambda v: 255 if v > 122 else 0).filter(ImageFilter.GaussianBlur(S * .5))   # 圓角
    if lv == 0:
        im.paste(Image.new('RGBA', im.size, (247, 205, 158, 255)), (0, 0), m.point(lambda v: int(v * .5)))
    else:
        g = m.filter(ImageFilter.GaussianBlur(1.1 * S)).point(lambda v: max(0, min(255, (v - 200) * 6)))
        im.paste(Image.new('RGBA', im.size, (206, 124, 62, 255)), (0, 0), m)
        t = np.clip((ys - edge) / max(1, ac[1] + ar - top - sg), 0, 1)[..., None]                                   # 上淺下深：看得出厚度
        col = np.where(t < .22, (253, 206, 142), np.where(t < .68, (246, 178, 100), (236, 154, 74)))
        im.paste(Image.fromarray(col.astype('uint8')).convert('RGBA'), (0, 0), g.point(lambda v: int(v * .9)))
        def on(fn):
            l, d = lay(); fn(d); l.putalpha(Image.fromarray(np.minimum(np.array(l.split()[3]), np.array(g)))); im.alpha_composite(l)
        on(lambda d: d.arc([(BC[0] - BR[0]) * S, (BC[1] - BR[1]) * S, (BC[0] + BR[0]) * S, (BC[1] + BR[1]) * S], 5, 175, fill=(168, 90, 40, 130), width=int(2.5 * S)))   # 透過藥看得到底圓線
        k = {1: 1, 2: .85, 3: .65}[lv]; y = top + sg
        on(lambda d: d.line([((ac[0] + x) * S, (y + 9 * k - sg * (x / 165) ** 2) * S) for x in np.linspace(-92 * k, 8, 30)], fill=(255, 246, 228, 240), width=int(5 * k * S), joint='curve'))
        on(lambda d: d.arc([(ac[0] - ar + 13 * k) * S, (ac[1] - ar + 13 * k) * S, (ac[0] + ar - 13 * k) * S, (ac[1] + ar - 13 * k) * S], 58, 84, fill=(255, 208, 146, 230), width=int(5 * k * S)))   # 杯壁那側的反光
    return im.convert('RGB').resize((W, H), Image.LANCZOS)
def finger3(im):
    """補第三根手指：從杯子下方露出指尖（示範照片裡看得到三層手指）"""
    l = Image.new('RGBA', (W * S, H * S), (0, 0, 0, 0)); d = ImageDraw.Draw(l); P = lambda q: [(x * S, y * S) for x, y in q]
    q = smooth([(512, 676), (520, 702), (548, 718), (610, 726), (690, 720), (760, 706), (812, 684), (846, 652), (790, 668), (700, 680), (610, 690), (560, 684)])
    d.polygon(P(q), fill=(228, 196, 186, 255)); d.line(P(q) + P(q)[:2], fill=INK, width=int(4.5 * S), joint='curve')
    d.polygon(P(smooth([(514, 680), (521, 699), (542, 709), (552, 697), (536, 684)])), fill=(238, 176, 160, 255))
    o = im.convert('RGBA'); o.alpha_composite(l.resize((W, H), Image.LANCZOS)); return o.convert('RGB')
if __name__ == '__main__':
    c = sys.argv[1]; B.mkdir(parents=True, exist_ok=True)
    if c == 'sketch': cup(scene(), 2).save(B / 'sketch.png')
    if c == 'gen':
        import make_manga as mm, make_panels as mp
        s = cup(scene()); m = Image.new('L', (W, H), 255); ImageDraw.Draw(m).ellipse([C[0] - 218, C[1] - 220, C[0] + 218, C[1] + 220], fill=0); m = m.filter(ImageFilter.GaussianBlur(5))
        pos = f'{mp.STY}, close-up, 1girl, plain teal sweater, torso behind, (perfect hand:1.3), one hand holding a white paper cup from the side, thumb on one side, fingers wrapped under the cup, showing the inside of the cup to viewer, pale skin, fingernails'
        neg = f'{mp.NEG}, face, head, two hands, sausage fingers, handle, ribbed cuff, watch, jewelry, liquid'
        for i, (dn, cn) in enumerate(((.5, .55), (.58, .45), (.58, .45), (.66, .4))):
            mm.sample_cn(s, mm.lineart(s), pos, neg, 7300 + i * 53, dn, m, cn).save(B / f'g{i}.png'); print('完成', i, flush=True)
        o = Image.new('RGB', (W, H))
        for i in range(4): o.paste(cup(Image.open(B / f'g{i}.png'), 2).resize((W // 2, H // 2), Image.LANCZOS), ((i % 2) * W // 2, (i // 2) * H // 2))
        o.save(B / 'sheet.png')
    if c == 'final':
        g = finger3(Image.open(B / f'g{sys.argv[2]}.png'))
        for lv, n in enumerate(('cup', 'left1', 'left2', 'left3')): cup(g, lv).resize((660, 400), Image.LANCZOS).save(OUT / f'{n}.png')
        o = Image.new('RGB', (1320, 800)); [o.paste(Image.open(OUT / f'{n}.png'), ((i % 2) * 660, (i // 2) * 400)) for i, n in enumerate(('cup', 'left1', 'left2', 'left3'))]; o.save(B / 'final.png')

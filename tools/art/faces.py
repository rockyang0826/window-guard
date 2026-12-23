# 漫畫特寫格：13 位病人的臉（喝完藥、說話、含著、打哈欠、張望）
# 做法：立繪裁臉放大 → sample_cn 重畫成 done；其他表情在 done 大圖上先粗畫（或變形）再局部重畫，
#       縮成 660×500（下方 400 列是第一版 done，上方 100 列補畫頭頂）後只貼回有變的地方，其餘像素和 done 完全相同（遊戲只存差異小塊）。
# 用法（先開 ComfyUI）：
#   py -3.10 tools/art/faces.py done [代號…]            產生 done 候選（每位 2 個種子，--from 起始編號）
#   py -3.10 tools/art/faces.py top [代號…]             補畫上半部（頭頂、瀏海、眉毛）
#   py -3.10 tools/art/faces.py expr talk [代號…]        產生表情候選
#   py -3.10 tools/art/faces.py pick                    依 PICK 輸出成品、boxes.json、overview.png
import sys, json, math, pathlib
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import make_manga as mm

T = pathlib.Path(__file__).resolve().parent.parent
B = T / 'build' / 'art' / 'faces'; OUT = T / 'art' / 'faces'
W, H = 1216, 736; SAVE = (660, 400); WALL = (84, 64, 56); INK = (45, 42, 38); S = W / 104
KEYS = 'boyu jiahao junhong meiling shijie shuhao wenbin xiaoqing yating yawen zhihao zhiwei zonghan'.split()
# 追加的 19 位（誤給藥時也會進觀察畫面），只要 done、talk
EXTRA = 'daming fake guanting huiru jiaming jianguo junjie meihua meihui mingzhe peishan wanting xinyi xiulan yaqi yijun yizhen yongfu zhiyuan'.split()
NOEX = ('meiling', 'shijie') + tuple(EXTRA)           # 這些只要 done、talk
EXPRS = ('talk', 'puff', 'yawn', 'glance', 'shut', 'wince')
LIZ = ('jiahao', 'shijie', 'mingzhe'); ORC = ('zhihao', 'zhiwei', 'junjie', 'zhiyuan'); BEARD = ('wenbin', 'daming', 'yongfu')

STY = 'masterpiece, best quality, amazing quality, anime screencap, anime coloring, cel shading, clean thin lineart, manga panel close-up, face close-up, muted warm palette, simple plain dark brown background'
NEG = ('nsfw, lowres, bad anatomy, text, watermark, signature, logo, multiple people, hands, fingers, blurry, 3d, photorealistic, pixel art, pixelated, jpeg artifacts, '
       'frame, border, speech bubble, monochrome, sketch, deformed, glossy, horror, extra ears, scenery, cup')
LOOK = dict(
    boyu='1boy, adult man, black hair, dark grey eyes, round black glasses, fair skin, plain teal sweater',
    jiahao='1boy, lizardman, green scaly lizard face, no nose, reptile snout, orange eyes, orange ear fins, smooth simple scales, plain orange sweater',
    junhong='1boy, young man, short dark blue hair, blue eyes, fair skin, plain orange sweater',
    meiling='1girl, mermaid, pale bluish white skin, long dark teal hair, teal grey eyes, light aqua ear fins, gold drop earrings, bare neck',
    shijie='1boy, lizardman, green scaly lizard face, no nose, reptile snout, red eyes, red ear fins, smooth simple scales, plain navy blue sweater',
    shuhao='1boy, young man, short messy black hair, brown eyes, fair skin, plain navy blue sweater',
    wenbin='1boy, old man, grey hair, bushy grey beard, thick grey mustache, dark grey eyes, wrinkles, plain olive green sweater',
    xiaoqing='1girl, elf, pointy ears, long light blonde hair, blunt bangs, teal eyes, pale skin, teal crystal earrings, plain teal sweater',
    yating='1girl, brown bob cut hair, light brown eyes, fair skin, plain orange sweater',
    yawen='1girl, black hair, hair tied back, dark eyes, round black glasses, fair skin, plain teal sweater',
    zhihao='1boy, orc, smooth green skin, long pointed green ears, two small white lower tusks, brown eyes, black hair, plain reddish brown sweater',
    zhiwei='1boy, orc, smooth green skin, long pointed green ears, two small white lower tusks, black eyes, black hair, plain navy blue sweater',
    zonghan='1boy, young man, short reddish brown hair, brown eyes, fair skin, plain dark teal sweater',
    daming='1boy, old man, dwarf, big round nose, grey hair, bushy grey beard, thick grey mustache, black eyes, plain blue sweater',
    fake='1girl, bright red hair, side ponytail, (freckles:1.2), grey eyes, fair skin, plain red sweater',
    guanting='1boy, elf, pointy ears, short light blonde hair, green eyes, fair skin, plain green sweater',
    huiru='1girl, elf, pointy ears, blonde hair, side ponytail, brown eyes, fair skin, plain brown sweater, (white surgical mask pulled down under chin:1.3), mask around neck, uncovered mouth',
    jiaming='1boy, demon boy, (muted salmon terracotta skin:1.2), pointy ears, short orange brown hair, orange eyes, plain navy blue sweater',
    jianguo='1boy, man, short grey hair, light brown eyes, fair skin, plain olive green sweater',
    junjie='1boy, orc, smooth green skin, long pointed green ears, two small white lower tusks, amber yellow eyes, black hair, plain teal sweater',
    meihua='1girl, demon girl, red skin, long black hair, reddish brown eyes, pearl earrings, plain beige sweater',
    meihui='1girl, long dark brown hair, black eyes, round black glasses, fair skin, plain navy blue sweater',
    mingzhe='1boy, lizardman, green smooth lizard face, no nose, reptile snout, orange red eyes, orange ear fins, plain red sweater',
    peishan='1girl, long dark green black hair, grey green eyes, fair skin, plain red sweater',
    wanting='1girl, white bob cut hair, blunt bangs, blue grey eyes, fair skin, plain purple sweater',
    xinyi='1girl, vampire, white skin, pointy ears, dark red hair, ponytail, red eyes, plain beige sweater',
    xiulan='1girl, old woman, grandmother, wrinkles, grey hair, hair bun, black eyes, round thin glasses, plain red sweater',
    yaqi='1girl, mermaid, pale light blue skin, pink bob cut hair, grey teal eyes, light aqua ear fins, earrings, plain olive green sweater',
    yijun='1girl, elf, pointy ears, dark brown hair, hair bun, grey brown eyes, orange earrings, fair skin, plain orange sweater',
    yizhen='1girl, vampire, white skin, pointy ears, long black hair, dark red eyes, plain purple sweater',
    yongfu='1boy, man, dwarf, big round nose, brown hair, bushy brown beard, thick brown mustache, black eyes, plain red sweater',
    zhiyuan='1boy, old orc, smooth green skin, pointed green ears, two small white lower tusks, black eyes, grey hair, round black glasses, plain brown sweater')
# 個別調整 done：denoise、controlnet
DN = {'jiaming': (.42, .5), 'xiaoqing': (.42, .6), 'huiru': (.62, .45)}

def geo(k):
    """臉的位置（1216×736 座標）：左右眼 x、眼 y"""
    m = mm.face_meta(k); my = 109 if k == 'boyu' else m['my']
    f = lambda x: (x - m['mx'] + 52) * S
    return dict(x0=m['mx'] - 52, y0=my - 35.07, L=f(m['ex'][0]), R=f(m['ex'][1]), ey=(m['ey'] - my + 35.07) * S)

def crop(k, up=0):
    """立繪放大裁切；up＝往上多取的高度（大圖像素）"""
    g = geo(k); im = Image.open(mm.OUT / f'{k}.png').convert('RGBA')
    a = np.array(im); al = mm.largest(a[..., 3] > 0)                         # 去掉邊緣碎點
    al = np.pad(al, 2, mode='edge');                                               # 立繪外圈 2px 深色描邊去掉，放大後才不會一圈光暈
    al = al & ~mm.ring(~al, 4 if k in ('xiaoqing', 'yating', 'peishan', 'meihua') else 2); a[~al[2:-2, 2:-2]] = 0
    bg = Image.new('RGBA', im.size, WALL + (255,)); bg.alpha_composite(Image.fromarray(a, 'RGBA'))
    if k == 'peishan':                 # 長髮外緣有白色碎邊
        q = np.array(bg.convert('RGB')); xx = np.arange(q.shape[1])[None, :] / 2 - g['x0']; w = (q.min(2) > 150) & ((xx < 19) | (xx > 85)); w = np.array(Image.fromarray(w).convert('L').filter(ImageFilter.MaxFilter(3))) > 0
        q[w] = WALL; bg = Image.fromarray(q)
    return bg.convert('RGB').transform((W, H + up), Image.AFFINE, (2 / S, 0, g['x0'] * 2, 0, 2 / S, g['y0'] * 2 - up * 2 / S), Image.BICUBIC, fillcolor=WALL).filter(ImageFilter.GaussianBlur(2.2))

def seed(k, i): return (sum(map(ord, k)) * 7919 + i * 101 + 7) % 2**31

def flat(im, k):
    """背景統一成 (84,64,56)：由邊緣連通、和背景色相近的區域整塊平移顏色"""
    a = np.array(im.convert('RGB')).astype(float); w = np.array(WALL, float)
    out = np.array(calm(k, crop(k)) if k == 'huiru' else crop(k)); out = Image.fromarray(np.abs(out.astype(int) - WALL).max(2) < 3).convert('L').filter(ImageFilter.MinFilter(9))
    out = np.array(out.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.MaxFilter(11))) > 0        # 立繪本來就是透明的地方
    near = out & (np.abs(a - w).sum(2) < 60); c = np.median(a[near], 0) if near.any() else w
    d = np.abs(a - c).max(2); q = np.clip((22 - d) / 10, 0, 1) * out
    ok = Image.fromarray(d < 22).convert('L').filter(ImageFilter.MinFilter(9)).filter(ImageFilter.MaxFilter(15)); q *= np.array(ok) / 255.
    return Image.fromarray(np.clip(a + (w - c) * q[..., None], 0, 255).astype(np.uint8))

def skin(im, box):
    a = np.array(im.crop(box)).reshape(-1, 3); return tuple(int(v) for v in np.median(a, 0))

def soft(im, fn, r=3):
    """在 3 倍圖上畫再縮小，邊緣平滑"""
    o = im.resize((W * 2, H * 2), Image.LANCZOS); fn(ImageDraw.Draw(o)); return o.resize((W, H), Image.LANCZOS)

def z(*v): return [x * 2 for x in v]

def calm(k, im):
    """把立繪往下撇的斷線嘴換成一條平順的嘴（人類臉才做）"""
    if k in LIZ + ORC + BEARD: return im
    if k == 'xiulan':                  # 立繪的眼睛是全黑、嘴角很垮：補反光、嘴放平
        c = skin(im, (560, 512, 660, 540))
        def f(d):
            for ex in (410, 790): d.ellipse(z(ex - 32, 128, ex - 6, 158), fill=(255, 255, 255)); d.ellipse(z(ex + 8, 178, ex + 22, 192), fill=(150, 140, 140))
            d.ellipse(z(488, 392, 728, 478), fill=c); d.line(z(552, 424, 580, 419, 608, 418, 636, 419, 664, 424), fill=INK, width=11, joint='curve')
        return soft(im, f)
    if k == 'huiru': return unmask(im)
    if k == 'xiaoqing': im = same_as_drink(im)
    c = skin(im, (560, 440, 656, 480)); x, y = 608, 412
    def f(d):
        d.ellipse(z(x - 115, y - (64 if k == 'meihua' else 32), x + 115, y + (84 if k == 'guanting' else 62)), fill=c)
        d.arc(z(x - 42, y - 32, x + 42, y + 8), 35, 145, fill=INK, width=10)
    return soft(im, f)

def same_as_drink(im):
    """林小晴：眼睛、瀏海、耳環直接用喝藥那張（drink.png，裁切起點 (38,78)、寬 100）換算位置貼進來 → 看起來是同一人"""
    d = Image.open(T / 'art' / 'out' / 'drink.png').convert('RGB').resize((W, H), Image.LANCZOS); g = geo('xiaoqing'); r = 100 / 104
    ox, oy = (38 - g['x0']) * S, (78 - g['y0']) * S; big = im.copy(); big.paste(d.resize((round(W * r), round(H * r)), Image.LANCZOS), (round(ox), round(oy)))
    m = Image.new('L', (W, H), 0); ImageDraw.Draw(m).polygon([210, oy + 8, 1012, oy + 8, 1012, 300, 1040, 420, 960, 440, 900, 366, 320, 366, 270, 440, 200, 430, 210, 300], fill=255)
    return Image.composite(big, im, m.filter(ImageFilter.GaussianBlur(5)))

def unmask(im):
    """惠如：口罩拉到下巴"""
    c = skin(im, (560, 150, 656, 190)); sh = tuple(int(v * .84) for v in c); wh = (246, 246, 244); gy = (206, 208, 212)
    a = np.array(im); yy, xx = np.mgrid[:H, :W]                              # 臉以外殘留的口罩（偏白、低彩度）換成背景
    fm = Image.new('L', (W, H), 0); ImageDraw.Draw(fm).polygon([352, 190, 864, 190, 866, 330, 800, 450, 700, 540, 608, 580, 516, 540, 416, 450, 350, 330], fill=255); fo = np.array(fm) == 0
    w = (a.min(2) > 175) & (yy > 185) & fo; w = np.array(Image.fromarray(w).convert('L').filter(ImageFilter.MaxFilter(17))) > 0
    w &= (yy > 185) & fo & (xx > 290) & (xx < 1010) & (yy < 560); a[w] = WALL; im = Image.fromarray(a)
    def f(d):
        d.polygon(z(262, 262, 345, 262, 416, 450, 448, 492, 446, 530, 350, 500, 285, 400), fill=WALL)      # 擦掉原本口罩的外框線
        d.polygon(z(870, 262, 946, 262, 932, 440, 880, 530, 770, 530, 770, 492, 800, 450), fill=WALL)
        L = [(284, 178), (298, 262), (338, 352), (416, 450), (516, 540)]; R = [(1216 - u, v) for u, v in L]
        d.polygon([(u * 2, v * 2) for u, v in L + [(608, 580)] + R[::-1]], fill=c)
        for ex in (436, 786): d.ellipse(z(ex - 62, 160, ex + 62, 192), fill=(240, 240, 240)); d.arc(z(ex - 60, 120, ex + 60, 196), 55, 125, fill=INK, width=10)
        
        for q in (L, R): d.line([(u * 2, v * 2) for u, v in q], fill=INK, width=13, joint='curve')
        d.polygon(z(446, 480, 520, 530, 608, 552, 696, 530, 770, 480, 762, 600, 690, 660, 608, 676, 526, 660, 454, 600), fill=wh, outline=INK, width=10)
        for q in (36, 72): d.line(z(456, 500 + q, 526, 548 + q, 608, 566 + q, 690, 548 + q, 760, 500 + q), fill=gy, width=8)
        d.line(z(448, 484, 340, 270), fill=wh, width=10); d.line(z(768, 484, 876, 270), fill=wh, width=10)
        d.ellipse(z(598, 270, 618, 292), fill=sh); d.arc(z(566, 380, 650, 420), 35, 145, fill=INK, width=10)
    return soft(im, f)

def done(k, i):
    c = calm(k, crop(k)); dn, cn = DN.get(k, (.55, .5))
    mm.sample_cn(c, mm.lineart(c), f'{STY}, {LOOK[k]}, front view, looking at viewer, closed mouth, relaxed, calm gentle expression',
                 f'{NEG}, open mouth, teeth, frown, sad, angry', seed(k, i), dn, Image.new('L', (W, H), 255), cn).save(B / f'{k}_done_{i}.png')

# ---------- 表情 ----------
# 嘴的位置：中心 x、嘴縫 y、半寬（1216×736）。沒列的用預設
MOUTH = dict(mingzhe=(608, 468, 92), junjie=(608, 464, 66), guanting=(608, 455, 44), meihua=(608, 400, 44))   # 取景後嘴不在預設高度的，量出來的校正值
def mouth(k):
    if k in MOUTH: return MOUTH[k]
    return (608, 515, 100) if k in LIZ else (608, 412, 66) if k in ORC else (608, 420, 50) if k in BEARD else (608, 412, 44)
RED, TONGUE = (140, 60, 56), (226, 138, 130)

def warp(im, disp):
    """disp(x, y) → 來源座標；雙線性取樣"""
    a = np.array(im).astype(float); yy, xx = np.mgrid[:H, :W].astype(float); u, v = disp(xx, yy)
    u = np.clip(u, 0, W - 1.001); v = np.clip(v, 0, H - 1.001); i, j = u.astype(int), v.astype(int); f, g = (u - i)[..., None], (v - j)[..., None]
    return Image.fromarray(np.clip(a[j, i] * (1 - f) * (1 - g) + a[j, i + 1] * f * (1 - g) + a[j + 1, i] * (1 - f) * g + a[j + 1, i + 1] * f * g, 0, 255).astype(np.uint8))

def ell(boxes, blur=8):
    m = Image.new('L', (W, H), 0); d = ImageDraw.Draw(m)
    for b in boxes: d.ellipse(b, fill=255)
    return m.filter(ImageFilter.GaussianBlur(blur))

def liz_mouth(im, dep):
    """家豪：沿原本的上唇線張開，下顎整塊往下掉；dep＝張開的深度"""
    lip = [(484, 494), (500, 512), (528, 526), (566, 518), (614, 509), (662, 518), (712, 528), (738, 512), (752, 494)]; cream, ink = (232, 227, 200), (27, 42, 32)
    def f(d):
        J = [(612 + 158 * math.cos(t), 488 + (92 + dep * .72) * math.sin(t)) for t in np.linspace(0, math.pi, 60)]; d.polygon([(u * 2, v * 2) for u, v in J], fill=cream); d.line([(u * 2, v * 2) for u, v in J], fill=ink, width=30, joint='curve')
        M = [(614 + 112 * math.copysign(abs(math.cos(t)) ** .8, math.cos(t)), 514 + dep * math.sin(t)) for t in np.linspace(0, math.pi, 60)]; d.polygon([(u * 2, v * 2) for u, v in M + lip[1:-1]], fill=(96, 36, 40))
        T = [(614 + 66 * math.cos(t), 514 + dep * .74 + dep * .2 * math.sin(t)) for t in np.linspace(0, 6.28, 60)]; d.polygon([(u * 2, v * 2) for u, v in T], fill=TONGUE); d.line([(u * 2, v * 2) for u, v in M], fill=ink, width=16, joint='curve')
    s = soft(im, f); q = Image.new('L', (W, H), 0); ImageDraw.Draw(q).polygon([(430, 380), (800, 380), (770, 480)] + [(u, v + 7) for u, v in lip[::-1]] + [(466, 480)], fill=255)
    return Image.composite(im, s, q.filter(ImageFilter.GaussianBlur(1.2))), ell([(430, 440, 798, 600 + dep * .8)])

def open_mouth(k, im, hw, dep, tongue=True):
    """張開的嘴：上緣平、下緣圓"""
    x, y, _ = mouth(k); c = skin(im, (x - 40, y + 45, x + 40, y + 70))
    def f(d):
        if k not in LIZ + ORC + BEARD: e = 98 if k in EXTRA else 75; d.ellipse(z(x - e, y - 26, x + e, y + 32), fill=c)
        up = dep * .16
        pts = [(x + hw * math.cos(t), y + (dep * .86 if math.sin(t) > 0 else up) * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 80)]
        d.polygon([(a * 2, b * 2) for a, b in pts], fill=RED)
        if tongue:
            q = [(x + hw * .62 * math.cos(t), y + dep * .66 + dep * .17 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 60)]
            d.polygon([(a * 2, b * 2) for a, b in q], fill=TONGUE)
        d.line([(a * 2, b * 2) for a, b in pts + pts[:2]], fill=INK, width=11, joint='curve')
    return soft(im, f)

def base0(k):
    """第一版 done（1216×736），是新畫布的下半部"""
    im = flat(Image.open(B / f'{k}_done_{PICK.get(k, 0)}.png'), k)
    if k in ('jiaming', 'meihua'):     # 模型把膚色畫得太豔或太褐：皮膚整體平移到立繪的膚色
        for q, p in (((520, 350, 700, 385) if k == 'jiaming' else (520, 440, 700, 480), (520, 440, 700, 480)), ((540, 535, 680, 560), (540, 535, 680, 560)))[:1 if k == 'jiaming' else 2]:
            want, have = np.array(skin(crop(k), p), float), np.array(skin(im, q), float)
            a = np.array(im).astype(float); w = np.clip(1.6 - np.abs(a - have).max(2) / 60, 0, 1)[..., None] * (a[..., :1] - a[..., 1:2] > 50); im = Image.fromarray(np.clip(a + (want - have) * w, 0, 255).astype(np.uint8))
    if k == 'wanting':                 # 脖子旁純白的碎塊改成頭髮陰影色
        a = np.array(im); yy, xx = np.mgrid[:H, :W]; w = (a.min(2) > 236) & (yy > 480) & (yy < 700) & ((xx < 470) | (xx > 750))
        w = Image.fromarray(w).convert('L').filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1)); im = Image.composite(Image.new('RGB', (W, H), (176, 166, 154)), im, w)
    if k == 'xiulan': im = soft(im, lambda d: [d.ellipse(z(x - 24, 440, x + 24, 484), fill=skin(im, (640, 440, 690, 470))) for x in (500, 728)])
    if k == 'boyu':                    # 頭髮改回立繪的棕色（原本畫成藍黑）
        a = np.array(im).astype(float); yy, xx = np.mgrid[:H, :W]; l = a.mean(2)
        w = (l < 125) & (l > 8) & (a[..., 2] - a[..., 0] > -14) & (yy < 560) & (((xx < 236) & (yy < 215)) | ((xx > 978) & (yy < 215)) | (yy < 95) & ((xx < 300) | (xx > 915)) | (yy > 470) & (yy < 545) & ((xx < 468) | (xx > 762)))
        w = np.array(Image.fromarray(w).convert('L').filter(ImageFilter.GaussianBlur(1.2)))[..., None] / 255.; im = Image.fromarray(np.clip(a + np.array([17, 8, -4.]) * w, 0, 255).astype(np.uint8))
    return im

# ---------- 第二版畫布 1216×920（遊戲 660×500）：上方多 184 像素畫頭頂、瀏海、眉毛 ----------
UP = 184; HT = H + UP; SAVE2 = (660, 500)
def match(src, ref, im):
    """src 與 ref 是同一塊範圍；逐色塊算出色差，套到 im（立繪上半部的顏色換成第一版 done 的顏色）"""
    pal = src.quantize(20, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE); q = np.array(pal); a, b = np.array(src).astype(float), np.array(ref).astype(float)
    cen = np.array([np.median(a[q == i], 0) if (q == i).sum() > 300 else [999] * 3 for i in range(20)]); dif = np.array([np.median(b[q == i] - a[q == i], 0) if (q == i).sum() > 300 else [0] * 3 for i in range(20)])
    x = np.array(im).astype(float); d = np.stack([((x - c) ** 2).sum(2) for c in cen], 2); w = np.exp(-(d - d.min(2, keepdims=True)) / 500.); w /= w.sum(2, keepdims=True)
    return Image.fromarray(np.clip(x + w @ dif, 0, 255).astype(np.uint8))

def soft2(im, fn):
    o = im.resize((W * 2, HT * 2), Image.LANCZOS); fn(ImageDraw.Draw(o)); return o.resize((W, HT), Image.LANCZOS)

import functools
@functools.lru_cache(None)
def tall0(k):
    """新畫布的底稿與重畫範圍"""
    lo = base0(k); src = crop(k, UP); top = match(src.crop((0, UP, W, UP + 260)), lo.crop((0, 0, W, 260)), src)
    air = Image.fromarray(np.abs(np.array(src).astype(int) - WALL).max(2) < 3); top.paste(WALL, (0, 0), air)        # 背景不可被換色
    im = top.copy(); im.paste(lo, (0, UP)); ey = UP + (EYE[k][2] if k in EYE else geo(k)['ey'])
    cut = max(UP + 14, min(ey - 92, UP + 90)); sm = Image.new('L', (W, HT), 0); ImageDraw.Draw(sm).rectangle((0, 0, W, UP + 16), fill=255)
    im = Image.composite(top, im, sm.filter(ImageFilter.GaussianBlur(7)))
    m = Image.new('L', (W, HT), 0); ImageDraw.Draw(m).rectangle((0, 0, W, cut), fill=255)
    return patch_top(k, im, m)

def patch_top(k, im, m):
    """個別修補：先在底稿上改，再一起重畫"""
    d = ImageDraw.Draw(m)
    if k == 'yawen':                   # 整排瀏海
        def f(q):
            sk = skin(im, (560, 130, 656, 170))
            for e in ((262, 92, 560, 178), (664, 92, 962, 178)): q.rectangle(z(*e), fill=sk)      # 粗眉藏到瀏海後面，和柏宇分得開
            P = [(236, -4), (236, 96)]; xs = [262, 300, 352, 398, 452, 508, 560, 618, 668, 724, 780, 830, 880, 926, 962]
            tip = [132, 104, 126, 112, 134, 108, 128, 116, 136, 110, 130, 114, 128, 106, 134]
            for u, v in zip(xs, tip): P += [(u, v), (u + 24, v - 34)]
            q.polygon([(u * 2, v * 2) for u, v in P + [(980, 96), (980, -4)]], fill=(24, 20, 22))
            for u, v in ((330, 60), (470, 74), (600, 58), (742, 72), (876, 60)): q.line(z(u + (608 - u) * .12, -4, u, v), fill=(66, 58, 64), width=7)
        im = soft2(im, f)
    if k == 'xiaoqing':                # 長髮外緣改成自然的弧線，不要直切
        for sg, P in ((-1, [(134, 318), (112, 480), (108, 590), (84, 700), (78, 800), (52, 925)]), (1, [(1092, 318), (1112, 480), (1116, 590), (1140, 700), (1146, 800), (1170, 925)])):
            c = [(P[max(0, i - 1)], P[i]) for i in range(len(P))]
            t = np.linspace(0, 1, 60); xs = np.interp(t, np.linspace(0, 1, 6), [a for a, _ in P]); ys = np.interp(t, np.linspace(0, 1, 6), [b for _, b in P]); xs = np.convolve(np.pad(xs, 6, mode='edge'), np.ones(13) / 13, 'valid')
            L = list(zip(xs, ys)); out = [(u + sg * 26, v) for u, v in L]; inn = [(u - sg * 34, v) for u, v in L]
            keep = im
            def f(q):
                q.polygon([(u * 2, v * 2) for u, v in L + out[::-1]], fill=WALL); q.polygon([(u * 2, v * 2) for u, v in L + inn[::-1]], fill=(243, 238, 212)); q.line([(u * 2, v * 2) for u, v in L], fill=(126, 112, 74), width=14, joint='curve')
            im = soft2(im, f); col = Image.new('L', (W, HT), 0); ImageDraw.Draw(col).polygon([(0, 772), (380, 742), (380, 920), (0, 920)] if sg < 0 else [(1216, 850), (800, 742), (800, 920), (1216, 920)], fill=0)
            sw = np.array(keep).astype(int); teal = (sw[..., 1] > sw[..., 0] + 22) | (sw.max(2) < 60); teal[:800] = False       # 毛衣不要被蓋到
            yy, xx = np.mgrid[:HT, :W]; u = xx if sg < 0 else W - 1 - xx; teal |= (yy < 197 + u * 1.12) & (yy < 420)           # 耳朵在頭髮前面，不要切到
            im = Image.composite(keep, im, Image.fromarray(teal).convert('L').filter(ImageFilter.MaxFilter(5)))
            d.line(L, fill=255, width=74)
    if k == 'peishan':
        q = ImageDraw.Draw(im); q.polygon([(0, 380), (78, 380), (62, 640), (18, 790), (0, 800)], fill=WALL); d.line([(100, 200), (92, 420), (74, 640), (36, 860)], fill=255, width=60); d.line([(1112, 200), (1122, 420), (1140, 640), (1172, 860)], fill=255, width=70)
    if k == 'xinyi':
        a = np.array(im); yy, xx = np.mgrid[:HT, :W]; w = (a.min(2) > 150) & (yy > 690) & (yy < 800) & (((xx > 395) & (xx < 482)) | ((xx > 762) & (xx < 835)))
        im.paste(WALL, (0, 0), Image.fromarray(w).convert('L').filter(ImageFilter.MaxFilter(3))); d.ellipse((385, 680, 462, 800), fill=255); d.ellipse((758, 680, 845, 800), fill=255)
    return im, m

HAIR = dict(boyu='messy dark brown hair, thick eyebrows', yawen='blunt bangs, full bangs covering forehead and eyebrows', zhiwei='thick red eyebrows, bald head, red mohawk', shuhao='short black bangs, thick eyebrows', junhong='short bangs, eyebrows')
def topgen(k, i):
    im, m = tall0(k); look = LOOK[k].replace('black hair', HAIR[k].split(',')[0]) if k == 'boyu' else LOOK[k].replace('black hair, ', '') if k == 'zhiwei' else LOOK[k]
    mm.sample_cn(im, mm.lineart(im), f'{STY}, {look}, {HAIR.get(k, "detailed hair, eyebrows")}, front view, looking at viewer, closed mouth', f'{NEG}, {"eyebrows, frown, angry" if k == "yawen" else ""}, open mouth, hat, hair ornament, horns, white outline', seed(k, i) + 77, TOPD.get(k, .45), m, .55).save(B / f'{k}_top_{i}.png')
TOPD = dict(yawen=.6)
TOPP = dict(xiaoqing=2, yawen=2, boyu=1, xinyi=2)                              # 上半部採用的種子
_tall = {}
def tall(k):
    """新畫布的 done（1216×920）"""
    if k not in _tall:
        im, m = tall0(k); g = Image.open(B / f'{k}_top_{TOPP.get(k, 0)}.png').convert('RGB'); im = Image.composite(g, im, m.filter(ImageFilter.GaussianBlur(6)))
        a = np.array(im).astype(float); air = np.abs(np.array(tall0(k)[0]).astype(int) - WALL).max(2) < 6; n = np.abs(a - WALL).max(2); q = np.clip(((62 if k == 'meihua' else 34) - n) / 10, 0, 1) * np.array(Image.fromarray(air).convert('L').filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(2))) / 255.
        if k == 'boyu': a[np.array(Image.fromarray(np.abs(np.array(tall0(k)[0]).astype(int) - WALL).max(2) < 6).convert('L').filter(ImageFilter.MinFilter(23))) > 0] = WALL      # 頭髮外一條多餘的線
        _tall[k] = Image.fromarray(np.clip(a + (np.array(WALL) - a) * q[..., None], 0, 255).astype(np.uint8))
    return _tall[k]
def base(k): return tall(k).crop((0, UP, W, HT))

# done 圖上實際的瞳孔中心（左右眼 x、y），量出來的
EYE = dict(boyu=(424, 790, 142), jiahao=(414, 820, 170), junhong=(430, 794, 158), shuhao=(424, 794, 150), wenbin=(416, 796, 64), xiaoqing=(434, 800, 178),
           yating=(434, 784, 175), yawen=(424, 810, 165), zhihao=(420, 794, 164), zhiwei=(430, 806, 149), zonghan=(422, 800, 166))
# 打哈欠時要另外擦掉的眼尾睫毛：(x, y, 半徑, 顏色；None＝膚色)
_H = (243, 238, 214)
CLEAN = dict(junhong=[(302, 114, 36, None), (924, 114, 36, None)], shuhao=[(294, 110, 36, None), (918, 110, 36, None)], zhihao=[(300, 108, 38, None), (916, 108, 38, None)],
             xiaoqing=[(300, 128, 30, _H), (936, 128, 30, _H)], jiahao=[(290, 96, 34, None), (944, 96, 34, None)],
             zonghan=[(310, 110, 34, None), (910, 110, 34, None)], zhiwei=[(320, 100, 26, None), (916, 100, 26, None)])
# 個別調整：(代號, 表情) → dict(den=重畫幅度, …)
TW = {('xiaoqing', 'wince'): dict(den=.4), ('zhiwei', 'wince'): dict(den=.1), ('yating', 'wince'): dict(den=.34), ('wenbin', 'puff'): dict(den=.16), ('wenbin', 'glance'): dict(amp=52, den=.26), ('yating', 'glance'): dict(r=(60, 60), den=.24), ('xiaoqing', 'glance'): dict(r=(59, 64), den=.24), ('jiahao', 'glance'): dict(r=(62, 62), den=.24), ('xiaoqing', 'shut'): dict(den=.4), ('yating', 'shut'): dict(den=.36), ('guanting', 'talk'): dict(den=.2), ('meihua', 'talk'): dict(den=.2), ('yongfu', 'talk'): dict(den=.2, dep=66), ('daming', 'talk'): dict(den=.22, dep=60), }
# 閉眼時整塊擦掉的範圍（離瞳孔中心：外側、內側、上、下）；沒列的用預設
SHUT = dict(xiaoqing=(112, 100, 74, 84), yating=(122, 100, 84, 96), boyu=(118, 100, 88, 108), yawen=(142, 108, 112, 104), wenbin=(108, 92, 88, 88), jiahao=(142, 104, 92, 80), zhiwei=(128, 112, 74, 96), zhihao=(134, 104, 84, 90))
def wipe(im, hole, box):
    """hole 裡的像素用周圍顏色一圈一圈補滿"""
    x0, y0, x1, y1 = box; a = np.array(im).astype(float); r = a[y0:y1, x0:x1]; bad = hole[y0:y1, x0:x1].copy()
    while bad.any():
        g = np.pad((~bad).astype(float), 1); v = np.pad(r * (~bad)[..., None], ((1, 1), (1, 1), (0, 0))); n = sum(np.roll(g, q, (0, 1)) for q in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)))[1:-1, 1:-1]
        c = sum(np.roll(v, q, (0, 1)) for q in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)))[1:-1, 1:-1]; e = bad & (n > 0)
        if not e.any(): break
        r[e] = c[e] / n[e][:, None]; bad &= ~e
    a[y0:y1, x0:x1] = r; return Image.fromarray(a.astype(np.uint8))

def scraps(im, box, cut, ref):
    """眼睛擦掉後，留在外圍、原本和眼睛相連的線條碎塊（睫毛、雙眼皮）→ 遮罩"""
    x0, y0, x1, y1 = [int(v) for v in box]; a = np.array(im).astype(int)[y0:y1, x0:x1]; dark = (np.abs(a - np.array(ref)).max(2) > 26); inn = cut[y0:y1, x0:x1]; dark &= ~inn
    hh, ww = dark.shape; seen = np.zeros_like(dark); out = np.zeros((HT, W), bool)
    for sy, sx in zip(*np.where(dark)):
        if seen[sy, sx]: continue
        st = [(sy, sx)]; seen[sy, sx] = True; c = []; edge = False
        while st:
            y, x = st.pop(); c.append((y, x)); edge |= y in (0, hh - 1) or x in (0, ww - 1)
            for v, u in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= v < hh and 0 <= u < ww and dark[v, u] and not seen[v, u]: seen[v, u] = True; st.append((v, u))
        if not edge and len(c) < 2600:
            q = np.array(c); out[q[:, 0] + y0, q[:, 1] + x0] = True
    return out

WIPE = dict(xiaoqing=[(292, 276, 350, 352), (892, 276, 960, 352)], yating=[(280, 270, 332, 352), (890, 270, 942, 352)], zonghan=[(270, 298, 302, 332), (908, 298, 944, 332)])      # 頭髮上的睫毛，另外補掉
# 嗆咳：眉頭中心的 y（新畫布）；雅雯的眉毛藏在瀏海後面，另外畫
BROW = dict(boyu=116, junhong=134, shuhao=158, wenbin=74, xiaoqing=244, yating=188, zhihao=140, zhiwei=152, zonghan=142, jiahao=218)
def wince_sketch(k, im, g):
    im, m = shut_sketch(k, im, g, False); ey = g['ey'] + UP; d = ImageDraw.Draw(m); line = (27, 42, 32) if k == 'jiahao' else INK
    hair = k in ('xiaoqing', 'yating', 'zonghan')      # 眉毛被瀏海蓋住，不變形，只加眉間皺紋
    if hair: d.rounded_rectangle((560, 120, 656, 200) if k == 'zonghan' else (560, 225, 656, 390), 30, fill=255)
    elif k in BROW:                    # 眉頭往中間、往下壓
        by = BROW[k]; a = np.array(im).astype(float); yy, xx = np.mgrid[:HT, :W].astype(float); u, v = xx.copy(), yy.copy(); ry, dn = (58, 36) if k == 'boyu' else (44, 22) if k == 'zonghan' else (74, 36)
        for sg in (-1, 1): q = np.clip(1 - ((xx - 608 - sg * 112) / 150) ** 2 - ((yy - by - 14) / ry) ** 2, 0, 1) ** 2; u += sg * 20 * q; v -= dn * q
        i, j = np.clip(u, 0, W - 2).astype(int), np.clip(v, 0, HT - 2).astype(int); f, h = (np.clip(u, 0, W - 2) - i)[..., None], (np.clip(v, 0, HT - 2) - j)[..., None]
        im = Image.fromarray((a[j, i] * (1 - f) * (1 - h) + a[j, i + 1] * f * (1 - h) + a[j + 1, i] * (1 - f) * h + a[j + 1, i + 1] * f * h).astype(np.uint8)); d.rounded_rectangle((346, max(0, by - 66), 870, by + 82), 50, fill=255)
    else: d.rounded_rectangle((330, 128, 886, 250), 40, fill=255)
    def f(q):
        def stroke(P, w):              # 中間粗、兩端細
            P = [(1 - t) ** 2 * np.array(P[0]) + 2 * t * (1 - t) * np.array(P[1]) + t * t * np.array(P[2]) for t in np.linspace(0, 1, 40)]
            for i, p in enumerate(P): r = w * (.28 + .72 * math.sin(math.pi * min(1, .12 + i / 39 * .8))); q.ellipse((p[0] * 2 - r, p[1] * 2 - r, p[0] * 2 + r, p[1] * 2 + r), fill=line)
        for sg, ex in ((-1, g['L']), (1, g['R'])):
            X = lambda t: ex + sg * t; ap = (X(-64), ey + 20)
            stroke([(X(82), ey - 26), (X(20), ey - 12), ap], 17); stroke([(X(74), ey + 58), (X(14), ey + 44), ap], 13)         # ＞＜
            for y0, y1, x1 in ((4, -8, 122), (18, 20, 126), (32, 48, 120)): stroke([(X(96), ey + y0), (X(108), ey + (y0 + y1) / 2), (X(x1), ey + y1)], 6)   # 眼尾皺紋
            mid = {'xiaoqing': 352, 'yating': 256, 'zonghan': 150}.get(k, BROW.get(k, 190)); stroke([(608 + sg * 20, mid - 10), (608 + sg * 14, mid + 12), (608 + sg * 12, mid + 40)], 10)      # 眉間直紋
            if k == 'yawen': stroke([(608 + sg * 236, 158), (608 + sg * 150, 146), (608 + sg * 52, 206)], 15)
    im = soft2(im, f); return im, m.filter(ImageFilter.GaussianBlur(4))

def shut_sketch(k, im, g, lid=True):
    """擦掉整個眼睛（含睫毛、雙眼皮線），畫一條往下彎的閉眼線；新畫布座標"""
    ey = g['ey'] + UP; O, I, U, D = SHUT.get(k, (134, 100, 92, 88)); base_c = skin(im, (380, 334, 440, 384) if k == 'wenbin' else (500, 524, 540, 556)); boxes = []; keep = im
    def f(d):
        for bx, by, br, bc in () if clean or k in ('xiaoqing',) else CLEAN.get(k, ()): d.ellipse(z(bx - br, by + UP - br, bx + br, by + UP + br), fill=bc or base_c)
        for sg, ex in ((-1, g['L']), (1, g['R'])):
            if clean: continue
            x0, x1 = sorted((ex + sg * O, ex - sg * I)); d.rounded_rectangle(z(x0, ey - U, x1, ey + D), 110, fill=base_c); boxes.append((x0 - 8, ey - U - 8, x1 + 8, ey + D + 8))
        if clean is not None and not clean: return
        for sg, ex in ((-1, g['L']), (1, g['R'])):
            ex += sg * 6; hw = min(O, 118) * .8
            arc = [(ex + hw * v, ey + 30 - 32 * v * v) for v in np.linspace(-1, 1, 40)]; low = [(u, v + 15 * math.sin(math.pi * i / 39) ** .8) for i, (u, v) in enumerate(arc)]
            d.polygon([(u * 2, v * 2) for u, v in arc + low[::-1]], fill=INK); d.line([(u * 2, v * 2) for u, v in arc], fill=INK, width=11, joint='curve')
            if k in ('xiaoqing', 'yating', 'yawen'):
                for v, n in ((.97, 20), (.76, 17)): d.line(z(ex + sg * hw * v, ey + 32 - 32 * v * v, ex + sg * (hw * v + n), ey + 46 - 32 * v * v), fill=INK, width=9)
    clean = False; filled = soft2(im, f); cut = np.zeros((HT, W), bool)
    for x0, y0, x1, y1 in list(boxes): cut[max(0, int(y0) + 14):int(y1) - 14, int(x0) + 14:int(x1) - 14] = True
    ring = np.zeros((HT, W), bool)
    for x0, y0, x1, y1 in boxes: ring |= scraps(filled, (x0 - 34, max(0, y0 - 26), x1 + 34, y1 + 26), np.zeros((HT, W), bool), base_c)
    ring = np.array(Image.fromarray(ring).convert('L').filter(ImageFilter.MaxFilter(7))) > 0
    for b in WIPE.get(k, ()): t = Image.new('L', (W, HT), 0); ImageDraw.Draw(t).ellipse(b, fill=255); ring |= np.array(t) > 0
    im = wipe(filled, ring, (150, 0, 1066, 520)); clean = True; out = soft2(im, f) if lid else im
    m = Image.new('L', (W, HT), 0); d = ImageDraw.Draw(m)
    for b in boxes: d.rounded_rectangle(b, 58, fill=255)
    for bx, by, br, _ in CLEAN.get(k, ()): d.ellipse((bx - br - 8, by + UP - br - 8, bx + br + 8, by + UP + br + 8), fill=255)
    m = Image.fromarray(np.maximum(np.array(m), np.array(Image.fromarray(ring).convert('L').filter(ImageFilter.MaxFilter(9)))))
    return out, m.filter(ImageFilter.GaussianBlur(5))

# 鼓頰：臉頰圓心離中線、圓心 y、橫半徑、縱半徑、輪廓線粗細（和各人臉部輪廓線一致）
PUFF = dict(shuhao=(196, 402, 122, 98, 13), yawen=(190, 402, 120, 98, 12), zhihao=(204, 404, 122, 100, 12), zhiwei=(204, 404, 122, 100, 15), zonghan=(190, 402, 118, 98, 12), junhong=(182, 402, 116, 96, 12), wenbin=(0, 0, 0, 0, 11), jiahao=(0, 0, 0, 0, 20))
def flood(ok, sy, sx):
    out = np.zeros_like(ok); st = [(sy, sx)]; out[sy, sx] = True; hh, ww = ok.shape
    while st:
        y, x = st.pop()
        for v, u in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if 0 <= v < hh and 0 <= u < ww and ok[v, u] and not out[v, u]: out[v, u] = True; st.append((v, u))
    return out
def mor(m, n):
    """n>0 膨脹、n<0 侵蝕（圓角）"""
    q = Image.fromarray(m).convert('L').filter(ImageFilter.GaussianBlur(abs(n) / 1.6)); q = np.array(q); return q > (14 if n > 0 else 241)
def aa(m, blur=1.1): return Image.fromarray(m).convert('L').filter(ImageFilter.GaussianBlur(blur))

def push(im, dx, cy, rx, ry, amp, up=0):
    """兩側往外推（平滑變形，線條保持連續）"""
    def w(xx, yy):
        u, v = xx.copy(), yy.copy()
        for sg in (-1, 1): q = np.clip(1 - ((xx - 608 - sg * dx) / rx) ** 2 - ((yy - cy) / ry) ** 2, 0, 1) ** 2; u -= sg * amp * q; v += up * q
        return u, v
    return warp(im, w)

def puff_sketch(k, im):
    x, y, _ = mouth(k); dx, cy, rx, ry, lw = PUFF.get(k, (180, 402, 114, 96, 11)); orc = k in ORC; tint = lambda c, t: tuple(min(255, int(q * t)) for q in c)
    if k == 'jiahao':                  # 唇線不動；只有唇線外側的臉頰往外鼓，和下顎同一條輪廓
        c = skin(im, (590, 460, 650, 490)); line = (27, 42, 32); a = np.array(im).astype(int); yy, xx = np.mgrid[:H, :W]; dx, cy, rx, ry = 262, 386, 122, 98
        ok = (a.mean(2) > 100) & (a[..., 1] >= a[..., 0] - 12) & (yy > 210) & (yy < 600) & (np.abs(xx - 608) < 390); face = flood(ok, 470, 608)
        cream = np.abs(a - np.array([232, 227, 200])).max(2) < 30
        for q in range(288, 470, 14):
            for sg in (-1, 1):
                w = [u for u in range(608 + sg * 120, 608 + sg * 372, sg) if cream[q, u]]
                if len(w) > 8 and not face[q, w[len(w) // 2]]: face |= flood(ok & (np.abs(xx - 608) < 372), q, w[len(w) // 2])
        ov = np.zeros((H, W), bool); up2 = ov.copy()
        for sg in (-1, 1): ov |= ((xx - 608 - sg * dx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1; up2 |= ((xx - 608 - sg * (dx - 8)) / rx) ** 2 + ((yy - cy + 30) / ry) ** 2 <= 1
        face = mor(mor(face, 9), -9); near = mor(ov, 26); u = (mor(mor(face | ov, 18), -18) | face | ov) & near; o = a.astype(float)
        def put(m, col, b=1.0):
            nonlocal o
            q = np.array(aa(m, b))[..., None] / 255.; o = o * (1 - q) + np.array(col, float) * q
        fresh = u & ~mor(face, 1); put(fresh, c); put(ov & ~up2 & fresh, tint(c, .8), 1.3); put(mor(face, 6) & ~face & u, line, .8)     # 唇線外側留一條細線
        put(mor(u, 19) & ~u & ~mor(face, 8) & near, line, .9); s = Image.fromarray(np.clip(o, 0, 255).astype(np.uint8))
        s = soft(s, lambda d: [d.ellipse(z(608 + sg * 346 - 20, 352, 608 + sg * 346 + 20, 372), fill=tint(c, 1.17)) for sg in (-1, 1)])
        return s, [(186, 262, 470, 506), (746, 262, 1030, 506)]
    if k == 'wenbin':                  # 鬍子完全不動；顴骨到鬍子上緣的臉頰往外鼓出臉的輪廓
        c = skin(im, (400, 150, 440, 200)); dx, cy, rx, ry = 318, 284, 122, 96
        def f(d):
            for sg in (-1, 1):
                pt = lambda t, e=0: ((608 + sg * (dx + rx * math.cos(t))) * 2, (cy + ry * math.sin(t) - e) * 2); d.polygon([pt(t) for t in np.linspace(0, 6.28, 90)], fill=c)
                lo = np.linspace(-.1, 2.75, 50); d.polygon([pt(t) for t in lo] + [pt(t, 34 * math.sin((t + .1) / 2.85 * math.pi)) for t in lo[::-1]], fill=tint(c, .8))
                P = [pt(t) for t in np.linspace(-1.15, 2.55, 60)]; d.line(P, fill=INK, width=22, joint='curve'); [d.ellipse((u - 12, v - 12, u + 12, v + 12), fill=INK) for u, v in (P[0], P[-1])]
                d.ellipse(z(608 + sg * (dx + 6) - 30, 226, 608 + sg * (dx + 6) + 30, 252), fill=tint(c, 1.12))
                d.arc(z(608 + sg * 128 - 34, 372, 608 + sg * 128 + 34, 462), *((115, 245) if sg > 0 else (-65, 65)), fill=INK, width=18)      # 嘴角鼓線
        s = soft(im, f); return s, [(608 - dx - rx - 24, cy - ry - 20, 608 - dx + rx + 24, cy + ry + 24), (608 + dx - rx - 24, cy - ry - 20, 608 + dx + rx + 24, cy + ry + 24), (462, 360, 754, 474)]
    c = skin(im, (560, 455, 656, 490)); a = np.array(im).astype(int); yy, xx = np.mgrid[:H, :W]
    ok = (a.mean(2) > 118) & (yy > 300) & (yy < 580) & (np.abs(xx - 608) < 372); face = flood(ok, 470, 608) | flood(ok, 380, 608)
    if k in ('boyu', 'yawen'): pass
    ov = np.zeros((H, W), bool)
    for sg in (-1, 1): ov |= ((xx - 608 - sg * dx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1
    face = mor(mor(face, 12), -12)                                                            # 補掉嘴、鼻孔等小洞
    u = (face | ov) & (yy > 300); u = mor(mor(u, 15), -15) | face | ov                         # 接合處補成圓滑
    pad = lw; ring = mor(u, pad) & ~u; cheek = mor(ov, 40) & u
    o = a.astype(float); new = mor(u, 1) & ~mor(face, -6) & (yy > 338)                         # 舊輪廓線蓋成膚色
    lay = lambda m, col, b=1.1: np.array(aa(m, b))[..., None] / 255., 
    def put_c(m, col, b=1.0):
        nonlocal o
        q = np.array(aa(m, b))[..., None] / 255.; o = o * (1 - q) + np.array(col, float) * q
    put_c(new, c)
    up2 = np.zeros((H, W), bool)
    for sg in (-1, 1): up2 |= ((xx - 608 - sg * (dx - 6)) / (rx + 4)) ** 2 + ((yy - cy + 24) / ry) ** 2 <= 1
    low = ov & ~up2 & (yy > cy); put_c(low, tint(c, .85), 1.4)      # 下緣陰影
    put_c(ring & (yy > 336), INK, .9)
    s = Image.fromarray(np.clip(o, 0, 255).astype(np.uint8)); t = c
    def f(d):
        for sg in (-1, 1): d.ellipse(z(608 + sg * (dx + 36) - 25, cy - 48, 608 + sg * (dx + 36) + 25, cy - 26), fill=tint(c, 1.1))
        e = 172 if orc else 112; d.rectangle(z(x - e, y - 46, x + e, y + 62), fill=t); cr = 116 if orc else 84
        for sg in (-1, 1): d.arc(z(x + sg * cr - 30, y - 34, x + sg * cr + 30, y + 40), *((115, 245) if sg > 0 else (-65, 65)), fill=tint(c, .5), width=15)
        if orc:
            for sg in (-1, 1): q = z(x + sg * 26, y + 4, x + sg * 44, y - 40, x + sg * 60, y + 9); d.polygon(q, fill=(244, 240, 226)); d.line(q, fill=INK, width=15, joint='curve')
            d.line(z(x - 64, y + 11, x - 24, y + 1, x + 24, y + 1, x + 64, y + 11), fill=INK, width=19, joint='curve')
        else: d.line(z(x - 28, y + 6, x - 10, y - 1, x + 10, y - 1, x + 28, y + 6), fill=INK, width=19, joint='curve')
    s = soft(s, f); s = Image.composite(im, s, Image.fromarray(yy < 322).convert('L').filter(ImageFilter.GaussianBlur(2)))
    if k in ('boyu', 'yawen'):         # 鏡框在臉頰前面
        fr = (a.max(2) < 62) & (yy < 352) & (np.abs(xx - 608) < 372); e = EYE[k]; dd = np.minimum(np.hypot(xx - e[0] + 14, yy - e[2] - 6), np.hypot(xx - e[1] - 14, yy - e[2] - 6)); s = Image.composite(im, s, aa(fr & (dd < 200), .8))
    return s, [(608 - dx - rx - 30, 300, 608 + dx + rx + 30, 590)]

def expr(k, name, i, dry=False):
    im = base(k); g = geo(k); x, y, hw = mouth(k)
    if k in EYE: g.update(zip(('L', 'R', 'ey'), EYE[k]))
    t = TW.get((k, name), {})
    add = neg = ''
    if name == 'talk':
        a, b = hw * (1 if k not in ORC else .8), t.get('dep', 44 if k == 'mingzhe' else 52 if k in LIZ else 50)
        s = open_mouth(k, im, a, b); e = 116 if k in EXTRA and k not in LIZ + ORC + BEARD else a + 26; m = ell([(x - e, y - 36, x + e, y + b + 18)]); den = .32
        if k == 'jiahao': s, m = liz_mouth(im, 66); den = .18
        add, neg = 'talking, small open mouth, simple anime mouth, dark mouth interior', 'closed mouth, tongue out, lips, lipstick, pink lips, shouting, extra teeth, fangs, two mouths'
    if name == 'yawn':                 # 只有張開的嘴；閉眼在 shut，遊戲把兩塊疊起來
        # 手會遮住嘴的左下半，所以嘴要很大：約 x 530–690、y 381–521（舊座標）
        liz = k in LIZ; a, top, bot = (100, 520, 618) if liz else (82, 384, 522) if k in BEARD else (80, 381, 521); cx = 612 if liz else 610; my2 = top + (bot - top) * .42
        cc = (232, 227, 200); c = skin(im, (560, 455, 656, 490))
        def f(d):
            if liz:                    # 下顎往下掉
                P = [(cx + 146 * math.cos(t), 510 + 152 * math.sin(t)) for t in np.linspace(.02, math.pi - .02, 60)]; d.polygon([(u * 2, v * 2) for u, v in P], fill=cc); d.line([(u * 2, v * 2) for u, v in P], fill=(27, 42, 32), width=26, joint='curve')
            elif k not in ORC + BEARD: d.ellipse(z(x - 75, y - 24, x + 75, y + 30), fill=c)
            pts = [(cx + a * math.copysign(abs(math.cos(t)) ** .9, math.cos(t)), my2 + ((bot - my2) if math.sin(t) > 0 else (my2 - top) * (.35 if liz else 1)) * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 100)]
            d.polygon([(u * 2, v * 2) for u, v in pts], fill=(112, 44, 44))
            q = [(cx + a * .66 * math.cos(t), bot - (bot - top) * .2 + (bot - top) * .17 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 60)]; d.polygon([(u * 2, v * 2) for u, v in q], fill=TONGUE)
            d.line([(u * 2, v * 2) for u, v in pts + pts[:2]], fill=INK, width=15, joint='curve')
        s = soft(im, f)
        if liz:                        # 吻部和上唇線照原樣，只有下顎往下掉
            q = Image.new('L', (W, H), 0); ImageDraw.Draw(q).polygon([(400, 440), (820, 440), (742, 500), (716, 531), (690, 531), (608, 516), (540, 531), (506, 528), (480, 500)], fill=255); s = Image.composite(im, s, q.filter(ImageFilter.GaussianBlur(1.5)))
        den = .28; m = ell([(cx - 172, 490, cx + 172, 680)] if liz else [(cx - a - 24, top - 20, cx + a + 24, bot + 18)])
        if k == 'jiahao': s, m = liz_mouth(im, 104); den = .18
        add, neg = '(yawning:1.3), (wide open mouth:1.2), dark mouth interior', 'closed mouth, tears, lips, tongue out, fangs, extra teeth, two mouths, screaming'
    if name == 'shut':
        s, m = shut_sketch(k, tall(k), g); den = .3
        add, neg = '(closed eyes:1.5), smooth eyelids, simple clean face', 'open eyes, eyeballs, iris, tears, extra lines, wrinkles, double eyelid, glitter'
    if name == 'wince':
        s, m = wince_sketch(k, tall(k), g); den = .2
        add, neg = '(eyes tightly shut:1.4), (wincing:1.3), furrowed brow, > <', 'open eyes, eyeballs, iris, tears, smile, relaxed, sleeping'
    if name == 'puff':                 # 直接畫出圓鼓的臉頰（外弧線＋下緣陰影），嘴縮小，再輕度重畫
        s, boxes = puff_sketch(k, im); m = Image.new('L', (W, H), 0); [ImageDraw.Draw(m).rounded_rectangle(q, 60, fill=255) for q in boxes]; m = m.filter(ImageFilter.GaussianBlur(6)); den = .16
        add, neg = '(puffed cheeks:1.4), round full cheeks, holding food in mouth, tiny closed mouth', 'water, sweat, drops, spots, freckles, mole, wrinkles, lips, pink lips, open mouth, teeth, smile, tongue, kiss, square jaw'
    if name == 'glance':
        # 先把瞳孔整顆搬過去、原位置補眼白，再輕度重畫接縫；最後用底稿的低頻顏色校正，眼珠顏色才會和 done 一致
        amp = t.get('amp', 34); rx, ry = t.get('r', (61, 74)); a = np.array(im).astype(float); o = a.copy()
        yy, xx = np.mgrid[:H, :W]; white = (a.max(2) - a.min(2) < 23) & (a.min(2) > 150)
        def inside(cx, e=0): return ((xx - cx) / (rx + e)) ** 2 + ((yy - g['ey']) / (ry + e)) ** 2 <= 1
        for ex in (g['L'], g['R']):
            old, new = inside(ex, 9), inside(ex + amp)
            for q in range(max(0, int(g['ey'] - ry - 9)), int(g['ey'] + ry) + 10):
                side = np.r_[int(ex - 112):int(ex - rx), int(ex + rx):int(ex + 112)]; side = side[white[q, side]]
                if len(side) > 2:                                             # 這一列有眼白才搬（上眼線那幾列不動）
                    o[q, old[q] & ~new[q]] = np.median(a[q, side], 0)
                    c = np.where(new[q] & (old[q] | white[q]))[0]; o[q, c] = a[q, c - amp]
        eyeball = np.zeros((H, W), bool); irisn = np.zeros((H, W), bool)
        for ex in (g['L'], g['R']): eyeball |= inside(ex, 50); irisn |= inside(ex + amp, 4)
        m = ell([(ex - 100, g['ey'] - 84, ex + 134, g['ey'] + 86) for ex in (g['L'], g['R'])], 6)
        big = Image.fromarray(o.astype(np.uint8)); s = Image.composite(big.filter(ImageFilter.GaussianBlur(1.1)), im, m)
        den, add, neg = .34, '(looking to the side:1.3), sideways glance, clean eyes, white sclera', 'looking at viewer, closed eyes, cross-eyed, sparkling eyes, extra pupils'
    s.save(B / f'{k}_{name}_sk.png'); m.save(B / f'{k}_{name}_mask.png')
    if dry: return
    den = t.get('den', den) + (.06 if i % 2 else 0)
    pos = f'{STY}, {LOOK[k]}, front view, {add}'; n = f'{NEG}, {neg}'
    if s.height == H:                  # 一律在新畫布上重畫，模型看得到整張臉
        q = tall(k).copy(); q.paste(s, (0, UP)); s = q; q = Image.new('L', (W, HT), 0); q.paste(m, (0, UP)); m = q
    im = mm.sample(s, pos, n, seed(k, i) + 1000 * EXPRS.index(name), den, m)
    if name == 'glance':
        lo = lambda q: np.array(q.filter(ImageFilter.GaussianBlur(9))).astype(float)
        big = np.zeros((HT, W), bool); big[UP:] = irisn; w = np.array(Image.fromarray(big).convert('L').filter(ImageFilter.GaussianBlur(3)))[..., None] / 255.
        a = np.array(im).astype(float); a += (lo(s) - lo(im)) * w                       # 顏色校正只在新的眼珠上
        big[:] = False; big[UP:] = eyeball & ~irisn; big &= (a.min(2) > 168) & (a.max(2) - a.min(2) < 26); w = np.array(Image.fromarray(big).convert('L').filter(ImageFilter.GaussianBlur(1.5)))[..., None] / 255.
        a = a * (1 - w * .85) + np.array([238, 238, 241.]) * w * .85                     # 眼白抹乾淨
        im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    im.save(B / f'{k}_{name}_{i}.png')

PICK = dict(junhong=1, meiling=1, yating=1, zonghan=1, xiaoqing=2, huiru=6, xiulan=2, jiaming=2, meihui=1, mingzhe=1, peishan=2, wanting=1, xinyi=1, yaqi=1, yijun=1, yizhen=1)                            # done 採用的種子
PX = {('xiaoqing', 'wince'): 2, ('zhiwei', 'wince'): 2, **{(k, 'puff'): 4 for k in KEYS if k not in NOEX}, ('shuhao', 'puff'): 6, ('jiahao', 'puff'): 11, ('wenbin', 'puff'): 10, ('yawen', 'puff'): 6, ('zhiwei', 'puff'): 6, ('jiahao', 'yawn'): 4, ('jiahao', 'talk'): 4, ('yating', 'yawn'): 2, ('yating', 'shut'): 3, ('wenbin', 'glance'): 3, ('xiaoqing', 'glance'): 2, ('jiahao', 'glance'): 3, ('yating', 'glance'): 3, ('zhihao', 'talk'): 2, ('guanting', 'talk'): 3, ('meihua', 'talk'): 2, ('yongfu', 'talk'): 2, ('daming', 'talk'): 2, ('boyu', 'glance'): 1, ('junhong', 'glance'): 1, ('zhihao', 'glance'): 1}                              # (代號, 表情) → 採用的種子

def fin(k, name):
    """縮成 660×500；只留差異明顯的地方，其餘和 done 完全相同 → (圖, 差異外框)"""
    dn = tall(k).resize(SAVE2, Image.LANCZOS)
    if name == 'done': return dn, None
    e = Image.open(B / f'{k}_{name}_{PX.get((k, name), 0)}.png').convert('RGB'); m = Image.open(B / f'{k}_{name}_mask.png').convert('L')
    if e.height == H: q = tall(k).copy(); q.paste(e, (0, UP)); e = q               # 第一輪的圖是舊畫布
    if m.height == H: q = Image.new('L', (W, HT), 0); q.paste(m, (0, UP)); m = q
    e = e.resize(SAVE2, Image.LANCZOS); m = np.array(m.resize(SAVE2, Image.LANCZOS)) / 255.
    a, b = np.array(dn).astype(float), np.array(e).astype(float); m[m < .02] = 0
    d = (np.abs(b - a).max(2) * m) > 22
    d = np.array(Image.fromarray(d).convert('L').filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MaxFilter(11)).filter(ImageFilter.GaussianBlur(2.5))) / 255.
    d[d < .02] = 0; q = np.minimum(d, np.clip(m * 1.5, 0, 1))[..., None]
    o = np.round(a * (1 - q) + b * q).astype(np.uint8); ys, xs = np.where((o != np.array(dn)).any(2))
    return Image.fromarray(o), [int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)]

def put(a, b, box):
    """遊戲裡的疊法：把 b 的差異塊貼到 a"""
    x, y, w, h = box; a = a.copy(); a.paste(b.crop((x, y, x + w, y + h)), (x, y)); return a

def pick():
    """全部 32 位一次輸出（新尺寸），並做 overview.png、puff200.png"""
    keys = KEYS + EXTRA; bx = {}; t = (330, 250); cols = ('done', 'talk', 'puff', 'glance', 'shut', 'wince', 'yawn', 'shut＋yawn'); res = {}
    for k in keys:
        for n in cols[:2] if k in NOEX else cols[:7]:
            im, b = fin(k, n); res[k, n] = im
            if b: bx.setdefault(k, {})[n] = b
    o = Image.new('RGB', (70 + t[0] * 8, t[1] * len(keys)), 'white'); d = ImageDraw.Draw(o)
    for r, k in enumerate(keys):
        d.text((6, r * t[1] + 120), k, fill='black')
        if k not in NOEX: res[k, cols[7]] = put(res[k, 'shut'], res[k, 'yawn'], bx[k]['yawn'])
        for c, n in enumerate(cols):
            if (k, n) not in res: continue
            if c < 7: res[k, n].save(OUT / f'{k}_{n}.png')
            o.paste(res[k, n].resize(t, Image.LANCZOS), (70 + c * t[0], r * t[1]))
    (OUT / 'boxes.json').write_text(json.dumps(bx, indent=1)); o.save(B / 'overview.png')
    ks = [k for k in keys if k not in NOEX]; o = Image.new('RGB', (6 * 210, 4 * 175), 'white'); d = ImageDraw.Draw(o)     # 上排 done、下排 puff，寬 200
    for i, k in enumerate(ks):
        x, y = i % 6 * 210 + 5, i // 6 * 350; d.text((x, y), k, fill='black')
        for j, n in enumerate(('done', 'puff')): o.paste(res[k, n].resize((200, 152), Image.LANCZOS), (x, y + 14 + j * 156))
    o.save(B / 'puff200.png')

def sheet(name, keys=KEYS):
    fs = [(k, f) for k in keys for f in sorted(B.glob(f'{k}_{name}_?.png'))]; t = (608, 368); n = 3
    o = Image.new('RGB', (t[0] * n, t[1] * math.ceil(len(fs) / n)), 'white'); d = ImageDraw.Draw(o)
    for j, (k, f) in enumerate(fs):
        x, y = j % n * t[0], j // n * t[1]; o.paste(Image.open(f).convert('RGB').resize(t, Image.LANCZOS), (x, y)); d.text((x + 6, y + 4), f.stem, fill='yellow')
    o.save(B / f'sheet_{name}.png'); print(o.size)

if __name__ == '__main__':
    B.mkdir(parents=True, exist_ok=True); OUT.mkdir(parents=True, exist_ok=True)
    a = sys.argv[1:]; st = 0
    if '--from' in a: j = a.index('--from'); st = int(a[j + 1]); a = a[:j] + a[j + 2:]
    if a[0] == 'done':
        for i in (st, st + 1):
            for k in (EXTRA if a[1:] == ['extra'] else a[1:]) or KEYS: done(k, i); print(k, i, flush=True)
        sheet('done')
    if a[0] == 'top':
        for k in a[1:] or KEYS + EXTRA: topgen(k, st); print(k, 'top', st, flush=True)
    if a[0] == 'expr':
        for i in (st, st + 1):
            for n in (EXPRS if a[1] == 'all' else a[1].split(',')):
                for k in (EXTRA if a[2:] == ['extra'] else a[2:]) or KEYS:
                    if n != 'talk' and k in NOEX: continue
                    expr(k, n, i); print(k, n, i, flush=True)
    if a[0] == 'sheet': sheet(a[1], a[2:] or KEYS + EXTRA)
    if a[0] == 'pick': pick()

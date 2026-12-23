# 漫畫特寫格：13 位病人的臉（喝完藥、說話、含著、打哈欠、張望）
# 做法：立繪裁臉放大 → sample_cn 重畫成 done；其他表情在 done 大圖上先粗畫（或變形）再局部重畫，
#       縮成 660×400 後只貼回有變的地方，其餘像素和 done 完全相同（遊戲只存差異小塊）。
# 用法（先開 ComfyUI）：
#   py -3.10 tools/art/faces.py done [代號…]            產生 done 候選（每位 2 個種子，--from 起始編號）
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
EXPRS = ('talk', 'puff', 'yawn', 'glance')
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
        w = (l < 125) & (l > 26) & (a[..., 2] - a[..., 0] > -14) & (yy < 560) & (((xx < 262) & (yy < 200)) | ((xx > 950) & (yy < 200)) | (yy < 95) & ((xx < 300) | (xx > 915)) | (yy > 470) & (yy < 545) & ((xx < 468) | (xx > 762)))
        w = np.array(Image.fromarray(w).convert('L').filter(ImageFilter.GaussianBlur(1.2)))[..., None] / 255.; im = Image.fromarray(np.clip(a + np.array([26, 8, -10.]) * w, 0, 255).astype(np.uint8))
    if k == 'xiaoqing':                # 長髮外緣有立繪留下的鋸齒缺口，直接修直
        def f(d):
            for sg, p, q in ((-1, (124, 200), (86, 712)), (1, (1111, 208), (1157, 715))):
                h = [(p[0] - sg * 16, p[1]), (q[0] - sg * 16, q[1])]; w = [(p[0] + sg * 16, p[1]), (q[0] + sg * 16, q[1])]
                for l, c, n in ((w, WALL, 30), (h, (243, 238, 212), 26), ([p, q], (126, 112, 74), 7)): d.line([(x * 2, y * 2) for x, y in l], fill=c, width=n * 2)
        im = soft(im, f)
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

def tall0(k):
    """新畫布的底稿與重畫範圍"""
    lo = base0(k); src = crop(k, UP); top = match(src.crop((0, UP, W, UP + 260)), lo.crop((0, 0, W, 260)), src)
    im = top.copy(); im.paste(lo, (0, UP)); ey = UP + (EYE[k][2] if k in EYE else geo(k)['ey'])
    cut = max(UP + 14, min(ey - 92, UP + 90)); sm = Image.new('L', (W, HT), 0); ImageDraw.Draw(sm).rectangle((0, 0, W, UP + 16), fill=255)
    im = Image.composite(top, im, sm.filter(ImageFilter.GaussianBlur(7)))
    m = Image.new('L', (W, HT), 0); ImageDraw.Draw(m).rectangle((0, 0, W, cut), fill=255)
    return im, m

# done 圖上實際的瞳孔中心（左右眼 x、y），量出來的
EYE = dict(boyu=(424, 790, 142), jiahao=(414, 820, 170), junhong=(430, 794, 158), shuhao=(424, 794, 150), wenbin=(416, 796, 64), xiaoqing=(434, 800, 178),
           yating=(434, 784, 175), yawen=(424, 810, 165), zhihao=(420, 794, 164), zhiwei=(430, 806, 149), zonghan=(422, 800, 166))
# 打哈欠時要另外擦掉的眼尾睫毛：(x, y, 半徑, 顏色；None＝膚色)
_H = (243, 238, 214)
CLEAN = dict(junhong=[(302, 114, 36, None), (924, 114, 36, None)], shuhao=[(294, 110, 36, None), (918, 110, 36, None)], zhihao=[(300, 108, 38, None), (916, 108, 38, None)],
             xiaoqing=[(300, 128, 30, _H), (936, 128, 30, _H)], jiahao=[(290, 96, 34, None), (944, 96, 34, None)],
             zonghan=[(310, 110, 34, None), (910, 110, 34, None)], zhiwei=[(320, 100, 26, None), (916, 100, 26, None)])
# 個別調整：(代號, 表情) → dict(den=重畫幅度, …)
TW = {('guanting', 'talk'): dict(den=.2), ('meihua', 'talk'): dict(den=.2), ('yongfu', 'talk'): dict(den=.2, dep=66), ('daming', 'talk'): dict(den=.22, dep=60), ('shuhao', 'yawn'): dict(den=.3, lash=()), ('xiaoqing', 'yawn'): dict(den=.48), ('wenbin', 'puff'): dict(den=.24, amp=80, dx=235), ('jiahao', 'puff'): dict(den=.2, amp=84, dx=184)}
def expr(k, name, i, dry=False):
    im = base(k); g = geo(k); x, y, hw = mouth(k)
    if k in EYE: g.update(zip(('L', 'R', 'ey'), EYE[k]))
    t = TW.get((k, name), {})
    add = neg = ''
    if name == 'talk':
        a, b = hw * (1 if k not in ORC else .8), t.get('dep', 44 if k == 'mingzhe' else 52 if k in LIZ else 50)
        s = open_mouth(k, im, a, b); e = 116 if k in EXTRA and k not in LIZ + ORC + BEARD else a + 26; m = ell([(x - e, y - 36, x + e, y + b + 18)]); den = .32
        add, neg = 'talking, small open mouth, simple anime mouth, dark mouth interior', 'closed mouth, tongue out, lips, lipstick, pink lips, shouting, extra teeth, fangs, two mouths'
    if name == 'yawn':
        a, b = t.get('hw', 112 if k in LIZ else 78 if k in ORC else 66), t.get('dep', 78 if k in LIZ else 98)
        s = open_mouth(k, im, a, b); den = .4; ew, eh = t.get('eye', (130, 120) if k == 'yawen' else (114, 98) if k == 'boyu' else (108, 84) if k in ('xiaoqing', 'wenbin') else (128, 90))
        def f(d):
            for bx, by, br, bc in CLEAN.get(k, ()): d.ellipse(z(bx - br, by - br, bx + br, by + br), fill=bc or skin(im, (500, 340, 540, 372)))
            for sg, ex in ((-1, g['L']), (1, g['R'])):
                ey = g['ey']; ex += sg * t.get('ox', 8); c = skin(im, (380, 150, 440, 200) if k == 'wenbin' else (500, 340, 540, 372))
                d.ellipse(z(ex - ew, ey - eh, ex + ew, ey + eh), fill=c)
                arc = [(ex + 92 * v, ey + 34 - 30 * v * v) for v in np.linspace(-1, 1, 40)]                     # 閉眼：往下彎的眼皮，中間粗兩端細
                low = [(u, v + 13 * math.sin(math.pi * i / 39)) for i, (u, v) in enumerate(arc)]
                d.polygon([(u * 2, v * 2) for u, v in arc + low[::-1]], fill=INK); d.line([(u * 2, v * 2) for u, v in arc], fill=INK, width=9)
                for v, n in t.get('lash', ((.98, 20), (.8, 17))):                                                              # 外側兩根睫毛
                    d.line(z(ex + sg * 92 * v, ey + 34 - 30 * v * v, ex + sg * (92 * v + n), ey + 34 - 30 * v * v + 11), fill=INK, width=8)
        s = soft(s, f); m = ell([(ex + sg * 8 - ew - 14, g['ey'] - eh - 10, ex + sg * 8 + ew + 14, g['ey'] + eh + 12) for sg, ex in ((-1, g['L']), (1, g['R']))] + [(bx - br - 8, by - br - 8, bx + br + 8, by + br + 8) for bx, by, br, _ in CLEAN.get(k, ())] + [(x - a - 28, y - 34, x + a + 28, y + b + 16)])
        add, neg = '(yawning:1.3), (closed eyes:1.5), (wide open mouth:1.2), sleepy, dark mouth interior', 'open eyes, eyeballs, iris, closed mouth, tears, lips, tongue out, fangs, extra teeth, two mouths, screaming'
    if name == 'puff':
        liz = k in LIZ; amp, dx = t.get('amp', 30 if k not in LIZ + BEARD else 70 if k in BEARD else 78), t.get('dx', 200 if liz else 250 if k in BEARD else 222); rx, ry = (135, 135) if liz else (155, 118); cy = y - 70 if liz else y - 40 if k in BEARD else y
        def w(xx, yy):
            u, v = xx.copy(), yy.copy()
            for sg in (-1, 1):
                cx = x + sg * dx; q = np.clip(1 - ((xx - cx) / rx) ** 2 - ((yy - cy) / ry) ** 2, 0, 1) ** 2; u -= sg * amp * q; v -= amp * .1 * q
            return u, v
        src = soft(im, lambda d: d.ellipse(z(500, 366, 740, 456), fill=skin(im, (590, 460, 650, 490)))) if k == 'jiahao' else im
        s = warp(src, w)
        if k == 'jiahao':              # 鼻孔不跟著變形
            nm = Image.new('L', (W, H), 0); ImageDraw.Draw(nm).ellipse((486, 350, 752, 452), fill=255); s = Image.composite(im, s, nm.filter(ImageFilter.GaussianBlur(7)))
        if k not in LIZ + BEARD + ORC:
            c = skin(im, (x - 40, y + 45, x + 40, y + 70))
            def f(d):
                d.ellipse(z(x - 75, y - 24, x + 75, y + 30), fill=c); d.line(z(x - 30, y + 3, x - 12, y - 2, x + 12, y - 2, x + 30, y + 3), fill=INK, width=14, joint='curve')
                for sg in (-1, 1): d.arc(z(x + sg * 100 - 40, y - 50, x + sg * 100 + 40, y + 46), *((120, 200) if sg > 0 else (-20, 60)), fill=tuple(int(q * .72) for q in c), width=8)
            s = soft(s, f)
        else:                          # 蜥蜴、鬍子、獠牙：外框變化不明顯，加鼓起的弧線
            p = {'wenbin': (222, 268, 56)}.get(k)
            c = skin(im, (400, 150, 440, 200) if k == 'wenbin' else (500, 340, 540, 372)); sh = tuple(int(q * .72) for q in c); lt = tuple(min(255, int(q * 1.07) + 6) for q in c)
            def f(d):
                if not p: return
                for sg in (-1, 1):
                    cx, cy2, q = x + sg * p[0], p[1], p[2]; d.arc(z(cx - q, cy2 - q * .8, cx + q, cy2 + q * .8), *((90, 250) if sg > 0 else (-70, 90)), fill=INK if k == 'jiahao' else sh, width=11)
            s = soft(s, f)
        m = ell([(x - dx - rx, cy - ry - 5, x + dx + rx, cy + ry + 12)]); den = .28
        add, neg = '(puffed cheeks:1.2), full cheeks, closed mouth', 'water, sweat, drops, spots, freckles, mole, wrinkles, lips, pink lips, open mouth, teeth, smile, tongue, kiss, duck lips'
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
        m = ell([(ex - 100, g['ey'] - 84, ex + 134, g['ey'] + 86) for ex in (g['L'], g['R'])], 6)
        big = Image.fromarray(o.astype(np.uint8)); s = Image.composite(big.filter(ImageFilter.GaussianBlur(1.1)), im, m)
        den, add, neg = .34, '(looking to the side:1.3), sideways glance, clean eyes, white sclera', 'looking at viewer, closed eyes, cross-eyed, sparkling eyes, extra pupils'
    s.save(B / f'{k}_{name}_sk.png'); m.save(B / f'{k}_{name}_mask.png')
    if dry: return
    den = t.get('den', den) + (.06 if i % 2 else 0)
    pos = f'{STY}, {LOOK[k]}, front view, {add}'; n = f'{NEG}, {neg}'
    im = mm.sample(s, pos, n, seed(k, i) + 1000 * EXPRS.index(name), den, m)
    if name == 'glance':
        lo = lambda q: np.array(q.filter(ImageFilter.GaussianBlur(9))).astype(float)
        im = Image.fromarray(np.clip(np.array(im) + lo(s) - lo(im), 0, 255).astype(np.uint8))
    im.save(B / f'{k}_{name}_{i}.png')

PICK = dict(junhong=1, meiling=1, yating=1, zonghan=1, xiaoqing=2, huiru=6, xiulan=2, jiaming=2, meihui=1, mingzhe=1, peishan=2, wanting=1, xinyi=1, yaqi=1, yijun=1, yizhen=1)                            # done 採用的種子
PX = {('zhihao', 'talk'): 2, ('guanting', 'talk'): 3, ('meihua', 'talk'): 2, ('yongfu', 'talk'): 2, ('daming', 'talk'): 2, ('junhong', 'puff'): 1, ('zonghan', 'puff'): 1, ('shuhao', 'yawn'): 2, ('jiahao', 'puff'): 8, ('wenbin', 'puff'): 2, ('boyu', 'glance'): 1, ('junhong', 'glance'): 1, ('zhihao', 'glance'): 1}                              # (代號, 表情) → 採用的種子

def fin(k, name):
    """縮成 660×400；只留差異明顯的地方，其餘和 done 完全相同 → (圖, 差異外框)"""
    dn = base(k).resize(SAVE, Image.LANCZOS)
    if name == 'done': return dn, None
    e = Image.open(B / f'{k}_{name}_{PX.get((k, name), 0)}.png').convert('RGB').resize(SAVE, Image.LANCZOS)
    m = np.array(Image.open(B / f'{k}_{name}_mask.png').resize(SAVE, Image.LANCZOS)) / 255.
    a, b = np.array(dn).astype(float), np.array(e).astype(float); m[m < .02] = 0
    d = (np.abs(b - a).max(2) * m) > 22
    d = np.array(Image.fromarray(d).convert('L').filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MaxFilter(11)).filter(ImageFilter.GaussianBlur(2.5))) / 255.
    d[d < .02] = 0; q = np.minimum(d * 1.0, np.clip(m * 1.5, 0, 1))[..., None]
    o = np.round(a * (1 - q) + b * q).astype(np.uint8); ys, xs = np.where((o != np.array(dn)).any(2))
    return Image.fromarray(o), [int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)]

def pick(keys=None):
    keys = keys or KEYS + EXTRA; bx = {}; t = (330, 200); cols = ('done',) + EXPRS
    o = Image.new('RGB', (70 + t[0] * 5, t[1] * len(keys)), 'white'); d = ImageDraw.Draw(o)
    for r, k in enumerate(keys):
        d.text((6, r * t[1] + 90), k, fill='black')
        for c, n in enumerate(cols):
            if c > 1 and k in NOEX or not (B / f'{k}_{n}_{(PICK.get(k, 0) if n == "done" else PX.get((k, n), 0))}.png').exists(): continue
            im, b = fin(k, n); im.save(OUT / f'{k}_{n}.png'); o.paste(im.resize(t, Image.LANCZOS), (70 + c * t[0], r * t[1]))
            if b: bx.setdefault(k, {})[n] = b
    (OUT / 'boxes.json').write_text(json.dumps(bx, indent=1)); o.save(B / 'overview.png')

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
    if a[0] == 'expr':
        for i in (st, st + 1):
            for n in (EXPRS if a[1] == 'all' else a[1].split(',')):
                for k in (EXTRA if a[2:] == ['extra'] else a[2:]) or KEYS:
                    if n != 'talk' and k in NOEX: continue
                    expr(k, n, i); print(k, n, i, flush=True)
    if a[0] == 'sheet': sheet(a[1], a[2:] or KEYS + EXTRA)
    if a[0] == 'pick': pick(a[1:])

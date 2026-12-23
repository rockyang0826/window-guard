# 窗口守門人：給藥窗口的場景背景（bg.png 1280×444、counter.png 1280×116）
# 做法：程式畫底稿（窗、長椅的位置要對得上遊戲座標）→ 本機模型重畫 → 調暗、降對比。
# 目前採用第二版：py -3.10 tools/art/bg.py final2（過程圖不在時先跑 gen r1、r2、r4）；final 是第一版
# 用法（先開 ComfyUI）：
#   py -3.10 tools/art/bg.py sketch
#   py -3.10 tools/art/bg.py gen r1        產生一輪的候選圖到 tools/build/art/bg/
#   py -3.10 tools/art/bg.py comp 檔名…     候選圖調色後疊上立繪、飲水機，合成遊戲畫面
import sys, io, pathlib
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import make_manga as mm
ROOT = HERE.parent.parent
BUILD = ROOT / 'tools/build/art/bg'; OUT = HERE / 'out'
S = 2.4; W, H = 1536, 536          # 生成尺寸：邏輯 640×222 的 2.4 倍（高多 3px，最後裁掉）
INK = (45, 42, 38)

def sketch():
    """底稿：座標都是遊戲的 640×280 邏輯座標"""
    im = Image.new('RGB', (W, H), (78, 60, 52)); d = ImageDraw.Draw(im)
    R = lambda x0, y0, x1, y1, c, o=None, w=0: d.rectangle([x0*S, y0*S, x1*S, y1*S], fill=c, outline=o, width=w)
    # 夜空（上深下淺）與三層高樓
    for y in range(int(10*S), int(130*S)):
        k = (y/S-10)/120; d.line([(20*S, y), (620*S, y)], fill=tuple(int(a+(b-a)*k) for a, b in zip((22, 34, 42), (58, 70, 72))))
    rnd = np.random.RandomState(12)
    for hmin, hmax, col, lit in ((55, 100, (36, 52, 60), .10), (25, 62, (28, 42, 50), .22)):
        x = 20
        while x < 620:
            w = rnd.randint(24, 52); h = rnd.randint(hmin, hmax)
            if 235 < x+w/2 < 405: h *= .72                    # 中央（臉的後面）放低
            x1 = min(620, x+w); R(x, 130-h, x1, 130, col)
            for yy in np.arange(130-h+6, 126, 7):
                for xx in np.arange(x+4, x1-5, 6):
                    if rnd.rand() < lit*(.5 if 235 < xx < 405 else 1): R(xx, yy, xx+2.6, yy+3.4, (214, 158, 92))
            x = x1+rnd.randint(0, 5)
    # 窗框、窗台、腰牆、地板
    F = (56, 43, 38)
    R(0, 0, 640, 10, F); R(0, 10, 20, 132, (70, 54, 47)); R(620, 10, 640, 132, (70, 54, 47))
    for x in (20, 228, 412, 620): R(x-3, 8, x+3, 132, F)
    R(14, 128, 626, 135, (104, 80, 67))
    R(0, 135, 640, 196, (84, 64, 56)); R(0, 194, 640, 199, F); R(0, 199, 640, 224, (62, 48, 42))
    # 長椅：椅背 y140–164、椅面 y166–176（疊上去的小人到 y171 為止）
    for a, b in ((26, 226), (414, 614)):
        R(a+4, 141, b-4, 162, (112, 82, 64), INK, 3); R(a, 166, b, 172, (136, 101, 78), INK, 3); R(a, 172, b, 177, (104, 76, 60), INK, 3)
        for x in (a+8, (a+b)//2-3, b-14): R(x, 177, x+6, 203, (66, 50, 43), INK, 3)
    return im

STY = 'masterpiece, best quality, amazing quality, anime screencap, anime background art, cel shading, clean thin dark lineart, flat colors, muted warm brown palette'
POS = ('no humans, scenery, indoors, clinic waiting room at night, straight-on view, large wide window, dark city skyline outside, distant skyscrapers with small lit windows, '
       'teal night sky, empty long wooden bench below the window, dark brown wall, dim warm lighting, simple background, flat front view')
NEG = ('1girl, 1boy, people, character, silhouette, text, sign, logo, watermark, clock, poster, rain, water drops, plants, lamp, lens flare, bright, daylight, sun, moon, '
       'photo, realistic, 3d, pixel art, jpeg artifacts, blurry, perspective, vanishing point, clutter, bed, train, vehicle')
# 輪次：[(檔名, 種子, denoise, controlnet 強度；None＝不用, 額外提示詞)]
ROUNDS = {
    'r1': [('t0', 11, 1.0, None, ''), ('t1', 12, 1.0, None, ''), ('i0', 21, .6, None, ''), ('i1', 22, .75, None, ''), ('c0', 31, .8, .35, ''), ('c1', 32, .7, .3, '')],
    'r2': [('city0', 41, .55, 'sketch', ''), ('city1', 42, .7, 'sketch', ''), ('city2', 43, .55, 'base', ''), ('city3', 44, .8, 'sketch', ''), ('ctr0', 51, .5, None, ''), ('ctr1', 52, .7, None, '')],
    'r4': [('v2c0', 71, .4, None, ''), ('v2c1', 72, .5, None, ''), ('v2c2', 73, .5, None, '')],
    'r3': [('ctr0', 61, .6, None, ''), ('ctr1', 62, .6, None, ''), ('ctr2', 63, .65, None, '')],
}
BASE = 'r1_i0.png'                 # 第 1 輪選中的構圖，之後只局部重畫
CITY = (f'{STY}, no humans, night city skyline, distant tall skyscrapers, many tiny warm orange lit windows in neat rows, dark teal silhouette buildings, teal night sky, atmospheric haze, flat front view')
def glass_mask():
    m = Image.new('L', (W, H), 0); d = ImageDraw.Draw(m)
    for a, b in ((56, 538), (556, 979), (999, 1486)): d.rectangle([a, 27, b, 300], fill=255)
    return m
def gen_city(f, seed, dn, start):
    """只重畫玻璃裡的夜景；start：從第 1 輪的圖（base）或底稿（sketch）開始"""
    b = Image.open(BUILD/BASE).convert('RGB'); m = glass_mask(); init = b.copy()
    if start == 'sketch': init.paste(sketch(), (0, 0), m)
    r = mm.sample(init, CITY, NEG, seed, dn, m); b.paste(r, (0, 0), m); b.save(f)
def gen_counter(f, seed, dn):
    """櫃台接在背景下面一起重畫（單獨一條太扁，模型畫不好），再裁出來"""
    b = Image.open(BUILD/BASE).convert('RGB').crop((0, 0, W, 533)); cv = Image.new('RGB', (W, 672)); cv.paste(b, (0, 0))
    cv.paste(counter().resize((W, 139), Image.LANCZOS), (0, 533)); m = Image.new('L', cv.size, 0); ImageDraw.Draw(m).rectangle([0, 533, W, 672], fill=255)
    r = mm.sample(cv, f'{STY}, no humans, front view of a long reddish-brown painted wooden reception counter, recessed wood panels, (visible wood grain texture:1.2), wood grain lines, thick smooth countertop edge, waiting room at night', NEG+', drawer, handle, knob, items', seed, dn, m)
    r.save(f)

def gen(r):
    BUILD.mkdir(parents=True, exist_ok=True); sk = sketch(); sk.save(BUILD/'sketch.png')
    for n, seed, dn, cn, ex in ROUNDS[r]:
        f = BUILD/f'{r}_{n}.png'
        if f.exists(): continue
        if n.startswith('city'): gen_city(f, seed, dn, cn); print('完成', f.name, flush=True); continue
        if n.startswith('v2c'): gen_counter2(f, seed, dn); print('完成', f.name, flush=True); continue
        if n.startswith('ctr'): gen_counter(f, seed, dn); print('完成', f.name, flush=True); continue
        init = Image.new('RGB', (W, H), (84, 64, 56)) if n[0] == 't' else sk
        pos = f'{STY}, {POS}{ex}'
        im = mm.sample(init, pos, NEG, seed, dn) if cn is None else mm.sample_cn(init, mm.lineart(init), pos, NEG, seed, dn, Image.new('L', (W, H), 255), cn)
        im.save(f); print('完成', f.name, flush=True)
    fs = [BUILD/f'{r}_{x[0]}.png' for x in ROUNDS[r]]; o = Image.new('RGB', (768*2, 268*((len(fs)+1)//2)))
    for i, f in enumerate(fs): o.paste(Image.open(f).resize((768, 268), Image.LANCZOS), (i%2*768, i//2*268))
    o.save(BUILD/f'{r}_sheet.png')

def amber(a):
    """高樓的窗燈偏黃綠，改成遊戲原本的琥珀色（#E0A458），明暗照舊；只動玻璃範圍"""
    y0, y1 = 20, 256; g = a[y0:y1]; w = np.clip((g[..., 0]-g[..., 2]-28)/45, 0, 1) * np.clip((g[..., 1]-75)/50, 0, 1)
    t = np.array([224, 164, 88.])[None, None] * (g.max(2, keepdims=True)/224)
    a[y0:y1] = g + (t-g)*w[..., None]; return a

def grade(im, bright=.88, contrast=.84, sat=.90, fix=True):
    """調暗、降對比，讓立繪和白色對話框跳出來；中央再柔化一點，加上櫃台上方的暖燈"""
    a = np.array(im.resize((1280, 447), Image.LANCZOS).crop((0, 0, 1280, 444)).convert('RGB')).astype(float)
    a = amber(a)
    if fix:                                                                         # 清掉 r2_city2 左邊一條沒有意義的亮線、右緣的雜點
        b = a[168:252, 172:194]; b[b.max(2) > 60] = np.median(a[190:245, 180:196].reshape(-1, 3), 0); a[:, 1274:] = a[:, 1273:1274]
    # 雨夜的霧氣：越靠近窗台越濃，高樓的黑降下來；中央（病人頭部兩側）再淡一點，燈才不會搶臉
    yy, xx = np.mgrid[20:256, 0:1280]; k = .10+.16*(yy-20)/236+.22*np.exp(-((xx-640)/210.)**2)*np.clip((yy-60)/80, 0, 1)
    pane = np.zeros((236, 1280)); pane[2:230] = 1
    for x0, x1 in ((0, 45), (449, 463), (817, 831), (1239, 1280)): pane[:, x0:x1] = 0
    a[20:256] += (np.array([52, 76, 80.])-a[20:256])*(k*pane)[..., None]
    g = a.mean(2, keepdims=True); a = g + (a-g)*sat
    m = np.array([70, 56, 50.]); a = m + (a*bright-m)*contrast
    yy, xx = np.mgrid[0:444, 0:1280]; r = np.hypot((xx-640)/520, yy/520)
    a += (np.array([242, 208, 164])-a)*(.09*np.clip(1-r, 0, 1))[..., None]      # 原本 bg(t) 的燈光漸層
    return Image.fromarray(a.clip(0, 255).astype('uint8'))

def counter():
    """櫃台正面：上緣深線、亮面、斜面、下半較深；中央 x270–370 留白給遞藥口"""
    im = Image.new('RGB', (1280, 116), (169, 67, 47)); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1280, 27], fill=(200, 85, 61)); d.rectangle([0, 4, 1280, 7], fill=(214, 106, 78))   # 檯面與受光邊
    d.rectangle([0, 0, 1280, 3], fill=INK); d.rectangle([0, 28, 1280, 30], fill=INK)
    d.rectangle([0, 31, 1280, 38], fill=(139, 52, 38))                              # 檯面投下的影子
    for x in range(0, 1280, 320):                                                    # 四片門板
        d.rectangle([x+20, 50, x+300, 104], fill=(178, 73, 52), outline=(110, 42, 32), width=2)
        d.line([(x+23, 53), (x+297, 53)], fill=(198, 92, 68), width=2); d.line([(x+319, 39), (x+319, 116)], fill=(110, 42, 32), width=2)
    d.rectangle([0, 112, 1280, 116], fill=(139, 52, 38))
    return im

AXIS = {'r3_ctr0': 617}
def counter_from(f):
    """模型畫的櫃台裁出來，保留線條與木紋，顏色拉回 #C8553D（檯面）／#A9432F（下半），補上緣深線"""
    im = Image.open(f).convert('RGB').crop((0, 533, W, 672)).resize((1280, 116), Image.LANCZOS)
    a = np.array(im).astype(float); L = a.mean(2); k = np.zeros_like(L); o = np.zeros_like(a)
    for y0, y1, c in ((0, 29, (200, 85, 61)), (29, 116, (174, 70, 50))):
        r = np.clip(L[y0:y1]/np.percentile(L[y0:y1], 60), 0, 1.12)[..., None]
        o[y0:y1] = np.array(INK)*.8 + (np.array(c)-np.array(INK)*.8)*np.clip((r+.05)/1.05, 0, 1.08)
    if AXIS.get(pathlib.Path(f).stem):                                              # 以中間那根柱子為軸，右半左右對稱（模型畫的柱距不齊）
        h = o[:, AXIS[pathlib.Path(f).stem]:][:, :640]; o = np.concatenate([h[:, ::-1], h], 1)
    im = Image.fromarray(o.clip(0, 255).astype('uint8')); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1280, 3], fill=INK); d.rectangle([0, 4, 1280, 7], fill=(214, 106, 78))
    return im

def dispenser(cv):
    """照 drawDispenser() 畫現況的飲水機（2 倍）"""
    X = 440; d = ImageDraw.Draw(cv); O = INK
    for x, y, w, h, c in ((X-2,130,48,92,O),(X,132,44,90,'#E9E4DA'),(X+34,132,10,90,'#CFC6B8'),(X+4,138,26,10,O),(X+5,139,24,8,'#588B8B'),(X+7,141,2,4,'#FFFDF8'),(X+11,141,2,4,'#FFFDF8'),
        (X+8,158,30,8,O),(X+9,159,13,6,'#5A9BB8'),(X+24,159,13,6,'#C8553D'),(X+18,166,8,6,O),(X+19,166,6,5,'#8C8577'),(X+2,214,40,3,O),(X+3,212,38,2,'#8C8577'),
        (X+4,92,36,40,O),(X+6,94,32,36,'#9FD3E6'),(X+9,98,5,26,'#C9E8F2'),(X+6,104,32,2,'#7FBFD6'),(X+14,128,16,4,O)):
        d.rectangle([x*2, y*2, (x+w)*2-1, (y+h)*2-1], fill=c)

CTR = None                          # 合成時用的櫃台圖；None＝底稿
def comp(bg, who='boyu', old_tint=False):
    """照 drawScene() 的順序合成 1280×560"""
    cv = Image.new('RGBA', (1280, 560)); cv.paste(bg, (0, 0)); L = lambda: Image.new('RGBA', cv.size)
    o = L(); d = ImageDraw.Draw(o)                                                   # 雨
    for i in range(70): x, y = (i*53) % 600+20, (i*37) % 120+10; d.rectangle([x*2, y*2, x*2+1, y*2+11], fill=(233, 243, 239, 71))
    cv.alpha_composite(o)
    for i, n in enumerate(('xiaoqing', 'junhong')):                                    # 排隊的人
        q = Image.open(mm.OUT/f'{n}.png').convert('RGBA').resize((88, 106), Image.LANCZOS)
        if old_tint:
            q.putalpha(q.getchannel('A').point(lambda v: int(v*.85))); cv.alpha_composite(q, ((34+i*48)*2, 236)); o = L(); ImageDraw.Draw(o).rectangle([(34+i*48)*2, 236, (34+i*48)*2+87, 341], fill=(59, 47, 42, 115)); cv.alpha_composite(o)
        else:                                                                        # 只壓暗人物本身
            c = Image.blend(q.convert('RGB'), Image.new('RGB', q.size, (59, 47, 42)), .45); c.putalpha(q.getchannel('A')); cv.alpha_composite(c, ((34+i*48)*2, 236))
    cv.alpha_composite(Image.open(mm.OUT/f'{who}.png').convert('RGBA').resize((320, 384), Image.NEAREST), (480, 72))
    o = L(); d = ImageDraw.Draw(o)
    for b in ((256, 0, 275, 463), (1004, 0, 1023, 463), (256, 0, 1023, 15)): d.rectangle(b, fill=(88, 139, 139, 230))
    cv.alpha_composite(o); cv.paste(counter_from(CTR) if CTR else counter(), (0, 444)); d = ImageDraw.Draw(cv)
    d.rectangle([540, 444, 739, 459], fill=INK); d.rectangle([548, 448, 731, 455], fill='#FFFDF8'); dispenser(cv)
    d.rectangle([784, 46, 1244, 184], fill='#FFFDF8', outline=INK, width=5)           # 對話框
    f = ImageFont.truetype('C:/Windows/Fonts/msjh.ttc', 28); d.text((806, 84), '晚安……今天有點累。', fill=INK, font=f)
    d.rectangle([28, 36, 372, 106], fill=(45, 42, 38), outline='#FFFDF8', width=4); d.rectangle([44, 80, 356, 94], fill='#588B8B')
    return cv.convert('RGB')

def show(names, tag):
    """合成大圖＋302×132 手機大小（原寸與放大 2 倍）"""
    for n in names:
        g = grade(Image.open(BUILD/f'{n}.png')); a, b = comp(g), comp(g, 'xiaoqing')
        o = Image.new('RGB', (1280, 560+280), (242, 208, 164)); o.paste(a, (0, 0)); m = b.resize((302, 132), Image.LANCZOS)
        o.paste(m, (10, 570)); o.paste(m.resize((604, 264), Image.LANCZOS), (330, 568))
        s = Image.open(ROOT/'tools/panels/xiaoqing_drink.png').convert('RGB').resize((330, 200)); o.paste(s, (944, 600)); o.save(BUILD/f'{tag}_comp_{n}.png')

# ---------- 第二版（獨立審查 6 分後的修改）----------
def fix_city(src):
    """局部修夜景（1536×536 座標）：去掉接縫線與被窗框切斷的燈；右側細長直燈換成一般窗燈"""
    k = 4; im = src.convert('RGB').resize((W*k, H*k), Image.LANCZOS); d = ImageDraw.Draw(im); D = (9, 17, 20)
    R = lambda x0, y0, x1, y1, c: d.rectangle([x0*k, y0*k, x1*k, y1*k], fill=c)
    for b in ((210, 207, 231, 211), (210, 207, 216, 301), (970, 250, 980.5, 301), (1482, 212, 1486.5, 255), (1016, 224, 1062, 301), (1062, 189, 1111, 301), (1232, 178, 1251, 301), (1348, 176, 1363, 301), (1429, 195, 1461, 301)): R(*b, D)
    Y, A = (226, 200, 124), (240, 178, 104)
    def win(x, y, n, c, w=7, h=11, g=2.5):
        for i in range(n): R(x+i*(w+g), y, x+i*(w+g)+w, y+h, c)
    for x, y, n, c in ((1022, 230, 2, Y), (1022, 256, 2, Y), (1048, 256, 1, A), (1022, 282, 1, Y), (1041, 282, 2, Y), (1070, 200, 2, Y), (1094, 200, 1, A), (1070, 228, 1, Y), (1084, 228, 2, Y), (1070, 256, 3, Y), (1094, 283, 1, Y),
                       (1235, 180, 1, A), (1226, 222, 2, A), (1236, 268, 1, Y), (1349, 182, 1, A), (1338, 222, 2, A), (1345, 252, 1, Y), (1334, 280, 2, Y), (1430, 206, 2, Y), (1454, 232, 1, A), (1430, 256, 3, Y), (1441, 281, 2, Y)): win(x, y, n, c)
    out = src.convert('RGB').copy(); im = im.resize((W, H), Image.LANCZOS)
    m = Image.new('L', (W, H), 0); q = ImageDraw.Draw(m)
    for b in ((206, 206, 233, 302), (968, 248, 981, 302), (1480, 210, 1487, 257), (1012, 187, 1112, 302), (1222, 176, 1252, 302), (1330, 174, 1364, 302), (1427, 193, 1463, 302)): q.rectangle(b, fill=255)
    out.paste(im, (0, 0), m); a = np.array(out)                                     # 漏到窗框上的燈光碎點：換成旁邊的窗框色
    for y0, y1, x0, x1, ref in ((301, 307, 50, 1486, a[304, 60]), (250, 302, 980, 992, a[240, 988])):
        b = a[y0:y1, x0:x1]; b[b.astype(int).max(2) > 78] = ref
    return Image.fromarray(a)

TOP, LIP = 18, 33                    # 檯面 y3–18、前緣 y18–33（1280×116 座標）
POST = (10, 318, 640, 962, 1270)     # 柱子中心
def counter2(seed=5):
    """第二版底稿：略俯視的檯面＋前緣＋門板，全寬都有淡木紋（每塊板的紋路各自隨機，不對稱）"""
    k = 2; rnd = np.random.RandomState(seed); im = Image.new('RGB', (1280*k, 116*k), (169, 67, 47)); d = ImageDraw.Draw(im)
    R = lambda x0, y0, x1, y1, c: d.rectangle([x0*k, y0*k, x1*k, y1*k], fill=c)
    def grain(x0, y0, x1, y1, n, c, w=2, amp=1.2, calm=False):
        for _ in range(n):
            L = rnd.uniform(60, 260); a = rnd.uniform(x0-40, x1-30); y = rnd.uniform(y0+2, y1-2); f, ph = rnd.uniform(.012, .03), rnd.uniform(0, 6)
            pts = [(x*k, (y+amp*np.sin(x*f+ph)+amp*.5*np.sin(x*f*2.7+ph))*k) for x in np.arange(max(x0, a), min(x1, a+L), 4) if not (calm and 530 < x < 750)]
            pts = [p for p in pts if y0*k+2 < p[1] < y1*k-2]
            for p, q in zip(pts, pts[1:]):
                if q[0]-p[0] < 12*k: d.line([p, q], fill=c, width=w)
    R(0, 0, 1280, TOP, (222, 122, 92)); grain(0, 3, 1280, TOP, 60, (204, 102, 74), calm=True); R(0, 3, 1280, 5, (206, 106, 78)); R(0, 0, 1280, 2, INK)
    R(0, TOP, 1280, LIP, (194, 84, 61)); grain(0, TOP, 1280, LIP, 40, (174, 70, 50)); R(0, TOP, 1280, TOP+1.5, (238, 150, 120)); R(0, LIP, 1280, LIP+1.5, INK)
    grain(0, 44, 1280, 114, 130, (152, 57, 40)); R(0, LIP+2, 1280, LIP+9, (134, 50, 37))
    for x in POST:
        R(x-15, LIP+2, x+15, 116, (180, 74, 53))
        for i in range(5):
            y0 = rnd.uniform(44, 70); xx = x-11+i*5.3; d.line([((xx+np.sin(t*.09+x+i)*1.3)*k, t*k) for t in np.arange(y0, y0+rnd.uniform(25, 45), 3)], fill=(156, 60, 42), width=2)
        R(x-15, LIP+2, x+15, LIP+9, (142, 54, 40))
        for e in (x-15, x+15): R(e-.7, LIP+2, e+.7, 116, (84, 36, 29))
    for a, b in zip(POST, POST[1:]):                                              # 門板的凹框
        R(a+27, 50, b-27, 51.2, (104, 42, 33)); R(a+27, 107, b-27, 108.2, (196, 94, 70)); R(a+27, 50, a+28.2, 108, (104, 42, 33)); R(b-28.2, 50, b-27, 108, (196, 94, 70))
    return im.resize((1280, 116), Image.LANCZOS)

def gen_counter2(f, seed, dn):
    b = Image.open(BUILD/BASE).convert('RGB').crop((0, 0, W, 533)); cv = Image.new('RGB', (W, 672)); cv.paste(b, (0, 0))
    cv.paste(counter2().resize((W, 139), Image.LANCZOS), (0, 533)); m = Image.new('L', cv.size, 0); ImageDraw.Draw(m).rectangle([0, 533, W, 672], fill=255)
    mm.sample(cv, f'{STY}, no humans, long reddish-brown wooden reception counter, slightly from above, visible countertop surface, front edge, recessed wood panels, (subtle wood grain:1.1), waiting room at night', NEG+', drawer, handle, knob, items, orange', seed, dn, m).save(f)

def desat(im, k=.87):
    """第二版：紅色飽和度降約 13%，明度不變"""
    a = np.array(im).astype(float); g = a @ np.array([.299, .587, .114]); return Image.fromarray((g[..., None]+(a-g[..., None])*k).clip(0, 255).astype('uint8'))
def counter2_from(f):
    """模型圖取明暗與線條，顏色照底稿的分層（檯面、前緣、正面）拉回主色系"""
    if f is None: return desat(counter2())
    a = np.array(Image.open(f).convert('RGB').crop((0, 533, W, 672)).resize((1280, 116), Image.LANCZOS)).astype(float); L = a.mean(2); o = np.zeros_like(a); K = np.array(INK)*.8
    for y0, y1, c in ((0, TOP+1, (220, 118, 88)), (TOP+1, LIP, (196, 85, 62)), (LIP, 116, (172, 69, 49))):
        r = np.clip(L[y0:y1]/np.percentile(L[y0:y1], 60), 0, 1.12)[..., None]; r = np.where(r < 1, 1-(1-r)*np.interp(r, [.45, .65], [1, .55]), r)   # 木紋淡一點，輪廓線照舊
        if y0 == 0: r[:, 535:745] = 1+(r[:, 535:745]-1)*.3                          # 遞藥口那段保持單純
        o[y0:y1] = K+(np.array(c)-K)*np.clip((r+.05)/1.05, 0, 1.08)
    im = Image.fromarray(o.clip(0, 255).astype('uint8')); ImageDraw.Draw(im).rectangle([0, 0, 1280, 2], fill=INK); return desat(im)

def show2(tag, ctr):
    """第二版合成：夜景已修、新櫃台"""
    global counter_from, CTR
    g = grade(fix_city(Image.open(BUILD/'r2_city2.png')), fix=False); c = counter2_from(ctr); old = counter_from; counter_from = lambda f: c; CTR = True
    a, b = comp(g), comp(g, 'xiaoqing'); counter_from = old; o = Image.new('RGB', (1280, 840), (242, 208, 164)); o.paste(a, (0, 0)); m = b.resize((302, 132), Image.LANCZOS)
    o.paste(m, (10, 570)); o.paste(m.resize((604, 264), Image.LANCZOS), (330, 568)); o.paste(Image.open(ROOT/'tools/panels/xiaoqing_drink.png').convert('RGB').resize((330, 200)), (944, 600)); o.save(BUILD/f'{tag}_comp.png'); return g, c

if __name__ == '__main__':
    c, a = sys.argv[1], sys.argv[2:]
    if c == 'sketch': sketch().save(BUILD/'sketch.png')
    if c == 'gen': gen(a[0])
    if c == 'final2':                      # 第二版採用：r2_city2（局部修）＋ r4_v2c1
        g, k = show2('r5', BUILD/'r4_v2c1.png'); g.save(OUT/'bg.png'); k.save(OUT/'counter.png')
        for n in ('bg', 'counter'): b = io.BytesIO(); Image.open(OUT/f'{n}.png').save(b, 'WEBP', quality=82, method=6); print(n, Image.open(OUT/f'{n}.png').size, f'{len(b.getvalue())/1024:.0f} KB')
    if c == 'final':                       # 採用：夜景 r2_city2、櫃台 r3_ctr0
        OUT.mkdir(exist_ok=True); grade(Image.open(BUILD/'r2_city2.png')).save(OUT/'bg.png'); counter_from(BUILD/'r3_ctr0.png').save(OUT/'counter.png')
        for n in ('bg', 'counter'):
            for fmt, q in (('WEBP', 82), ('JPEG', 80)):
                b = io.BytesIO(); Image.open(OUT/f'{n}.png').save(b, fmt, quality=q, **({'method': 6} if fmt == 'WEBP' else {'optimize': True})); print(n, fmt, q, f'{len(b.getvalue())/1024:.0f} KB')
    if c == 'comp' and ':' in a[0]: a[0], CTR = a[0].split(':'); CTR = BUILD/f'{CTR}.png'
    if c == 'comp': show(a[1:], a[0])

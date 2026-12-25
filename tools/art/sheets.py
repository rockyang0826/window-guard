# Banana 3（Gemini 網頁）重畫的漫畫格：原始整張圖 → 單格成品（tools/art/cells/，640×480）
#   主要 11 位：3×3 九格（K9）；其他病人：四格（K4）；場景：S_cup 2×2、S_desk 3×3
#   杯底、加水兩種場景有手和袖子：袖子刻意畫成草綠色，另外輸出遮罩（紅＝皮膚、綠＝衣服），遊戲依病人換色
# 用法：py -3.10 tools/art/sheets.py [名稱…]    原始圖在 tools/build/banana/raw/（不提交），成品要提交
import sys, json, pathlib
import numpy as np
from PIL import Image, ImageFilter
HERE = pathlib.Path(__file__).resolve().parent; RAW = HERE.parent / 'build' / 'banana' / 'raw'; OUT = HERE / 'cells'
OUT.mkdir(exist_ok=True); SIZE = (640, 480)
K9 = ['done', 'talk', 'glance', 'puff', 'yawn', 'cough', 'scratch', 'drink', 'own']; K4 = ['done', 'talk', 'drink', 'own']
MOOD = ['normal', 'happy', 'nervous', 'impatient', 'angry']   # 立繪前五欄；第六欄依 ports.json（puff、sleepy、drunk）
PORT = HERE / 'ports'
def cut(im, c, r, n, m):
    """切出第 r 列第 c 欄；往內縮 2 px，避免帶到隔壁格的邊"""
    w, h = im.width / c, im.height / r; x, y = n % c * w, n // c * h if m is None else m * h
    return im.crop((round(x) + 2, round(y) + 2, round(x + w) - 2, round(y + h) - 2)).resize(SIZE, Image.LANCZOS)
def save(im, n, q=92): im.save(OUT / f'{n}.webp', quality=q, method=6)
def mask(im, kind):
    """草綠色的布＝綠、膚色＝紅；去掉小雜點、邊緣柔化。kind 限定範圍：杯底排除杯內和背景，加水只留右側的手"""
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(1))).astype(float); R, G, B = a[..., 0], a[..., 1], a[..., 2]
    y, x = np.mgrid[0:SIZE[1], 0:SIZE[0]]
    cloth = (G > R * 1.02) & (G > B * 1.12) & (G > 28)
    skin = (R > G * 1.12) & (G > B * 1.06) & (R > 105) & (R - B > 38) & (R - B < 150)
    if kind == 'cup':
        inside = (x - 320) ** 2 + (y - 229) ** 2 < 172 ** 2; skin &= ~inside & (x < 600); cloth = (cloth | ((x > 520) & (G > R * 1.25))) & ~inside
    else: skin &= (x > 225) & (x < 520) & (y > 225) & (y < 412) & ~((x > 485) & (y < 310)); cloth &= (x > 475) & (y > 305)
    # 布和手之間的深綠線條也算布（換色後才不會留橄欖綠邊）
    near = np.asarray(Image.fromarray((cloth * 255).astype('uint8')).filter(ImageFilter.MaxFilter(9))) > 0
    cloth |= near & ~skin & (G > B * 1.04) & (G >= R * .86) & (R + G + B < 330) & (~inside if kind == 'cup' else True)
    f = lambda m: Image.fromarray((m * 255).astype('uint8')).filter(ImageFilter.MedianFilter(7)).filter(ImageFilter.GaussianBlur(.8))
    return Image.merge('RGB', (f(skin), f(cloth), Image.new('L', im.size, 0)))
def key(im, clear=False):
    """洋紅背景去背：洋紅程度＝min(R,B)−G；邊緣把背景色扣掉，不留紫邊"""
    a = np.asarray(im).astype(float); m = np.minimum(a[..., 0], a[..., 2]) - a[..., 1]; al = 1 - np.clip((m - 70) / 130, 0, 1)
    c = (a - (1 - al[..., None]) * np.array([255, 0, 255.])) / np.maximum(al[..., None], .05)
    g = c[..., 1]; edge = np.asarray(Image.fromarray((al * 255).astype('uint8')).filter(ImageFilter.MinFilter(5))) < 250
    if clear: edge = np.ones_like(edge)   # 透明杯子：杯身透出的洋紅也要清掉
    for i in (0, 2): c[..., i] = np.where(edge & (np.minimum(c[..., 0], c[..., 2]) - g > 5), np.minimum(c[..., i], g + 5), c[..., i])
    c[..., 2] = np.where(edge & (c[..., 2] > np.maximum(c[..., 0], g) + 14), np.maximum(c[..., 0], g) + 8, c[..., 2])   # 外框線不留藍紫
    if clear: c[..., 2] = np.minimum(c[..., 2], np.maximum(c[..., 0], g) + 45 * (c[..., 0] < g - 10) + 4); c[..., 0] = np.where(c[..., 2] > g + 2, np.minimum(c[..., 0], g + 6), c[..., 0])
    return Image.fromarray(np.dstack([np.clip(c, 0, 255), al * 255]).astype('uint8'), 'RGBA')
# 何柏宇（第 2 晚：瞳孔小但叫得醒、可以給藥）：虹膜改淺棕、瞳孔畫成針尖。座標是原始整張圖裡單格的像素：(cx, cy, rx, ry, 上緣)
PIN9 = {0: [(325.7, 247, 13, 14.7, 0), (444.5, 247, 13, 14.7, 0)], 1: [(325, 243.3, 13.4, 15.6, 0), (443, 243.3, 13.4, 15.6, 0)], 2: [(337.2, 249.8, 10.6, 12, 237.5), (460.7, 249, 10.3, 12, 237.5)],
        3: [(326.5, 249.5, 11.8, 15.7, 0), (443, 249.5, 11.8, 15.7, 0)], 6: [(336.4, 267, 10.5, 10, 261), (448.6, 258.5, 11, 8.5, 252.5)]}
PINP = {0: [(181, 204.7, 9.7, 11.6, 0), (265.2, 204.7, 10, 11.6, 0)], 1: [(181.4, 204.7, 9.7, 11.6, 0), (265.2, 204.7, 10, 11.6, 0)], 2: [(181, 204.7, 9.7, 11.6, 0), (265, 204.7, 10, 11.6, 0)],
        3: [(180.7, 203, 7.6, 9, 200.3), (264.7, 203, 7.6, 9, 200.3)], 4: [(182, 203.9, 9.5, 11.6, 0), (265.5, 203.9, 10, 11.6, 0)], 5: [(186.5, 205, 8.3, 10.8, 0), (275.9, 205.5, 8.2, 10.8, 0)]}
def pin(im, eyes, ox=0, oy=0, z=8):
    """畫淺棕虹膜＋針尖瞳孔（直徑約虹膜的 14%），反光縮小、放左上，不碰瞳孔"""
    from PIL import ImageDraw
    for cx, cy, rx, ry, top in eyes:
        x0, y0, x1, y1 = [int(v) for v in (ox + cx - rx - 4, oy + cy - ry - 4, ox + cx + rx + 5, oy + cy + ry + 5)]
        b = im.crop((x0, y0, x1, y1)); W, H = b.size; b = b.resize((W * z, H * z), Image.LANCZOS); X, Y = (ox + cx - x0) * z, (oy + cy - y0) * z; RX, RY = rx * z, ry * z
        yy, xx = np.mgrid[0:H * z, 0:W * z]; r = np.hypot((xx - X) / RX, (yy - Y) / RY); v = np.clip((yy - Y) / RY * .5 + .5, 0, 1)[..., None]
        c = np.array([122, 80, 44.]) * (1 - v) + np.array([200, 148, 92.]) * v; c = c * (1 - .1 * np.sin(np.arctan2(yy - Y, xx - X) * 14)[..., None] * np.clip(r - .25, 0, .5)[..., None])
        ring = np.clip((r - .8) / .12, 0, 1)[..., None]; c = c * (1 - ring) + np.array([58, 36, 22.]) * ring
        q = Image.fromarray(c.clip(0, 255).astype('uint8')); d = ImageDraw.Draw(q); pr = rx * z * .145; d.ellipse([X - pr, Y - pr, X + pr, Y + pr], fill=(14, 10, 9))
        hx, hy, hr = X - RX * .42, Y - RY * .45, RX * .17; d.ellipse([hx - hr, hy - hr * 1.2, hx + hr, hy + hr * 1.2], fill=(252, 250, 244))
        m = (r < .98) & (yy >= ((oy + top - y0) * z if top else -1)); m = Image.fromarray((m * 255).astype('uint8')).filter(ImageFilter.GaussianBlur(z * .35))
        b.paste(q, (0, 0), m); im.paste(b.resize((W, H), Image.LANCZOS), (x0, y0))
    return im
# 眼睛特寫條：只給眼睛本身就是線索的病人（第 2 晚：針尖瞳孔、想睡、酒醉），其他人不放，免得分散注意力。
# 值＝中心 y（占單格比例）；None＝用立繪第六欄（想睡、酒醉）
EYES = {'boyu': .421, 'jiaming': None, 'junjie': None, 'yizhen': None, 'wanting': None}
EYEP = {'jiaming': .357, 'junjie': .36, 'yizhen': .4, 'wanting': .455}
def eyes(G, PG):
    ED = HERE / 'eyes'; ED.mkdir(exist_ok=True); SW, SH = 540, 238
    for k, cy in EYES.items():
        if cy is None:
            n, v = next((n, v) for n, v in PG.items() if k in v[0]); im = Image.open(RAW / f'{n}.jpg').convert('RGB'); w, h = im.width / 6, im.height / 3; x, y = 5 * w, v[0].index(k) * h; cy, bw = EYEP[k], w * .36 / (v[2] if len(v) > 2 else 1)
        else:
            g = [n for n, v in G.items() if k in v]; im = Image.open(RAW / f'{g[0] if g else k}.jpg').convert('RGB'); w, h = (im.width / 4, im.height / 3) if g else (im.width / 3, im.height / 3); x, y = 0, G[g[0]].index(k) * h if g else 0; bw = w * .26
        bh = bw * SH / SW; X, Y = x + w / 2 - bw / 2, y + h * cy - bh / 2; q = im.crop((round(X), round(Y), round(X + bw), round(Y + bh))).resize((SW * 2, SH * 2), Image.LANCZOS)
        if k == 'boyu': t = SW * 2 / bw; pin(q, [((a - X) * t, (b - Y) * t, c * t, d * t, (e - Y) * t if e else 0) for a, b, c, d, e in PIN9[0]], z=2)
        q.resize((SW, SH), Image.LANCZOS).save(ED / f'{k}.webp', quality=88, method=6)
def tone(k, f):
    """立繪的外套調成和動作格的袖子同色（colors.json），證件照和漫畫格同時出現時才不會像兩件衣服"""
    C = json.loads((OUT / 'colors.json').read_text()).get(k)
    if not C: return f
    a = np.asarray(f[0]).astype(float); p = np.vstack([a[345:378, 18:60].reshape(-1, 4), a[345:378, 260:302].reshape(-1, 4)]); p = p[p[:, 3] > 250][:, :3]; L = p.sum(1); m = np.median(p[L > np.percentile(L, 45)], axis=0); t = np.array(C[1], float)
    if np.abs(m - t).max() < 6: return f
    out = []
    for o in f:
        a = np.asarray(o).astype(float); c = a[..., :3]; S = c.sum(2, keepdims=True) + 1; d = np.abs(c / S - m / m.sum()).sum(2); w = np.clip((.09 - d) / .03, 0, 1); w[:215] = 0; w[215:235] *= np.linspace(0, 1, 20)[:, None]
        w = np.asarray(Image.fromarray((w * 255).astype('uint8')).filter(ImageFilter.MedianFilter(3)).filter(ImageFilter.GaussianBlur(.6))).astype(float)[..., None] / 255
        a[..., :3] = np.clip(c * (1 - w) + c * (t / m) * w, 0, 255); out.append(Image.fromarray(a.astype('uint8'), 'RGBA'))
    return out
def ports(n, lks, last, zoom=1):
    """立繪：6 欄 3 列 → 每位一張 normal（320×384，腳下對齊）＋其他情緒只存臉上不同的那一塊"""
    PORT.mkdir(exist_ok=True); im = Image.open(RAW / f'{n}.jpg').convert('RGB'); w, h = im.width / 6, im.height / 3
    if n == 'P1': [pin(im, e, c * w) for c, e in PINP.items()]
    J = PORT / 'ports.json'
    P = json.loads(J.read_text()) if J.exists() else {}
    for r, lk in enumerate(lks):
        f = []
        for c in range(6):
            m = (1 - 1 / zoom) / 2   # zoom：整張的頭畫得比較小時，放大（左右置中、從下面裁掉）
            q = key(im.crop((round((c + m) * w) + 1, round(r * h) + 2, round((c + 1 - m) * w) - 1, round((r + 1 / zoom) * h) - 1))); hh = round(q.height * 320 / q.width)
            o = Image.new('RGBA', (320, 384), (0, 0, 0, 0)); o.paste(q.resize((320, hh), Image.LANCZOS), (0, 384 - hh)); f.append(o)
        if lk == 'jiaming':   # 頭頂的粉白弧線改成髮色
            for i, o in enumerate(f):
                a = np.asarray(o).copy(); q = a[62:86, 126:176].astype(float); L = q[..., :3].mean(2); t = (np.clip((L - 60) / 40, 0, 1) * (q[..., 0] - q[..., 2] < 95))[..., None]
                q[..., :3] = q[..., :3] * (1 - t) + np.array([206, 98, 62.]) * np.clip(L, 60, 200)[..., None] / 200 * t; a[62:86, 126:176] = q.clip(0, 255).astype('uint8'); f[i] = Image.fromarray(a, 'RGBA')
        f = tone(lk, f)
        f[0].save(PORT / f'{lk}_normal.webp', quality=92, method=6); A = np.asarray(f[0]).astype(int); P[lk] = {}
        print('立繪', lk)
        for c, k in enumerate(MOOD[1:] + [last[r]], 1):
            if not k: continue
            d = np.abs(np.asarray(f[c]).astype(int) - A).max(2) > 26; d = np.asarray(Image.fromarray((d * 255).astype('uint8')).filter(ImageFilter.MedianFilter(5))) > 0
            ys, xs = np.where(d); x0, y0, x1, y1 = max(0, xs.min() - 6), max(0, ys.min() - 6), min(320, xs.max() + 7), min(384, ys.max() + 7)
            f[c].crop((x0, y0, x1, y1)).save(PORT / f'{lk}_{k}.webp', quality=92, method=6); P[lk][k] = [int(x0), int(y0)]
    J.write_text(json.dumps(P), encoding='utf-8')
def neutral(im, k):
    """杯底：透明杯壁透出的綠毛衣、膚色改成中性灰白（才能配任何病人）；空杯那格擦掉最大的一滴，免得像剩藥"""
    a = np.asarray(im).astype(float); y, x = np.mgrid[0:SIZE[1], 0:SIZE[0]]; ins = np.clip((173 - np.hypot(x - 320, y - 229)) / 3, 0, 1)
    R, G, B = a[..., 0], a[..., 1], a[..., 2]; teal = np.clip((np.minimum(G, B) - R - 12) / 14, 0, 1); amber = np.clip((R - B - 40) / 20, 0, 1)
    t = (ins * (1 - teal) * (1 - amber))[..., None]; L = (a @ np.array([.3, .59, .11]))[..., None]; a = a * (1 - t) + np.clip(L * 1.1 + 6, 0, 250) * np.array([1.0, .985, .965]) * t
    q = (ins * teal * (1 - amber))[..., None]; a = a + q * np.array([-10, 2, 16.])   # 色帶往藍綠調，和桌上的杯子同色
    return Image.fromarray(np.clip(a, 0, 255).astype('uint8'))
def big(a, x0, y0, x1, y1, ok):
    """區塊內符合條件像素的中位數顏色"""
    p = a[y0:y1, x0:x1].reshape(-1, 3); m = ok(p.astype(float)); return [int(v) for v in np.median(p[m] if m.sum() > 50 else p, axis=0)]
def colors(k):
    """膚色量手背（避開杯子與指甲），衣服量左下角的袖子（胸口可能是內搭；四格、九格的喝藥格構圖相同）"""
    a = np.asarray(Image.open(OUT / f'{k}_drink.webp').convert('RGB')); lum = lambda p: p.sum(1)
    sk = a[275:325, 150:190].reshape(-1, 3); bright = sk[lum(sk) > np.percentile(lum(sk), 45)]
    cl = a[445:476, 60:150].reshape(-1, 3); cl = cl[lum(cl) > np.percentile(lum(cl), 45)]
    return [[int(v) for v in np.median(bright, axis=0)], [int(v) for v in np.median(cl, axis=0)]]
def retouch(k):
    """切圖後的小修補（生成圖的零星瑕疵）"""
    from PIL import ImageDraw
    f = lambda c: OUT / f'{k}_{c}.webp'
    if k == 'guanting':   # 側面兩格多出來的耳環：耳環範圍內，線的右下是背景、左上是耳朵，再把耳緣的線接回去
        for c, line, spots in (('drink', [(493, 189), (485, 198), (477, 206), (469, 213)], [(482.5, 197, 10.5)]), ('own', [(492, 188), (484, 196.5), (475, 205), (461, 218), (449, 229), (444, 232.5)], [(480.5, 197, 10.5), (455.5, 224.5, 9)])):
            im = Image.open(f(c)).convert('RGB'); z = im.resize((2560, 1920), Image.LANCZOS); P = [(x * 4, y * 4) for x, y in line]
            m = Image.new('L', z.size, 0); d = ImageDraw.Draw(m); [d.ellipse([(x - r) * 4, (y - r) * 4, (x + r) * 4, (y + r) * 4], fill=255) for x, y, r in spots]
            q = Image.new('RGB', z.size, (243, 189, 155)); d = ImageDraw.Draw(q); d.polygon(P + [(2000, 960), (2000, 740)], fill=(107, 72, 41))
            z.paste(q, (0, 0), m); d = ImageDraw.Draw(z); d.line(P, fill=(30, 20, 18), width=7, joint='curve')
            b = (440, 180, 500, 238); im.paste(z.resize(SIZE, Image.LANCZOS).crop(b), b[:2]); save(im, f'{k}_{c}')
    if k == 'jiaming':   # 頭頂的白色弧線：改成和頭髮同色的一撮翹髮
        for c, (x0, y0, x1, y1) in {'done': (264, 36, 326, 60), 'talk': (264, 36, 326, 60), 'drink': (288, 28, 348, 52)}.items():
            a = np.asarray(Image.open(f(c)).convert('RGB')).astype(float); q = a[y0:y1, x0:x1]; L = q.mean(2); t = np.clip((L - 70) / 60, 0, 1) * (q[..., 0] - q[..., 2] < 95)
            hair = np.array([206, 98, 62.]) * (np.clip(L, 0, 215) / 215)[..., None]; a[y0:y1, x0:x1] = q * (1 - t[..., None]) + hair * t[..., None]; save(Image.fromarray(a.clip(0, 255).astype('uint8')), f'{k}_{c}')
import os
DBG = os.environ.get('DBG')
def label(m):
    """連通區塊編號（四方向；範圍小，直接走訪）"""
    lab = np.zeros(m.shape, int); n = 0
    for y0, x0 in zip(*np.where(m)):
        if lab[y0, x0]: continue
        n += 1; st = [(y0, x0)]; lab[y0, x0] = n
        while st:
            y, x = st.pop()
            for j, i in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= j < m.shape[0] and 0 <= i < m.shape[1] and m[j, i] and not lab[j, i]: lab[j, i] = n; st.append((j, i))
    return lab, n
def plastic(k):
    """喝藥格的白杯改成和櫃台上同一種半透明塑膠杯：杯身透出後面的暗色、加兩道亮邊"""
    from PIL import ImageDraw
    f = OUT / f'{k}_drink.webp'; im = Image.open(f).convert('RGB'); a = np.asarray(im).astype(float)
    if k == 'yongfu':   # 這一位的杯子偏冷白：先調成和別人一樣的米白，才認得出是杯身
        w0 = (np.abs(a[..., 0] - a[..., 2]) < 9) & (a.mean(2) > 120); w0[:, :215] = w0[:, 335:] = False; w0[:200] = w0[345:] = False; a[..., 2] -= w0 * 9; a = a.clip(0, 255)
    R, G, B = a[..., 0], a[..., 1], a[..., 2]; L = a.mean(2)
    pale = k in ('xinyi', 'yizhen', 'shijie')   # 膚色和杯子一樣白的人，範圍要貼著杯緣
    pts = [(98, 100), (108, 82), (150, 72), (205, 84), (252, 125), (281, 200), (276, 222), (240, 290), (172, 385), (100, 385), (28, 335), (22, 262), (55, 205), (105, 120)] if pale else [(105, 60), (175, 42), (250, 62), (300, 120), (322, 215), (292, 235), (240, 300), (172, 385), (100, 385), (28, 335), (22, 262), (55, 205), (105, 120)]
    m = Image.new('L', SIZE, 0); d = ImageDraw.Draw(m); d.polygon([(170 + x / 2, 170 + y / 2) for x, y in pts], fill=255); reg = np.asarray(m) > 0
    white = reg & (R - B > 5) & (R - B < 48) & (G >= B - 2) & (L > 95) & (R - G < 24); teal = reg & (G > R * 1.25) & (B > R * 1.2) & (abs(G - B) < 45)
    yy, xx = np.mgrid[0:SIZE[1], 0:SIZE[0]]; tip = (xx < 270 - (yy - 200) * .42) & (yy < 304)   # 指尖那一側：比杯身更暖的是手指，不是杯子
    warm = np.median((R - B)[white & ~tip]); blue = k in ('yaqi', 'meiling')   # 藍皮膚：手指本來就比杯身冷，不必（也不能）用偏暖來分
    if not blue: white &= ~(tip & (R - B > warm + 9))
    if DBG: print(k, 'warm', warm)
    z = Image.new('L', SIZE, 0); ImageDraw.Draw(z).polygon([(170 + x / 2, 170 + y / 2) for x, y in [(85, 155), (118, 118), (190, 124), (246, 166), (268, 222), (258, 285), (208, 325), (190, 282), (172, 226), (130, 204), (88, 220)]], fill=255); teal &= np.asarray(z) > 0   # 色帶只在杯身中段（衣服、鱗片也是藍綠色的人才不會被染到）
    lab, n = label(white | teal); keep = np.zeros_like(white)   # 指甲、臉上的淺色小塊被外框線隔開：太小又不夠亮的不算杯子
    for i in range(1, n + 1):
        q = lab == i; c = q.sum()
        qy, qx = np.where(q); nail = c < 900 and qx.mean() < 262 - (qy.mean() - 200) * .42   # 杯子左緣外側的小塊是指甲
        if DBG: print(k, i, c, round(qx.mean()), round(qy.mean()), nail)
        if c > 900 or (not nail and c > 12 and np.median(L[q]) > 212 and np.median((R - B)[q]) > 9): keep |= q
    im8 = lambda q: Image.fromarray((q * 255).astype('uint8')); gs = lambda q, z: np.asarray(im8(q).filter(ImageFilter.GaussianBlur(z))).astype(float) / 255
    keep &= ~((B > R + 4) & (np.asarray(z) == 0))
    cand = reg & (L > 165) & (R - B <= 6) & (R - B > (-6 if blue else -14)) & ~keep & ~(tip & (yy > 214) & ~((k == 'yaqi') & (xx > 228) & (yy < 233))); g = keep.copy()   # 色帶邊與杯口內側的純白殘塊：從杯身長過去，補成杯身的顏色
    for _ in range(9): g = keep | (cand & (np.asarray(im8(g).filter(ImageFilter.MaxFilter(3))) > 0))
    g &= ~keep; body = keep & ~teal & (L > 150); cs = gs(body, 5); g &= cs > .12; cs = np.maximum(cs, .05)[..., None]
    bc = np.stack([np.asarray(Image.fromarray((a[..., c] * body).astype('uint8')).filter(ImageFilter.GaussianBlur(5))).astype(float) for c in range(3)], 2) / cs
    e = gs(g, .6)[..., None]; a = a * (1 - e) + np.clip(bc, 0, 255) * e; keep |= g; L = a.mean(2)
    U = (np.asarray(im8(keep).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))) > 0) & reg & (L > 62)
    U &= ~((R - B > 52) & (R > G * 1.1))   # 膚色不染
    w = gs(U, .7)[..., None]; tl = gs(np.clip((np.minimum(G, B) - R - 8) / 30, 0, 1), .5)[..., None]
    y, x = np.mgrid[0:SIZE[1], 0:SIZE[0]]; ax = np.array([.89, -.46])   # 杯軸由杯底往杯口；v 沿軸、u 垂直於軸
    v = (x - 236) * ax[0] * .5 + (262 - y) * .87; u = (x - 268) * .89 + (y - 262) * .46
    # 透過杯壁看到的東西：臉（靠杯口）、手掌與拇指（杯身下半），其餘是暗處
    C = json.loads((OUT / 'colors.json').read_text()) if (OUT / 'colors.json').exists() else {}; sk = np.array((C.get(k) or [[230, 188, 152]])[0], float)
    P = lambda pts: [(170 + x0 / 2, 170 + y0 / 2) for x0, y0 in pts]
    b = Image.new('RGB', SIZE, tuple(int(c) for c in sk * .42)); d = ImageDraw.Draw(b); ink = tuple(int(c) for c in sk * .2)
    d.polygon(P([(150, 40), (330, 40), (330, 250), (262, 250), (238, 190), (215, 172), (222, 140), (196, 112)]), fill=tuple(int(c) for c in sk * .92)); d.line(P([(196, 112), (222, 140), (215, 172), (238, 190), (262, 250)]), fill=ink, width=2)
    d.polygon(P([(275, 235), (262, 285), (215, 330), (150, 345), (95, 300), (105, 262), (165, 268), (215, 240)]), fill=tuple(int(c) for c in sk * .8)); d.line(P([(275, 235), (215, 240), (165, 268), (105, 262), (95, 300)]), fill=ink, width=2)
    back = np.asarray(b.filter(ImageFilter.GaussianBlur(3.2))).astype(float); back = back * .75 + sk * .6 * .25   # 透出的影子柔一點，32 人才不像貼同一張圖
    t = np.clip(.5 - .2 * np.abs(u) / 50, .26, .5)[..., None] * (1 - .55 * tl)
    out = a * (1 - t) + back * t; hi = (np.exp(-((u + 15) / 4) ** 2) * .42 + np.exp(-((u - 34) / 2.6) ** 2) * .3 + np.exp(-((u + 40) / 2.6) ** 2) * .22)[..., None]
    out = out + (np.array([250, 250, 247.]) - out) * hi * (1 - .5 * tl); a = a * (1 - w) + out * w; save(Image.fromarray(a.clip(0, 255).astype('uint8')), f'{k}_drink')
NAIL = {'wanting': [1], 'peishan': [0], 'yating': [0], 'huiru': [1, 2]}   # 被染成杯子灰的指甲（由上往下第幾片）：還原成原圖
def nails(k, org):
    if k not in NAIL and k != 'yongfu': return
    from PIL import ImageDraw
    f = OUT / f'{k}_drink.webp'; im = Image.open(f).convert('RGB')
    if k == 'yongfu':   # 無名指旁一小塊沒染到的白
        a = np.asarray(im).astype(float); q = a[290:308, 203:226]; w = np.clip((q.min(2) - 205) / 20, 0, 1)[..., None]; a[290:308, 203:226] = q * (1 - w) + np.array([190, 184, 176.]) * w; im = Image.fromarray(a.astype('uint8'))
    else:
        m = Image.new('L', SIZE, 0); d = ImageDraw.Draw(m)
        for i in NAIL[k]: x, y = [(231, 234 if k == 'peishan' else 226), (229, 254), (218, 277), (200, 300)][i]; d.ellipse([x - 9, y - 7, x + 8, y + 7], fill=255)
        g = np.asarray(org).astype(int); ok = (g[..., 0] - g[..., 2] > 14) | (g.sum(2) < 260); m = Image.fromarray((np.asarray(m) * ok).astype('uint8')).filter(ImageFilter.MedianFilter(3)).filter(ImageFilter.GaussianBlur(.6)); im.paste(org, (0, 0), m)
    save(im, f'{k}_drink')
def tusks():
    """陳志豪含藥：嘴角露出一小截獠牙，和其他格是同一個人"""
    from PIL import ImageDraw
    im = Image.open(OUT / 'zhihao_puff.webp').convert('RGB'); z = im.resize((2560, 1920), Image.LANCZOS); d = ImageDraw.Draw(z)
    for q in ([(297, 296), (300.5, 284), (305, 295.5)], [(334, 295.5), (338.5, 284), (342, 296)]):
        P = [(x * 4, y * 4) for x, y in q]; d.polygon(P, fill=(246, 243, 230)); d.line(P + [P[0]], fill=(34, 30, 24), width=5, joint='curve')
    b = (290, 278, 350, 304); im.paste(z.resize(SIZE, Image.LANCZOS).crop(b), b); save(im, 'zhihao_puff')
def fix():
    """F1：審查後單獨重畫的四格（2×2）"""
    if (RAW / 'F1.jpg').exists():
        im = Image.open(RAW / 'F1.jpg').convert('RGB')
        for i, n in enumerate(['jiahao_own', 'wenbin_puff', 'jianguo_drink', 'zhiwei_puff']): save(cut(im, 2, 2, i, None), n)
if __name__ == '__main__':
    G = json.loads((HERE / 'groups.json').read_text(encoding='utf-8')) if (HERE / 'groups.json').exists() else {}
    PG = G.pop('_ports', {})
    want = sys.argv[1:] or [p.stem for p in sorted(RAW.glob('*.jpg')) if '_v' not in p.stem and not p.stem.startswith(('P', 'F'))]
    CJ = HERE / 'cells' / 'colors.json'; C = json.loads(CJ.read_text()) if CJ.exists() else {}
    for n in want:
        if n in PG: ports(n, *PG[n]); continue
        im = Image.open(RAW / f'{n}.jpg').convert('RGB')
        if n == 'S_cup':
            for i, k in enumerate(['cup', 'left1', 'left2', 'left3']): save(neutral(cut(im, 2, 2, i, None), k), k)
            from PIL import ImageDraw, ImageOps, ImageChops   # 空杯最大的那滴：用左邊對稱的位置蓋掉
            d = Image.new('L', SIZE, 0); ImageDraw.Draw(d).ellipse([343, 299, 379, 335], fill=255); c = Image.open(OUT / 'cup.webp').convert('RGB')
            c.paste(ImageChops.offset(ImageOps.mirror(c), 3, 0), (0, 0), d.filter(ImageFilter.GaussianBlur(1.5))); save(c, 'cup')
            save(mask(Image.open(OUT / 'cup.webp').convert('RGB'), 'cup'), 'cup_mask', 80)
        elif n == 'S_desk':
            for i, k in enumerate(['dose', 'put', 'fill', 'water1', 'water2', 'water3', 'x_dispenser', 'x_boba_closed', 'x_boba_open']): save(cut(im, 3, 3, i, None), k)
            save(mask(Image.open(OUT / 'fill.webp').convert('RGB'), 'fill'), 'fill_mask', 80)
        elif n == 'S_bg':   # 窗口全景 → 背景（0–222）與櫃台（217–280）；背景稍微壓暗，人物才跳得出來
            from PIL import ImageEnhance
            W, H = im.size; y = 637 / 843; hb = W * 222 / 640; top = y * H - W * 217 / 640
            ImageEnhance.Brightness(im.crop((0, round(top), W, round(top + hb))).resize((1280, 444), Image.LANCZOS)).enhance(.84).save(OUT / 'w_bg.webp', quality=92, method=6)
            im.crop((0, round(y * H), W, round(y * H + W * 63 / 640))).resize((1280, 126), Image.LANCZOS).save(OUT / 'w_counter.webp', quality=92, method=6)
        elif n == 'S_prop':
            for i, (k, h) in enumerate([('dispenser', 528), ('boba_closed', 308), ('boba_open', 232), ('papercup', 148)]):
                q = key(im.crop((im.width * i // 4, 0, im.width * (i + 1) // 4, im.height)), True); q = q.crop(Image.fromarray((np.asarray(q)[..., 3] > 40).astype('uint8') * 255).getbbox())
                q = q.resize((max(1, round(q.width * h / q.height)), h), Image.LANCZOS)
                if k != 'dispenser':   # 加一圈深色描邊，和人物的線條一致
                    z = Image.new('RGBA', (q.width + 8, q.height + 8)); z.paste(q, (4, 4)); al = z.split()[3].point(lambda v: 255 if v > 90 else 0).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(.6))
                    e = Image.new('RGBA', z.size, (45, 34, 30, 255)); e.putalpha(al); e.alpha_composite(z); q = e.resize((round(e.width * h / e.height), h), Image.LANCZOS)
                q.save(OUT / f'w_{k}.webp', quality=92, method=6); print(k, q.size)
        elif n.endswith('_puff'): save(im.resize(SIZE, Image.LANCZOS), n)
        elif n in G:
            for r, lk in enumerate(G[n]):
                for c, k in enumerate(K4): save(cut(im, 4, 3, c, r), f'{lk}_{k}')
                C[lk] = colors(lk); retouch(lk)
        else:
            if n == 'boyu': [pin(im, e, i % 3 * 768, i // 3 * 576) for i, e in PIN9.items()]
            for i, k in enumerate(K9): save(cut(im, 3, 3, i, None), f'{n}_{k}')
            C[n] = colors(n)
        print(n, C.get(n, ''))
    fix(); CJ.write_text(json.dumps(C, ensure_ascii=False), encoding='utf-8')
    for p in sorted({p.stem[:-6] for p in OUT.glob('*_drink.webp')}):   # 只處理這次重新切出來的（處理過的不能再疊一次）
        if p in want or any(p in v for n, v in G.items() if n in want) or (p == 'jianguo' and (RAW / 'F1.jpg').exists()): org = Image.open(OUT / f'{p}_drink.webp').convert('RGB').copy(); plastic(p); nails(p, org)
    if 'zhihao' in want: tusks()
    eyes(G, PG)
    CJ.write_text(json.dumps(C, ensure_ascii=False), encoding='utf-8')

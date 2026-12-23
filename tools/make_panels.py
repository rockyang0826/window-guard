# 窗口守門人：觀察吞服的漫畫特寫格（試做：林小晴 4 格＋杯底剩藥 1 格）
# 做法：
#   臉部格（drink、talk）：從 tools/manga/xiaoqing.png 裁臉部放大當起點重畫 → 長相一致。
#   手與杯子（cup、fill）：程式畫底稿 → img2img。
#   left（杯底剩藥）：直接在選定的 cup 上加一灘藥再局部重畫 → 構圖和正常杯底完全一樣，只差那一灘。
# 用法（先開 ComfyUI，見 make_portraits.py 開頭）：
#   python tools/make_panels.py sketch            底稿預覽
#   python tools/make_panels.py gen drink cup …    每格生成 4 個版本到 tools/build/panels/
#   python tools/make_panels.py hand drink:0 …      只重畫手（輸出 drinkh_0…）
#   python tools/make_panels.py pick drink:drinkh_0 …  採用，存到 tools/panels/（cup 會一併產生 left）
#   python tools/make_panels.py embed             嵌回 index.html
import sys, base64, io, pathlib, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import make_manga as mm, make_portraits as mp

HERE = pathlib.Path(__file__).parent
BUILD = HERE / 'build' / 'panels'; OUT = HERE / 'panels'
W, H = 1216, 736                 # 生成尺寸；遊戲裡畫成 220×133（邏輯座標）
SAVE = (660, 400)
WHO = 'xiaoqing'
SKIN, SKIN2 = (244, 222, 208), (222, 188, 172)
SLEEVE, SLEEVE2 = (88, 139, 139), (69, 111, 111)
INK, PAPER, SHADE, BAND = (45, 42, 38), (255, 253, 248), (226, 220, 208), (88, 139, 139)
WALL = (84, 64, 56)

def blank(col=WALL): return Image.new('RGB', (W, H), col)

def face_crop(x0, y0, w):
    """立繪（320×384）裁一塊放大；座標用 160×192"""
    im = Image.open(mm.OUT / f'{WHO}.png').convert('RGBA'); z = im.width / 160
    h = w * H / W; bg = Image.new('RGBA', im.size, WALL + (255,)); bg.alpha_composite(im)
    return bg.convert('RGB').crop(tuple(int(v * z) for v in (x0, y0, x0 + w, y0 + h))).resize((W, H), Image.LANCZOS)

def finger(d, x0, y0, x1, y1, r=34):
    for rr, c in ((r + 5, INK), (r, SKIN)):
        d.line([(x0, y0), (x1, y1)], fill=c, width=rr * 2)
        for x, y in ((x0, y0), (x1, y1)): d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=c)

def cup_front(d, x, y, w, h):
    """正面的紙杯"""
    k = w * .13
    d.polygon([(x, y), (x + w, y), (x + w - k, y + h), (x + k, y + h)], fill=PAPER, outline=INK, width=6)
    d.polygon([(x + k * .4, y + h * .38), (x + w - k * .4, y + h * .38), (x + w - k * .6, y + h * .56), (x + k * .6, y + h * .56)], fill=BAND)
    d.rounded_rectangle([x - 12, y - 16, x + w + 12, y + 16], 14, fill=PAPER, outline=INK, width=6)

def sk_drink():
    im = face_crop(38, 78, 100); d = ImageDraw.Draw(im); m = mm.face_meta(WHO); s = W / 100
    mx, my = (m['mx'] - 38) * s, (m['my'] - 78) * s
    d.line([(W + 40, H + 60), (mx + 230, my + 230)], fill=INK, width=190); d.line([(W + 40, H + 60), (mx + 230, my + 230)], fill=SLEEVE, width=176)
    cup_front(d, mx - 125, my - 4, 250, 290)
    d.ellipse([mx + 70, my + 70, mx + 240, my + 290], fill=SKIN, outline=INK, width=6)
    for i in range(4): finger(d, mx + 120, my + 95 + i * 52, mx - 30, my + 90 + i * 52, 23)
    return im
def sk_talk():
    im = face_crop(30, 66, 104); d = ImageDraw.Draw(im); m = mm.face_meta(WHO); s = W / 104; mx, my = (m['mx'] - 30) * s, (m['my'] - 66) * s
    d.ellipse([mx - 46, my - 18, mx + 46, my + 18], fill=(244, 222, 208))           # 蓋掉閉著的嘴
    d.chord([mx - 44, my - 46, mx + 44, my + 42], 8, 172, fill=(140, 60, 56), outline=INK, width=5)   # 張開的嘴
    d.ellipse([mx - 20, my + 18, mx + 20, my + 36], fill=(226, 138, 130)); return im
def sk_cup():
    im = blank(); d = ImageDraw.Draw(im); cx, cy = W / 2, H / 2
    d.line([(W + 60, H + 40), (cx + 330, cy + 130)], fill=INK, width=270); d.line([(W + 60, H + 40), (cx + 330, cy + 130)], fill=SLEEVE, width=256)
    d.ellipse([cx + 150, cy - 150, cx + 430, cy + 250], fill=SKIN, outline=INK, width=6)
    d.ellipse([cx - 312, cy - 312, cx + 312, cy + 312], fill=PAPER, outline=INK, width=7)
    d.ellipse([cx - 280, cy - 280, cx + 280, cy + 280], fill=SHADE, outline=INK, width=4)
    d.ellipse([cx - 175, cy - 150, cx + 185, cy + 210], fill=PAPER, outline=(190, 180, 166), width=4)
    for x, y, r in ((-60, 110, 9), (70, 120, 7), (110, 40, 8), (-90, 30, 6)): d.ellipse([cx + x - r, cy + y - r, cx + x + r, cy + y + r], fill=(233, 178, 140))
    for i in range(4): finger(d, cx + 350, cy - 90 + i * 80, cx + 262, cy - 100 + i * 78, 33)
    return im
def sk_fill():
    im = blank(); d = ImageDraw.Draw(im); cx = 640
    d.rectangle([cx - 270, 0, cx + 270, H], fill=(233, 228, 218), outline=INK, width=7)
    d.rectangle([cx - 190, 60, cx - 20, 130], fill=(90, 155, 184), outline=INK, width=6); d.rectangle([cx + 20, 60, cx + 190, 130], fill=(200, 85, 61), outline=INK, width=6)
    d.rectangle([cx - 45, 130, cx + 45, 215], fill=(140, 133, 119), outline=INK, width=6)
    d.rectangle([cx - 16, 215, cx + 16, 420], fill=(150, 208, 232), outline=INK, width=4)
    d.line([(W + 60, H - 60), (cx + 270, 560)], fill=INK, width=210); d.line([(W + 60, H - 60), (cx + 270, 560)], fill=SLEEVE, width=196)
    d.ellipse([cx - 142, 372, cx + 142, 424], fill=(190, 226, 240), outline=INK, width=6)
    cup_front(d, cx - 135, 405, 270, 300)
    d.ellipse([cx + 85, 440, cx + 275, 690], fill=SKIN, outline=INK, width=6)
    for i in range(4): finger(d, cx + 140, 475 + i * 55, cx - 30, 470 + i * 55, 25)
    return im
SK = dict(drink=sk_drink, talk=sk_talk, cup=sk_cup, fill=sk_fill)

STY = 'masterpiece, best quality, amazing quality, anime screencap, anime coloring, cel shading, clean thin lineart, manga panel close-up, muted warm palette, simple dark brown background'
NEG = mp.NEG + ', pixel art, pixelated, jpeg artifacts, text, logo, watermark, speech bubble, monochrome, bad hands, extra fingers, missing fingers, fused fingers, extra arms, deformed, glossy, horror'
GIRL = '1girl, elf, pointy ears, long light blonde hair, blunt bangs, teal eyes, pale skin, plain teal sweater'
# 名稱：(提示詞, 負面, 重畫幅度, 控制圖強度)
P = dict(
    drink=(f'{GIRL}, face close-up, drinking from a white paper cup, cup covering mouth, rim touching lips, one hand holding cup, looking at viewer', 'open mouth, two cups, straw', .58, .6),
    talk=(f'{GIRL}, face close-up, talking, open mouth, slight smile, relaxed, looking at viewer', 'closed mouth, teeth, fangs, shouting, hands, cup', .55, .35),
    cup=('no humans, hand focus, from above, top-down view looking straight into an empty white paper cup, round cup rim, cup bottom, one hand holding the cup, teal sweater sleeve', 'face, coffee, tea, liquid, full cup, handle, plate, saucer', .62, .7),
    fill=('no humans, hand focus, water dispenser tap pouring water into a white paper cup, one hand holding the cup, teal sweater sleeve', 'face, coffee, two cups, bottle, handle', .62, .7),
)

def gen(n, seeds=4):
    BUILD.mkdir(parents=True, exist_ok=True); pos, neg, dn, cn = P[n]; init = SK[n]()
    for i in range(seeds):
        seed = (sum(map(ord, n)) * 7919 + i * 101 + 7) % 2**31
        big = mm.sample_cn(init, mm.lineart(init), f'{STY}, {pos}', f'{NEG}, {neg}', seed, dn, Image.new('L', (W, H), 255), cn)
        big.save(BUILD / f'{n}_{i}.png'); print('完成', n, i, flush=True)

# 手另外重畫一次（底稿的手指太僵硬）：名稱 → (手的範圍, 提示詞)
HAND = dict(drink=((420, 410, 780, 690), 'hand gripping a white paper cup, thumb and fingers wrapped around cup'),
            cup=((770, 180, 1090, 660), 'hand holding the side of a white paper cup, fingers over the cup rim, seen from above'),
            fill=((530, 420, 960, 710), 'hand gripping a white paper cup, thumb and fingers wrapped around cup'))
def hand(spec, dns=(.6, .72, .72)):
    n, i = spec.split(':'); base = Image.open(BUILD / f'{n}_{i}.png').convert('RGB'); box, pos = HAND[n]
    m = Image.new('L', base.size, 0); ImageDraw.Draw(m).rounded_rectangle(box, 60, fill=255); m = m.filter(ImageFilter.GaussianBlur(14))
    for j, dn in enumerate(dns):
        mm.sample(base, f'{STY}, close-up, (perfect hands:1.3), five fingers, detailed fingers, fingernails, pale skin, {pos}, teal sweater sleeve', f'{NEG}, sausage fingers, thick fingers', 4100 + j * 37, dn, m).save(BUILD / f'{n}h_{j}.png'); print('手', n, j, flush=True)

def sheet(names, path):
    fs = [f for n in names for f in sorted(BUILD.glob(f'{n}_?.png'))]; t = (456, 276)
    o = Image.new('RGB', (t[0] * 4, t[1] * max(1, math.ceil(len(fs) / 4))), 'white')
    for i, f in enumerate(fs): o.paste(Image.open(f).convert('RGB').resize(t, Image.LANCZOS), ((i % 4) * t[0], (i // 4) * t[1]))
    o.save(path)

def dots(im):
    """正常喝完的杯底：幾滴淡淡的殘藥（所以下一步要加水涮杯）"""
    d = ImageDraw.Draw(im, 'RGBA'); cx, cy = W / 2, H / 2
    for x, y, r in ((-70, 120, 11), (62, 134, 8), (112, 40, 9), (-96, 20, 7), (10, 160, 6)): d.ellipse([cx + x - r, cy + y - r, cx + x + r, cy + y + r], fill=(222, 146, 92, 190))
    return im
def pool(im):
    """杯裡剩藥：同一張杯底，只多一灘藥"""
    S = 3; o = Image.new('RGBA', (W * S, H * S), (0, 0, 0, 0)); d = ImageDraw.Draw(o); cx, cy = W / 2 + 6, H / 2 + 58
    def blob(k, col, dx=0, dy=0):
        pts = [((cx + dx + math.cos(a) * 118 * k * (1 + .07 * math.sin(3 * a + 1))) * S, (cy + dy + math.sin(a) * 80 * k * (1 + .08 * math.sin(2 * a))) * S) for a in np.linspace(0, 2 * math.pi, 120)]
        d.polygon(pts, fill=col)
    blob(1.05, (150, 78, 40, 255)); blob(1, (214, 120, 60, 255)); blob(.8, (228, 142, 80, 255), -6, -8)
    d.ellipse([(cx - 62) * S, (cy - 44) * S, (cx - 14) * S, (cy - 28) * S], fill=(255, 246, 232, 230))
    im = im.convert('RGBA'); im.alpha_composite(o.resize((W, H), Image.LANCZOS)); return im.convert('RGB')
def pick(spec):
    """名稱:檔名，例如 drink:drinkh_0"""
    OUT.mkdir(exist_ok=True)
    for x in spec:
        n, f = x.split(':'); im = Image.open(BUILD / f'{f}.png').convert('RGB')
        if n == 'fill':          # 杯口開著，看得到水面（模型畫成像蓋著蓋子）
            d = ImageDraw.Draw(im); d.chord([506, 346, 774, 432], 180, 360, fill=(176, 219, 238), outline=INK, width=6); d.rectangle([625, 330, 655, 384], fill=(150, 208, 232)); d.line([(624, 330), (624, 384)], fill=INK, width=4); d.line([(656, 330), (656, 384)], fill=INK, width=4)
        if n == 'cup': im = dots(im); pool(im).resize(SAVE, Image.LANCZOS).save(OUT / f'{WHO}_left.png')
        im.resize(SAVE, Image.LANCZOS).save(OUT / f'{WHO}_{n}.png')
def embed():
    M0, M1 = '/* PANEL:BEGIN', '/* PANEL:END */'; rows = []; size = 0
    for n in ('drink', 'cup', 'left', 'fill', 'talk'):
        b = io.BytesIO(); Image.open(OUT / f'{WHO}_{n}.png').save(b, 'WEBP', quality=82, method=6); size += len(b.getvalue())
        rows.append(f" {n}:'{base64.b64encode(b.getvalue()).decode()}'")
    p = pathlib.Path(mp.HTML); src = p.read_text(encoding='utf-8')
    p.write_text(mm.replace_block(src, M0, M1, f'{M0}（tools/make_panels.py embed 產生，請勿手改：觀察吞服的漫畫特寫格）*/\nvar WG_PANEL={{{WHO}:{{\n' + ',\n'.join(rows) + f'\n}}}};\n{M1}', after='/* FACE:END */'), encoding='utf-8')
    print(f'嵌入 {size / 1024:.0f} KB')

if __name__ == '__main__':
    cmd, a = sys.argv[1], sys.argv[2:]
    if cmd == 'sketch':
        BUILD.mkdir(parents=True, exist_ok=True); o = Image.new('RGB', (608 * 2, 368 * 2))
        for i, n in enumerate(SK): o.paste(SK[n]().resize((608, 368)), ((i % 2) * 608, (i // 2) * 368))
        o.save(BUILD / 'sketch.png')
    if cmd == 'gen':
        for n in a: gen(n)
        sheet(a, BUILD / 'sheet.png')
    if cmd == 'hand':
        for x in a: hand(x)
        sheet([x.split(':')[0] + 'h' for x in a], BUILD / 'hands.png')
    if cmd == 'pick': pick(a)
    if cmd == 'embed': embed()

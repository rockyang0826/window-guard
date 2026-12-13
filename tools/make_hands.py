# 窗口守門人：手部圖層的共用工具（底稿、ComfyUI 局部重繪、拆層、上色），make_arms.py 與 make_body.py 會用到
#
# 註：這支原本產生只有手的圖層（WG_HANDS，第一版），已由 make_arms.py 的完整手臂取代，遊戲不再讀 WG_HANDS。
#     單獨執行仍可試畫手部姿勢，但 --embed 需要 index.html 有 HANDS 區塊標記。
#
# 想法：
#   手、袖子、紙杯是疊在病人肖像上的小圖層（全部角色共用一組），遊戲執行時再依角色上色：
#   皮膚用肖像量到的膚色、袖子用肖像身上的毛衣顏色，所以 32 位病人只要一組圖，檔案很小。
#
# 流程（每個姿勢）：
#   1. sketch：在遊戲場景座標（640×280）上，以程式畫出手、袖子、杯子的底稿，同時記下每個像素屬於哪一區
#      （皮膚、袖子、固定顏色如紙杯）。底稿疊在示範角色的觀察畫面上，讓模型看得到肖像的畫風。
#   2. 放大 4 倍送進 ComfyUI 局部重繪（只重畫底稿的範圍，臉和背景不動）。
#   3. 縮回原尺寸，依區域拆成三層：固定色（描邊、紙杯）、皮膚明暗、袖子明暗（灰階）。
#   4. 存到 tools/hands/<姿勢>.png（三層橫向並排），--embed 寫進 index.html 的 HANDS 區塊。
#
# 用法：
#   先開 ComfyUI：C:/AI/StabilityMatrix/Data/Packages/ComfyUI/venv/Scripts/python.exe main.py --port 8188
#   python tools/make_hands.py --sketch          只畫底稿預覽（tools/build/hands/sketch_*.png）
#   python tools/make_hands.py                   生成全部姿勢
#   python tools/make_hands.py hold drink        只重畫指定姿勢
#   python tools/make_hands.py --seeds=4 hold    同一姿勢試 4 個種子（存在 tools/build/hands/，挑好再用 --pick）
#   python tools/make_hands.py --pick=hold:2     把第 2 個種子的結果採用為正式圖
#   python tools/make_hands.py --embed           把 tools/hands/ 嵌回 index.html
# 需要：pillow、numpy、playwright。原始大圖在 tools/build/hands/（不要提交）。
import sys, io, json, math, time, base64, pathlib
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
HTML = ROOT / 'index.html'
OUT = ROOT / 'tools' / 'hands'
BUILD = ROOT / 'tools' / 'build' / 'hands'
S = 4                       # 底稿放大倍率（送進模型的尺寸）
OLC = (45, 42, 38)          # 描邊 #2D2A26
CTX = 'yating'              # 示範角色（提供畫風）
# 區域編號
FIX, SKIN, SLEEVE = 1, 2, 3
# 底稿用色（皮膚、袖子取示範角色的顏色，模型比較容易接得上）
COL = {SKIN: (246, 208, 183), SLEEVE: (224, 138, 64), 'cup': (255, 253, 248), 'cup2': (230, 225, 214),
       'band': (88, 139, 139), 'band2': (63, 108, 108)}

# ---------- 底稿 ----------
class Sk:
    """在 S 倍的畫布上畫底稿：img 是顏色，reg 是區域編號"""
    def __init__(s, w=640, h=280):
        s.img = Image.new('RGBA', (w * S, h * S), (0, 0, 0, 0)); s.reg = Image.new('L', (w * S, h * S), 0)
        s.d = ImageDraw.Draw(s.img); s.r = ImageDraw.Draw(s.reg)
    def poly(s, pts, col, reg, ol=1.2):
        P = [(x * S, y * S) for x, y in pts]
        s.d.polygon(P, fill=col + (255,)); s.r.polygon(P, fill=reg)
        if ol: s.d.line(P + [P[0]], fill=OLC + (255,), width=int(ol * S), joint='curve')
    def ell(s, cx, cy, rx, ry, col, reg, ol=1.2):
        B = [(cx - rx) * S, (cy - ry) * S, (cx + rx) * S, (cy + ry) * S]
        s.d.ellipse(B, fill=col + (255,), outline=OLC + (255,) if ol else None, width=int(ol * S)); s.r.ellipse(B, fill=reg)
    def limb(s, pts, w, col, reg):
        """粗線（袖子、手臂）：外圈描邊 + 內圈顏色"""
        P = [(x * S, y * S) for x, y in pts]
        for ww, c in ((w + 2.4, OLC), (w, col)):
            s.d.line(P, fill=c + (255,), width=int(ww * S), joint='curve')
            for x, y in P: r = ww * S / 2; s.d.ellipse([x - r, y - r, x + r, y + r], fill=c + (255,))
        s.r.line(P, fill=reg, width=int((w + 2.4) * S), joint='curve')
        for x, y in P: r = (w + 2.4) * S / 2; s.r.ellipse([x - r, y - r, x + r, y + r], fill=reg)
    def line(s, pts, col=OLC, w=1.0):
        s.d.line([(x * S, y * S) for x, y in pts], fill=col + (255,), width=max(1, int(w * S)))

def rot(pts, cx, cy, deg):
    a = math.radians(deg); c, s_ = math.cos(a), math.sin(a)
    return [(cx + (x - cx) * c - (y - cy) * s_, cy + (x - cx) * s_ + (y - cy) * c) for x, y in pts]

def paper_cup(k, X, Y, deg=0, cxr=None):
    """紙杯（上寬 28、下寬 18、高 32），deg 為傾斜角度（以杯心旋轉）"""
    cc = cxr or (X + 14, Y + 16)
    body = rot([(X, Y), (X + 28, Y), (X + 23, Y + 32), (X + 5, Y + 32)], *cc, deg)
    k.poly(body, COL['cup'], FIX)
    band = rot([(X + 2.0, Y + 12), (X + 26.0, Y + 12), (X + 25.2, Y + 17), (X + 2.8, Y + 17)], *cc, deg)
    k.poly(band, COL['band'], FIX, ol=0)
    rim = rot([(X - 2, Y - 3), (X + 30, Y - 3), (X + 30, Y + 2), (X - 2, Y + 2)], *cc, deg)
    k.poly(rim, COL['cup'], FIX)
    return body

def grip(k, X, Y, side=1, w=28, h=32, arm_to=None, cuff=True):
    """握杯的手：手背在杯子外側，四指橫過杯身前面。side=1 手在右側（病人的左手），-1 在左側。
       X,Y 是杯子左上角；arm_to 是手肘（在櫃台下面看不到的地方）"""
    ex = X + w + 3 if side > 0 else X - 3          # 手背中心 x
    wy = Y + h * .55
    wrist = (ex + side * 7, wy + 9)
    if arm_to:
        k.limb([wrist, arm_to], 19, COL[SLEEVE], SLEEVE)
        # 袖口
        dx, dy = arm_to[0] - wrist[0], arm_to[1] - wrist[1]; L = math.hypot(dx, dy); ux, uy = dx / L, dy / L
        cx_, cy_ = wrist[0] + ux * 6, wrist[1] + uy * 6
        k.line([(cx_ - uy * 10.5, cy_ + ux * 10.5), (cx_ + uy * 10.5, cy_ - ux * 10.5)], OLC, 1.0)
    # 手背、手腕
    k.limb([wrist, (ex + side * 2, wy)], 11, COL[SKIN], SKIN)
    k.ell(ex, wy - 2, 10, 12, COL[SKIN], SKIN)
    # 拇指：搭在杯口後側
    k.ell(ex - side * 6, Y + 3, 6, 3.2, COL[SKIN], SKIN)
    # 四指：從手背橫過杯身，指尖微圓，越下面越短
    fx0 = ex - side * 2
    for i, (ln, yy) in enumerate(((15, Y + 8), (16, Y + 13.5), (15, Y + 19), (12, Y + 24.5))):
        x1 = fx0 - side * ln
        a, b = sorted((fx0, x1))
        k.poly([(a, yy - 2.6), (b, yy - 2.6), (b + (1.6 if side > 0 else -1.6) * 0, yy + 2.6), (a, yy + 2.6)], COL[SKIN], SKIN, ol=1.0)
        tip = x1
        k.ell(tip, yy, 2.6, 2.6, COL[SKIN], SKIN, ol=1.0)
        k.poly([(min(tip, fx0) + 1, yy - 1.8), (max(tip, fx0) - 1, yy - 1.8), (max(tip, fx0) - 1, yy + 1.8), (min(tip, fx0) + 1, yy + 1.8)], COL[SKIN], SKIN, ol=0)

# 姿勢：(底稿函式, 模型提示詞, 區塊範圍 x0,y0,x1,y1, 錨點)
# 錨點＝遊戲執行時對齊的點（拿杯子的姿勢＝杯子左上角）
def p_hold(k):
    X, Y = 330, 150
    paper_cup(k, X, Y); grip(k, X, Y, 1, arm_to=(378, 250))
    return (X, Y)
def p_drink(k):
    X, Y = 320, 126
    paper_cup(k, X, Y, deg=-70, cxr=(X + 14, Y + 16))
    # 手從右下握住杯身，手肘在櫃台下
    wrist = (350, 168)
    k.limb([wrist, (382, 250)], 19, COL[SLEEVE], SLEEVE)
    k.line([(343, 176), (358, 166)], OLC, 1.0)
    k.limb([wrist, (343, 152)], 11, COL[SKIN], SKIN)
    k.ell(342, 148, 10.5, 11.5, COL[SKIN], SKIN)
    for i, (x0, y0, x1, y1) in enumerate(((338, 138, 326, 133), (338, 143, 325, 140), (337, 149, 326, 147), (336, 154, 328, 154))):
        k.limb([(x0, y0), (x1, y1)], 3.6, COL[SKIN], SKIN)
    return (X, Y)
def p_reach(k):
    X, Y = 447, 182
    paper_cup(k, X, Y)
    grip(k, X, Y, -1, arm_to=None)
    k.limb([(436, 200), (408, 214)], 19, COL[SLEEVE], SLEEVE)
    k.limb([(408, 214), (394, 184)], 21, COL[SLEEVE], SLEEVE)
    k.limb([(445, 197), (439, 189)], 11, COL[SKIN], SKIN)
    return (X, Y)
def p_cough(k):
    # 拳頭擋在嘴前（左手，畫面左側）
    k.limb([(304, 168), (274, 250)], 19, COL[SLEEVE], SLEEVE)
    k.line([(297, 172), (313, 177)], OLC, 1.0)
    k.ell(312, 152, 11, 10, COL[SKIN], SKIN)
    for yy in (146, 151, 156):
        k.limb([(306, yy), (320, yy)], 3.8, COL[SKIN], SKIN)
    k.ell(304, 150, 4, 6, COL[SKIN], SKIN)
    return (312, 152)
def p_yawn(k):
    # 張開的手掌蓋住嘴
    k.limb([(302, 172), (276, 250)], 19, COL[SLEEVE], SLEEVE)
    k.line([(295, 176), (311, 181)], OLC, 1.0)
    k.ell(314, 152, 11, 12, COL[SKIN], SKIN)
    for x0, y0, x1, y1 in ((308, 146, 304, 132), (313, 144, 311, 129), (318, 144, 318, 130), (323, 146, 325, 134)):
        k.limb([(x0, y0), (x1, y1)], 3.8, COL[SKIN], SKIN)
    k.limb([(322, 156), (330, 150)], 3.8, COL[SKIN], SKIN)
    return (314, 152)
def p_scratch(k):
    # 舉起左手抓頭側：上臂、手肘在頭旁、手指插進頭髮
    k.limb([(262, 186), (230, 130)], 22, COL[SLEEVE], SLEEVE)
    k.limb([(230, 130), (254, 86)], 19, COL[SLEEVE], SLEEVE)
    k.line([(246, 94), (262, 101)], OLC, 1.0)
    k.limb([(256, 86), (262, 76)], 11, COL[SKIN], SKIN)
    k.ell(266, 70, 10.5, 11.5, COL[SKIN], SKIN)
    for x0, y0, x1, y1 in ((262, 64, 270, 52), (267, 64, 276, 54), (272, 67, 280, 59), (274, 72, 281, 67)):
        k.limb([(x0, y0), (x1, y1)], 3.6, COL[SKIN], SKIN)
    return (266, 70)
POSES = {
    'hold':    (p_hold,    'holding a white paper cup in front of chest, hand gripping the cup, fingers wrapped around cup'),
    'drink':   (p_drink,   'drinking from a white paper cup, cup tilted at lips, hand holding cup'),
    'reach':   (p_reach,   'arm reaching to the side, holding a white paper cup under a water dispenser'),
    'cough':   (p_cough,   'covering mouth with fist, coughing'),
    'yawn':    (p_yawn,    'covering mouth with open palm, yawning'),
    'scratch': (p_scratch, 'raising arm, scratching the side of head with hand, fingers in hair'),
}

KEEP_CUP = {'drink'}            # 這些姿勢連杯子一起用生成的圖（喝的時候看不到杯內）

def sketch(name):
    k = Sk(); anchor = POSES[name][0](k)
    return k, anchor

# ---------- 示範角色的觀察畫面（沒有手） ----------
def base_frame():
    import watch_frames as wf
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        br, pg = wf.open_page(p, str(HTML))
        # 第 2 段（杯子放在櫃台上），再把櫃台上的杯子蓋掉
        im = wf.frame(pg, CTX, None, None, 0, .2 * 12)
        br.close()
    return im

def preview():
    BUILD.mkdir(parents=True, exist_ok=True)
    base = base_frame()
    tiles = []
    for n in POSES:
        k, a = sketch(n)
        im = base.resize((640 * S, 280 * S), Image.NEAREST).convert('RGBA'); im.alpha_composite(k.img)
        tiles.append(im.resize((640, 280), Image.BOX).crop((200, 20, 500, 232)).resize((600, 424), Image.NEAREST))
    W = Image.new('RGB', (600 * 3, 424 * 2))
    for i, t in enumerate(tiles): W.paste(t, ((i % 3) * 600, (i // 3) * 424))
    W.save(BUILD / 'sketch_all.png'); print('底稿預覽', BUILD / 'sketch_all.png')


# ---------- ComfyUI 局部重繪 ----------
import make_portraits as mp
NEG = ('bad hands, extra fingers, missing fingers, fused fingers, deformed hand, mutated hands, extra arms, '
       'extra limbs, lowres, blurry, 3d, photorealistic, text, watermark, signature, multiple people, gradient')
WHO = 'masterpiece, best quality, pixel art, 16-bit rpg, 1girl, cat ears, brown bob hair, orange sweater, upper body'

def inpaint(init, mask, pos, neg, seed, denoise):
    n1 = mp.upload(init, 'wgh_init.png'); n2 = mp.upload(mask.convert('RGB'), 'wgh_mask.png')
    wf = {
        '1': {'class_type': 'CheckpointLoaderSimple', 'inputs': {'ckpt_name': mp.CKPT}},
        '2': {'class_type': 'LoadImage', 'inputs': {'image': n1}},
        '3': {'class_type': 'VAEEncode', 'inputs': {'pixels': ['2', 0], 'vae': ['1', 2]}},
        '9': {'class_type': 'LoadImage', 'inputs': {'image': n2}},
        '10': {'class_type': 'ImageToMask', 'inputs': {'image': ['9', 0], 'channel': 'red'}},
        '11': {'class_type': 'SetLatentNoiseMask', 'inputs': {'samples': ['3', 0], 'mask': ['10', 0]}},
        '4': {'class_type': 'CLIPTextEncode', 'inputs': {'text': pos, 'clip': ['1', 1]}},
        '5': {'class_type': 'CLIPTextEncode', 'inputs': {'text': neg, 'clip': ['1', 1]}},
        '6': {'class_type': 'KSampler', 'inputs': {'model': ['1', 0], 'positive': ['4', 0], 'negative': ['5', 0],
              'latent_image': ['11', 0], 'seed': seed, 'steps': 30, 'cfg': 6.0, 'sampler_name': 'euler_ancestral',
              'scheduler': 'normal', 'denoise': denoise}},
        '7': {'class_type': 'VAEDecode', 'inputs': {'samples': ['6', 0], 'vae': ['1', 2]}},
        '8': {'class_type': 'SaveImage', 'inputs': {'images': ['7', 0], 'filename_prefix': 'window_guard_hand'}},
    }
    import urllib.parse
    pid = json.loads(mp.http('/prompt', json.dumps({'prompt': wf}).encode()))['prompt_id']
    while True:
        h = json.loads(mp.http(f'/history/{pid}'))
        if pid in h and h[pid].get('outputs'):
            im = h[pid]['outputs']['8']['images'][0]
            q = urllib.parse.urlencode({'filename': im['filename'], 'subfolder': im['subfolder'], 'type': im['type']})
            return Image.open(io.BytesIO(mp.http('/view?' + q))).convert('RGB')
        if pid in h and h[pid].get('status', {}).get('status_str') == 'error':
            raise RuntimeError(json.dumps(h[pid]['status'])[:800])
        time.sleep(1)

def reg1x(k, clip=222):
    """4 倍的區域圖 → 原尺寸：每格取覆蓋過半的區域"""
    r = np.array(k.reg); H, W_ = r.shape[0] // S, r.shape[1] // S
    b = r.reshape(H, S, W_, S).transpose(0, 2, 1, 3).reshape(H, W_, S * S)
    out = np.zeros((H, W_), np.uint8)
    for v in (FIX, SKIN, SLEEVE):
        out[(b == v).sum(2) * 2 > S * S] = v
    out[clip:] = 0         # 櫃台（y=222）以下被擋住
    return out

def window(reg, pad=26, size=(256, 224)):
    ys, xs = np.where(reg > 0)
    cx_, cy_ = (xs.min() + xs.max()) // 2, (ys.min() + ys.max()) // 2
    x0 = int(min(max(0, cx_ - size[0] // 2), 640 - size[0])); y0 = int(min(max(0, cy_ - size[1] // 2), 280 - size[1]))
    return x0, y0, x0 + size[0], y0 + size[1]

def gen(name, base, seed, denoise=.58):
    k, anchor = sketch(name)
    reg = reg1x(k); box = window(reg)
    comp = base.resize((640 * S, 280 * S), Image.NEAREST).convert('RGBA'); comp.alpha_composite(k.img)
    init = comp.convert('RGB').crop(tuple(v * S for v in box))
    m = Image.fromarray(((reg > 0) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))
    m = m.resize((640 * S, 280 * S), Image.NEAREST).filter(ImageFilter.GaussianBlur(S)).crop(tuple(v * S for v in box))
    pos = f'{WHO}, {POSES[name][1]}, clean dark outlines, simple cel shading, muted warm palette, cozy cafe at night'
    big = inpaint(init, m, pos, NEG, seed, denoise)
    return big, box, reg, anchor

SKIN_LEVELS = (.74, .86, .94, 1.0)     # 皮膚的陰影淺一點，暗了會變灰

def extract(big, box, reg, anchor, keep_cup=False, levels=(.62, .78, .9, 1.0)):
    """把生成結果拆成固定色、皮膚明暗、袖子明暗三層，裁到最小範圍"""
    x0, y0, x1, y1 = box
    if not keep_cup:                       # 杯子由遊戲畫（才看得到杯內液面、殘藥），圖層只留手
        reg = np.where(reg == FIX, 0, reg)
    small = np.array(big.resize((x1 - x0, y1 - y0), Image.BOX)).astype(float)
    full = np.zeros((280, 640, 3)); full[y0:y1, x0:x1] = small
    m = reg > 0
    lum = (full * [.3, .59, .11]).sum(2)
    sat = full.max(2) - full.min(2)
    dark = m & ((lum < 72) | ((lum < 120) & (sat < 45)))     # 描邊和描邊旁邊的灰色過渡像素
    # 內部描邊（指縫、袖口）：亮度低的像素歸到固定色層，顏色統一成描邊色
    fix = np.zeros((280, 640, 4), np.uint8)
    fx = m & ((reg == FIX) | dark)
    fix[fx, :3] = full[fx].astype(np.uint8); fix[dark, :3] = OLC; fix[fx, 3] = 255
    shades = {}
    # 皮膚／袖子依「生成出來的顏色」重新分類，不照底稿：模型常把袖口畫進底稿的皮膚區（或反過來），
    # 照底稿上色會變成手腕一圈灰褐色。示範角色的皮膚偏粉（藍色比例高）、毛衣偏橘（藍色比例低）。
    body = m & ~dark & ((reg == SKIN) | (reg == SLEEVE))
    bf = full[..., 2] / np.maximum(full.sum(2), 1)
    reg = reg.copy(); reg[body & (bf > .215)] = SKIN; reg[body & (bf <= .215)] = SLEEVE
    # 零星的皮膚像素（四周鄰居不到 2 個皮膚）併回袖子，反之亦然
    for A, B in ((SKIN, SLEEVE), (SLEEVE, SKIN)):
        isA = reg == A; n = np.zeros(reg.shape, int)
        n[1:] += isA[:-1]; n[:-1] += isA[1:]; n[:, 1:] += isA[:, :-1]; n[:, :-1] += isA[:, 1:]
        reg[isA & (n < 2) & body] = B
    for R in (SKIN, SLEEVE):
        rr = (reg == R) & ~dark
        g = np.zeros((280, 640, 2), np.uint8)
        if rr.any():
            ref = np.percentile(lum[rr], 88)
            v = np.clip(lum / max(ref, 1), 0, 1)
            q = np.array(SKIN_LEVELS if R == SKIN else levels); v = q[np.abs(v[..., None] - q).argmin(-1)]
            g[rr, 0] = (v[rr] * 255).astype(np.uint8); g[rr, 1] = 255
        shades[R] = g
    # 皮膚的陰影偏暖（紅色留得多、藍色掉得快），上色後才不會變灰
    sk = shades[SKIN][..., 0].astype(float) / 255
    skin_rgb = np.dstack([sk, sk ** 1.5, sk ** 1.9]) * 255
    # 外框 1px 描邊
    edge = np.zeros_like(m)
    edge[:, 1:] |= m[:, :-1]; edge[:, :-1] |= m[:, 1:]; edge[1:, :] |= m[:-1, :]; edge[:-1, :] |= m[1:, :]
    edge &= ~m
    fix[edge] = OLC + (255,)
    allm = m | edge
    ys, xs = np.where(allm); bx0, by0, bx1, by1 = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
    w, h = bx1 - bx0, by1 - by0
    atlas = Image.new('RGBA', (w * 3, h), (0, 0, 0, 0))
    atlas.paste(Image.fromarray(fix[by0:by1, bx0:bx1], 'RGBA'), (0, 0))
    for i, R in enumerate((SKIN, SLEEVE)):
        g = shades[R][by0:by1, bx0:bx1]
        rgb = skin_rgb[by0:by1, bx0:bx1].astype(np.uint8) if R == SKIN else np.dstack([g[..., 0]] * 3)
        atlas.paste(Image.fromarray(np.dstack([rgb, g[..., 1]]), 'RGBA'), (w * (i + 1), 0))
    return atlas, [int(bx0 - anchor[0]), int(by0 - anchor[1]), int(w), int(h)]

def hexrgb(h): return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))

def tint(atlas, off, skin, sleeve):
    """和遊戲裡一樣的上色：固定色層 + 皮膚色×明暗 + 袖子色×明暗"""
    w = off[2]; a = np.array(atlas).astype(float)
    out = a[:, :w].copy()
    for i, col in ((1, skin), (2, sleeve)):
        L = a[:, w * i:w * (i + 1)]; on = L[..., 3] > 0
        out[on, :3] = (np.array(col) * (L[on, 0:1] / 255)); out[on, 3] = 255
    return Image.fromarray(out.clip(0, 255).astype(np.uint8), 'RGBA')

# ---------- 採用、嵌回 index.html ----------
def pick(spec):
    """--pick=hold:2,drink:0 → 把 tools/build/hands/ 的候選圖複製成正式圖 tools/hands/<姿勢>.png（+ .json 位移）"""
    OUT.mkdir(parents=True, exist_ok=True)
    for it in spec.split(','):
        n, s_ = it.split(':')
        (OUT / f'{n}.png').write_bytes((BUILD / f'{n}_{s_}.png').read_bytes())
        (OUT / f'{n}.json').write_text((BUILD / f'{n}_{s_}.json').read_text()); print('採用', n, s_)

def webp(path):
    b = io.BytesIO(); Image.open(path).convert('RGBA').save(b, 'WEBP', lossless=True, quality=100, method=6); return b.getvalue()

MARK0, MARK1 = '/* HANDS:BEGIN', '/* HANDS:END */'
def embed():
    src = HTML.read_text(encoding='utf-8'); rows = []
    for p in sorted(OUT.glob('*.png')):
        off = json.loads(p.with_suffix('.json').read_text())
        rows.append(f" {p.stem}:['{base64.b64encode(webp(p)).decode()}',{json.dumps(off)}]")
    block = (f'{MARK0}（tools/make_hands.py --embed 產生，請勿手改：[webp 三格並排, [相對錨點的 x,y 位移, 寬, 高]]）*/\n'
             'var WG_HANDS={\n' + ',\n'.join(rows) + f'\n}};\n{MARK1}')
    i, j = src.find(MARK0), src.find(MARK1)
    if i < 0: raise SystemExit('index.html 找不到 HANDS 區塊標記')
    HTML.write_text(src[:i] + block + src[j + len(MARK1):], encoding='utf-8')
    print(f'嵌入 {len(rows)} 張，共 {sum(len(r) for r in rows) / 1024:.1f} KB')

if __name__ == '__main__':
    flags = {a for a in sys.argv[1:] if a.startswith('--')}
    if '--sketch' in flags: preview(); sys.exit()
    pk = next((a.split('=', 1)[1] for a in flags if a.startswith('--pick=')), None)
    if pk: pick(pk)
    if '--embed' in flags: embed()
    if pk or '--embed' in flags: sys.exit()
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    seeds = next((int(a.split('=')[1]) for a in flags if a.startswith('--seeds=')), 1)
    den = next((float(a.split('=')[1]) for a in flags if a.startswith('--denoise=')), .58)
    BUILD.mkdir(parents=True, exist_ok=True); OUT.mkdir(parents=True, exist_ok=True)
    if '--reextract' in flags:             # 只重做拆層（改了 extract 之後用，不必重跑模型）
        for f in sorted(BUILD.glob('*_big.png')):
            n, s_ = f.stem.rsplit('_', 2)[0], f.stem.rsplit('_', 2)[1]
            if n not in POSES or (args and n not in args): continue
            k, anchor = sketch(n); reg = reg1x(k)
            atlas, off = extract(Image.open(f).convert('RGB'), window(reg), reg, anchor, keep_cup=(n in KEEP_CUP))
            atlas.save(BUILD / f'{n}_{s_}.png'); (BUILD / f'{n}_{s_}.json').write_text(json.dumps(off)); print('拆層', n, s_)
        sys.exit()
    base = base_frame()
    for n in args or list(POSES):
        for s_ in range(seeds):
            seed = (sum(map(ord, n)) * 7919 + s_ * 101) % 2**31
            t0 = time.time(); big, box, reg, anchor = gen(n, base, seed, den)
            big.save(BUILD / f'{n}_{s_}_big.png')
            atlas, off = extract(big, box, reg, anchor, keep_cup=(n in KEEP_CUP))
            atlas.save(BUILD / f'{n}_{s_}.png'); (BUILD / f'{n}_{s_}.json').write_text(json.dumps(off))
            print(f'{n}_{s_}: {time.time() - t0:.1f}s', flush=True)

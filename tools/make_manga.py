# 窗口守門人：日式動畫（賽璐璐）風的病人立繪，2 倍解析度（320×384），用本機 ComfyUI 生成
#
# 流程（每位角色，以 LOOK 的鍵為單位）：
#   1. 以目前的肖像（tools/portraits/<鍵>.webp）放大成 960×1152 當 img2img 起點 → 頭、眼、嘴的位置和配色不變。
#      提示詞從像素畫改成 anime screencap、cel shading、clean thin lineart。
#   2. 臉部放大重畫：把臉裁成正方形放大到 1024，低 denoise 重畫一次再貼回（自己做的 FaceDetailer）。
#   3. 去背：ComfyUI 內建 RemoveBackground（BiRefNet，models/background_removal/BiRefNet.safetensors），
#      邊緣半透明的像素用 F=(C-(1-a)B)/a 把背景色解掉（不會留一圈淺色毛邊），再縮小、二值化、加 2px 描邊。
#   4. 縮成 320×384：線稿（局部比周圍暗的像素）覆蓋夠的格子壓成線條色，內部線條不會在縮小後消失。
#   5. 線索表情（想睡、酒醉、含藥鼓頰）：只在放大的臉上 inpaint 重畫那一塊，和平常的圖比對後只存有變的小方塊。
#      遊戲把小方塊貼在平常的圖上；含藥鼓頰用透明度一晚比一晚淡。
#
# 用法（先開 ComfyUI，見 make_portraits.py 開頭）：
#   python tools/make_manga.py yating fake            生成指定角色（tools/manga/<鍵>.webp、<鍵>.json）
#   python tools/make_manga.py --all                  全部
#   python tools/make_manga.py --face yating          只重做表情小圖（用已存的大圖）
# 大圖存在 tools/build/manga/（不要提交）。
import sys, io, json, time, base64, pathlib, urllib.parse, uuid
import numpy as np
from PIL import Image, ImageFilter, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import make_portraits as mp

OUT = ROOT / 'tools' / 'manga'
BUILD = ROOT / 'tools' / 'build' / 'manga'
Z = 2                       # 遊戲裡的倍率：320×384
F = 3                       # 生成圖對 2 倍圖的倍率：960×1152
W2, H2 = 160 * Z, 192 * Z
WB, HB = W2 * F, H2 * F
K = WB / 160                # 160 座標 → 大圖座標
BGC = (236, 230, 218)
OL = (45, 42, 38)
BIREF = 'BiRefNet.safetensors'

# ---------- ComfyUI ----------
def run(wf, out_node):
    pid = json.loads(mp.http('/prompt', json.dumps({'prompt': wf}).encode()))['prompt_id']
    while True:
        h = json.loads(mp.http(f'/history/{pid}'))
        if pid in h and h[pid].get('outputs'):
            im = h[pid]['outputs'][out_node]['images'][0]
            q = urllib.parse.urlencode({'filename': im['filename'], 'subfolder': im['subfolder'], 'type': im['type']})
            return Image.open(io.BytesIO(mp.http('/view?' + q)))
        if pid in h and h[pid].get('status', {}).get('status_str') == 'error':
            raise RuntimeError(json.dumps(h[pid]['status'])[:1500])
        time.sleep(.8)

def sample(init, pos, neg, seed, denoise, mask=None, steps=30, cfg=6.0):
    """img2img；給 mask（白＝重畫）就是局部重繪"""
    wf = {
        '1': {'class_type': 'CheckpointLoaderSimple', 'inputs': {'ckpt_name': mp.CKPT}},
        '2': {'class_type': 'LoadImage', 'inputs': {'image': mp.upload(init.convert('RGB'), f'wgm_{uuid.uuid4().hex[:8]}.png')}},
        '3': {'class_type': 'VAEEncode', 'inputs': {'pixels': ['2', 0], 'vae': ['1', 2]}},
        '4': {'class_type': 'CLIPTextEncode', 'inputs': {'text': pos, 'clip': ['1', 1]}},
        '5': {'class_type': 'CLIPTextEncode', 'inputs': {'text': neg, 'clip': ['1', 1]}},
        '6': {'class_type': 'KSampler', 'inputs': {'model': ['1', 0], 'positive': ['4', 0], 'negative': ['5', 0],
              'latent_image': ['3', 0], 'seed': seed, 'steps': steps, 'cfg': cfg, 'sampler_name': 'euler_ancestral',
              'scheduler': 'normal', 'denoise': denoise}},
        '7': {'class_type': 'VAEDecode', 'inputs': {'samples': ['6', 0], 'vae': ['1', 2]}},
        '8': {'class_type': 'SaveImage', 'inputs': {'images': ['7', 0], 'filename_prefix': 'wg_manga'}},
    }
    if mask is not None:
        wf['9'] = {'class_type': 'LoadImage', 'inputs': {'image': mp.upload(mask.convert('RGB'), f'wgm_m_{uuid.uuid4().hex[:8]}.png')}}
        wf['10'] = {'class_type': 'ImageToMask', 'inputs': {'image': ['9', 0], 'channel': 'red'}}
        wf['11'] = {'class_type': 'SetLatentNoiseMask', 'inputs': {'samples': ['3', 0], 'mask': ['10', 0]}}
        wf['6']['inputs']['latent_image'] = ['11', 0]
    return run(wf, '8').convert('RGB')

def birefnet(img):
    """BiRefNet 去背 → 0~1 的 alpha（和 img 同尺寸）"""
    wf = {
        '1': {'class_type': 'LoadImage', 'inputs': {'image': mp.upload(img.convert('RGB'), f'wgm_bg_{uuid.uuid4().hex[:8]}.png')}},
        '2': {'class_type': 'LoadBackgroundRemovalModel', 'inputs': {'bg_removal_name': BIREF}},
        '3': {'class_type': 'RemoveBackground', 'inputs': {'bg_removal_model': ['2', 0], 'image': ['1', 0], 'resolution': 1024}},
        '4': {'class_type': 'MaskToImage', 'inputs': {'mask': ['3', 0]}},
        '5': {'class_type': 'SaveImage', 'inputs': {'images': ['4', 0], 'filename_prefix': 'wg_mask'}},
    }
    m = run(wf, '5').convert('L').resize(img.size, Image.BILINEAR)
    return np.array(m).astype(float) / 255

# ---------- 提示詞 ----------
STY = ('masterpiece, best quality, amazing quality, anime screencap, anime coloring, cel shading, clean thin lineart, '
       'detailed eyes, beautiful detailed face, natural proportions, slender neck, sloped shoulders, character portrait')
NEG = (mp.NEG + ', pixel art, pixelated, jpeg artifacts, chibi, sketch, monochrome, deformed, long neck, extra ears, '
       'western cartoon, comic, black eyes, empty eyes, dot eyes, big nose, red nose, broad shoulders, headband, hairband, '
       'hair ornament, angel ring, ribbed sweater, cable knit, stripes, pattern, sweater pattern')
# 個別角色的補充（正、負）
FIX = {
    'yizhen': ('(crimson red eyes:1.5), red irises, matte black hair, no hair highlight', 'purple eyes, grey eyes, violet eyes, shiny hair, hair highlight, white hair'),
    'xinyi': ('(crimson red eyes:1.4), red irises', 'purple eyes, grey eyes'),
    'mingzhe': ('smooth skin, plain green face, clean simple face, few lines', 'wrinkles, detailed scales, intricate, many lines, cracks, spots, dark spots, freckles, patterns on face, scales on face'),
    'shijie': ('smooth simple scales, clean simple face, few lines', 'wrinkles, detailed scales, intricate, many lines, cracks'),
    'jiahao': ('smooth simple scales, clean simple face, few lines', 'wrinkles, detailed scales, intricate, many lines, cracks'),
}
# 惡魔的角：短一點、整支在畫面內（不然會被肖像上緣切平）
for _k in ('jiaming', 'meihua'):
    FIX[_k] = ('(short curved horns:1.3), small horns, horns fully inside the frame', 'long horns, tall horns, horns out of frame, cropped')
# 美華：衣服要寬鬆、霧面（不要貼身、反光）
FIX['meihua'] = (FIX['meihua'][0] + ', (loose oversized plain sweater:1.3), smooth matte fabric, modest, flat chest area',
                 FIX['meihua'][1] + ', tight clothes, shiny clothes, latex, glossy, large breasts, cleavage, form-fitting')
# 惠如：模型容易在人物周圍畫一圈青綠色光暈
FIX['huiru'] = ('', 'glow, aura, outline, rim light, colored outline, teal outline')
SEED = {'mingzhe': 1, 'huiru': 2, 'meihua': 2}   # 換過隨機種子的角色（重跑時才會一樣）

# 哪些角色需要哪些線索表情（只做會用到的，控制檔案大小）：
#   含藥鼓頰、打哈欠（借用想睡）只會出現在給藥的病人；想睡、酒醉是病例本身的表情
GIVE = ['boyu', 'jiahao', 'junhong', 'shuhao', 'wenbin', 'xiaoqing', 'yating', 'yawen', 'zhihao', 'zhiwei', 'zonghan']
def need(k):
    e = []
    if k in GIVE or k in ('yizhen', 'wanting'): e.append('sleepy')
    if k in ('jiaming', 'junjie'): e.append('drunk')
    if k in GIVE: e.append('puff')
    return e

def prompt(k, sp):
    p = mp.prompt_for(k, sp).replace('masterpiece, best quality, pixel art, 16-bit rpg character portrait', STY)
    p = p.replace('muted warm palette, clean dark outlines, ', 'muted warm palette, ')
    p = p.replace(' sweater, casual clothes', ' sweater, solid color plain sweater, simple clothes')
    e = f"{mp.cname(sp['eye'])} eyes"; p = p.replace(e, f'({e}:1.3)', 1)
    if sp.get('race') == 'demon': p += ', small horns'
    if k in FIX: p += ', ' + FIX[k][0]
    return p
def negative(k): return NEG + (', ' + FIX[k][1] if k in FIX else '')

# ---------- 臉的位置（160 座標，取自目前的肖像） ----------
def face_meta(k):
    m = mp.analyze(Image.open(mp.OUT / f'{k}.webp')); m.update(mp.META_FIX.get(k, {}))
    ey = (m['L'][1] + m['R'][1]) / 2
    return dict(ex=(m['L'][0], m['R'][0]), ey=ey, mx=m['M'][0], my=m['M'][1])
def face_box(fm):
    """臉的正方形裁切範圍（大圖座標）：以兩眼與嘴之間為中心，邊長 64（160 座標）"""
    cx = (fm['ex'][0] + fm['ex'][1]) / 2; cy = (fm['ey'] + fm['my']) / 2 - 2; s = 64
    x0, y0 = int(round((cx - s / 2) * K)), int(round((cy - s / 2) * K)); n = int(s * K)
    return x0, y0, x0 + n, y0 + n
FS = 1024                   # 臉放大重畫的尺寸

def to_face(xy, box):
    """160 座標 → 放大臉圖（1024）座標"""
    x0, y0, x1, _ = box; r = FS / (x1 - x0)
    return ((xy[0] * K - x0) * r, (xy[1] * K - y0) * r)

def ellipse_mask(size, box, feather):
    m = Image.new('L', size, 0); ImageDraw.Draw(m).ellipse(box, fill=255)
    return m.filter(ImageFilter.GaussianBlur(feather))

def paste_face(big, face, box, mask=None):
    x0, y0, x1, y1 = box; n = x1 - x0
    f = face.resize((n, n), Image.LANCZOS)
    if mask is None: mask = ellipse_mask((n, n), (n * .08, n * .04, n * .92, n * .98), n * .05)
    else: mask = mask.resize((n, n), Image.BILINEAR)
    out = big.copy(); out.paste(f, (x0, y0), mask); return out

# ---------- 生成 ----------
def seed_of(k, s=0): return (sum(map(ord, k)) * 7919 + s * 101) % 2**31

def gen_base(k, sp, s=0, denoise=.72):
    im = Image.open(mp.OUT / f'{k}.webp').convert('RGBA')
    b = Image.new('RGBA', im.size, mp.BG_FIX.get(k, BGC) + (255,)); b.alpha_composite(im)
    init = b.convert('RGB').resize((WB, HB), Image.LANCZOS).filter(ImageFilter.GaussianBlur(2.5))
    return sample(init, prompt(k, sp), negative(k), seed_of(k, s), denoise)

def face_detail(k, sp, big, fm, s=0, denoise=.36):
    box = face_box(fm)
    crop = big.crop(box).resize((FS, FS), Image.LANCZOS)
    pos = prompt(k, sp).replace('upper body, bust, ', '') + ', close-up, face focus, detailed eyes, clean lineart'
    face = sample(crop, pos, negative(k), seed_of(k, s) + 7, denoise)
    return paste_face(big, face, box), face, box

# 表情：遮罩範圍（160 座標的函式）、提示詞、denoise
def m_sleepy(fm):
    (lx, rx), ey = fm['ex'], fm['ey']
    return [('ell', (lx - 13, ey - 13, lx + 12, ey + 10)), ('ell', (rx - 12, ey - 13, rx + 13, ey + 10))]
def m_drunk(fm):
    (lx, rx), ey, my = fm['ex'], fm['ey'], fm['my']
    return [('ell', (lx - 16, ey - 14, rx + 16, my + 9))]
def m_puff(fm):
    (lx, rx), ey, my, mx = fm['ex'], fm['ey'], fm['my'], fm['mx']
    return [('ell', (lx - 14, ey + 6, rx + 14, my + 11))]
EXPR = {
    'sleepy': (m_sleepy, '(sleepy:1.3), drowsy, (half-closed eyes:1.6), (droopy heavy eyelids:1.4), eyelids lowered over the irises, tired', 'wide open eyes, round eyes, closed eyes, smile', .5),
    'drunk': (m_drunk, '(drunk:1.3), (flushed red face:1.4), (blush on cheeks:1.3), blush lines, unfocused dazed eyes, half-lidded eyes, wavy mouth', 'pale, sharp eyes, wide open eyes, mole, spots, beauty mark, red nose', .5),
    'puff': (m_puff, '(puffed cheeks:1.2), cheeks full of liquid, holding breath, closed lips pressed together, mouth closed', 'open mouth, teeth, smile, tongue, drool, sweat, spots, freckles, mole, wavy mouth', .55),
}
def expr_mask(spec, box):
    m = Image.new('L', (FS, FS), 0); d = ImageDraw.Draw(m)
    for kind, (a, b, c, e) in spec:
        p0 = to_face((a, b), box); p1 = to_face((c, e), box)
        d.ellipse((p0[0], p0[1], p1[0], p1[1]), fill=255)
    return m.filter(ImageFilter.GaussianBlur(14))

def prepaint(face, box, fm, name):
    """先在放大的臉上粗畫表情（眼皮蓋下來、臉紅），模型再細修：比只靠提示詞穩定"""
    if name not in ('sleepy', 'drunk'): return face
    im = face.copy(); a = np.array(face).astype(int)
    (lx, rx), ey = fm['ex'], fm['ey']
    sx, sy = to_face(((lx + rx) / 2, ey + 13), box)             # 眼下臉頰的膚色
    skin = tuple(int(v) for v in np.median(a[int(sy) - 12:int(sy) + 12, int(sx) - 40:int(sx) + 40].reshape(-1, 3), 0))
    d = ImageDraw.Draw(im, 'RGBA'); r = FS / (box[2] - box[0]) * K       # 160 座標一格 → 臉圖像素
    f = .62 if name == 'sleepy' else .4                       # 蓋住眼睛的比例
    for x in (lx, rx):
        cx, cy = to_face((x, ey), box); w, h = 9.5 * r, 7.5 * r
        top, low = cy - h, cy - h + 2 * h * f
        # 只蓋眼睛本身（上緣不超過眼眶，才不會蓋到瀏海）
        d.polygon([(cx - w, top + 3), (cx, top - 3), (cx + w, top + 3), (cx + w, low - 2), (cx, low + 6), (cx - w, low - 2)], fill=skin + (255,))
        d.line([(cx - w, low - 2), (cx, low + 6), (cx + w, low - 2)], fill=OL + (255,), width=int(1.4 * r))
    if name == 'drunk':
        # 臉紅：一般膚色淡淡一層；綠、紅、藍這類非人膚色要用亮粉紅加斜線（動畫的害羞線），不然看不出來
        odd = abs(skin[0] - skin[1]) > 60 or skin[1] > skin[0] or skin[2] > skin[0]
        for x in (lx, rx):
            cx, cy = to_face((x, ey + 13), box)
            d.ellipse((cx - 10 * r, cy - 4 * r, cx + 10 * r, cy + 4 * r), fill=(255, 120, 140, 150) if odd else (214, 92, 74, 70))
            if odd:
                for t in (-5, 0, 5):
                    d.line([(cx + (t + 1.5) * r, cy - 2.5 * r), (cx + (t - 1.5) * r, cy + 2.5 * r)], fill=(190, 40, 60, 255), width=int(.9 * r))
    return im

def gen_expr(k, sp, face, box, fm, name, s=0):
    fn, add, neg_add, den = EXPR[name]
    base = face; face = prepaint(face, box, fm, name)
    pos = prompt(k, sp).replace('calm neutral expression, closed mouth, ', '').replace('upper body, bust, ', '') + ', close-up, face focus, ' + add
    neg = negative(k).replace('open mouth, smile, ', '') + ', ' + neg_add
    m = expr_mask(fn(fm), box)
    out = sample(face, pos, neg, seed_of(k, s) + 31 + len(name), den, mask=m)
    return Image.composite(out, base, m), m          # 遮罩外的像素和平常完全一樣


# ---------- 後製：去背、縮小、描邊 ----------
def bg_color(big, a):
    px = np.array(big).reshape(-1, 3)[a.reshape(-1) < .02]
    return np.median(px, 0) if len(px) > 100 else np.array(BGC, float)

def shrink(big, a, colors=64, line=.30, ink=.75, solid=None, pal=None):
    """大圖＋alpha → 2 倍圖（RGBA）。solid：沿用的外輪廓（表情圖和平常的圖輪廓一致）"""
    c = np.array(big).astype(float); B = bg_color(big, a)
    # 解背景色：半透明的邊緣像素還原成前景色
    aa = np.clip(a, 1e-3, 1)[..., None]
    fgc = np.clip((c - (1 - aa) * B) / aa, 0, 255); fgc[a < .05] = 0
    # 線稿：比周圍暗很多的像素
    lum = (c * [.3, .59, .11]).sum(2)
    loc = np.array(Image.fromarray(lum.astype(np.uint8)).filter(ImageFilter.GaussianBlur(5))).astype(float)
    lm = (((loc - lum) > 28) | (lum < 45)) & (a > .5)
    # 前乘 alpha 後縮小（邊緣不會混到背景色）
    pm = fgc * a[..., None]
    blk = lambda x: x.reshape(H2, F, W2, F, *x.shape[2:]).mean((1, 3))
    A = blk(a); col = blk(pm) / np.maximum(A, 1e-3)[..., None]
    cov = blk(lm.astype(float))
    fl = lum.reshape(H2, F, W2, F).transpose(0, 2, 1, 3).reshape(H2, W2, F * F)
    fc = fgc.reshape(H2, F, W2, F, 3).transpose(0, 2, 1, 3, 4).reshape(H2, W2, F * F, 3)
    fl = np.where(lm.reshape(H2, F, W2, F).transpose(0, 2, 1, 3).reshape(H2, W2, F * F), fl, 999)
    mn = np.take_along_axis(fc, fl.argmin(2)[:, :, None, None], 2)[:, :, 0]
    kk = np.clip((cov - line * .5) / line, 0, 1)[..., None] * ink
    col = col * (1 - kk) + mn * kk
    if solid is None:
        solid = A > .5
        m = Image.fromarray(solid.astype(np.uint8) * 255)        # 先開後閉：去掉一顆一顆的鋸齒
        m = m.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
        solid = np.array(m) > 0
        solid[H2 - 6:, :] |= A[H2 - 6:, :] > .2                 # 身體貼齊畫面下緣
        # 去掉和主體不相連的碎塊
        solid = largest(solid)
    rgb = Image.fromarray(np.clip(col, 0, 255).astype(np.uint8))
    if pal is None: pal = rgb.quantize(colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    qi = rgb.quantize(palette=pal, dither=Image.Dither.NONE)   # 一律用「最近色」對應色盤：表情圖沿用同一個色盤，沒變的像素才會完全一樣
    q = np.array(qi.convert('RGB'))
    out = np.dstack([q, np.where(solid, 255, 0)]).astype(np.uint8)
    out[~solid] = 0
    edge = ring(solid, 2)
    out[edge] = OL + (255,)
    shrink.pal = pal
    return Image.fromarray(out, 'RGBA'), solid

def ring(m, n):
    d = m.copy()
    for _ in range(n):
        e = d.copy(); e[:, 1:] |= d[:, :-1]; e[:, :-1] |= d[:, 1:]; e[1:, :] |= d[:-1, :]; e[:-1, :] |= d[1:, :]; d = e
    return d & ~m

def largest(m):
    from collections import deque
    lab = np.zeros(m.shape, int); best, bn, n = 0, 0, 0
    H, W = m.shape
    for y in range(H):
        for x in range(W):
            if m[y, x] and not lab[y, x]:
                n += 1; q = deque([(y, x)]); lab[y, x] = n; c = 0
                while q:
                    a, b = q.popleft(); c += 1
                    for u, v in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
                        if 0 <= u < H and 0 <= v < W and m[u, v] and not lab[u, v]: lab[u, v] = n; q.append((u, v))
                if c > bn: best, bn = n, c
    return lab == best

def webp(img, lossless=True, q=90):
    b = io.BytesIO()
    if lossless: img.save(b, 'WEBP', lossless=True, quality=100, method=6)
    else: img.save(b, 'WEBP', quality=q, method=6, alpha_quality=100)
    return b.getvalue()

def patch(normal, expr, box):
    """表情圖和平常的圖不同的地方（只看臉的範圍）→ (x, y, 小方塊 RGBA)"""
    a = np.array(normal).astype(int); b = np.array(expr).astype(int)
    d = (np.abs(a - b)[..., :3].sum(2) > 0) & (a[..., 3] > 0)
    x0, y0, x1, y1 = (int(v / F) for v in box); lim = np.zeros_like(d); lim[y0:y1, x0:x1] = True; d &= lim
    if not d.any(): return None
    ys, xs = np.where(d); x0, y0, x1, y1 = max(0, xs.min() - 1), max(0, ys.min() - 1), min(W2, xs.max() + 2), min(H2, ys.max() + 2)
    return int(x0), int(y0), expr.crop((x0, y0, x1, y1))

# ---------- 一位角色 ----------
def make(k, look, s=0, expr=True, regen=True):
    sp = look[k]; BUILD.mkdir(parents=True, exist_ok=True); OUT.mkdir(parents=True, exist_ok=True)
    fm = face_meta(k)
    fb = BUILD / f'{k}_big.png'; ff = BUILD / f'{k}_face.png'
    if regen or not fb.exists():
        t0 = time.time(); base = gen_base(k, sp, s)
        big, face, box = face_detail(k, sp, base, fm, s)
        base.save(BUILD / f'{k}_base.png'); big.save(fb); face.save(ff)
        print(f'  {k} 底圖＋臉 {time.time() - t0:.1f}s', flush=True)
    big = Image.open(fb).convert('RGB'); face = Image.open(ff).convert('RGB'); box = face_box(fm)
    a = birefnet(big); np.save(BUILD / f'{k}_alpha.npy', a.astype(np.float16))
    img, solid = shrink(big, a); pal = shrink.pal
    img.save(OUT / f'{k}.png')
    meta = {'face': list(box)}
    if expr:
        for name in (need(k) if expr is True else expr):
            t0 = time.time(); ef, m = gen_expr(k, sp, face, box, fm, name, s)
            ef.save(BUILD / f'{k}_{name}_face.png')
            eb = paste_face(big, ef, box, mask=m)      # 只貼表情遮罩的範圍，其他像素和平常完全一樣
            eimg, _ = shrink(eb, a, solid=solid, pal=pal)
            p = patch(img, eimg, box)
            if p:
                x, y, pi = p; pi.save(OUT / f'{k}_{name}.png'); meta[name] = [x, y]
            print(f'  {k} {name} {time.time() - t0:.1f}s', flush=True)
    (OUT / f'{k}.json').write_text(json.dumps(meta))
    return img

# ---------- 身體層（觀察吞服做動作時，抹掉那一邊垂下的手臂）----------
Y_ARM, ARM_L, ARM_R = 131, 38, 122            # 160 座標：肩膀以下、軀幹左右緣以外的是手臂（和 make_body.py 相同）
BODY_NEG = 'arms, hands, arms at sides, sleeves hanging, extra arms, lowres, blurry, 3d, text, watermark, gradient background'
def body(k, look, s=0, denoise=.6):
    """tools/manga/<鍵>_body.png：和肖像同尺寸，兩側手臂抹掉、軀幹側面由模型補畫"""
    sp = look[k]
    big = Image.open(BUILD / f'{k}_big.png').convert('RGB'); a = np.load(BUILD / f'{k}_alpha.npy').astype(float)
    norm = np.array(Image.open(OUT / f'{k}.png').convert('RGBA'))
    solid = norm[..., 3] > 0; solid &= ~ring(solid, 0) if False else solid
    # 2 倍圖的外輪廓（不含描邊）→ 軀幹範圍
    core = solid & ~ring(~solid, 2)
    tm = core.copy(); yz, lz, rz = Y_ARM * Z, ARM_L * Z, ARM_R * Z
    tm[yz:, :lz] = False; tm[yz:, rz + 1:] = False
    # 大圖：手臂範圍塗成背景色，軀幹側緣加深一點提示側面
    B = bg_color(big, a); c = np.array(big).astype(float)
    tb = np.array(Image.fromarray(tm.astype(np.uint8) * 255).resize((WB, HB), Image.NEAREST)) > 0
    arm = (a > .3) & ~tb; arm[:yz * F - 12] = False
    c[arm] = B
    init = Image.fromarray(c.astype(np.uint8))
    mm = np.zeros((H2, W2), np.uint8); mm[yz - 8:, :lz + 12] = 255; mm[yz - 8:, rz - 10:] = 255
    mask = Image.fromarray(mm).resize((WB, HB), Image.NEAREST).filter(ImageFilter.GaussianBlur(10))
    pos = (STY + ', ' + mp.WHO.get(k, 'solo') + ', solo, upper body, front view, (arms behind back:1.3), narrow shoulders, ' +
           mp.RACE.get(sp['race'], '') + f", {mp.cname(sp['cloth'])} sweater, solid color plain sweater, plain flat background")
    out = sample(init, pos, BODY_NEG + ', ' + NEG, seed_of(k, s) + 77, denoise, mask=mask)
    out = Image.composite(out, big, mask)
    out.save(BUILD / f'{k}_bodybig.png')
    at = np.where(tb, a, 0)                       # alpha 只留軀幹
    img, _ = shrink(out, at, solid=tm, pal=None)
    # 只換掉手臂範圍那兩條側邊，其他像素和肖像完全一樣
    o = norm.copy(); band = np.zeros((H2, W2), bool); band[(Y_ARM - 4) * Z:, :] = True; band[:, lz + 12:rz - 10] = False
    bi = np.array(img); o[band] = bi[band]
    Image.fromarray(o, 'RGBA').save(OUT / f'{k}_body.png')
    return o

def body_strips(k):
    """遊戲用的兩條側邊（左 x0–43、右 x116–159、y127 以下，160 座標）並排：2 倍是 176×130"""
    im = Image.open(OUT / f'{k}_body.png').convert('RGBA'); y = 127 * Z; w = 44 * Z
    out = Image.new('RGBA', (2 * w, H2 - y), (0, 0, 0, 0))
    out.paste(im.crop((0, y, w, H2)), (0, 0)); out.paste(im.crop((W2 - w, y, W2, H2)), (w, 0))
    return out

# ---------- 觀察吞服的手臂（2 倍，ControlNet 固定姿勢）----------
# 姿勢、草稿、錨點沿用 make_arms.py；底圖換成新的示範角色身體層，並用 ControlNet（xinsir union，線稿模式）
# 把草稿的線條當成構圖，模型只負責把手和袖子畫好。拆層（固定色｜皮膚明暗｜袖子明暗）和舊版相同，只是 2 倍。
CNET = 'xinsir_union_sdxl_promax.safetensors'
ARM_OUT = ROOT / 'tools' / 'manga_arms'
def sample_cn(init, control, pos, neg, seed, denoise, mask, strength=.75, end=.8):
    up = lambda im, t: mp.upload(im.convert('RGB'), f'wga_{t}_{uuid.uuid4().hex[:8]}.png')
    wf = {
        '1': {'class_type': 'CheckpointLoaderSimple', 'inputs': {'ckpt_name': mp.CKPT}},
        '2': {'class_type': 'LoadImage', 'inputs': {'image': up(init, 'i')}},
        '3': {'class_type': 'VAEEncode', 'inputs': {'pixels': ['2', 0], 'vae': ['1', 2]}},
        '4': {'class_type': 'CLIPTextEncode', 'inputs': {'text': pos, 'clip': ['1', 1]}},
        '5': {'class_type': 'CLIPTextEncode', 'inputs': {'text': neg, 'clip': ['1', 1]}},
        '9': {'class_type': 'LoadImage', 'inputs': {'image': up(mask, 'm')}},
        '10': {'class_type': 'ImageToMask', 'inputs': {'image': ['9', 0], 'channel': 'red'}},
        '11': {'class_type': 'SetLatentNoiseMask', 'inputs': {'samples': ['3', 0], 'mask': ['10', 0]}},
        '12': {'class_type': 'ControlNetLoader', 'inputs': {'control_net_name': CNET}},
        '13': {'class_type': 'SetUnionControlNetType', 'inputs': {'control_net': ['12', 0], 'type': 'canny/lineart/anime_lineart/mlsd'}},
        '14': {'class_type': 'LoadImage', 'inputs': {'image': up(control, 'c')}},
        '15': {'class_type': 'ControlNetApplyAdvanced', 'inputs': {'positive': ['4', 0], 'negative': ['5', 0], 'control_net': ['13', 0],
               'image': ['14', 0], 'strength': strength, 'start_percent': 0.0, 'end_percent': end, 'vae': ['1', 2]}},
        '6': {'class_type': 'KSampler', 'inputs': {'model': ['1', 0], 'positive': ['15', 0], 'negative': ['15', 1],
              'latent_image': ['11', 0], 'seed': seed, 'steps': 30, 'cfg': 6.0, 'sampler_name': 'euler_ancestral',
              'scheduler': 'normal', 'denoise': denoise}},
        '7': {'class_type': 'VAEDecode', 'inputs': {'samples': ['6', 0], 'vae': ['1', 2]}},
        '8': {'class_type': 'SaveImage', 'inputs': {'images': ['7', 0], 'filename_prefix': 'wg_arm'}},
    }
    return run(wf, '8').convert('RGB')

def arm_base(ctx='yating'):
    """示範角色（身體層，兩側沒有手臂）放在場景座標 (240,36)，4 倍畫布"""
    import make_hands as mh
    S = mh.S; b = Image.open(OUT / f'{ctx}_body.png').convert('RGBA')
    can = Image.new('RGBA', (640 * S, 280 * S), (74, 62, 58, 255))
    can.alpha_composite(b.resize((160 * S, 192 * S), Image.LANCZOS), (240 * S, 36 * S))
    return can

def lineart(img):
    """控制圖：深色描邊 → 黑底白線"""
    a = np.array(img.convert('RGB')).astype(int); lum = (a * [.3, .59, .11]).sum(2)
    loc = np.array(Image.fromarray(lum.astype(np.uint8)).filter(ImageFilter.GaussianBlur(4))).astype(float)
    e = ((loc - lum) > 22) | (lum < 60)
    return Image.fromarray((e * 255).astype(np.uint8)).convert('RGB')

ARM_STY = ('masterpiece, best quality, anime screencap, anime coloring, cel shading, clean thin lineart, 1girl, cat ears, '
           'brown bob hair, orange sweater, upper body, (perfect hands:1.2), five fingers, detailed fingers')
def arm_gen(name, seed, denoise=.62, strength=.75):
    import make_arms as ma, make_hands as mh
    S = mh.S; k, meta = ma.sketch(name)
    reg = mh.reg1x(k, meta.get('clip', 222)); box = mh.window(reg)
    comp = arm_base(); comp.alpha_composite(k.img)
    crop = tuple(v * S for v in box)
    init = comp.convert('RGB').crop(crop)
    m = Image.fromarray(((reg > 0) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))
    m = m.resize((640 * S, 280 * S), Image.NEAREST).filter(ImageFilter.GaussianBlur(S)).crop(crop)
    pos = f'{ARM_STY}, {ma.POSES[name][1]}, opaque solid sleeve, muted warm palette'
    big = sample_cn(init, lineart(init), pos, mh.NEG + ', ' + NEG + ', transparent, see-through', seed, denoise, m, strength)
    return big, box, reg, meta

def arm_extract(name, big, box, reg, meta, z=Z):
    """make_hands.extract 的 2 倍版：拆成固定色、皮膚明暗、袖子明暗三格；off 仍記 640 座標（寬高也是 640 座標）"""
    import make_hands as mh, make_arms as ma
    FIXR, SKINR, SLEEVER = mh.FIX, mh.SKIN, mh.SLEEVE
    x0, y0, x1, y1 = box
    if name not in ma.KEEP_CUP: reg = np.where(reg == FIXR, 0, reg)
    R = np.kron(reg, np.ones((z, z), np.uint8))
    small = np.array(big.resize(((x1 - x0) * z, (y1 - y0) * z), Image.LANCZOS)).astype(float)
    full = np.zeros((280 * z, 640 * z, 3)); full[y0 * z:y1 * z, x0 * z:x1 * z] = small
    m = R > 0
    lum = (full * [.3, .59, .11]).sum(2); sat = full.max(2) - full.min(2)
    dark = m & ((lum < 72) | ((lum < 120) & (sat < 45)))
    fix = np.zeros((280 * z, 640 * z, 4), np.uint8)
    fx = m & ((R == FIXR) | dark)
    fix[fx, :3] = full[fx].astype(np.uint8); fix[dark, :3] = mh.OLC; fix[fx, 3] = 255
    body_ = m & ~dark & ((R == SKINR) | (R == SLEEVER))
    bf = full[..., 2] / np.maximum(full.sum(2), 1)
    R = R.copy(); R[body_ & (bf > .215)] = SKINR; R[body_ & (bf <= .215)] = SLEEVER
    for A_, B_ in ((SKINR, SLEEVER), (SLEEVER, SKINR)):
        isA = R == A_; n = np.zeros(R.shape, int)
        n[1:] += isA[:-1]; n[:-1] += isA[1:]; n[:, 1:] += isA[:, :-1]; n[:, :-1] += isA[:, 1:]
        R[isA & (n < 2) & body_] = B_
    shades = {}
    for RR in (SKINR, SLEEVER):
        rr = (R == RR) & ~dark; g = np.zeros((280 * z, 640 * z, 2), np.uint8)
        if rr.any():
            ref = np.percentile(lum[rr], 88); v = np.clip(lum / max(ref, 1), 0, 1)
            q = np.array(mh.SKIN_LEVELS if RR == SKINR else (.62, .78, .9, 1.0)); v = q[np.abs(v[..., None] - q).argmin(-1)]
            g[rr, 0] = (v[rr] * 255).astype(np.uint8); g[rr, 1] = 255
        shades[RR] = g
    sk = shades[SKINR][..., 0].astype(float) / 255
    skin_rgb = np.dstack([sk, sk ** 1.5, sk ** 1.9]) * 255
    edge = ring(m, z)                                   # 外框描邊（2 倍圖是 2px，和肖像一樣粗）
    fix[edge] = mh.OLC + (255,)
    allm = m | edge
    ys, xs = np.where(allm)
    bx0, by0 = xs.min() // z * z, ys.min() // z * z; bx1, by1 = -(-(xs.max() + 1) // z) * z, -(-(ys.max() + 1) // z) * z
    w, h = bx1 - bx0, by1 - by0
    atlas = Image.new('RGBA', (w * 3, h), (0, 0, 0, 0))
    atlas.paste(Image.fromarray(fix[by0:by1, bx0:bx1], 'RGBA'), (0, 0))
    for i, RR in enumerate((SKINR, SLEEVER)):
        g = shades[RR][by0:by1, bx0:bx1]
        rgb = skin_rgb[by0:by1, bx0:bx1].astype(np.uint8) if RR == SKINR else np.dstack([g[..., 0]] * 3)
        atlas.paste(Image.fromarray(np.dstack([rgb, g[..., 1]]), 'RGBA'), (w * (i + 1), 0))
    meta = dict(meta); meta['off'] = [int(bx0 // z), int(by0 // z), int(w // z), int(h // z)]
    return atlas, meta

def arms(names, seeds=2):
    (BUILD / 'arms').mkdir(parents=True, exist_ok=True)
    for n in names:
        for s_ in range(seeds):
            seed = (sum(map(ord, n)) * 7919 + s_ * 101 + 7) % 2**31
            t0 = time.time(); big, box, reg, meta = arm_gen(n, seed)
            big.save(BUILD / 'arms' / f'{n}_{s_}_big.png')
            atlas, meta = arm_extract(n, big, box, reg, meta)
            atlas.save(BUILD / 'arms' / f'{n}_{s_}.png'); (BUILD / 'arms' / f'{n}_{s_}.json').write_text(json.dumps(meta))
            print(f'  手臂 {n}_{s_} {time.time() - t0:.1f}s', flush=True)

# ---------- 嵌回 index.html ----------
# 有 tools/manga/<鍵>.png 的角色用 2 倍新圖，其他沿用 tools/portraits/ 的舊圖（遊戲依圖寬自動判斷倍率）。
def pick_arms(spec):
    ARM_OUT.mkdir(parents=True, exist_ok=True)
    for it in spec.split(','):
        n, s_ = it.split(':')
        (ARM_OUT / f'{n}.png').write_bytes((BUILD / 'arms' / f'{n}_{s_}.png').read_bytes())
        (ARM_OUT / f'{n}.json').write_text((BUILD / 'arms' / f'{n}_{s_}.json').read_text())

def meta160(img):
    small = img.resize((160, 192), Image.LANCZOS)
    m = mp.analyze(small); return m

def replace_block(src, m0, m1, block, after=None):
    i, j = src.find(m0), src.find(m1)
    if i < 0:
        if not after: raise SystemExit('找不到區塊 ' + m0)
        k = src.index(after) + len(after); return src[:k] + '\n' + block + src[k:]
    return src[:i] + block + src[j + len(m1):]

def embed(html=None, keys=None):
    html = pathlib.Path(html or mp.HTML); src = html.read_text(encoding='utf-8')
    new = sorted(p.stem for p in OUT.glob('*.png') if '_' not in p.stem)
    if keys is not None: new = [k for k in new if k in keys]
    rows, faces, size = [], [], {'p': 0, 'f': 0, 'b': 0, 'a': 0}
    for p in sorted(mp.OUT.glob('*.webp')):
        k = p.stem
        if k in new:
            img = Image.open(OUT / f'{k}.png').convert('RGBA'); b = webp(img)
            m = meta160(img); m.update(mp.META_FIX.get(k, {}))
            v = [*m['L'], *m['R'], *m['M'], m['fl'], m['fr'], m.get('nomouth', 0)]; sk = m['skin']
            meta = json.loads((OUT / f'{k}.json').read_text())
            fr = []
            for name in need(k):
                if name in meta:
                    fb = webp(Image.open(OUT / f'{k}_{name}.png').convert('RGBA')); size['f'] += len(fb)
                    fr.append(f"{name}:['{base64.b64encode(fb).decode()}',{meta[name][0]},{meta[name][1]}]")
            if fr: faces.append(f" {k}:{{{','.join(fr)}}}")
        else:
            b = p.read_bytes(); vv, sk = mp.meta(k); v = vv
        size['p'] += len(b)
        rows.append(f" {k}:['{base64.b64encode(b).decode()}',{json.dumps([round(float(x), 1) for x in v])},'{sk}']")
    src = replace_block(src, mp.MARK0, mp.MARK1,
        f'{mp.MARK0}（tools/make_portraits.py／make_manga.py --embed 產生，請勿手改：[webp（160×192 或 2 倍 320×384）, [左眼x,y,右眼x,y,嘴x,y,臉左緣,臉右緣,嘴被遮住]（160 座標）, 膚色]）*/\n'
        'var WG_PORTRAIT={\n' + ',\n'.join(rows) + f'\n}};\n{mp.MARK1}')
    F0, F1 = '/* FACE:BEGIN', '/* FACE:END */'
    src = replace_block(src, F0, F1, f'{F0}（tools/make_manga.py --embed 產生，請勿手改：線索表情小圖 [webp, x, y]，肖像原尺寸座標）*/\n'
        'var WG_FACE={\n' + ',\n'.join(faces) + f'\n}};\n{F1}', after=mp.MARK1)
    # 身體層
    import make_body as mb
    br = []
    for p in sorted(mb.OUT.glob('*.webp')):
        k = p.stem
        b = webp(body_strips(k)) if k in new and (OUT / f'{k}_body.png').exists() else mb.strips(p)
        size['b'] += len(b); br.append(f" {k}:'{base64.b64encode(b).decode()}'")
    src = replace_block(src, mb.MARK0, mb.MARK1, f'{mb.MARK0}（tools/make_body.py／make_manga.py --embed 產生，請勿手改：抹掉手臂後兩側的長條 webp，左 x0–43、右 x116–159，y127 以下（160 座標；2 倍圖的長條也是 2 倍））*/\n'
        'var WG_BODY={\n' + ',\n'.join(br) + f'\n}};\n{mb.MARK1}')
    # 手臂
    import make_arms as ma, make_hands as mh
    ar = []
    for p in sorted(ma.OUT.glob('*.png')):
        n = p.stem; q = ARM_OUT / f'{n}.png'
        src_p = q if q.exists() else p
        meta = json.loads(src_p.with_suffix('.json').read_text()); b = mh.webp(src_p); size['a'] += len(b)
        ar.append(f" {n}:['{base64.b64encode(b).decode()}',{json.dumps(meta, separators=(',', ':'))}]")
    src = replace_block(src, ma.MARK0, ma.MARK1, f'{ma.MARK0}（tools/make_arms.py／make_manga.py --embed 產生，請勿手改：[webp 三格並排（可為 2 倍）, {{off:[x,y,寬,高]（640 座標）, cup:杯子左上角, liq:杯口液面}}]）*/\n'
        'var WG_ARMS={\n' + ',\n'.join(ar) + f'\n}};\n{ma.MARK1}')
    html.write_text(src, encoding='utf-8')
    print('嵌入（原始位元組）', {k: f'{v / 1024:.1f} KB' for k, v in size.items()}, '整頁', f'{len(src.encode()) / 1024:.0f} KB')

if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    flags = {a for a in sys.argv[1:] if a.startswith('--')}
    seed = next((int(a.split('=')[1]) for a in flags if a.startswith('--seed=')), 0)
    if '--embed' in flags and not args and '--all' not in flags: embed(); sys.exit()
    look, _ = mp.templates(['yating'])
    keys = list(look) if '--all' in flags else args
    if '--missing' in flags: keys = [k for k in look if not (OUT / f'{k}.png').exists()]
    for k in keys:
        t0 = time.time()
        make(k, look, SEED.get(k, seed), expr='--noexpr' not in flags, regen='--face' not in flags and '--keep' not in flags)
        if '--nobody' not in flags: body(k, look)
        print(f'{k} 完成 {time.time() - t0:.0f}s', flush=True)
    if '--arms' in flags:
        import make_arms as ma; arms([n for n in ma.POSES if not (ARM_OUT / f'{n}.png').exists()])
    if '--embed' in flags: embed()

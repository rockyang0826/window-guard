# 窗口守門人：用本機 ComfyUI（StabilityMatrix）重繪病人角色圖，再嵌回 index.html
#
# 流程（以 LOOK 的角色鍵為單位）：
#   1. 從 index.html 取出原本的程式繪製（paint），在無頭瀏覽器畫出每個角色的 normal 圖當「底稿」
#      → 底稿決定頭、眼、嘴的位置，遊戲裡杯子、紅圈、表情疊加的座標才對得上。
#   2. 底稿放大後送進 ComfyUI 做 img2img（waiIllustrious SDXL），提示詞由 LOOK 的種族、髮型、顏色組成。
#   3. 縮回 160×192、去背、量化色盤、加 1px 深色描邊（和 pixelize 一樣），存到 tools/portraits/<鍵>.webp。
#   4. --embed：把 tools/portraits/ 全部寫進 index.html 的 PORTRAIT 區塊（base64）。
#   表情（happy、drunk、sleepy、puff…）不另外生成，由遊戲在圖上用程式疊加（見 index.html 的 moodOver）。
#
# 用法：
#   先開 ComfyUI：C:/AI/StabilityMatrix/Data/Packages/ComfyUI/venv/Scripts/python.exe main.py --port 8188
#   python tools/make_portraits.py                 只補還沒有圖的角色
#   python tools/make_portraits.py yating fake     重畫指定角色（會覆蓋）
#   python tools/make_portraits.py --all           全部重畫
#   python tools/make_portraits.py --embed         只把現有的圖嵌回 index.html
#   python tools/make_portraits.py --sheet         產生總覽圖 tools/build/portraits_sheet.png（含各表情）
# 需要：pillow、numpy、playwright（已裝 chromium）。原始大圖存在 tools/build/（不要提交）。
import sys, json, re, io, time, base64, random, pathlib, urllib.request, urllib.parse, uuid
import numpy as np
from collections import Counter
from PIL import Image, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
HTML = ROOT / 'index.html'
OUT = ROOT / 'tools' / 'portraits'
BUILD = ROOT / 'tools' / 'build' / 'portraits'
API = 'http://127.0.0.1:8188'
CKPT = 'waiIllustriousSDXL_v170.safetensors'
W0, H0 = 160, 192          # 遊戲裡的原生尺寸
SCALE = 5                  # 送進模型的尺寸 800×960
BG = (236, 230, 218)       # 底稿背景（暖灰，方便去背）
BG_FIX = {'xiaoqing': (112, 78, 92)}   # 髮色太淺、和背景太像的角色改用深一點的背景

# ---------- 角色描述 ----------
RACE = {
    'elf': 'elf, long pointy ears',
    'orc': 'orc, green skin, small lower tusks',
    'dwarf': 'dwarf, stocky, round nose',
    'cat': 'cat ears',
    'wolf': 'wolf ears, grey animal ears on head',
    'mer': 'merfolk, pale teal skin, fin ears, fish fin ears',
    'demon': 'demon, curved ivory horns, reddish skin, pointy ears',
    'vamp': 'vampire, very pale skin, pointy ears',
    'liz': 'lizardman, reptile, green scales, scaly skin, head frill, no hair',
    'human': '',
}
HAIR = {
    'long': 'long hair', 'bob': 'bob cut', 'short': 'short hair', 'pony': 'ponytail',
    'bun': 'hair bun', 'oldbun': 'grey hair bun, elderly', 'spiky': 'spiky hair',
    'mohawk': 'mohawk', None: '',
}
# 性別、年紀（依病例的姓名與出生年推定；全部虛構）
WHO = {
    'xiaoqing': '1girl', 'zhihao': '1boy, adult man', 'daming': '1boy, middle-aged man',
    'yating': '1girl, adult woman', 'fake': '1girl, young woman, freckles',
    'jianguo': '1boy, middle-aged man', 'meiling': '1girl', 'jiaming': '1boy',
    'yizhen': '1girl', 'mingzhe': '1boy', 'yawen': '1girl', 'junhong': '1boy',
    'huiru': '1girl', 'xiulan': '1girl, old woman, wrinkles', 'zonghan': '1boy',
    'yaqi': '1girl', 'zhiwei': '1boy, muscular', 'boyu': '1boy, young man',
    'meihua': '1girl, mature woman', 'wenbin': '1boy, old man, wrinkles',
    'yijun': '1girl', 'shijie': '1boy', 'peishan': '1girl', 'junjie': '1boy',
    'wanting': '1girl', 'yongfu': '1boy, middle-aged man', 'shuhao': '1boy',
    'xinyi': '1girl', 'zhiyuan': '1boy, old man', 'guanting': '1boy, young man',
    'jiahao': '1boy', 'meihui': '1girl, mature woman',
}
NAMED = {  # 粗略的顏色名稱
    'white': (240, 235, 225), 'platinum blonde': (233, 225, 204), 'blonde': (232, 192, 122),
    'grey': (170, 165, 160), 'black': (40, 36, 40), 'dark brown': (75, 55, 45),
    'brown': (122, 74, 46), 'auburn': (140, 47, 37), 'red': (200, 85, 61),
    'orange': (224, 164, 88), 'pink': (232, 133, 122), 'teal': (88, 139, 139),
    'dark teal': (62, 110, 122), 'navy blue': (47, 58, 79), 'blue': (79, 93, 140),
    'purple': (90, 75, 106), 'olive green': (122, 143, 90), 'green': (94, 127, 89),
    'beige': (242, 208, 164), 'mustard yellow': (224, 164, 88), 'dark green': (60, 90, 60),
    'taupe': (140, 106, 93), 'amber': (224, 164, 88), 'crimson': (169, 67, 47),
}
def cname(h):
    c = tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
    return min(NAMED, key=lambda n: sum((a - b) ** 2 for a, b in zip(NAMED[n], c)))

def prompt_for(k, sp):
    t = ['masterpiece, best quality, pixel art, 16-bit rpg character portrait',
         WHO.get(k, 'solo'), 'solo, upper body, bust, front view, facing viewer, looking at viewer, '
         'symmetrical, centered, head in upper half', RACE.get(sp['race'], '')]
    if sp.get('hair'):
        t.append(f"{cname(sp['hc'])} hair, {HAIR[sp['hair']]}")
    t.append(f"{cname(sp['eye'])} eyes")
    t.append(f"{cname(sp['cloth'])} sweater, casual clothes")
    if sp.get('beard'): t.append('thick beard')
    if sp.get('glasses'): t.append('round glasses')
    if sp.get('mask'): t.append('white surgical mask')
    if sp.get('ear'): t.append('small gold earrings')
    t.append('calm neutral expression, closed mouth, warm soft lighting, cozy cafe at night, '
             'muted warm palette, clean dark outlines, plain flat background, simple background')
    return ', '.join(x for x in t if x)

NEG = ('nsfw, lowres, bad anatomy, text, watermark, signature, logo, multiple people, hands, '
       'cropped head, blurry, 3d, photorealistic, open mouth, smile, teeth, frame, border, '
       'gradient background, scenery, weapon')

# ---------- 從 index.html 取出原本的繪製程式，畫底稿 ----------
def templates(keys):
    from playwright.sync_api import sync_playwright
    src = HTML.read_text(encoding='utf-8')
    a = src.index("const OL='#2D2A26';"); b = src.index('/* ---------- 日期 ---------- */')
    c = src.index('const LOOK={'); d = src.index('/* ---------- 病人（全部虛構） ---------- */')
    js = src[a:b] + src[c:d] + '\nwindow.R=k=>{const c=document.createElement("canvas");c.width=160;c.height=192;' \
        'const g=c.getContext("2d");g.save();g.scale(2,2);paint(g,LOOK[k],"normal");g.restore();pixelize(c,g);' \
        'return c.toDataURL()};window.LK=LOOK;'
    # 有 PORTRAIT 區塊時，paint 一樣是原本的向量繪製（charCanvas 才會用圖），所以底稿不受影響
    res = {}
    with sync_playwright() as p:
        br = p.chromium.launch(); pg = br.new_page(); pg.set_content('<html><body></body></html>')
        pg.add_script_tag(content=js)
        look = pg.evaluate('LK')
        for k in keys or look:
            u = pg.evaluate(f'R({json.dumps(k)})')
            res[k] = Image.open(io.BytesIO(base64.b64decode(u.split(',')[1]))).convert('RGBA')
        br.close()
    return look, res

# ---------- ComfyUI ----------
def http(path, data=None, ctype='application/json'):
    req = urllib.request.Request(API + path, data=data, headers={'Content-Type': ctype} if data else {})
    with urllib.request.urlopen(req, timeout=600) as r: return r.read()

def upload(img, name):
    b = io.BytesIO(); img.save(b, 'PNG'); bnd = uuid.uuid4().hex
    body = (f'--{bnd}\r\nContent-Disposition: form-data; name="image"; filename="{name}"\r\n'
            f'Content-Type: image/png\r\n\r\n').encode() + b.getvalue() + \
           f'\r\n--{bnd}\r\nContent-Disposition: form-data; name="overwrite"\r\n\r\ntrue\r\n--{bnd}--\r\n'.encode()
    return json.loads(http('/upload/image', body, f'multipart/form-data; boundary={bnd}'))['name']

def img2img(init, pos, neg, seed, denoise):
    name = upload(init, f'wg_{uuid.uuid4().hex[:8]}.png')
    wf = {
        '1': {'class_type': 'CheckpointLoaderSimple', 'inputs': {'ckpt_name': CKPT}},
        '2': {'class_type': 'LoadImage', 'inputs': {'image': name}},
        '3': {'class_type': 'VAEEncode', 'inputs': {'pixels': ['2', 0], 'vae': ['1', 2]}},
        '4': {'class_type': 'CLIPTextEncode', 'inputs': {'text': pos, 'clip': ['1', 1]}},
        '5': {'class_type': 'CLIPTextEncode', 'inputs': {'text': neg, 'clip': ['1', 1]}},
        '6': {'class_type': 'KSampler', 'inputs': {'model': ['1', 0], 'positive': ['4', 0], 'negative': ['5', 0],
              'latent_image': ['3', 0], 'seed': seed, 'steps': 28, 'cfg': 6.0, 'sampler_name': 'euler_ancestral',
              'scheduler': 'normal', 'denoise': denoise}},
        '7': {'class_type': 'VAEDecode', 'inputs': {'samples': ['6', 0], 'vae': ['1', 2]}},
        '8': {'class_type': 'SaveImage', 'inputs': {'images': ['7', 0], 'filename_prefix': 'window_guard'}},
    }
    pid = json.loads(http('/prompt', json.dumps({'prompt': wf}).encode()))['prompt_id']
    while True:
        h = json.loads(http(f'/history/{pid}'))
        if pid in h and h[pid].get('outputs'):
            im = h[pid]['outputs']['8']['images'][0]
            q = urllib.parse.urlencode({'filename': im['filename'], 'subfolder': im['subfolder'], 'type': im['type']})
            return Image.open(io.BytesIO(http('/view?' + q))).convert('RGB')
        if pid in h and h[pid].get('status', {}).get('status_str') == 'error':
            raise RuntimeError(json.dumps(h[pid]['status'])[:800])
        time.sleep(1)

# ---------- 後製：縮小、去背、量化、描邊 ----------
def postprocess(big, tpl, colors=48, bgc=BG):
    small = big.resize((W0, H0), Image.BOX).convert('RGB')
    a = np.array(small).astype(int)
    ta = np.array(tpl)[:, :, 3] > 0
    # 去背：從外框往內，把接近背景色、又在底稿輪廓外的像素去掉
    near = np.abs(a - np.array(bgc)).sum(2) < 60
    outside = ~np.array(Image.fromarray(ta.astype(np.uint8) * 255).filter(ImageFilter.MinFilter(5))) .astype(bool)
    cand = near | outside & (np.abs(a - np.array(bgc)).sum(2) < 120)
    bg = np.zeros_like(cand); st = [(y, x) for y in range(H0) for x in (0, W0 - 1)] + [(y, x) for x in range(W0) for y in (0, H0 - 1)]
    while st:
        y, x = st.pop()
        if 0 <= y < H0 and 0 <= x < W0 and cand[y, x] and not bg[y, x]:
            bg[y, x] = True; st += [(y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)]
    fg = ~bg
    fg[H0 - 4:, :] |= ta[H0 - 4:, :]          # 身體底部貼齊畫面下緣
    q = small.quantize(colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert('RGB')
    out = np.dstack([np.array(q), np.where(fg, 255, 0)]).astype(np.uint8)
    # 1px 描邊（和 pixelize 相同的 #2D2A26）
    edge = np.zeros_like(fg)
    edge[:, 1:] |= fg[:, :-1]; edge[:, :-1] |= fg[:, 1:]; edge[1:, :] |= fg[:-1, :]; edge[:-1, :] |= fg[1:, :]
    edge &= ~fg
    out[edge] = (45, 42, 38, 255)
    return Image.fromarray(out, 'RGBA')

def to_webp(img, colors=48):
    """量化色盤後存成無失真 WebP（iOS 16 支援），檔案約 5 KB"""
    rgb = img.convert('RGB'); al = np.array(img)[:, :, 3]
    q = np.array(rgb.quantize(colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert('RGB'))
    o = Image.fromarray(np.dstack([q, al]).astype(np.uint8), 'RGBA')
    o = Image.fromarray(np.where((al == 0)[:, :, None], 0, np.array(o)).astype(np.uint8), 'RGBA')
    b = io.BytesIO(); o.save(b, 'WEBP', lossless=True, quality=100, method=6); return b.getvalue()

def generate(keys, look, tpls, denoise, seeds=1):
    OUT.mkdir(parents=True, exist_ok=True); BUILD.mkdir(parents=True, exist_ok=True)
    for k in keys:
        sp = look[k]; tpl = tpls[k]
        bgc = BG_FIX.get(k, BG); base = Image.new('RGBA', tpl.size, bgc + (255,)); base.alpha_composite(tpl)
        init = base.convert('RGB').resize((W0 * SCALE, H0 * SCALE), Image.BILINEAR)
        pos = prompt_for(k, sp)
        for s in range(seeds):
            seed = (sum(map(ord, k)) * 7919 + s * 101) % 2**31
            t0 = time.time(); big = img2img(init, pos, NEG, seed, denoise)
            suffix = '' if seeds == 1 else f'_{s}'
            big.save(BUILD / f'{k}{suffix}_big.png')
            (OUT if seeds == 1 else BUILD).joinpath(f'{k}{suffix}.webp').write_bytes(to_webp(postprocess(big, tpl, bgc=bgc)))
            print(f'{k}{suffix}: {time.time() - t0:.1f}s', flush=True)

# ---------- 臉部位置（給遊戲疊表情用） ----------
# 自動偵測失準時，在這裡手動指定（重畫角色後要重新確認）。
# nomouth：嘴被鬍子或口罩蓋住，遊戲就不在嘴上畫表情（只畫眼睛、臉頰）
META_FIX = {
    'daming': {'skin': '#f1bb98', 'M': [80, 115], 'fl': 50, 'fr': 110, 'nomouth': 1},
    'wenbin': {'skin': '#e8ba92', 'M': [80, 116], 'fl': 50, 'fr': 110, 'nomouth': 1},
    'yongfu': {'skin': '#f3c0a3', 'M': [80, 114], 'fl': 52, 'fr': 108, 'nomouth': 1},
    'huiru': {'skin': '#fcddcc', 'nomouth': 1},
}

def analyze(img):
    """回傳 左眼、右眼、嘴的位置、臉左右緣與膚色（160×192 座標）"""
    a = np.array(img.convert('RGBA')).astype(int); rgb = a[:, :, :3]
    lum = (rgb * [.3, .59, .11]).sum(2)
    reg = rgb[92:110, 72:88].reshape(-1, 3)                       # 鼻樑一帶最常見的顏色＝膚色
    skin = np.array(Counter(map(tuple, reg)).most_common(1)[0][0])
    diff = np.abs(rgb - skin).sum(2)
    eye = {}
    for side, (x0, x1) in (('L', (50, 80)), ('R', (80, 110))):    # 眼睛＝眼區最暗的 12% 像素的中心
        d = lum[76:104, x0:x1]; ys, xs = np.where(d <= np.percentile(d, 12))
        eye[side] = [xs.mean() + x0, ys.mean() + 76]
    ey = (eye['L'][1] + eye['R'][1]) / 2; mx = (eye['L'][0] + eye['R'][0]) / 2
    best = None                                                     # 嘴＝眼下 20~40 px 中央最不像膚色的一列
    for y in range(int(ey) + 20, int(ey) + 40):
        sc = (diff[y, int(mx) - 7:int(mx) + 8] > 60).sum()
        if sc >= 2 and (best is None or sc > best[1]): best = (y, sc)
        if best and y > best[0] + 3: break
    my = best[0] if best else ey + 24
    fy = int(my) - 4; l = r = int(mx)                               # 臉寬：嘴上方往兩側找到輪廓
    while l > 30 and not (diff[fy, l - 1] > 110 and diff[fy, l - 2] > 110): l -= 1
    while r < 130 and not (diff[fy, r + 1] > 110 and diff[fy, r + 2] > 110): r += 1
    m = dict(L=eye['L'], R=eye['R'], M=[mx, my], fl=l, fr=r, skin='#%02x%02x%02x' % tuple(skin))
    return m

def meta(k):
    m = analyze(Image.open(OUT / f'{k}.webp')); m.update(META_FIX.get(k, {}))
    v = [*m['L'], *m['R'], *m['M'], m['fl'], m['fr'], m.get('nomouth', 0)]
    return [round(float(x), 1) for x in v], m['skin']

# ---------- 嵌回 index.html ----------
MARK0, MARK1 = '/* PORTRAIT:BEGIN', '/* PORTRAIT:END */'
def embed():
    src = HTML.read_text(encoding='utf-8')
    items = sorted(OUT.glob('*.webp'))
    rows = []
    for p in items:
        v, sk = meta(p.stem)
        rows.append(f" {p.stem}:['{base64.b64encode(p.read_bytes()).decode()}',{json.dumps(v)},'{sk}']")
    block = (f'{MARK0}（tools/make_portraits.py --embed 產生，請勿手改：[webp, [左眼x,y,右眼x,y,嘴x,y,臉左緣,臉右緣,嘴被遮住], 膚色]）*/\n'
             'var WG_PORTRAIT={\n' + ',\n'.join(rows) + f'\n}};\n{MARK1}')
    i, j = src.find(MARK0), src.find(MARK1)
    if i < 0: raise SystemExit('index.html 找不到 PORTRAIT 區塊標記')
    src = src[:i] + block + src[j + len(MARK1):]
    HTML.write_text(src, encoding='utf-8')
    tot = sum(len(r) for r in rows)
    print(f'嵌入 {len(items)} 張，共 {tot / 1024:.1f} KB')

# ---------- 總覽圖：每列一位角色，第一欄是原本的程式繪製，其後是遊戲用到的各表情 ----------
MOODS = ['normal', 'happy', 'nervous', 'impatient', 'angry', 'drunk', 'sleepy', 'puff']
def sheet(keys=None, path=None, zoom=1):
    from playwright.sync_api import sync_playwright
    src = HTML.read_text(encoding='utf-8')
    d0 = src[src.index(MARK0):src.index(MARK1)]
    a = src.index("const OL='#2D2A26';"); b = src.index('/* ---------- 日期 ---------- */')
    c = src.index('const LOOK={'); d = src.index('/* ---------- 病人（全部虛構） ---------- */')
    js = d0.split('*/', 1)[1] + '\n' + src[a:b] + src[c:d] + \
        '\nwindow.N=()=>Object.keys(PIMG).length;window.LK=Object.keys(LOOK);' \
        'window.R=(k,m,old)=>{if(old){const c=document.createElement("canvas");c.width=160;c.height=192;const g=c.getContext("2d");' \
        'g.save();g.scale(2,2);paint(g,LOOK[k],m);g.restore();pixelize(c,g);return c.toDataURL()}return charCanvas(LOOK[k],m).toDataURL()};'
    with sync_playwright() as p:
        br = p.chromium.launch(); pg = br.new_page(); pg.set_content('<html><body></body></html>')
        pg.add_script_tag(content=js); pg.wait_for_timeout(300)
        n = pg.evaluate('N()'); ks = keys or pg.evaluate('LK')
        cw, ch = 160, 192
        S = Image.new('RGBA', (cw * (len(MOODS) + 1), ch * len(ks)), (59, 47, 42, 255))
        for i, k in enumerate(ks):
            for j, m in enumerate(['old'] + MOODS):
                u = pg.evaluate(f'R({json.dumps(k)},{json.dumps("normal" if m == "old" else m)},{"true" if m == "old" else "false"})')
                im = Image.open(io.BytesIO(base64.b64decode(u.split(',')[1]))).convert('RGBA')
                tile = Image.new('RGBA', (cw, ch), (220, 233, 230, 255) if j else (200, 200, 190, 255)); tile.alpha_composite(im)
                S.paste(tile, (j * cw, i * ch))
        br.close()
    if zoom != 1: S = S.resize((S.width * zoom, S.height * zoom), Image.NEAREST)
    path = path or (ROOT / 'tools' / 'build' / 'portraits_sheet.png'); path.parent.mkdir(parents=True, exist_ok=True)
    S.save(path); print(f'總覽圖：{path}（已載入 {n} 張肖像）')

if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    flags = {a for a in sys.argv[1:] if a.startswith('--')}
    den = next((float(a.split('=')[1]) for a in flags if a.startswith('--denoise=')), 0.62)
    seeds = next((int(a.split('=')[1]) for a in flags if a.startswith('--seeds=')), 1)
    if '--sheet' in flags:
        sheet(args or None); sys.exit()
    if '--embed' in flags and not args:
        embed(); sys.exit()
    look, tpls = templates(None)
    keys = args or (list(look) if '--all' in flags else [k for k in look if not (OUT / f'{k}.webp').exists()])
    generate(keys, look, tpls, den, seeds)
    if '--embed' in flags: embed()

# 窗口守門人：生成「完整手臂」的共用姿勢圖層（從肩膀到手），配合 make_body.py 的身體層使用
#
# 遊戲裡：平常就是原本的肖像（垂放的手臂是肖像自己的）；做動作時，把那一邊換成身體層（沒有手臂）再畫動作手臂。
# 所有姿勢都畫在病人的左手（畫面右側），左邊那隻由遊戲以 x=320（角色中線）左右翻轉。
# 每張圖三格並排：固定色（描邊、喝藥時的斜杯）｜皮膚明暗｜袖子明暗，遊戲依角色的膚色、毛衣色上色。
#
# 姿勢與錨點：座標全部是遊戲場景座標（角色畫在 x=240、y=36 時），遊戲依角色實際位置平移。
#   desk 握著櫃台上的杯子｜chest 杯子拿在胸前｜drink 杯子斜靠嘴邊（看得到杯內）
#   reach 身體往右靠、伸手到飲水機接水｜low 杯子往櫃台下放（藏杯）｜sip 拿手搖飲在嘴邊（翻到左手用）
#   scratch 抓頭｜cough 握拳擋嘴咳嗽｜yawn 手在嘴邊打哈欠（不蓋住嘴）
# 杯子（除了 drink）由遊戲畫，才看得到杯內液面、杯底殘藥；圖層只留手臂和蓋在杯子前面的手指。
#
# 用法（先開 ComfyUI，見 make_portraits.py 開頭）：
#   python tools/make_arms.py --sketch                 底稿預覽
#   python tools/make_arms.py --seeds=2 [姿勢…]        生成候選（tools/build/arms/）
#   python tools/make_arms.py --pick=chest:0,drink:1     採用候選 → tools/arms/
#   python tools/make_arms.py --embed                  寫進 index.html 的 ARMS 區塊
import sys, io, json, math, time, base64, pathlib
import numpy as np
from PIL import Image, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import make_hands as mh
from make_hands import Sk, COL, OLC, S, FIX, SKIN, SLEEVE, rot, paper_cup, grip

HTML = ROOT / 'index.html'
OUT = ROOT / 'tools' / 'arms'
BUILD = ROOT / 'tools' / 'build' / 'arms'
CTX = 'yating'
SH = (373, 177)                 # 病人左肩（畫面右側）的肩頭中心
LEAN = 0                        # 接水時身體不移動（手臂伸得到飲水機）

def upper(k, sh, elbow, w=22):
    """上臂：肩頭圓弧＋往手肘的袖子"""
    k.ell(sh[0] - 1, sh[1] + 4, 12, 9, COL[SLEEVE], SLEEVE)          # 肩頭壓低，不要像泡泡袖
    k.limb([(sh[0], sh[1] + 5), elbow], w, COL[SLEEVE], SLEEVE)
def fore(k, elbow, wrist, w=18, cuff=True):
    k.limb([elbow, wrist], w, COL[SLEEVE], SLEEVE)
    if cuff:
        dx, dy = elbow[0] - wrist[0], elbow[1] - wrist[1]; L = math.hypot(dx, dy); ux, uy = dx / L, dy / L
        c = (wrist[0] + ux * 6, wrist[1] + uy * 6); r = w / 2 + 1
        k.line([(c[0] - uy * r, c[1] + ux * r), (c[0] + uy * r, c[1] - ux * r)], OLC, 1.0)

def p_desk(k):
    X, Y = 396, 190
    # 手在杯子右側（和胸前、喝水同一個握法），拿起來時才不會像換了一隻手
    upper(k, SH, (400, 236)); paper_cup(k, X, Y); grip(k, X, Y, 1, arm_to=(414, 250))
    return {'cup': [X, Y]}
def p_chest(k):
    X, Y = 330, 158
    upper(k, SH, (390, 236)); paper_cup(k, X, Y); grip(k, X, Y, 1, arm_to=(392, 250))
    return {'cup': [X, Y]}
def p_low(k):
    X, Y = 292, 190
    upper(k, SH, (376, 236)); paper_cup(k, X, Y); grip(k, X, Y, 1, arm_to=(352, 250))
    return {'cup': [X, Y]}
def p_sip(k):
    X, Y = 309, 160                                   # 手搖飲（寬 22、高 30），中心在 x=320，翻到左手剛好對齊
    upper(k, SH, (390, 236)); k.poly([(X, Y), (X + 22, Y), (X + 19, Y + 30), (X + 3, Y + 30)], COL['cup'], FIX)
    grip(k, X, Y, 1, w=22, h=30, arm_to=(390, 250))
    return {'cup': [X, Y]}
def p_reach(k):
    # 杯子放在飲水機的出水口下（由遊戲畫），手伸過去用食指按出水鈕；不握杯，所以拿起來時不會換邊
    X, Y = 447, 182; sh = (SH[0] + LEAN, SH[1])
    upper(k, sh, (408, 196)); fore(k, (408, 196), (441, 176))   # 手臂幾乎伸直，手肘微彎
    k.limb([(441, 176), (448, 169)], 11, COL[SKIN], SKIN)          # 手腕
    k.ell(451, 168, 8, 7, COL[SKIN], SKIN)                          # 握拳的手
    k.limb([(455, 165), (458, 162)], 4, COL[SKIN], SKIN)            # 伸出的食指，按在藍色鈕上
    return {'cup': [X, Y]}
def p_drink(k):
    # 杯子斜靠嘴邊（逆時針 50°），杯口朝左上，看得到杯內的液面
    X, Y, deg = 320, 140, -50; cc = (X + 14, Y + 16)
    upper(k, SH, (390, 236)); fore(k, (392, 236), (356, 176))
    body = rot([(X, Y), (X + 28, Y), (X + 23, Y + 32), (X + 5, Y + 32)], *cc, deg)
    k.poly(body, COL['cup'], FIX)
    k.poly(rot([(X + 2.0, Y + 12), (X + 26.0, Y + 12), (X + 25.2, Y + 17), (X + 2.8, Y + 17)], *cc, deg), COL['band'], FIX, ol=0)
    rc = rot([(X + 14, Y)], *cc, deg)[0]               # 杯口中心
    pts = [(rc[0] + 15 * math.cos(t) * math.cos(math.radians(deg)) - 5.5 * math.sin(t) * math.sin(math.radians(deg)),
            rc[1] + 15 * math.cos(t) * math.sin(math.radians(deg)) + 5.5 * math.sin(t) * math.cos(math.radians(deg)))
           for t in np.linspace(0, 2 * math.pi, 40)]
    k.poly(pts, COL['cup'], FIX, ol=1.2)
    inner = [(rc[0] + (x - rc[0]) * .8, rc[1] + (y - rc[1]) * .72) for x, y in pts]
    k.poly(inner, (214, 196, 170), FIX, ol=0)
    # 手：從右下握住杯身
    k.limb([(356, 176), (350, 164)], 11, COL[SKIN], SKIN)
    k.ell(348, 160, 10, 11, COL[SKIN], SKIN)
    for x0, y0, x1, y1 in ((344, 150, 332, 148), (343, 155, 330, 154), (342, 160, 331, 160), (341, 165, 333, 166)):
        k.limb([(x0, y0), (x1, y1)], 3.6, COL[SKIN], SKIN)
    # 杯口的液面（遊戲依藥量畫）：[中心 x, y, 半徑 x, y, 旋轉弧度]
    return {'liq': [round(rc[0], 1), round(rc[1], 1), 11.5, 3.6, round(math.radians(deg), 3)]}
def p_scratch(k):
    upper(k, SH, (414, 128)); fore(k, (414, 128), (390, 86))
    k.limb([(390, 86), (382, 76)], 11, COL[SKIN], SKIN)
    k.ell(376, 70, 10.5, 11.5, COL[SKIN], SKIN)
    for x0, y0, x1, y1 in ((378, 64, 370, 52), (373, 64, 364, 54), (368, 67, 360, 59), (366, 72, 359, 67)):
        k.limb([(x0, y0), (x1, y1)], 3.6, COL[SKIN], SKIN)
    return {}
def p_cough(k):
    upper(k, SH, (390, 236)); fore(k, (392, 236), (338, 168))
    k.ell(328, 152, 11, 10, COL[SKIN], SKIN)
    for yy in (146, 151, 156):
        k.limb([(320, yy), (334, yy)], 3.8, COL[SKIN], SKIN)
    k.ell(336, 150, 4, 6, COL[SKIN], SKIN)
    return {}
def p_yawn(k):
    # 手在嘴的右邊、指尖朝上，不蓋住嘴（嘴由遊戲畫成張開）
    upper(k, SH, (392, 236)); fore(k, (394, 236), (350, 166))
    k.limb([(350, 166), (345, 156)], 11, COL[SKIN], SKIN)
    k.ell(344, 150, 9, 10.5, COL[SKIN], SKIN)
    for x0, y0, x1, y1 in ((340, 143, 338, 129), (344, 141, 344, 127), (348, 142, 350, 129), (351, 146, 355, 135)):
        k.limb([(x0, y0), (x1, y1)], 3.6, COL[SKIN], SKIN)
    k.limb([(338, 154), (334, 149)], 3.8, COL[SKIN], SKIN)
    return {}

POSES = {
    'desk':    (p_desk,    'reaching down, hand holding a white paper cup on the counter, sweater sleeve'),
    'chest':   (p_chest,   'holding a white paper cup in front of chest, bent arm, sweater sleeve'),
    'drink':   (p_drink,   'drinking from a white paper cup, cup at lips, bent arm, sweater sleeve'),
    'reach':   (p_reach,   'arm reaching to the side, pressing a button on a water dispenser with index finger, closed fist, sweater sleeve'),
    'low':     (p_low,     'lowering a white paper cup below the counter, bent arm, sweater sleeve'),
    'sip':     (p_sip,     'holding a bubble tea cup at mouth, sipping through a straw, bent arm, sweater sleeve'),
    'scratch': (p_scratch, 'raising one arm, scratching the side of head, fingers in hair, sweater sleeve'),
    'cough':   (p_cough,   'coughing, fist in front of mouth, bent arm, sweater sleeve'),
    'yawn':    (p_yawn,    'yawning, open mouth, hand raised beside mouth, bent arm, sweater sleeve'),
}
KEEP_CUP = {'drink'}

def sketch(name):
    k = Sk(); meta = POSES[name][0](k) or {}
    return k, meta

# ---------- 示範角色（身體層，沒有手臂）的觀察畫面 ----------
def base_frame():
    import watch_frames as wf
    from playwright.sync_api import sync_playwright
    b64 = base64.b64encode((ROOT / 'tools' / 'bodies' / f'{CTX}.webp').read_bytes()).decode()
    with sync_playwright() as p:
        br, pg = wf.open_page(p, str(HTML)); pg.evaluate('([k,b])=>__swap(k,b)', [CTX, b64])
        im = wf.frame(pg, CTX, None, None, 0, .2 * 12); br.close()
    # 蓋掉櫃台上的杯子（底稿會自己畫杯子）
    return im

def preview():
    BUILD.mkdir(parents=True, exist_ok=True); base = base_frame(); tiles = []
    for n in POSES:
        k, _ = sketch(n)
        im = base.resize((640 * S, 280 * S), Image.NEAREST).convert('RGBA'); im.alpha_composite(k.img)
        tiles.append(im.resize((640, 280), Image.BOX).crop((220, 20, 480, 232)).resize((520, 424), Image.NEAREST))
    W = Image.new('RGB', (520 * 5, 424 * 2))
    for i, t in enumerate(tiles): W.paste(t, ((i % 5) * 520, (i // 5) * 424))
    W.save(BUILD / 'sketch_all.png'); print('底稿預覽', BUILD / 'sketch_all.png')

WHO = 'masterpiece, best quality, pixel art, 16-bit rpg, 1girl, cat ears, brown bob hair, orange sweater, upper body'
def gen(name, base, seed, denoise):
    k, meta = sketch(name)
    reg = mh.reg1x(k, meta.get('clip', 222)); box = mh.window(reg)
    comp = base.resize((640 * S, 280 * S), Image.NEAREST).convert('RGBA'); comp.alpha_composite(k.img)
    init = comp.convert('RGB').crop(tuple(v * S for v in box))
    m = Image.fromarray(((reg > 0) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))
    m = m.resize((640 * S, 280 * S), Image.NEAREST).filter(ImageFilter.GaussianBlur(S)).crop(tuple(v * S for v in box))
    pos = f'{WHO}, {POSES[name][1]}, opaque solid sleeve, clean dark outlines, simple cel shading, muted warm palette'
    big = mh.inpaint(init, m, pos, mh.NEG + ', transparent, see-through', seed, denoise)
    return big, box, reg, meta

def extract(name, big, box, reg, meta):
    atlas, off = mh.extract(big, box, reg, (0, 0), keep_cup=(name in KEEP_CUP))
    meta = dict(meta); meta['off'] = off
    return atlas, meta

# ---------- 採用、嵌回 ----------
def pick(spec):
    OUT.mkdir(parents=True, exist_ok=True)
    for it in spec.split(','):
        n, s_ = it.split(':')
        (OUT / f'{n}.png').write_bytes((BUILD / f'{n}_{s_}.png').read_bytes())
        (OUT / f'{n}.json').write_text((BUILD / f'{n}_{s_}.json').read_text()); print('採用', n, s_)

MARK0, MARK1 = '/* ARMS:BEGIN', '/* ARMS:END */'
def embed():
    src = HTML.read_text(encoding='utf-8'); rows = []
    for p in sorted(OUT.glob('*.png')):
        meta = json.loads(p.with_suffix('.json').read_text())
        rows.append(f" {p.stem}:['{base64.b64encode(mh.webp(p)).decode()}',{json.dumps(meta, separators=(',', ':'))}]")
    block = (f'{MARK0}（tools/make_arms.py --embed 產生，請勿手改：[webp 三格並排, {{off:[x,y,寬,高], cup:杯子左上角, liq:杯口液面}}]）*/\n'
             'var WG_ARMS={\n' + ',\n'.join(rows) + f'\n}};\n{MARK1}')
    i, j = src.find(MARK0), src.find(MARK1)
    if i < 0: raise SystemExit('index.html 找不到 ARMS 區塊標記')
    HTML.write_text(src[:i] + block + src[j + len(MARK1):], encoding='utf-8')
    print(f'嵌入 {len(rows)} 張手臂，共 {sum(len(r) for r in rows) / 1024:.1f} KB')

if __name__ == '__main__':
    flags = {a for a in sys.argv[1:] if a.startswith('--')}
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if '--sketch' in flags: preview(); sys.exit()
    pk = next((a.split('=', 1)[1] for a in flags if a.startswith('--pick=')), None)
    if pk: pick(pk)
    if '--embed' in flags: embed()
    if pk or '--embed' in flags: sys.exit()
    seeds = next((int(a.split('=')[1]) for a in flags if a.startswith('--seeds=')), 1)
    den = next((float(a.split('=')[1]) for a in flags if a.startswith('--denoise=')), .66)
    BUILD.mkdir(parents=True, exist_ok=True)
    if '--reextract' in flags:
        for f in sorted(BUILD.glob('*_big.png')):
            n, s_ = f.stem.rsplit('_', 2)[0], f.stem.rsplit('_', 2)[1]
            if n not in POSES or (args and n not in args): continue
            k, meta = sketch(n); reg = mh.reg1x(k, meta.get('clip', 222))
            atlas, meta = extract(n, Image.open(f).convert('RGB'), mh.window(reg), reg, meta)
            atlas.save(BUILD / f'{n}_{s_}.png'); (BUILD / f'{n}_{s_}.json').write_text(json.dumps(meta)); print('拆層', n, s_)
        sys.exit()
    base = base_frame()
    for n in args or list(POSES):
        for s_ in range(seeds):
            seed = (sum(map(ord, n)) * 7919 + s_ * 101 + 7) % 2**31
            t0 = time.time(); big, box, reg, meta = gen(n, base, seed, den)
            big.save(BUILD / f'{n}_{s_}_big.png')
            atlas, meta = extract(n, big, box, reg, meta)
            atlas.save(BUILD / f'{n}_{s_}.png'); (BUILD / f'{n}_{s_}.json').write_text(json.dumps(meta))
            print(f'{n}_{s_}: {time.time() - t0:.1f}s', flush=True)

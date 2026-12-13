# 窗口守門人：把病人肖像拆成「身體層」（抹掉兩側垂下的手臂，只留頭、軀幹、肩膀）
#
# 手臂另外由 tools/make_arms.py 做成共用的姿勢圖層，遊戲裡平常組成「身體＋兩隻垂放手臂」，
# 做動作時只把那一邊換成動作手臂，就不會出現「原本的手臂還在，看起來有兩隻手」。
#
# 流程（每位角色）：
#   1. 讀 tools/portraits/<鍵>.webp，兩側手臂的範圍（ARM_L／ARM_R 外側）塗成背景色，軀幹邊緣補一條暗色側影。
#   2. 放大 5 倍送進 ComfyUI 局部重繪（只重畫手臂範圍＋軀幹邊緣幾像素），提示詞寫「手放在背後」，讓模型補出軀幹側面的明暗。
#   3. 縮回 160×192，輪廓強制用步驟 1 的軀幹形狀（模型不能把手臂畫回來），量化色盤、加 1px 描邊。
#   頭臉完全不動，所以 PORTRAIT 區塊記錄的眼、嘴座標（moodOver 用）照樣可用。
#
# 用法：
#   python tools/make_body.py yating daming yizhen     重畫指定角色（存在 tools/bodies/）
#   python tools/make_body.py                          只補還沒有身體層的角色
#   python tools/make_body.py --embed                  把 tools/bodies/ 寫進 index.html 的 BODY 區塊
import sys, io, json, time, base64, pathlib
import numpy as np
from PIL import Image, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import make_portraits as mp
from make_hands import inpaint

HTML = ROOT / 'index.html'
SRC = ROOT / 'tools' / 'portraits'
OUT = ROOT / 'tools' / 'bodies'
BUILD = ROOT / 'tools' / 'build' / 'bodies'
W0, H0, SC = 160, 192, 5
Y_ARM = 131                     # 肩膀以下才算手臂
ARM_L, ARM_R = 38, 122          # 軀幹左右緣（x 小於 ARM_L、大於 ARM_R 的是手臂）
BG = (236, 230, 218)

def torso_mask(alpha):
    m = alpha.copy()
    m[Y_ARM:, :ARM_L] = False; m[Y_ARM:, ARM_R + 1:] = False
    return m

def prompt_for(k, look):
    sp = look[k]
    t = ['masterpiece, best quality, pixel art, 16-bit rpg character portrait', mp.WHO.get(k, 'solo'),
         'solo, upper body, front view, arms behind back, narrow shoulders', mp.RACE.get(sp['race'], ''),
         f"{mp.cname(sp['cloth'])} sweater", 'clean dark outlines, simple cel shading, plain flat background']
    return ', '.join(x for x in t if x)
NEG = 'arms, hands, arms at sides, sleeves hanging, extra arms, lowres, blurry, 3d, text, watermark, gradient background'

def make(k, look, seed=None, denoise=.5):
    im = Image.open(SRC / f'{k}.webp').convert('RGBA'); a = np.array(im)
    alpha = a[:, :, 3] > 0; tm = torso_mask(alpha)
    rgb = a[:, :, :3].copy(); rgb[~alpha] = BG; rgb[alpha & ~tm] = BG
    # 軀幹側緣：往內 2px 加深，提示模型這裡是側面
    for x0, d in ((ARM_L, 1), (ARM_R, -1)):
        for i in range(2):
            x = x0 + d * i; col = rgb[Y_ARM:, x].astype(float) * (.78 + .1 * i)
            rgb[Y_ARM:, x] = np.where(tm[Y_ARM:, x, None], col, rgb[Y_ARM:, x])
    init = Image.fromarray(rgb).resize((W0 * SC, H0 * SC), Image.NEAREST)
    mm = np.zeros((H0, W0), np.uint8); mm[Y_ARM - 4:, :ARM_L + 6] = 255; mm[Y_ARM - 4:, ARM_R - 5:] = 255
    mm[:, ARM_L + 6:ARM_R - 5] = 0
    mask = Image.fromarray(mm).resize((W0 * SC, H0 * SC), Image.NEAREST).filter(ImageFilter.GaussianBlur(SC))
    seed = seed if seed is not None else (sum(map(ord, k)) * 131) % 2**31
    big = inpaint(init, mask, prompt_for(k, look), NEG, seed, denoise)
    BUILD.mkdir(parents=True, exist_ok=True); big.save(BUILD / f'{k}_big.png')
    small = np.array(big.resize((W0, H0), Image.BOX).convert('RGB'))
    # 只換掉重畫的範圍，其他像素保留原圖（臉、頭髮一個像素都不動）
    out = a.copy(); band = mm > 0
    out[band & tm, :3] = small[band & tm]
    out[~tm] = 0
    # 軀幹邊緣 1px 描邊（和肖像一樣的 #2D2A26）
    edge = np.zeros_like(tm)
    edge[:, 1:] |= tm[:, :-1]; edge[:, :-1] |= tm[:, 1:]; edge[1:, :] |= tm[:-1, :]; edge[:-1, :] |= tm[1:, :]
    edge &= ~tm
    out[edge] = (45, 42, 38, 255)
    res = Image.fromarray(out, 'RGBA')
    OUT.mkdir(parents=True, exist_ok=True); (OUT / f'{k}.webp').write_bytes(mp.to_webp(res))
    return res

MARK0, MARK1 = '/* BODY:BEGIN', '/* BODY:END */'
SL, SR, SY = (0, 44), (116, 160), 127     # 身體層和肖像不同的只有這兩條側邊（含手臂範圍與重畫的軀幹邊緣）
def strips(p):
    """只存兩側的長條（左 44×65、右 44×65 並排），遊戲在肖像上把那一邊換掉，其他像素和肖像完全一樣"""
    im = Image.open(p).convert('RGBA')
    out = Image.new('RGBA', (88, H0 - SY), (0, 0, 0, 0))
    out.paste(im.crop((SL[0], SY, SL[1], H0)), (0, 0)); out.paste(im.crop((SR[0], SY, SR[1], H0)), (44, 0))
    return mp.to_webp(out)
def embed():
    src = HTML.read_text(encoding='utf-8')
    rows = [f" {p.stem}:'{base64.b64encode(strips(p)).decode()}'" for p in sorted(OUT.glob('*.webp'))]
    block = (f'{MARK0}（tools/make_body.py --embed 產生，請勿手改：抹掉手臂後兩側的長條 webp，左 x0–43、右 x116–159，y127 以下）*/\n'
             'var WG_BODY={\n' + ',\n'.join(rows) + f'\n}};\n{MARK1}')
    i, j = src.find(MARK0), src.find(MARK1)
    if i < 0: raise SystemExit('index.html 找不到 BODY 區塊標記')
    HTML.write_text(src[:i] + block + src[j + len(MARK1):], encoding='utf-8')
    print(f'嵌入 {len(rows)} 張身體層，共 {sum(len(r) for r in rows) / 1024:.1f} KB')

if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    flags = {a for a in sys.argv[1:] if a.startswith('--')}
    if '--embed' in flags and not args: embed(); sys.exit()
    look, _ = mp.templates(['yating'])
    keys = args or [k for k in look if not (OUT / f'{k}.webp').exists()]
    den = next((float(a.split('=')[1]) for a in flags if a.startswith('--denoise=')), .5)
    for k in keys:
        t0 = time.time(); make(k, look, denoise=den); print(f'{k}: {time.time() - t0:.1f}s', flush=True)
    if '--embed' in flags: embed()

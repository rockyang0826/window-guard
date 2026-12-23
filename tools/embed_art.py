# 窗口守門人：把 tools/art/out/ 重畫的美術嵌進 index.html
#   ART 區塊（window.WG_ART，兩版共用）：背景、櫃台、飲水機、紙杯、病人的飲料；讀不到時遊戲退回程式畫的舊圖。
#   COMIC 區塊（window.WG_COMIC，漫畫版）：臉（tools/art/faces）、動作圖層（tools/art/layers）、共用場景（tools/art/scene）。
# 用法：py -3.10 tools/embed_art.py
import base64, io, json, pathlib, sys
from PIL import Image
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import make_manga as mm
HERE = pathlib.Path(__file__).parent; OUT = HERE / 'art' / 'out'; HTML = HERE.parent / 'index.html'
def b64(p, q=84):
    im = Image.open(p); im = im.convert('RGBA' if im.mode in ('RGBA', 'LA', 'P') else 'RGB'); b = io.BytesIO()
    im.save(b, 'WEBP', quality=q, method=6, alpha_quality=95); return base64.b64encode(b.getvalue()).decode()
def enc(im, q=82):
    b = io.BytesIO(); im.save(b, 'WEBP', quality=q, method=6, alpha_quality=92); return base64.b64encode(b.getvalue()).decode()
def block(name, var, body, after):
    s = HTML.read_text(encoding='utf-8'); a, z = f'/* {name}:BEGIN', f'/* {name}:END */'
    HTML.write_text(mm.replace_block(s, a, z, f'{a}（tools/embed_art.py 產生，請勿手改）*/\nvar {var}={{\n{body}\n}};\n{z}', after=after), encoding='utf-8')
if __name__ == '__main__':
    # 漫畫版：每位病人一張臉（done）＋幾塊表情差異；共用的動作圖層、場景與遮罩
    F, bx = HERE / 'art' / 'faces', json.loads((HERE / 'art' / 'faces' / 'boxes.json').read_text(encoding='utf-8')); rows = []; kf = 0
    for p in sorted(F.glob('*_done.png')):
        k = p.stem[:-5]; base = Image.open(p).convert('RGB'); it = [f"done:'{enc(base, 80)}'"]
        for n, (x, y, w, h) in bx.get(k, {}).items():
            x, y, w, h = max(0, x - 2), max(0, y - 2), w + 4, h + 4; it.append(f"{n}:[{x},{y},{w},{h},'{enc(Image.open(F / f'{k}_{n}.png').convert('RGB').crop((x, y, x + w, y + h)), 84)}']")
        rows.append(f" {k}:{{{','.join(it)}}}")
    I = {}
    for d in ('layers', 'scene'):
        for p in sorted((HERE / 'art' / d).glob('*.png')): im = Image.open(p); I[p.stem] = enc(im.convert('RGB') if p.stem.endswith('_mask') or im.mode == 'RGB' else im, 70 if p.stem.endswith('_mask') else 82)
    block('COMIC', 'WG_COMIC', 'face:{\n' + ',\n'.join(rows) + '\n},\nimg:{\n' + ',\n'.join(f" {k}:'{v}'" for k, v in I.items()) + '\n}', '/* PANEL:END */')
    s = HTML.read_text(encoding='utf-8'); a = s.find('/* PANEL:BEGIN'); z = '/* PANEL:END */'
    if a >= 0 and 'WG_PANEL={' in s: HTML.write_text(s[:a] + '/* PANEL:BEGIN（舊的試做格，已併入 COMIC）*/\n' + s[s.index(z):], encoding='utf-8')
    A = {n: b64(OUT / f'{n}.png') for n in ('bg', 'counter', 'dispenser', 'papercup', 'boba_open', 'boba_closed') if (OUT / f'{n}.png').exists()}
    block('ART', 'WG_ART', ',\n'.join(f" {k}:'{v}'" for k, v in A.items()), '/* PANEL:END */')
    kb = lambda d: sum(len(v) for v in d.values()) * 3 // 4 // 1024
    print(f'臉 {len(rows)} 位 {sum(map(len, rows)) * 3 // 4 // 1024} KB、共用圖層 {kb(I)} KB、場景 {kb(A)} KB {list(A)}，整頁 {HTML.stat().st_size // 1024} KB')

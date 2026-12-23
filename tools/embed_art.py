# 窗口守門人：把 tools/art/out/ 重畫的美術嵌進 index.html
#   ART 區塊（window.WG_ART，兩版共用）：背景、櫃台、飲水機、紙杯、病人的飲料；讀不到時遊戲退回程式畫的舊圖。
#   PANEL 區塊（window.WG_PANEL，漫畫版）：林小晴的漫畫格。
# 用法：py -3.10 tools/embed_art.py
import base64, io, pathlib, sys
from PIL import Image
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import make_manga as mm
HERE = pathlib.Path(__file__).parent; OUT = HERE / 'art' / 'out'; HTML = HERE.parent / 'index.html'
def b64(p, q=84):
    im = Image.open(p); im = im.convert('RGBA' if im.mode in ('RGBA', 'LA', 'P') else 'RGB'); b = io.BytesIO()
    im.save(b, 'WEBP', quality=q, method=6, alpha_quality=95); return base64.b64encode(b.getvalue()).decode()
def block(name, var, body, after):
    s = HTML.read_text(encoding='utf-8'); a, z = f'/* {name}:BEGIN', f'/* {name}:END */'
    HTML.write_text(mm.replace_block(s, a, z, f'{a}（tools/embed_art.py 產生，請勿手改）*/\nvar {var}={{\n{body}\n}};\n{z}', after=after), encoding='utf-8')
if __name__ == '__main__':
    P = {n: b64(OUT / f'{n}.png', 82) for n in ('drink', 'cup', 'left1', 'left2', 'left3', 'fill')}
    P['talk'] = b64(HERE / 'panels' / 'xiaoqing_talk.png', 82)
    block('PANEL', 'WG_PANEL', 'xiaoqing:{\n' + ',\n'.join(f" {k}:'{v}'" for k, v in P.items()) + '\n}', '/* FACE:END */')
    A = {n: b64(OUT / f'{n}.png') for n in ('bg', 'counter', 'dispenser', 'papercup', 'boba_open', 'boba_closed') if (OUT / f'{n}.png').exists()}
    block('ART', 'WG_ART', ',\n'.join(f" {k}:'{v}'" for k, v in A.items()), '/* PANEL:END */')
    kb = lambda d: sum(len(v) for v in d.values()) * 3 // 4 // 1024
    print(f'漫畫格 {kb(P)} KB、場景 {kb(A)} KB {list(A)}，整頁 {HTML.stat().st_size // 1024} KB')

# 窗口守門人：觀察吞服「舊 vs 新」對照圖（放大，方便在手機上看）
# 用法：python tools/watch_compare.py [角色,角色] [--old=舊版.html] [--out=路徑.png]
#   沒給 --old 時，舊版取自 git 的 main 分支。
import sys, subprocess, pathlib
from PIL import Image, ImageDraw
import watch_frames as wf

ROOT = wf.ROOT
SHOTS = [  # (標題, 破綻, 誘餌, 晚, 時間比例, 裁切範圍)
    ('平常', None, None, 0, .9, (220, 40, 480, 222)),
    ('拿起藥杯', None, None, 0, .025, (220, 40, 480, 222)),
    ('喝藥', None, None, 0, .05, (220, 40, 480, 222)),
    ('到飲水機接水', None, None, 0, .42, (220, 40, 500, 222)),
    ('自帶手搖飲', 'own', None, 0, .64, (220, 40, 480, 222)),
    ('誘餌：抓頭', None, 'scratch', 1, .66, (200, 20, 460, 222)),
    ('誘餌：咳嗽', None, 'cough', 1, .47, (220, 40, 480, 222)),
    ('誘餌：打哈欠', None, 'yawn', 1, .84, (220, 40, 480, 222)),
]

if __name__ == '__main__':
    from playwright.sync_api import sync_playwright
    flags = dict(a[2:].split('=', 1) if '=' in a else (a[2:], '1') for a in sys.argv[1:] if a.startswith('--'))
    keys = ([a for a in sys.argv[1:] if not a.startswith('--')] or ['yating,daming,zhiwei'])[0].split(',')
    shots = [s for s in SHOTS if not flags.get('only') or s[0] in flags['only'].split(',')]
    old = flags.get('old')
    vers = [tuple(v.split(':', 1)) for v in flags['vers'].split(',')] if flags.get('vers') else None
    if not old and not vers:
        old = str(wf.BUILD / 'old_main.html'); wf.BUILD.mkdir(parents=True, exist_ok=True)
        pathlib.Path(old).write_bytes(subprocess.check_output(['git', 'show', 'main:index.html'], cwd=ROOT))
    out = pathlib.Path(flags.get('out', str(wf.BUILD / 'compare.png')))
    Z = 2; F = wf.font(22)
    with sync_playwright() as p:
        tiles = {}
        vers = vers or [('舊', old), ('新', str(ROOT / 'index.html'))]
        for tag, html in vers:
            br, pg = wf.open_page(p, html)
            for k in keys:
                for t, an, de, d, f, box in shots:
                    L = pg.evaluate('([d,a,b])=>__info(d,a,b)', [d, an, de])['len']
                    tiles[(tag, k, t)] = wf.frame(pg, k, an, de, d, f * L).crop(box)
            br.close()
    cw = max(b[2] - b[0] for *_, b in shots) * Z; ch = max(b[3] - b[1] for *_, b in shots) * Z
    nv = len(vers); tags = [v[0] for v in vers]
    S = Image.new('RGB', (cw * nv * len(keys) + 8 * len(keys), (ch + 34) * len(shots) + 34), (45, 42, 38))
    dr = ImageDraw.Draw(S)
    for j, k in enumerate(keys):
        for m, tag in enumerate(tags):
            x = j * (cw * nv + 8) + m * cw
            dr.text((x + 8, 4), f'{tag}・{k}', fill=(242, 208, 164) if m == nv - 1 else (200, 190, 180), font=F)
            for i, (t, *_ ) in enumerate(shots):
                im = tiles[(tag, k, t)]; y = 34 + i * (ch + 34)
                S.paste(im.resize((im.width * Z, im.height * Z), Image.NEAREST), (x, y + 30))
                if j == 0 and m == 0: dr.text((x + 8, y + 2), t, fill=(255, 253, 248), font=F)
    S.save(out); print('輸出', out)

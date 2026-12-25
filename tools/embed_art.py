# 窗口守門人：把 tools/art/ 的美術嵌進 index.html，並依晚數分段，讓玩家不必等全部下載完就能開始
#   COMIC 區塊（程式之前）：開始玩之前一定要有的：窗口背景與道具、每位的顏色、標題那幾位的立繪。
#   MORE 區塊（檔案最後，一小段一個 <script>）：依序是第 1 晚立繪 → 共用場景 → 第 1 晚特寫 → 第 2 晚 → 第 3 晚。
#     瀏覽器收到一段就執行一段（WGP → 主程式的 WG_ON），學員玩的時候在背景繼續下載。重複出場的病人只放一次，歸在最早那一晚。
#   晚數與名單直接讀 index.html 的 DAYS，改病例後重跑一次即可。
#   圖片格式由 tools/avif.py 決定（AVIF 與 WebP 取小的，畫質不低於設定的 WebP 品質）。
# 用法：py -3.10 tools/embed_art.py
import json, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import avif
HERE = pathlib.Path(__file__).parent; HTML = HERE.parent / 'index.html'; D = HERE / 'art'
TITLE = [('xiaoqing', 'happy'), ('wenbin', ''), ('yating', ''), ('xiulan', 'happy'), ('shuhao', ''), ('daming', 'nervous'), ('jiaming', 'drunk'), ('mingzhe', ''), ('yizhen', 'sleepy')]   # 標題圖的人（和 titlePic 一致）
def nights(s):
    """每一晚會出場的病人（含照片上的人），依最早出場排序；林小晴是第 1 晚教學的第一位，排最前面"""
    a = s.index('const DAYS=['); t = s[a:s.index('\n];', a)]; out, seen = [], set()
    for part in t.split('{date:')[1:]:
        L = []
        for m in re.finditer(r"(?:lk|photo):'(\w+)'", part):
            if m[1] not in seen: seen.add(m[1]); L.append(m[1])
        out.append(L)
    return out
def swap(s, m0, m1, body, before):
    i = s.find(m0)
    if i < 0: k = s.index(before); return s[:k] + body + '\n' + s[k:]
    return s[:i] + body + s[s.index(m1, i) + len(m1):]
if __name__ == '__main__':
    s = HTML.read_text(encoding='utf-8'); N = nights(s); T, key = [], []
    def add(k, p, mode, q, full=False): key.append(k); T.append((str(p), mode, q, full))
    for p in sorted((D / 'cells').glob('*.webp')):
        n = p.stem; m = re.fullmatch(r'([a-z]+)_(done|talk|drink|own|glance|puff|yawn|cough|scratch)', n)
        if n.startswith('x_'): continue
        if n.startswith('w_'): add(('art', n[2:]), p, 'RGBA', 78); continue
        if m and m[2] == 'own' and not (D / 'cells' / f'{m[1]}_puff.webp').exists(): continue   # 喝自己的飲料只會分配給主要 11 位
        if m: add(('cell', m[1], m[2]), p, 'RGB', 66)
        else: add(('img', n), p, 'RGB', 60 if n.endswith('_mask') else 74, n.endswith('_mask'))
    pj = json.loads((D / 'ports' / 'ports.json').read_text(encoding='utf-8'))
    for lk, ms in pj.items():
        add(('port', lk, 'n'), D / 'ports' / f'{lk}_normal.webp', 'RGBA', 74)
        for m in ms: add(('port', lk, m), D / 'ports' / f'{lk}_{m}.webp', 'RGBA', 66)
    for p in sorted((D / 'eyes').glob('*.webp')): add(('eye', p.stem), p, 'RGB', 76)
    V = dict(zip(key, avif.many(T))); col = json.loads((D / 'cells' / 'colors.json').read_text(encoding='utf-8'))
    cells = {}; [cells.setdefault(k[1], []).append(k[2]) for k in V if k[0] == 'cell']
    miss = [k for L in N for k in L if k not in cells or k not in pj]
    if miss: raise SystemExit(f'缺圖：{miss}')
    P = lambda lk, m: f"'{V['port', lk, m]}'" if m == 'n' else f"[{pj[lk][m][0]},{pj[lk][m][1]},'{V['port', lk, m]}']"
    front = {lk: ['n'] + ([m] if m else []) for lk, m in TITLE}
    head = ("/* COMIC:BEGIN（tools/embed_art.py 產生，請勿手改；其餘的圖在檔案最後的 MORE 區塊，分段載入） */\nvar WG_COMIC={\nall:" + json.dumps(sorted(cells), separators=(',', ':')) + ',\ncol:' + json.dumps({k: col[k] for k in sorted(cells)}, separators=(',', ':')) +
            ',\ncell:{},img:{},eye:{},\nport:{\n' + ',\n'.join(f" {lk}:{{" + ','.join(f'{m}:{P(lk, m)}' for m in ms) + '}' for lk, ms in front.items()) + '\n},\nart:{' + ','.join(f"{k[1]}:'{v}'" for k, v in V.items() if k[0] == 'art') + '}\n};\n'
            "/* 後面每一段圖：t＝port（立繪）、cell（特寫格）、img（共用場景）、eye（眼睛特寫） */\nfunction WGP(t,k,v){if(t!=='port')WG_COMIC[t][k]=v;if(window.WG_ON)window.WG_ON(t,k,v)}\n/* COMIC:END */")
    out, size = [], []
    def part(note, L):
        b = f'<script>/* {note} */\n' + '\n'.join(L) + '</script>'; out.append(b); size.append((note, len(b)))
    port = lambda lk: f"WGP('port','{lk}',{{" + ','.join(f'{m}:{P(lk, m)}' for m in ['n'] * (lk not in front) + [m for m in pj[lk] if m not in front.get(lk, [])]) + '})'
    cell = lambda lk: f"WGP('cell','{lk}',{{" + ','.join(f"{m}:'{V['cell', lk, m]}'" for m in cells[lk]) + '})'
    for d, L in enumerate(N):
        for lk in L: part(f'第 {d + 1} 晚立繪 {lk}', [port(lk)] + ([f"WGP('eye','{lk}','{V['eye', lk]}')"] if ('eye', lk) in V else []))
        if d == 0: part('共用場景', [f"WGP('img','{k[1]}','{v}')" for k, v in V.items() if k[0] == 'img'])
        for lk in L: part(f'第 {d + 1} 晚特寫 {lk}', [cell(lk)])
    out.append('<script>window.WG_DONE=true</script>')
    s = swap(s, '/* COMIC:BEGIN', '/* COMIC:END */', head, '/* PORTRAIT:BEGIN')
    s = swap(s, '<!-- MORE:BEGIN', '<!-- MORE:END -->', '<!-- MORE:BEGIN（tools/embed_art.py 產生，請勿手改） -->\n' + '\n'.join(out) + '\n<!-- MORE:END -->', '</body>')
    HTML.write_text(s, encoding='utf-8')
    kb = lambda n: round(n * 3 / 4 / 1024); f0 = s.index('<!-- MORE:BEGIN')
    print(f'先載入 {kb(f0)} KB（含程式）；' + '、'.join(f'第 {d + 1} 晚 {kb(sum(n for t, n in size if t.startswith(f"第 {d + 1}")))} KB' for d in range(3)) + f'；共用場景 {kb(sum(n for t, n in size if t == "共用場景"))} KB；整頁約 {kb(len(s))} KB，{len(out)} 段'); print([len(x) for x in N])

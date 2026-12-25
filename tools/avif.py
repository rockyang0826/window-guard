# 圖片壓縮：AVIF 與 WebP 取小的那個，而且 AVIF 的畫質（平均誤差、最差的 1% 像素）都不可以比原本的 WebP 設定差
#   結果快取在 tools/build/avif/（不提交），圖沒變就不重算。由 tools/embed_art.py 使用。
import base64, hashlib, io, pathlib
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image
CD = pathlib.Path(__file__).parent / 'build' / 'avif'
def raw(im, fmt, **k): b = io.BytesIO(); im.save(b, fmt, **k); return b.getvalue()
def err(a, d):
    """透明圖先乘上不透明度再比（看不到的地方不算）；回傳（均方誤差, 第 99 百分位誤差）"""
    b = np.asarray(Image.open(io.BytesIO(d)).convert(a.mode)).astype(float); a = np.asarray(a).astype(float)
    if a.shape[2] == 4: a, b = [np.dstack([x[..., :3] * x[..., 3:] / 255, x[..., 3]]) for x in (a, b)]
    e = np.abs(a - b).max(2); return (e ** 2).mean(), np.percentile(e, 99)
def one(t):
    """t＝(檔案, 色彩模式, WebP 品質, 是否保留完整色度)"""
    p, mode, q, full = t; src = pathlib.Path(p).read_bytes(); f = CD / hashlib.md5(src + repr((mode, q, full, 2)).encode()).hexdigest()
    if f.exists(): return base64.b64encode(f.read_bytes()).decode()
    im = Image.open(io.BytesIO(src)).convert(mode); w = raw(im, 'WEBP', quality=q, method=6, alpha_quality=92); m, x = err(im, w); best = w; lo, hi = 30, 92
    while lo <= hi:
        c = (lo + hi) // 2; a = raw(im, 'AVIF', quality=c, speed=4, subsampling='4:4:4' if full else '4:2:0', max_threads=1); m2, x2 = err(im, a)
        if m2 <= m and x2 <= x: hi = c - 1; best = a if len(a) < len(best) else best
        else: lo = c + 1
    CD.mkdir(parents=True, exist_ok=True); f.write_bytes(best); return base64.b64encode(best).decode()
def many(ts, n=6):
    with ProcessPoolExecutor(n) as e: return list(e.map(one, ts, chunksize=4))

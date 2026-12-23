# 漫畫版共用場景（所有病人共用一張，遊戲依膚色、衣服顏色重新上色）：
#   cup＝看杯底（手＋身體）、fill＝加水、put＝喝完放下杯子（看得出涮杯的水有沒有喝完）
#   每張輸出 <名稱>.png 與 <名稱>_mask.png（紅＝皮膚、綠＝衣服），另有疊在上面的透明圖：
#   ov_cup、ov_left1–3（杯底與剩藥）、ov_put、ov_water1–3（空杯與三晚剩的水）
#   py -3.10 tools/art/scene.py gen          用模型畫 put 的底（放下杯子的櫃台與身體），輸出 p0–p3
#   py -3.10 tools/art/scene.py final 編號
import sys, pathlib, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
H0 = pathlib.Path(__file__).resolve().parent; T = H0.parent; sys.path[:0] = [str(T), str(H0)]
import cup3
B = T / 'build' / 'art' / 'scene'; O = H0 / 'scene'; W, H, S = 1216, 736, 3; SZ = (660, 400); INK = cup3.INK
sm = cup3.smooth
def sk_put():
    """衣服佔滿後方（不畫手臂輪廓，免得像褲管），前面是木頭櫃台"""
    im = Image.new('RGB', (W * S, H * S), cup3.BODY); d = ImageDraw.Draw(im); P = lambda q: [(x * S, y * S) for x, y in q]
    for q in ([(-40, 120), (160, 230), (300, 420), (250, 470), (90, 330), (-40, 260)], [(1260, 60), (1080, 200), (930, 420), (990, 470), (1130, 330), (1260, 240)]): d.polygon(P(sm(q)), fill=cup3.B2)
    for q in ([(-10, 130), (170, 235), (300, 425)], [(1230, 70), (1080, 205), (930, 425)]): d.line(P(sm(q, close=False)), fill=INK, width=4 * S)
    c = Image.open(H0 / 'out' / 'counter.png').convert('RGB'); t = c.crop((40, 5, 520, 17)).resize((W * S, 235 * S), Image.LANCZOS).filter(ImageFilter.GaussianBlur(6))      # 和窗口同一張櫃台的檯面
    im.paste(t, (0, 470 * S)); d.rectangle([0, 455 * S, W * S, 474 * S], fill=(226, 140, 118)); d.line([(0, 455 * S), (W * S, 455 * S)], fill=INK, width=6 * S); d.rectangle([0, 704 * S, W * S, H * S], fill=(142, 58, 48))
    return im.resize((W, H), Image.LANCZOS)
# 杯子（正面、略俯視）：杯口 (608,150) 半徑 170×44，杯底 y=610 半徑 112×26
CX, Y0, Y1, R0, R1, E0, E1 = 608, 150, 610, 170, 112, 44, 26
def prof(y): t = (y - Y0) / (Y1 - Y0); return R0 + (R1 - R0) * t, E0 + (E1 - E0) * t
def body(y0, y1, n=60):
    """杯身在 y0–y1 之間的外形（兩條橢圓弧之間）"""
    a, e = prof(y0); b, f = prof(y1); up = [(CX + a * math.cos(t), y0 + e * math.sin(t)) for t in np.linspace(math.pi, 0, n)]; dn = [(CX + b * math.cos(t), y1 + f * math.sin(t)) for t in np.linspace(0, math.pi, n)]
    return up + dn
def ov_put(lv):
    im = Image.new('RGBA', (W * S, H * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); P = lambda q: [(x * S, y * S) for x, y in q]; el = lambda y, a, e, **k: d.ellipse([(CX - a) * S, (y - e) * S, (CX + a) * S, (y + e) * S], **k)
    sh = Image.new('RGBA', im.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).ellipse([(CX - 118) * S, (Y1 - 14) * S, (CX + 205) * S, (Y1 + 44) * S], fill=(60, 20, 14, 110)); im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5 * S)))
    d.polygon(P(body(Y0, Y1)), fill=(252, 249, 242, 255))
    lay = Image.new('RGBA', im.size, (0, 0, 0, 0)); q = ImageDraw.Draw(lay); q.polygon(P([(CX + 86, Y0), (CX + 200, Y0), (CX + 150, Y1 + 40), (CX + 58, Y1 + 40)]), fill=(208, 198, 186, 255)); q.polygon(P([(CX - 128, Y0), (CX - 108, Y0), (CX - 72, Y1), (CX - 86, Y1)]), fill=(255, 255, 255, 255))
    m = Image.new('L', im.size, 0); ImageDraw.Draw(m).polygon(P(body(Y0, Y1)), fill=255); lay.putalpha(Image.fromarray(np.minimum(np.array(lay.split()[3]), np.array(m)))); im.alpha_composite(lay)
    d = ImageDraw.Draw(im); d.polygon(P(body(262, 352)), fill=(88, 139, 139, 255)); 
    lay = Image.new('RGBA', im.size, (0, 0, 0, 0)); q = ImageDraw.Draw(lay); q.polygon(P([(CX + 86, 240), (CX + 200, 240), (CX + 170, 400), (CX + 72, 400)]), fill=(62, 104, 106, 255)); mb = Image.new('L', im.size, 0); ImageDraw.Draw(mb).polygon(P(body(262, 352)), fill=255); lay.putalpha(Image.fromarray(np.minimum(np.array(lay.split()[3]), np.array(mb)))); im.alpha_composite(lay)
    if lv:                                   # 沒喝完的水：隔著杯壁透出來（和窗口版同一個約定），三晚由多到少
        y = {1: 408, 2: 462, 3: 516}[lv]; a, e = prof(y); lay = Image.new('RGBA', im.size, (0, 0, 0, 0)); q = ImageDraw.Draw(lay)
        q.polygon(P([(CX + (x - CX) * .955, yy - (5 if yy > y + 60 else 0)) for x, yy in body(y, Y1 - 5)]), fill=(150, 205, 229, 235)); q.polygon(P([(CX + 78, y), (CX + 190, y), (CX + 150, Y1 + 30), (CX + 56, Y1 + 30)]), fill=(118, 178, 206, 235))
        mw = Image.new('L', im.size, 0); ImageDraw.Draw(mw).polygon(P([(CX + (x - CX) * .955, yy) for x, yy in body(y, Y1 - 6)]), fill=255); lay.putalpha(Image.fromarray(np.minimum(np.array(lay.split()[3]), np.array(mw)))); im.alpha_composite(lay)
        d = ImageDraw.Draw(im); el(y, a * .955, e * .9, fill=(196, 230, 243, 255), outline=(92, 152, 182, 255), width=4 * S); d.arc([(CX - a * .7) * S, (y - e * .5) * S, (CX + a * .7) * S, (y + e * .6) * S], 200, 290, fill=(255, 255, 255, 255), width=5 * S)
    d = ImageDraw.Draw(im); d.line(P(body(Y0, Y1)) + P(body(Y0, Y1))[:1], fill=INK, width=6 * S, joint='curve')
    el(Y0, R0 + 12, E0 + 8, fill=(255, 254, 250, 255), outline=INK, width=6 * S); el(Y0 + 2, R0 - 6, E0 - 4, fill=(222, 212, 198, 255), outline=INK, width=4 * S)
    k = Image.new('L', im.size, 0); ImageDraw.Draw(k).ellipse([(CX - R0 + 11) * S, (Y0 - E0 + 11) * S, (CX + R0 - 11) * S, (Y0 + E0 - 7) * S], fill=255); lay = Image.new('RGBA', im.size, (0, 0, 0, 0)); ImageDraw.Draw(lay).ellipse([(CX - R0 - 30) * S, (Y0 - 12) * S, (CX + R0 - 40) * S, (Y0 + 70) * S], fill=(243, 237, 227, 255)); lay.putalpha(Image.fromarray(np.minimum(np.array(lay.split()[3]), np.array(k)))); im.alpha_composite(lay)
    return im.resize(SZ, Image.LANCZOS)
def small(im): return im.convert('RGB').resize(SZ, Image.LANCZOS)
def soft(m): return Image.fromarray(m.astype('uint8') * 255).filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.GaussianBlur(.8))
def save(n, im, skin, cloth):
    im.save(O / f'{n}.png'); Image.merge('RGB', (soft(skin), soft(cloth & ~skin), Image.new('L', SZ, 0))).save(O / f'{n}_mask.png')
def region(ok, seeds):
    """從種子往外長：只走顏色符合的像素，再把描邊寬度補回來"""
    m = Image.fromarray(ok.astype('uint8') * 255); a = np.zeros_like(ok)
    for s in seeds:
        t = m.copy()
        if t.getpixel(s) == 255: ImageDraw.floodfill(t, s, 128); a |= np.array(t) == 128
    return np.array(Image.fromarray(a.astype('uint8') * 255).filter(ImageFilter.MaxFilter(7))) > 0
if __name__ == '__main__':
    B.mkdir(parents=True, exist_ok=True); O.mkdir(exist_ok=True); c = sys.argv[1]
    if c == 'gen':
        import make_manga as mm, make_panels as mp
        s = sk_put()
        for i, (dn, cn) in enumerate(((.42, .5), (.5, .45))):
            mm.sample_cn(s, mm.lineart(s), f'{mp.STY}, no humans face, torso of a person wearing a plain teal sweater standing behind a red wooden counter, close-up, wood grain, empty counter', f'{mp.NEG}, face, head, hands, cup, objects, bright background', 5200 + i * 61, dn, Image.new('L', (W, H), 255), cn).save(B / f'p{i}.png'); print('完成', i, flush=True)
        o = Image.new('RGB', (1320, 800))
        for i in range(2): t = small(Image.open(B / f'p{i}.png')).convert('RGBA'); t.alpha_composite(ov_put(i * 2)); o.paste(t.convert('RGB'), ((i % 2) * 660, (i // 2) * 400))
        o.save(B / 'sheet.png')
    if c == 'final':
        # 看杯底：杯子以外不是皮膚就是衣服
        g = cup3.finger3(Image.open(cup3.B / 'g3.png')); im = small(g); a = np.array(im).astype(int); yy, xx = np.mgrid[0:400, 0:660]; k = 660 / W
        ring = ((xx - cup3.C[0] * k) ** 2 + (yy - cup3.C[1] * k) ** 2) < (228 * k) ** 2
        skin = region(~ring & (a[..., 0] - a[..., 2] > 4) & (a.sum(2) > 300), [(300, 50), (420, 100), (480, 100), (480, 250), (330, 345), (290, 338), (290, 352), (400, 330), (188, 135), (200, 150), (380, 385), (290, 378), (470, 310)]); skin |= ~ring & (a[..., 0] - a[..., 2] > 12) & (a.sum(2) > 240); save('cup', im, skin & ~ring, ~ring)
        for lv, n in enumerate(('cup', 'left1', 'left2', 'left3')):
            f = cup3.cup(g, lv).resize(SZ, Image.LANCZOS).convert('RGBA'); m = Image.new('L', (W, H), 0); q = 234; ImageDraw.Draw(m).ellipse([cup3.C[0] - q, cup3.C[1] - q - 2, cup3.C[0] + q, cup3.C[1] + q + 2], fill=255); f.putalpha(m.resize(SZ, Image.LANCZOS)); f.save(O / f'ov_{n}.png')
        # 加水：手與袖子從種子長出來，機器與杯子不變
        im = Image.open(H0 / 'out' / 'fill.png').convert('RGB'); a = np.array(im).astype(int); br = a.sum(2)
        skin = region((a[..., 0] - a[..., 2] > 16) & (br > 420) & (np.mgrid[0:400, 0:660][1] > 285) & (np.mgrid[0:400, 0:660][0] > 248), [(400, 310), (420, 350), (330, 275), (320, 308), (330, 335), (345, 360), (318, 285), (300, 312), (308, 338), (326, 362)])
        cl = region((a[..., 1] - a[..., 0] > 18) & (np.mgrid[0:400, 0:660][1] > 425), [(500, 340), (600, 375), (460, 320), (520, 380), (640, 390), (470, 380)]); save('fill', im, skin, cl)
        im = small(Image.open(B / f'p{sys.argv[2]}.png')); a = np.array(im).astype(int); save('put', im, np.zeros((400, 660), bool), (np.mgrid[0:400, 0:660][0] < 244) & (a[..., 0] < a[..., 1] + 12))
        for i, n in enumerate(('put', 'water1', 'water2', 'water3')): ov_put(i).save(O / f'ov_{n}.png')
        # 試換膚色、衣服色
        def dye(n, sk, cl):
            a = np.array(Image.open(O / f'{n}.png').convert('RGB')).astype(float); m = np.array(Image.open(O / f'{n}_mask.png')).astype(float) / 255; s, v = m[..., :1], m[..., 1:2]
            r = a * (1 - s - v).clip(0) + s * (a / (246, 226, 214) * sk).clip(0, 255) + v * (a / ((76, 122, 122) if n != 'fill' else (88, 139, 139)) * cl).clip(0, 255); return Image.fromarray(r.clip(0, 255).astype('uint8')).convert('RGBA')
        o = Image.new('RGB', (1980, 1600))
        for r, (sk, cl) in enumerate((((246, 226, 214), (88, 139, 139)), ((150, 178, 100), (150, 100, 75)), ((250, 215, 190), (225, 130, 60)), ((222, 232, 240), (60, 75, 110)))):
            for i, (n, v) in enumerate((('cup', 'left2'), ('fill', None), ('put', 'water%d' % max(1, r)))):
                t = dye(n, sk, cl)
                if v: t.alpha_composite(Image.open(O / f'ov_{v}.png'))
                o.paste(t.convert('RGB'), (i * 660, r * 400))
        o.save(B / 'dye.png')

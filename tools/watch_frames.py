# 窗口守門人：把「觀察吞服」任一時刻的畫面畫成 PNG（診斷與對照用）
#
# 原理：讀 index.html，在記憶體裡於主程式結尾前插入一個 window.__frame()，
#       用和下班回放 playReplay 一樣的方式（暫時換掉 cx、W、day…）畫出指定角色、破綻、誘餌、時間的一格。
#       不會改動 index.html。
#
# 用法：
#   python tools/watch_frames.py                     全流程總覽（3 個角色 × 每段＋各破綻、誘餌）
#   python tools/watch_frames.py --html=其他.html    指定要截圖的頁面（做新舊對照）
#   python tools/watch_frames.py --out=路徑.png
#   python tools/watch_frames.py --overview           全部角色一覽（平常、拿杯、喝藥、接水、手搖飲、抓頭、打哈欠），給 --embed 後檢查用
# 需要：pillow、playwright（已裝 chromium）。輸出預設在 tools/build/watch/（不要提交）。
import sys, io, json, base64, pathlib
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
BUILD = ROOT / 'tools' / 'build' / 'watch'

HOOK = r'''
window.__frame=function(lk,anom,decoy,d,tt,ring,mood){
  const len=LEN[d],c={lk:lk,name:'測試',anom:anom||null,decoy:decoy||null,hasty:false,mood:mood||'normal'};
  const a0=anom?AT[anom]*len:0,d0=decoy?DT[decoy]*len:0,dur=DUR[d],f=tt/len;
  const cv2=document.createElement('canvas');cv2.width=1280;cv2.height=560;const g=cv2.getContext('2d');g.setTransform(2,0,0,2,0,0);  /* 和遊戲一樣的 2 倍底層 */
  const sv={cx,mc,W,phase,react,level,walkT,curO,day};
  try{
    cx=g;mc=document.createElement('canvas').getContext('2d');curO=c;day=d;phase='swallow';level=0;walkT=5;
    W={t:tt,len:len,dur:dur,grace:0,res:false,paused:false,seg:SEG.findIndex(q=>f>=q[1]&&f<q[2]),a0:a0,d0:d0,said:{}};
    react=anom==='cheek'&&tt>=a0&&tt<a0+dur?'puff':(decoy==='glance'&&tt>=d0&&tt<d0+1.3?'nervous':(decoy==='yawn'&&tt>=d0&&tt<d0+1.3?'sleepy':null));
    drawScene(0);
    if(ring&&anom){const on=tt>=a0&&tt<a0+dur+(anom==='take'||anom==='cheek'||anom==='own'?.9:0),
      r=anom==='own'?(tt<a0+dur*.65||d===2?[320,165,32]:[(OWNPOS[d]||OWNPOS[0])[0]+11,(OWNPOS[d]||OWNPOS[0])[1]+15,28]):RING[anom];
      if(on&&r){g.strokeStyle='#C8553D';g.lineWidth=4;g.beginPath();g.arc(r[0],r[1],r[2],0,Math.PI*2);g.stroke()}}
  }finally{cx=sv.cx;mc=sv.mc;W=sv.W;phase=sv.phase;react=sv.react;level=sv.level;walkT=sv.walkT;curO=sv.curO;day=sv.day}
  return cv2.toDataURL();
};
window.__swap=function(k,b64){return new Promise(res=>{const im=new Image();im.onload=()=>{PIMG[k]=im;CACHE.clear();res(1)};im.src='data:image/webp;base64,'+b64})};
window.__info=function(d,anom,decoy){const len=LEN[d];return {len:len,a0:anom?AT[anom]*len:0,d0:decoy?DT[decoy]*len:0,dur:DUR[d],seg:SEG}};
'''

def patched(html_path):
    src = pathlib.Path(html_path).read_text(encoding='utf-8')
    i = src.index("setActs('doc');titleScreen();requestAnimationFrame(loop);")
    return src[:i] + HOOK + src[i:]

def open_page(p, html_path):
    br = p.chromium.launch()
    pg = br.new_page(viewport={'width': 1366, 'height': 768})
    tmp = BUILD / ('_page_' + pathlib.Path(html_path).stem + '.html')
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(patched(html_path), encoding='utf-8')
    pg.goto(tmp.as_uri()); pg.wait_for_timeout(1200)
    return br, pg

def frame(pg, lk, anom, decoy, d, tt, ring=False, mood=None, full=False):
    """一格觀察畫面。預設縮回 640×280（舊的裁切座標照用）；full=True 回傳 2 倍原圖"""
    u = pg.evaluate('([a,b,c,d,e,f,g])=>__frame(a,b,c,d,e,f,g)', [lk, anom, decoy, d, tt, ring, mood])
    im = Image.open(io.BytesIO(base64.b64decode(u.split(',')[1]))).convert('RGB')
    return im if full else im.resize((640, 280), Image.LANCZOS)

def font(n):
    for f in ('C:/Windows/Fonts/msjh.ttc', 'C:/Windows/Fonts/msjhbd.ttc'):
        try: return ImageFont.truetype(f, n)
        except OSError: pass
    return ImageFont.load_default()

# 每格：(標題, 破綻, 誘餌, 晚, 時間比例)
def default_shots():
    S = []
    for name, f in (('喝藥・拿起', .02), ('喝藥・到嘴邊', .06), ('杯子放回', .2), ('走去倒水', .36),
                    ('接水', .42), ('加水再喝', .52), ('放下杯子', .66), ('開口說話', .85)):
        S.append((name, None, None, 0, f))
    for an, f in (('cup', .2), ('take', .58), ('own', .64), ('own', .72), ('cheek', .8)):
        for d in (0, 2):
            S.append((f'{an} 第{d + 1}晚', an, None, d, f))
    for de, f in (('glance', .22), ('cough', .47), ('scratch', .66), ('yawn', .84)):
        S.append((f'誘餌 {de}', None, de, 1, f))
    return S

def sheet(pg, keys, shots, out, crop=(150, 0, 520, 250), cols=6):
    cw, ch = crop[2] - crop[0], crop[3] - crop[1]
    F = font(16)
    for k in keys:
        n = len(shots); rows = (n + cols - 1) // cols
        S = Image.new('RGB', (cw * cols, (ch + 24) * rows), (45, 42, 38))
        dr = ImageDraw.Draw(S)
        for i, (title, an, de, d, f) in enumerate(shots):
            info = pg.evaluate('([d,a,b])=>__info(d,a,b)', [d, an, de])
            im = frame(pg, k, an, de, d, f * info['len'], ring=bool(an)).crop(crop)
            x, y = (i % cols) * cw, (i // cols) * (ch + 24)
            S.paste(im, (x, y + 24)); dr.text((x + 6, y + 3), title, fill=(255, 253, 248), font=F)
        p = out.with_name(out.stem + f'_{k}' + out.suffix); S.save(p); print('輸出', p)

OVER = [('平常', None, None, 0, .9), ('拿在胸前', None, None, 0, .02), ('喝藥', None, None, 0, .05), ('接水', None, None, 0, .42),
        ('手搖飲', 'own', None, 0, .64), ('抓頭', None, 'scratch', 1, .66), ('打哈欠', None, 'yawn', 1, .84)]
def overview(pg, out, box=(226, 30, 486, 222), cols=2):
    keys = pg.evaluate('Object.keys(WG_PORTRAIT)'); cw, ch = box[2] - box[0], box[3] - box[1]
    rw = cw * len(OVER) + 12; rows = (len(keys) + cols - 1) // cols
    S = Image.new('RGB', (rw * cols, (ch + 22) * rows), (45, 42, 38)); dr = ImageDraw.Draw(S); F = font(15)
    for i, k in enumerate(keys):
        x0, y0 = (i % cols) * rw, (i // cols) * (ch + 22)
        dr.text((x0 + 4, y0 + 2), k, fill=(242, 208, 164), font=F)
        for j, (t, an, de, d, f) in enumerate(OVER):
            L = pg.evaluate('([d,a,b])=>__info(d,a,b)', [d, an, de])['len']
            S.paste(frame(pg, k, an, de, d, f * L).crop(box), (x0 + j * cw, y0 + 22))
    S.save(out); print('輸出', out)

if __name__ == '__main__':
    from playwright.sync_api import sync_playwright
    flags = dict(a[2:].split('=', 1) if '=' in a else (a[2:], '1') for a in sys.argv[1:] if a.startswith('--'))
    keys = [a for a in sys.argv[1:] if not a.startswith('--')] or ['yating', 'daming', 'zhiwei']
    html = flags.get('html', str(ROOT / 'index.html'))
    out = pathlib.Path(flags.get('out', str(BUILD / 'watch.png')))
    with sync_playwright() as p:
        br, pg = open_page(p, html)
        if 'overview' in flags: overview(pg, out.with_name('overview.png'))
        else: sheet(pg, keys, default_shots(), out)
        br.close()

# 載入測試：python tools/load_test.py speed|slow|cut|noavif
#   speed：三種網速下，多久能按「上班打卡」、多久全部下載完（手機 390×664、處理器放慢 4 倍）
#   slow ：特寫還沒到就給藥 → 觀察吞服要停住等圖，圖到了才繼續，不漏看
#   cut  ：下載到一半斷線 → 不能卡住，退回備用畫法
#   noavif：瀏覽器讀不了 AVIF → 仍可玩
import gzip, http.server, pathlib, sys, threading, time
from playwright.sync_api import sync_playwright
R = pathlib.Path(__file__).resolve().parents[1]; RAW = (R / 'index.html').read_bytes(); GZ = gzip.compress(RAW, 6); K = RAW.index(b'<!-- MORE:BEGIN'); W = sys.argv[1] if len(sys.argv) > 1 else 'speed'
gate = threading.Event()
class H(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.0'
    def do_GET(s):
        s.send_response(200); s.send_header('Content-Type', 'text/html; charset=utf-8')
        if s.path.startswith('/gz'): s.send_header('Content-Encoding', 'gzip'); s.send_header('Content-Length', str(len(GZ))); s.end_headers(); s.wfile.write(GZ); return
        cut = RAW.index(b"WGP('cell'"); s.end_headers()
        try:
            s.wfile.write(RAW[:cut - 60 if 0 else RAW.rindex(b'<script>', 0, cut)]); s.wfile.flush()
            gate.wait(40)
            if not s.path.startswith('/cut'): s.wfile.write(RAW[RAW.rindex(b'<script>', 0, cut):])
        except OSError: pass
    def log_message(s, *a): pass
S = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=S.serve_forever, daemon=True).start(); U = f'http://127.0.0.1:{S.server_port}'
def watch(g):
    """略過教學，讓第 1 晚第一位進到觀察吞服"""
    g.evaluate("__start(0)"); g.wait_for_timeout(300); g.evaluate("__only('林小晴')"); g.wait_for_timeout(1200)
    if g.evaluate("(__wg()||{}).drink==='open'"): g.evaluate("__setc('drink',null)")
    g.click('#acts button[data-a="give"]')
    for _ in range(40):
        st = g.evaluate('__wg()')
        if st['dose'] == st['doseT']: break
        g.click('#acts button[data-a="d:%s"]' % ('+' if st['dose'] < st['doseT'] else '-'))
    g.click('#acts button[data-a="dok"]')
with sync_playwright() as p:
    b = p.chromium.launch(); er = []
    if W == 'speed':
        w = b.new_page(); w.goto(U + '/gz'); w.wait_for_timeout(1500); w.close()   # 暖機：第一次開瀏覽器和抓字型的時間不算
        for nm, mb, lat in (('50Mbps', 50, 40), ('20Mbps', 20, 60), ('5Mbps', 5, 100)):
            c = b.new_context(viewport={'width': 390, 'height': 664}, is_mobile=True, has_touch=True); g = c.new_page(); g.on('pageerror', lambda e: er.append(str(e))); q = c.new_cdp_session(g); q.send('Network.enable')
            q.send('Network.emulateNetworkConditions', {'offline': False, 'latency': lat, 'downloadThroughput': mb * 125000, 'uploadThroughput': mb * 125000}); q.send('Emulation.setCPUThrottlingRate', {'rate': 4})
            t = time.time(); g.goto(U + '/gz', wait_until='commit', timeout=60000); g.wait_for_selector('#go', timeout=60000); a = time.time() - t; g.wait_for_function('window.WG_DONE===true', timeout=60000); print(nm, f'可以開始 {a:.1f} 秒，全部到齊 {time.time() - t:.1f} 秒'); c.close()
    elif W in ('slow', 'cut'):
        g = b.new_page(viewport={'width': 1366, 'height': 768}); g.on('pageerror', lambda e: er.append(str(e))); g.goto(U + '/' + W + '#debug', wait_until='commit'); g.wait_for_selector('#go'); g.wait_for_timeout(800); watch(g); g.wait_for_timeout(5000)
        s1 = g.evaluate("({dis:document.querySelector('#acts .main').disabled})"); print('圖沒到時', s1); g.screenshot(path=str(R / 'tools/build/load_wait.png'))
        assert s1['dis'], '圖還沒到就讓玩家往下一步'
        gate.set(); g.wait_for_timeout(9000); s2 = g.evaluate("({dis:document.querySelector('#acts .main').disabled,done:!!window.WG_DONE})"); print('之後', s2); g.screenshot(path=str(R / 'tools/build/load_after.png')); assert not s2['dis'], '卡住了'
    elif W == 'noavif':
        g = b.new_page(viewport={'width': 1366, 'height': 768}); g.on('pageerror', lambda e: er.append(str(e)))
        g.add_init_script("const d=Object.getOwnPropertyDescriptor(HTMLImageElement.prototype,'src');Object.defineProperty(HTMLImageElement.prototype,'src',{set(v){d.set.call(this,String(v).replace(/^data:image\\/avif;base64,.*/,'data:image/avif;base64,AAAA'))},get(){return d.get.call(this)}})")
        gate.set(); g.goto(U + '/gz#debug'); g.wait_for_selector('#go'); g.wait_for_timeout(1500); watch(g); g.wait_for_timeout(9000); g.screenshot(path=str(R / 'tools/build/load_noavif.png')); d = g.evaluate("document.querySelector('#acts .main').disabled"); print('讀不了 AVIF：', '可繼續' if not d else '卡住'); assert not d
    assert not er, er; print(W, '通過'); b.close()

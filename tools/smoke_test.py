# 窗口守門人：自動試玩測試（電腦三晚完整流程＋手機三種尺寸）
# 用法：pip install playwright && python -m playwright install chromium
#       python tools/smoke_test.py            （全部）
#       python tools/smoke_test.py desktop    （只跑電腦版）
#       python tools/smoke_test.py mobile     （只跑手機版）
# 截圖存到 tools/shots/；有 JavaScript 錯誤時會列出並以非零代碼結束。
import sys, pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
URL = (ROOT / 'index.html').as_uri() + '#debug'          # #debug 才會開放 window.__wg() 狀態查詢
SHOTS = pathlib.Path(__file__).resolve().parent / 'shots'
SHOTS.mkdir(exist_ok=True)
fail = []

# 每一位病人蓋章前都要做的核對（和遊戲的 CHK 一致）：
# 照片配本人、詢問姓名、三份姓名、個案編號、出生日期、效期配今日、今日紀錄配今日、最後服藥配今日、給藥院所配跨區核准
CHECKS = ['#ph', '#scene', '#bAsk',
          '.doc.idc .row[data-k=name]', '.doc.card .row[data-k=name]',
          '.doc.card .row[data-k=name]', '.doc.sys .row[data-k=name]',
          '.doc.card .row[data-k=no]', '.doc.sys .row[data-k=no]',
          '.doc.idc .row[data-k=birth]', '.doc.sys .row[data-k=birth]',
          '.doc.card .row[data-k=valid]', '#hDate',
          '.doc.sys .row[data-k=today]', '#hDate',
          '.doc.sys .row[data-k=last]', '#hDate',
          '.doc.card .row[data-k=site]', '.doc.sys .row[data-k=cross]']

def do_checks(pg, clk):
    for s in CHECKS:
        try: clk(s)
        except Exception: pass
        pg.wait_for_timeout(60)
    pg.wait_for_timeout(1000)          # 等病人回答完姓名

def tutorial(pg, clk):
    # 第一位病人是教學關：照流程核對完再給藥
    clk('#go'); pg.wait_for_timeout(900)
    do_checks(pg, clk)

def desktop(p):
    for W, H in [(1366, 768), (1920, 1080)]:
        b = p.chromium.launch(); pg = b.new_page(viewport={'width': W, 'height': H}); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(URL); pg.wait_for_timeout(900)
        tutorial(pg, pg.click)
        h = pg.evaluate('document.documentElement.scrollHeight')
        pg.screenshot(path=str(SHOTS / f'desk_{W}.png'))
        if h > H: fail.append(f'電腦 {W}×{H} 頁面高度 {h} 超出一個畫面')
        if W == 1366:  # 只在一種尺寸跑完三晚
            pg.click('#acts .give'); pg.wait_for_timeout(400)
            for d in range(3):
                while not pg.is_visible('#ov.show'):
                    st = pg.evaluate('window.__wg()')
                    if st['phase'] == 'doc':
                        do_checks(pg, pg.click)
                        pg.click(f'#acts button[data-a="{st["ans"]}"]'); pg.wait_for_timeout(150)
                        if st['ans'] != 'give':      # 暫緩／拒絕要指出是哪一條規則
                            pg.click(f'#acts button[data-a="r:{st["rule"]}"]'); pg.wait_for_timeout(250)
                        st = pg.evaluate('window.__wg()')
                        while st['phase'] == 'swallow':
                            if st['acc']:   # 破綻出現 → 喊停並選正確原因
                                pg.click('#acts button[data-a="stop"]'); pg.wait_for_timeout(80)
                                pg.click(f'#acts button[data-a="{st["anom"]}"]'); pg.wait_for_timeout(200); break
                            pg.wait_for_timeout(150); st = pg.evaluate('window.__wg()')
                        try: pg.click('.booth .bubble', timeout=1500)
                        except Exception: pass
                        pg.wait_for_timeout(250)
                    else: pg.wait_for_timeout(200)
                pg.wait_for_timeout(3000); pg.screenshot(path=str(SHOTS / f'night{d+1}.png'))
                pg.click('#go'); pg.wait_for_timeout(700)
            pg.click('.choice[data-o="c"]'); pg.wait_for_timeout(1500)
            pg.screenshot(path=str(SHOTS / 'final.png'), full_page=True)
            code = pg.inner_text('#code'); print('成績碼：', code)
            # 照流程做完的玩家不應該有任何流程漏核
            if '理由錯 0' not in code: fail.append(f'選對理由仍被記理由錯：{code}')
            if '流程漏核 0' not in code: fail.append(f'照流程核對仍被記流程漏核：{code}')
        if errs: fail.append(f'電腦 {W}×{H} 錯誤：{errs}')
        print(f'電腦 {W}×{H}：頁高 {h}，錯誤 {len(errs)}')
        b.close()

def mobile(p):
    dev = p.devices['iPhone 13']
    for tag, kw in [('直立', dev), ('橫放', dict(dev, viewport={'width': 844, 'height': 390})), ('SE', p.devices['iPhone SE'])]:
        b = p.chromium.launch(); ctx = b.new_context(**kw); pg = ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(URL); pg.wait_for_timeout(900)
        pg.tap('#go'); pg.wait_for_timeout(900)
        pg.tap('#ph'); pg.tap('#scene'); pg.wait_for_timeout(80)
        pg.tap('#bAsk'); pg.wait_for_timeout(1000)
        pg.tap('#tabs [data-t="0"]'); pg.tap('.doc.idc .row[data-k=name]')
        pg.tap('#tabs [data-t="1"]'); pg.tap('.doc.card .row[data-k=name]')
        pg.tap('.doc.card .row[data-k=name]')
        pg.tap('#tabs [data-t="2"]'); pg.tap('.doc.sys .row[data-k=name]')
        pg.tap('#tabs [data-t="1"]'); pg.tap('.doc.card .row[data-k=no]'); pg.tap('#tabs [data-t="2"]'); pg.tap('.doc.sys .row[data-k=no]')
        pg.tap('#tabs [data-t="0"]'); pg.tap('.doc.idc .row[data-k=birth]'); pg.tap('#tabs [data-t="2"]'); pg.tap('.doc.sys .row[data-k=birth]')
        pg.tap('#tabs [data-t="1"]'); pg.tap('.doc.card .row[data-k=valid]'); pg.tap('#hDate')
        pg.tap('#tabs [data-t="2"]'); pg.tap('.doc.sys .row[data-k=today]'); pg.tap('#hDate'); pg.wait_for_timeout(80)
        # 教學走完才會出現在可以蓋章的步驟
        tut = pg.evaluate('window.__wg().tut')
        if tut != 6: fail.append(f'手機 {tag} 教學沒有走到蓋章那一步（停在第 {tut + 1} 步）')
        pg.tap('#acts .give'); pg.wait_for_timeout(1500)
        pg.screenshot(path=str(SHOTS / f'phone_{tag}.png'))
        h = pg.evaluate('document.documentElement.scrollHeight'); vh = pg.evaluate('innerHeight')
        if h > vh: fail.append(f'手機 {tag} 頁面高度 {h} 超出畫面 {vh}')
        if errs: fail.append(f'手機 {tag} 錯誤：{errs}')
        print(f'手機 {tag}：頁高 {h} / 畫面 {vh}，錯誤 {len(errs)}')
        b.close()

with sync_playwright() as p:
    which = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if which in ('all', 'desktop'): desktop(p)
    if which in ('all', 'mobile'): mobile(p)
print('\n'.join(['— 問題 —'] + fail) if fail else '全部通過')
sys.exit(1 if fail else 0)

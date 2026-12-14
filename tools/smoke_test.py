# 窗口守門人：自動試玩測試（電腦三晚完整流程＋手機三種尺寸）
# 用法：pip install playwright && python -m playwright install chromium
#       python tools/smoke_test.py            （全部）
#       python tools/smoke_test.py desktop    （只跑電腦版）
#       python tools/smoke_test.py mobile     （只跑手機版）
#       python tools/smoke_test.py lazy       （偷懶玩家：不核對、亂選，確認稽核單和「隔天早上」會出現）
# 截圖存到 tools/shots/；有 JavaScript 錯誤時會列出並以非零代碼結束。
import sys, pathlib, random, re
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
URL = (ROOT / 'index.html').as_uri() + '#debug'          # #debug 才會開放 window.__wg() 狀態查詢
SHOTS = pathlib.Path(__file__).resolve().parent / 'shots'
SHOTS.mkdir(exist_ok=True)
fail = []

# 每一位病人蓋章前都要做的核對（和遊戲的 CHK 一致）：點一個欄位就會自動核對
# 點病人說話（請他說姓名）、再點一次追問、照片、證件姓名／證號（生日不核對）、處方效期、今日紀錄、最後服藥、跨區核准
CHECKS = ['#scene', '#scene', '#ph',
          '.doc.idc .row[data-k=name]', '.doc.idc .row[data-k=idno]',
          '.doc.sys .row[data-k=valid]', '.doc.sys .row[data-k=today]',
          '.doc.sys .row[data-k=last]', '.doc.sys .row[data-k=cross]']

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

def watch(pg, lazy=False):
    """觀察吞服：照按鈕一步一步做；病人自己做的怪動作（自帶飲料、涮杯水沒喝、藏杯）就喊停選原因，
    只點頭不說話（含藥）就請他張口。lazy=True：喝完藥就直接放行（跳過步驟）。"""
    for _ in range(400):
        st = pg.evaluate('window.__wg()')
        if st['phase'] != 'swallow' or st['fin']: return
        if lazy and st['ready']:
            pg.click('#acts button[data-a="ok"]'); pg.wait_for_timeout(200); return
        if st['occ'] and not st['res'] and not st['paused'] and st['anom'] in ('own', 'rinse', 'take'):
            pg.click('#acts button[data-a="stop"]'); pg.wait_for_timeout(80)
            pg.click(f'#acts button[data-a="w:{st["anom"]}"]'); pg.wait_for_timeout(200); continue
        if st['ready'] and not st['paused']:
            # 第 1 晚是「下一步」主按鈕；第 2、3 晚三個指令一起列出（g:1～g:3），照順序按
            nx = '#acts button[data-a="next"]'
            if st['step'] < 3: pg.click(nx if pg.locator(nx).count() else f'#acts button[data-a="g:{st["step"] + 1}"]')
            elif st['anom'] == 'cheek' and not st['res']: pg.click('#acts button[data-a="open"]')
            else: pg.click('#acts button[data-a="ok"]'); pg.wait_for_timeout(200); return
        pg.wait_for_timeout(150)

def dose(pg, tap=None):
    """給藥機：調到正確劑量（處方；病人要求減量就照減、要求加量不加）再確認，並檢查系統今日紀錄寫上實際給藥量。"""
    tap = tap or pg.click
    st = pg.evaluate('window.__wg()')
    if st['phase'] != 'dose': return
    for _ in range(40):
        st = pg.evaluate('window.__wg()')
        if st['dose'] == st['doseT']: break
        tap('#acts button[data-a="d:%s"]' % ('+' if st['dose'] < st['doseT'] else '-')); pg.wait_for_timeout(40)
    n = st['dose']
    tap('#acts button[data-a="dok"]'); pg.wait_for_timeout(200)
    rec = pg.evaluate("(document.querySelector('.doc.sys .row[data-k=today]')||{}).textContent||''")
    if f'已服 {n} mg' not in rec: fail.append(f'確認 {n} mg 後，系統今日紀錄沒有寫上實際給藥量：{rec}')
    return st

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
            if pg.evaluate('window.__wg().phase') != 'dose': fail.append('蓋「給藥」後沒有出現給藥機')
            pg.screenshot(path=str(SHOTS / 'desk_dose.png')); dose(pg)
            seen_shock = False; seen_req = set()
            for d in range(3):
                while not pg.is_visible('#ov.show'):
                    st = pg.evaluate('window.__wg()')
                    if st['phase'] == 'doc':
                        seen_shock = seen_shock or (d == 1 and st['shock'])
                        do_checks(pg, pg.click)
                        # 第 1 晚點欄位直接顯示對錯；第 2、3 晚只並排亮起（中性），不下結論。生日不能點
                        v = pg.evaluate("[document.querySelectorAll('#docs .f.ok,#docs .f.bad').length, document.querySelectorAll('#docs .f.cmp').length, document.querySelectorAll('.f[data-k=birth]').length]")
                        if d == 0 and v[0] == 0: fail.append('第 1 晚核對沒有顯示對錯')
                        if d > 0 and (v[0] > 0 or v[1] == 0): fail.append(f'第 {d+1} 晚核對不該顯示對錯：{v}')
                        if v[2]: fail.append('生日欄位還可以點')
                        # 證號完整顯示（虛構號碼，不遮罩）
                        ids = pg.evaluate("[...document.querySelectorAll('#docs .row[data-k=idno]')].map(e=>e.dataset.v)")
                        if any(not re.fullmatch(r'[A-Z][12]\d{8}', x) for x in ids): fail.append(f'證號不是完整的號碼：{ids}')
                        pg.click(f'#acts button[data-a="{st["ans"]}"]'); pg.wait_for_timeout(150)
                        if st['ans'] != 'give':      # 暫緩／拒絕要指出是哪一條規則，再選怎麼跟病人說
                            pg.click(f'#acts button[data-a="r:{st["rule"]}"]'); pg.wait_for_timeout(250)
                            say = pg.evaluate('window.__wg().say')
                            if not say or len(say) != 3: fail.append(f'暫緩／拒絕後沒有出現三種說法：{say}')
                            else: pg.click(f'#acts button[data-a="s:{say.index("ok")}"]'); pg.wait_for_timeout(250)
                        st = pg.evaluate('window.__wg()')
                        if st['phase'] == 'dose':
                            if st['doseT'] != st['rx']: seen_req.add(st['name'])
                            dose(pg); st = pg.evaluate('window.__wg()')
                        if st['phase'] == 'swallow':
                            n_g = pg.locator('#acts button[data-a^="g:"]').count()
                            if (d == 0 and n_g) or (d > 0 and n_g != 3): fail.append(f'第 {d+1} 晚觀察吞服的指令按鈕數不對：{n_g}')
                            watch(pg)
                        try: pg.click('.booth .bubble', timeout=1500)
                        except Exception: pass
                        pg.wait_for_timeout(250)
                    elif st['phase'] == 'dose': dose(pg)
                    elif st['phase'] == 'swallow': watch(pg)
                    else: pg.wait_for_timeout(200)
                pg.wait_for_timeout(3000)
                if pg.is_visible('#mgo'): fail.append('有追問、有暫緩，卻還是出現「隔天早上」')
                pg.screenshot(path=str(SHOTS / f'night{d+1}.png'))
                pg.click('#go'); pg.wait_for_timeout(700)
            if not seen_shock: fail.append('第 2 晚沒有出現固定的震撼病例')
            print('要求改劑量的病人：', '、'.join(seen_req) or '（只遇到要求加量的，正確劑量＝處方）')
            pg.click('.choice[data-o="c"]'); pg.wait_for_timeout(1500)
            pg.screenshot(path=str(SHOTS / 'final.png'), full_page=True)
            code = pg.inner_text('#code'); print('成績碼：', code)
            # 照流程做完的玩家不應該有任何流程漏核
            if '理由錯 0' not in code: fail.append(f'選對理由仍被記理由錯：{code}')
            if '流程漏核 0' not in code: fail.append(f'照流程核對仍被記流程漏核：{code}')
            if '說明不當 0' not in code: fail.append(f'選了說明原因的說法仍被記說明不當：{code}')
            if '漏看 0' not in code: fail.append(f'照步驟觀察吞服仍有漏看：{code}')
            if '劑量錯 0' not in code: fail.append(f'照規則設定劑量仍被記劑量錯：{code}')
            if '誤喊停 0' not in code: fail.append(f'只在破綻出現後喊停仍被記誤喊停：{code}')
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
        pg.tap('#scene'); pg.wait_for_timeout(1000)                     # 點病人：請她說姓名
        pg.tap('#tabs [data-t="0"]'); pg.tap('#ph')
        pg.tap('.doc.idc .row[data-k=name]'); pg.tap('.doc.idc .row[data-k=idno]')
        pg.tap('#tabs [data-t="1"]'); pg.tap('.doc.sys .row[data-k=valid]'); pg.tap('.doc.sys .row[data-k=today]'); pg.wait_for_timeout(80)
        # 教學走完才會出現在可以蓋章的步驟
        tut = pg.evaluate('window.__wg().tut')
        if tut != 4: fail.append(f'手機 {tag} 教學沒有走到蓋章那一步（停在第 {tut + 1} 步）')
        pg.tap('#acts .give'); pg.wait_for_timeout(600)
        # 給藥機面板也要一個畫面放得下
        pg.screenshot(path=str(SHOTS / f'phone_{tag}_dose.png'))
        h = pg.evaluate('document.documentElement.scrollHeight'); vh = pg.evaluate('innerHeight')
        if pg.evaluate('window.__wg().phase') != 'dose': fail.append(f'手機 {tag} 蓋「給藥」後沒有出現給藥機')
        if h > vh: fail.append(f'手機 {tag} 給藥機面板頁面高度 {h} 超出畫面 {vh}')
        dose(pg, pg.tap); pg.wait_for_timeout(1300)
        pg.screenshot(path=str(SHOTS / f'phone_{tag}.png'))
        h = pg.evaluate('document.documentElement.scrollHeight')
        if h > vh: fail.append(f'手機 {tag} 頁面高度 {h} 超出畫面 {vh}')
        # 選說法（三句話）也要一個畫面放得下：跳到第 2 晚的陳志豪，暫緩 → 過度鎮靜 → 三種說法
        pg.evaluate('__start(1)'); pg.wait_for_timeout(300)
        if pg.is_visible('#ov.show'): pg.tap('#cl'); pg.wait_for_timeout(200)
        pg.evaluate("__only('陳志豪')"); pg.wait_for_timeout(300)
        pg.tap('#acts button[data-a="hold"]'); pg.wait_for_timeout(150); pg.tap('#acts button[data-a="r:R6"]'); pg.wait_for_timeout(400)
        pg.screenshot(path=str(SHOTS / f'phone_{tag}_say.png'))
        h2 = pg.evaluate('document.documentElement.scrollHeight')
        if pg.locator('#acts button[data-a^="s:"]').count() != 3: fail.append(f'手機 {tag} 沒有出現三種說法')
        if h2 > vh: fail.append(f'手機 {tag} 選說法時頁面高度 {h2} 超出畫面 {vh}')
        # 第 2 晚觀察吞服：三個指令＋放行＋張口＋喊停一起列出，也要一個畫面放得下
        pg.evaluate('__start(1)'); pg.wait_for_timeout(300)
        if pg.is_visible('#ov.show'): pg.tap('#cl'); pg.wait_for_timeout(200)
        pg.tap('#acts button[data-a="give"]'); pg.wait_for_timeout(300)
        dose(pg, pg.tap); pg.wait_for_timeout(5000)
        pg.screenshot(path=str(SHOTS / f'phone_{tag}_watch2.png'))
        h3 = pg.evaluate('document.documentElement.scrollHeight')
        if pg.locator('#acts.swf button').count() != 6: fail.append(f'手機 {tag} 第 2 晚觀察吞服沒有一起列出指令')
        if h3 > vh: fail.append(f'手機 {tag} 第 2 晚觀察吞服頁面高度 {h3} 超出畫面 {vh}')
        if errs: fail.append(f'手機 {tag} 錯誤：{errs}')
        print(f'手機 {tag}：頁高 {h} / 畫面 {vh}，錯誤 {len(errs)}')
        b.close()

def lazy(p):
    """偷懶玩家：不核對、隨機蓋章／理由／說法、喝完藥就放行、給藥機隨便按；第 2 晚的震撼病例故意不追問就給藥。
    應該要：流程漏核 > 0、稽核單很多、第 2 晚下班前出現「隔天早上」。"""
    random.seed(7)
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1366, 'height': 768}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(URL); pg.wait_for_timeout(900)
    pg.evaluate('__start(0)'); pg.wait_for_timeout(500)
    shock_card = False
    for d in range(3):
        while not pg.is_visible('#ov.show'):
            st = pg.evaluate('window.__wg()')
            if st['phase'] == 'doc':
                a = 'give' if st['shock'] else random.choice(['give', 'hold', 'deny'])
                pg.click(f'#acts button[data-a="{a}"]'); pg.wait_for_timeout(150)
                if a != 'give':
                    r = pg.locator('#acts button[data-a^="r:"]'); r.nth(random.randrange(r.count())).click(); pg.wait_for_timeout(200)
                    pg.click(f'#acts button[data-a="s:{random.randrange(3)}"]'); pg.wait_for_timeout(200)
            elif st['phase'] == 'dose':
                for _ in range(random.choice([0, 0, 1, 2])):
                    pg.click('#acts button[data-a="d:%s"]' % random.choice('+-')); pg.wait_for_timeout(40)
                pg.click('#acts button[data-a="dok"]'); pg.wait_for_timeout(200)
            elif st['phase'] == 'swallow': watch(pg, lazy=True)
            else:
                try: pg.click('.booth .bubble', timeout=800)
                except Exception: pass
                pg.wait_for_timeout(200)
        pg.wait_for_timeout(1500)
        if pg.is_visible('#mgo'):
            shock_card = True; pg.wait_for_timeout(9000)
            pg.screenshot(path=str(SHOTS / 'lazy_shock.png')); pg.click('#mgo'); pg.wait_for_timeout(2500)
        pg.screenshot(path=str(SHOTS / f'lazy_night{d+1}.png'))
        pg.click('#go'); pg.wait_for_timeout(700)
    pg.click('.choice[data-o="c"]'); pg.wait_for_timeout(1500)
    pg.screenshot(path=str(SHOTS / 'lazy_final.png'), full_page=True)
    code = pg.inner_text('#code'); print('偷懶玩家成績碼：', code)
    n_slip = pg.locator('#ov .slip').count(); print('稽核單／客訴張數：', n_slip)
    if not shock_card: fail.append('偷懶玩家沒追問就給震撼病例藥，卻沒有出現「隔天早上」')
    if '流程漏核 0' in code: fail.append(f'偷懶玩家沒有任何流程漏核：{code}')
    if n_slip < 10: fail.append(f'偷懶玩家的稽核單太少：{n_slip}')
    if errs: fail.append(f'偷懶玩家錯誤：{errs}')
    b.close()

with sync_playwright() as p:
    which = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if which in ('all', 'desktop'): desktop(p)
    if which in ('all', 'mobile'): mobile(p)
    if which == 'lazy': lazy(p)
print('\n'.join(['— 問題 —'] + fail) if fail else '全部通過')
sys.exit(1 if fail else 0)

# 窗口守門人：自動試玩測試（電腦三晚完整流程＋手機三種尺寸）
# 用法：pip install playwright && python -m playwright install chromium
#       python tools/smoke_test.py            （全部）
#       python tools/smoke_test.py desktop    （只跑電腦版）
#       python tools/smoke_test.py mobile     （只跑手機版）
#       python tools/smoke_test.py lazy       （偷懶玩家：不核對、亂選，確認稽核單和「隔天早上」會出現）
#       python tools/smoke_test.py scenario   （觀察吞服的指定情境：抓到、處理、通報、藥物流出、不必要的張口）
# 截圖存到 tools/shots/；有 JavaScript 錯誤時會列出並以非零代碼結束。
import os, sys, pathlib, random, re, json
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

def put_drink(pg, tap=False):
    """病人把沒蓋好的飲料放在窗口前：點那杯飲料請他收起來（蓋好的不用收）"""
    st = pg.evaluate('window.__wg()'); d = st.get('drink')
    if not d or d['k'] != 'open': return
    box = pg.locator('#scene').bounding_box(); x, y = d['xy']
    x0, y0, w = d['crop']; k = box['width'] / w   # 手機直立只畫窗口中間那一塊
    px, py = box['x'] + (x + 11 - x0) * k, box['y'] + (y + 6 - y0) * k
    if tap: pg.touchscreen.tap(px, py)
    else: pg.mouse.click(px, py)
    pg.wait_for_timeout(300)
    if pg.evaluate('window.__wg().drink'): fail.append(f'點了 {st["name"]} 的飲料，飲料沒有收起來')

def do_checks(pg, clk, put=True):
    for s in CHECKS:
        try: clk(s)
        except Exception: pass
        pg.wait_for_timeout(60)
    pg.wait_for_timeout(1000)          # 等病人回答完姓名
    if put: put_drink(pg)

def tutorial(pg, clk):
    # 第一位病人是教學關：照流程核對完再給藥
    clk('#go'); pg.wait_for_timeout(900)
    do_checks(pg, clk)

def watch(pg, lazy=False):
    """觀察吞服：照按鈕一步一步做；看到破綻（吐進飲料、涮杯的水沒喝、杯裡剩藥）就喊停選原因，
    鼓頰（含藥）就請他張口；抓到後選「當場處理＋通報」。lazy=True：喝完藥就直接放行（跳過步驟）。"""
    for _ in range(400):
        st = pg.evaluate('window.__wg()')
        if st['phase'] != 'swallow' or st['fin']: return
        if st['hd']:
            pg.click(f'#acts button[data-a="h:{st["hd"].index("ok")}"]'); pg.wait_for_timeout(200); continue
        if lazy and st['ready']:
            pg.click('#acts button[data-a="ok"]'); pg.wait_for_timeout(200); return
        if not lazy and st['occ'] and not st['res'] and not st['paused'] and st['anom'] in ('own', 'rinse', 'left'):
            pg.click('#acts button[data-a="stop"]'); pg.wait_for_timeout(80)
            pg.click(f'#acts button[data-a="w:{st["anom"]}"]'); pg.wait_for_timeout(200); continue
        if st['ready'] and not st['paused']:
            if st['anom'] == 'cheek' and st['occ'] and not st['res']:
                pg.click('#acts button[data-a="open"]'); pg.wait_for_timeout(200); continue
            # 第 1 晚是「下一步」主按鈕；第 2、3 晚三個指令一起列出（g:1～g:3），照順序按
            nx = '#acts button[data-a="next"]'
            if st['step'] < 3: pg.click(nx if pg.locator(nx).count() else f'#acts button[data-a="g:{st["step"] + 1}"]')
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
                        pg.click(f'#acts button[data-a="{"give" if st["ans"] == "give" else "no"}"]'); pg.wait_for_timeout(150)
                        if st['ans'] != 'give':      # 不給藥要指出是哪一條規則，再選怎麼跟病人說
                            pg.click(f'#acts button[data-a="r:{st["rule"]}"]'); pg.wait_for_timeout(250)
                            say = pg.evaluate('window.__wg().say')
                            if not say or len(say) != 3: fail.append(f'不給藥後沒有出現三種說法：{say}')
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
                if pg.is_visible('#mgo'): fail.append('有追問、有不給藥，卻還是出現「隔天早上」')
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
            if '藥物流出 0' not in code: fail.append(f'照步驟觀察吞服仍有藥物流出：{code}')
            if '未通報 0' not in code: fail.append(f'抓到都選處理＋通報，仍被記未通報：{code}')
            if '不必要的張口 0' not in code: fail.append(f'只對含藥的人請他張口，仍被記不必要的張口：{code}')
            if '劑量錯 0' not in code: fail.append(f'照規則設定劑量仍被記劑量錯：{code}')
            if '誤喊停 0' not in code: fail.append(f'只在破綻出現後喊停仍被記誤喊停：{code}')
        if errs: fail.append(f'電腦 {W}×{H} 錯誤：{errs}')
        print(f'電腦 {W}×{H}：頁高 {h}，錯誤 {len(errs)}')
        b.close()

def mobile(p):
    dev = p.devices['iPhone 13']
    for tag, kw in [('直立', dev), ('橫放', dict(dev, viewport={'width': 844, 'height': 390})), ('SE', p.devices['iPhone SE']), ('SE2', dict(dev, viewport={'width': 375, 'height': 553})), ('12mini', dict(dev, viewport={'width': 375, 'height': 629})), ('大', dict(dev, viewport={'width': 430, 'height': 739}))]:
        b = p.chromium.launch(); ctx = b.new_context(**kw); pg = ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(URL); pg.wait_for_timeout(900)
        pg.tap('#go'); pg.wait_for_timeout(900)
        pg.tap('#scene'); pg.wait_for_timeout(1000)                     # 點病人：請她說姓名
        tab = lambda i: pg.tap(f'#tabs [data-t="{i}"]') if pg.is_visible('#tabs') else None   # 夠高的手機證件和系統同一頁，沒有頁籤
        if tag == '直立' and pg.is_visible('#tabs'): fail.append('手機直立應該證件和系統同一頁')
        tab(0); pg.tap('#ph')
        pg.tap('.doc.idc .row[data-k=name]'); pg.tap('.doc.idc .row[data-k=idno]')
        tab(1); pg.tap('.doc.sys .row[data-k=valid]'); pg.tap('.doc.sys .row[data-k=today]'); pg.wait_for_timeout(80)
        if pg.evaluate('window.__wg().tut') != 4: fail.append(f'手機 {tag} 教學沒有走到「請她收起飲料」那一步')
        pg.screenshot(path=str(SHOTS / f'phone_{tag}_drink.png'))
        put_drink(pg, tap=True)                                          # 點飲料：請她收起來
        # 教學走完才會出現在可以蓋章的步驟
        tut = pg.evaluate('window.__wg().tut')
        if tut != 5: fail.append(f'手機 {tag} 教學沒有走到蓋章那一步（停在第 {tut + 1} 步）')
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
        # 第 3 晚不給藥的理由最多（9 條＋回去），也要一個畫面放得下
        pg.evaluate('__start(2)'); pg.wait_for_timeout(300)
        if pg.is_visible('#ov.show'): pg.tap('#cl'); pg.wait_for_timeout(200)
        # 欄位的字不可以被切掉（跨區核准的到期日最長）
        cut = pg.evaluate("(()=>{__setc('cross','核准已到期（115/11/30）');__setc('site','他院：示範醫院');__setc('today','17:12 已服藥');__docs();const R=e=>e.getBoundingClientRect();return [...document.querySelectorAll('#docs .doc')].filter(d=>d.offsetParent).flatMap(d=>[...d.querySelectorAll('.v')].filter(v=>v.offsetParent&&(R(v).right>R(d).right-2||R(v).left<R(v.previousElementSibling).right-1||v.scrollWidth>v.clientWidth+1)).map(v=>v.textContent))})()")
        tab(1); pg.wait_for_timeout(100)
        cut += pg.evaluate("(()=>{const R=e=>e.getBoundingClientRect();return [...document.querySelectorAll('#docs .doc')].filter(d=>d.offsetParent).flatMap(d=>[...d.querySelectorAll('.v')].filter(v=>v.offsetParent&&(R(v).right>R(d).right-2||R(v).left<R(v.previousElementSibling).right-1||R(v).height>R(v.parentElement).height+3||(!v.classList.contains('lg')&&R(v).height>24))).map(v=>v.textContent))})()")
        if cut: fail.append(f'手機 {tag} 欄位的字被切掉或重疊：{cut}')
        pg.tap('#acts button[data-a="no"]'); pg.wait_for_timeout(300)
        pg.screenshot(path=str(SHOTS / f'phone_{tag}_why3.png'))
        if pg.locator('#acts button[data-a^="r:"]').count() != 9: fail.append(f'手機 {tag} 第 3 晚理由不是 9 條')
        h4 = pg.evaluate('document.documentElement.scrollHeight')
        if h4 > vh: fail.append(f'手機 {tag} 第 3 晚選理由時頁面高度 {h4} 超出畫面 {vh}')
        pg.tap('#acts button[data-a="back"]'); pg.wait_for_timeout(200)
        # 選說法（三句話）也要一個畫面放得下：跳到第 2 晚的陳志豪，不給藥 → 過度鎮靜 → 三種說法
        pg.evaluate('__start(1)'); pg.wait_for_timeout(300)
        if pg.is_visible('#ov.show'): pg.tap('#cl'); pg.wait_for_timeout(200)
        pg.evaluate("__only('陳志豪')"); pg.wait_for_timeout(300)
        pg.tap('#acts button[data-a="no"]'); pg.wait_for_timeout(350); pg.tap('#acts button[data-a="r:R6"]'); pg.wait_for_timeout(400)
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
        # 喊停 → 接下來怎麼處理（三選一）也要放得下；第 2 晚喊得對不對都會出現
        pg.tap('#acts button[data-a="stop"]'); pg.wait_for_timeout(350); pg.tap('#acts button[data-a="w:rinse"]'); pg.wait_for_timeout(400)
        pg.screenshot(path=str(SHOTS / f'phone_{tag}_handle.png'))
        h4 = pg.evaluate('document.documentElement.scrollHeight')
        if pg.locator('#acts button[data-a^="h:"]').count() != 3: fail.append(f'手機 {tag} 喊停後沒有出現三種處理方式')
        if h4 > vh: fail.append(f'手機 {tag} 選處理方式時頁面高度 {h4} 超出畫面 {vh}')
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
                # 有破綻的病人一定給藥（測試要確定會出現藥物流出），其他隨機
                a = 'give' if st['shock'] or st['anom'] else random.choice(['give', 'no'])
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
    if '藥物流出 0' in code: fail.append(f'偷懶玩家喝完就放行，卻沒有藥物流出：{code}')
    if n_slip < 6: fail.append(f'偷懶玩家的稽核單太少：{n_slip}')
    if errs: fail.append(f'偷懶玩家錯誤：{errs}')
    b.close()

def scenario(p):
    """觀察吞服的指定情境（用 #debug 指定破綻）：確認抓到、處理、通報、藥物流出、不必要的張口照設計計分。"""
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1366, 'height': 768}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(URL); pg.wait_for_timeout(900)
    W = lambda: pg.evaluate('window.__wg()')
    def ready(step=None, key='ready'):
        for _ in range(150):
            st = W()
            if st[key] and (step is None or st['step'] == step): return st
            pg.wait_for_timeout(100)
        fail.append(f'情境：等不到 {key}（第 {step} 步）'); return W()
    def go(k):        # 第 2、3 晚：直接下第 k 步；第 1 晚：按「下一步」
        ready(); nx = '#acts button[data-a="next"]'
        pg.click(nx if pg.locator(nx).count() else f'#acts button[data-a="g:{k}"]'); pg.wait_for_timeout(150)
    def stop(r): pg.click('#acts button[data-a="stop"]'); pg.wait_for_timeout(100); pg.click(f'#acts button[data-a="w:{r}"]'); pg.wait_for_timeout(250)
    def handle(kind):
        hd = W()['hd']
        if not hd: fail.append('情境：喊停後沒有出現「接下來怎麼處理」'); return
        pg.click(f'#acts button[data-a="h:{hd.index(kind)}"]'); pg.wait_for_timeout(250)
    def open_(): ready(); pg.click('#acts button[data-a="open"]'); pg.wait_for_timeout(250)
    def release(): ready(); pg.click('#acts button[data-a="ok"]'); pg.wait_for_selector('#ov.show', timeout=6000)   # 只有一位病人：放行後就下班
    def setup(anom, drink=None, put=True, d=1, name='何柏宇'):
        for _ in range(60):            # 病人是隨機抽的：抽到他為止
            pg.evaluate(f'__start({d})'); pg.wait_for_timeout(120)
            if pg.evaluate(f"__only('{name}')"): break
        else: fail.append(f'情境：抽不到 {name}')
        pg.wait_for_timeout(300)
        pg.evaluate(f"__setc('anom',{json.dumps(anom)});__setc('decoy',null);__setc('drink',{json.dumps(drink)});__setc('away',0)")
        pg.wait_for_timeout(700); do_checks(pg, pg.click, put)
        n0 = len(pg.evaluate('__rows()')['slips'])                     # 蓋章前的稽核單張數（蓋章時的流程漏核也要算進來）
        pg.click('#acts button[data-a="give"]'); pg.wait_for_timeout(250); dose(pg)
        return n0
    def check(label, n0, ok):
        r = pg.evaluate('__rows()'); row = r['rows'][-1]; new = r['slips'][n0:]
        if not ok(row, new): fail.append(f'情境「{label}」不對：{row}｜新稽核單 {new}')
        print(f'情境 {label}：{row["watch"]}，分數 {row["pts"]}，新稽核單 {len(new)} 張')
    n = setup('left'); go(1); ready(1); stop('left'); handle('ok'); go(2); go(3); release()
    check('杯裡剩藥：看杯子時喊停＋處理通報', n, lambda r, s: r['watch'] == 'caught' and r['pts'] >= 15 and not r['noRep'] and not s)
    n = setup('cheek'); go(1); go(2); ready(2, 'rf'); stop('rinse'); handle('ok'); go(3); release()
    check('含藥：涮杯的水沒喝也算抓到', n, lambda r, s: r['watch'] == 'caught' and r['pts'] >= 15 and not s)
    n = setup('cheek'); open_(); handle('ok'); go(1); go(2); go(3); release()
    check('含藥：喝完就請他張口', n, lambda r, s: r['watch'] == 'caught' and not r['openX'] and not s)
    n = setup('rinse'); go(1); go(2); ready(2, 'rf'); stop('rinse'); handle('hush'); go(3); release()
    check('涮杯水沒喝：處理了但沒通報', n, lambda r, s: r['watch'] == 'caught' and r['noRep'] and len(s) == 1 and not s[0]['out'] and '不記錄' in s[0]['you'])
    n = setup('left'); go(1); ready(1); stop('left'); handle('let'); go(2); go(3); release()
    check('杯裡剩藥：只提醒下次注意＝藥物流出', n, lambda r, s: r['watch'] == 'missed' and r['pts'] == 0 and r['noRep'] and len(s) == 1 and s[0]['out'] and '提醒' in s[0]['you'])
    n = setup('own', drink='open', put=False); ready(0, 'occ'); stop('own'); handle('ok'); go(1); go(2); go(3); release()
    check('沒收沒蓋好的飲料：流程漏核，吐進飲料時喊停', n, lambda r, s: r['watch'] == 'caught' and any('飲料' in m for m in r['miss']) and len(s) == 1 and s[0]['proc'])
    n = setup('own', drink='open'); go(1); go(2); go(3); release()
    check('給藥前先收飲料：吐藥的機會沒了', n, lambda r, s: r['watch'] == 'prevent' and r['pts'] >= 15 and not s)
    n = setup('rinse'); release()
    check('喝完就放行：藥物流出＋步驟漏做', n, lambda r, s: r['watch'] == 'missed' and r['pts'] == 0 and len(r['wmiss']) == 3 and len(s) == 1 and s[0]['out'] and '如果請他加水再喝' in s[0]['why'])
    n = setup(None, drink='closed'); open_(); go(1); stop('rinse'); handle('ok'); go(2); go(3); release()
    check('沒有破綻：不必要的張口、喊錯也一樣選處理', n, lambda r, s: r['watch'] == 'clean' and r['openX'] and r['fs'] == 1 and not r['noRep'] and not s)
    n = setup(None, d=0, name='謝宗翰'); ready(0); stop('rinse')
    st = W()
    if st['hd'] or st['paused']: fail.append(f'第 1 晚喊錯應該當場說明、不選處理方式：{st}')
    go(1); go(2); go(3); release()
    check('第 1 晚喊錯', n, lambda r, s: r['watch'] == 'clean' and r['fs'] == 1 and not s)
    # 不給藥：發現一個問題就可以停，只要求有問題的那一欄看過
    def refuse(d, names, clicks, why):
        for _ in range(60):            # 每晚每個位置隨機抽一位：抽到名單裡的人為止
            pg.evaluate(f'__start({d})'); pg.wait_for_timeout(200)
            if pg.evaluate(f"__only({','.join(repr(x) for x in names)})"): break
        else: fail.append(f'情境：抽不到 {names}')
        pg.wait_for_timeout(700)
        for sel in clicks: pg.click(sel); pg.wait_for_timeout(300)
        pg.wait_for_timeout(1000)          # 等病人回答完姓名
        n0 = len(pg.evaluate('__rows()')['slips'])
        pg.click('#acts button[data-a="no"]'); pg.wait_for_timeout(200); pg.click(f'#acts button[data-a="r:{why}"]'); pg.wait_for_timeout(1500)
        pg.click(f'#acts button[data-a="s:{W()["say"].index("ok")}"]'); pg.wait_for_selector('#ov.show', timeout=8000)   # 選正確的說法
        return n0
    def check2(label, n0, ok):
        r = pg.evaluate('__rows()'); row = r['rows'][-1]; new = [x for x in r['slips'][n0:] if x.get('proc')]
        if not ok(row, new): fail.append(f'情境「{label}」不對：{row}｜新流程稽核單 {new}')
        print(f'情境 {label}：漏核 {row["miss"]}，流程稽核單 {len(new)} 張')
    ID = ['#scene', '#ph']        # 請病人說出姓名、照片與本人：每一位都要
    n = refuse(0, ['黃建國', '魏士傑'], ID + ['.doc.sys .row[data-k=today]'], 'R4')
    check2('不給藥：核對身分＋今日紀錄就停', n, lambda r, s: not r['miss'] and not s)
    n = refuse(0, ['黃建國', '魏士傑'], ['.doc.sys .row[data-k=today]'], 'R4')
    check2('不給藥：沒核對照片和姓名', n, lambda r, s: r['miss'] == ['照片與本人', '請病人說出姓名'] and len(s) == 1)
    n = refuse(0, ['黃建國', '魏士傑'], ID, 'R4')
    check2('不給藥：有問題的那一欄沒看', n, lambda r, s: r['miss'] == ['今日服藥紀錄'] and len(s) == 1)
    n = refuse(1, ['劉家銘', '方俊傑'], ID, 'R5')
    check2('不給藥：酒醉看外觀，核對身分就好', n, lambda r, s: not r['miss'] and not s)
    # 每位病人最多一個問題：規則問題（含要求改劑量）、觀察破綻、沒蓋好的飲料不會疊在同一位（吐進飲料的人本來就帶著飲料）
    # 每晚人數 5／6／6；固定的那位一定在；藏藥的剛好一位、而且一定有另一位該給藥的人沒藏藥；沒遇過冒用者就不會遇到張雅婷本人
    bad = set(); odd = set()
    for d in [0, 1, 2] * 60:
        for _ in range(1):
            pg.evaluate(f'__start({d})'); L = pg.evaluate('__cases()'); nm = [c['name'] for c in L]; giv = [c for c in L if c['ans'] == 'give']
            if d == 0: fake = '張雅婷' in nm
            if len(L) != [5, 6, 6][d]: odd.add((d + 1, '人數', len(L)))
            if not [('林小晴' in nm), ('陳志豪' in nm), any(c['rule'] == 'R11' for c in L)][d]: odd.add((d + 1, '固定病例不見了'))
            if sum(bool(c['anom']) for c in L) != 1 or sum(not c['anom'] for c in giv) < 1: odd.add((d + 1, '藏藥人數'))
            if d == 2 and '張雅婷' in nm and not fake: odd.add('沒有冒用者卻遇到張雅婷本人')
            for c in L:
                k = (1 if c['rule'] else 0) + (1 if c['anom'] else 0) + (1 if c['drink'] == 'open' and c['anom'] != 'own' else 0)
                if k > 1: bad.add((d + 1, c['name'], c['rule'], c['anom'], c['drink']))
    if odd: fail.append(f'抽病人不對：{odd}')
    print('每晚人數與固定病例：', '對' if not odd else odd)
    if bad: fail.append(f'有病人同時有兩個以上的問題：{sorted(bad)}')
    print('每位病人最多一個問題：', '是' if not bad else bad)
    if errs: fail.append(f'情境錯誤：{errs}')
    b.close()

with sync_playwright() as p:
    which = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if which in ('all', 'desktop'): desktop(p)
    if which in ('all', 'mobile'): mobile(p)
    if which == 'lazy': lazy(p)
    if which == 'scenario': scenario(p)
print('\n'.join(['— 問題 —'] + fail) if fail else '全部通過')
sys.exit(1 if fail else 0)

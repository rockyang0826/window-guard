# 耐心測試：模擬慢手的新手（核對 40／50／55 秒、觀察吞服再停一下），連續兩位都不能氣走；第一位都不處理則仍會氣走
#   python tools/patience_test.py 晚(0-2) [idle]
import pathlib, sys
from playwright.sync_api import sync_playwright
U = (pathlib.Path(__file__).resolve().parents[1] / 'index.html').as_uri() + '#debug'; D = int(sys.argv[1]); IDLE = 'idle' in sys.argv; T = [40, 50, 55][D]
with sync_playwright() as p:
    b = p.chromium.launch(); g = b.new_page(viewport={'width': 1366, 'height': 768}); g.goto(U); g.wait_for_timeout(1500); bar = lambda: (g.inner_text('#patT'), g.evaluate("parseFloat(document.querySelector('#patB').style.width)||0")); cp = lambda: int(g.inner_text('#hCp'))
    src = (pathlib.Path(__file__).resolve().parents[1] / 'index.html').read_text(encoding='utf-8'); hasty = src[src.index('HASTY=['):][:200].split(']')[0]
    for _ in range(40):   # 病人是隨機的：抽到至少兩位「該給藥、不急性子」的為止
        g.evaluate(f'__start({D})'); g.wait_for_timeout(120); L = [n for n in g.evaluate("__cases().filter(c=>c.ans==='give').map(c=>c.name)") if n not in hasty][:2]
        if len(L) == 2: break
    g.evaluate(f'__only({L[0]!r},{L[1]!r})')
    if IDLE:
        g.wait_for_timeout((95 if D == 2 else 90) * 1000); assert cp() == 1, '完全不處理卻沒有氣走'; print(f'第 {D + 1} 晚 放著不管：會氣走並留客訴'); b.close(); sys.exit()
    for i in range(2):
        g.evaluate("__setc('anom',null);__setc('decoy',null);__setc('drink',null)"); a = bar(); g.wait_for_timeout(T * 1000); m = bar(); assert cp() == 0, f'第 {i + 1} 位核對時就氣走了'
        g.click('#acts button[data-a="give"]')
        for _ in range(60):
            st = g.evaluate('__wg()')
            if st['dose'] == st['doseT']: break
            g.click('#acts button[data-a="d:%s"]' % ('+' if st['dose'] < st['doseT'] else '-'))
        g.click('#acts button[data-a="dok"]')
        for k in range(4):
            g.wait_for_timeout(6000); g.click('#acts button[data-a="next"]' if D == 0 and k < 3 else f'#acts button[data-a="g:{k + 1}"]' if k < 3 else '#acts button[data-a="ok"]')
        print(f'第 {D + 1} 晚 第 {i + 1} 位 {L[i]}：走進來 {a[1]:.0f}%，核對 {T} 秒後 {m[1]:.0f}%（{m[0]}），全部做完 {bar()[1]:.0f}%，客訴 {cp()}'); assert cp() == 0
        if i == 0: g.wait_for_timeout(3500)
    b.close()

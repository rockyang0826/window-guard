# 預先製作遊戲音效：等一下（喊停）、抓到了、欸（喊錯）、後日談翻頁
# 「等一下！」「抓到了！」「欸？」會疊上台灣中文人聲：重擊先出、人聲緊接。
# 人聲用 edge-tts 取得微軟台灣中文神經語音（和 Azure 同一組聲音，不需要金鑰），
# 抓下來存在 tools/voice/，之後重跑就不必連網；遊戲執行時不合成語音。
#
# 用法：
#   pip install numpy edge-tts        （另需 ffmpeg，可用環境變數 FFMPEG 指定路徑）
#   python tools/make_sfx.py                      產生 tools/build/*.wav 與 *.mp3
#   python tools/make_sfx.py --embed              順便把 base64 寫回 index.html 的 SFXB
#   python tools/make_sfx.py --voice zh-TW-HsiaoChenNeural --embed    換成女聲
#   python tools/make_sfx.py --refresh-voice      重新向 edge-tts 要語音（覆蓋快取）
#   python tools/make_sfx.py --no-voice           只做合成音效，不連網、不疊人聲
import base64, os, pathlib, re, shutil, subprocess, sys, wave
import numpy as np

SR = 44100
ROOT = pathlib.Path(__file__).resolve().parent.parent
BUILD = ROOT / 'tools' / 'build'
VOICE_DIR = ROOT / 'tools' / 'voice'
BUILD.mkdir(exist_ok=True)
VOICE_DIR.mkdir(exist_ok=True)

# ── 參數 ──────────────────────────────────────────────────────────────
args = sys.argv[1:]
EMBED = '--embed' in args
NO_VOICE = '--no-voice' in args
REFRESH = '--refresh-voice' in args
VOICE = 'zh-TW-HsiaoChenNeural'         # 女聲；另有 zh-TW-HsiaoYuNeural（女）、zh-TW-YunJheNeural（男）
if '--voice' in args:
    VOICE = args[args.index('--voice') + 1]

# 台詞與語氣（rate 語速、volume 音量、pitch 音高）
# delay：人聲比音效晚幾秒進場　gain：人聲音量　duck：人聲出聲時音效壓低到幾成
# pitch 一律不動：神經語音被移調之後會有金屬感，聽起來很假。要更急只調 rate。
LINES = {
    'stop':  dict(text='等一下！',  rate='+10%', volume='+10%', pitch='+0Hz', delay=0.12, gain=1.00, duck=0.15),
    'catch': dict(text='抓到了！',  rate='+10%', volume='+10%', pitch='+0Hz', delay=0.10, gain=0.95, duck=0.18),
    'oops':  dict(text='欸？',      rate='+0%',  volume='+10%', pitch='+0Hz', delay=0.08, gain=1.00, duck=0.15),
}

# 人聲加工的強度。神經語音本身已經夠自然，加工太重反而會變得又扁又假，
# 所以目前只做很輕的修飾；數字調大就會越來越像擴音器喊出來的。
EQ_LOCUT = 120      # 砍掉這個赫茲以下的低頻（去掉隆隆聲）
EQ_HI = 0.25        # 中高頻補多少（0 = 完全不補）
CMP_THR, CMP_RATIO = 0.35, 3.0   # 壓縮門檻與比例（門檻越低、比例越大就壓得越扁）
SLAP_MS, SLAP_G = 0, 0.0         # 短回音的延遲毫秒與音量（0 = 不加）
REV_SEC, REV_MIX = 0.35, 0.10    # 殘響長度與比重
BED = 0.70          # 音效在混音裡的基本音量（人聲是主角，音效只是襯底）

def ffmpeg_bin():
    """找 ffmpeg：環境變數 FFMPEG → PATH → 幾個常見安裝位置"""
    cand = [os.environ.get('FFMPEG'), shutil.which('ffmpeg'),
            r'D:\tools\ffmpeg\bin\ffmpeg.exe', r'C:\ffmpeg\bin\ffmpeg.exe', '/usr/bin/ffmpeg']
    for c in cand:
        if c and pathlib.Path(c).exists():
            return c
    sys.exit('找不到 ffmpeg，請安裝或用環境變數 FFMPEG 指定 ffmpeg.exe 的完整路徑')
FF = ffmpeg_bin()

# ── 基本波形工具 ──────────────────────────────────────────────────────
def env(n, a=0.005, d=0.3):
    t = np.arange(n) / SR; return np.minimum(1, t / a) * np.exp(-t / d)

def tone(f, dur, typ='saw', det=0.0):
    t = np.arange(int(SR * dur)) / SR
    ph = 2 * np.pi * f * t * (1 + det)
    if typ == 'sine': return np.sin(ph)
    if typ == 'tri': return 2 / np.pi * np.arcsin(np.sin(ph))
    # 加法鋸齒波（限制泛音避免刺耳）
    s = np.zeros_like(t)
    for k in range(1, 14):
        if f * k > 9000: break
        s += np.sin(ph * k) / k
    return s * 0.6

def lowpass(x, fc):
    a = np.exp(-2 * np.pi * fc / SR); y = np.zeros_like(x); p = 0.0
    for i, v in enumerate(x): p = (1 - a) * v + a * p; y[i] = p
    return y

def reverb(x, sec=1.2, mix=.28):
    n = int(SR * sec); ir = np.random.randn(n) * np.exp(-np.arange(n) / SR * 4.5); ir /= np.abs(ir).sum() / 6
    w = np.convolve(x, ir); out = np.zeros(len(w)); out[:len(x)] += x; return out * (1 - mix) + w * mix

def norm(x, peak=0.89):
    m = np.max(np.abs(x))
    return x if m < 1e-9 else x / m * peak

def save(name, x):
    """輸出 tools/build/<name>.wav 與 .mp3（單聲道 80 kbps），回傳 mp3 位元組"""
    x = norm(x)
    wav = BUILD / (name + '.wav'); mp3 = BUILD / (name + '.mp3')
    with wave.open(str(wav), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
    subprocess.run([FF, '-y', '-loglevel', 'error', '-i', str(wav),
                    '-ac', '1', '-ar', '44100', '-b:a', '80k', str(mp3)], check=True)
    return mp3.read_bytes()

# ── 人聲 ──────────────────────────────────────────────────────────────
def tts(key, cfg):
    """向 edge-tts 要一段語音，存成 tools/voice/<key>_<語音>.mp3（已存在就直接用）"""
    # 檔名帶上台詞與語氣參數，改了台詞或語速音高才不會沿用舊的快取
    word = re.sub(r'[^0-9A-Za-z\u4e00-\u9fff]', '', cfg['text'])      # 去掉標點，只留字
    tag = (cfg['rate'] + cfg['volume'] + cfg['pitch']).replace('%', '').replace('+', '')
    out = VOICE_DIR / f'{key}_{VOICE}_{word}_{tag}.mp3'
    if out.exists() and out.stat().st_size > 0 and not REFRESH:
        return out
    import edge_tts
    for attempt in range(4):                      # 伺服器偶爾回空檔，重試
        try:
            edge_tts.Communicate(cfg['text'], VOICE, rate=cfg['rate'],
                                 volume=cfg['volume'], pitch=cfg['pitch']).save_sync(str(out))
        except Exception as e:
            print(f'  {key} 第 {attempt + 1} 次失敗：{e}')
        if out.exists() and out.stat().st_size > 0:
            return out
    sys.exit(f'{key} 的語音抓不下來，請確認網路；或用 --no-voice 先只做合成音效')

def load_audio(path):
    """用 ffmpeg 解成 44100 Hz 單聲道浮點陣列"""
    raw = subprocess.run([FF, '-v', 'quiet', '-i', str(path), '-f', 'f32le',
                          '-ac', '1', '-ar', str(SR), '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64).copy()

def trim(x, thr=0.02, pad=0.01):
    """切掉頭尾的靜音（edge-tts 前後會留一大段空白）"""
    a = np.abs(x); lim = a.max() * thr
    idx = np.where(a > lim)[0]
    if len(idx) == 0: return x
    s = max(0, idx[0] - int(SR * pad)); e = min(len(x), idx[-1] + int(SR * pad))
    return x[s:e]

def presence(x):
    """砍掉低頻隆隆聲、補一點中高頻，讓人聲穿得過重擊"""
    return (x - lowpass(x, EQ_LOCUT)) + EQ_HI * (x - lowpass(x, 2500))

def compress(x, thr=CMP_THR, ratio=CMP_RATIO, att=0.004, rel=0.12):
    """峰值壓縮：音量壓平、尾音推上來，聽起來像用力喊出口"""
    aa = np.exp(-1 / (SR * att)); ar = np.exp(-1 / (SR * rel))
    a = np.abs(x); g = np.empty_like(x); p = 0.0
    for i, v in enumerate(a):
        co = aa if v > p else ar
        p = (1 - co) * v + co * p
        g[i] = 1.0 if p <= thr else (thr + (p - thr) / ratio) / p
    return x * g

def slap(x, ms=SLAP_MS, g=SLAP_G):
    """單次短回音，像在窗口前喊出來的空間感；ms 設 0 就不加"""
    if ms <= 0 or g <= 0: return x
    d = int(SR * ms / 1000); y = np.zeros(len(x) + d); y[:len(x)] += x; y[d:] += x * g; return y

def shout(path, gain=1.0):
    x = trim(load_audio(path))
    x = norm(presence(x), 1.0)
    x = compress(x)
    x = reverb(slap(x), REV_SEC, REV_MIX)
    x = norm(x, gain)
    f = int(SR * 0.005); x[:f] *= np.linspace(0, 1, f)      # 淡入避免爆音
    return x

def speech_span(v, thr=0.10):
    """找出人聲真正發聲的起訖（用 20 毫秒一格的 RMS 判斷）"""
    h = int(SR * 0.02); n = len(v) // h
    r = np.array([np.sqrt((v[i * h:(i + 1) * h] ** 2).mean()) for i in range(n)])
    idx = np.where(r > r.max() * thr)[0]
    return (idx[0] * h, (idx[-1] + 1) * h) if len(idx) else (0, len(v))

def layer(base, voice, delay, duck=0.20):
    """重擊先出、人聲緊接；人聲出聲那段把音效壓得很低（側鏈），不要蓋到字句。
    壓低是從人聲進場前 30 毫秒才開始，所以重擊最前面那一下的衝擊力還留著。"""
    d = int(SR * delay); n = max(len(base), d + len(voice))
    b = np.zeros(n); b[:len(base)] = base * BED
    s, e = speech_span(voice); s += d; e = min(n, e + d)
    g = np.ones(n); g[s:e] = duck                      # 壓低的區間只涵蓋人聲，不含殘響尾巴
    r = int(SR * 0.03)                                 # 兩端各 30 毫秒斜坡，避免音量跳動
    if s > r: g[s - r:s] = np.linspace(1, duck, r)
    if e + r <= n: g[e:e + r] = np.linspace(duck, 1, r)
    out = b * g; out[d:d + len(voice)] += voice
    return out

# ── 合成音效 ──────────────────────────────────────────────────────────
np.random.seed(7)  # 固定亂數，重跑結果一樣
hits = {}

# 1) 等一下！：低頻重擊＋噪音爆裂＋不和諧銅管刺擊
D = 1.1; n = int(SR * D); t = np.arange(n) / SR
boom = np.sin(2 * np.pi * (55 + 90 * np.exp(-t * 18)) * t) * np.exp(-t * 5) * 1.2
crack = lowpass(np.random.randn(n), 3500) * np.exp(-t * 28) * 1.4
stab = sum(tone(f, D, 'saw', d) for f, d in [(196, 0), (233.1, .003), (293.7, -.002), (370, .004), (392, 0)])
stab = lowpass(stab, 2600) * env(n, .004, .22) * 0.55
hits['stop'] = reverb(boom + crack + stab, 1.0, .25)

# 2) 抓到了！：上行琶音＋明亮和弦
D = 1.2; n = int(SR * D); out = np.zeros(n)
for i, f in enumerate([523.3, 659.3, 784, 1046.5]):
    s = int(SR * i * 0.07); m = n - s; seg = tone(f, m / SR, 'tri')[:m]; seg = seg * env(len(seg), .003, .35)
    out[s:s + len(seg)] += seg * 0.5
ch = sum(tone(f, D, 'saw')[:n] for f in [523.3, 659.3, 784, 1046.5])
out += lowpass(ch, 4000) * env(n, .01, .5) * 0.25
out += lowpass(np.random.randn(n), 6000) * np.exp(-np.arange(n) / SR * 40) * 0.3
hits['catch'] = reverb(out, 1.2, .3)

# 3) 欸？：洩氣下滑音
D = 0.9; n = int(SR * D); t = np.arange(n) / SR
f = 330 * np.exp(-t * 1.4); ph = 2 * np.cumsum(np.pi * f / SR)
wah = (np.sin(ph) + 0.4 * np.sin(2 * ph) + 0.2 * np.sin(3 * ph)) * np.minimum(1, t / 0.02) * np.exp(-t * 2.2)
wah *= 1 + 0.25 * np.sin(2 * np.pi * 7 * t)
hits['oops'] = reverb(lowpass(wah, 2000), .6, .15)

# 4) 後日談：柔和鐘聲（沒有人聲）
D = 1.6; n = int(SR * D); t = np.arange(n) / SR
bell = sum(np.sin(2 * np.pi * f * t) * a * np.exp(-t * dec)
           for f, a, dec in [(880, 1, 2.2), (1320, .4, 3), (1760, .25, 4), (2637, .12, 6)])
hits['chime'] = reverb(bell * np.minimum(1, t / 0.004), 1.4, .3)

# ── 疊人聲並輸出 ──────────────────────────────────────────────────────
mp3s = {}
for key in ['stop', 'catch', 'oops', 'chime']:
    mix = hits[key]
    if key in LINES and not NO_VOICE:
        cfg = LINES[key]
        print(f'{key}：取得人聲「{cfg["text"]}」（{VOICE}）')
        v = shout(tts(key, cfg), cfg['gain'])
        save(key + '_voice', v)                      # 單獨的人聲，方便試聽
        mix = layer(mix, v, cfg['delay'], cfg['duck'])
    mp3s[key] = save(key, mix)
    print(f'{key}：{len(mix) / SR:.2f} 秒，MP3 {len(mp3s[key]) / 1024:.1f} KB')

# ── 寫回 index.html 的 SFXB ────────────────────────────────────────────
if EMBED:
    html = ROOT / 'index.html'
    src = html.read_text(encoding='utf-8')
    line = 'const SFXB={' + ','.join(
        f"{k}:'{base64.b64encode(mp3s[k]).decode()}'" for k in ['stop', 'catch', 'oops', 'chime']) + '};'
    new, cnt = re.subn(r'const SFXB=\{.*?\};', lambda m: line, src, count=1, flags=re.S)
    if cnt != 1: sys.exit('index.html 裡找不到 const SFXB={...};，沒有寫入')
    html.write_text(new, encoding='utf-8', newline='')
    print(f'已寫回 index.html（SFXB 共 {len(line) / 1024:.0f} KB）')
else:
    print('（沒有加 --embed，index.html 未更動；試聽檔在 tools/build/）')

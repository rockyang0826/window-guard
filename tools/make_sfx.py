# 預先製作遊戲音效：等一下（喊停）、抓到了、欸（喊錯）、後日談翻頁
#
# 設計方向（「把音樂抽掉」）：
#   注意力是靠安靜來的，不是靠音量。喊停的瞬間，遊戲會把背景音樂和雨聲壓下去
#   （`index.html` 裡的 duckMus），所以這裡的音效可以很輕，人聲也幾乎不必加工。
#   音效本身也不再用銅管刺擊之類的戲劇音：
#     等一下！ 只有一記 52 Hz 的低頻悶響（完全沒有高頻，所以不可能尖銳）
#     抓到了！ 用背景音樂同一台鋼琴，彈 C 大調五聲音階上行三音
#     欸？     同一台鋼琴，兩音下行，像鬆開踏板的洩氣感
#   背景音樂是 66 BPM 的爵士抒情鋼琴（C 大調／A 小調），所以音效用同樣的音色與調性才不會打架。
#
# 人聲用 edge-tts 取得微軟台灣中文神經語音（和 Azure 同一組聲音，不需要金鑰），
# 抓下來存在 tools/voice/，之後重跑就不必連網；遊戲執行時不合成語音。
#
# 用法：
#   pip install numpy edge-tts        （另需 ffmpeg，可用環境變數 FFMPEG 指定路徑）
#   python tools/make_sfx.py                      產生 tools/build/*.wav 與 *.mp3
#   python tools/make_sfx.py --embed              順便把 base64 寫回 index.html 的 SFXB
#   python tools/make_sfx.py --voice zh-TW-YunJheNeural --embed        換成男聲
#   python tools/make_sfx.py --refresh-voice      重新向 edge-tts 要語音（覆蓋快取）
#   python tools/make_sfx.py --no-voice           只做音效，不連網、不疊人聲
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
# delay：人聲比音效晚幾秒進場　sfx：音效在這段混音裡的比重　gain：人聲比重
# pitch 一律不動：神經語音被移調之後會有金屬感，聽起來很假。要更急只調 rate。
LINES = {
    'stop':  dict(text='等一下！', rate='+10%', volume='+10%', pitch='+0Hz', delay=0.14, sfx=0.75, gain=0.90),
    'catch': dict(text='抓到了！', rate='+10%', volume='+10%', pitch='+0Hz', delay=0.12, sfx=0.42, gain=0.80),
    'oops':  dict(text='欸？',     rate='+0%',  volume='+10%', pitch='+0Hz', delay=0.10, sfx=0.38, gain=0.75),
}

# 人聲加工：幾乎不做。音樂會讓路，人聲不必跟任何東西搶音量，
# 加了壓縮和短回音只會讓它變成罐頭廣播聲（之前就是這樣才聽起來怪）。
VOICE_LOCUT = 90        # 只砍掉這個赫茲以下的隆隆聲
VOICE_ROOM = 0.12       # 窗口這個小空間的殘響比重

def ffmpeg_bin():
    """找 ffmpeg：環境變數 FFMPEG → PATH → 幾個常見安裝位置"""
    for c in [os.environ.get('FFMPEG'), shutil.which('ffmpeg'),
              r'D:\tools\ffmpeg\bin\ffmpeg.exe', r'C:\ffmpeg\bin\ffmpeg.exe', '/usr/bin/ffmpeg']:
        if c and pathlib.Path(c).exists():
            return c
    sys.exit('找不到 ffmpeg，請安裝或用環境變數 FFMPEG 指定 ffmpeg.exe 的完整路徑')
FF = ffmpeg_bin()

# ── 基本波形工具 ──────────────────────────────────────────────────────
def env(n, a=0.005, d=0.3):
    t = np.arange(n) / SR; return np.minimum(1, t / a) * np.exp(-t / d)

def tone(f, dur, typ='sine'):
    t = np.arange(int(SR * dur)) / SR; ph = 2 * np.pi * f * t
    if typ == 'tri': return 2 / np.pi * np.arcsin(np.sin(ph))
    return np.sin(ph)

def lowpass(x, fc):
    a = np.exp(-2 * np.pi * fc / SR); y = np.zeros_like(x); p = 0.0
    for i, v in enumerate(x): p = (1 - a) * v + a * p; y[i] = p
    return y

def lp2(x, fc):
    """兩段串聯：斜率更陡，高頻收得更乾淨"""
    return lowpass(lowpass(x, fc), fc)

def reverb(x, sec=1.2, mix=.28):
    n = int(SR * sec); ir = np.random.randn(n) * np.exp(-np.arange(n) / SR * 4.5); ir /= np.abs(ir).sum() / 6
    w = np.convolve(x, ir); out = np.zeros(len(w)); out[:len(x)] += x; return out * (1 - mix) + w * mix

def norm(x, peak=0.89):
    m = np.max(np.abs(x))
    return x if m < 1e-9 else x / m * peak

def add(*xs):
    """把長度不同的幾段聲音疊起來"""
    n = max(len(x) for x in xs); out = np.zeros(n)
    for x in xs: out[:len(x)] += x
    return out

def tail_trim(x, thr=0.002, fade=0.05):
    """切掉尾巴聽不到的殘響（鋼琴加殘響尾巴很長，留著只是讓檔案變大）"""
    a = np.abs(x); idx = np.where(a > a.max() * thr)[0]
    if len(idx) == 0: return x
    e = min(len(x), idx[-1] + int(SR * fade))
    y = x[:e].copy(); f = int(SR * fade)
    if f and len(y) > f: y[-f:] *= np.linspace(1, 0, f)
    return y

def save(name, x):
    """輸出 tools/build/<name>.wav 與 .mp3（單聲道 80 kbps），回傳 mp3 位元組"""
    x = norm(tail_trim(x))
    wav = BUILD / (name + '.wav'); mp3 = BUILD / (name + '.mp3')
    with wave.open(str(wav), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
    subprocess.run([FF, '-y', '-loglevel', 'error', '-i', str(wav),
                    '-ac', '1', '-ar', '44100', '-b:a', '80k', str(mp3)], check=True)
    return mp3.read_bytes()

# ── 遊戲背景音樂的鋼琴音色（和 index.html 的 piano() 同一組泛音與包絡）──
PARTIALS = [(1.0, 'tri', 1.0), (2.0, 'sine', .32), (3.0, 'sine', .1), (4.01, 'sine', .04)]

def piano(m, v, dur):
    """m 是 MIDI 音高。6 毫秒起音、0.4 秒掉到三成，之後慢慢消失"""
    f = 440 * 2 ** ((m - 69) / 12); n = int(SR * dur); t = np.arange(n) / SR
    g = np.empty(n); a = int(SR * .006); b = int(SR * .4)
    g[:a] = np.linspace(0, v, a)
    g[a:b] = v * 0.32 ** ((t[a:b] - .006) / (.4 - .006))
    g[b:] = v * 0.32 * (0.0001 / 0.32) ** ((t[b:] - .4) / max(dur - .4, 1e-6))
    out = np.zeros(n)
    for h, ty, amp in PARTIALS:
        out += tone(f * h, dur, ty)[:n] * amp
    return out * g

def thump(f0=52, dur=1.3, amp=1.0):
    """只有低頻的一記悶響。完全沒有高頻，所以不可能尖銳"""
    n = int(SR * dur); t = np.arange(n) / SR
    x = np.sin(2 * np.pi * (f0 + 45 * np.exp(-t * 16)) * t) * np.exp(-t * 5.5)
    x += lp2(np.random.randn(n), 180) * np.exp(-t * 20) * 0.5
    return lp2(x, 220) * amp

# ── 人聲 ──────────────────────────────────────────────────────────────
def tts(key, cfg):
    """向 edge-tts 要一段語音，存成 tools/voice/（已存在就直接用）"""
    # 檔名帶上台詞與語氣參數，改了台詞或語速音高才不會沿用舊的快取
    word = re.sub(r'[^0-9A-Za-z\u4e00-\u9fff]', '', cfg['text'])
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
    sys.exit(f'{key} 的語音抓不下來，請確認網路；或用 --no-voice 先只做音效')

def load_audio(path):
    """用 ffmpeg 解成 44100 Hz 單聲道浮點陣列"""
    raw = subprocess.run([FF, '-v', 'quiet', '-i', str(path), '-f', 'f32le',
                          '-ac', '1', '-ar', str(SR), '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64).copy()

def trim(x, thr=0.02, pad=0.01):
    """切掉頭尾的靜音（edge-tts 前後會留一大段空白）"""
    a = np.abs(x); idx = np.where(a > a.max() * thr)[0]
    if len(idx) == 0: return x
    return x[max(0, idx[0] - int(SR * pad)):min(len(x), idx[-1] + int(SR * pad))]

def speak(path, gain):
    x = trim(load_audio(path))
    x = x - lowpass(x, VOICE_LOCUT)
    x = norm(reverb(x, 1.1, VOICE_ROOM), gain)
    f = int(SR * 0.005); x[:f] *= np.linspace(0, 1, f)      # 淡入避免爆音
    return x

def layer(base, voice, delay, sfx_level):
    """音效只是鋪底、人聲是主角。讓音樂退開的部分由遊戲負責（duckMus）"""
    d = int(SR * delay); n = max(len(base), d + len(voice))
    out = np.zeros(n); out[:len(base)] += base * sfx_level
    out[d:d + len(voice)] += voice
    return out

# ── 音效 ──────────────────────────────────────────────────────────────
np.random.seed(7)  # 固定亂數，重跑結果一樣
hits = {}

# 1) 等一下！：一記低頻悶響。音樂與雨聲同時被壓掉，安靜本身就是最強的「停」
hits['stop'] = thump(52, 1.3, 1.0)

# 2) 抓到了！：背景音樂同一台鋼琴，C 大調五聲音階上行三音（C5 D5 E5），加高八度的音樂盒疊音
D = 2.2; n = int(SR * D); out = np.zeros(n)
for i, m in enumerate([72, 74, 76]):
    x = piano(m, .30, 1.9); s = int(SR * .085 * i); out[s:s + len(x)] += x[:n - s]
    b = tone(440 * 2 ** ((m + 12 - 69) / 12), len(x) / SR) * np.exp(-np.arange(len(x)) / SR * 4.5) * .07
    out[s:s + len(b)] += b[:n - s]
hits['catch'] = reverb(lp2(out, 2800), 1.1, .30)

# 3) 欸？：同一台鋼琴，兩音下行（E4→C4）加一個低音，像鬆開踏板的洩氣感
D = 2.0; n = int(SR * D); out = np.zeros(n)
for i, m in enumerate([64, 60]):
    x = piano(m, .26, 1.7); s = int(SR * .17 * i); out[s:s + len(x)] += x[:n - s]
x = piano(45, .18, 1.9); out[:len(x)] += x[:n]
hits['oops'] = reverb(lp2(out, 2000), 1.0, .28)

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
        v = speak(tts(key, cfg), cfg['gain'])
        save(key + '_voice', v)                      # 單獨的人聲，方便試聽
        mix = layer(mix, v, cfg['delay'], cfg['sfx'])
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

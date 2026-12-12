# 預先製作遊戲音效：等一下（喊停）、抓到了、咦（喊錯）、後日談翻頁
import numpy as np, wave, subprocess
SR=44100
def env(n,a=0.005,d=0.3):
    t=np.arange(n)/SR; e=np.minimum(1,t/a)*np.exp(-t/d); return e
def tone(f,dur,typ='saw',det=0.0):
    t=np.arange(int(SR*dur))/SR
    ph=2*np.pi*f*t*(1+det)
    if typ=='sine': return np.sin(ph)
    if typ=='tri': return 2/np.pi*np.arcsin(np.sin(ph))
    # 加法鋸齒波（限制泛音避免刺耳）
    s=np.zeros_like(t)
    for k in range(1,14):
        if f*k>9000: break
        s+=np.sin(ph*k)/k
    return s*0.6
def lowpass(x,fc):
    a=np.exp(-2*np.pi*fc/SR); y=np.zeros_like(x); p=0
    for i,v in enumerate(x): p=(1-a)*v+a*p; y[i]=p
    return y
def reverb(x,sec=1.2,mix=.28):
    n=int(SR*sec); ir=np.random.randn(n)*np.exp(-np.arange(n)/SR*4.5); ir/=np.abs(ir).sum()/6
    w=np.convolve(x,ir); out=np.zeros(len(w)); out[:len(x)]+=x; return out*(1-mix)+w*mix
def save(name,x):
    x=x/np.max(np.abs(x))*0.89
    with wave.open(name+'.wav','wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(SR);w.writeframes((x*32767).astype(np.int16).tobytes())
    subprocess.run(['ffmpeg','-y','-loglevel','error','-i',name+'.wav','-ac','1','-ar','44100','-b:a','80k',name+'.mp3'],check=True)
# 用法：python tools/make_sfx.py（需 numpy 與 ffmpeg），產生 stop/catch/oops/chime 的 .wav 與 .mp3
np.random.seed(7)  # 固定亂數，重跑結果一樣
# 1) 等一下！：低頻重擊＋噪音爆裂＋不和諧銅管刺擊
D=1.1;n=int(SR*D);t=np.arange(n)/SR
boom=np.sin(2*np.pi*(55+90*np.exp(-t*18))*t)*np.exp(-t*5)*1.2
crack=lowpass(np.random.randn(n),3500)*np.exp(-t*28)*1.4
stab=sum(tone(f,D,'saw',d) for f,d in [(196,0),(233.1,.003),(293.7,-.002),(370,.004),(392,0)])
stab=lowpass(stab,2600)*env(n,.004,.22)*0.55
hit=boom+crack+stab
save('stop',reverb(hit,1.0,.25))
# 2) 抓到了！：上行琶音＋明亮和弦
D=1.2;n=int(SR*D);out=np.zeros(n)
for i,f in enumerate([523.3,659.3,784,1046.5]):
    s=int(SR*i*0.07);m=n-s;seg=tone(f,m/SR,'tri')[:m];seg=seg*env(len(seg),.003,.35)
    out[s:s+len(seg)]+=seg*0.5
ch=sum(tone(f,D,'saw')[:n] for f in [523.3,659.3,784,1046.5]);out+=lowpass(ch,4000)*env(n,.01,.5)*0.25
out+=lowpass(np.random.randn(n),6000)*np.exp(-np.arange(n)/SR*40)*0.3
save('catch',reverb(out,1.2,.3))
# 3) 咦？：洩氣下滑音
D=0.9;n=int(SR*D);t=np.arange(n)/SR
f=330*np.exp(-t*1.4);ph=2*np.cumsum(np.pi*f/SR)
wah=(np.sin(ph)+0.4*np.sin(2*ph)+0.2*np.sin(3*ph))*np.minimum(1,t/0.02)*np.exp(-t*2.2)
wah*=1+0.25*np.sin(2*np.pi*7*t)
save('oops',reverb(lowpass(wah,2000),.6,.15))
# 4) 後日談：柔和鐘聲
D=1.6;n=int(SR*D);t=np.arange(n)/SR
bell=sum(np.sin(2*np.pi*f*t)*a*np.exp(-t*dec) for f,a,dec in [(880,1,2.2),(1320,.4,3),(1760,.25,4),(2637,.12,6)])
save('chime',reverb(bell*np.minimum(1,t/0.004),1.4,.3))

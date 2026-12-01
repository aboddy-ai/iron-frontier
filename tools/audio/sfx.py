# Iron Frontier sound effects, synthesized from scratch.
import numpy as np, os, json, subprocess, wave
from scipy.signal import butter, sosfilt, fftconvolve
SR = 44100; R = np.random.default_rng(11); OUT = os.path.join(os.environ.get('AUDIO_OUT', 'build/audio'), 'sfx'); os.makedirs(OUT, exist_ok=True)
def t_(d): return np.arange(int(d*SR))/SR
def nz(d): return R.uniform(-1, 1, int(d*SR))
def lp(x, f, o=2): return sosfilt(butter(o, min(f, SR*.45), 'low', fs=SR, output='sos'), x)
def hp(x, f, o=2): return sosfilt(butter(o, f, 'high', fs=SR, output='sos'), x)
def bp(x, a, b, o=2): return sosfilt(butter(o, [a, min(b, SR*.45)], 'band', fs=SR, output='sos'), x)
def ex(d, k): return np.exp(-t_(d)*k)
def sweep(f0, f1, d, kind='sin', curve=1.):
    t = t_(d); f = f0+(f1-f0)*(t/d)**curve; ph = 2*np.pi*np.cumsum(f)/SR
    return np.sin(ph) if kind == 'sin' else (2*((ph/(2*np.pi)) % 1)-1 if kind == 'saw' else np.sign(np.sin(ph)))
def att(x, a=.002): n = int(a*SR); x[:n] *= np.linspace(0, 1, n); return x
def pad(x, d): return np.concatenate([x, np.zeros(max(0, int(d*SR)-len(x)))])
def mixs(*xs):
    n = max(len(x) for x in xs); o = np.zeros(n)
    for x in xs: o[:len(x)] += x
    return o
def room(x, d=.8, k=6, amt=.25):
    ir = lp(nz(d), 4000)*ex(d, k); ir /= np.abs(ir).sum()/6; return x+fftconvolve(x, ir)[:len(x)]*amt

def thump(f0, f1, d, k): return sweep(f0, f1, d, curve=.4)*ex(d, k)
def explosion(size):
    d = {'s': .7, 'm': 1.2, 'l': 2.0, 'b': 2.8}[size]; g = {'s': .6, 'm': .8, 'l': 1., 'b': 1.}[size]
    body = thump(110 if size == 's' else 80, 30, d, 4 if size != 'b' else 2.5)
    crack = hp(nz(.05), 1500)*ex(.05, 60)
    rumble = lp(nz(d), 600 if size != 's' else 1400)*ex(d, 3.2 if size in 'lb' else 5)
    mid = bp(nz(d), 300, 2500)*ex(d, 9)
    deb = np.zeros(int(d*SR))
    if size in 'lb':
        for _ in range(26):
            i = int(R.uniform(.15, d*.8)*SR); n = int(.012*SR)
            if i+n < len(deb): deb[i:i+n] += hp(nz(.012), 3000)*ex(.012, 300)*R.uniform(.1, .35)*np.exp(-i/SR*2)
    x = mixs(body*1.1, crack*.5, rumble*1.3, mid*.6, deb)
    return np.tanh(room(x, 1.2, 4, .3)*1.6)*g*.8
def gun(kind):
    if kind == 'rifle':
        x = mixs(bp(nz(.09), 900, 5000)*ex(.09, 45), thump(400, 120, .06, 60)*.4); return np.tanh(att(room(x, .3, 18, .2))*2)*.55
    if kind == 'mg':
        x = mixs(bp(nz(.06), 1500, 7000)*ex(.06, 60), thump(600, 200, .04, 80)*.3); return np.tanh(att(x)*2.2)*.45
    if kind == 'cannon':
        x = mixs(thump(160, 45, .7, 7)*1.2, lp(nz(.5), 1800)*ex(.5, 10), hp(nz(.04), 2000)*ex(.04, 70)*.6); return np.tanh(room(x, 1, 5, .3)*2)*.75
    if kind == 'bigcannon':
        x = mixs(thump(120, 32, 1.0, 5)*1.3, lp(nz(.8), 1200)*ex(.8, 6), hp(nz(.05), 1800)*ex(.05, 50)*.7); return np.tanh(room(x, 1.3, 4, .35)*2.2)*.8
    if kind == 'missile':
        d = .7; w = nz(d); x = np.zeros_like(w); seg = 1024
        for i in range(0, len(w), seg):
            k = i/len(w); x[i:i+seg] = bp(w[i:i+seg+512], 600+2500*k, 2200+5000*k)[:len(x[i:i+seg])]
        e = np.minimum(t_(d)/.03, 1)*ex(d, 3.5); return np.tanh(mixs(x*e*1.4, thump(220, 90, .15, 25)*.5)*1.5)*.5
    if kind == 'arty':
        x = mixs(thump(90, 28, 1.4, 3.5)*1.4, lp(nz(1.2), 900)*ex(1.2, 4)); x = room(x, 1.8, 2.5, .45); return np.tanh(x*2)*.8
    if kind == 'laser':
        d = .5; a = sweep(2200, 260, d, 'saw', .6); b = sweep(2210, 255, d, 'saw', .6)
        x = mixs(lp((a+b)*.5, 5000)*ex(d, 6), sweep(5000, 1200, .08)*ex(.08, 40)*.4)
        return np.tanh(room(x, .6, 8, .3)*1.4)*.42
def tick():
    x = mixs(hp(nz(.03), 2500)*ex(.03, 90), sweep(3200, 1800, .05)*ex(.05, 50)*.25); return x*.35
def chime(notes, d=.18, gap=.09, bright=1.):
    out = np.zeros(int((gap*len(notes)+d+.4)*SR))
    for i, m in enumerate(notes):
        f = 440*2**((m-69)/12); t = t_(d+.4); s = (np.sin(2*np.pi*f*t)+.3*np.sin(2*np.pi*f*2*t)*bright+.12*np.sin(2*np.pi*f*3*t))*np.exp(-t*7)
        i0 = int(i*gap*SR); out[i0:i0+len(s)] += s
    return room(out, .7, 6, .25)*.32
def radio_blip(f=1200, d=.07):
    x = np.sign(np.sin(2*np.pi*f*t_(d)))*.5; x = bp(x, 600, 3500)*np.minimum(1, t_(d)/.004)*ex(d, 20)
    return mixs(x, hp(nz(.02), 3000)*ex(.02, 120)*.2)*.45
def klaxon():
    out = np.zeros(int(1.3*SR))
    for i, f in enumerate([660, 520, 660, 520]):
        s = sweep(f, f, .28, 'saw'); s = lp(s, 2600)*np.minimum(1, t_(.28)/.01)*np.minimum(1, (.28-t_(.28))/.03); i0 = int(i*.3*SR); out[i0:i0+len(s)] += s
    return np.tanh(room(out, .8, 5, .3)*1.6)*.35
def clank(n=2):
    out = np.zeros(int(.9*SR))
    for k in range(n):
        f = R.uniform(300, 520); t = t_(.5)
        s = sum(a*np.sin(2*np.pi*f*r*t)*np.exp(-t*kk) for r, a, kk in [(1, .5, 14), (2.4, .3, 20), (4.1, .2, 28)]) + bp(nz(.5), 800, 5000)*np.exp(-t*40)
        i0 = int(k*.22*SR); out[i0:i0+len(s)] += s*.5
    return room(out, .6, 7, .3)*.55
def hydraulic(d=1.4):
    h = bp(nz(d), 500, 3000)*np.sin(np.pi*np.minimum(1, t_(d)/d))**.6*.5
    m = sweep(70, 140, d, 'saw')*.25; m = lp(m, 500)*np.sin(np.pi*t_(d)/d)
    return mixs(h+m, pad(clank(1)*1.2, .1), np.concatenate([np.zeros(int((d-.3)*SR)), clank(2)]))*.6
def thunder():
    d = 3.; x = mixs(lp(nz(d), 300)*ex(d, 1.3)*1.6, hp(nz(.15), 1200)*ex(.15, 25)*.8)
    for _ in range(6):
        i = int(R.uniform(.05, 1.2)*SR); b = lp(nz(.4), 700)*ex(.4, 8); x[i:i+len(b)] += b*.7
    return np.tanh(room(x, 2, 2, .4)*1.4)*.7
def ice_crack():
    out = np.zeros(int(1.2*SR))
    for _ in range(14):
        i = int(R.uniform(0, .9)*SR); s = hp(nz(.03), 2500)*ex(.03, 140)*R.uniform(.3, 1); out[i:i+len(s)] += s
    out += sweep(1800, 300, 1.2)*ex(1.2, 3)*.08
    return room(out, .9, 5, .4)*.55
def whistle():
    d = 1.8; return lp(sweep(2600, 700, d, curve=1.6), 4000)*np.minimum(1, t_(d)/.2)*.25
def cash():
    return mixs(chime([88, 93], .12, .06, 1.6), hp(nz(.04), 4000)*ex(.04, 80)*.2)
def power_down():
    d = 1.1; return np.tanh(lp(sweep(500, 90, d, 'saw', .7), 1200)*ex(d, 2.5)*1.4)*.35
def horn():
    d = .5; x = sum(np.sign(np.sin(2*np.pi*f*t_(d))) for f in (311, 370)); return lp(x*.3, 1800)*np.minimum(1, t_(d)/.02)*np.minimum(1, (d-t_(d))/.06)*.5
def place():
    return mixs(thump(180, 60, .35, 12)*.6, clank(2)*.8, hp(nz(.25), 1200)*ex(.25, 14)*.25)
def ui_click(): return mixs(sweep(1800, 1200, .03)*ex(.03, 120), hp(nz(.01), 4000)*ex(.01, 300)*.3)*.35
def zone_warn():
    return mixs(*(np.concatenate([np.zeros(int(i*.45*SR)), lp(sweep(220, 220, .35, 'saw'), 900)*np.minimum(1, t_(.35)/.02)*ex(.35, 3)]) for i in range(3)))*.4

SFX = {
  'rifle': lambda: gun('rifle'), 'mg': lambda: gun('mg'), 'cannon': lambda: gun('cannon'), 'bigcannon': lambda: gun('bigcannon'),
  'missile': lambda: gun('missile'), 'arty': lambda: gun('arty'), 'laser': lambda: gun('laser'), 'tick': tick,
  'expl_s': lambda: explosion('s'), 'expl_m': lambda: explosion('m'), 'expl_l': lambda: explosion('l'), 'expl_b': lambda: explosion('b'),
  'build_done': lambda: chime([72, 76, 79, 84]), 'unit_ready': lambda: mixs(radio_blip(1300), pad(np.zeros(1), .08), np.concatenate([np.zeros(int(.09*SR)), radio_blip(1700)])),
  'select': lambda: radio_blip(1500, .05), 'ack': lambda: mixs(radio_blip(1100, .05), np.concatenate([np.zeros(int(.07*SR)), radio_blip(1400, .05)])),
  'alert': klaxon, 'place': place, 'deploy': hydraulic, 'sell': cash, 'crate': lambda: chime([76, 81, 84, 88, 93], .14, .06, 1.4),
  'thunder': thunder, 'ice': ice_crack, 'whistle': whistle, 'power_down': power_down, 'horn': horn, 'click': ui_click, 'zone': zone_warn,
  'error': lambda: lp(sweep(240, 180, .25, 'saw'), 900)*ex(.25, 6)*.35,
}
if __name__ == '__main__':
    meta = {}
    for k, f in SFX.items():
        x = np.asarray(f(), float); x = x/max(1, np.abs(x).max()/.95)
        fn = f'{OUT}/{k}.wav'; w = wave.open(fn, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x*32767).astype('<i2').tobytes()); w.close()
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', fn, '-ac', '1', '-b:a', '80k', f'{OUT}/{k}.mp3'], check=True); os.remove(fn)
        meta[k] = round(len(x)/SR, 2); print(k, meta[k], 's', 'peak', round(20*np.log10(np.abs(x).max()+1e-9), 1))
    json.dump(meta, open(f'{OUT}/sfx.json', 'w'))

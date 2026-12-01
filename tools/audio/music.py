# Iron Frontier original soundtrack, synthesized from scratch with numpy/scipy.
# Renders loopable stems (calm + combat) per battle track, a menu theme and stingers.
import numpy as np, os, json, subprocess, sys
from scipy.signal import butter, sosfilt, fftconvolve
SR = 44100
rng = np.random.default_rng(7)
OUT = os.environ.get('AUDIO_OUT', 'build/audio'); os.makedirs(OUT, exist_ok=True)

def mf(m): return 440.0 * 2 ** ((m - 69) / 12)
def lp(x, f, o=2): return sosfilt(butter(o, min(f, SR*.45), 'low', fs=SR, output='sos'), x)
def hp(x, f, o=2): return sosfilt(butter(o, f, 'high', fs=SR, output='sos'), x)
def bp(x, a, b, o=2): return sosfilt(butter(o, [a, min(b, SR*.45)], 'band', fs=SR, output='sos'), x)
def t_(d): return np.arange(int(d*SR)) / SR
def saw(f, d, ph=0.):
    t = t_(d); return 2 * ((t*f + ph) % 1) - 1
def sq(f, d, pw=.5):
    t = t_(d); return np.where((t*f) % 1 < pw, 1., -1.)
def sine(f, d): return np.sin(2*np.pi*f*t_(d))
def noise(d): return rng.uniform(-1, 1, int(d*SR))
def env(d, a=.005, dec=.1, s=.6, r=.1, hold=None):
    n = int(d*SR); e = np.zeros(n); t = np.arange(n)/SR
    hold = d - r if hold is None else hold
    a_ = t < a; e[a_] = t[a_]/a
    dmask = (t >= a) & (t < a+dec); e[dmask] = 1 - (1-s)*(t[dmask]-a)/dec
    smask = (t >= a+dec) & (t < hold); e[smask] = s
    rmask = t >= hold; e[rmask] = s*np.maximum(0, 1-(t[rmask]-hold)/max(r, 1e-4))
    return e
def expd(d, k): return np.exp(-t_(d)*k)

# ---------- instruments (mono) ----------
def kick(d=.5, hard=1.):
    t = t_(d); f = 46 + 130*np.exp(-t*32); ph = 2*np.pi*np.cumsum(f)/SR
    x = np.sin(ph)*np.exp(-t*6.5); x[:int(.004*SR)] += noise(.004)*.6
    return np.tanh(x*(1.6+hard))*.9
def snare(d=.35):
    t = t_(d); tone = np.sin(2*np.pi*185*t)*np.exp(-t*28)*.55 + np.sin(2*np.pi*330*t)*np.exp(-t*40)*.2
    n = bp(noise(d), 1400, 7500)*np.exp(-t*15)
    return np.tanh((tone+n*1.1)*1.6)*.75
def hat(d=.06, open_=False):
    n = hp(noise(d), 7200, 4); return n*np.exp(-t_(d)*(11 if open_ else 70))*.35
def tom(f=120, d=.5):
    t = t_(d); fr = f*(1+.6*np.exp(-t*18)); return np.sin(2*np.pi*np.cumsum(fr)/SR)*np.exp(-t*7)*.8
def timpani(m, d=1.8):
    f = mf(m); t = t_(d); x = (np.sin(2*np.pi*f*t)+.5*np.sin(2*np.pi*f*1.5*t)+.25*np.sin(2*np.pi*f*1.98*t))*np.exp(-t*2.4)
    x[:int(.02*SR)] += lp(noise(.02), 900)*.5; return x*.7
def anvil(f=420, d=1.2):
    t = t_(d); x = sum(a*np.sin(2*np.pi*f*r*t)*np.exp(-t*k) for r, a, k in [(1, .5, 4), (2.76, .35, 6), (5.4, .25, 9), (8.93, .15, 14)])
    x[:int(.01*SR)] += hp(noise(.01), 2000); return x*.5
def bass(m, d, drive=1.5, cut=700, sub=.6):
    f = mf(m); x = (saw(f, d)+saw(f*1.007, d, .3))*.5; x = lp(x, cut, 2)+sub*sine(f/2 if m > 40 else f, d)
    return np.tanh(x*drive)*env(d, .004, .08, .8, .05)*.6
def pad(ms, d, cut=1400, att=.6):
    out = np.zeros(int(d*SR))
    for m in ms:
        f = mf(m)
        for det in (-.11, 0, .09): out += saw(f*2**(det/12), d, rng.random())
    out = lp(out/len(ms)/3, cut, 2); return out*env(d, att, .3, .85, min(.8, d*.4))*.55
def pluck(m, d=.22, cut=2600):
    f = mf(m); x = sq(f, d, .3)*.6+saw(f*1.003, d)*.4; bright = lp(x, cut); dark = lp(x, 500)
    e = expd(d, 16); return (bright*e+dark*(1-e))*expd(d, 9)*.45
def lead(m, d, vib=True):
    f = mf(m); t = t_(d); fm = f*(1+(.004*np.sin(2*np.pi*5.5*t)*np.clip(t*3, 0, 1) if vib else 0))
    ph = np.cumsum(fm)/SR; x = (2*(ph % 1)-1)*.55+np.where((ph*1.005) % 1 < .5, .45, -.45)
    x = lp(x, 3000, 2); return np.tanh(x*1.4)*env(d, .01, .1, .75, .08)*.42
def brass(ms, d, swell=.12):
    out = np.zeros(int(d*SR))
    for m in ms:
        for det in (-.07, -.02, .03, .08): out += saw(mf(m)*2**(det/12), d, rng.random())
    out /= len(ms)*4; bright = lp(out, 2600); dark = lp(out, 600)
    fe = np.clip(t_(d)/swell, 0, 1)*np.exp(-t_(d)*1.2)
    return np.tanh((bright*fe+dark*(1-fe))*2.2)*env(d, swell*.6, .2, .75, .15)*.5
def riser(d):
    t = t_(d); n = noise(d); x = np.zeros_like(n); seg = int(.05*SR)
    for i in range(0, len(n), seg):
        k = i/len(n); x[i:i+seg] = bp(n[i:i+seg+256], 300+5000*k**2, 900+9000*k**2)[:len(x[i:i+seg])]
    return x*(t/d)**2*.35
def boom(d=2.):
    t = t_(d); f = 30+50*np.exp(-t*6); return np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*2.2)*.9

# ---------- arrangement helpers ----------
class Track:
    def __init__(s, bpm, bars, beats=4):
        s.bpm = bpm; s.beat = 60/bpm; s.bar = s.beat*beats; s.L = s.bar*bars; s.n = int(round(s.L*SR))
        s.st = {}
    def buf(s, name):
        if name not in s.st: s.st[name] = np.zeros((s.n, 2))
        return s.st[name]
    def put(s, name, x, at, pan=0., gain=1.):
        b = s.buf(name); i = int(round(at*SR)) % s.n; l = np.cos((pan+1)*np.pi/4)*gain; r = np.sin((pan+1)*np.pi/4)*gain
        n = len(x); end = i+n
        if end <= s.n: b[i:end, 0] += x*l; b[i:end, 1] += x*r
        else:
            k = s.n-i; b[i:, 0] += x[:k]*l; b[i:, 1] += x[:k]*r; rest = x[k:]
            while len(rest): m = min(len(rest), s.n); b[:m, 0] += rest[:m]*l; b[:m, 1] += rest[:m]*r; rest = rest[m:]
def circ_conv(x, ir):  # circular (loop-seamless) convolution per channel
    n = len(x); out = np.zeros_like(x)
    for c in range(2):
        y = fftconvolve(x[:, c], ir[:, c]); full = y[:n].copy(); tail = y[n:]
        while len(tail): m = min(len(tail), n); full[:m] += tail[:m]; tail = tail[m:]
        out[:, c] = full
    return out
def make_ir(d=2.4, damp=3000):
    t = t_(d); ir = np.stack([lp(noise(d), damp)*np.exp(-t*2.6), lp(noise(d), damp)*np.exp(-t*2.6)], 1)
    ir[:int(.012*SR)] *= np.linspace(0, 1, int(.012*SR))[:, None]; return ir/np.abs(ir).sum(0)*18
IR = make_ir()
def delay_circ(x, dt, fb=.35, mix=.3, n=4):
    out = x.copy(); k = int(dt*SR)
    for i in range(1, n+1): out += np.roll(x[:, ::-1] if i % 2 else x, k*i, 0)*(fb**i)*mix/fb
    return out
def sidechain(x, tr, beats_kick, depth=.45):
    g = np.ones(tr.n); rel = int(tr.beat*.6*SR); curve = 1-depth*np.exp(-np.linspace(0, 5, rel))
    for b in beats_kick:
        i = int(b*tr.beat*SR) % tr.n; e = min(tr.n, i+rel); g[i:e] = np.minimum(g[i:e], curve[:e-i])
    return x*g[:, None]

def mixdown(tr, groups, rev_send, sc=None):
    out = {}
    for stem, names in groups.items():
        m = np.zeros((tr.n, 2)); wet = np.zeros((tr.n, 2))
        for nm in names:
            if nm not in tr.st: continue
            x = tr.st[nm]
            if sc and nm in sc[1]: x = sidechain(x, tr, sc[0])
            m += x; wet += x*rev_send.get(nm, 0)
        if wet.any(): m += circ_conv(wet, IR)
        out[stem] = m
    return out

def export(name, stems, tr, pre=.5):
    full = sum(stems.values()); peak = np.abs(full).max(); rms = np.sqrt((full**2).mean())
    g = min(.2/max(rms, 1e-6), .89/peak*1.25)
    info = {}
    for sname, x in stems.items():
        gg = g
        if sname == 'calm':
            r = np.sqrt(((x*g)**2).mean()); gg = g*min(10**((-18.5-20*np.log10(r+1e-9))/20), .85/(np.abs(x*g).max()+1e-9)*1.2)
        y = np.tanh(x*gg*1.05)/1.05
        k = int(pre*SR); padded = np.concatenate([y[-k:], y, y[:k]], 0)
        fn = f'{name}_{sname}'; wav = f'{OUT}/{fn}.wav'
        import wave
        w = wave.open(wav, 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(padded, -1, 1)*32767).astype('<i2').tobytes()); w.close()
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', wav, '-codec:a', 'libmp3lame', '-b:a', '112k', f'{OUT}/{fn}.mp3'], check=True)
        os.remove(wav)
        info[sname] = {'file': f'{fn}.mp3', 'loopStart': pre, 'loopEnd': pre+tr.L}
        mx = np.abs(y).max(); print(f'  {fn}: peak {20*np.log10(mx+1e-9):.1f} dBFS  rms {20*np.log10(np.sqrt((y**2).mean())+1e-9):.1f} dBFS')
    return info

def chord(root, kind='m'):
    return [root, root+(3 if kind == 'm' else 4), root+7]

# ================= TRACKS (original compositions) =================
def steel_rain():  # 128 BPM, E minor, industrial drive
    tr = Track(128, 32); B = tr.beat; bar = tr.bar
    prog = [(52, 'm'), (48, 'M'), (50, 'M'), (47, 'M')]  # Em  C  D  B
    progB = [(45, 'm'), (48, 'M'), (52, 'm'), (47, 'M')]  # Am C Em B
    riff = [0, 0, 7, 0, 10, 0, 7, 5, 0, 0, 7, 0, 12, 10, 7, 5]  # 16ths, semitones above root (original)
    lead_a = [(0, 64, 1.5), (1.5, 67, .5), (2, 71, 1), (3, 69, 1), (4, 67, 1.5), (5.5, 66, .5), (6, 64, 2),
              (8, 64, 1.5), (9.5, 67, .5), (10, 72, 1), (11, 71, 1), (12, 69, 1), (13, 71, .5), (13.5, 69, .5), (14, 66, 2)]
    kick_beats = []
    for b in range(32):
        sec = 'B' if 16 <= b < 24 else 'A'; root, kind = (progB if sec == 'B' else prog)[b % 4]; t0 = b*bar
        tr.put('pad', pad([x+12 for x in chord(root, kind)], bar*1.02, 1300, .4), t0, gain=.8)
        for i in range(8):  # calm bass 8ths
            tr.put('bass8', bass(root-12, B*.45, 1.2, 520), t0+i*B/2, gain=.7)
        for i in range(8): tr.put('hat', hat(.05), t0+i*B/2+B/4, pan=.3, gain=.9 if i % 2 else .6)
        if b % 2 == 0:
            for i, s in enumerate([0, 7, 12, 15, 12, 7]): tr.put('arp', pluck(root+24+s, .2), t0+i*B*2/3, pan=-.35, gain=.55)
        if b % 8 == 7: tr.put('metal', anvil(380, 1.3), t0+bar-B, pan=.25, gain=.5)
        # combat layer
        if b >= 2 or True:
            pat = [0, 2.5, 3] if b % 4 != 3 else [0, 1.5, 2, 2.5, 3, 3.5]
            for k in pat: tr.put('kick', kick(), t0+k*B, gain=1.); kick_beats.append(b*4+k)
            for k in (1, 3): tr.put('snare', snare(), t0+k*B, gain=.9)
            if b % 4 == 3: [tr.put('tom', tom(150-i*18), t0+3*B+i*B/4, pan=-.4+i*.25, gain=.7) for i in range(4)]
            for i in range(16): tr.put('drvbass', bass(root-12+riff[i] if i % 4 else root-12, B*.23, 2.6, 1100, .3), t0+i*B/4, gain=.55)
            for i in range(16): tr.put('hat16', hat(.035), t0+i*B/4, pan=-.25, gain=.45 if i % 2 else .3)
            if sec == 'A' and b >= 8:
                for (tt, m, d) in lead_a:
                    if (b % 2)*8 <= tt < (b % 2)*8+8: tr.put('lead', lead(m, d*B*.95), t0+(tt-(b % 2)*8)*B, pan=.1, gain=.75)
            if sec == 'B': tr.put('brass', brass([x+12 for x in chord(root, kind)], B*1.5), t0, gain=.8); tr.put('brass', brass([x+12 for x in chord(root, kind)], B*.6), t0+2.5*B, gain=.6)
        if b == 31: tr.put('riser', riser(bar), t0, gain=.9)
    groups = {'calm': ['pad', 'bass8', 'hat', 'arp', 'metal'], 'combat': ['kick', 'snare', 'tom', 'drvbass', 'hat16', 'lead', 'brass', 'riser']}
    st = mixdown(tr, groups, {'pad': .25, 'arp': .4, 'metal': .6, 'snare': .18, 'lead': .3, 'brass': .3, 'tom': .2},
                 sc=(kick_beats, ['pad', 'bass8', 'drvbass', 'arp']))
    return tr, st

def ore_line():  # 120 BPM, A minor, darker electro with arps
    tr = Track(120, 32); B = tr.beat; bar = tr.bar
    prog = [(45, 'm'), (41, 'M'), (43, 'M'), (40, 'm')]  # Am F G Em
    progB = [(41, 'M'), (43, 'M'), (45, 'm'), (45, 'm')]
    arp = [0, 12, 7, 12, 3, 12, 7, 15]
    mel = [(0, 69, 1), (1, 72, 1), (2, 76, 2), (4, 74, 1), (5, 72, .5), (5.5, 71, .5), (6, 69, 2)]
    kb = []
    for b in range(32):
        sec = 'B' if 16 <= b < 24 else 'A'; root, kind = (progB if sec == 'B' else prog)[b % 4]; t0 = b*bar
        tr.put('pad', pad([x+12 for x in chord(root, kind)]+[root+24], bar, 1100, .8), t0, gain=.8)
        tr.put('sub', bass(root-12, bar*.95, 1.0, 300, 1.), t0, gain=.6)
        for i in range(16): tr.put('arp', pluck(root+24+arp[i % 8], .18, 1800+900*(b % 4)), t0+i*B/4, pan=(-.4 if i % 2 else .4), gain=.42)
        if b % 4 == 0: tr.put('metal', anvil(300, 1.6), t0, pan=-.3, gain=.35)
        for k in range(4): tr.put('kick', kick(.45, .6), t0+k*B); kb.append(b*4+k)
        for k in (1, 3): tr.put('snare', snare(), t0+k*B, gain=.75)
        for i in range(8): tr.put('hat', hat(.08, i % 2 == 1), t0+i*B/2, pan=.3, gain=.55 if i % 2 else .3)
        for i in range(8): tr.put('drvbass', bass(root-12+(7 if i in (3, 6) else 0), B*.45, 2.8, 900, .2), t0+i*B/2+B/4, gain=.55)
        if sec == 'B' or b >= 24:
            for (tt, m, d) in mel:
                if b % 2 == 0: tr.put('lead', lead(m-(0 if sec == 'A' else 2), d*B*.95), t0+tt*B, pan=-.1, gain=.65)
        if b % 8 == 7: tr.put('tom', tom(110), t0+3.5*B, gain=.7)
        if b == 31: tr.put('riser', riser(bar), t0, gain=.8)
    groups = {'calm': ['pad', 'sub', 'arp', 'metal'], 'combat': ['kick', 'snare', 'hat', 'drvbass', 'lead', 'tom', 'riser']}
    st = mixdown(tr, groups, {'pad': .3, 'arp': .35, 'metal': .7, 'lead': .35, 'snare': .15}, sc=(kb, ['pad', 'sub', 'drvbass', 'arp']))
    return tr, st

def last_stand():  # 138 BPM, C# minor, urgent
    tr = Track(138, 32); B = tr.beat; bar = tr.bar
    prog = [(49, 'm'), (45, 'M'), (47, 'M'), (44, 'M')]  # C#m A B G#
    ost = [0, 3, 7, 3, 10, 7, 3, 7]
    hook = [(0, 73, .5), (.5, 76, .5), (1, 80, 1), (2, 78, .5), (2.5, 76, .5), (3, 75, 1), (4, 73, .75), (4.75, 75, .25), (5, 76, 1), (6, 71, 2)]
    kb = []
    for b in range(32):
        root, kind = prog[b % 4]; t0 = b*bar
        tr.put('pad', pad([x+12 for x in chord(root, kind)], bar, 1600, .25), t0, gain=.6)
        for i in range(8): tr.put('ost', pluck(root+12+ost[i], .16, 2200), t0+i*B/2, pan=.35, gain=.5)
        tr.put('timp', timpani(root-12), t0, gain=.7)
        if b % 2: tr.put('timp', timpani(root-12), t0+2.5*B, gain=.5)
        for k in (0, .75, 2, 2.75): tr.put('kick', kick(.4, 1.2), t0+k*B); kb.append(b*4+k)
        for k in (1, 3): tr.put('snare', snare(.3), t0+k*B, gain=.85)
        if b % 2: tr.put('snare', snare(.2), t0+3.75*B, gain=.4)
        for i in range(16): tr.put('drvbass', bass(root-12, B*.22, 3., 1300, .25), t0+i*B/4, gain=.5)
        for i in range(16): tr.put('hat', hat(.03), t0+i*B/4, pan=-.2, gain=.4 if i % 4 else .55)
        if b >= 8 and b % 2 == 0:
            for (tt, m, d) in hook: tr.put('lead', lead(m-12 if b < 16 else m, d*B*.95), t0+tt*B, gain=.7)
        if b % 4 == 3: tr.put('brass', brass([x+12 for x in chord(root, kind)], B*.4), t0+3*B, gain=.7); tr.put('brass', brass([x+12 for x in chord(root, kind)], B*.4), t0+3.5*B, gain=.7)
        if b == 31: tr.put('riser', riser(bar), t0, gain=.9)
    groups = {'calm': ['pad', 'ost', 'timp'], 'combat': ['kick', 'snare', 'drvbass', 'hat', 'lead', 'brass', 'riser']}
    st = mixdown(tr, groups, {'pad': .3, 'ost': .3, 'timp': .35, 'lead': .3, 'brass': .3, 'snare': .2}, sc=(kb, ['pad', 'drvbass', 'ost']))
    return tr, st

def frontier_dawn():  # menu theme, 84 BPM, D minor, cinematic
    tr = Track(84, 16); B = tr.beat; bar = tr.bar
    prog = [(50, 'm'), (46, 'M'), (41, 'M'), (48, 'M')]  # Dm Bb F C
    theme = [(0, 62, 2), (2, 65, 1), (3, 69, 1), (4, 67, 3), (7, 65, 1), (8, 64, 2), (10, 62, 1), (11, 64, 1), (12, 65, 4)]
    for b in range(16):
        root, kind = prog[b % 4]; t0 = b*bar
        tr.put('pad', pad([x+12 for x in chord(root, kind)]+[root], bar*1.05, 900, 1.2), t0, gain=.9)
        tr.put('sub', bass(root-12, bar, .8, 220, 1.), t0, gain=.55)
        tr.put('timp', timpani(root-12, 2.2), t0, gain=.6)
        if b % 2 == 1: [tr.put('timp', timpani(root-12, .6), t0+3*B+i*B/4, gain=.25+.08*i) for i in range(4)]
        for i in range(4): tr.put('pulse', pluck(root+24, .3, 1200), t0+i*B, pan=-.3, gain=.35)
        if b >= 4:
            half = (b % 4)*4
            for (tt, m, d) in theme:
                if half <= tt < half+4: tr.put('brass', brass([m, m-12] if b >= 8 else [m], d*B*.98, .25), t0+(tt-half)*B, gain=.75)
        if b % 4 == 3: tr.put('metal', anvil(250, 2.), t0+3*B, pan=.3, gain=.35)
        if b == 15: tr.put('riser', riser(bar)*.6, t0)
    st = mixdown(tr, {'full': ['pad', 'sub', 'timp', 'pulse', 'brass', 'metal', 'riser']}, {'pad': .35, 'brass': .4, 'timp': .45, 'pulse': .4, 'metal': .7})
    return tr, st

def stinger(win):
    d = 6.; n = int(d*SR); x = np.zeros((n, 2))
    def put(sig, at, g=1, pan=0):
        i = int(at*SR); e = min(n, i+len(sig)); l = np.cos((pan+1)*np.pi/4); r = np.sin((pan+1)*np.pi/4)
        x[i:e, 0] += sig[:e-i]*g*l; x[i:e, 1] += sig[:e-i]*g*r
    if win:
        seq = [([62, 66, 69], .0, .5), ([64, 67, 71], .5, .5), ([66, 69, 74], 1.0, 3.5)]
        for ch, at, d_ in seq: put(brass(ch, d_, .08), at, .9); put(timpani(38, 1.5), at, .7)
        put(anvil(520, 2.5), 1.0, .4, .3); put(boom(2.5), 1.0, .5)
    else:
        seq = [([62, 65, 69], .0, 1.2), ([58, 62, 65], 1.2, 1.2), ([57, 61, 64], 2.4, 3.)]
        for ch, at, d_ in seq: put(brass(ch, d_, .3), at, .8); put(timpani(38, 2.), at, .6)
        put(boom(3.), 2.4, .6)
    wet = np.stack([fftconvolve(x[:, c], IR[:, c])[:n] for c in range(2)], 1); y = x+wet*.35
    y = np.tanh(y/np.abs(y).max()*1.2)/1.05*.9
    fn = 'sting_' + ('victory' if win else 'defeat'); import wave
    w = wave.open(f'{OUT}/{fn}.wav', 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y*32767).astype('<i2').tobytes()); w.close()
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{OUT}/{fn}.wav', '-b:a', '112k', f'{OUT}/{fn}.mp3'], check=True); os.remove(f'{OUT}/{fn}.wav')
    return {'file': fn+'.mp3'}

if __name__ == '__main__':
    meta = {}
    for name, fn in [('menu', frontier_dawn), ('steel', steel_rain), ('ore', ore_line), ('stand', last_stand)]:
        print(name); tr, st = fn(); meta[name] = export(name, st, tr); meta[name]['bpm'] = tr.bpm
    meta['victory'] = stinger(True); meta['defeat'] = stinger(False)
    json.dump(meta, open(f'{OUT}/music.json', 'w'), indent=1)

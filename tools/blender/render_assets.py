# Iron Frontier asset renderer: procedural Blender models -> Cycles sprite sheets.
# usage: python render_assets.py <faction|ore> <outdir> [samples] [only,comma,list]
import bpy, bmesh, math, json, sys, os, time
from mathutils import Vector

EL = math.radians(60); SE = math.sin(EL); CE = math.cos(EL); K = 1 / SE
FAC = sys.argv[1]; OUT = sys.argv[2]; Q = int(sys.argv[3]) if len(sys.argv) > 3 else 48
ONLY = sys.argv[4].split(',') if len(sys.argv) > 4 and sys.argv[4] else None
os.makedirs(OUT, exist_ok=True)

STY = {
  'accord':    dict(wall=(.55,.60,.65), roof=(.74,.78,.82), sec=(.80,.83,.86), metal=(.30,.33,.37), glass=(.30,.85,1.0), bev=.028, helm=(.85,.88,.9)),
  'union':     dict(wall=(.20,.19,.18), roof=(.27,.26,.24), sec=(.15,.16,.17), metal=(.13,.14,.15), glass=(1.0,.62,.22), bev=.011, helm=(.10,.11,.10)),
  'syndicate': dict(wall=(.21,.21,.11), roof=(.29,.28,.16), sec=(.19,.21,.10), metal=(.16,.17,.12), glass=(.55,1.0,.30), bev=.018, helm=(.17,.19,.09)),
}

# ---------------- materials ----------------
def _inp(node, ident):
    for i in node.inputs:
        if i.identifier == ident: return i
    return node.inputs[ident]
def _out(node, ident):
    for o in node.outputs:
        if o.identifier == ident: return o
    return node.outputs[ident]

def M(name, col, metal=0., rough=.5, team=False, emit=0., ecol=(1,1,1), grime=.25, bump=.12, camo=False, tread=False, hazard=False, slats=False):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    if emit:
        b.inputs['Emission Color'].default_value = (*ecol, 1); b.inputs['Emission Strength'].default_value = emit
    tc = nt.nodes.new('ShaderNodeTexCoord')
    base = None
    if camo or hazard:
        tex = nt.nodes.new('ShaderNodeTexNoise' if camo else 'ShaderNodeTexWave')
        nt.links.new(tc.outputs['Object'], tex.inputs['Vector'])
        tex.inputs['Scale'].default_value = 7 if camo else 9
        if hazard: tex.bands_direction = 'DIAGONAL'
        ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.interpolation = 'CONSTANT'
        if camo:
            ramp.color_ramp.elements[0].color = (*col, 1); ramp.color_ramp.elements[1].position = .55
            ramp.color_ramp.elements[1].color = (col[0]*.55, col[1]*.6, col[2]*.5, 1)
        else:
            ramp.color_ramp.elements[0].color = (.02,.02,.02,1); ramp.color_ramp.elements[1].position = .5
            ramp.color_ramp.elements[1].color = (.85,.6,.04,1)
        nt.links.new(tex.outputs['Fac' if camo else 'Fac'], ramp.inputs['Fac'])
        base = ramp.outputs['Color']
    if grime > 0:
        nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 14; nz.inputs['Detail'].default_value = 6
        nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
        r = nt.nodes.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].position = .38; r.color_ramp.elements[0].color = (.5,.47,.42,1)
        r.color_ramp.elements[1].position = .7
        nt.links.new(nz.outputs['Fac'], r.inputs['Fac'])
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'
        _inp(mx, 'Factor_Float').default_value = grime
        if base is not None: nt.links.new(base, _inp(mx, 'A_Color'))
        else: _inp(mx, 'A_Color').default_value = (*col, 1)
        nt.links.new(r.outputs['Color'], _inp(mx, 'B_Color'))
        nt.links.new(_out(mx, 'Result_Color'), b.inputs['Base Color'])
    elif base is not None:
        nt.links.new(base, b.inputs['Base Color'])
    if bump > 0 or tread or slats:
        bp = nt.nodes.new('ShaderNodeBump')
        if tread or slats:
            wv = nt.nodes.new('ShaderNodeTexWave'); wv.inputs['Scale'].default_value = 26 if tread else 14
            wv.bands_direction = 'X' if tread else 'Z'
            nt.links.new(tc.outputs['Object'], wv.inputs['Vector']); nt.links.new(wv.outputs['Fac'], bp.inputs['Height'])
            bp.inputs['Strength'].default_value = .8
        else:
            n2 = nt.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 70
            nt.links.new(tc.outputs['Object'], n2.inputs['Vector']); nt.links.new(n2.outputs['Fac'], bp.inputs['Height'])
            bp.inputs['Strength'].default_value = bump
        bp.inputs['Distance'].default_value = .01
        nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    m['team'] = bool(team)
    return m

def materials(fac):
    S = STY[fac]
    return dict(
      team=M('team', (.80,.80,.80), metal=.2, rough=.36, team=True, grime=.16, bump=.05),
      teamgloss=M('teamgloss', (.8,.8,.82), metal=.35, rough=.12, team=True, grime=0, bump=0),
      sec=M('sec', S['sec'], metal=.25 if fac=='accord' else .45, rough=.32 if fac=='accord' else .55, grime=.3, bump=.1, camo=(fac=='syndicate')),
      metal=M('metal', S['metal'], metal=.85, rough=.42, grime=.3, bump=.08),
      dark=M('dark', (.025,.025,.028), metal=.4, rough=.55, grime=0, bump=0),
      rubber=M('rubber', (.025,.025,.025), rough=.85, grime=0, tread=True),
      glass=M('glass', (.02,.03,.04), rough=.06, emit=2.2, ecol=S['glass'], grime=0, bump=0),
      light=M('light', (1,1,.9), emit=8, ecol=(1,.93,.7), grime=0, bump=0),
      red=M('red', (1,.1,.05), emit=8, ecol=(1,.12,.05), grime=0, bump=0),
      cyan=M('cyan', (.4,.95,1), emit=9, ecol=(.35,.95,1), grime=0, bump=0),
      orange=M('orange', (1,.5,.1), emit=6, ecol=(1,.45,.08), grime=0, bump=0),
      ore=M('ore', (.95,.55,.06), metal=.3, rough=.18, emit=.5, ecol=(1,.55,.08), grime=0, bump=0),
      concrete=M('concrete', (.30,.30,.31), rough=.88, grime=.45, bump=.25),
      wall=M('wall', S['wall'], metal=.2 if fac=='accord' else .35, rough=.5, grime=.35, bump=.12, camo=(fac=='syndicate')),
      roof=M('roof', S['roof'], metal=.25, rough=.55, grime=.4, bump=.15),
      canvas=M('canvas', (.30,.29,.17), rough=.95, grime=.35, bump=.3),
      sand=M('sand', (.42,.35,.22), rough=1, grime=.3, bump=.45),
      hazard=M('hazard', (.8,.6,.05), rough=.6, grime=.2, bump=0, hazard=True),
      slats=M('slats', (.08,.085,.09), metal=.6, rough=.5, grime=.2, slats=True),
      tower=M('tower', (.55,.55,.53) if fac!='syndicate' else (.45,.42,.34), rough=.85, grime=.45, bump=.25),
      helm=M('helm', S['helm'], metal=.2, rough=.45, grime=.1, bump=0),
      skin=M('skin', (.55,.36,.25), rough=.6, grime=0, bump=0),
      olive=M('olive', (.16,.18,.09), rough=.6, grime=.2, bump=0),
    )

# ---------------- geometry builder ----------------
class Geo:
    def __init__(s): s.v = []; s.f = []; s.m = []
    def face(s, idx, mat): s.f.append(idx); s.m.append(mat)
    def box(s, x, y, z, sx, sy, sz, mat, tx=1, ty=1, ox=0, oy=0):
        n = len(s.v); hx, hy = sx/2, sy/2
        s.v += [(x-hx,y-hy,z),(x+hx,y-hy,z),(x+hx,y+hy,z),(x-hx,y+hy,z),
                (x+ox-hx*tx,y+oy-hy*ty,z+sz),(x+ox+hx*tx,y+oy-hy*ty,z+sz),(x+ox+hx*tx,y+oy+hy*ty,z+sz),(x+ox-hx*tx,y+oy+hy*ty,z+sz)]
        for q in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]: s.face([n+i for i in q], mat)
        return n
    def lathe(s, prof, seg, mat, c=(0,0,0), axis='z', cap0=True, cap1=True, rot=0., capmat=None):
        n = len(s.v); cx, cy, cz = c
        for (r, h) in prof:
            for j in range(seg):
                a = 2*math.pi*j/seg + rot; u, v = math.cos(a)*r, math.sin(a)*r
                p = (u, v, h) if axis == 'z' else (h, u, v) if axis == 'x' else (u, h, v)
                s.v.append((cx+p[0], cy+p[1], cz+p[2]))
        L = len(prof)
        for i in range(L-1):
            for j in range(seg):
                a = n+i*seg+j; b = n+i*seg+(j+1)%seg; c2 = n+(i+1)*seg+(j+1)%seg; d = n+(i+1)*seg+j
                s.face([a,b,c2,d], mat)
        if cap0: s.face([n+j for j in range(seg)][::-1], capmat or mat)
        if cap1: s.face([n+(L-1)*seg+j for j in range(seg)], capmat or mat)
        return n
    def prism(s, pts, z0, z1, mat, scale_top=1.):
        n = len(s.v); k = len(pts)
        cx = sum(p[0] for p in pts)/k; cy = sum(p[1] for p in pts)/k
        for (x, y) in pts: s.v.append((x, y, z0))
        for (x, y) in pts: s.v.append((cx+(x-cx)*scale_top, cy+(y-cy)*scale_top, z1))
        s.face([n+i for i in range(k)][::-1], mat); s.face([n+k+i for i in range(k)], mat)
        for i in range(k): j = (i+1)%k; s.face([n+i, n+j, n+k+j, n+k+i], mat)
        return n
    def arch(s, cx, cy, z, rx, rz, ln, seg, mat):  # half-cylinder running along y
        n = len(s.v)
        for yy in (cy-ln/2, cy+ln/2):
            for j in range(seg+1):
                a = math.pi*j/seg; s.v.append((cx+math.cos(a)*rx, yy, z+math.sin(a)*rz))
        m = seg+1
        for j in range(seg): s.face([n+j, n+j+1, n+m+j+1, n+m+j], mat)
        s.face([n+j for j in range(m)], mat); s.face([n+m+j for j in range(m)][::-1], mat)
        return n
    def rot(s, start, piv, ax, ang):
        c, sn = math.cos(ang), math.sin(ang); px, py, pz = piv
        for i in range(start, len(s.v)):
            x, y, z = s.v[i]; x -= px; y -= py; z -= pz
            if ax == 'y': x, z = x*c + z*sn, -x*sn + z*c
            elif ax == 'x': y, z = y*c - z*sn, y*sn + z*c
            else: x, y = x*c - y*sn, x*sn + y*c
            s.v[i] = (x+px, y+py, z+pz)
    def build(s, name, bev=.015):
        me = bpy.data.meshes.new(name); mats = []; mi = []
        for m in s.m:
            if m not in mats: mats.append(m)
            mi.append(mats.index(m))
        me.from_pydata(s.v, [], s.f)
        for m in mats: me.materials.append(m)
        for p, i in zip(me.polygons, mi): p.material_index = i
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new(name, me)
        if bev > 0:
            md = ob.modifiers.new('bev', 'BEVEL'); md.width = bev; md.segments = 2
            md.limit_method = 'ANGLE'; md.angle_limit = math.radians(35)
        return ob

# ---------------- unit models ----------------
def tracks(g, L, W, H, y, m):
    g.box(0, y, 0, L, W, H, m['rubber'], tx=.96)
    for x in (-L*.38, L*.38): g.lathe([(H*.42, -W*.52), (H*.42, W*.52)], 12, m['metal'], c=(x, y, H*.5), axis='y')
def wheel(g, x, y, r, w, m):
    g.lathe([(r, -w/2), (r, w/2)], 14, m['rubber'], c=(x, y, r), axis='y')
    g.lathe([(r*.5, -w/2-.003), (r*.5, w/2+.003)], 10, m['metal'], c=(x, y, r), axis='y')
def barrel(g, x0, ln, r, y, z, m, brake=True):
    g.lathe([(r, 0), (r, ln)], 10, m['metal'], c=(x0, y, z), axis='x')
    if brake: g.lathe([(r*1.45, 0), (r*1.45, ln*.12)], 10, m['dark'], c=(x0+ln*.9, y, z), axis='x')
def hatch(g, x, y, z, r, m): g.lathe([(r, 0), (r*.9, .02)], 12, m['sec'], c=(x, y, z))
def lights(g, x, y, z, m):
    for s in (-1, 1): g.box(x, s*y, z, .025, .045, .03, m['light'])

def hull(g, f, L, W, H, z, m, mat='team'):
    if f == 'accord': g.box(0, 0, z, L, W, H, m[mat], tx=.85, ty=.82, ox=-.02)
    elif f == 'union': g.box(0, 0, z, L, W, H, m[mat], tx=.95, ty=.93)
    else: g.prism([(-L/2, -W/2), (L*.25, -W/2), (L/2, -W*.22), (L/2, W*.22), (L*.25, W/2), (-L/2, W/2)], z, z+H, m[mat], scale_top=.9)

def turret_housing(g, f, x, z, R, H, m):
    if f == 'accord': g.lathe([(R, 0), (R, H*.45), (R*.82, H*.85), (R*.45, H)], 16, m['team'], c=(x, 0, z))
    elif f == 'union': g.box(x, 0, z, R*2.1, R*1.9, H, m['team'], tx=.84, ty=.84)
    else: g.prism([(x+math.cos(a)*R*1.05, math.sin(a)*R*1.05) for a in [i*math.pi/3 for i in range(6)]], z, z+H, m['team'], scale_top=.82)

def unit_model(t, f, m):
    S = STY[f]; body = Geo(); tur = None; po = 0; full = None
    if t == 'tank':
        tracks(body, .74, .14, .15, -.23, m); tracks(body, .74, .14, .15, .23, m)
        hull(body, f, .66, .40, .14, .05, m)
        if f == 'union':
            for s in (-1, 1): body.box(0, s*.235, .15, .62, .13, .02, m['sec'])
        body.box(-.26, 0, .185, .1, .24, .02, m['slats']); lights(body, .3, .13, .12, m)
        tur = Geo(); top = .19; turret_housing(tur, f, -.03, top, .14, .11, m)
        barrel(tur, .08, .38, .028, 0, top+.055, m); hatch(tur, -.08, .05, top+.1, .045, m)
        tur.lathe([(.006, 0), (.006, .22)], 5, m['dark'], c=(-.15, -.09, top+.06)); po = -.03
    elif t == 'scout':
        for (x, y) in [(-.18, -.18), (.18, -.18), (-.18, .18), (.18, .18)]: wheel(body, x, y, .075, .07, m)
        hull(body, f, .56, .30, .12, .06, m)
        body.box(.1, 0, .18, .14, .22, .06, m['glass'], tx=.7, ty=.85); lights(body, .28, .1, .11, m)
        body.box(-.2, 0, .18, .12, .22, .04, m['sec'])
        tur = Geo(); top = .18; tur.lathe([(.07, 0), (.065, .045)], 14, m['team'], c=(-.08, 0, top))
        barrel(tur, -.04, .22, .013, 0, top+.03, m, brake=False); po = -.08
    elif t == 'arty':
        tracks(body, .74, .11, .13, -.2, m); tracks(body, .74, .11, .13, .2, m)
        hull(body, f, .70, .34, .12, .05, m); body.box(-.29, 0, .17, .1, .22, .02, m['slats'])
        tur = Geo(); top = .17; turret_housing(tur, f, -.06, top, .125, .12, m)
        tur.lathe([(.045, 0), (.045, .14)], 10, m['sec'], c=(.03, 0, top+.07), axis='x')
        barrel(tur, .05, .6, .03, 0, top+.07, m); po = -.06
    elif t == 'harv':
        for fl in (False, True):
            g = Geo(); tracks(g, .86, .15, .17, -.27, m); tracks(g, .86, .15, .17, .27, m)
            g.box(-.13, 0, .06, .56, .48, .22, m['metal'], tx=.95, ty=.95)
            g.box(-.13, 0, .275, .48, .40, .012, m['dark'])
            for x in (-.36, -.2, -.04, .1): g.box(x, 0, .06, .025, .5, .215, m['sec'])
            g.box(.27, 0, .06, .26, .46, .26, m['team'], tx=.85, ty=.9)
            g.box(.36, 0, .2, .05, .34, .08, m['glass'], tx=.6); lights(g, .4, .17, .14, m)
            if fl:
                g.lathe([(.22, 0), (.2, .04), (.13, .08), (.05, .1)], 14, m['ore'], c=(-.13, 0, .27), cap0=False)
                for (x, y) in [(-.2, .08), (-.05, -.1), (-.15, -.08), (0, .09)]:
                    n = g.box(x, y, .3, .04, .04, .1, m['ore'], tx=.2, ty=.2); g.rot(n, (x, y, .3), 'y', .4)
            if fl: full = g
            else: body = g
        po = 0
    elif t == 'special':
        if f == 'accord':
            body.prism([(.42, 0), (.12, -.28), (-.32, -.33), (-.22, 0), (-.32, .33), (.12, .28)], .1, .2, m['team'], scale_top=.9)
            body.prism([(.25, 0), (.05, -.13), (-.18, -.14), (-.12, 0), (-.18, .14), (.05, .13)], .2, .25, m['sec'], scale_top=.85)
            for s in (-1, 1): body.box(-.31, s*.25, .11, .05, .1, .06, m['cyan']); body.box(.05, s*.25, .09, .3, .06, .05, m['metal'])
            tur = Geo(); top = .25; tur.box(-.02, 0, top, .18, .15, .07, m['team'], tx=.8)
            tur.lathe([(.022, 0), (.022, .32)], 10, m['metal'], c=(.05, 0, top+.04), axis='x')
            tur.lathe([(.035, 0), (.035, .04)], 10, m['cyan'], c=(.36, 0, top+.04), axis='x'); po = -.02
        elif f == 'union':
            tracks(body, .96, .18, .19, -.32, m); tracks(body, .96, .18, .19, .32, m)
            hull(body, f, .86, .56, .17, .06, m)
            for s in (-1, 1): body.box(0, s*.33, .19, .8, .14, .025, m['sec'])
            body.box(-.36, 0, .23, .12, .3, .02, m['slats']); lights(body, .42, .2, .15, m)
            tur = Geo(); top = .23; turret_housing(tur, f, -.04, top, .2, .15, m)
            for s in (-1, 1): barrel(tur, .12, .44, .032, s*.09, top+.075, m)
            hatch(tur, -.12, .08, top+.15, .05, m); hatch(tur, -.12, -.08, top+.15, .05, m); po = -.04
        else:
            for x in (-.22, 0, .22):
                for y in (-.18, .18): wheel(body, x, y, .07, .07, m)
            body.box(-.05, 0, .06, .62, .34, .12, m['sec'], tx=.97)
            body.box(.27, 0, .06, .18, .34, .2, m['team'], tx=.85, ty=.9)
            body.box(.35, 0, .2, .04, .26, .05, m['glass']); lights(body, .37, .12, .12, m)
            tur = Geo(); top = .18; tur.box(-.12, 0, top, .3, .3, .15, m['team'], tx=.95, ty=.95)
            for y in (-.07, .07):
                for z in (.05, .11):
                    tur.lathe([(.045, 0), (.045, .03)], 10, m['dark'], c=(.03, y, top+z), axis='x')
                    tur.lathe([(.025, 0), (.025, .01)], 8, m['orange'], c=(.06, y, top+z), axis='x')
            po = -.12
    elif t == 'mcv':
        for x in (-.3, -.08, .14, .32):
            for y in (-.22, .22): wheel(body, x, y, .08, .08, m)
        body.box(-.02, 0, .08, .82, .44, .1, m['metal'])
        body.box(.3, 0, .16, .2, .42, .2, m['team'], tx=.85, ty=.9); body.box(.39, 0, .26, .03, .32, .07, m['glass'])
        body.box(-.12, 0, .18, .5, .4, .2, m['sec'], tx=.95, ty=.95); body.box(-.12, 0, .38, .46, .36, .03, m['team'])
        body.lathe([(.02, 0), (.02, .14)], 6, m['metal'], c=(-.28, .1, .41)); body.lathe([(.03, 0), (.09, .03), (.12, .06)], 12, m['sec'], c=(-.28, .1, .55), cap1=False)
        body.box(-.02, -.12, .41, .14, .1, .05, m['metal']); lights(body, .41, .15, .17, m); po = 0
    elif t == 'convoy':
        for x in (-.24, -.04, .2):
            for y in (-.17, .17): wheel(body, x, y, .07, .07, m)
        body.box(.25, 0, .07, .18, .32, .19, m['team'], tx=.85, ty=.9); body.box(.33, 0, .2, .03, .24, .06, m['glass'])
        body.box(-.1, 0, .09, .48, .34, .22, m['sec'], tx=.98, ty=.98)
        body.box(-.1, 0, .25, .5, .08, .03, m['team']); body.box(-.1, .172, .12, .44, .006, .14, m['hazard'])
        lights(body, .34, .12, .12, m); po = 0
    return body, tur, po, full

def infantry_model(t, f, m, frame):
    g = Geo(); hip = .17; sw = [0, .5, 0, -.5][frame]
    for sy, sgn in ((-.045, 1), (.045, -1)):
        n = g.box(0, sy, 0, .055, .05, hip, m['dark'] if f != 'syndicate' else m['olive']); g.rot(n, (0, sy, hip), 'y', sw*sgn)
    g.box(0, 0, hip, .1, .17, .14, m['team'], tx=.9, ty=.88)
    g.box(-.07, 0, hip+.02, .06, .13, .11, m['sec'])
    for sy in (-.06, .06):
        n = g.box(.05, sy, hip+.07, .11, .035, .035, m['team']); g.rot(n, (0, sy, hip+.1), 'y', -sw*.4)
    g.lathe([(.03, 0), (.05, .02), (.055, .045), (.045, .07), (.018, .085)], 12, m['helm'], c=(.005, 0, hip+.135))
    if f == 'syndicate': g.lathe([(.08, 0), (.08, .01)], 12, m['helm'], c=(.005, 0, hip+.16))
    if f == 'accord': g.box(.05, 0, hip+.17, .012, .06, .02, m['cyan'])
    g.lathe([(.022, 0), (.022, .025)], 8, m['skin'], c=(.1, -.05, hip+.07))
    if t == 'rocket':
        g.lathe([(.034, 0), (.034, .36)], 10, m['olive'], c=(-.14, .07, hip+.17), axis='x')
        g.lathe([(.03, 0), (.03, .02)], 8, m['dark'], c=(.22, .07, hip+.17), axis='x')
    else:
        g.box(.12, .02, hip+.08, .28, .022, .03, m['dark']); g.box(.06, .02, hip+.05, .03, .02, .05, m['dark'])
    return g

# ---------------- building models ----------------
def found(g, w, h, m):
    g.box(0, 0, 0, w-.06, h-.06, .05, m['concrete'])
    for sx in (-1, 1): g.box(sx*(w/2-.2), -h/2+.06, .05, .28, .05, .006, m['hazard'])

def tower(g, x, y, r, h, m):
    g.lathe([(r, 0), (r*.86, h*.26), (r*.72, h*.58), (r*.74, h*.84), (r*.8, h)], 20, m['tower'], c=(x, y, .05), cap1=False)
    g.lathe([(r*.76, h*.8), (r*.76, h*.88)], 20, m['team'], c=(x, y, .05), cap0=False, cap1=False)
    g.lathe([(r*.78, h*.9), (r*.78, h*.92)], 20, m['dark'], c=(x, y, .05), cap0=False)
    return (x, y, .05+h)

def silo(g, x, y, r, h, m):
    g.lathe([(r, 0), (r, h*.82), (r*.82, h*.92), (r*.4, h), (r*.12, h*1.02)], 18, m['metal'], c=(x, y, .05))
    g.lathe([(r*1.02, h*.4), (r*1.02, h*.5)], 18, m['team'], c=(x, y, .05), cap0=False, cap1=False)

def building_model(t, f, m):
    g = Geo(); emit = []
    if t == 'hq':
        found(g, 3, 3, m)
        g.box(-.15, -.1, .05, 2.5, 2.2, .42, m['wall']); g.box(-.15, -.1, .40, 2.54, 2.24, .05, m['team'])
        g.box(-.15, -.1, .45, 2.56, 2.26, .06, m['roof'])
        g.box(-.15, -1.205, .15, 2.2, .02, .12, m['glass']); g.box(-.15, -1.215, .05, .45, .03, .2, m['dark'])
        g.box(.75, .5, .51, .8, .75, .75, m['wall']); g.box(.75, .5, 1.26, .86, .81, .05, m['roof'])
        g.box(.75, .12, .85, .64, .02, .26, m['glass'])
        g.lathe([(.03, 0), (.03, .14)], 8, m['metal'], c=(.75, .55, 1.31))
        g.lathe([(.06, 0), (.2, .05), (.3, .13), (.32, .14)], 18, m['sec'], c=(.75, .55, 1.42), cap1=False)
        g.lathe([(.38, 0), (.38, .02)], 24, m['concrete'], c=(-.8, .4, .51)); g.lathe([(.34, 0), (.34, .028)], 24, m['team'], c=(-.8, .4, .51))
        g.lathe([(.29, 0), (.29, .034)], 24, m['concrete'], c=(-.8, .4, .51))
        for x in (-1.1, -.65): g.box(x, -.6, .51, .3, .3, .12, m['metal']); g.lathe([(.1, 0), (.1, .01)], 12, m['dark'], c=(x, -.6, .63))
        g.lathe([(.012, 0), (.012, .5)], 6, m['metal'], c=(1.05, .78, 1.31)); g.box(1.05, .78, 1.8, .03, .03, .03, m['red'])
    elif t == 'power':
        found(g, 2, 2, m)
        emit.append(tower(g, .45, .45, .34, .78, m))
        g.box(.45, -.45, .05, .8, .7, .3, m['wall']); g.box(.45, -.45, .33, .84, .74, .04, m['team']); g.box(.45, -.45, .37, .82, .72, .04, m['roof'])
        for x in (.25, .65): g.lathe([(.04, 0), (.04, .12)], 8, m['metal'], c=(x, -.55, .41)); g.lathe([(.055, 0), (.055, .03)], 8, m['dark'], c=(x, -.55, .53))
        emit.append(tower(g, -.45, -.25, .43, .95, m))
        g.lathe([(.05, 0), (.05, .55)], 10, m['metal'], c=(-.05, -.45, .2), axis='x')
        g.lathe([(.05, 0), (.05, .55)], 10, m['metal'], c=(.45, -.05, .2), axis='y')
    elif t == 'refinery':
        found(g, 3, 2, m)
        g.box(-.6, -.62, .05, 1.6, .56, .015, m['dark']); g.box(-.6, -.36, .05, 1.6, .05, .02, m['hazard'])
        g.box(-.55, .3, .05, 1.8, 1.2, .5, m['wall']); g.box(-.55, .3, .5, 1.84, 1.24, .05, m['team']); g.box(-.55, .3, .55, 1.86, 1.26, .05, m['roof'])
        g.box(-.55, -.31, .05, .9, .02, .32, m['slats'])
        for x in (-1.1, -.75): g.box(x, .55, .6, .25, .3, .1, m['metal'])
        silo(g, .95, .45, .3, .85, m); silo(g, 1.08, -.45, .24, .65, m); silo(g, .6, -.52, .19, .5, m)
        g.lathe([(.045, 0), (.045, .45)], 10, m['metal'], c=(.33, .45, .45), axis='x')
        g.lathe([(.045, 0), (.045, .7)], 10, m['metal'], c=(.33, -.1, .3), axis='x')
    elif t == 'barracks':
        found(g, 2, 2, m)
        if f == 'syndicate':
            n = len(g.v); x0, x1, y0, y1, yr, hz = -.75, .75, -.55, .7, .07, .62
            g.v += [(x0,y0,.05),(x1,y0,.05),(x1,y1,.05),(x0,y1,.05),(x0,yr,hz),(x1,yr,hz)]
            g.face([n, n+1, n+5, n+4], m['canvas']); g.face([n+2, n+3, n+4, n+5], m['canvas'])
            g.face([n+1, n+2, n+5], m['canvas']); g.face([n+3, n, n+4], m['canvas']); g.face([n+3, n+2, n+1, n], m['canvas'])
            g.box(0, -.552, .05, .3, .02, .3, m['dark']); g.box(0, -.55, .44, 1.55, .03, .03, m['team'])
            for row in range(2):
                for i in range(7):
                    x = -.9 + i*.15 + row*.075
                    if -.3 < x < .3: continue
                    g.box(x, -.78, .05+row*.07, .14, .09, .07, m['sand'])
        else:
            tx = .97 if f == 'accord' else .86
            g.box(0, .1, .05, 1.6, 1.4, .42, m['wall'], tx=tx, ty=tx); g.box(0, .1, .43, 1.6*tx+.04, 1.4*tx+.04, .05, m['roof'])
            g.box(0, .1, .38, 1.6*tx*.99+.02, 1.4*tx*.99+.02, .05, m['team'])
            if f == 'accord': g.box(0, -.605, .2, 1.4, .02, .14, m['glass'])
            else:
                for x in (-.5, -.2, .2, .5): g.box(x, -.57, .26, .18, .03, .04, m['dark'])
                g.lathe([(.07, 0), (.07, .3)], 10, m['metal'], c=(.5, .5, .48))
            g.box(0, -.61, .05, .3, .03, .24, m['dark'])
        g.lathe([(.015, 0), (.015, .9)], 6, m['metal'], c=(.85, .82, .05)); g.box(.98, .82, .78, .24, .015, .15, m['team'])
    elif t == 'factory':
        found(g, 3, 3, m)
        g.box(0, .15, .05, 2.7, 2.3, .5, m['wall']); g.box(0, .15, .48, 2.74, 2.34, .05, m['team'])
        g.arch(0, .15, .53, 1.36, .42, 2.32, 14, m['roof'])
        for y in (-.85, -.4, .05, .5, .95): g.arch(0, y, .53, 1.38, .44, .05, 14, m['metal'])
        g.box(0, .15, .93, .3, 2.0, .04, m['glass'])
        g.box(0, -1.01, .05, 1.4, .03, .42, m['slats'])
        for s in (-1, 1): g.box(s*.78, -1.02, .05, .12, .04, .44, m['hazard'])
        g.lathe([(.11, 0), (.11, 1.15), (.13, 1.2)], 12, m['metal'], c=(-1.1, 1.05, .05)); emit.append((-1.1, 1.05, 1.25))
        g.box(1.1, 1.0, .05, .4, .45, .75, m['wall']); g.box(1.1, 1.0, .8, .44, .49, .04, m['roof'])
    elif t == 'tech':
        found(g, 2, 2, m)
        g.box(0, .05, .05, 1.6, 1.5, .3, m['wall']); g.box(0, .05, .33, 1.64, 1.54, .05, m['roof'])
        g.box(0, -.705, .14, 1.3, .02, .1, m['glass'])
        prof = [(.56*math.cos(a), .56*math.sin(a)) for a in [i*math.pi/2/8 for i in range(8)]] + [(.06, .56)]
        g.lathe([(.6, 0), (.6, .05)], 24, m['metal'], c=(-.1, .1, .38))
        g.lathe(prof, 24, m['teamgloss'], c=(-.1, .1, .43), cap0=False)
        g.lathe([(.02, 0), (.02, .25)], 6, m['metal'], c=(.55, .5, .38))
        g.lathe([(.04, 0), (.14, .04), (.18, .08)], 14, m['sec'], c=(.55, .5, .63), cap1=False)
        g.lathe([(.012, 0), (.012, .45)], 6, m['metal'], c=(.6, -.4, .38)); g.box(.6, -.4, .83, .03, .03, .03, m['red'])
    elif t == 'depot':
        found(g, 2, 2, m)
        g.box(.25, .1, .05, 1.2, 1.4, .02, m['dark'])
        for (x, y) in [(-.3, .65), (.8, .65), (-.3, -.55), (.8, -.55)]: g.lathe([(.03, 0), (.03, .45)], 6, m['metal'], c=(x, y, .05))
        g.box(.25, .05, .5, 1.3, 1.4, .04, m['roof']); g.box(.25, -.66, .47, 1.3, .04, .04, m['team'])
        for (x, y, z) in [(0, .3, .05), (.3, .3, .05), (0, .3, .2), (.6, -.1, .05), (.6, .3, .05), (.15, -.2, .05)]: g.box(x, y, z, .24, .24, .15, m['canvas'] if f == 'syndicate' else m['sand'])
        g.box(-.7, .45, .05, .4, .6, .35, m['wall']); g.box(-.7, .45, .4, .44, .64, .04, m['team']); g.box(-.7, .14, .15, .3, .02, .08, m['glass'])
        g.lathe([(.16, 0), (.16, .4), (.1, .45)], 14, m['metal'], c=(-.7, -.45, .05))
        g.lathe([(.165, .2), (.165, .26)], 14, m['team'], c=(-.7, -.45, .05), cap0=False, cap1=False)
    elif t == 'gun':
        if f == 'syndicate':
            for i in range(12):
                a = i/12*math.pi*2; n = g.box(math.cos(a)*.42, math.sin(a)*.42, 0, .1, .18, .08, m['sand']); g.rot(n, (math.cos(a)*.42, math.sin(a)*.42, 0), 'z', a)
        g.lathe([(.38, 0), (.38, .11), (.32, .16)], 8, m['metal'], c=(0, 0, 0), rot=math.pi/8)
        g.lathe([(.39, .08), (.39, .12)], 8, m['team'], cap0=False, cap1=False, rot=math.pi/8)
    elif t == 'cannon':
        g.box(0, 0, 0, .86, .86, .16, m['metal'], tx=.86, ty=.86); g.box(0, 0, .12, .8, .8, .03, m['team'], tx=.9, ty=.9)
    return g, emit

def bturret_model(t, f, m):
    g = Geo(); top = .16
    if t == 'gun':
        g.box(-.02, 0, top, .26, .24, .12, m['team'], tx=.85, ty=.85)
        for y in (-.05, .05): barrel(g, .08, .3, .018, y, top+.065, m, brake=False)
        g.box(-.1, .1, top+.02, .08, .06, .06, m['sec'])
    else:
        turret_housing(g, f, -.02, top, .2, .12, m); barrel(g, .1, .42, .04, 0, top+.06, m)
    return g

def crystal_model(seed):
    import random; R = random.Random(seed); g = Geo(); m = MATS
    for _ in range(R.randint(4, 7)):
        x, y = (R.random()-.5)*.28, (R.random()-.5)*.22; h = .12+R.random()*.2; w = .04+R.random()*.04
        n = g.box(x, y, 0, w, w, h, m['ore'], tx=.15, ty=.15); g.rot(n, (x, y, 0), 'y', (R.random()-.5)*.9); g.rot(n, (x, y, 0), 'x', (R.random()-.5)*.9)
    return g

def prop_model(kind, seed):
    import random; Rr = random.Random(seed); g = Geo()
    bark = M('bark', (.06, .04, .025), rough=.9, grime=.2, bump=.3)
    if kind == 'conifer':
        needles = M('needles', (.025, .06, .025), rough=.8, grime=.35, bump=.4)
        g.lathe([(.035, 0), (.03, .14)], 7, bark)
        z = .1
        for r, h in [(.27, .26), (.21, .24), (.15, .22), (.09, .18)]:
            r *= .85+Rr.random()*.3; g.lathe([(r, 0), (r*.55, h*.45), (.01, h)], 10, needles, c=(0, 0, z), rot=Rr.random()); z += h*.55
    elif kind == 'broad':
        leaves = M('leaves', (.05, .09, .025), rough=.8, grime=.4, bump=.5)
        g.lathe([(.04, 0), (.03, .22)], 7, bark)
        for _ in range(6):
            x, y, z, r = (Rr.random()-.5)*.22, (Rr.random()-.5)*.22, .28+Rr.random()*.14, .1+Rr.random()*.07
            g.lathe([(r*.5, -r*.85), (r*.9, -r*.4), (r, 0), (r*.85, r*.5), (r*.4, r*.9), (.01, r)], 9, leaves, c=(x, y, z), rot=Rr.random())
    else:
        stone = M('stone', (.17, .16, .15), rough=.85, grime=.4, bump=.6)
        for _ in range(3):
            x, y, r = (Rr.random()-.5)*.25, (Rr.random()-.5)*.25, .09+Rr.random()*.1
            n = g.lathe([(r*.9, 0), (r, r*.35), (r*.7, r*.75), (r*.15, r*.9)], 7, stone, c=(x, y, 0), rot=Rr.random())
            for i in range(n, len(g.v)): vx, vy, vz = g.v[i]; f = .8+Rr.random()*.4; g.v[i] = (x+(vx-x)*f, y+(vy-y)*f, vz*f)
    return g

def crate_model():
    g = Geo(); m = MATS
    g.box(0, 0, 0, .34, .34, .26, m['sand']); g.box(0, 0, .26, .36, .36, .02, m['metal'])
    for y in (-.172, .172): g.box(0, y, .1, .3, .006, .07, m['hazard'])
    g.box(0, 0, .28, .06, .06, .05, m['red'])
    return g

# ---------------- scene / render ----------------
def setup(samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4; sc.cycles.diffuse_bounces = 2; sc.cycles.glossy_bounces = 2
    sc.render.film_transparent = True; sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'
    sc.render.resolution_percentage = 100
    try: sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
    except Exception: pass
    w = bpy.data.worlds.new('w'); sc.world = w
    try: w.use_nodes = True
    except Exception: pass
    bg = w.node_tree.nodes.get('Background')
    if bg: bg.inputs[0].default_value = (.55, .62, .75, 1); bg.inputs[1].default_value = .5
    sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 3.4; sun.angle = math.radians(6)
    so = bpy.data.objects.new('sun', sun); sc.collection.objects.link(so)
    so.rotation_euler = Vector((-.72, .78, 1.3)).to_track_quat('Z', 'Y').to_euler()
    root = bpy.data.objects.new('root', None); root.scale = (1, K, 1); sc.collection.objects.link(root)
    cam = bpy.data.cameras.new('cam'); cam.type = 'ORTHO'; co = bpy.data.objects.new('cam', cam)
    sc.collection.objects.link(co); sc.camera = co; co.rotation_euler = (math.pi/2-EL, 0, 0)
    me = bpy.data.meshes.new('pl'); S = 80
    me.from_pydata([(-S,-S,0),(S,-S,0),(S,S,0),(-S,S,0)], [], [(0,1,2,3)])
    pl = bpy.data.objects.new('catch', me); sc.collection.objects.link(pl); pl.parent = root; pl.is_shadow_catcher = True
    return sc, root, co, pl

def place(sc, root, tpl, x, y, rot):
    o = tpl.copy(); sc.collection.objects.link(o); o.parent = root; o.location = (x, y, 0); o.rotation_euler = (0, 0, rot); return o

def render(sc, co, W, H, px, path, yc=0.):
    sc.render.resolution_x = round(W*px); sc.render.resolution_y = round(H*px)
    co.data.ortho_scale = max(W, H)
    tx, ty = 0, yc*K
    co.location = (tx, ty - CE*30, SE*30)
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)

def mask_render(sc, co, pl, W, H, px, path, yc=0.):
    white = bpy.data.materials.new('mw'); white.use_nodes = True; b = white.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (0, 0, 0, 1); b.inputs['Emission Color'].default_value = (1, 1, 1, 1); b.inputs['Emission Strength'].default_value = 1
    b.inputs['Roughness'].default_value = 1
    black = bpy.data.materials.new('mb'); black.use_nodes = True; b2 = black.node_tree.nodes['Principled BSDF']
    b2.inputs['Base Color'].default_value = (0, 0, 0, 1); b2.inputs['Roughness'].default_value = 1; b2.inputs['Specular IOR Level'].default_value = 0
    for me in bpy.data.meshes:
        for i, mt in enumerate(me.materials):
            if mt and mt.name not in ('mw', 'mb'): me.materials[i] = white if mt.get('team') else black
    pl.hide_render = True
    sc.cycles.samples = 8; sc.cycles.use_denoising = False
    sc.view_settings.view_transform = 'Standard'
    try: sc.view_settings.look = 'None'
    except Exception: pass
    for o in sc.objects:
        if o.type == 'LIGHT': o.hide_render = True
    sc.world = None
    render(sc, co, W, H, px, path, yc)

META = {}
MATS = None
def do_sheet(name, tpls, C, R, cell, px, rots, extra=None):
    global MATS
    if ONLY and name not in ONLY: return
    t0 = time.time()
    sc, root, co, pl = setup(Q); MATS = materials(FAC)
    objs = tpls()
    for idx, (key, rot) in enumerate(rots):
        i = idx % C; j = idx // C
        place(sc, root, objs[key], (i+.5)*cell - C*cell/2, R*cell/2 - (j+.5)*cell, rot)
    W, H = C*cell, R*cell
    render(sc, co, W, H, px, f'{OUT}/{name}.png'); mask_render(sc, co, pl, W, H, px, f'{OUT}/{name}_m.png')
    META[name] = dict(cols=C, rows=R, cw=round(cell*px), ch=round(cell*px), k=px/32, n=len(rots), **(extra or {}))
    print(name, 'done', round(time.time()-t0, 1), 's', flush=True)

def do_building(t):
    global MATS
    name = 'b_'+t
    if ONLY and name not in ONLY: return
    t0 = time.time(); sc, root, co, pl = setup(Q); MATS = materials(FAC)
    w, h = {'depot': (2, 2), 'hq': (3, 3), 'power': (2, 2), 'refinery': (3, 2), 'barracks': (2, 2), 'factory': (3, 3), 'tech': (2, 2), 'gun': (1, 1), 'cannon': (1, 1)}[t]
    g, emit = building_model(t, FAC, MATS); ob = g.build(name, bev=STY[FAC]['bev']*1.4); place(sc, root, ob, 0, 0, 0)
    top = h/2 + (1.15 if w > 1 else .45)*CE + .35; bot = -h/2 - .55
    left = -w/2 - .3; right = w/2 + .7
    W, H = right-left, top-bot; px = 64
    # shift scene so the frame is centred on the origin
    ob_ = [o for o in sc.objects if o.name.startswith(name)]
    cx, cy = (left+right)/2, (top+bot)/2
    for o in sc.objects:
        if o.parent == root and o.name != 'catch': o.location = (-cx, -cy, 0)
    render(sc, co, W, H, px, f'{OUT}/{name}.png'); mask_render(sc, co, pl, W, H, px, f'{OUT}/{name}_m.png')
    ox = (-w/2 - left)*32; oy = (top - h/2)*32
    em = [((x + w/2)*32, (h/2 - y)*32 - z*CE*32) for (x, y, z) in emit]
    META[name] = dict(W=W*32, H=H*32, ox=ox, oy=oy, k=2, emit=em, w=round(W*px), h=round(H*px))
    print(name, 'done', round(time.time()-t0, 1), 's', flush=True)

if __name__ == '__main__':
    T0 = time.time()
    if FAC == 'ore':
        def tp():
            return {i: crystal_model(i*7+3).build(f'c{i}', bev=0) for i in range(6)}
        FAC = 'accord'
        do_sheet('crystals', tp, 6, 1, .8, 96, [(i, 0) for i in range(6)])
        def pr(): return {i: prop_model(['conifer', 'conifer', 'conifer', 'broad', 'broad', 'broad', 'rock', 'rock'][i], i*13+1).build(f'p{i}', bev=0) for i in range(8)}
        do_sheet('props', pr, 8, 1, 1.1, 64, [(i, 0) for i in range(8)])
        def cr(): return {0: crate_model().build('crate', bev=.01)}
        do_sheet('crate', cr, 1, 1, .8, 96, [(0, .3)])
    else:
        A32 = [(0, -2*math.pi*i/32) for i in range(32)]
        cells = {'scout': 1.2, 'tank': 1.4, 'arty': 1.5, 'harv': 1.6, 'special': 1.8, 'mcv': 1.8, 'convoy': 1.5}
        for t, cell in cells.items():
            cache = {}
            def parts(t=t):
                if t not in cache: cache[t] = unit_model(t, FAC, MATS)
                return cache[t]
            def bt(t=t):
                b, tu, po, full = unit_model(t, FAC, MATS); return {0: b.build('b'+t, bev=STY[FAC]['bev'])}
            def tt(t=t):
                b, tu, po, full = unit_model(t, FAC, MATS); return {0: tu.build('t'+t, bev=STY[FAC]['bev'])}
            def ft(t=t):
                b, tu, po, full = unit_model(t, FAC, MATS); return {0: full.build('f'+t, bev=STY[FAC]['bev'])}
            MATS = materials(FAC) if MATS is None else MATS
            do_sheet('u_'+t, bt, 8, 4, cell, 64, A32)
            # pivot offset known without materials
            _b, _tu, po, _f = unit_model(t, FAC, {k: None for k in ['team','teamgloss','sec','metal','dark','rubber','glass','light','red','cyan','orange','ore','concrete','wall','roof','canvas','sand','hazard','slats','tower','helm','skin','olive']})
            if _tu is not None: do_sheet('t_'+t, tt, 8, 4, cell, 64, A32, dict(po=po*32))
            if t == 'harv': do_sheet('u_harvf', ft, 8, 4, cell, 64, A32)
        for t in ('rifle', 'rocket'):
            def it(t=t): return {fr: infantry_model(t, FAC, MATS, fr).build(f'i{t}{fr}', bev=0) for fr in range(4)}
            rots = [(fr, -2*math.pi*a/16) for fr in range(4) for a in range(16)]
            do_sheet('i_'+t, it, 16, 4, .62, 96, rots)
        for t in ('hq', 'power', 'refinery', 'barracks', 'factory', 'tech', 'gun', 'cannon', 'depot'): do_building(t)
        for t in ('gun', 'cannon'):
            def gt(t=t): return {0: bturret_model(t, FAC, MATS).build('bt'+t, bev=STY[FAC]['bev'])}
            do_sheet('bt_'+t, gt, 8, 4, 1.0, 64, A32)
    mp = f'{OUT}/meta.json'
    old = json.load(open(mp)) if os.path.exists(mp) else {}
    old.update(META); json.dump(old, open(mp, 'w'), indent=1)
    print('ALL DONE', round(time.time()-T0, 1), 's')

#!/usr/bin/env python3
"""Tulis ulang animasi ke GLB yang sudah bertulang.  Pakai: python3 -I anim.py model.glb [...]
Sudut dalam derajat, waktu 0..1. Ubah CLIPS lalu jalankan lagi."""
import struct,json,sys,numpy as np

def spline(keys,t,loop):
    k=np.array(keys,float);x,v=k[:,0],k[:,1]
    if loop:
        x=np.r_[x[-3:]-1,x,x[:3]+1];v=np.r_[v[-3:],v,v[:3]];t=t%1
    else:
        x=np.r_[x[0]-.1,x,x[-1]+.1];v=np.r_[v[0],v,v[-1]]
    i=np.clip(np.searchsorted(x,t,'right')-1,1,len(x)-3)
    h=x[i+1]-x[i];u=np.clip((t-x[i])/h,0,1)
    m=lambda j:(v[j+1]-v[j-1])/(x[j+1]-x[j-1])
    return ((2*u**3-3*u**2+1)*v[i]+(u**3-2*u**2+u)*h*m(i)+(-2*u**3+3*u**2)*v[i+1]+(u**3-u**2)*h*m(i+1))

def qm(a,b):
    ax,ay,az,aw=a.T;bx,by,bz,bw=b.T
    return np.stack([aw*bx+ax*bw+ay*bz-az*by,aw*by-ax*bz+ay*bw+az*bx,aw*bz+ax*by-ay*bx+az*bw,aw*bw-ax*bx-ay*by-az*bz],1)
def q(axis,deg):
    a=np.radians(deg)/2;o=np.zeros((len(deg),4));o[:,axis]=np.sin(a);o[:,3]=np.cos(a);return o
def mat(v):
    x,y,z,w=v.T
    return np.stack([1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w),2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w),2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)],1).reshape(-1,3,3)
K=lambda *v:[(i/(len(v)-1),a) for i,a in enumerate(v)]          # berjarak sama
def shift(k,d): return sorted(((t+d)%1,v) for t,v in k if t<1)  # geser fase (loop)

# ---- kurva siklus lari (0 = kaki menapak) ----
HIP=[(0,32),(.15,14),(.3,-8),(.4,-20),(.55,2),(.7,42),(.85,52)]
KNEE=[(0,18),(.15,42),(.3,24),(.4,28),(.55,80),(.7,108),(.85,55)]
ANKLE=[(0,6),(.15,18),(.3,2),(.4,-24),(.55,-12),(.7,0),(.85,6)]
ARM=[(0,-32),(.25,0),(.5,42),(.75,8)]
ELBOW=[(0,72),(.25,85),(.5,100),(.75,85)]

# nama: (durasi detik, loop, {kanal: nilai})  kanal tanpa L/R berlaku untuk dua sisi
def clip_lari():
    c={'spine.x':12,'chest.x':6,'head.x':-12,'hips.y':K(9,0,-9,0,9),'chest.y':K(-15,0,15,0,-15),
       'head.y':K(5,0,-5,0,5),'down':72,'fing':38,'hop':K(0,0,.025,0,0,0,.025,0,0)}
    for S,d in (('L',0),('R',.5)):
        c['hip.'+S]=shift(HIP,d);c['knee.'+S]=shift(KNEE,d);c['ankle.'+S]=shift(ANKLE,d)
        c['arm.'+S]=shift(ARM,d);c['elbow.'+S]=shift(ELBOW,d)
    return (.62,True,c)

CLIPS={
 'idle':(3.6,True,{'spine.x':K(1,2.5,1,2.5,1),'chest.x':K(0,-2.5,0,-2.5,0),'hips.z':K(0,2.5,0,-2.5,0),'spine.z':K(0,-3,0,3,0),
   'head.y':[(0,0),(.2,14),(.4,14),(.6,-12),(.8,-12)],'head.x':K(0,3,0,-2,0),'down':K(70,68,70,68,70),'arm':K(2,5,2,5,2),
   'elbow':K(14,19,14,19,14),'hand':8,'fing':K(22,30,22,30,22),'hip.L':3,'hip.R':-2,'knee':K(6,9,6,9,6)}),
 'lari':clip_lari(),
 'tembak':(.8,False,{                       # bola lepas di ~25%
   'hip.R':[(0,-28),(.12,-38),(.28,42),(.45,72),(.65,35),(1,0)],'knee.R':[(0,70),(.12,95),(.28,18),(.45,8),(.65,30),(1,6)],
   'ankle.R':[(0,-10),(.28,-32),(.6,-10),(1,0)],'hip.L':[(0,18),(.28,4),(.6,-6),(1,3)],'knee.L':[(0,28),(.28,32),(.6,14),(1,6)],
   'spine.x':[(0,8),(.28,-4),(.5,-12),(1,2)],'chest.y':[(0,18),(.3,-8),(.5,-24),(1,0)],'hips.y':[(0,-14),(.3,6),(.5,18),(1,0)],
   'arm.L':[(0,25),(.3,45),(.6,30),(1,3)],'arm.R':[(0,-20),(.3,-35),(.6,-18),(1,3)],'down':[(0,55),(.3,35),(.6,45),(1,70)],
   'elbow':[(0,35),(.5,45),(1,16)],'fing':20,'head.x':[(0,8),(.3,12),(1,0)],'hop':[(0,0),(.4,0),(.55,.03),(.72,0),(1,0)]}),
 'oper':(.6,False,{
   'hip.R':[(0,-18),(.25,26),(.5,38),(1,0)],'knee.R':[(0,48),(.25,16),(.5,14),(1,6)],'ankle.R':[(0,0),(.3,8),(1,0)],
   'footy.R':[(0,-30),(.25,-58),(.55,-45),(1,0)],'thighy.R':[(0,-15),(.3,-28),(1,0)],'hip.L':[(0,10),(.3,6),(1,3)],'knee.L':[(0,22),(1,6)],
   'spine.x':[(0,8),(.4,6),(1,2)],'chest.y':[(0,10),(.35,-12),(1,0)],'arm.L':[(0,15),(.4,24),(1,3)],'arm.R':[(0,-8),(.4,-20),(1,3)],
   'down':[(0,60),(.3,52),(1,70)],'elbow':28,'fing':24,'head.x':[(0,10),(.4,12),(1,0)]}),
 'rebut':(.9,False,{                        # luncuran
   'hips.x':[(0,0),(.22,-42),(.6,-48),(.82,-18),(1,0)],'spine.x':[(0,8),(.22,14),(.6,18),(1,2)],'chest.y':[(0,0),(.25,16),(.65,12),(1,0)],
   'hip.R':[(0,20),(.22,40),(.6,38),(1,0)],'knee.R':[(0,45),(.22,6),(.6,10),(1,6)],'ankle.R':[(0,0),(.22,-20),(1,0)],
   'hip.L':[(0,0),(.22,-8),(.6,-6),(1,3)],'knee.L':[(0,30),(.22,108),(.6,112),(.82,75),(1,6)],
   'arm':[(0,10),(.25,-48),(.6,-52),(1,3)],'down':[(0,65),(.25,45),(.6,48),(1,70)],'elbow':[(0,45),(.25,18),(1,16)],
   'head.x':[(0,0),(.25,30),(.65,30),(1,0)],'fing':[(0,25),(.25,5),(1,25)]}),
 'pusing':(1.6,True,{'spine.x':K(14,20,14,20,14),'chest.x':10,'chest.z':K(0,9,0,-9,0),'hips.z':K(0,-5,0,5,0),
   'head.x':K(18,8,18,8,18),'head.z':K(14,0,-14,0,14),'head.y':K(0,15,0,-15,0),'down':64,'arm':K(14,4,14,4,14),
   'elbow':30,'fing':12,'hip':22,'knee':K(36,44,36,44,36),'ankle':12}),
 'gol':(1.0,True,{'hop':[(0,0),(.18,0),(.3,.05),(.5,.12),(.7,.05),(.82,0)],
   'hip':[(0,18),(.15,42),(.35,-4),(.6,14),(.82,26)],'knee':[(0,36),(.15,80),(.35,8),(.6,40),(.82,52)],'ankle':[(0,14),(.15,26),(.35,-28),(.6,-10),(.82,16)],
   'spine.x':[(0,8),(.15,18),(.45,-8),(.82,4)],'head.x':[(0,0),(.15,8),(.45,-16),(.82,-4)],
   'down':[(0,-45),(.15,-30),(.45,-72),(.7,-65)],'arm':[(0,6),(.15,10),(.45,0),(.7,4)],'elbow':[(0,55),(.15,75),(.45,18),(.7,30)],
   'fing':[(0,55),(.45,8),(.82,45)]}),
}

def skala(k,f,dasar=0): return [(t,dasar+(v-dasar)*f) for t,v in k]
def siklus(dur,kaki,lutut,lengan,siku,bungkuk,loncat):
    c={'spine.x':bungkuk,'chest.x':bungkuk/2,'head.x':-bungkuk*.9,'hips.y':K(9,0,-9,0,9),'chest.y':K(-15*lengan,0,15*lengan,0,-15*lengan),
       'down':72,'fing':34,'hop':K(0,0,loncat,0,0,0,loncat,0,0)}
    for S,d in (('L',0),('R',.5)):
        c['hip.'+S]=shift(skala(HIP,kaki),d);c['knee.'+S]=shift(skala(KNEE,lutut,8),d);c['ankle.'+S]=shift(skala(ANKLE,kaki),d)
        c['arm.'+S]=shift(skala(ARM,lengan),d);c['elbow.'+S]=shift(skala(ELBOW,siku),d)
    return (dur,True,c)

# gerakan tambahan: jalan, sprint, kontrol, sundul, tekel, dan aksi kiper
CLIPS['jalan']=siklus(1.0,.55,.45,.5,.45,5,.006)
CLIPS['sprint']=siklus(.5,1.22,1.1,1.4,1.05,22,.045)
CLIPS['kontrol']=(.4,False,{'hip.R':[(0,25),(.35,38),(1,0)],'knee.R':[(0,40),(.35,58),(1,6)],'thighy.R':[(0,-15),(.35,-30),(1,0)],
   'hip.L':4,'knee.L':18,'spine.x':[(0,4),(.4,16),(1,2)],'head.x':[(0,22),(.6,20),(1,0)],'down':[(0,45),(.4,40),(1,70)],'elbow':30,'fing':20})
CLIPS['sundul']=(.6,False,{'hop':[(0,0),(.15,0),(.45,.2),(.75,.02),(1,0)],'spine.x':[(0,0),(.25,-18),(.48,26),(1,2)],
   'head.x':[(0,0),(.25,-18),(.48,28),(1,0)],'knee':[(0,30),(.15,62),(.45,42),(.8,46),(1,6)],'hip':[(0,15),(.15,30),(.45,0),(.8,22),(1,0)],
   'arm':[(0,0),(.25,-30),(.5,25),(1,3)],'down':[(0,60),(.3,32),(1,70)],'elbow':50,'fing':25})
CLIPS['tekel']=(.6,False,{'hip.R':[(0,0),(.3,54),(.55,40),(1,0)],'knee.R':[(0,30),(.3,6),(1,6)],'hip.L':[(0,0),(.3,-20),(1,3)],
   'knee.L':[(0,20),(.3,52),(1,6)],'spine.x':[(0,8),(.3,24),(1,2)],'down':[(0,60),(.3,40),(1,70)],'elbow':35,'head.x':8,'fing':20})
CLIPS['tangkap']=(.6,False,{'spine.x':[(0,10),(.3,30),(1,4)],'hip':[(0,20),(.3,55),(1,3)],'knee':[(0,35),(.3,80),(1,6)],'ankle':[(0,10),(.3,22),(1,0)],
   'arm':[(0,40),(.3,72),(1,3)],'down':[(0,45),(.3,20),(1,70)],'elbow':[(0,30),(.4,80),(1,16)],'head.x':6,'fing':10})
# tepisan kiper: ancang-ancang, tolak, melayang, mendarat, bangun
for S,O,a in (('L','R',-1),('R','L',1)):
    def roll(x,y): return [(0,0),(.12,-8*a),(.34,x*a),(.55,y*a),(.72,y*a),(.88,28*a),(1,0)]
    CLIPS['tepis'+S]=(.8,False,{'hips.z':roll(58,84),'spine.z':[(0,0),(.34,16*a),(.6,6*a),(1,0)],'chest.z':[(0,0),(.34,10*a),(.6,2*a),(1,0)],
        'hop':[(0,0),(.12,-.06),(.34,.2),(.55,-.06),(.72,-.28),(1,0)],
        'down.'+S:[(0,45),(.12,55),(.34,-72),(.55,-68),(.75,-25),(1,70)],'down.'+O:[(0,45),(.12,55),(.34,-82),(.55,-75),(.75,0),(1,70)],
        'elbow.'+S:[(0,45),(.34,4),(.6,8),(1,16)],'elbow.'+O:[(0,45),(.34,35),(.6,40),(1,16)],
        'hip.'+S:[(0,25),(.12,45),(.34,-8),(.72,20),(1,3)],'knee.'+S:[(0,35),(.12,75),(.34,6),(.72,30),(1,6)],
        'hip.'+O:[(0,25),(.12,45),(.34,48),(.72,35),(1,3)],'knee.'+O:[(0,35),(.12,75),(.34,85),(.72,55),(1,6)],
        'arm':[(0,20),(.34,28),(.72,25),(1,3)],'head.z':[(0,0),(.34,-14*a),(.72,-18*a),(1,0)],'fing':4})
    CLIPS['rendah'+S]=(.8,False,{'hips.z':roll(52,86),'spine.z':[(0,0),(.4,8*a),(1,0)],
        'hop':[(0,0),(.12,-.1),(.34,-.18),(.55,-.27),(.72,-.27),(.9,-.1),(1,0)],
        'down.'+S:[(0,45),(.34,-38),(.72,-42),(1,70)],'down.'+O:[(0,45),(.34,-48),(.72,-40),(1,70)],
        'arm':[(0,20),(.34,35),(.72,30),(1,3)],'elbow':[(0,45),(.34,10),(.72,20),(1,16)],
        'hip.'+S:[(0,25),(.12,55),(.34,30),(.72,25),(1,3)],'knee.'+S:[(0,35),(.12,95),(.34,70),(.72,30),(1,6)],
        'hip.'+O:[(0,25),(.12,55),(.34,5),(.72,45),(1,3)],'knee.'+O:[(0,35),(.12,95),(.34,8),(.72,70),(1,6)],'fing':4})
    CLIPS['samping'+S]=(.6,False,{'hips.z':[(0,0),(.35,14*a),(.65,16*a),(1,0)],'spine.z':[(0,0),(.35,15*a),(1,0)],
        'hop':[(0,0),(.35,.04),(1,0)],'down.'+S:[(0,45),(.35,-25),(.65,-30),(1,70)],'down.'+O:[(0,45),(.35,30),(1,70)],
        'arm':[(0,25),(.35,40),(1,3)],'elbow.'+S:[(0,60),(.35,6),(1,16)],'elbow.'+O:[(0,50),(.35,75),(1,16)],
        'hip.'+S:[(0,20),(.35,12),(1,3)],'knee.'+S:[(0,35),(.35,12),(1,6)],'hip.'+O:[(0,20),(.35,40),(1,3)],'knee.'+O:[(0,35),(.35,62),(1,6)],
        'head.z':[(0,0),(.35,-10*a),(1,0)],'fing':2})
CLIPS['jatuh']=(1.2,False,{'hips.x':[(0,0),(.2,-72),(.6,-80),(.85,-20),(1,0)],'knee':[(0,20),(.2,55),(.6,38),(.85,70),(1,6)],
   'hip':[(0,0),(.2,32),(.6,16),(.85,50),(1,3)],'arm':[(0,0),(.2,45),(1,3)],'down':[(0,60),(.2,5),(.6,30),(1,70)],'elbow':30,
   'head.x':[(0,0),(.2,28),(1,0)],'hop':[(0,0),(.12,.08),(.25,0),(1,0)]})

# buang data yang tidak dipakai lagi (animasi lama)
def padat(j,blob):
    pakai=[]
    def a(i):
        if i not in pakai: pakai.append(i)
        return pakai.index(i)
    for m in j['meshes']:
        for p in m['primitives']:
            p['attributes']={k:a(v) for k,v in p['attributes'].items()};p['indices']=a(p['indices'])
            p['targets']=[{k:a(v) for k,v in t.items()} for t in p.get('targets',[])]
            if not p['targets']: del p['targets']
    for s in j.get('skins',[]): s['inverseBindMatrices']=a(s['inverseBindMatrices'])
    for an in j['animations']:
        for s in an['samplers']: s['input']=a(s['input']);s['output']=a(s['output'])
    baru=bytearray();views=[]
    def v(i):
        o=j['bufferViews'][i];baru.extend(b'\0'*(-len(baru)%4));b=blob[o.get('byteOffset',0):][:o['byteLength']]
        views.append({**o,'byteOffset':len(baru)});baru.extend(b);return len(views)-1
    acc=[dict(j['accessors'][i]) for i in pakai]
    for x in acc: x['bufferView']=v(x['bufferView'])
    for im in j.get('images',[]): im['bufferView']=v(im['bufferView'])
    j['accessors']=acc;j['bufferViews']=views
    return baru

def bake(path):
    d=open(path,'rb').read();n=struct.unpack('<I',d[12:16])[0];j=json.loads(d[20:20+n]);blob=bytearray(d[28+n:])
    j.pop('_av',None);j.pop('_aa',None);j.pop('animations',None)
    N=j['nodes'];J=j['skins'][0]['joints'];B={N[i]['name']:i for i in J}
    par={c:i for i in J for c in N[i].get('children',[])}
    def acc(a,ty,**kw):
        blob.extend(b'\0'*(-len(blob)%4));j['bufferViews'].append({'buffer':0,'byteOffset':len(blob),'byteLength':a.nbytes});blob.extend(a.tobytes())
        j['accessors'].append({'bufferView':len(j['bufferViews'])-1,'componentType':5126,'count':len(a),'type':ty,**kw});return len(j['accessors'])-1
    j['animations']=[]
    for name,(dur,loop,c) in CLIPS.items():
        F=int(round(dur*30))+1;t=np.linspace(0,1,F)
        def g(k,S=''):
            v=c.get(k+'.'+S if S else k,c.get(k,0))
            return spline(v,t,loop) if isinstance(v,list) else np.full(F,v,float)
        e=lambda b,x=0,y=0,z=0: qm(qm(q(1,np.zeros(F)+y),q(0,np.zeros(F)+x)),q(2,np.zeros(F)+z))
        R={b:e(b,g(b+'.x'),g(b+'.y'),g(b+'.z')) for b in ('hips','spine','chest','head')}
        for S,m in (('L',1),('R',-1)):
            R['arm'+S]=qm(q(0,-g('arm',S)),q(2,-m*g('down',S)))
            R['fore'+S]=q(1,-m*g('elbow',S))
            R['hand'+S]=q(2,-m*g('hand',S))
            f=g('fing',S);R['fingA'+S]=q(2,-m*f);R['fingB'+S]=q(2,-m*f*1.2);R['thumb'+S]=q(2,-m*f*.5)
            R['thigh'+S]=qm(q(1,g('thighy',S)),q(0,-g('hip',S)))
            R['shin'+S]=q(0,g('knee',S))
            # telapak ikut datar bila menapak, plus gerak pergelangan
            R['foot'+S]=qm(q(1,g('footy',S)),q(0,-g('ankle',S)))
        # FK untuk mengunci kaki ke tanah
        W={}
        def fk(i):
            if i not in W:
                nm=N[i]['name'];off=np.array(N[i]['translation'])
                if i in par:
                    M,p=fk(par[i]);W[i]=(M@mat(R[nm]),p+M@off)
                else: W[i]=(mat(R[nm]),np.tile(off,(F,1)))
            return W[i]
        low=np.full(F,9.0)
        for nm,pts in (('footL',[(0,-.055,-.04),(0,-.055,.09)]),('footR',[(0,-.055,-.04),(0,-.055,.09)]),('hips',[(0,-.09,-.07)])):
            M,p=fk(B[nm])
            for o in pts: low=np.minimum(low,(p+M@np.array(o))[:,1])
        rest=np.array(N[B['hips']]['translation'])
        pos=np.tile(rest,(F,1));pos[:,1]+=-low+g('hop')
        ti=acc((t*dur).astype('<f4'),'SCALAR',min=[0],max=[float(np.float32(dur))])
        an={'name':name,'samplers':[],'channels':[]}
        def add(node,pathn,data,ty):
            an['samplers'].append({'input':ti,'output':acc(data.astype('<f4'),ty)})
            an['channels'].append({'sampler':len(an['samplers'])-1,'target':{'node':node,'path':pathn}})
        for nm,v in R.items(): add(B[nm],'rotation',v,'VEC4')
        add(B['hips'],'translation',pos,'VEC3')
        j['animations'].append(an)
    blob=padat(j,blob);blob.extend(b'\0'*(-len(blob)%4));j['buffers'][0]['byteLength']=len(blob)
    js=json.dumps(j).encode();js+=b' '*(-len(js)%4)
    open(path,'wb').write(struct.pack('<III',0x46546C67,2,28+len(js)+len(blob))+struct.pack('<II',len(js),0x4E4F534A)+js+struct.pack('<II',len(blob),0x004E4942)+blob)

for p in sys.argv[1:]: bake(p); print('ok',p)

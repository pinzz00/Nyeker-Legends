#!/usr/bin/env python3
"""Tulis ulang animasi ke GLB yang sudah bertulang.  Pakai: python3 -I anim.py model.glb [...]
Sudut dalam derajat, waktu 0..1. Ubah CLIPS lalu jalankan lagi."""
import struct,json,sys,numpy as np

def spline(keys,t,loop):
    k=np.array(keys,float);x,v=k[:,0],k[:,1]
    if loop:
        x,v=x[x<1],v[x<1]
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
W=lambda t,n,d=0: np.sin(2*np.pi*(n*t-d))
# gerak susulan: pegas teredam (kaku rad/s, redaman) dibakar ke klip
PEGAS={'spine':(30,.7),'chest':(24,.65),'head':(20,.6),'arm':(24,.65),'fore':(20,.52),'hand':(18,.45),'fing':(16,.5),'thumb':(16,.5)}
def pegas(Q,k,z,dt,loop):
    Q=Q.copy()
    for i in range(1,len(Q)):
        if Q[i]@Q[i-1]<0: Q[i]*=-1
    x=Q[0].copy();v=0*x;out=[]
    for tuju in (np.r_[Q[:-1],Q[:-1],Q] if loop else Q):
        for _ in range(4): v+=(k*k*(tuju-x)-2*z*k*v)*dt/4;x+=v*dt/4
        out.append(x.copy())
    out=np.array(out)[-len(Q):]
    if not loop:
        w=np.clip((np.linspace(0,1,len(Q))-.75)/.25,0,1)[:,None];out+=(Q-out)*w*w*(3-2*w)
    return out/np.linalg.norm(out,axis=1,keepdims=True)
def halus(a,loop,s=1.4):
    r=4;w=np.exp(-.5*(np.arange(-r,r+1)/s)**2);w/=w.sum()
    if loop: return (lambda b:np.r_[b,b[:1]])(np.convolve(np.pad(a[:-1],r,'wrap'),w,'valid'))
    b=np.convolve(np.pad(a,r,'reflect',reflect_type='odd'),w,'valid');b[0],b[-1]=a[0],a[-1];return b
K=lambda *v:[(i/(len(v)-1),a) for i,a in enumerate(v)]          # berjarak sama
def shift(k,d): return sorted(((t+d)%1,v) for t,v in k if t<1)  # geser fase (loop)

# ---- kurva siklus lari (0 = kaki menapak) ----
HIP=[(0,32),(.15,14),(.3,-8),(.4,-20),(.55,2),(.7,42),(.85,52)]
KNEE=[(0,18),(.15,42),(.3,24),(.4,28),(.55,80),(.7,108),(.85,55)]
ANKLE=[(0,6),(.15,18),(.3,2),(.4,-24),(.55,-12),(.7,0),(.85,6)]
ARM=[(0,-32),(.25,0),(.5,42),(.75,8)]
ELBOW=[(0,72),(.25,85),(.5,100),(.75,85)]

# nama: (durasi detik, loop, {kanal: nilai})  kanal tanpa L/R berlaku untuk dua sisi
def gait(c,l,h):
    c['hips.y']=K(-7,0,7,0,-7);c['chest.y']=K(16*l,0,-16*l,0,16*l);c['head.y']=K(7-16*l,0,16*l-7,0,7-16*l)
    c['hips.z']=[(0,0),(.2,4*l),(.5,0),(.7,-4*l)];c['spine.z']=[(0,0),(.2,-3*l),(.5,0),(.7,3*l)]
    c['hop']=[(0,.3*h),(.2,0),(.45,h),(.5,.3*h),(.7,0),(.95,h)]
    for S,d in (('L',0),('R',.5)):
        c['hand.'+S]=shift([(0,-8),(.25,6),(.5,12),(.75,-4)],d)
        c['armY.'+S]=shift([(0,-4*l),(.25,4*l),(.5,13*l),(.75,4*l)],d)
        c['down.'+S]=shift([(0,71),(.25,76),(.5,69),(.75,76)],d)
    b=c['spine.x'];n=min(l,1.3);P=lambda t,d: np.cos(4*np.pi*(t-d))
    c['geser']=lambda t:.011*n*np.sin(2*np.pi*t)
    c['spine.x']=lambda t,b=b:b+3.5*n*P(t,.2);c['chest.x']=lambda t,b=b:b/2-1.5*n*P(t,.28);c['head.x']=lambda t,b=b:-.9*b-2.5*n*P(t,.24)

def clip_lari():
    c={'spine.x':12,'chest.x':6,'head.x':-12,'down':72,'fing':38}
    gait(c,1,.025)
    for S,d in (('L',0),('R',.5)):
        c['hip.'+S]=shift(HIP,d);c['knee.'+S]=shift(KNEE,d);c['ankle.'+S]=shift(ANKLE,d)
        c['arm.'+S]=shift(ARM,d);c['elbow.'+S]=shift(ELBOW,d)
    return (.62,True,c)

CLIPS={
 'idle':(7.2,True,{                        # napas 2x, pindah tumpuan 1x
   'geser':lambda t:.014*W(t,1),'hips.z':lambda t:2.2*W(t,1,.06),'spine.z':lambda t:-2.6*W(t,1,.11),'chest.z':lambda t:-.8*W(t,1,.16),
   'hips.y':lambda t:2.5*W(t,1,.3),'spine.x':lambda t:2+.7*W(t,2),'chest.x':lambda t:-1.6*W(t,2,.05),
   'head.y':lambda t:9*W(t,1,.2)+4*W(t,2,.4),'head.x':lambda t:1+1.6*W(t,2,.12)+W(t,3),'head.z':lambda t:1.6*W(t,1,.35),
   'down.L':lambda t:74-2*W(t,2,.08),'down.R':lambda t:75-2*W(t,2,.11),'arm.L':lambda t:3+2.5*W(t,1,.25)+W(t,2,.2),
   'arm.R':lambda t:3-2.5*W(t,1,.25)+W(t,2,.26),'elbow.L':lambda t:16+4*W(t,2,.18),'elbow.R':lambda t:19+4*W(t,1,.45),
   'hand':lambda t:8+4*W(t,2,.28),'fing':lambda t:27+7*W(t,3,.2),
   'hip.L':lambda t:3-1.5*W(t,1),'hip.R':lambda t:1+1.5*W(t,1),'knee.L':lambda t:8-4*W(t,1),'knee.R':lambda t:8+4*W(t,1)}),
 'lari':clip_lari(),
 'tembak':(.8,False,{                       # bola lepas di ~25%
   'hip.R':[(0,-20),(.13,-32),(.26,28),(.42,62),(.58,44),(.8,8),(1,0)],'knee.R':[(0,55),(.13,100),(.26,22),(.42,18),(.58,40),(.8,20),(1,6)],
   'ankle.R':[(0,-8),(.13,-20),(.26,-32),(.5,-14),(1,0)],'silang.R':[(0,-3),(.26,2),(.45,10),(.7,3),(1,0)],
   'hip.L':[(0,20),(.13,14),(.26,6),(.45,-6),(.65,2),(1,3)],'knee.L':[(0,30),(.13,38),(.26,26),(.45,10),(.65,24),(1,6)],
   'spine.x':[(0,6),(.13,2),(.26,11),(.45,-5),(.7,8),(1,2)],'chest.x':[(0,0),(.26,6),(.45,-6),(1,0)],'spine.z':[(0,0),(.26,-8),(.5,-5),(1,0)],
   'hips.y':[(0,-10),(.13,-16),(.3,8),(.48,18),(.75,4),(1,0)],'chest.y':[(0,14),(.13,22),(.3,-6),(.48,-24),(.75,-6),(1,0)],
   'head.x':[(0,6),(.2,20),(.4,8),(.7,-4),(1,0)],'head.y':[(0,-6),(.13,-10),(.48,8),(1,0)],
   'arm.L':[(0,15),(.13,30),(.26,40),(.45,12),(.7,-6),(1,3)],'arm.R':[(0,-10),(.13,-24),(.26,-28),(.48,20),(.72,12),(1,3)],
   'down.L':[(0,55),(.13,30),(.26,22),(.5,42),(1,74)],'down.R':[(0,62),(.26,48),(.45,56),(1,74)],
   'elbow.L':[(0,30),(.26,18),(.5,42),(1,16)],'elbow.R':[(0,40),(.26,30),(.45,62),(1,16)],
   'fing':[(0,30),(.2,8),(.6,14),(1,25)],'hop':[(0,0),(.36,0),(.5,.03),(.66,0),(1,0)]}),
 'oper':(.6,False,{                         # kaki bagian dalam, ayunan lanjut
   'hip.R':[(0,-14),(.15,-20),(.28,18),(.5,36),(.75,16),(1,0)],'knee.R':[(0,42),(.15,56),(.28,18),(.5,14),(.75,22),(1,6)],'ankle.R':[(0,0),(.3,8),(1,0)],
   'footy.R':[(0,-28),(.25,-56),(.55,-42),(1,0)],'thighy.R':[(0,-12),(.3,-28),(.6,-18),(1,0)],'silang.R':[(0,-3),(.3,2),(.55,7),(1,0)],
   'hip.L':[(0,12),(.3,6),(1,3)],'knee.L':[(0,24),(.28,28),(.55,14),(1,6)],'spine.x':[(0,7),(.28,11),(.6,3),(1,2)],'spine.z':[(0,0),(.3,-5),(1,0)],
   'hips.y':[(0,-6),(.15,-9),(.45,9),(1,0)],'chest.y':[(0,10),(.15,13),(.45,-13),(1,0)],'head.x':[(0,8),(.28,17),(.6,4),(1,0)],
   'arm.L':[(0,10),(.3,28),(.7,8),(1,3)],'arm.R':[(0,-6),(.3,-20),(.7,4),(1,3)],'down.L':[(0,60),(.3,40),(1,74)],'down.R':[(0,66),(.35,58),(1,74)],
   'elbow.L':[(0,26),(.3,20),(1,16)],'elbow.R':[(0,28),(.35,44),(1,16)],'fing':22}),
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
   'hip':[(0,18),(.15,40),(.35,-4),(.6,14),(.82,26)],'knee.L':[(0,36),(.15,78),(.35,8),(.6,58),(.82,50)],'knee.R':[(0,36),(.15,78),(.35,14),(.6,30),(.82,50)],
   'ankle':[(0,14),(.15,24),(.35,-28),(.6,-10),(.82,16)],'spine.x':[(0,9),(.15,18),(.45,-9),(.82,5)],'head.x':[(0,0),(.15,9),(.45,-16),(.82,-4)],
   'chest.y':K(0,9,0,-9,0),'spine.z':K(0,4,0,-4,0),'head.z':K(0,-6,0,6,0),
   'down.L':[(0,-35),(.15,-12),(.45,-74),(.7,-50)],'down.R':[(0,-48),(.2,-20),(.52,-66),(.76,-62)],
   'arm.L':[(0,6),(.15,22),(.45,-4),(.7,8)],'arm.R':[(0,10),(.22,24),(.52,0),(.76,6)],
   'elbow.L':[(0,60),(.15,92),(.45,14),(.7,48)],'elbow.R':[(0,50),(.22,96),(.52,24),(.76,40)],'fing':[(0,60),(.45,45),(.82,60)]}),
}

def skala(k,f,dasar=0): return [(t,dasar+(v-dasar)*f) for t,v in k]
def siklus(dur,kaki,lutut,lengan,siku,bungkuk,loncat):
    c={'spine.x':bungkuk,'chest.x':bungkuk/2,'head.x':-bungkuk*.9,'down':72,'fing':34}
    gait(c,lengan,loncat)
    for S,d in (('L',0),('R',.5)):
        c['hip.'+S]=shift(skala(HIP,kaki),d);c['knee.'+S]=shift(skala(KNEE,lutut,8),d);c['ankle.'+S]=shift(skala(ANKLE,kaki),d)
        c['arm.'+S]=shift(skala(ARM,lengan),d);c['elbow.'+S]=shift(skala(ELBOW,siku),d)
    return (dur,True,c)

# gerakan tambahan: jalan, sprint, kontrol, sundul, tekel, dan aksi kiper
CLIPS['lari']=siklus(.62,.85,.92,1,1,12,.025)
CLIPS['jalan']=siklus(1.0,.48,.45,.5,.45,5,.006)
CLIPS['sprint']=siklus(.5,1.0,1.0,1.4,1.05,22,.045)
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
# r38: bobot dan momentum untuk klip tanpa bola
CLIPS['lari']=siklus(.62,.9,1.0,1.2,1.1,13,.038)
CLIPS['jalan']=siklus(1.0,.5,.5,.68,.6,6,.012)
CLIPS['sprint']=siklus(.5,1.08,1.12,1.65,1.1,28,.06)
def ubah(n,**k): CLIPS[n][2].update({a.replace('_','.'):v for a,v in k.items()})
ubah('idle',geser=lambda t:.024*W(t,1),hips_z=lambda t:3.6*W(t,1,.06),chest_x=lambda t:-2.8*W(t,2,.05),knee_L=lambda t:10-7*W(t,1),knee_R=lambda t:10+7*W(t,1))
ubah('pusing',geser=lambda t:.03*W(t,1),hips_z=K(0,-9,0,9,0),chest_z=K(0,15,0,-15,0),head_z=K(24,0,-24,0,24),arm=K(30,8,30,8,30),down=K(52,66,52,66,52))
ubah('gol',hop=[(0,0),(.18,0),(.3,.08),(.5,.22),(.7,.08),(.82,0)],knee_L=[(0,44),(.15,88),(.35,8),(.6,62),(.82,70)],knee_R=[(0,44),(.15,88),(.35,14),(.6,32),(.82,70)])
ubah('jatuh',hips_x=[(0,0),(.2,-72),(.29,-88),(.38,-70),(.48,-84),(.6,-80),(.85,-20),(1,0)],arm_L=[(0,0),(.2,70),(.35,20),(.6,30),(1,3)],
   arm_R=[(0,0),(.2,20),(.35,65),(.6,10),(1,3)],knee=[(0,20),(.2,75),(.3,30),(.4,60),(.6,38),(.85,70),(1,6)],head_x=[(0,0),(.2,8),(.3,40),(.45,10),(.6,20),(1,0)])
ubah('rebut',hips_x=[(0,0),(.22,-55),(.6,-62),(.82,-20),(1,0)],arm_L=[(0,10),(.25,-65),(.6,-60),(1,3)],arm_R=[(0,10),(.25,40),(.6,25),(1,3)],down=[(0,65),(.25,20),(.6,30),(1,70)])
for S,a in (('L',-1),('R',1)):
    ubah('samping'+S,hips_z=[(0,0),(.12,-7*a),(.35,28*a),(.65,30*a),(1,0)],hop=[(0,0),(.12,-.05),(.35,.1),(.65,0),(1,0)])
    ubah('tepis'+S,hop=[(0,0),(.12,-.06),(.34,.22),(.55,-.06),(.68,-.3),(.76,-.18),(.86,-.28),(1,0)])
    ubah('rendah'+S,hop=[(0,0),(.12,-.1),(.34,-.18),(.55,-.29),(.64,-.18),(.74,-.27),(.9,-.1),(1,0)])

# selebrasi pencetak gol (2,4 dtk): ancang-ancang, lompat putar 180, mendarat kaki lebar, tahan
def D(*v): return [(s/2.4,a) for s,a in v]
CLIPS['siuuu']=(2.4,False,{
   'hips.y':D((0,0),(.3,-12),(.45,5),(.7,95),(.92,172),(1.05,180),(2.4,180)),
   'hop':D((0,0),(.42,0),(.57,.14),(.74,.24),(.91,.14),(1.05,0),(2.4,0)),
   'hip':D((0,3),(.27,42),(.45,-4),(.72,28),(.92,10),(1.1,34),(1.35,5),(2.4,5)),
   'knee':D((0,8),(.27,78),(.45,8),(.72,58),(.92,18),(1.1,62),(1.35,9),(2.4,9)),
   'ankle':D((0,0),(.27,20),(.45,-30),(.72,-18),(.92,-8),(1.1,18),(1.35,2),(2.4,2)),
   'silang':D((0,0),(.5,0),(.8,-14),(1.05,-24),(2.4,-24)),
   'thighy.L':D((0,0),(.8,0),(1.05,12),(2.4,12)),'thighy.R':D((0,0),(.8,0),(1.05,-12),(2.4,-12)),
   'spine.x':D((0,2),(.27,24),(.5,-6),(.75,4),(1.1,16),(1.35,-9),(1.7,-7),(2.4,-8)),
   'chest.x':D((0,0),(.27,8),(.5,-8),(1.1,6),(1.35,-13),(1.7,-10),(2.4,-11)),
   'head.x':D((0,0),(.27,10),(.6,-6),(1.1,8),(1.4,-16),(1.75,-12),(2.4,-13)),
   'down':D((0,72),(.27,66),(.48,0),(.72,-72),(.9,-45),(1.12,55),(1.3,63),(2.4,64)),
   'arm':D((0,3),(.27,-38),(.48,75),(.72,20),(.9,5),(1.12,-24),(1.35,-32),(2.4,-30)),
   'elbow':D((0,16),(.27,35),(.48,22),(.72,16),(1.12,4),(2.4,4)),
   'hand':D((0,8),(.72,8),(1.15,-8),(2.4,-6)),
   'fing':D((0,28),(.48,30),(.9,12),(1.15,0),(2.4,0))})

# meluncur pakai lutut: jatuh berlutut, badan condong ke belakang, kepal tangan
CLIPS['lutut']=(2.5,False,{
   'hip':D((0,5),(.25,15),(2.4,15)),'knee':D((0,30),(.25,108),(2.4,108)),'ankle':D((0,0),(.25,-35),(2.4,-35)),
   'spine.x':D((0,6),(.35,-12),(2.4,-10)),'chest.x':D((0,0),(.35,-14),(2.4,-12)),'head.x':D((0,0),(.4,-16),(2.4,-14)),
   'down':D((0,60),(.3,5),(.9,-25),(1.5,30),(1.8,-20),(2.4,-15)),'arm':D((0,3),(.3,20),(1.5,-30),(1.8,15),(2.4,10)),
   'elbow':D((0,20),(.3,25),(.9,70),(1.5,100),(1.8,50),(2.4,55)),'fing':D((0,30),(2.4,40))})
# pesawat: klip lari dengan kedua tangan terbentang
_l=CLIPS['lari']
_c={k:v for k,v in _l[2].items() if k.split('.')[0] not in ('arm','down','elbow','hand')}
_c.update({'arm':0,'down':0,'elbow':4,'hand':0,'fing':0,'spine.z':lambda t:9*np.sin(2*np.pi*t)})
CLIPS['pesawat']=(_l[0],True,_c)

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
    ada=[a['name'] for a in j.get('animations',[])]
    j.pop('_av',None);j.pop('_aa',None);j.pop('animations',None)
    N=j['nodes'];J=j['skins'][0]['joints'];B={N[i]['name']:i for i in J}
    par={c:i for i in J for c in N[i].get('children',[])}
    def acc(a,ty,**kw):
        blob.extend(b'\0'*(-len(blob)%4));j['bufferViews'].append({'buffer':0,'byteOffset':len(blob),'byteLength':a.nbytes});blob.extend(a.tobytes())
        j['accessors'].append({'bufferView':len(j['bufferViews'])-1,'componentType':5126,'count':len(a),'type':ty,**kw});return len(j['accessors'])-1
    j['animations']=[]
    for name,(dur,loop,c) in CLIPS.items():
        if 'penonton' in path and name not in ada: continue
        F=int(round(dur*60))+1;t=np.linspace(0,1,F)
        def g(k,S=''):
            v=c.get(k+'.'+S if S else k,c.get(k,0))
            tt=t
            if callable(v): return v(tt)
            return halus(spline(v,tt,loop),loop) if isinstance(v,list) else np.full(F,v,float)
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
        sx=g('geser');th=-np.degrees(np.arcsin(sx/.29))
        for S in 'LR': R['thigh'+S]=qm(q(2,th),R['thigh'+S]);R['foot'+S]=qm(q(2,-th),R['foot'+S])
        for S,m in (('L',1),('R',-1)):   # rapatkan kaki (rig aslinya mengangkang)
            a=9+g('silang',S);b=np.full(F,2.5)
            R['thigh'+S]=qm(q(2,-m*a),R['thigh'+S]);R['shin'+S]=qm(q(2,-m*b),R['shin'+S]);R['foot'+S]=qm(q(2,m*(a+b)),R['foot'+S])
            R['arm'+S]=qm(q(1,-m*g('armY',S)),R['arm'+S])
        for nm in R:
            for awal,(k,z) in PEGAS.items():
                if nm.startswith(awal): R[nm]=pegas(R[nm],k,z,dur/(F-1),loop)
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
        pos=np.tile(rest,(F,1));kunci=halus(-low,loop,2.2)
        pos[:,1]+=np.maximum(kunci,-low-.006)+g('hop');pos[:,0]+=sx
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

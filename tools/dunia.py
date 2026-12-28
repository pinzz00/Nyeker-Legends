#!/usr/bin/env python3
"""Bangun lapangan kampung -> model/dunia.glb (satu mesh, warna vertex).
UV.x > 0 = penonton (fase lompat), UV.x < 0 = tanah (dapat tekstur). Jalankan: python3 tools/dunia.py"""
import numpy as np,struct,json,math,random
random.seed(7);V=[];C=[];U=[]
def hx(h): return np.array([int(h[i:i+2],16) for i in (0,2,4)])/255
def tri(a,b,c,col,u=0):
    V.extend([a,b,c]);C.extend([hx(col) if isinstance(col,str) else col]*3);U.extend([u]*3)
def quad(a,b,c,d,col,u=0): tri(a,b,c,col,u);tri(a,c,d,col,u)
def prisma(x,y,z,r0,r1,h,n,col,u=0,tutup=True):
    p=lambda r,yy,i:(x+r*math.cos(i*6.2832/n),yy,z-r*math.sin(i*6.2832/n))
    for i in range(n):
        quad(p(r0,y,i),p(r0,y,i+1),p(r1,y+h,i+1),p(r1,y+h,i),col,u)
        if tutup and r1>0: tri((x,y+h,z),p(r1,y+h,i),p(r1,y+h,i+1),col,u)
def kotak(x,y,z,w,h,d,col,u=0):
    a,b,c,e=x-w/2,x+w/2,z-d/2,z+d/2;t=y+h
    quad((a,y,e),(b,y,e),(b,t,e),(a,t,e),col,u);quad((b,y,c),(a,y,c),(a,t,c),(b,t,c),col,u)
    quad((a,y,c),(a,y,e),(a,t,e),(a,t,c),col,u);quad((b,y,e),(b,y,c),(b,t,c),(b,t,e),col,u)
    quad((a,t,e),(b,t,e),(b,t,c),(a,t,c),col,u)
# tanah: rumput bergaris, bercak tanah di depan gawang dan tengah
def noise(x,z,sk,seed):
    def h(i,k): return (math.sin(i*127.1+k*311.7+seed*74.7)*43758.5453)%1
    x/=sk;z/=sk;i,k=math.floor(x),math.floor(z);a,b=x-i,z-k;a=a*a*(3-2*a);b=b*b*(3-2*b)
    return (h(i,k)*(1-a)+h(i+1,k)*a)*(1-b)+(h(i,k+1)*(1-a)+h(i+1,k+1)*a)*b
def mix(a,b,t): return a+(b-a)*max(0,min(1,t))
def rumput(x,z):   # rumput hijau dengan bagian botak cokelat muda
    c=mix(hx('6c9f2e'),hx('83b23a'),(noise(x,z,3,1)-.3)*2.5)
    botak=(noise(x,z,3.2,3)*.65+noise(x,z,1.1,4)*.35-.6)*4
    for cx,cz,r in ((0,0,7),(-20,0,4),(20,0,4)):
        botak=max(botak,(1-math.hypot(x-cx,z-cz)/r)*1.6+(noise(x,z,1.3,6)-.5)*1.6)
    botak=max(botak,(1-abs(abs(x)-21.3)/1.6)*(1-abs(z)/10)*1.5)
    return mix(c,hx('b59a5b'),min(botak,.9))*(1+(noise(x,z,.9,5)-.5)*.1)
g={(i,k):rumput(i*.8,k*.8) for i in range(-50,51) for k in range(-56,28)}
for i in range(-50,50):
    for k in range(-56,27):
        q=[((i+a)*.8,0,(k+b)*.8) for a,b in ((0,1),(1,1),(1,0),(0,0))];cq=[g[i+a,k+b] for a,b in ((0,1),(1,1),(1,0),(0,0))]
        for t in ((0,1,2),(0,2,3)): V.extend([q[n] for n in t]);C.extend([cq[n] for n in t]);U.extend([-1]*3)
# garis putih
def garis(pts,w=.13):
    for (x0,z0),(x1,z1) in zip(pts,pts[1:]):
        L=math.hypot(x1-x0,z1-z0);dx,dz=(x1-x0)/L*w/2,(z1-z0)/L*w/2
        quad((x0-dx+dz,.02,z0-dz-dx),(x0-dx-dz,.02,z0-dz+dx),(x1+dx-dz,.02,z1+dz+dx),(x1+dx+dz,.02,z1+dz-dx),'eef0dc')
def busur(cx,cz,r,a0,a1): garis([(cx+r*math.cos(a0+(a1-a0)*i/24),cz+r*math.sin(a0+(a1-a0)*i/24)) for i in range(25)])
garis([(-20,-12),(20,-12),(20,12),(-20,12),(-20,-12)]);garis([(0,-12),(0,12)])
busur(0,0,3.3,0,6.2832);busur(0,0,.09,0,6.2832)
for s in (-1,1):
    for d,h in ((6,7),(2.5,3.8)): garis([(20*s,-h),((20-d)*s,-h),((20-d)*s,h),(20*s,h)])
    busur((20-4.4)*s,0,3.2,(math.pi if s>0 else 0)-1.047,(math.pi if s>0 else 0)+1.047)
    for t in (-1,1):
        a=math.atan2(-t,-s);busur(20*s,12*t,.6,a-.785,a+.785)
# pagar bambu keliling
for x0,z0,x1,z1 in ((-21.6,14.3,-2,14.3),(2,14.3,21.6,14.3),(-21.6,-12.8,-21.6,14.3),(21.6,-12.8,21.6,14.3)):
    L=math.hypot(x1-x0,z1-z0);n=int(L)
    for i in range(n+1): kotak(x0+(x1-x0)*i/n,0,z0+(z1-z0)*i/n,.12,.6,.12,'9c7b48')
    kotak((x0+x1)/2,.4,(z0+z1)/2,max(abs(x1-x0),.07),.08,max(abs(z1-z0),.07),'8a6c3f')
for _ in range(900):   # rumpun rumput
    x,z=random.uniform(-32,32),random.uniform(-28,17)
    if abs(x)<20.5 and abs(z)<12.3: continue
    for j in range(3):
        dx=(j-1)*.09
        tri((x+dx-.04,0,z),(x+dx+.04,0,z),(x+dx*2,random.uniform(.18,.38),z),random.choice(['4f8a2c','6da83a','86b84a']))
def orang(x,y,z,s):
    u=random.uniform(.05,1)
    baju=random.choice(['d9534f','f2c14e','4a7fc1','eeeeee','e8772e','3fa66b','8e5bb5','f27ea9'])
    kulit=random.choice(['c68a62','b3774f','d9a27a'])
    for dx in (-.09,.09): kotak(x+dx*s,y,z,.11*s,.42*s,.13*s,random.choice(['333a4a','5a4636']),u)
    prisma(x,y+.42*s,z,.2*s,.17*s,.45*s,6,baju,u)
    angkat=random.random()<.3
    for dx in (-1,1): kotak(x+dx*.23*s,y+(.82 if angkat else .5)*s,z,.08*s,.34*s,.09*s,kulit,u)
    prisma(x,y+.89*s,z,.1*s,.16*s,.13*s,6,kulit,u,False);prisma(x,y+1.02*s,z,.16*s,.13*s,.1*s,6,kulit,u,False)
    prisma(x,y+1.12*s,z,.15*s,.05*s,.1*s,6,random.choice(['1c1512','2b1d14']),u)
# pagar bambu dan umbul-umbul
for i in range(-21,22):
    kotak(i,0,-12.8,.12,.75,.12,'c9a45c')
kotak(0,.55,-12.8,42,.08,.07,'b8914c');kotak(0,.3,-12.8,42,.08,.07,'b8914c')
for i in range(-21,22,6): kotak(i,0,-14.6,.12,3.9,.12,'d8b56a')
for i in range(84):
    x=-21+i*.5;sag=lambda q:3.85-.5*math.sin(math.pi*((q+21)%6)/6)
    quad((x,sag(x),-14.55),(x+.5,sag(x+.5),-14.55),(x+.5,sag(x+.5)-.03,-14.55),(x,sag(x)-.03,-14.55),'555555')
    tri((x+.05,sag(x+.05),-14.5),(x+.25,sag(x+.25)-.45,-14.5),(x+.45,sag(x+.45),-14.5),['e23b3b','ffffff','f2c14e','2f7fd0'][i%4])
def atap(x,y,z,w,h,d,col,col2):
    a,b,c,e=x-w/2,x+w/2,z-d/2,z+d/2
    quad((a,y,e),(b,y,e),(b,y+h,z),(a,y+h,z),col);quad((b,y,c),(a,y,c),(a,y+h,z),(b,y+h,z),col2)
    tri((a,y,c),(a,y,e),(a,y+h,z),col2);tri((b,y,e),(b,y,c),(b,y+h,z),col2)
    for i in range(1,int(w/.45)): q=a+i*.45;quad((q,y+.01,e+.02),(q+.07,y+.01,e+.02),(q+.07,y+h+.01,z+.02),(q,y+h+.01,z+.02),col2)
# pohon: (x, z, jenis, tinggi, putar), jenis 3-5 versi ringan; bayangannya digelapkan di tanah
POHON=json.load(open('tools/desa_pohon.json'))
# bangku kayu panjang penonton
for dz in (-.11,.11): kotak(0,.38,-13.8+dz,6.2,.07,.2,'a87340')
for x in (-2.9,-1,1,2.9):
    for dz in (-.15,.15): kotak(x,0,-13.8+dz,.11,.38,.09,'80542e')
for n in range(0,len(V),3):
    if U[n]>=0: continue
    for m in (n,n+1,n+2):
        x,_,z=V[m];g=max([0]+[1-math.hypot(x-(px-h*.25),z-(pz-h*.25))/(h*.4) for px,pz,_j,h,_a in POHON])
        C[m]=C[m]*(1-.4*min(1,g*1.8))
# tanah luar sampai jauh, kotak besar supaya ringan; warnanya menyambung dari tepi tanah dalam
def luar(x,z):
    cx,cz=max(-40,min(40,x)),max(-44.8,min(21.6,z))
    jauh=mix(hx('6c9a34'),hx('9a8c50'),(noise(x,z,22,7)-.4)*3)
    return mix(rumput(cx,cz),jauh,math.hypot(x-cx,z-cz)/14)
xs=[-160,-120,-90,-65,-50]+list(range(-40,41,8))+[50,65,90,120,160]
zs=[-200,-150,-110,-80,-60]+[-44.8,-36,-28,-20,-12,-4,4,12,21.6]+[30,42,60,90]
for x0,x1 in zip(xs,xs[1:]):
    for z0,z1 in zip(zs,zs[1:]):
        if x0>=-40 and x1<=40 and z0>=-44.8 and z1<=21.6: continue
        q=[(x0,0,z1),(x1,0,z1),(x1,0,z0),(x0,0,z0)]
        for t in ((0,1,2),(0,2,3)):
            V.extend([q[n] for n in t]);C.extend([luar(q[n][0],q[n][2]) for n in t]);U.extend([-1]*3)
# desa jauh (buat free cam): pohon dan rumah sangat sederhana, ikut satu mesh
rj=random.Random(33)
def pohon_jauh(x,z,s):
    prisma(x,0,z,.22*s,.16*s,1.6*s,4,'6d4c2f',tutup=False)
    col=rj.choice(['3f8f2a','4ea332','5fb53a','357d27'])
    for dx,dy,r in ((0,1.3,1.5),(-.8,1.7,1.0),(.8,1.9,1.0)):
        prisma(x+dx*s,dy*s,z,r*.6*s,r*s,r*.55*s,6,col,tutup=False);prisma(x+dx*s,(dy+r*.55)*s,z,r*s,0,r*.8*s,6,col)
def rumah_jauh(x,z):
    w,d=rj.uniform(4,5.5),rj.uniform(3,3.8);kotak(x,0,z,w,2.2,d,rj.choice(['e8d9b5','d9e4da','b98556','efe9dd']))
    a,b,c,e=x-w/2-.4,x+w/2+.4,z-d/2-.5,z+d/2+.5;col=rj.choice(['b5522f','a04a2c','8f9499'])
    quad((a,2.2,e),(b,2.2,e),(b,3.6,z),(a,3.6,z),col);quad((b,2.2,c),(a,2.2,c),(a,3.6,z),(b,3.6,z),col)
    tri((a,2.2,c),(a,2.2,e),(a,3.6,z),col);tri((b,2.2,e),(b,2.2,c),(b,3.6,z),col)
    for sg in (-1,1): kotak(x,0,z+sg*(d/2+.02),.8,1.4,.05,'5a3a22')
isi=[]
def jauh(n,jarak,buat):
    while n:
        x,z=rj.uniform(-95,95),rj.uniform(-105,65)
        if (abs(x)<44 and -38<z<39) or any((x-a)**2+(z-b)**2<jarak**2 for a,b in isi): continue
        isi.append((x,z));buat(x,z);n-=1
jauh(45,9,rumah_jauh);jauh(260,4.2,lambda x,z:pohon_jauh(x,z,rj.uniform(.9,1.9)))
P=np.array(V,'<f4');Nn=np.cross(P[1::3]-P[0::3],P[2::3]-P[0::3]);Nn/=np.linalg.norm(Nn,axis=1,keepdims=True)+1e-9
def simpan(path):
    col=(np.array(C)**2.2).astype('<f4');uv=np.c_[U,np.zeros(len(U))].astype('<f4')
    arr=[P,np.repeat(Nn,3,0).astype('<f4'),col,uv];bl=b'';views=[];acc=[]
    for i,a in enumerate(arr):
        views.append({'buffer':0,'byteOffset':len(bl),'byteLength':a.nbytes});bl+=a.tobytes()
        acc.append({'bufferView':i,'componentType':5126,'count':len(a),'type':'VEC%d'%a.shape[1]})
    acc[0].update(min=P.min(0).tolist(),max=P.max(0).tolist())
    j={'asset':{'version':'2.0'},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'mesh':0,'name':'dunia'}],
       'meshes':[{'primitives':[{'attributes':{'POSITION':0,'NORMAL':1,'COLOR_0':2,'TEXCOORD_0':3}}]}],'accessors':acc,'bufferViews':views,'buffers':[{'byteLength':len(bl)}]}
    s=json.dumps(j).encode();s+=b' '*(-len(s)%4)
    open(path,'wb').write(struct.pack('<III',0x46546C67,2,28+len(s)+len(bl))+struct.pack('<II',len(s),0x4E4F534A)+s+struct.pack('<II',len(bl),0x004E4942)+bl)
if __name__=='__main__': simpan('model/dunia.glb');open('pohon_posisi.gd','w').write('# dibuat tools/dunia.py\nconst DATA := [\n'+''.join('\t[%.2f, %.2f, %d, %.2f, %.2f],\n'%p for p in map(tuple,POHON))+']\n');print(len(P)//3,'segitiga')

# Wajah geometri asli: mulut, gigi, lidah, bola mata, kelopak, morph seluruh wajah + tekstur wajah 1024.
# Jalankan SEKALI pada karakter_pemain_anak_1.glb lama: python3 tools/wajah.py model/karakter_pemain_anak_1.glb
import json,struct,sys,io,os,numpy as np,cv2
from PIL import Image
path=sys.argv[1]
d=open(path,'rb').read();n=struct.unpack('<I',d[12:16])[0];j=json.loads(d[20:20+n]);bn=d[28+n:]
T={5121:np.uint8,5123:np.uint16,5125:np.uint32,5126:np.float32};K={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}
def get(i):
    a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];k=K[a['type']]
    return np.frombuffer(bn,T[a['componentType']],a['count']*k,v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(a['count'],k)
mesh=j['meshes'][0];pr=mesh['primitives'][0];assert 'kedip' not in mesh.get('extras',{}).get('targetNames',[]),'sudah diproses'
NAMA=['POSITION','NORMAL','TEXCOORD_0','TEXCOORD_1','JOINTS_0','WEIGHTS_0']
V={k:[r for r in get(pr['attributes'][k]).astype(float)] for k in NAMA}
I=get(pr['indices']).reshape(-1,3).astype(int).tolist()
im=j['images'][0];bv=j['bufferViews'][im['bufferView']]
tex=np.array(Image.open(io.BytesIO(bn[bv.get('byteOffset',0):][:bv['byteLength']])).convert('RGB'))
P0=np.array(V['POSITION']);UV0=np.array(V['TEXCOORD_0']);I0=np.array(I)
def warna(uv):
    h,w=tex.shape[:2];uv=uv%1;return tex[(uv[...,1]*h).astype(int)%h,(uv[...,0]*w).astype(int)%w]
sm=lambda v:(lambda u:u*u*(3-2*u))(np.clip(v,0,1))
P_=lambda i:V['POSITION'][i]
key=lambda i:tuple(np.round(P_(i),5))
def tambah(vals):
    for k in NAMA:V[k].append(vals[k])
    return len(V['POSITION'])-1
def campur(a,b,t):
    v={k:V[k][a]*(1-t)+V[k][b]*t for k in NAMA}
    v['JOINTS_0']=V['JOINTS_0'][a if t<.5 else b];v['WEIGHTS_0']=V['WEIGHTS_0'][a if t<.5 else b]
    return tambah(v)

# 1. rapatkan segitiga wajah depan (tanpa retak)
belah=set()
for t in I:
    c=sum(P_(i) for i in t)/3
    if c[2]>.03 and .735<c[1]<.95 and abs(c[0])<.12:
        for a,b in ((0,1),(1,2),(2,0)):belah.add(frozenset((key(t[a]),key(t[b]))))
mid={};baru=[]
def M(a,b):
    k=(min(a,b),max(a,b))
    if k not in mid:mid[k]=campur(k[0],k[1],.5)
    return mid[k]
for t in I:
    s=[frozenset((key(t[a]),key(t[(a+1)%3]))) in belah for a in range(3)]
    if not any(s):baru.append(t);continue
    if all(s):
        a,b,c=t;x,y,z=M(a,b),M(b,c),M(c,a);baru+=[[a,x,z],[x,b,y],[z,y,c],[x,y,z]];continue
    r=next(i for i in range(3) if s[i] and not s[(i+2)%3]);a,b,c=(t[(r+i)%3] for i in range(3))
    x=M(a,b)
    if s[(r+1)%3]:y=M(b,c);baru+=[[x,b,y],[a,x,y],[a,y,c]]
    else:baru+=[[a,x,c],[x,b,c]]
I=baru

# kedalaman permukaan asli di (x,y)
A,B,C=P0[I0[:,0]],P0[I0[:,1]],P0[I0[:,2]]
def zat(x,y):
    den=(B[:,1]-C[:,1])*(A[:,0]-C[:,0])+(C[:,0]-B[:,0])*(A[:,1]-C[:,1]);ok=abs(den)>1e-12;den=np.where(ok,den,1)
    u=((B[:,1]-C[:,1])*(x-C[:,0])+(C[:,0]-B[:,0])*(y-C[:,1]))/den
    v=((C[:,1]-A[:,1])*(x-C[:,0])+(A[:,0]-C[:,0])*(y-C[:,1]))/den
    m=ok&(u>=-1e-6)&(v>=-1e-6)&(u+v<=1+1e-6)
    z=u*A[:,2]+v*B[:,2]+(1-u-v)*C[:,2]
    q=z[m&(z<.175)];return q.max() if len(q) else np.nan

# 2. lubangi mulut & mata
def lubang(cx,cy,rx,ry):
    global I
    f=lambda p:((p[0]-cx)/rx)**2+((p[1]-cy)/ry)**2-1
    cut={};tepi={};out=[]
    def potong(a,b):
        if key(a)>key(b):a,b=b,a
        if (a,b) not in cut:
            lo,hi=0.,1.;s=f(P_(a))<0
            for _ in range(30):
                m=(lo+hi)/2
                if (f(P_(a)*(1-m)+P_(b)*m)<0)==s:lo=m
                else:hi=m
            cut[(a,b)]=i=campur(a,b,hi);tepi[key(i)]=i
        return cut[(a,b)]
    for t in I:
        fv=[f(P_(i)) for i in t]
        if min(fv)>=0 or sum(P_(i) for i in t)[2]/3<.03:out.append(t);continue
        poli=[]
        for k in range(3):
            a,b=t[k],t[(k+1)%3]
            if fv[k]>=0:poli.append(a)
            if (fv[k]>=0)!=(fv[(k+1)%3]>=0):poli.append(potong(a,b))
        out+=[[poli[0],poli[k],poli[k+1]] for k in range(1,len(poli)-1)]
    I=out
    return list(tepi.values())

NM=['senang','sedih','marah','teriak','kaget','rapat','kedip','sipit','lirik_x','lirik_y']
D={'teriak':.032,'kaget':.022}
def g(x,y,cx,cy,sx,sy):return np.exp(-((abs(x)-cx)/sx)**2-((y-cy)/sy)**2)
def bidang(m,p):   # gerak kulit di posisi p
    x,y,z=p;s=np.sign(x);v=np.zeros(3)
    rahang=D.get(m,0)*sm((.806-y)/.05)*np.exp(-(x/.1)**4)*sm((y-.725)/.025);v[1]-=rahang
    pipi=g(x,y,.072,.822,.03,.022);sudut=g(x,y,.055,.795,.02,.02);dalam=g(x,y,.03,.919,.03,.024);alis=g(x,y,.06,.922,.05,.022);hidung=g(x,y,.022,.836,.015,.013)
    if m=='senang':v+=[s*(.002*pipi+.004*sudut+.0015*hidung),.007*pipi+.004*sudut+.003*alis,.004*pipi]
    if m=='sedih':v+=[-s*.002*dalam,.012*dalam-.006*g(x,y,.088,.916,.03,.022)+.003*g(x,y,0,.757,.03,.016),0]
    if m=='marah':v+=[-s*.0045*dalam,-.012*dalam+.003*g(x,y,.085,.927,.03,.02)+.004*hidung,.002*hidung]
    if m=='teriak':v+=[s*.0012*hidung,.004*pipi-.004*dalam,.002*pipi]
    if m=='kaget':v[1]+=.012*g(x,y,.055,.922,.06,.028)
    if m=='rapat':v[2]-=.003*g(x,y,0,.791,.035,.011)
    return v*sm((z-.03)/.04)

lindung=set();baru_i=[];info={}   # info[i]=(warna linear, kasar) | ('mata',uv)
tetap={m:{} for m in NM}   # gerak vertex bagian baru
def titik(p,col=None,uv=(0,0),uv2=None):
    p=np.array(p,float)
    i=tambah({'POSITION':p,'NORMAL':np.array([0,0,1.]),'TEXCOORD_0':np.array(uv,float),'TEXCOORD_1':np.array(p[:2] if uv2 is None else uv2,float),
      'JOINTS_0':np.array([3,0,0,0.]),'WEIGHTS_0':np.array([1,0,0,0.])})
    if col is not None:info[i]=((np.array(col[:3])/255)**2.2,col[3])
    return i
def arah(a,b,c,ref=np.array([0,0,1.])):
    n=np.cross(P_(b)-P_(a),P_(c)-P_(a));return [a,b,c] if n@ref>=0 else [a,c,b]
def pita(r1,r2,dbl=False,tutup=True):
    for k in range(len(r1) if tutup else len(r1)-1):
        l=(k+1)%len(r1)
        for t in (arah(r1[k],r2[k],r2[l]),arah(r1[k],r2[l],r1[l])):
            baru_i.append(t)
            if dbl:balik.append(t[::-1])
balik=[]
def jahit(ring,tepi,cx,cy,rx,ry):
    ang=lambda i:np.arctan2((P_(i)[1]-cy)/ry,(P_(i)[0]-cx)/rx)%(2*np.pi)
    a=sorted(ring,key=ang);b=sorted(tepi,key=ang);aa=[ang(i) for i in a];bb=[ang(i) for i in b]
    na,nb=len(a),len(b);i=k=0
    while i<na or k<nb:
        va=aa[(i+1)%na]+(2*np.pi if i+1>=na else 0);vb=bb[(k+1)%nb]+(2*np.pi if k+1>=nb else 0)
        if k>=nb or (i<na and va<=vb):baru_i.append(arah(a[i%na],b[k%nb],a[(i+1)%na]));i+=1
        else:baru_i.append(arah(a[i%na],b[k%nb],b[(k+1)%nb]));k+=1
def harmonik(rings,tepi,faces,bc,nilai):
    ids=sorted({i for f in faces for i in f});pos={v:k for k,v in enumerate(ids)};n=len(ids)
    nb=[set() for _ in ids]
    for f in faces:
        for a in f:
            for b in f:
                if a!=b:nb[pos[a]].add(pos[b])
    L=np.eye(n);R=np.zeros((n,nilai))
    for k,i in enumerate(ids):
        if i in bc:R[k]=bc[i]
        else:
            for q in nb[k]:L[k,q]=-1/len(nb[k])
    X=np.linalg.solve(L,R);return {i:X[k] for k,i in enumerate(ids)}

# ---------- MULUT ----------
W,CY,RX,RY=.036,.792,.074,.031
# permukaan halus simetris untuk pipi, dagu, sekitar mulut
basis=lambda x,y:np.stack([(x/.1)**a*((y-.8)/.05)**b for a in (0,2,4) for b in range(4)],-1)
smp=[(x,y,zat(x,y)) for x in np.linspace(-.095,.095,39) for y in np.linspace(.748,.855,28)
     if (x/.072)**2+((y-.792)/.033)**2>1 and (x/.036)**4+((y-.838)/.022)**4>1 and ((abs(x)-.06)/.042)**2+((y-.868)/.035)**2>1]
smp=np.array(smp);smp=smp[smp[:,2]>.05];koef=np.linalg.lstsq(basis(smp[:,0],smp[:,1]),smp[:,2],rcond=None)[0]
zm=lambda x,y:basis(x,y)@koef
ys=lambda t:.791+.0045*(t*t-.35)
def batas(t,s):
    p=max(0,1-t*t)
    return ys(t)+(.0068*p**.7*(1-.2*np.exp(-(t/.17)**2)) if s>0 else -.0098*p**.6 if s<0 else 0)
tepi=lubang(0,CY,RX,RY)
N=48;th=np.arange(N)*2*np.pi/N;TT=np.cos(th);SS=np.round(np.sign(np.round(np.sin(th),9)))
R=[[] for _ in range(5)];meta=[]
for a,t,s in zip(th,TT,SS):
    x=t*W;bx=x+(np.sign(t)*.003 if s==0 else 0);by=batas(t,s);ox,oy=RX*np.cos(a),CY+RY*np.sin(a)
    p=1-t*t
    R[0].append(titik((x,ys(t),zm(x,ys(t))-.002)))
    R[1].append(titik(((x+bx)/2,(ys(t)+by)/2,zm(x,ys(t))+.001+.0042*p**.5*(s!=0))))
    R[2].append(titik((bx,by,zm(bx,by)+.0008)))
    for k,u in ((3,.35),(4,.7)):
        qx,qy=bx+(ox-bx)*u,by+(oy-by)*u;R[k].append(titik((qx,qy,zm(qx,qy))))
start=len(baru_i)
for k in range(4):pita(R[k],R[k+1])
jahit(R[4],tepi,0,CY,RX,RY);faces=baru_i[start:]
bc={i:[P_(i)[2]] for r in R[:3] for i in r};bc.update({i:[P_(i)[2]] for i in tepi})
for i,z in harmonik(R,tepi,faces,bc,1).items():
    if i not in bc:P_(i)[2]=z[0]
def gerak(m,t,s):    # bibir: s=+1 atas, -1 bawah, 0 sudut
    p=max(0,1-t*t)**.5;c=abs(t)**2.5;x=t*W
    v=bidang(m,np.array([x,ys(t),.14]));v[1]=0
    j0=D.get(m,0);v[1]-=j0*(.19*(1-p)+(.85*p if s<0 else 0));v[1]+=.1*j0*p*(s>0)
    if m=='senang':v+=[t*.008,.009*c+(.0028*p if s>0 else -.0085*p if s<0 else 0),-.002*c]
    if m=='sedih':v+=[-t*.003,-.009*c+.0018*p,0]
    if m=='marah':v+=[0,-.0045*c+(.0025*p if s>0 else -.002*p if s<0 else 0),0]
    if m=='teriak':v+=[-t*.003,(.004*p if s>0 else 0)-.002*c,0]
    if m=='kaget':v+=[-t*.012,.006*p*(s>0),.002*p*abs(s)]
    if m=='rapat':v+=[t*.002,0,-.002*p]
    return v
for m in NM[:6]:
    bc={}
    for k,(t,s) in enumerate(zip(TT,SS)):
        v=gerak(m,t,s)
        for r,f in ((0,1),(1,1),(2,.96)):bc[R[r][k]]=v*f
    bc.update({i:bidang(m,P_(i)) for i in tepi})
    tetap[m].update(harmonik(R,tepi,faces,bc,3))
lindung.update(R[0]+R[1]+R[2])
# rongga mulut
z0=lambda x:zm(x,ys(x/W))
r1=[titik((t*W,ys(t),z0(t*W)-.0025),(70,22,22,.9),uv2=(2,.79)) for t in TT]
r2=[titik((t*W*1.04,ys(t)+s*.013*(1-t*t)**.5,z0(t*W)-.018),(45,10,12,.95),uv2=(2,.79)) for t,s in zip(TT,SS)]
cc=titik((0,.79,z0(0)-.034),(20,4,5,1),uv2=(2,.79))
pita(r1,r2,True)
for k in range(N):
    t_=arah(r2[k],r2[(k+1)%N],cc);baru_i.append(t_);balik.append(t_[::-1])
for m in NM[:6]:
    for k,(t,s) in enumerate(zip(TT,SS)):tetap[m][r1[k]]=tetap[m][r2[k]]=gerak(m,t,s)
    tetap[m][cc]=(gerak(m,0,1)+gerak(m,0,-1))/2
# isi mulut: gigi satuan, gusi, lidah
def kisi(f,nu,nv,ref,gerakan):   # f(u,v) -> posisi, warna, kasar
    r=[]
    for v in np.linspace(0,1,nv):
        brs=[]
        for u in np.linspace(-1,1,nu):
            q,cl,ks=f(u,v);i=titik(q,tuple(cl)+(ks,),uv2=(2,.79));brs.append(i)
            for m in NM[:6]:tetap[m][i]=gerakan(m)
        r.append(brs)
    for y in range(nv-1):
        for x in range(nu-1):
            for t_ in ((r[y][x],r[y+1][x],r[y+1][x+1]),(r[y][x],r[y+1][x+1],r[y][x+1])):
                c3=sum(P_(i) for i in t_)/3;t_=arah(*t_,ref=ref(c3));baru_i.append(t_);balik.append(t_[::-1])
depan=lambda c:np.array([0,0,1.])
diam=lambda m:np.zeros(3)
rahang=lambda m:np.array([0,-.85*D.get(m,0),0])
lengkung=lambda x:zm(x,.791)-.0062-.0085*(x/.033)**2
for atas,lebar,akar,ujung,mundur,gk in ((1,(.0092,.0076,.0072,.0064),.7975,.7838,0,diam),(0,(.0068,.0068,.0068,.0064),.7795,.7905,.0042,rahang)):
    arahY=1 if atas else -1;x0=0;tepi_x=[0]
    for k,w in enumerate(lebar):
        for e in (-1,1):
            def gigi_(u,v,c=e*(x0+w/2),w=w,k=k,e=e):
                x=c+u*w*.485
                # ujung membulat; taring (ke-3) meruncing
                bulat=.0016*abs(u)**4+(.0011*abs(u)**1.3-.0005 if k==2 else 0)+(.001 if k==3 else 0)
                y=akar+(ujung+arahY*bulat-akar)*v
                z=lengkung(x)-mundur+.002*(1-abs(u)**3)-.0012*v**6
                cl=np.array((214,194,160))*(1-v)+np.array((242,238,228))*v
                if v>.85:cl=cl*.55+np.array((226,230,232))*.45
                cl=cl*(1-.3*abs(u)**6)*(1-.09*k)
                return (x,y,z),cl,.25
            kisi(gigi_,7,7,depan,gk)
        x0+=w
    def gusi(u,v,akar=akar,arahY=arahY,mundur=mundur,x0=x0,lebar=lebar):
        x=u*(x0+.002);tb=np.cumsum((0,)+lebar);d_=np.abs(tb-abs(x)).min()
        tepi_=akar-arahY*(.0004+.0022*np.exp(-(d_/.0013)**2))
        y=tepi_+(akar+arahY*.0085-tepi_)*v
        return (x,y,lengkung(x)-mundur+.0024-.008*v*v),np.array((188,92,98))*(1-.35*v)*(1-.3*abs(u)**4),.4
    kisi(gusi,65,5,depan,gk)
# lidah: kubah dengan alur tengah
zl=zm(0,.791)-.031;pusat=np.array([0,.788,zl])
def lidah(u,v):
    a_=v*np.pi*.5;x=u*.0235*(1-.25*v*v)
    alur=np.exp(-(x/.0032)**2)
    y=.7845+.0145*np.sin(a_)*(1-.12*u**4)-.0025*alur*np.sin(a_)-.006*u*u
    z=zl+.0165*np.cos(a_)*(1-.3*u**4)
    bint=1+.07*np.sin(x*2900)*np.sin(z*2700)
    return (x,y,z),np.array((204,96,104))*(1-.28*alur)*(1-.3*u*u)*(1-.35*v)*bint,.38
kisi(lidah,29,11,lambda c:c-pusat+[0,.004,0],rahang)

# ---------- MATA ----------
EX,EY,RB,HW,HU,HL=.0595,.868,.040,.0275,.0178,.0170
for e in (-1,1):
    cx=e*EX;zc=zat(cx,EY)-RB-.002
    zs=lambda x,y:zc+np.sqrt(max(RB**2-(x-cx)**2-(y-EY)**2,0))
    tepi=lubang(cx,EY,.0385,.033)
    N=32;th=np.arange(N)*2*np.pi/N;TT=np.cos(th);SS=np.round(np.sign(np.round(np.sin(th),9)))
    def my(t,s):
        p=max(0,1-t*t);return EY+e*t*.0022+(HU*p**.55 if s>0 else -HL*p**.65 if s<0 else 0)
    R=[[] for _ in range(4)]
    for a,t,s in zip(th,TT,SS):
        x,y=cx+t*HW,my(t,s);ox,oy=cx+.0385*np.cos(a),EY+.033*np.sin(a)
        R[0].append(titik((x,y,zs(x,y)+.003)))
        for k,u in ((1,.22),(2,.5),(3,.75)):
            qx,qy=x+(ox-x)*u,y+(oy-y)*u;R[k].append(titik((qx,qy,0)))
    start=len(baru_i)
    for k in range(3):pita(R[k],R[k+1])
    jahit(R[3],tepi,cx,EY,.0385,.033);faces=baru_i[start:]
    bc={i:[P_(i)[2]] for i in R[0]+tepi};H=harmonik(R,tepi,faces,bc,1)
    for k in (1,2,3):
        for i in R[k]:
            x,y,_=P_(i);P_(i)[2]=max(H[i][0],zs(x,y)+.0045)-(.0014 if k==2 and y>EY+.012 else 0)
    belakang=[titik((*P_(i)[:2],zs(*P_(i)[:2])-.001),(150,82,72,.6),uv2=(2,.87)) for i in R[0]]
    pita(R[0],belakang,True)
    lindung.update(R[0]+R[1])
    # bulu mata
    atas=[k for k in range(N) if SS[k]>=0 and th[k]<=np.pi+1e-6]
    a0=[titik(P_(R[0][k])+[0,0,.0007],(24,14,10,.8),uv2=(2,.87)) for k in atas]
    a1=[titik(P_(R[0][k])+np.array([TT[k]*.002+e*.002*max(0,TT[k]*e),.0012+.0026*(1-.6*TT[k]**2),.0022]),(14,8,6,.8),uv2=(2,.87)) for k in atas]
    pita(a0,a1,True,False)
    def mata(m,t,s):
        p=max(0,1-t*t)**.6;luar=(t*e+1)/2;dy=0;dz=0
        if m=='kedip':
            y=my(t,s)
            if s>0:dy=my(t,-1)+.0022*p-y
            elif s<0:dy=.0022*p
            x=cx+t*HW;dz=zs(x,y+dy)-zs(x,y)+.004*p
        if m=='sipit':dy=.009*p if s<0 else -.001*p*(s>0)
        if m=='sedih' and s>0:dy=-.0065*p*(.3+.7*luar)
        if m=='marah' and s>0:dy=-.0085*p*(1-.6*luar)
        if m=='teriak' and s>0:dy=-.002*p
        if m=='kaget':dy=.0055*p if s>0 else -.002*p if s<0 else 0
        if dy and m!='kedip':x=cx+t*HW;dz=zs(x,my(t,s)+dy)-zs(x,my(t,s))+.001*p
        return np.array([0,dy,dz])
    for m in NM[:8]:
        bc={}
        for k,(t,s) in enumerate(zip(TT,SS)):
            v=mata(m,t,s)+bidang(m,P_(R[0][k]));bc[R[0][k]]=v;bc[R[1][k]]=v*.8
        bc.update({i:bidang(m,P_(i)) for i in tepi});X=harmonik(R,tepi,faces,bc,3)
        for k in (1,2):
            for i in R[k]:
                q=P_(i)+X[i];X[i][2]+=max(0,zs(q[0],q[1])+.0045-q[2])
        tetap[m].update(X)
        for k,i in enumerate(belakang):tetap[m][i]=bc[R[0][k]]
        for k,a,b in zip(atas,a0,a1):tetap[m][a]=tetap[m][b]=bc[R[0][k]]
    # bola mata
    rg=[[titik((cx+RB*np.sin(a)*np.cos(b),EY+RB*np.sin(a)*np.sin(b),zc+RB*np.cos(a)),uv=(RB*np.sin(a)*np.cos(b),RB*np.sin(a)*np.sin(b)),uv2=(4,.87))
         for b in np.arange(32)/32*2*np.pi] for a in np.linspace(.04,1.0,11)]
    pole=titik((cx,EY,zc+RB),uv2=(4,.87))
    for k in range(10):pita(rg[k],rg[k+1])
    for q in range(32):baru_i.append(arah(pole,rg[0][q],rg[0][(q+1)%32]))
    for i in [pole]+sum(rg,[]):
        x,y,z=P_(i)-[cx,EY,zc]
        for m in NM[:8]:tetap[m][i]=np.zeros(3)
        tetap['lirik_x'][i]=np.array([z,0,-x])*.24;tetap['lirik_y'][i]=np.array([0,z,-y])*.2

# ---------- rakit ----------
I=I+baru_i
P=np.array(V['POSITION']);UV=np.array(V['TEXCOORD_0']);UV2=np.array(V['TEXCOORD_1']);nv=len(P);n0=len(P0)
dipakai=np.zeros(nv,bool);dipakai[np.array(I+balik)]=1
_,gr=np.unique(np.round(P,5),axis=0,return_inverse=True);gr=gr.ravel();ng=gr.max()+1
Q=np.zeros((ng,3));Q[gr]=P
import scipy.sparse as sp
F_=gr[np.array(I)];e=np.r_[F_[:,[0,1]],F_[:,[1,2]],F_[:,[2,0]]];e=e[e[:,0]!=e[:,1]]
Ad=sp.coo_matrix((np.ones(len(e)*2),(np.r_[e[:,0],e[:,1]],np.r_[e[:,1],e[:,0]])),(ng,ng)).tocsr();Ad.data[:]=1
Ad=sp.diags(1/np.maximum(np.asarray(Ad.sum(1)).ravel(),1))@Ad
bobot=sm((1.15-np.sqrt((Q[:,0]/.115)**2+((Q[:,1]-.825)/.095)**2))/.3)*sm((Q[:,2]-.05)/.03)
bobot*=1-.8*np.exp(-(Q[:,0]/.026)**4-((Q[:,1]-.838)/.017)**4)   # hidung tetap berbentuk
gl=warna(UV)@[.3,.6,.1]<60
for i in range(nv):
    if i in lindung or i in info or UV2[i,0]>1.5 or (gl[i] and P[i,1]>.88):bobot[gr[i]]=0
Q0=Q.copy()
for _ in range(40):
    for lam in (.6,-.62):Q+=lam*bobot[:,None]*(Ad@Q-Q)
hal=(bobot>0)*sm((.858-Q[:,1])/.022)*sm((Q[:,1]-.738)/.018)*sm((.108-abs(Q[:,0]))/.03)*sm((Q[:,2]-.06)/.02)
hal*=1-np.exp(-(Q[:,0]/.034)**4-((Q[:,1]-.838)/.021)**4)
Q[:,2]+=hal*(zm(Q[:,0],Q[:,1])-Q[:,2])
geser=(Q-Q0)[gr];P=P+geser
for i in range(nv):V['POSITION'][i]=P[i]
def normal(Q,F):
    F=np.array(F);fn=np.cross(Q[F[:,1]]-Q[F[:,0]],Q[F[:,2]]-Q[F[:,0]])
    # vertex bibir atas/bawah berimpit tapi tidak dilas
    k=np.c_[np.round(P,5),np.round(UV2,5)*0]
    grp=np.unique(k,axis=0,return_inverse=True)[1].ravel()
    grp=grp.copy();m=max(grp)+1
    for i in PISAH:grp[i]=m+PISAH[i]
    acc=np.zeros((grp.max()+1,3))
    for c in range(3):np.add.at(acc,grp[F[:,c]],fn)
    v=acc[grp];return v/(np.linalg.norm(v,axis=1)[:,None]+1e-12)
PISAH={}
import collections
sama=collections.defaultdict(list)
for i in range(n0,nv):sama[key(i)].append(i)
c=0
for l in sama.values():
    if len(l)>1:
        for i in l:PISAH[i]=c;c+=1
NR=np.array(V['NORMAL']);N1=normal(P,I)
ubah=np.zeros(nv,bool);ubah[n0:]=1;ubah|=np.linalg.norm(geser,axis=1)>2e-4
for i in set(sum(baru_i,[])):
    ubah[i]=1
kb={tuple(np.round(P[i],5)) for i in np.nonzero(ubah)[0] if i not in PISAH}
for i in range(nv):
    if ubah[i] or key(i) in kb:NR[i]=N1[i]
gelap=warna(UV)@[.3,.6,.1]<55
alis=(P[:,1]>.895)&(P[:,1]<.945)&(abs(P[:,0])<.105)
F=np.array(I)
MT=[]
for m in NM:
    dv=np.zeros((nv,3))
    for i in range(nv):
        if i in tetap[m]:dv[i]=tetap[m][i]
        elif P[i,2]>.03 and .72<P[i,1]<.97 and UV2[i,0]<1.5 and not(gelap[i] and not alis[i] and i<n0):dv[i]=bidang(m,P[i])
    dn=normal(P+dv,F)-N1;dn[~dipakai]=0;dn[np.linalg.norm(dv,axis=1)<1e-6]*=.5
    MT.append((dv,dn))
# warna vertex: a = bobot tekstur wajah (kulit) atau kekasaran (bagian dalam)
col=np.zeros((nv,4))
r=np.sqrt((P[:,0]/.115)**2+((P[:,1]-.845)/.1)**2)
col[:,3]=sm((1.05-r)/.2)*sm((NR[:,2]-.15)/.3)*(P[:,2]>.04)*~(gelap&~alis)
for i in set(sum(baru_i,[])):col[i,3]=1
for i,(c_,k_) in info.items():col[i]=[*c_,k_]

# ---------- tekstur wajah ----------
S=1024;X0,Y1,SP=-.128,.986,.256
def bake():
    img=np.zeros((S,S,3),np.uint8);zb=np.full((S,S),-9.)
    for tr in I0:
        q=P0[tr];p=np.c_[(q[:,0]-X0)/SP*S,(Y1-q[:,1])/SP*S]
        lo=np.maximum(np.floor(p.min(0)).astype(int),0);hi=np.minimum(np.ceil(p.max(0)).astype(int),S-1)
        if (hi<lo).any() or q[:,2].mean()<.03:continue
        gx,gy=np.meshgrid(np.arange(lo[0],hi[0]+1)+.5,np.arange(lo[1],hi[1]+1)+.5)
        dd=(p[1,1]-p[2,1])*(p[0,0]-p[2,0])+(p[2,0]-p[1,0])*(p[0,1]-p[2,1])
        if abs(dd)<1e-9:continue
        u=((p[1,1]-p[2,1])*(gx-p[2,0])+(p[2,0]-p[1,0])*(gy-p[2,1]))/dd
        v=((p[2,1]-p[0,1])*(gx-p[2,0])+(p[0,0]-p[2,0])*(gy-p[2,1]))/dd
        w=1-u-v;z=u*q[0,2]+v*q[1,2]+w*q[2,2];ys_,xs=gy.astype(int),gx.astype(int)
        m=(u>=-1e-6)&(v>=-1e-6)&(w>=-1e-6)&(z>zb[ys_,xs])
        uv=np.stack([u[m],v[m],w[m]],1)@UV0[tr];img[ys_[m],xs[m]]=warna(uv);zb[ys_[m],xs[m]]=z[m]
    return img
img=bake()
X,Y=np.meshgrid(X0+(np.arange(S)+.5)/S*SP,Y1-(np.arange(S)+.5)/S*SP)
el=lambda cx,cy,rx,ry:((X-cx)/rx)**2+((Y-cy)/ry)**2<1
mask=el(0,.792,.076,.033)|el(EX,EY,.040,.0345)|el(-EX,EY,.040,.0345)|((img.sum(2)==0))
lum=img@[.3,.6,.1]
sumber=(~mask)&(lum>105)&~el(0,.826,.035,.012)
isi=np.zeros(img.shape);berat=np.zeros((S,S))
for sg in (14,45,130):   # isi lubang hanya dari piksel kulit bersih
    w_=cv2.GaussianBlur(sumber.astype(np.float32),(0,0),sg);v_=cv2.GaussianBlur((img*sumber[...,None]).astype(np.float32),(0,0),sg)
    pk=(berat==0)&(w_>.001);isi[pk]=v_[pk]/w_[pk][:,None];berat[pk]=1
a=cv2.GaussianBlur((mask|el(0,.815,.022,.009)).astype(np.float32),(0,0),7)[...,None]
c=img*(1-a)+isi*a
# buang bintik gelap sisa mulut lama di pipi
u8=np.clip(c,0,255).astype(np.uint8);med=cv2.medianBlur(u8,31)
bintik=((med@[.3,.6,.1])-(u8@[.3,.6,.1])>12)&(med@[.3,.6,.1]>110)&(Y<.83)&(Y>.74)&(abs(X)<.095)&~el(0,.838,.036,.02)
bintik=cv2.dilate(bintik.astype(np.uint8),np.ones((7,7),np.uint8))>0
c[bintik]=med[bintik]
rng=np.random.default_rng(3)
def noise(s):
    v=cv2.GaussianBlur(rng.standard_normal((S,S)).astype(np.float32),(0,0),s);return v/v.std()
kulit=(c@[.3,.6,.1])>70
# ratakan bayangan bergumpal yang tercetak di tekstur
rata=cv2.bilateralFilter(c.astype(np.float32),0,28,11)
aw=cv2.GaussianBlur(((c@[.3,.6,.1])>95).astype(np.float32),(0,0),4)[...,None]**3
c=c*(1-aw)+rata*aw
c+=((noise(1.1)*1.6+noise(5)*1.2+noise(22)*1.4)*kulit)[...,None]
c-=(np.clip(noise(1.6)-1.6,0,1)*5*kulit)[...,None]*[.6,1,1]
def pakai(warna_,a):
    global c;a=np.clip(a,0,1)[...,None];c=c*(1-a)+np.array(warna_)*a
# kelopak: bayangan dan lipatan
for e in (-1,1):
    t=(X-e*EX)/.031;p=np.clip(1-t*t,0,1)
    pakai((128,70,52),np.exp(-((Y-(EY+e*t*.0022+.0275*p**.5))/.0014)**2)*p**.3*.5)
    pakai((165,92,70),np.exp(-(((X-e*EX)/.034)**2+((Y-EY)/.028)**2)**2)*.28)
# bibir
t=X/W;p=np.clip(1-t*t,0,1);s_=ys(t)
ua=s_+.0068*p**.7*(1-.2*np.exp(-(t/.17)**2));lb=s_-.0098*p**.6;px=SP/S
serat=cv2.GaussianBlur(rng.standard_normal((S,S)).astype(np.float32),(0,0),sigmaX=1.3,sigmaY=9);serat/=serat.std()
for lo,hi,col_ in ((s_,ua,(163,78,72)),(lb,s_,(184,94,86))):
    m=np.clip((Y-lo)/(4*px)+.5,0,1)*np.clip((hi-Y)/(9*px)+.5,0,1)*(abs(t)<1)*np.clip(p*5,0,1)
    pakai(col_,m*.92);c+=(serat*5*m)[...,None]
pakai((224,146,132),np.exp(-(X/.015)**2-((Y-(s_-.0048))/.0026)**2)*.45)
pakai((88,30,32),np.exp(-((Y-s_)/.0011)**2)*p**.3*(abs(t)<1.04))
pakai((140,75,58),np.exp(-((Y-(lb-.0035))/.0028)**2)*p*.3)
Image.fromarray(np.clip(c,0,255).astype(np.uint8)).save(os.path.join(os.path.dirname(path),'wajah_kiper.png' if 'kiper' in os.path.basename(path) else 'wajah.png'))

# ---------- tulis GLB ringkas ----------
blob=bytearray();views=[];accs=[]
def view(b):
    blob.extend(b'\0'*(-len(blob)%4));views.append({'buffer':0,'byteOffset':len(blob),'byteLength':len(b)});blob.extend(b);return len(views)-1
def acc(a,ct,ty,mm=False):
    a=np.ascontiguousarray(a,T[ct]);e={'bufferView':view(a.tobytes()),'componentType':ct,'count':len(a),'type':ty}
    if mm:e.update(min=np.atleast_1d(a.min(0)).tolist(),max=np.atleast_1d(a.max(0)).tolist())
    accs.append(e);return len(accs)-1
idx=np.nonzero(dipakai)[0];ke=np.zeros(nv,int);ke[idx]=np.arange(len(idx))
lama={}
def salin(i):
    if i not in lama:
        a=dict(j['accessors'][i]);v=j['bufferViews'][a['bufferView']]
        a['bufferView']=view(bn[v.get('byteOffset',0):][:v['byteLength']]);accs.append(a);lama[i]=len(accs)-1
    return lama[i]
for s in j.get('skins',[]):s['inverseBindMatrices']=salin(s['inverseBindMatrices'])
for an in j.get('animations',[]):
    for s in an['samplers']:s['input']=salin(s['input']);s['output']=salin(s['output'])
for i_ in j['images']:
    v=j['bufferViews'][i_['bufferView']];i_['bufferView']=view(bn[v.get('byteOffset',0):][:v['byteLength']])
at={}
for k,ty in (('POSITION','VEC3'),('NORMAL','VEC3'),('TEXCOORD_0','VEC2'),('TEXCOORD_1','VEC2'),('WEIGHTS_0','VEC4')):
    at[k]=acc(np.array(V[k])[idx] if k!='NORMAL' else NR[idx],5126,ty,k=='POSITION')
at['JOINTS_0']=acc(np.array(V['JOINTS_0'])[idx],5121,'VEC4');at['COLOR_0']=acc(col[idx],5126,'VEC4')
pr.update(attributes=at,indices=acc(ke[np.array(I+balik)].reshape(-1),5123 if len(idx)<65536 else 5125,'SCALAR'),
    targets=[{'POSITION':acc(dv[idx],5126,'VEC3',True),'NORMAL':acc(dn[idx],5126,'VEC3')} for dv,dn in MT])
mesh['extras']={'targetNames':NM};mesh.pop('weights',None)
j.update(accessors=accs,bufferViews=views,buffers=[{'byteLength':len(blob)+(-len(blob)%4)}])
blob.extend(b'\0'*(-len(blob)%4));js=json.dumps(j).encode();js+=b' '*(-len(js)%4)
open(path,'wb').write(struct.pack('<III',0x46546C67,2,28+len(js)+len(blob))+struct.pack('<II',len(js),0x4E4F534A)+js+struct.pack('<II',len(blob),0x004E4942)+blob)
print('ok',len(idx),'vertex',len(I+balik),'segitiga')

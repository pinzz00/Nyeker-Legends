# Isi mulut gaya animasi: gigi lajur mulus, lidah bulat, rongga bergradasi. Bibir dan ekspresi tetap.
# Pakai: python3 tools/mulut.py model/karakter_pemain_anak_1.glb   (boleh dijalankan ulang)
import json,struct,sys,numpy as np
path=sys.argv[1]
d=open(path,'rb').read();n=struct.unpack('<I',d[12:16])[0];j=json.loads(d[20:20+n]);bn=d[28+n:]
T={5121:np.uint8,5123:np.uint16,5125:np.uint32,5126:np.float32};K={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}
def get(i):
    a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];k=K[a['type']]
    return np.frombuffer(bn,T[a['componentType']],a['count']*k,v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(a['count'],k).copy()
mesh=j['meshes'][0];pr=mesh['primitives'][0];NM=mesh['extras']['targetNames']
V={k:get(i).astype(float) for k,i in pr['attributes'].items()}
I=get(pr['indices']).astype(int).reshape(-1,3)
MT=[[get(t['POSITION']).astype(float),get(t['NORMAL']).astype(float)] for t in pr['targets']]
U2=V['TEXCOORD_1'];dalam=(abs(U2[:,0]-2)<1e-3)&(abs(U2[:,1]-.79)<1e-3)
N=48;r1=np.nonzero(dalam)[0][:N]   # cincin di belakang tepi bibir
assert np.allclose(V['COLOR_0'][r1,0],(70/255)**2.2,atol=.01) or np.allclose(V['COLOR_0'][r1,0],(95/255)**2.2,atol=.01)
simpan=~dalam;simpan[r1]=True
I=I[~dalam[I].any(1)]

P0=V['POSITION'];R1=P0[r1];dR=[MT[m][0][r1] for m in range(len(NM))]
cz=np.linalg.lstsq(np.c_[np.ones(N),R1[:,0]**2,R1[:,0]**4],R1[:,2]+.0025,rcond=None)[0]
z0=lambda x:cz[0]+cz[1]*x*x+cz[2]*x**4
D={'teriak':.032,'kaget':.022}
def rahang(f):return [np.array([0,-f*D.get(m,0),0]) for m in NM]
diam=rahang(0)
def bawah(turun,mundur,senyum,masuk=0):   # ikut rahang sambil masuk, agar tidak tembus dagu
    return [np.array([0,-turun*D.get(m,0)-senyum*(m=='senang'),-mundur*D.get(m,0)-masuk*(m=='senang')]) for m in NM]

baru={'p':[],'c':[],'d':[]};tri=[];nv0=len(P0)
def titik(p,col,kasar,delta):
    baru['p'].append(p);baru['c'].append([*(np.array(col)/255)**2.2,kasar]);baru['d'].append(delta)
    return nv0+len(baru['p'])-1
pos=lambda i:P0[i] if i<nv0 else np.array(baru['p'][i-nv0])
def segitiga(a,b,c,ref):
    q=[pos(i) for i in (a,b,c)];nr=np.cross(q[1]-q[0],q[2]-q[0])
    if np.linalg.norm(nr)<1e-12:return
    tri.append([a,b,c] if nr@ref(sum(q)/3)>=0 else [a,c,b])
def kisi(r,ref):
    for y in range(len(r)-1):
        for x in range(len(r[0])-1):
            segitiga(r[y][x],r[y+1][x],r[y+1][x+1],ref);segitiga(r[y][x],r[y+1][x+1],r[y][x+1],ref)
depan=lambda c:np.array([0,0,1.])

# rongga: kantong bulat
th=np.arange(N)*2*np.pi/N
V['COLOR_0'][r1]=[*(np.array((95,30,32))/255)**2.2,.8]
rings=[list(r1)]
for dz,sx,up,dn,f,col in ((.005,1.04,.010,.010,.05,(72,19,23)),(.013,1.03,.016,.015,.2,(50,10,15)),
                          (.023,.92,.015,.015,.4,(33,6,10)),(.031,.62,.009,.010,.6,(23,4,7))):
    r=[]
    for k in range(N):
        s=np.sin(th[k]);lawan=(N-k)%N
        p=R1[k]+[R1[k,0]*(sx-1),(up if s>0 else -dn)*abs(s)**.7,-dz]
        p[1]+=(.79-p[1])*max(0,f-.2)
        r.append(titik(p,col,.9,[v[k]*(1-f)+(v[k]+v[lawan])*f/2 for v in dR]))
    rings.append(r)
ref_r=lambda c:np.array([0,.79,c[2]+.02])-c
kisi([r+r[:1] for r in rings],ref_r)
ujung=titik((0,.79,z0(0)-.036),(18,3,5),.95,[(v[12]+v[36])/2 for v in dR])
for k in range(N):segitiga(rings[-1][k],rings[-1][(k+1)%N],ujung,depan)

# gigi: satu lajur utuh, tepi membulat, sekat tipis
def gigi(a,akar,tepi,arah,lengkung_tepi,mundur,warna,gerak):
    nu=65;r_=.0019;baris=[('muka',v) for v in np.linspace(0,1,7)]+[('gulung',f) for f in np.linspace(.2,1,5)]+[('balik',1)]
    r=[]
    for jenis,v in baris:
        brs=[]
        for u in np.linspace(-1,1,nu):
            x=u*a;q=abs(u)
            ye=tepi+arah*(lengkung_tepi*q**2.5+.0055*q**10)+arah*.0006*np.exp(-(x/.0011)**2)
            z=z0(x)-.0062-mundur-.0085*(x/.033)**2+.0018*(1-q**3)
            if jenis=='muka':y=akar+(ye+arah*r_-akar)*v
            elif jenis=='gulung':y=ye+arah*r_*(1-np.sin(v*np.pi/2));z-=r_*(1-np.cos(v*np.pi/2))
            else:y=ye+arah*.0012;z-=r_+.0045
            teduh=1-.2*max(0,1-v*2.2) if jenis=='muka' else 1
            sekat=1 if jenis=='balik' else 1-sum(k*np.exp(-((q-s)/.012)**2) for s,k in ((0,.12),(.31,.07),(.6,.05)))
            brs.append(titik((x,y,z),np.array(warna)*teduh*sekat*(1-.3*q**5),.3,gerak))
        r.append(brs)
    kisi(r,lambda c:np.array([0,-arah*max(0,(tepi+arah*.003-c[1])*arah)*400,1.]))
gigi(.0315,.8006,.7836,1,.0048,0,(246,243,234),diam)
gigi(.0235,.7750,.7858,-1,.0030,.0042,(228,222,210),bawah(.85,.55,.001))

# lidah: kubah lebar, alur tengah halus
zl=z0(0)-.034;pusat=np.array([0,.784,zl])
r=[]
for v in np.linspace(-.35,1,21):
    brs=[]
    for u in np.linspace(-1,1,41):
        a=max(v,0)*np.pi/2;x=u*.029*(1-.2*max(v,0)**2)
        alur=np.exp(-(x/.0045)**2)
        y=.784+.0175*np.sin(a)*(1-.3*u**4)-.0085*u*u-.0013*alur*np.sin(a)+min(v,0)*.012
        z=zl+.022*np.cos(a)*(1-.3*u**4)+min(v,0)*.008
        terang=np.exp(-(x/.015)**2-((v-.35)/.3)**2)
        col=(np.array((205,86,96))+np.array((28,34,30))*terang)*(1-.1*alur)*(1-.25*u*u)*(1-.45*max(v,0)**2)*(1+.6*min(v,0))
        brs.append(titik((x,y,z),col,.42,bawah(.8,.3,.001,.004)))
    r.append(brs)
kisi(r,lambda c:c-pusat+[0,.006,.004])

# rakit
m=len(baru['p']);Pn=np.array(baru['p'])
tambah={'POSITION':Pn,'NORMAL':np.tile([0,0,1.],(m,1)),'TEXCOORD_0':np.zeros((m,2)),'TEXCOORD_1':np.tile([2,.79],(m,1)),
        'JOINTS_0':np.tile([3,0,0,0.],(m,1)),'WEIGHTS_0':np.tile([1,0,0,0.],(m,1)),'COLOR_0':np.array(baru['c'])}
for k in V:V[k]=np.r_[V[k],tambah[k]]
tri=np.array(tri);nv=len(V['POSITION'])
for i,m_ in enumerate(MT):
    MT[i]=[np.r_[m_[0],np.array([x[i] for x in baru['d']])],np.r_[m_[1],np.zeros((m,3))]]
def normal(Q):
    fn=np.cross(Q[tri[:,1]]-Q[tri[:,0]],Q[tri[:,2]]-Q[tri[:,0]]);a=np.zeros((nv,3))
    for c in range(3):np.add.at(a,tri[:,c],fn)
    return a/(np.linalg.norm(a,axis=1)[:,None]+1e-15)
ids=np.unique(tri);P=V['POSITION'];N0=normal(P);V['NORMAL'][ids]=N0[ids]
for mt in MT:mt[1][ids]=(normal(P+mt[0])-N0)[ids]
semua=np.r_[I,tri,tri[:,::-1]]
ok=np.zeros(nv,bool);ok[:nv0]=simpan;ok[nv0:]=True;idx=np.nonzero(ok)[0];ke=np.zeros(nv,int);ke[idx]=np.arange(len(idx))

# tulis GLB
blob=bytearray();views=[];accs=[]
def view(b):
    blob.extend(b'\0'*(-len(blob)%4));views.append({'buffer':0,'byteOffset':len(blob),'byteLength':len(b)});blob.extend(b);return len(views)-1
def acc(a,ct,ty,mm=False):
    a=np.ascontiguousarray(a,T[ct]);e={'bufferView':view(a.tobytes()),'componentType':ct,'count':len(a),'type':ty}
    if mm:e.update(min=np.atleast_1d(a.min(0)).tolist(),max=np.atleast_1d(a.max(0)).tolist())
    accs.append(e);return len(accs)-1
lama={}
def salin(i):
    if i not in lama:
        a=dict(j['accessors'][i]);v=j['bufferViews'][a['bufferView']]
        a['bufferView']=view(bn[v.get('byteOffset',0):][:v['byteLength']]);accs.append(a);lama[i]=len(accs)-1
    return lama[i]
for s in j.get('skins',[]):s['inverseBindMatrices']=salin(s['inverseBindMatrices'])
for an in j.get('animations',[]):
    for s in an['samplers']:s['input']=salin(s['input']);s['output']=salin(s['output'])
for im in j['images']:
    v=j['bufferViews'][im['bufferView']];im['bufferView']=view(bn[v.get('byteOffset',0):][:v['byteLength']])
at={k:acc(V[k][idx],5121 if k=='JOINTS_0' else 5126,{2:'VEC2',3:'VEC3',4:'VEC4'}[V[k].shape[1]],k=='POSITION') for k in V}
pr.update(attributes=at,indices=acc(ke[semua].reshape(-1),5123 if len(idx)<65536 else 5125,'SCALAR'),
    targets=[{'POSITION':acc(a[idx],5126,'VEC3',True),'NORMAL':acc(b[idx],5126,'VEC3')} for a,b in MT])
j.update(accessors=accs,bufferViews=views,buffers=[{'byteLength':len(blob)+(-len(blob)%4)}])
blob.extend(b'\0'*(-len(blob)%4));js=json.dumps(j).encode();js+=b' '*(-len(js)%4)
open(path,'wb').write(struct.pack('<III',0x46546C67,2,28+len(js)+len(blob))+struct.pack('<II',len(js),0x4E4F534A)+js+struct.pack('<II',len(blob),0x004E4942)+blob)
print('ok',len(idx),'vertex',len(semua),'segitiga')

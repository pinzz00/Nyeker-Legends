#!/usr/bin/env python3
"""Pasang mocap CMU (mocap/*.bvh) ke klip jalan, lari, tembak. Jalankan SETELAH anim.py:
python3 tools/mocap.py model/karakter_pemain_anak_1.glb model/karakter_kiper_anak_1.glb"""
import struct,json,sys,re,numpy as np

def bvh(f):
    head,data=open(f).read().split('MOTION');tok=head.split();J=[];st=[];i=0
    while i<len(tok):
        t=tok[i]
        if t in('ROOT','JOINT','End'):
            J.append({'n':tok[i+1] if t!='End' else '','p':st[-1] if st else -1,'c':[]});i+=2;continue
        if t=='{': st.append(len(J)-1)
        if t=='}': st.pop()
        if t=='OFFSET': J[-1]['o']=np.array(tok[i+1:i+4],float)
        if t=='CHANNELS': n=int(tok[i+1]);J[-1]['c']=tok[i+2:i+2+n];i+=n+1
        i+=1
    L=data.strip().split('\n');D=np.array([l.split() for l in L[2:]],float);F=len(D);k=0;M=[];P=[];dt=float(L[1].split()[-1])
    for j in J:
        R=np.tile(np.eye(3),(F,1,1));pos=np.tile(j['o'],(F,1))
        for c in j['c']:
            v=D[:,k];k+=1;a='XYZ'.index(c[0])
            if c[1:]=='position': pos[:,a]=v;continue
            r=np.radians(v);co,si=np.cos(r),np.sin(r);m=np.tile(np.eye(3),(F,1,1));u,w=(a+1)%3,(a+2)%3
            m[:,u,u]=co;m[:,w,w]=co;m[:,u,w]=-si;m[:,w,u]=si;R=R@m
        if j['p']>=0: p=j['p'];pos=P[p]+np.einsum('fab,b->fa',M[p],j['o']);R=M[p]@R
        M.append(R);P.append(pos)
    n={j['n']:i for i,j in enumerate(J) if j['n']}
    return {k:M[i] for k,i in n.items()},{k:P[i] for k,i in n.items()},{k:J[i]['o'] for k,i in n.items()},dt

unit=lambda v:v/np.linalg.norm(v,axis=-1,keepdims=True)
def ayun(a,b):   # rotasi terkecil a->b
    a,b=unit(a),unit(b);v=np.cross(a,b);c=(a*b).sum(1)
    K=np.zeros((len(a),3,3));K[:,0,1]=-v[:,2];K[:,0,2]=v[:,1];K[:,1,0]=v[:,2];K[:,1,2]=-v[:,0];K[:,2,0]=-v[:,1];K[:,2,1]=v[:,0]
    return np.eye(3)+K+K@K/(1+c)[:,None,None].clip(1e-4)
def quat(M):
    out=[]
    for m in M:
        t=np.array([1+m[0,0]-m[1,1]-m[2,2],1-m[0,0]+m[1,1]-m[2,2],1-m[0,0]-m[1,1]+m[2,2],1+np.trace(m)]);i=t.argmax();s=2*np.sqrt(t[i])
        x=[[t[0],m[0,1]+m[1,0],m[0,2]+m[2,0],m[2,1]-m[1,2]],[m[0,1]+m[1,0],t[1],m[1,2]+m[2,1],m[0,2]-m[2,0]],
           [m[0,2]+m[2,0],m[1,2]+m[2,1],t[2],m[1,0]-m[0,1]],[m[2,1]-m[1,2],m[0,2]-m[2,0],m[1,0]-m[0,1],t[3]]][i]
        out.append(np.array(x)/s)
    q=np.array(out)
    for i in range(1,len(q)):
        if q[i]@q[i-1]<0: q[i]*=-1
    return q
def matq(v):
    x,y,z,w=unit(v).T
    return np.stack([1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w),2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w),2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)],1).reshape(-1,3,3)

def cermin(M,P,O):
    S=np.diag([-1,1,1]);sw=lambda n:n.replace('Left','#').replace('Right','Left').replace('#','Right')
    return {sw(n):S@v@S for n,v in M.items()},{sw(n):v@S for n,v in P.items()},{sw(n):v@S for n,v in O.items()}

def potong(nama,dur,F):
    M,P,O,dt=bvh({'jalan':'mocap/35_01.bvh','lari':'mocap/35_17.bvh','tembak':'mocap/10_01.bvh'}[nama])
    M={k:v[1:] for k,v in M.items()};P={k:v[1:] for k,v in P.items()};n=len(P['Hips'])   # frame 0 = pose T
    if nama=='tembak':
        v={s:np.linalg.norm(np.diff(P[s+'ToeBase'],axis=0),axis=1) for s in('Left','Right')}
        s=max(v,key=lambda s:v[s].max());c=int(v[s].argmax())
        if s=='Left': M,P,O=cermin(M,P,O)
        a,b=c-.25*dur/dt,c+.75*dur/dt
        d=P['Hips'][c]-P['Hips'][max(c-60,0)]
    else:
        z=P['LeftFoot']-P['Hips'];d=P['Hips'][-1]-P['Hips'][0];f=z@unit(d*[1,0,1])
        f=np.convolve(f,np.ones(9)/9,'same')
        pk=[i for i in range(20,n-20) if f[i]==f[i-20:i+21].max() and f[i]>0]
        assert len(pk)>1,(nama,pk)
        i=min(range(len(pk)-1),key=lambda i:abs((pk[i]+pk[i+1])/2-n/2));a,b=pk[i],pk[i+1]
    yaw=np.arctan2(d[0],d[2]);co,si=np.cos(yaw),np.sin(yaw);Y=np.array([[co,0,-si],[0,1,0],[si,0,co]])
    t=np.clip(np.linspace(a,b,F),0,n-1);i=t.astype(int).clip(0,n-2);u=t-i
    am=lambda x:x[i]*(1-u.reshape((-1,)+(1,)*(x.ndim-1)))+x[i+1]*u.reshape((-1,)+(1,)*(x.ndim-1))
    def rot(x):
        U,_,V=np.linalg.svd(Y@am(x));return U@V
    return {k:rot(x) for k,x in M.items()},{k:am(x)@Y.T for k,x in P.items()},O

def pasang(path):
    d=bytearray(open(path,'rb').read());L=struct.unpack('<I',d[12:16])[0];j=json.loads(d[20:20+L])
    N=j['nodes'];B={x['name']:i for i,x in enumerate(N)};T={k:np.array(N[i].get('translation',[0,0,0])) for k,i in B.items()}
    def arr(i):
        a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];k={'SCALAR':1,'VEC3':3,'VEC4':4}[a['type']]
        return np.frombuffer(d,'<f4',a['count']*k,28+L+v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,k)
    for an in j['animations']:
        nama=an['name']
        if nama not in('jalan','lari','tembak'): continue
        C={(N[c['target']['node']]['name'],c['target']['path']):arr(an['samplers'][c['sampler']]['output']) for c in an['channels']}
        F=len(C['hips','translation']);dur=arr(an['samplers'][0]['input'])[-1,0]
        M,P,O=potong(nama,dur,F)
        W={'hips':M['Hips'],'chest':M['Spine1'],'head':M['Head']}
        U,_,V=np.linalg.svd(W['hips']+W['chest']);W['spine']=U@V
        R={'spine':W['hips'].transpose(0,2,1)@W['spine'],'chest':W['spine'].transpose(0,2,1)@W['chest'],
           'head':W['chest'].transpose(0,2,1)@W['head'],'hips':W['hips']}
        def ruas(b,anak,induk,arah):
            m=ayun(induk@T[anak],arah)@induk;R[b]=induk.transpose(0,2,1)@m;return m
        for S,s,m in(('L','Left',1),('R','Right',-1)):
            h=ruas('thigh'+S,'shin'+S,W['hips'],P[s+'Leg']-P[s+'UpLeg'])
            k=ruas('shin'+S,'foot'+S,h,P[s+'Foot']-P[s+'Leg'])
            R['foot'+S]=k.transpose(0,2,1)@M[s+'Foot']
            # lengan sedikit dibuka agar tidak menembus badan anak
            buka=lambda v:unit(unit(v)+W['chest'][:,:,0]*m*.22)
            a=ruas('arm'+S,'fore'+S,W['chest'],buka(P[s+'ForeArm']-P[s+'Arm']))
            ruas('fore'+S,'hand'+S,a,buka(P[s+'Hand']-P[s+'ForeArm']))
        Q={b:quat(v) for b,v in R.items()}
        lama={b:C[b,'rotation'].copy() for b in Q}
        x=np.linspace(0,1,F)
        for b,q in Q.items():
            if nama=='tembak':   # masuk dan keluar menyambung ke pose lama
                e=lambda u:(lambda v:v*v*(3-2*v))(np.clip(u,0,1))[:,None]
                for w,p in((e(1-x/.12),lama[b][0]),(e((x-.65)/.35),lama[b][-1])):
                    p=np.where((q@p)[:,None]<0,-p,p);q=q*(1-w)+p*w
            else:                # tutup sambungan loop
                beda=q[0]*np.sign(q[0]@q[-1])-q[-1];q=q+x[:,None]*beda
            C[b,'rotation'][:]=unit(q)
        # tinggi panggul: ikut mocap, telapak tidak boleh menembus tanah
        k=(np.linalg.norm(T['footL'])+np.linalg.norm(T['shinL']))/(np.linalg.norm(O['LeftFoot'])+np.linalg.norm(O['LeftLeg']))
        h=P['Hips'];pos=np.tile(T['hips'],(F,1));pos[:,1]=h[:,1]*k
        G={'hips':(matq(C['hips','rotation']),np.zeros((F,3)))};rendah=np.full(F,9.0)
        for S in 'LR':
            par='hips'
            for b in('thigh','shin','foot'):
                Mp,p=G[par];G[b+S]=(Mp@matq(C[b+S,'rotation']),p+Mp@T[b+S]);par=b+S
            Mf,p=G['foot'+S]
            for o in((0,-.055,-.04),(0,-.055,.09)): rendah=np.minimum(rendah,(p+Mf@np.array(o))[:,1])
        pos[:,1]+=-np.percentile(pos[:,1]+rendah,8)
        pos[:,1]+=np.maximum(0,-(pos[:,1]+rendah))
        if nama!='tembak':
            sisi=(h[:,0]-np.linspace(h[0,0],h[-1,0],F))*k;pos[:,0]=sisi-sisi.mean()
            pos[:,1]+=x*(pos[0,1]-pos[-1,1])
        else:
            w=np.clip((x-.7)/.3,0,1);pos=pos*(1-w[:,None])+C['hips','translation'][-1]*w[:,None]
        C['hips','translation'][:]=pos
        print(nama,F,'ok, tinggi panggul',pos[:,1].min().round(3),pos[:,1].max().round(3))
    open(path,'wb').write(d)
for p in sys.argv[1:]: print(p);pasang(p)

#!/usr/bin/env python3
"""Kurangi segitiga model bertulang (quadric edge collapse, UV & bobot tetap).
Pakai: python3 -I tools/ringankan.py masuk.glb keluar.glb 14000"""
import struct,json,sys,heapq,numpy as np
src,dst,target=sys.argv[1],sys.argv[2],int(sys.argv[3])
d=open(src,'rb').read();n=struct.unpack('<I',d[12:16])[0];j=json.loads(d[20:20+n]);blob=bytearray(d[28+n:])
DT={5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'};NK={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}
def acc(i):
    a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];k=NK[a['type']];t=np.dtype(DT[a['componentType']])
    return np.ndarray((a['count'],k),t,bytes(blob),v.get('byteOffset',0)+a.get('byteOffset',0),(v.get('byteStride',k*t.itemsize),t.itemsize)).copy()
def baru(i,data,mm=False):
    a=dict(j['accessors'][i]);blob.extend(b'\0'*(-len(blob)%4));lebar=data.itemsize*data.shape[1]
    isi=data.tobytes();view={'buffer':0,'byteOffset':len(blob),'byteLength':len(isi)}
    if lebar%4 and a['type']!='SCALAR':  # atribut vertex wajib kelipatan 4 byte
        pad=np.zeros((len(data),lebar+(-lebar%4)),'u1');pad[:,:lebar]=np.frombuffer(isi,'u1').reshape(len(data),lebar)
        isi=pad.tobytes();view.update(byteLength=len(isi),byteStride=pad.shape[1])
    blob.extend(isi);j['bufferViews'].append(view)
    a.update(bufferView=len(j['bufferViews'])-1,byteOffset=0,count=len(data));a.pop('min',None);a.pop('max',None)
    if mm: a.update(min=data.min(0).tolist(),max=data.max(0).tolist())
    j['accessors'].append(a);return len(j['accessors'])-1
for prim in [p for m in j['meshes'] for p in m['primitives']]:
    pos=acc(prim['attributes']['POSITION']).astype(float);F=acc(prim['indices']).reshape(-1,3).astype(int)
    P,pid=np.unique(np.round(pos,5),axis=0,return_inverse=True);pid=pid.ravel()
    faces=F.tolist();fp=pid[F].tolist();hidup=[len(set(f))==3 for f in fp]
    Q=np.zeros((len(P),4,4));vf=[set() for _ in P];tepi={}
    for f,(a,b,c) in enumerate(fp):
        if not hidup[f]:continue
        nr=np.cross(P[b]-P[a],P[c]-P[a]);l=np.linalg.norm(nr)
        if l>0:
            pl=np.r_[nr/l,-(nr/l)@P[a]];K=np.outer(pl,pl)*l
            Q[a]+=K;Q[b]+=K;Q[c]+=K
        for k,x in enumerate((a,b,c)):
            vf[x].add(f);e=(x,(a,b,c)[(k+1)%3]);tepi.setdefault(tuple(sorted(e)),[]).append((f,nr))
    for (a,b),fs in tepi.items():
        if len(fs)==1:  # pinggir terbuka jangan menyusut
            e=P[b]-P[a];m=np.cross(e,fs[0][1]);l=np.linalg.norm(m)
            if l>0:
                pl=np.r_[m/l,-(m/l)@P[a]];K=np.outer(pl,pl)*(e@e)*10;Q[a]+=K;Q[b]+=K
    H=np.c_[P,np.ones(len(P))];ver=[0]*len(P)
    def item(u,v): h=H[v];return (float(h@(Q[u]+Q[v])@h)+1e-9*float(np.sum((P[u]-P[v])**2)),u,v,ver[u],ver[v])
    heap=[x for a,b in tepi for x in (item(a,b),item(b,a))];heapq.heapify(heap);sisa=sum(hidup)
    while sisa>target and heap:
        _,u,v,a_,b_=heapq.heappop(heap)
        if a_!=ver[u] or b_!=ver[v]:continue
        bersama=[f for f in vf[u] if v in fp[f]]
        if not bersama:continue
        peta={};ok=True
        for f in bersama:
            a=faces[f][fp[f].index(u)];b=faces[f][fp[f].index(v)]
            if peta.setdefault(a,b)!=b:ok=False
        nu={x for f in vf[u] for x in fp[f]}-{u};nv={x for f in vf[v] for x in fp[f]}-{v}
        if nu&nv!={x for f in bersama for x in fp[f]}-{u,v}:ok=False
        for f in vf[u]:
            if not ok:break
            if f in bersama:continue
            if faces[f][fp[f].index(u)] not in peta:ok=False;break
            A,B,C=[P[x] for x in fp[f]];A2,B2,C2=[P[v if x==u else x] for x in fp[f]]
            m=np.cross(B-A,C-A);m2=np.cross(B2-A2,C2-A2)
            if m@m2<=0.2*np.linalg.norm(m)*np.linalg.norm(m2):ok=False
        if not ok:continue
        for f in list(vf[u]):
            if f in bersama:
                hidup[f]=False;sisa-=1
                for x in fp[f]:vf[x].discard(f)
            else:
                k=fp[f].index(u);fp[f][k]=v;faces[f][k]=peta[faces[f][k]];vf[v].add(f)
        vf[u].clear();Q[v]+=Q[u];ver[u]+=1;ver[v]+=1
        for x in {x for f in vf[v] for x in fp[f]}-{v}:
            heapq.heappush(heap,item(x,v));heapq.heappush(heap,item(v,x))
    Fb=np.array([faces[f] for f in range(len(faces)) if hidup[f]]);pakai,inv=np.unique(Fb,return_inverse=True)
    for k,i in list(prim['attributes'].items()):prim['attributes'][k]=baru(i,acc(i)[pakai],k=='POSITION')
    for t in prim.get('targets',[]):
        for k,i in list(t.items()):t[k]=baru(i,acc(i)[pakai],k=='POSITION')
    ty=j['accessors'][prim['indices']]['componentType']
    prim['indices']=baru(prim['indices'],inv.reshape(-1,1).astype(DT[ty]))
    print('segitiga',len(F),'->',len(Fb),'vertex',len(pos),'->',len(pakai))
# buang data lama
dipakai=[]
def a(i):
    if i not in dipakai:dipakai.append(i)
    return dipakai.index(i)
for m in j['meshes']:
    for p in m['primitives']:
        p['attributes']={k:a(v) for k,v in p['attributes'].items()};p['indices']=a(p['indices'])
        if 'targets' in p:p['targets']=[{k:a(v) for k,v in t.items()} for t in p['targets']]
for s in j.get('skins',[]):s['inverseBindMatrices']=a(s['inverseBindMatrices'])
for an in j.get('animations',[]):
    for s in an['samplers']:s['input']=a(s['input']);s['output']=a(s['output'])
out=bytearray();views=[]
def view(i):
    o=j['bufferViews'][i];out.extend(b'\0'*(-len(out)%4));b=blob[o.get('byteOffset',0):][:o['byteLength']]
    views.append({**o,'byteOffset':len(out)});out.extend(b);return len(views)-1
accs=[dict(j['accessors'][i]) for i in dipakai]
for x in accs:x['bufferView']=view(x['bufferView'])
for im in j.get('images',[]):im['bufferView']=view(im['bufferView'])
j['accessors']=accs;j['bufferViews']=views;j['buffers']=[{'byteLength':len(out)}]
js=json.dumps(j,separators=(',',':')).encode();js+=b' '*(-len(js)%4);out.extend(b'\0'*(-len(out)%4))
open(dst,'wb').write(struct.pack('<4sII',b'glTF',2,28+len(js)+len(out))+struct.pack('<I4s',len(js),b'JSON')+js+struct.pack('<I4s',len(out),b'BIN\0')+bytes(out))

#!/usr/bin/env python3
"""Ringankan model pohon: warna tekstur dipindah ke vertex, lalu ringankan.py.
Pakai: python3 tools/pohon.py masuk.glb model/pohon_mangga_1.glb 3000"""
import struct,json,io,sys,subprocess,numpy as np
from PIL import Image
def tulis(path,P,Nr,C,I):
    arr=[(P.astype('<f4'),'VEC3',5126),(Nr.astype('<f4'),'VEC3',5126),(C.astype('<f4'),'VEC3',5126),(I.astype('<u4').reshape(-1,1),'SCALAR',5125)]
    bl=b'';views=[];acc=[]
    for i,(a,t,ct) in enumerate(arr):
        views.append({'buffer':0,'byteOffset':len(bl),'byteLength':a.nbytes});bl+=a.tobytes();acc.append({'bufferView':i,'componentType':ct,'count':len(a),'type':t})
    acc[0].update(min=P.min(0).tolist(),max=P.max(0).tolist())
    j={'asset':{'version':'2.0'},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'mesh':0,'name':'pohon'}],
       'meshes':[{'primitives':[{'attributes':{'POSITION':0,'NORMAL':1,'COLOR_0':2},'indices':3}]}],'accessors':acc,'bufferViews':views,'buffers':[{'byteLength':len(bl)}]}
    s=json.dumps(j).encode();s+=b' '*(-len(s)%4)
    open(path,'wb').write(struct.pack('<III',0x46546C67,2,28+len(s)+len(bl))+struct.pack('<II',len(s),0x4E4F534A)+s+struct.pack('<II',len(bl),0x004E4942)+bl)
def baca(path):
    b=open(path,'rb').read();n=struct.unpack('<I',b[12:16])[0];j=json.loads(b[20:20+n]);bl=b[28+n:]
    def A(i):
        a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];t={5126:'<f4',5123:'<u2',5125:'<u4'}[a['componentType']]
        k={'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']];return np.frombuffer(bl,t,a['count']*k,v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,k)
    return j,bl,A
def normal(P,F):
    n=np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]]);N=np.zeros_like(P)
    for k in range(3): np.add.at(N,F[:,k],n)
    return N/(np.linalg.norm(N,axis=1,keepdims=True)+1e-12)
src,dst,target=sys.argv[1:4]
j,bl,A=baca(src);p=j['meshes'][0]['primitives'][0];at=p['attributes']
P=A(at['POSITION']).astype(float)[:,[0,2,1]]*[1,-1,1];F=A(p['indices']).reshape(-1,3).astype(int)
ti=j['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index'];v=j['bufferViews'][j['images'][j['textures'][ti]['source']]['bufferView']]
tx=np.array(Image.open(io.BytesIO(bl[v.get('byteOffset',0):][:v['byteLength']])).convert('RGB').resize((512,512)))/255
uv=np.clip(A(at['TEXCOORD_0']),0,.999);vc=tx[(uv[:,1]*512).astype(int),(uv[:,0]*512).astype(int)]
P[:,1]-=P[:,1].min();P/=P[:,1].max()
U,idx=np.unique(np.round(P,5),axis=0,return_inverse=True);idx=idx.ravel()
C=np.zeros_like(U);np.add.at(C,idx,vc);C/=np.bincount(idx)[:,None];F=idx[F]
F=F[(F[:,0]!=F[:,1])&(F[:,1]!=F[:,2])&(F[:,0]!=F[:,2])]
tulis(dst,U,normal(U,F),C**2.2,F)
subprocess.run([sys.executable,'-I','tools/ringankan.py',dst,dst,target],check=True)
j,bl,A=baca(dst);p=j['meshes'][0]['primitives'][0];at=p['attributes']
P=A(at['POSITION']).astype(float);F=A(p['indices']).reshape(-1,3).astype(int);C=A(at['COLOR_0']).astype(float)
use,F=np.unique(F,return_inverse=True);F=F.reshape(-1,3);tulis(dst,P[use],normal(P[use],F),C[use],F)

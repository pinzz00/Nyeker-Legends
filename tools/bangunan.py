#!/usr/bin/env python3
"""Ringankan rumah/penjual bertekstur: buang peta normal/logam, tekstur 1024 JPG, lalu ringankan.py.
Model jadi tinggi 1, alas di y=0, di tengah. Pakai: python3 tools/bangunan.py masuk.glb model/x.glb 12000"""
import struct,json,io,sys,subprocess,numpy as np
from PIL import Image
src,dst,target=sys.argv[1:4]
b=open(src,'rb').read();n=struct.unpack('<I',b[12:16])[0];j=json.loads(b[20:20+n]);bl=b[28+n:]
def A(i):
    a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];t={5126:'<f4',5123:'<u2',5125:'<u4'}[a['componentType']]
    k={'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']];return np.frombuffer(bl,t,a['count']*k,v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,k)
p=j['meshes'][0]['primitives'][0];at=p['attributes']
P=A(at['POSITION']).astype(float)[:,[0,2,1]]*[1,-1,1]
P-=[(P[:,0].max()+P[:,0].min())/2,P[:,1].min(),(P[:,2].max()+P[:,2].min())/2];P/=P[:,1].max()
ti=j['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index'];v=j['bufferViews'][j['images'][j['textures'][ti]['source']]['bufferView']]
o=io.BytesIO();Image.open(io.BytesIO(bl[v.get('byteOffset',0):][:v['byteLength']])).convert('RGB').resize((1024,1024),Image.LANCZOS).save(o,'JPEG',quality=88)
arr=[(P.astype('<f4'),'VEC3',5126),(A(at['NORMAL']).astype(float)[:,[0,2,1]]*[1,-1,1],'VEC3',5126),(A(at['TEXCOORD_0']),'VEC2',5126),(A(p['indices']).astype('<u4'),'SCALAR',5125)]
out=b'';views=[];acc=[]
for i,(a,t,ct) in enumerate(arr):
    d=np.asarray(a,'<u4' if ct==5125 else '<f4').tobytes();views.append({'buffer':0,'byteOffset':len(out),'byteLength':len(d)});out+=d
    acc.append({'bufferView':i,'componentType':ct,'count':len(a),'type':t})
acc[0].update(min=P.min(0).tolist(),max=P.max(0).tolist())
views.append({'buffer':0,'byteOffset':len(out),'byteLength':len(o.getvalue())});out+=o.getvalue();out+=b'\0'*(-len(out)%4)
g={'asset':{'version':'2.0'},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'mesh':0}],
 'meshes':[{'primitives':[{'attributes':{'POSITION':0,'NORMAL':1,'TEXCOORD_0':2},'indices':3,'material':0}]}],
 'materials':[{'doubleSided':True,'pbrMetallicRoughness':{'baseColorTexture':{'index':0},'metallicFactor':0,'roughnessFactor':1}}],
 'textures':[{'source':0}],'images':[{'bufferView':4,'mimeType':'image/jpeg'}],'accessors':acc,'bufferViews':views,'buffers':[{'byteLength':len(out)}]}
s=json.dumps(g).encode();s+=b' '*(-len(s)%4)
open(dst,'wb').write(struct.pack('<III',0x46546C67,2,28+len(s)+len(out))+struct.pack('<II',len(s),0x4E4F534A)+s+struct.pack('<II',len(out),0x004E4942)+out)
subprocess.run([sys.executable,'-I','tools/ringankan.py',dst,dst,target],check=True)

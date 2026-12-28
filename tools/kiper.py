# Buat model/karakter_kiper_anak_1.glb: mesh mentah + rangka/bobot/animasi pemain.
# python3 tools/kiper.py mentah.glb
import json,struct,io,sys,numpy as np
from PIL import Image
from scipy.spatial import cKDTree
TY={5126:'<f4',5125:'<u4',5123:'<u2',5121:'<u1'};NC={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}
def load(f):
    d=open(f,'rb').read();n=struct.unpack('<I',d[12:16])[0];return json.loads(d[20:20+n]),d[28+n:]
def acc(j,b,i):
    a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];t=np.dtype(TY[a['componentType']]);k=NC[a['type']]
    s=v.get('byteStride') or k*t.itemsize;o=v.get('byteOffset',0)+a.get('byteOffset',0)
    raw=np.frombuffer(b,np.uint8,s*(a['count']-1)+k*t.itemsize,o)
    return raw[np.arange(a['count'])[:,None]*s+np.arange(k*t.itemsize)].copy().view(t).reshape(a['count'],k)
def img(j,b,tex):
    t=j['textures'][tex];s=t['source'] if 'source' in t else list(t['extensions'].values())[0]['source']
    v=j['bufferViews'][j['images'][s]['bufferView']];o=v.get('byteOffset',0)
    return Image.open(io.BytesIO(b[o:o+v['byteLength']])).convert('RGB')
j,b=load('model/karakter_pemain_anak_1.glb');P=j['meshes'][0]['primitives'][0];A=P['attributes']
k,kb=load(sys.argv[1]);Q=k['meshes'][0]['primitives'][0]
V=acc(k,kb,Q['attributes']['POSITION']).astype(float);N=acc(k,kb,Q['attributes']['NORMAL']).astype(float)
if k['nodes'][0].get('rotation'):V,N=[x[:,[0,2,1]]*[1,-1,1] for x in(V,N)]
U=acc(k,kb,Q['attributes']['TEXCOORD_0']);F=acc(k,kb,Q['indices']).astype(np.uint32)
im=img(k,kb,k['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index']).resize((1024,1024),Image.LANCZOS)
M=acc(j,b,A['POSITION']).astype(float)
# samakan tinggi, kaki, dan pusat
s=np.ptp(M[:,1])/np.ptp(V[:,1]);c=lambda X:np.array([(X[:,0].min()+X[:,0].max())/2,X[:,1].min(),np.median(X[:,2])])
V=(V-c(V))*s+c(M)
print('rentang pemain',np.ptp(M,axis=0).round(3),'kiper',np.ptp(V,axis=0).round(3))
d,i=cKDTree(M).query(V);print('jarak bobot rata2/maks',d.mean().round(4),d.max().round(3))
J=acc(j,b,A['JOINTS_0'])[i];W=acc(j,b,A['WEIGHTS_0'])[i]
# topeng baju: putih, di badan
T=np.array(im)/255;x=U%1;col=T[(x[:,1]*1023).astype(int),(x[:,0]*1023).astype(int)]
h=(V[:,1]-V[:,1].min())/np.ptp(V[:,1])
baju=(col.min(1)>.6)&(np.ptp(col,axis=1)<.12)&(h>.25)&(h<.69)
U2=np.where(baju[:,None],[0,3.],V[:,:2])   # y=3 penanda baju, lainnya proyeksi wajah;print('vertex baju',int(baju.sum()))
out=bytearray();views=[]
def view(x):
    while len(out)%4:out.append(0)
    views.append({'buffer':0,'byteOffset':len(out),'byteLength':len(x)});out.extend(x);return len(views)-1
acs=[]
def add(a,ct,ty,**kw):
    acs.append(dict(bufferView=view(np.ascontiguousarray(a,TY[ct]).tobytes()),componentType=ct,count=a.size if ty=='SCALAR' else len(a),type=ty,**kw));return len(acs)-1
old=j['accessors'];seen={}
def keep(i):
    if i not in seen:
        a=old[i];extra={x:a[x] for x in('min','max','normalized') if x in a}
        seen[i]=add(acc(j,b,i),a['componentType'],a['type'],**extra)
    return seen[i]
for sk in j['skins']:sk['inverseBindMatrices']=keep(sk['inverseBindMatrices'])
for an in j['animations']:
    for sm in an['samplers']:sm['input']=keep(sm['input']);sm['output']=keep(sm['output'])
ja=old[A['JOINTS_0']];wa=old[A['WEIGHTS_0']]
j['meshes']=[{'primitives':[{'material':0,'indices':add(F,5125,'SCALAR'),'attributes':{
 'POSITION':add(V,5126,'VEC3',min=V.astype('f4').min(0).tolist(),max=V.astype('f4').max(0).tolist()),
 'NORMAL':add(N,5126,'VEC3'),'TEXCOORD_0':add(U,5126,'VEC2'),'TEXCOORD_1':add(U2,5126,'VEC2'),
 'COLOR_0':add(np.zeros((len(V),4)),5126,'VEC4'),
 'JOINTS_0':add(J,ja['componentType'],'VEC4'),
 'WEIGHTS_0':add(W,wa['componentType'],'VEC4',**({'normalized':True} if wa.get('normalized') else {}))}}]}]
o=io.BytesIO();im.save(o,'PNG');j['images']=[{'mimeType':'image/png','bufferView':view(o.getvalue())}];j['textures']=[{'source':0}]
j['accessors']=acs;j['bufferViews']=views
while len(out)%4:out.append(0)
j['buffers']=[{'byteLength':len(out)}];t=json.dumps(j).encode();t+=b' '*(-len(t)%4)
open('model/karakter_kiper_anak_1.glb','wb').write(struct.pack('<III',0x46546C67,2,28+len(t)+len(out))+struct.pack('<II',len(t),0x4E4F534A)+t+struct.pack('<II',len(out),0x004E4942)+out)

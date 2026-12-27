# GLB gawang mentah -> model/gawang.glb (koordinat game, UV2.x = kelenturan) + gawang.jpg
# Pakai: python3 tools/gawang.py gawang_asli.glb
import json,struct,io,sys,numpy as np
from PIL import Image
d=open(sys.argv[1],'rb').read();n=struct.unpack('<I',d[12:16])[0];j=json.loads(d[20:20+n]);bn=d[28+n:]
def get(i):
    a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];k={'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']]
    return np.frombuffer(bn,{5123:np.uint16,5125:np.uint32,5126:np.float32}[a['componentType']],a['count']*k,v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,k).astype(float)
pr=j['meshes'][0]['primitives'][0];at=pr['attributes']
rot=lambda a:np.c_[a[:,0],-a[:,2],a[:,1]]          # node diputar 90 derajat di sumbu X
P=rot(get(at['POSITION']));N=rot(get(at['NORMAL']));UV=get(at['TEXCOORD_0']);I=get(pr['indices']).astype(np.uint32)
# jarak ke rangka bambu menentukan bagian yang lentur (jaring)
FZ,BZ,X,T,B=.223,-.276,.4725,.449,.015
seg=[((-X,T,FZ),(X,T,FZ)),((-X,B,BZ),(X,B,BZ))]
for x in (-X,X):seg+=[((x,0,FZ),(x,T,FZ)),((x,B,FZ),(x,B,BZ)),((x,T,FZ),(x,B,BZ))]
jarak=np.full(len(P),9.)
for a,b in seg:
    a,b=np.array(a),np.array(b);h=np.clip((P-a)@(b-a)/((b-a)@(b-a)),0,1)
    jarak=np.minimum(jarak,np.linalg.norm(P-a-h[:,None]*(b-a),axis=1))
w=np.clip((jarak-.03)/.09,0,1);w=w*w*(3-2*w)
# x = kedalaman, y = tinggi 2.4, z = lebar 6
Q=np.c_[(FZ-P[:,2])*3.4,P[:,1]*5.35,P[:,0]*6.35]
NQ=np.c_[-N[:,2]/3.4,N[:,1]/5.35,N[:,0]/6.35];NQ/=np.linalg.norm(NQ,axis=1)[:,None]+1e-12
src=j['textures'][j['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index']]['source']
v=j['bufferViews'][j['images'][src]['bufferView']]
Image.open(io.BytesIO(bn[v.get('byteOffset',0):][:v['byteLength']])).convert('RGB').resize((1024,1024),Image.LANCZOS).save('model/gawang.jpg',quality=88)
blob=bytearray();views=[];accs=[]
def acc(a,ct,ty):
    a=np.ascontiguousarray(a,{5125:np.uint32,5126:np.float32}[ct]);b=a.tobytes()
    views.append({'buffer':0,'byteOffset':len(blob),'byteLength':len(b)});blob.extend(b)
    accs.append({'bufferView':len(views)-1,'componentType':ct,'count':len(a),'type':ty,**({'min':a.min(0).tolist(),'max':a.max(0).tolist()} if ty=='VEC3' else {})});return len(accs)-1
at={'POSITION':acc(Q,5126,'VEC3'),'NORMAL':acc(NQ,5126,'VEC3'),'TEXCOORD_0':acc(UV,5126,'VEC2'),'TEXCOORD_1':acc(np.c_[w,w*0],5126,'VEC2')}
o={'asset':{'version':'2.0'},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'mesh':0,'name':'gawang'}],
   'meshes':[{'primitives':[{'attributes':at,'indices':acc(I.reshape(-1),5125,'SCALAR')}]}],'accessors':accs,'bufferViews':views,'buffers':[{'byteLength':len(blob)}]}
js=json.dumps(o).encode();js+=b' '*(-len(js)%4)
open('model/gawang.glb','wb').write(struct.pack('<III',0x46546C67,2,28+len(js)+len(blob))+struct.pack('<II',len(js),0x4E4F534A)+js+struct.pack('<II',len(blob),0x004E4942)+blob)
print('lentur',int((w>0).sum()),'dari',len(P))

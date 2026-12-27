import struct,json,io,numpy as np
from PIL import Image
L=lambda f,t,c:np.fromfile('pv/'+f,t).reshape(-1,c)
rot=lambda v:np.stack([v[:,0],-v[:,2],v[:,1]],1).astype('<f4')
P=rot(L('v.bin','<f4',3));N=rot(L('n.bin','<f4',3));U=L('u.bin','<f4',2)
tex=Image.open('m/texture.png').convert('RGB').resize((1024,1024),Image.LANCZOS)
b=io.BytesIO();tex.save(b,'JPEG',quality=92);TEX=b.getvalue()
# nama, induk, posisi dunia
J=[('hips',-1,(0,.36,0)),('spine',0,(0,.44,0)),('chest',1,(0,.54,0)),('head',2,(0,.71,0))]
for S,m in (('L',1),('R',-1)):
    k=len(J)
    J+=[('arm'+S,2,(m*.11,.66,0)),('fore'+S,k,(m*.235,.678,0)),('hand'+S,k+1,(m*.345,.69,0)),('fingA'+S,k+2,(m*.395,.695,0)),('fingB'+S,k+3,(m*.418,.695,0)),('thumb'+S,k+2,(m*.362,.68,.01)),
        ('thigh'+S,0,(m*.072,.34,0)),('shin'+S,k+6,(m*.108,.19,0)),('foot'+S,k+7,(m*.148,.055,-.005))]
B={n:i for i,(n,_,_) in enumerate(J)}
def ss(a,b,v):
    t=np.clip((v-a)/(b-a),0,1);return t*t*(3-2*t)
x,y=P[:,0],P[:,1];ax=np.abs(x);n=len(P);W=np.zeros((n,len(J)))
arm=np.where(ax>=.2,(y>.5)*1.0,ss(.095,.145,ax)*ss(.575,.62,y)*(y<.735))
thumb=ss(.345,.365,ax)*ss(.684,.668,y)
fA=ss(.385,.403,ax)*(1-thumb);fB=ss(.41,.426,ax)*(1-thumb)
hand=ss(.33,.355,ax);fore=ss(.215,.255,ax)
leg=ss(.385,.30,y)*np.maximum(ss(.004,.04,ax),ss(.30,.25,y))*(1-arm)
shin=ss(.215,.165,y);foot=ss(.085,.05,y)
for S,m in (('L',x>=0),('R',x<0)):
    for nm,v in (('arm',arm*(1-fore)),('fore',arm*fore*(1-hand)),('hand',arm*hand*(1-fA)*(1-thumb)),('fingA',arm*hand*fA*(1-fB)),('fingB',arm*hand*fB),('thumb',arm*hand*thumb),
                 ('thigh',leg*(1-shin)),('shin',leg*shin*(1-foot)),('foot',leg*shin*foot)):
        W[m,B[nm+S]]=v[m]
rest=np.clip(1-arm-leg,0,1)
head=np.minimum(ss(.69,.725,y)*(1-arm),rest);rest=rest-head;W[:,B['head']]=head
ch=ss(.49,.57,y);sp=ss(.38,.46,y)
W[:,B['chest']]=rest*ch;W[:,B['spine']]=rest*(1-ch)*sp;W[:,B['hips']]=rest*(1-ch)*(1-sp)
top=np.argsort(-W,1)[:,:4];w=np.take_along_axis(W,top,1);w/=w.sum(1,keepdims=True)
# ekspresi wajah (morph target)
muka=((P[:,2]>.04)&(y>.74)&(y<.97))*1.0
mo=np.exp(-((x/.068)**4+((y-.793)/.034)**4))*muka
al=np.exp(-(((ax-.06)/.048)**4+((y-.922)/.022)**4))*muka
dalam=np.clip((.1-ax)/.07,0,1);sudut=np.clip(ax/.055,0,1.2)**2
def M(dx=0,dy=0):
    d=np.zeros((len(P),3),'<f4');d[:,0]=dx;d[:,1]=dy;return d
rapat=(.797-y)*.72*mo
MORPH={'senang':M(x*.16*mo, .014*sudut*mo+.008*al),
       'sedih':M(-x*.15*mo, rapat*.7-.026*sudut*mo+.01*mo+.024*dalam*al-.006*(1-dalam)*al),
       'marah':M(0, rapat*.55-.01*sudut*mo-.027*dalam*al+.006*(1-dalam)*al),
       'teriak':M(x*.06*mo, (y-.806)*.55*mo+.014*al),
       'kaget':M(-x*.3*mo, (y-.797)*.45*mo+.026*al),
       'rapat':M(-x*.05*mo, rapat)}
for d in MORPH.values():d*=np.clip((y-.84)/.04,0,1)[:,None].astype('<f4')  # mulut diatur shader
UV2=P[:,:2].copy();UV2[(P[:,2]<.04)&(y>.75),1]+=10
def write(path,idx):
    I=idx.reshape(-1,3)[:,::-1]
    used,inv=np.unique(I,return_inverse=True)
    blob=bytearray();views=[];accs=[]
    def view(d):
        blob.extend(b'\0'*(-len(blob)%4));views.append({'buffer':0,'byteOffset':len(blob),'byteLength':len(d)});blob.extend(d);return len(views)-1
    def acc(a,ct,ty,**kw):
        accs.append({'bufferView':view(a.tobytes()),'componentType':ct,'count':len(a),'type':ty,**kw});return len(accs)-1
    p=P[used]
    at={'POSITION':acc(p,5126,'VEC3',min=p.min(0).tolist(),max=p.max(0).tolist()),'NORMAL':acc(N[used],5126,'VEC3'),
        'TEXCOORD_0':acc(U[used].astype('<f4'),5126,'VEC2'),'TEXCOORD_1':acc(UV2[used].astype('<f4'),5126,'VEC2'),
        'JOINTS_0':acc(top[used].astype('u1'),5121,'VEC4'),'WEIGHTS_0':acc(w[used].astype('<f4'),5126,'VEC4')}
    ind=acc(inv.astype('<u2').ravel(),5123,'SCALAR')
    tg=[{'POSITION':acc(d[used],5126,'VEC3',min=d[used].min(0).tolist(),max=d[used].max(0).tolist())} for d in MORPH.values()]
    ibm=np.zeros((len(J),16),'<f4')
    nodes=[]
    for i,(nm,par,pos) in enumerate(J):
        m=np.eye(4);m[:3,3]=-np.array(pos);ibm[i]=m.T.ravel()
        base=np.array(J[par][2]) if par>=0 else np.zeros(3)
        nodes.append({'name':nm,'translation':(np.array(pos)-base).round(4).tolist()})
        ch=[k for k,q in enumerate(J) if q[1]==i]
        if ch:nodes[i]['children']=ch
    nodes.append({'name':'badan','mesh':0,'skin':0})
    sk={'joints':list(range(len(J))),'inverseBindMatrices':acc(ibm,5126,'MAT4'),'skeleton':0}
    iv=view(TEX)
    j={'asset':{'version':'2.0'},'scene':0,'scenes':[{'nodes':[0,len(J)]}],'nodes':nodes,'skins':[sk],
       'meshes':[{'primitives':[{'attributes':at,'indices':ind,'material':0,'targets':tg}],'extras':{'targetNames':list(MORPH)}}],
       'materials':[{'pbrMetallicRoughness':{'baseColorTexture':{'index':0},'metallicFactor':0,'roughnessFactor':0.9}}],
       'textures':[{'source':0}],'images':[{'bufferView':iv,'mimeType':'image/jpeg','name':'kulit'}],
       'accessors':accs,'bufferViews':views,'buffers':[{'byteLength':0}]}
    blob.extend(b'\0'*(-len(blob)%4));j['buffers'][0]['byteLength']=len(blob)
    js=json.dumps(j).encode();js+=b' '*(-len(js)%4)
    open(path,'wb').write(struct.pack('<III',0x46546C67,2,28+len(js)+len(blob))+struct.pack('<II',len(js),0x4E4F534A)+js+struct.pack('<II',len(blob),0x004E4942)+blob)
    print(path,len(used),'vert',len(I),'tri')
write('nl/model/karakter_pemain_anak_1.glb',L('lod1.bin','<i4',1).ravel())
write('nl/model/penonton.glb',L('lod3.bin','<i4',1).ravel())

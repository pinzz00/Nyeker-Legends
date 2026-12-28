#!/usr/bin/env python3
"""Model penonton berdiri (tinggi 1) -> pose duduk. Jalankan: python3 tools/duduk.py"""
import struct,json,numpy as np
HIP,KNEE=.46,.26
for nama in ('bapak','ibu','remaja_perempuan','anak_perempuan'):
    d=bytearray(open(f'model/karakter_penonton_{nama}_1.glb','rb').read())
    n=struct.unpack('<I',d[12:16])[0];j=json.loads(d[20:20+n]);at=j['meshes'][0]['primitives'][0]['attributes']
    def arr(key):
        a=j['accessors'][at[key]];v=j['bufferViews'][a['bufferView']]
        assert a['componentType']==5126 and v.get('byteStride',12)==12
        return np.frombuffer(d,'<f4',a['count']*3,28+n+v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,3)
    Q=arr('POSITION');N=arr('NORMAL');Q0=Q.copy().astype(float);N0=N.copy().astype(float)
    kaki=((np.abs(Q0[:,0])<.18)|(Q0[:,1]<.25))&(Q0[:,1]<HIP+.04)
    th=-np.clip((HIP+.04-Q0[:,1])/.08,0,1)*kaki*np.pi/2;c,s=np.cos(th),np.sin(th)
    y=np.maximum(Q0[:,1],KNEE)-HIP;z=Q0[:,2]
    Q[kaki,1]=(HIP+y*c-z*s)[kaki];Q[kaki,2]=(y*s+z*c)[kaki]
    b=kaki&(Q0[:,1]<KNEE);Q[b,1]=HIP+(Q0[b,1]-KNEE);Q[b,2]=Q0[b,2]+(HIP-KNEE)
    r=kaki&(Q0[:,1]>=KNEE)
    N[r,1]=(N0[:,1]*c-N0[:,2]*s)[r];N[r,2]=(N0[:,1]*s+N0[:,2]*c)[r]
    # batas accessor harus ikut berubah
    a=j['accessors'][at['POSITION']];a['min']=Q.min(0).tolist();a['max']=Q.max(0).tolist()
    js=json.dumps(j,separators=(',',':')).encode();js+=b' '*(-len(js)%4);sisa=bytes(d[20+n:])
    open(f'model/karakter_penonton_{nama}_duduk_1.glb','wb').write(struct.pack('<III',0x46546C67,2,20+len(js)+len(sisa))+struct.pack('<II',len(js),0x4E4F534A)+js+sisa)

#!/usr/bin/env python3
"""Pendekkan atap yang menjorok jauh ke belakang (depan = +z). python3 tools/atap.py model.glb..."""
import struct,json,sys,numpy as np
for f in sys.argv[1:]:
    d=bytearray(open(f,'rb').read());n=struct.unpack('<I',d[12:16])[0];j=json.loads(d[20:20+n])
    a=j['accessors'][j['meshes'][0]['primitives'][0]['attributes']['POSITION']];v=j['bufferViews'][a['bufferView']]
    assert v.get('byteStride',12)==12
    P=np.frombuffer(d,'<f4',a['count']*3,28+n+v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,3)
    y,z=P[:,1],P[:,2]
    dinding=np.percentile(z[(y>.15)&(y<.45)],.5);atap=z[y>.5].min();lim=dinding-.06
    m=(y>.45)&(z<lim)
    print(f,'juntai %.2f ->'%(dinding-atap),end=' ')
    z[m]=lim+(z[m]-lim)*.2;print('%.2f'%(dinding-z[y>.5].min()))
    a['min']=P.min(0).tolist();a['max']=P.max(0).tolist()
    js=json.dumps(j,separators=(',',':')).encode();js+=b' '*(-len(js)%4);sisa=bytes(d[20+n:])
    open(f,'wb').write(struct.pack('<III',0x46546C67,2,20+len(js)+len(sisa))+struct.pack('<II',len(js),0x4E4F534A)+js+sisa)

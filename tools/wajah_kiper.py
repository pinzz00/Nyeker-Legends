# Wajah kiper: muka kiper 0,055 lebih maju dari pemain, jadi digeser dulu, diproses, lalu dikembalikan.
# Sekali jalan setelah kiper.py: python3 tools/wajah_kiper.py
import json,struct,subprocess,sys,numpy as np
F='model/karakter_kiper_anak_1.glb'
def geser(dz):
    d=bytearray(open(F,'rb').read());L=struct.unpack('<I',d[12:16])[0];j=json.loads(d[20:20+L])
    a=j['accessors'][j['meshes'][0]['primitives'][0]['attributes']['POSITION']];v=j['bufferViews'][a['bufferView']]
    P=np.frombuffer(d,'<f4',a['count']*3,28+L+v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,3);P[:,2]+=dz
    open(F,'wb').write(d)   # min/max accessor dibiarkan: wajah.py dan mulut.py menulis ulang
geser(-.055)
for s in ('tools/wajah.py','tools/mulut.py'):subprocess.run([sys.executable,s,F],check=True)
geser(.055)

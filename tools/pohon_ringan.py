#!/usr/bin/env python3
"""Versi ringan pohon (gabung vertex per kotak). Jalankan: python3 tools/pohon_ringan.py"""
import sys,numpy as np
exec(open('tools/pohon.py').read().split('src,dst,target=')[0])
for nama,target in (('mangga',1800),('bambu',500),('kelapa',700)):
    j,bl,A=baca(f'model/pohon_{nama}_1.glb');p=j['meshes'][0]['primitives'][0];at=p['attributes']
    P=A(at['POSITION']).astype(float);C=A(at['COLOR_0']).astype(float);F=A(p['indices']).reshape(-1,3).astype(int)
    sel=.02
    while True:
        _,idx=np.unique(np.floor(P/np.where(P[:,1:2]<.4,min(sel,.035),sel)),axis=0,return_inverse=True);idx=idx.ravel();G=idx[F]
        G=G[(G[:,0]!=G[:,1])&(G[:,1]!=G[:,2])&(G[:,0]!=G[:,2])]
        G=G[np.unique(np.sort(G,axis=1),axis=0,return_index=True)[1]]
        if len(G)<=target: break
        sel*=1.08
    n=np.bincount(idx)[:,None];Q=np.zeros((len(n),3));K=Q.copy();np.add.at(Q,idx,P);np.add.at(K,idx,C);Q/=n;K/=n
    use,G=np.unique(G,return_inverse=True);G=G.reshape(-1,3)
    tulis(f'model/pohon_{nama}_ringan_1.glb',Q[use],normal(Q[use],G),K[use],G);print(nama,len(G))

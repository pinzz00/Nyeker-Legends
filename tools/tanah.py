#!/usr/bin/env python3
"""Tekstur butiran pasir/tanah tanpa sambungan (4x4 m) -> model/tanah.png. Abu 128 = netral."""
import numpy as np
from PIL import Image
N=1024;r=np.random.default_rng(3)
def noise(beta,lo=1,hi=512):
    f=np.hypot(np.fft.fftfreq(N)*N,np.fft.fftfreq(N)[:,None]*N);a=np.where((f>=lo)&(f<=hi),(f+1e-9)**-beta,0)
    n=np.fft.ifft2(np.fft.fft2(r.standard_normal((N,N)))*a).real;return n/n.std()
tinggi=noise(1.8,4,200)*2.2+noise(.8,60,400)*.5      # gumpalan dan butiran
def cap(cx,cy,rx,ry,a,h):   # tambah/kurangi tonjolan lonjong (membungkus di tepi)
    R=int(max(rx,ry))+2;y,x=np.mgrid[-R:R+1,-R:R+1]
    u=x*np.cos(a)+y*np.sin(a);v=-x*np.sin(a)+y*np.cos(a)
    d=np.clip(1-(u/rx)**2-(v/ry)**2,0,1)**.5
    ix=((y+cy)%N,(x+cx)%N);tinggi[ix]+=d*h
warna=np.zeros((N,N))
for _ in range(60):   # bekas telapak kaki
    cx,cy,a=r.integers(N),r.integers(N),r.random()*6.3;cap(cx,cy,26,13,a,-1.8)
for _ in range(2600):  # kerikil
    cx,cy=r.integers(N),r.integers(N);s=r.pareto(2.5)*2.5+2;s=min(s,11);cap(cx,cy,s,s*r.uniform(.6,1),r.random()*6.3,s*.6)
    t=r.uniform(-.22,.3);y,x=np.ogrid[-12:13,-12:13];m=x*x+y*y<=s*s*.7;warna[(y+cy)%N,(x+cx)%N]+=m*t
# bayangan dari arah matahari
cahaya=(tinggi-np.roll(tinggi,(3,3),(0,1)))*.11
bayang=np.clip(np.roll(tinggi,(6,6),(0,1))-tinggi-1.5,0,4)*.07
v=1+cahaya-bayang+warna+noise(1.0,8,500)*.05+noise(.2,200,512)*.07
Image.fromarray((np.clip(v/2,0,1)*255).astype(np.uint8)).save('model/tanah.png')

# rumah di posisi tetap (tidak beraturan), pohon diperbanyak dengan seed tetap
HX=((-16.5,-20.5),(4.5,-27))
def bebas(x,z): return not any(abs(x-hx)<4.2 and hz-3<z<-13 for hx,hz in HX) and not (abs(x-11.5)<4.5 and -20<z<-13)
inst=[t for t in inst if bebas(t[1][:,0].mean(),t[1][:,2].mean())]
rg=random.Random(21);ada=[]
while len(ada)<14:
    x,z=rg.uniform(-30,30),-rg.uniform(14.8,36)
    if not bebas(x,z) or any((x-a)**2+(z-b)**2<6 for a,b in ada): continue
    ada.append((x,z));i=rg.choice([0,0,1,2]);h=[5,5,6.8][i]*rg.uniform(.65,1.25);a=rg.uniform(0,6.28)
    R=np.array([[np.cos(a),0,np.sin(a)],[0,1,0],[-np.sin(a),0,np.cos(a)]]);inst.append((i,TM[i][0]@R.T*h+[x,0,z],TM[i][1]@R.T))
# rimbun menempel di tiap rumah: kiri, kanan, belakang, dan sedikit menutupi tepi depan
for hx,hz in HX:
    for dx,dz,i,h in ((-3.4,.8,0,4.6),(3.3,1.2,0,3.9),(-4.6,-1.8,2,6.4),(4.5,-1.5,1,5.2),(-2,-3.5,0,6),(2.2,-3.8,2,7),(.2,-4.6,0,6.5),(-2.9,3.4,1,3.4),(5.8,.9,0,4.4),(-6,.4,0,5)):
        x,z=hx+dx+rg.uniform(-.4,.4),hz+dz+rg.uniform(-.4,.4);h*=rg.uniform(.9,1.1);a=rg.uniform(0,6.28)
        R=np.array([[np.cos(a),0,np.sin(a)],[0,1,0],[-np.sin(a),0,np.cos(a)]]);inst.append((i,TM[i][0]@R.T*h+[x,0,z],TM[i][1]@R.T))
print(len(inst),sum(len(TM[t[0]][2]) for t in inst))
# barisan pohon rapat tepat di sekeliling lapangan (posisi tetap)
ring=[]
for x in np.arange(-21,21.1,2.8):
    if abs(x-11.5)<3.6 or abs(x)<3.4 or abs(x+16.5)<1.8 or abs(x-4.5)<1.5: continue
    ring.append((x,-14.7))
for sg in (-1,1):
    for z in np.arange(-13,15,3.0): ring.append((sg*23,z))
for x in np.arange(-22,23,3.6): ring.append((x,20.0))
for x,z in ring:
    i=rg.choice([0,0,0,1,2]);h=[4.3,4.6,5.8][i]*rg.uniform(.75,1.2);a=rg.uniform(0,6.28);x+=rg.uniform(-.5,.5);z+=rg.uniform(-.4,.4)
    R=np.array([[np.cos(a),0,np.sin(a)],[0,1,0],[-np.sin(a),0,np.cos(a)]]);inst.append((i,TM[i][0]@R.T*h+[x,0,z],TM[i][1]@R.T))

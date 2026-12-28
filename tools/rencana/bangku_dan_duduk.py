def duduk(Q0,N0):   # tekuk kaki model pose berdiri (tinggi 1) jadi duduk
    Q=Q0.copy();Nn=N0.copy();hip,knee=.46,.26
    kaki=(np.abs(Q[:,0])<.18)&(Q[:,1]<hip+.04)
    w=np.clip((hip+.04-Q[:,1])/.08,0,1)*kaki;th=-w*np.pi/2;c_,s_=np.cos(th),np.sin(th)
    y=np.where(Q0[:,1]<knee,knee,Q0[:,1])-hip;z=Q0[:,2]
    Q[kaki,1]=(hip+y*c_-z*s_)[kaki];Q[kaki,2]=(y*s_+z*c_)[kaki]
    bawah=kaki&(Q0[:,1]<knee);Q[bawah,1]=hip+(Q0[bawah,1]-knee);Q[bawah,2]=Q0[bawah,2]+(hip-knee)
    ny,nz=N0[:,1].copy(),N0[:,2].copy();r=kaki&(Q0[:,1]>=knee)
    Nn[r,1]=(ny*c_-nz*s_)[r];Nn[r,2]=(ny*s_+nz*c_)[r]
    return Q,Nn
def balok(x,y,z,w,h,d,col):
    p=np.array([[x+i*w/2,y+j*h,z+k*d/2] for i in(-1,1) for j in(0,1) for k in(-1,1)])
    for fc,lt in (((2,6,7,3),1.0),((1,5,7,3),.82),((0,4,6,2),.6),((0,1,3,2),.7),((4,5,7,6),.7)):
        q=p[list(fc)];t=np.array([q[[0,1,2]],q[[0,2,3]]]);draw(t,att(t,np.ones((2,3,3))*np.array(col)*lt))
BZ=-13.8
for dz in (-.11,.11): balok(0,.38,BZ+dz,6.2,.07,.2,(.66,.45,.25))
for x_ in (-2.9,-1,1,2.9):
    for dz in (-.15,.15): balok(x_,0,BZ+dz,.11,.38,.09,(.5,.33,.18))
for x_,m,yw in ((-2.5,1,.12),(-1.5,2,-.1),(-.55,0,.05),(.45,3,-.08),(1.45,2,.15),(2.45,1,-.14)):
    Pc,Nc,uc,Ic,tc=CH[m];Qd,Nd=duduk(Pc,Nc);h=tinggi[m]
    Ry=np.array([[np.cos(yw),0,np.sin(yw)],[0,1,0],[-np.sin(yw),0,np.cos(yw)]]);Qd=(Qd-[0,0,0])@Ry.T*h+[x_,.5-.46*h,BZ-.02]
    draw(Qd[Ic],att(Qd[Ic],np.ones((len(Ic),3,3))*(.75+.4*np.clip((Nd@Ry.T)@sun,0,1))[Ic][...,None],uc[Ic]),0,tc)

import sys, json, numpy as np
D=sys.argv[1]; x=np.fromfile(D+'/run.f32',dtype='<f4').astype(np.float64); j=json.load(open(D+'/run.json')); sr=j['rate']
tr=j['trials']; marks=np.array(j['marks']); print('mic',j['micLabel'],'rate',sr,'dur %.0fs'%(len(x)/sr),'trials',len(tr),'screen',j['screen'],'peak %.2f'%np.abs(x).max())
ms=marks[:,0]; mt=marks[:,1]
samp=lambda t: int(np.interp(t,mt,ms))
dbs=[t['db'] for t in tr]; rt=[t['t']-t['shown'] for t in tr]
print('live tap dB: min %.0f median %.0f max %.0f | time to tap ms: median %.0f, >1500ms: %d (likely a missed first tap)'%(min(dbs),np.median(dbs),max(dbs),np.median(rt),sum(1 for r in rt if r>1500)))
# lowpassed envelope for precise onset
def lowband(seg):
    S=np.fft.rfft(seg); f=np.fft.rfftfreq(len(seg),1/sr); S[(f<60)|(f>400)]=0; return np.fft.irfft(S,len(seg))
# tone demod (whole signal)
t=np.arange(len(x))/sr; dec=48
def demod(f): z=x*np.exp(-2j*np.pi*f*t); m=len(z)//dec; return z[:m*dec].reshape(m,dec).mean(1)
zL=demod(j['toneL']); zR=demod(j['toneR']); fs=sr/dec
aL=20*np.log10(np.abs(zL)+1e-9); aR=20*np.log10(np.abs(zR)+1e-9)
print('tone level dB: L median %.1f R median %.1f ; noise ref (demod at 17.9k) %.1f'%(np.median(aL),np.median(aR),np.median(20*np.log10(np.abs(demod(17900))+1e-9))))
F1=[];F2=[];Y=[];keep=[]
nb=36; edges=np.geomspace(50,8000,nb+1)
for i,tt in enumerate(tr):
    s0=samp(tt['t']); a=max(0,s0-int(0.25*sr)); b=min(len(x),s0+int(0.15*sr)); seg=lowband(x[a:b]); env=np.convolve(seg**2,np.ones(240)/240,'same')
    pk=env.argmax(); thr=env[pk]*0.1; k=pk
    while k>0 and env[k]>thr: k-=1
    on=a+k
    w=x[on-240:on-240+4096]
    if len(w)<4096: continue
    S=np.abs(np.fft.rfft(w*np.hanning(4096)))**2; f=np.fft.rfftfreq(4096,1/sr)
    bands=np.array([10*np.log10(S[(f>=edges[q])&(f<edges[q+1])].sum()+1e-12) for q in range(nb)])
    lvl=bands.mean(); F1.append(np.r_[bands-lvl])
    # tone: amplitude and phase change, pre-tap (-400..-250ms = hand approaching) vs at contact (-40..+20ms), relative to idle (-900..-700ms before 'shown' not available -> use session median)
    d=lambda arr,lo,hi: np.median(arr[int((on/sr+lo)*fs):int((on/sr+hi)*fs)])
    ph=lambda z,lo,hi: np.angle(np.mean(z[int((on/sr+lo)*fs):int((on/sr+hi)*fs)]))
    feats=[]
    for (az,zz) in ((aL,zL),(aR,zR)):
        base=np.median(az)
        for lo,hi in ((-0.30,-0.20),(-0.15,-0.08),(-0.06,0.0),(0.02,0.10)): feats.append(d(az,lo,hi)-base)
        p=ph(zz,-0.06,0.0); feats += [np.cos(p),np.sin(p)]
    F2.append(feats); Y.append((tt['c'],tt['r'])); keep.append(i)
F1=np.array(F1);F2=np.array(F2);Y=np.array(Y); n=len(Y); print('usable taps',n)
cls=Y[:,0]+4*Y[:,1]
def z(F): return (F-F.mean(0))/(F.std(0)+1e-9)
def loo_knn(F,lab,k=3):
    F=z(F); ok=0
    for i in range(n):
        d=((F-F[i])**2).sum(1); d[i]=1e18; nn=np.argsort(d)[:k]; v=np.bincount(lab[nn],minlength=lab.max()+1).astype(float)
        for q,m in enumerate(nn): v[lab[m]]+=1e-3*(k-q)
        ok+= v.argmax()==lab[i]
    return ok/n
def loo_ridge(F,lam=10.0):
    F=z(F); P=np.zeros((n,2)); T=np.c_[(Y[:,0]+.5)/4,(Y[:,1]+.5)/3]
    for i in range(n):
        m=np.ones(n,bool); m[i]=False; A=np.c_[F[m],np.ones(m.sum())]; W=np.linalg.solve(A.T@A+lam*np.eye(A.shape[1]),A.T@T[m]); P[i]=np.r_[F[i],1]@W
    return P,T
def report(name,F):
    lr=(Y[:,0]>=2).astype(int); quad=(Y[:,0]>=2).astype(int)+2*(Y[:,1]>=1.5).astype(int)
    tb=(Y[:,1]==0).astype(int)  # top row vs rest
    P,T=loo_ridge(F); ex=np.abs(P[:,0]-T[:,0])*1470; ey=np.abs(P[:,1]-T[:,1])*923
    pc=np.clip((P[:,0]*4).astype(int),0,3); pr=np.clip((P[:,1]*3).astype(int),0,2)
    cx=np.corrcoef(P[:,0],T[:,0])[0,1]; cy=np.corrcoef(P[:,1],T[:,1])[0,1]
    print('%-12s kNN: zone(12) %3.0f%% [chance 8]  column(4) %3.0f%% [25]  row(3) %3.0f%% [33]  left/right %3.0f%% [50] | ridge: column %3.0f%% row %3.0f%% zone %3.0f%%  corr x %.2f y %.2f  median err x %4.0fpx y %4.0fpx'%(
        name,100*loo_knn(F,cls),100*loo_knn(F,Y[:,0]),100*loo_knn(F,Y[:,1]),100*loo_knn(F,lr),100*(pc==Y[:,0]).mean(),100*(pr==Y[:,1]).mean(),100*((pc==Y[:,0])&(pr==Y[:,1])).mean(),cx,cy,np.median(ex),np.median(ey)))
    return P,T
report('thump only',F1); report('tones only',F2); P,T=report('both',np.c_[F1,F2])
# shuffled-label sanity check
rng=np.random.default_rng(0); Ys=Y.copy(); perm=rng.permutation(n); Yb=Y; Y=Y[perm]; cls_b=cls; cls=cls[perm]
print('shuffled labels (should be chance):'); report('both',np.c_[F1,F2]); Y=Yb; cls=cls_b
# confusion by column for ridge both
pc=np.clip((P[:,0]*4).astype(int),0,3); C=np.zeros((4,4),int)
for a,b in zip(Y[:,0],pc): C[a,b]+=1
print('column confusion (rows=true, cols=predicted):'); print(C)
pr=np.clip((P[:,1]*3).astype(int),0,2); R=np.zeros((3,3),int)
for a,b in zip(Y[:,1],pr): R[a,b]+=1
print('row confusion:'); print(R)
# learning curve: train on first k reps, test on rest (ridge both)
F=z(np.c_[F1,F2]); Tt=np.c_[(Y[:,0]+.5)/4,(Y[:,1]+.5)/3]
for reps in (1,2,3,4):
    m=np.arange(n)<reps*12; A=np.c_[F[m],np.ones(m.sum())]; W=np.linalg.solve(A.T@A+10*np.eye(A.shape[1]),A.T@Tt[m]); Pp=np.c_[F[~m],np.ones((~m).sum())]@W
    c=np.clip((Pp[:,0]*4).astype(int),0,3); r=np.clip((Pp[:,1]*3).astype(int),0,2)
    print('train on first %d taps, test on later %d: column %3.0f%% row %3.0f%% zone %3.0f%% left/right %3.0f%%'%(m.sum(),(~m).sum(),100*(c==Y[~m,0]).mean(),100*(r==Y[~m,1]).mean(),100*((c==Y[~m,0])&(r==Y[~m,1])).mean(),100*((Pp[:,0]>=.5)==(Y[~m,0]>=2)).mean()))

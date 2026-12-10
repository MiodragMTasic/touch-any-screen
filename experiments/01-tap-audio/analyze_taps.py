import sys, json, numpy as np
D=sys.argv[1]
x=np.fromfile(D+'/run.f32',dtype='<f4'); sr=48000
j=json.load(open(D+'/run.json')); ev=j['events']
t0=[e for e in ev if e['type']=='schedule_t0'][0]['t0']
pf=[e for e in ev if e['type']=='pcm_first'][0]
off=(pf['t']-t0)/1000 - 4096/sr   # schedule time of sample 0 (approx)
print('samples',len(x),'dur',len(x)/sr,'peak',np.abs(x).max(),'rms',np.sqrt((x**2).mean()),'sample0 at sched t=',round(off,3))
# overall spectrum
N=1<<16; seg=x[sr*10:sr*10+N]*np.hanning(N); sp=20*np.log10(np.abs(np.fft.rfft(seg))/N+1e-12); f=np.fft.rfftfreq(N,1/sr)
def band(lo,hi): m=(f>=lo)&(f<hi); return sp[m].max()
for lo,hi in [(50,200),(200,1000),(1000,4000),(4000,10000),(10000,17000),(17000,18000),(18400,18600),(19400,19600),(20000,23000)]:
    print('band %5d-%5d peak %.1f dB'%(lo,hi,band(lo,hi)))
# STFT
W=1024; H=256
n=(len(x)-W)//H; idx=np.arange(W)[None,:]+H*np.arange(n)[:,None]
S=np.abs(np.fft.rfft(x[idx]*np.hanning(W),axis=1)); fr=np.fft.rfftfreq(W,1/sr); tt=off+(np.arange(n)*H+W/2)/sr
def be(lo,hi): m=(fr>=lo)&(fr<hi); return (S[:,m]**2).sum(1)
bands={'lo 60-400':be(60,400),'mid 400-2k':be(400,2000),'hi 2k-8k':be(2000,8000),'vhi 8k-16k':be(8000,16000)}
phases=[]
for e in ev:
    if e['type']=='tap_target': phases.append(((e['t']-t0)/1000,e['dur'],'tap %d (%d,%d)'%(e['i'],e['x'],e['y'])))
    if e['type']=='phase': phases.append(((e['t']-t0)/1000,e['dur'],e['name']))
keys=[(e['t']-t0)/1000 for e in ev if e['type']=='key']
print('key events at',[round(k,2) for k in keys])
for name,E in bands.items():
    med=np.median(E); 
    # spectral-flux-like onset: ratio of energy to running median of previous 0.3s
    k=int(0.3*sr/H); prev=np.array([np.median(E[max(0,i-k):i]) if i>3 else med for i in range(n)])
    ratio=10*np.log10((E+1e-12)/(prev+1e-12))
    print('\n==',name,'median dB',round(10*np.log10(med+1e-12),1))
    for (ts,d,lab) in phases:
        m=(tt>=ts)&(tt<ts+d); r=ratio[m]; 
        # peaks > 10 dB separated by 150ms
        pk=[]; last=-9
        for i in np.where(m)[0]:
            if ratio[i]>10 and ratio[i]==ratio[max(0,i-15):i+16].max() and tt[i]-last>0.15: pk.append((round(tt[i]-ts,2),round(ratio[i],1))); last=tt[i]
        print('%-18s max %5.1f dB  p50 %5.1f  onsets>10dB: %s'%(lab,r.max(),np.median(r),pk[:8]))

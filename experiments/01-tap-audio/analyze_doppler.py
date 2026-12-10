import sys, json, numpy as np
D=sys.argv[1]
x=np.fromfile(D+'/run.f32',dtype='<f4').astype(np.float64); sr=48000
j=json.load(open(D+'/run.json')); ev=j['events']
t0=[e for e in ev if e['type']=='schedule_t0'][0]['t0']; pf=[e for e in ev if e['type']=='pcm_first'][0]
off=(pf['t']-t0)/1000-4096/sr
# low band onset times (taps)
W=1024;H=256;n=(len(x)-W)//H; idx=np.arange(W)[None,:]+H*np.arange(n)[:,None]
S=np.abs(np.fft.rfft(x[idx]*np.hanning(W),axis=1)); fr=np.fft.rfftfreq(W,1/sr); tt=off+(np.arange(n)*H+W/2)/sr
E=(S[:,(fr>=60)&(fr<400)]**2).sum(1); Eh=(S[:,(fr>=2000)&(fr<8000)]**2).sum(1)
k=int(0.3*sr/H); 
def ratio(E): 
    prev=np.array([np.median(E[max(0,i-k):i]) if i>3 else np.median(E) for i in range(n)]); return 10*np.log10((E+1e-12)/(prev+1e-12))
rl=ratio(E); rh=ratio(Eh)
on=[];last=-9
for i in range(n):
    if rl[i]>12 and rl[i]==rl[max(0,i-15):i+16].max() and tt[i]-last>0.2: on.append(i); last=tt[i]
print('low-band onsets >12dB: time, lowdB, highdB(within 30ms)')
for i in on: print('  t=%6.2f low %5.1f high %5.1f'%(tt[i],rl[i],rh[max(0,i-6):i+7].max()))
# Doppler: demodulate each tone
dec=48; fs=sr/dec
def demod(f):
    t=np.arange(len(x))/sr; z=x*np.exp(-2j*np.pi*f*t)
    # boxcar lowpass + decimate (crude), twice for better rejection
    m=len(z)//dec; z=z[:m*dec].reshape(m,dec).mean(1); return z
res={}
for name,f in (('L',j['toneL']),('R',j['toneR'])):
    z=demod(f); Wd=128; Hd=16; nd=(len(z)-Wd)//Hd
    ii=np.arange(Wd)[None,:]+Hd*np.arange(nd)[:,None]
    Z=np.fft.fftshift(np.fft.fft(z[ii]*np.hanning(Wd),axis=1),axes=1); ff=np.fft.fftshift(np.fft.fftfreq(Wd,1/fs))
    P=np.abs(Z)**2; td=off+(np.arange(nd)*Hd+Wd/2)/fs
    car=P[:,np.abs(ff)<10].sum(1); pos=P[:,(ff>=25)&(ff<=200)].sum(1); neg=P[:,(ff<=-25)&(ff>=-200)].sum(1)
    res[name]=(td,car,pos,neg)
    print('\ntone',name,f,'carrier dB median %.1f  sideband floor pos %.1f neg %.1f (dB rel carrier)'%(10*np.log10(np.median(car)),10*np.log10(np.median(pos)/np.median(car)),10*np.log10(np.median(neg)/np.median(car))))
def win(name,a,b):
    td,car,pos,neg=res[name]; m=(td>=a)&(td<b); fl_p=np.median(pos); fl_n=np.median(neg)
    return 10*np.log10(pos[m].max()/fl_p),10*np.log10(neg[m].max()/fl_n),10*np.log10(car[m].min()/np.median(car)),10*np.log10(car[m].max()/np.median(car))
print('\nPer tap: Doppler sideband peak (dB over floor) in the 0.5s BEFORE the thump; + = toward mic')
targets=[e for e in ev if e['type']=='tap_target']
for i in on:
    t=tt[i]; tg=[e for e in targets if (e['t']-t0)/1000<=t<(e['t']-t0)/1000+e['dur']]
    lab='(%d,%d)'%(tg[0]['x'],tg[0]['y']) if tg else 'no target'
    L=win('L',t-0.5,t+0.02); R=win('R',t-0.5,t+0.02)
    print('  t=%6.2f %-9s L pos %5.1f neg %5.1f carr[%5.1f,%5.1f] | R pos %5.1f neg %5.1f carr[%5.1f,%5.1f]'%(t,lab,*L,*R))
print('\nPhase windows: max sideband over floor (dB)')
for e in ev:
    if e['type']=='phase':
        a=(e['t']-t0)/1000; b=a+e['dur']; L=win('L',a,b); R=win('R',a,b)
        print('  %-10s L pos %5.1f neg %5.1f | R pos %5.1f neg %5.1f'%(e['name'],L[0],L[1],R[0],R[1]))
# quiet reference: 0.5s windows with no onset (inside tap windows, after tap)
print('\nReference: 0.5s windows starting 0.8s AFTER each thump (hand retreating/idle)')
for i in on[:8]:
    t=tt[i]; L=win('L',t+0.8,t+1.3); R=win('R',t+0.8,t+1.3); print('  t=%6.2f L pos %5.1f neg %5.1f | R pos %5.1f neg %5.1f'%(t+0.8,L[0],L[1],R[0],R[1]))
# hover detail
td,car,pos,neg=res['R']; m=(td>=20)&(td<25); 
print('\nHOVER R-tone pos sideband dB over floor each 0.25s:',[round(float(10*np.log10(pos[(td>=a)&(td<a+0.25)].max()/np.median(pos))),0) for a in np.arange(20,25,0.25)])
print('SOFT  R-tone pos sideband dB over floor each 0.25s:',[round(float(10*np.log10(pos[(td>=a)&(td<a+0.25)].max()/np.median(pos))),0) for a in np.arange(54,60,0.25)])
print('SOFT  low-band thump dB each 0.25s:',[round(float(rl[(tt>=a)&(tt<a+0.25)].max()),0) for a in np.arange(54,60,0.25)])
print('OFF   R-tone pos sideband dB over floor each 0.25s:',[round(float(10*np.log10(pos[(td>=a)&(td<a+0.25)].max()/np.median(pos))),0) for a in np.arange(35,39,0.25)])

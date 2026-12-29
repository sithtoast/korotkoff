"""Compares HE-AAC with FFmpeg's decoder. FFmpeg can't write it, so the high tones here are made up bit by bit, and put on plain AAC that FFmpeg makes:
every way to divide a packet and the frequencies, tones, noise, limits, two channels as one, and both sides from one channel.

    python3 aac_test.py DECODE        DECODE is a build of `korotkoff.examples.decode.main`"""
import array, copy, math, os, random, re, subprocess, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
SRC=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','src')
# The books are the ones that the decoder has: in the order of their codes, each a number and how many bits.
def books():
    names={'sbr_tables':(('LOUD_TIME','t15',0),('LOUD_BAND','f15',0),('LOUD_TIME_ROUGH','t30',0),('LOUD_BAND_ROUGH','f30',0),('SIDE_TIME','tb15',0),('SIDE_BAND','fb15',0),('SIDE_TIME_ROUGH','tb30',0),('SIDE_BAND_ROUGH','fb30',0),('NOISE_TIME','tn30',0),('NOISE_SIDE_TIME','tnb30',0)),
        'sides_tables':(('PLACE_TIME','iid_t',14),('PLACE_BAND','iid_f',14),('PLACE_TIME_FINE','iid_tf',30),('PLACE_BAND_FINE','iid_ff',30),('LIKE_TIME','icc_t',7),('LIKE_BAND','icc_f',7))}
    all={}
    for file,list in names.items():
        text=open(os.path.join(SRC,file+'.blood')).read()
        for name,short,zero in list:
            at=0; b=all[short]={}
            for x in re.findall(r'\d+',re.search(r'const '+name+r': [^=]*= \[([^\]]*)\]',text).group(1)):
                n,l=int(x)>>5,int(x)&31; b[n-zero]=(at>>(32-l),l); at+=1<<(32-l)
            assert at==1<<32,name
    return all
C=books()
class W:
    def __init__(s): s.b=[]
    def p(s,v,n): s.b+= [v>>(n-1-i)&1 for i in range(n)]
    def h(s,t,x): c,l=C[t][x]; s.p(c,l)
def rnd(x): return int(x+.5)
OFF=[(18783,[-8,-7,-6,-5,-4,-3,-2,-1,0,1,2,3,4,5,6,7]),(23004,[-5,-4,-3,-2,-1,0,1,2,3,4,5,6,7,9,11,13]),(27713,[-5,-3,-2,-1,0,1,2,3,4,5,6,7,9,11,13,16]),(37566,[-6,-4,-2,-1,0,1,2,3,4,5,6,7,9,11,13,16]),(75132,[-4,-2,-1,0,1,2,3,4,5,6,7,9,11,13,16,20]),(1e9,[-2,-1,0,1,2,3,4,5,6,7,9,11,13,16,20,24])]
def steps(a,b,n):
    e=[rnd(a*(b/a)**(i/n)) for i in range(n+1)]; return sorted(y-x for x,y in zip(e,e[1:]))
def small(e,k0,kx,top,fs):
    """Whether the last copy of the low tones would be too small to use. Then nothing says what goes there, and FFmpeg, Apple and this one all differ."""
    goal=rnd(2048000/fs); k=len(e)-1 if goal>=top else next(i for i,x in enumerate(e) if x>=goal); low=k0; at=kx; n=0; copies=0
    while at<top:
        j=k; to=e[j]; odd=(to+k0)&1
        while to>k0-1+low-odd: j-=1; to=e[j]; odd=(to+k0)&1
        if to>at: n=to-at; at=low=to; copies+=1
        else: low=kx
        if e[k]-to<3: k=len(e)-1
    return copies>1 and n<3
def lay(fs,start,stop,skip,scale,wide,noises):
    least=3000 if fs<32000 else 4000 if fs<64000 else 5000
    k0=rnd(least*128/fs)+next(o for l,o in OFF if fs<l)[start]
    lo=rnd(least*256/fs)
    k2=2*k0 if stop==14 else 3*k0 if stop==15 else lo+sum(steps(lo,64,13)[:stop])
    k2=min(k2,64)
    if k0<1 or k2<=k0 or k2-k0>(48 if fs<=32000 else 35 if fs<=44100 else 32): return None
    if scale==0:
        n=((k2-k0+2)>>2)<<1 if wide else (k2-k0)&~1
        nm=n; by=2 if wide else 1
        if n==0: return None
        w=[by]*n; d=k2-k0-n*by; i=0 if d<0 else n-1
        while d: w[i]+=1 if d>0 else -1; i+=-1 if d>0 else 1; d+=-1 if d>0 else 1
    else:
        ea=(0,6,5,4)[scale]; split=10000*k2>22449*k0; k1=2*k0 if split else k2
        n=rnd(ea*math.log2(k1/k0))*2
        if n==0: return None
        w=steps(k0,k1,n)
        if w[0]==0: return None
        if split:
            n=rnd(ea*math.log2(k2/k1)/(1.3 if wide else 1))*2
            if n==0: return None
            m=steps(k1,k2,n)
            if m[0]<w[-1]: c=min(w[-1]-m[0],(m[-1]-m[0])//2); m[0]+=c; m[-1]-=c; m.sort()
            if m[0]==0: return None
            w+=m
    e=[k0]
    for x in w: e.append(e[-1]+x)
    if skip+1>=len(e): return None
    f=e[skip:]; kx=f[0]; M=f[-1]-kx
    if kx>32 or kx+M>64 or small(e,k0,kx,kx+M,fs): return None
    nh=len(f)-1; nl=(nh+1)//2; nq=max(1,rnd(noises*math.log2((kx+M)/kx)))
    if nq>5: return None
    return nl,nh,nq
class Ch:
    def __init__(s): s.end=16; s.fine=None; s.E=None; s.Q=None; s.r=None; s.info=[]
class S:
    def __init__(s,R,fs,ch,ps): s.steady=R.randrange(2); s.R=R; s.fs=fs; s.n=ch; s.ps=ps; s.lay=None; s.c=[Ch() for _ in range(ch)]; s.iid=None; s.psh=None
    def header(s,w):
        R=s.R
        while 1:
            r=(R.randrange(16),R.randrange(16),R.randrange(8) if R.random()<.4 else 0,R.randrange(4),R.randrange(2),R.randrange(4)); l=lay(s.fs,*r)
            if l: break
        if s.lay and R.random()<.6: r=s.r
        l=lay(s.fs,*r); s.r=r; s.lay=l; s.rough=R.randrange(2)
        w.p(s.rough,1); w.p(r[0],4); w.p(r[1],4); w.p(r[2],3); w.p(0,2); w.p(1,1); w.p(1,1); w.p(r[3],2); w.p(r[4],1); w.p(r[5],2)
        s.info=[R.randrange(1<<n) for n in (2,2,1,1)]
        # FFmpeg takes the wrong loudness from before when smoothing starts again. Apple's decoder agrees with this one.
        s.info[3]=s.steady
        for v,n in zip(s.info,(2,2,1,1)): w.p(v,n)
        for c in s.c: c.E=c.Q=None
    def grid(s,w,c):
        R=s.R; frm=c.end-16
        while 1:
            kind=R.choice([0,0,1]) if frm==0 else R.choice([2,3])
            if frm==0 and R.random()<.2: kind=R.choice([2,3])
            if kind==0:
                n=1<<R.randrange(3); at=[16*i//n for i in range(n+1)]; fine=[R.randrange(2)]*n; bits=[(int(math.log2(n)),2),(fine[0],1)]; break
            to=16+(R.randrange(4) if kind!=2 else 0); a=R.randrange(4) if kind>=2 else 0; b=R.randrange(4) if kind!=2 else 0
            n=a+b+1
            if n>5: continue
            ra=[R.randrange(4) for _ in range(a)]; rb=[R.randrange(4) for _ in range(b)]
            at=[frm]
            for x in ra: at.append(at[-1]+2*x+2)
            t=[to]
            for x in rb: t.insert(0,t[0]-2*x-2)
            at+=t
            if any(x>=y for x,y in zip(at,at[1:])): continue
            ptr=R.randrange(n+2 if n not in(1,3) else n+1); ptr=min(ptr,(1<<n.bit_length())-1)
            if n>1:
                mid=(1 if ptr==0 else n-1 if ptr==1 else ptr-1) if kind==2 else (n-1 if ptr<=1 else n+1-ptr)
                if not 0<mid<n: continue
            fine=[R.randrange(2) for _ in range(n)]
            bits=[]
            if kind>=2: bits.append((frm,2))
            if kind!=2: bits.append((to-16,2))
            if kind>=2: bits.append((a,2))
            if kind!=2: bits.append((b,2))
            bits+=[(x,2) for x in ra+rb]+[(ptr,n.bit_length())]+[(x,1) for x in (fine[::-1] if kind==1 else fine)]
            break
        c.info=[kind,at,bits]
        w.p(kind,2)
        for v,b in bits: w.p(v,b)
        c.parts=n; c.fines=fine; c.end=at[-1]; c.noises=2 if n>1 else 1; c.r=0 if kind==0 and n==1 else s.rough
    def dt(s,w,c,ok):
        c.te=[s.R.random()<.5 and (ok and c.E is not None if i==0 else True) for i in range(c.parts)]; c.tq=[s.R.random()<.5 and (ok and c.Q is not None if i==0 else True) for i in range(c.noises)]
        for x in c.te+c.tq: w.p(int(x),1)
    def env(s,w,c,side,amp):
        R=s.R; nl,nh,nq=s.lay
        t,f=(('tb30','fb30') if c.r else ('tb15','fb15')) if side else (('t30','f30') if c.r else ('t15','f15'))
        z=(12 if c.r else 24) if side else (31 if c.r else 60); by=2 if side else 1
        top=(12 if c.r else 24) if side else (24 if c.r else 48); mid=top//2 if side else amp//(2 if c.r else 1)
        first=(5 if side else 6)+(0 if c.r else 1)
        lowhigh=s.maps()
        for p in range(c.parts):
            n=nh if c.fines[p] else nl; now=[]
            for k in range(n):
                want=max(0,min(top,mid+R.randrange(-6,7)))
                if c.te[p]:
                    pr=c.E; q=k
                    if c.fines[p] and not c.fine: q=lowhigh[0][k]
                    if not c.fines[p] and c.fine: q=lowhigh[1][k]
                    d=max(-z,min(z,want-pr[q])); w.h(t,d+z); v=pr[q]+d
                elif k==0: w.p(want,first); v=want
                else: d=max(-z,min(z,want-now[-1])); w.h(f,d+z); v=now[-1]+d
                now.append(v)
            c.E=now; c.fine=c.fines[p]
    def maps(s):
        nl,nh,nq=s.lay; odd=nh&1
        up=[0 if (k==0) else ((k+1)//2 if odd else k//2) for k in range(nh)]
        dn=[0 if k==0 else (2*k-1 if odd else 2*k) for k in range(nl)]
        return up,dn
    def noise(s,w,c,side):
        R=s.R; nq=s.lay[2]; t,f,z,top=('tnb30','fb30',12,12) if side else ('tn30','f30',31,20)
        for p in range(c.noises):
            now=[]
            for k in range(nq):
                want=R.randrange(top+1)
                if c.tq[p]: d=max(-z,min(z,want-c.Q[k])); w.h(t,d+z); v=c.Q[k]+d
                elif k==0: w.p(want,5); v=want
                else: d=max(-z,min(z,want-now[-1])); w.h(f,d+z); v=now[-1]+d
                now.append(v)
            c.Q=now
    def pstereo(s,w):
        R=s.R; new=s.psh is None or R.random()<.1
        w.p(int(new),1)
        if new:
            s.psh=(int(R.random()<.9),R.choice(KINDS),int(R.random()<.9),R.choice(KINDS)); s.pi=s.pc=None
            a,b,c,d=s.psh; w.p(a,1); a and w.p(b,3); w.p(c,1); c and w.p(d,3); w.p(0,1)
        a,b,c,d=s.psh
        own=R.randrange(2); w.p(own,1)
        i=R.randrange(1 if new or not own and (s.pi is None and s.pc is None) else 0,4)
        if own: i=R.randrange(4)
        w.p(i,2); n=i+1 if own else (0,1,2,4)[i]
        if own:
            e=sorted(R.sample(range(1,33),n))
            for x in e: w.p(x-1,5)
        if a:
            nb=(10,20,34)[b%3]; fine=b>=3; m=15 if fine else 7; T=('iid_tf','iid_ff') if fine else ('iid_t','iid_f')
            for e in range(n):
                dt=R.random()<.5 and s.pi is not None; w.p(int(dt),1); now=[]
                for k in range(nb):
                    v=R.randrange(-m,m+1) if R.random()<.3 else max(-m,min(m,(now[-1] if now else 0)+R.randrange(-2,3)))
                    base=s.pi[k] if dt else (now[-1] if now else 0); lim=14 if not fine else 30
                    x=max(-lim,min(lim,v-base)); w.h(T[0] if dt else T[1],x); now.append(base+x)
                s.pi=now
        if c:
            nb=(10,20,34)[d%3]
            for e in range(n):
                dt=R.random()<.5 and s.pc is not None; w.p(int(dt),1); now=[]
                for k in range(nb):
                    v=R.randrange(8); base=s.pc[k] if dt else (now[-1] if now else 0); w.h('icc_t' if dt else 'icc_f',v-base); now.append(v)
                s.pc=now
    def frame(s):
        R=s.R; w=W(); hd=s.lay is None or R.random()<.08; w.p(int(hd),1)
        if hd: s.header(w)
        nl,nh,nq=s.lay; x=R.randrange(2); w.p(x,1)
        if x: w.p(0,4*s.n)
        amp=R.randrange(14,30); c=s.c
        if s.n==1:
            s.grid(w,c[0]); s.dt(w,c[0],1); [w.p(R.randrange(4),2) for _ in range(nq)]; s.env(w,c[0],0,amp); s.noise(w,c[0],0)
        else:
            tog=R.randrange(2) if c[0].end==c[1].end else 0; w.p(tog,1)
            ok=getattr(s,'tog',tog)==tog; s.tog=tog
            if tog:
                s.grid(w,c[0])
                for k in ('parts','fines','end','noises','r'): setattr(c[1],k,getattr(c[0],k))
                s.dt(w,c[0],ok); s.dt(w,c[1],ok); [w.p(R.randrange(4),2) for _ in range(nq)]
                s.env(w,c[0],0,amp); s.noise(w,c[0],0); s.env(w,c[1],1,amp); s.noise(w,c[1],1)
            else:
                for q in c: s.grid(w,q)
                for q in c: s.dt(w,q,ok)
                for q in c: [w.p(R.randrange(4),2) for _ in range(nq)]
                for q in c: s.env(w,q,0,amp)
                for q in c: s.noise(w,q,0)
        for q in c:
            h=R.random()<.5; w.p(int(h),1)
            hs=[int(R.random()<.15) for _ in range(nh)] if h else []; q.info.append(hs)
            for x in hs: w.p(x,1)
        if s.ps:
            e=W(); e.p(2,2); s.pstereo(e)
            while len(e.b)%8: e.b.append(0)
            n=len(e.b)//8; w.p(1,1); w.p(min(n,15),4)
            if n>=15: w.p(n-15,8)
            w.b+=e.b
        else: w.p(0,1)
        return w.b
KINDS=[0,1,3,4]
RATES=[96000,88200,64000,48000,44100,32000,24000,22050,16000,12000,11025,8000]
def make(src,dst,seed,ps):
    R=random.Random(seed); d=open(src,'rb').read(); at=0; out=b''; st=None
    while at+7<len(d):
        n=(d[at+3]&3)<<11|d[at+4]<<3|d[at+5]>>5; f=d[at+(7 if d[at+1]&1 else 9):at+n]
        if st is None: st=S(R,RATES[d[at+2]>>2&15]*2,(d[at+2]&1)<<2|d[at+3]>>6,ps)
        b=[x>>(7-i)&1 for x in f for i in range(8)]
        while b[-1]==0: b.pop()
        # Before the three ones at the end is where it goes, up to 269 bytes.
        b=b[:-3]
        while 1:
            keep=copy.deepcopy(st); s=[1,1,0,1]+st.frame()
            while len(s)%8: s.append(0)
            c=len(s)//8
            if c<270: break
            keep.R=st.R; st=keep
        b+=[1,1,0]+[c>>(3-i)&1 for i in range(4)] if c<15 else [1,1,0]+[1]*4+[(c-14)>>(7-i)&1 for i in range(8)]
        b+=s+[1,1,1]
        while len(b)%8: b.append(0)
        f=bytes(sum(b[i+j]<<(7-j) for j in range(8)) for i in range(0,len(b),8)); k=len(f)+7
        out+=bytes([0xff,0xf1,d[at+2],(d[at+3]&0xfc)|k>>11,k>>3&255,(k&7)<<5|0x1f,0xfc])+f; at+=n
    open(dst,'wb').write(out)
CORES=(8000,12000,16000,22050,24000,32000,48000)
def core(D,rate,ch): return f'{D}/{rate}-{ch}.aac'
def plain(a):
    D,rate,ch=a; tune='+'.join(f'0.1*sin({2*math.pi*f}*t*(1+0.1*{"t" if c else "1"}))' for f in (220,660,1320,2640) for c in (0,)); beat='0.4*(random({})-0.5)*exp(-20*mod(t\\,0.4))'
    # Noise made up by the decoder is different in each, so there's none.
    subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','aevalsrc=exprs='+'|'.join(f'{tune}*{.9-.5*c}+{beat.format(c)}' for c in range(ch))+f':s={rate}:d=1.5','-c:a','aac','-aac_pns','0','-b:a',f'{24*ch}k',core(D,rate,ch)],check=True)
def ours(decode,f):
    w=f+'.wav'; r=subprocess.run([decode,f,w],capture_output=True,text=True)
    if r.returncode: return None,r.stderr
    a=array.array('f',open(w,'rb').read()[44:]); os.remove(w); return a,r.stdout
def one(a):
    decode,D,i,ps=a; R=random.Random(i); rate=R.choice(CORES); ch=1 if ps else 1+i%2; f=f'{D}/{i}-{int(ps)}.aac'; name=f'{rate*2} Hz, '+('both sides from one' if ps else 'stereo' if ch==2 else 'mono')
    make(core(D,rate,ch),f,i+1000*ps,ps); x,said=ours(decode,f)
    y=array.array('f',subprocess.run(['ffmpeg','-v','error','-i',f,'-f','f32le','-'],capture_output=True).stdout)
    if ch==1 and not ps: y=y[::2]
    if x is None or len(x)!=len(y) or not x: return name,False,f'{said.strip()} {len(x or [])} and {len(y)} samples'
    # FFmpeg fades both sides in from nothing at first, and they start in the middle here.
    n=8192 if ps else 0; e=sum((p-q)**2 for p,q in zip(x[n:],y[n:])); s=sum(q*q for q in y[n:]); db=10*math.log10((e+1e-20)/(s+1e-20))
    return name,db<-60 and s/len(y)>1e-6 and ' 0 damaged' in said and said.startswith('HE-AAC v2' if ps else 'HE-AAC,'),f'{db:.0f} dB apart'
def hurt(a):
    decode,D,i=a; R=random.Random(i); ps=i%2; src=f'{D}/{R.randrange(20)}-{ps}.aac'; d=bytearray(open(src,'rb').read()); at=0; f=f'{D}/hurt{i}.aac'
    while at+7<len(d):
        n=(d[at+3]&3)<<11|d[at+4]<<3|d[at+5]>>5
        if at<len(d)//2 and R.random()<.4:
            for _ in range(R.choice((1,2,8))): d[R.randrange(at+7,at+n)]^=1<<R.randrange(8)
        at+=n
    open(f,'wb').write(d); x,said=ours(decode,f)
    return f'damaged {i}',x is not None and len(x)>0 and all(v-v==0 for v in x) and max(map(abs,x[len(x)*9//10:]))<4,said.strip()
if __name__=='__main__':
    decode=os.path.abspath(sys.argv[1]); bad=False
    with tempfile.TemporaryDirectory(prefix='aac-') as D, ProcessPoolExecutor(6) as p:
        list(p.map(plain,[(D,r,c) for r in CORES for c in (1,2)]))
        for what,how,cases in (('with high tones',one,[(decode,D,i,False) for i in range(60)]),('with both sides from one',one,[(decode,D,i,True) for i in range(40)]),('damaged',hurt,[(decode,D,i) for i in range(120)])):
            got=list(p.map(how,cases)); no=[g for g in got if not g[1]]; bad=bad or bool(no)
            for g in no[:12]: print('BAD ',g[0]+':',g[2])
            print('ok  ' if not no else 'BAD ',f'{len(got)-len(no)} of {len(got)} {what}, such as {got[1][0]}: {got[1][2]}')
    print('FAIL' if bad else 'PASS'); sys.exit(bad)
